"""
VN-DARU v2.2 — Prepare 400-Article Reference Pool (240 Representative + 160 Rare-Class Oversample)
--------------------------------------------------------------------------------------------------
Addresses Referee B1, B4, B5, F1:
  1. Preserves the original 240-article stratified representative sample (`is_rep240 = 1`)
     for unbiased population prevalence & overall performance estimation.
  2. Adds 160 oversampled rare-class candidate articles (`is_rep240 = 0`, mostly 2025-2026)
     enriched for Tax & Accounting (`32/2026/TT-BTC`, `41/2026`, `15/2026`, `thuế`, `kế toán`),
     Property & Payment (`bộ luật dân sự`, `quyền sở hữu`, `phương tiện thanh toán`, `71/2025`),
     and Framework-Clarifying (`chính thức ban hành`, `có hiệu lực`, `thông tư`, `nghị định`).
  3. Formats the exact text observed by the classifier (`model_input_text`) and exports:
     - `data/processed/pool_400_for_dual_pass.jsonl` (internal, with text for Pass A & Pass B)
     - `data/processed/blind_30_pilot_calibration.csv` (30-item pilot calibration sheet)
"""

import json
import os
import re
import pandas as pd


def main():
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    proc_dir = os.path.join(base_dir, "data", "processed")
    raw_corp = pd.read_csv(os.path.join(base_dir, "data", "raw", "bigdata_corpus_2021_2026.csv"), low_memory=False)
    raw_corp = raw_corp[raw_corp["week"] <= "2026-11-23"].copy().reset_index(drop=True)

    # Merge any newly recovered 2026 bodies if available
    rec26_p = os.path.join(proc_dir, "recrawled_2026_flagship_bodies.csv")
    if os.path.isfile(rec26_p):
        rec26 = pd.read_csv(rec26_p)
        rec_ok = rec26[rec26["recovered"] == 1].set_index("url")
        for col_s, col_d in [("rec_title", "title"), ("rec_lead", "lead"), ("rec_body", "body")]:
            mask = raw_corp["url"].isin(rec_ok.index) & (raw_corp[col_d].fillna("").astype(str).str.len() < 15)
            raw_corp.loc[mask, col_d] = raw_corp.loc[mask, "url"].map(rec_ok[col_s])

    pool240 = pd.read_csv(os.path.join(proc_dir, "gold_pool_240_internal.csv"), low_memory=False)
    pool240["is_rep240"] = 1
    seen_urls = set(pool240["url"].dropna())

    rem = raw_corp[(~raw_corp["url"].isin(seen_urls)) & (raw_corp["has_live_html"] == True)].copy()
    rem["year"] = pd.to_datetime(rem["week"]).dt.year
    txt_l = (rem["title"].fillna("") + " " + rem["lead"].fillna("") + " " + rem["body"].fillna("").astype(str).str.slice(0, 1200)).str.lower()

    re_tax = re.compile(r"(32/2026|41/2026|15/2026|\bthuế\b|đánh thuế|kế toán|khấu trừ thuế|0,1%|gtgt|thu nhập cá nhân)")
    re_prop = re.compile(r"(bộ luật dân sự|điều 105|quyền tài sản|quyền sở hữu|phương tiện thanh toán|cấm thanh toán|tiền pháp định|71/2025/qh15)")
    re_res = re.compile(r"(chính thức ban hành|chính thức có hiệu lực|thông tư số|nghị định 284|quyết định 96|ban hành nghị quyết 05|được quốc hội thông qua)")

    rem["cand_tax"] = txt_l.map(lambda s: bool(re_tax.search(s)))
    rem["cand_prop"] = txt_l.map(lambda s: bool(re_prop.search(s)))
    rem["cand_res"] = txt_l.map(lambda s: bool(re_res.search(s)))

    s_tax = rem[rem["cand_tax"] & (rem["year"] >= 2024)].sample(n=min(60, int((rem["cand_tax"] & (rem["year"] >= 2024)).sum())), random_state=2026)
    rem2 = rem[~rem["url"].isin(s_tax["url"])]
    s_prop = rem2[rem2["cand_prop"]].sample(n=min(50, int(rem2["cand_prop"].sum())), random_state=2026)
    rem3 = rem2[~rem2["url"].isin(s_prop["url"])]
    s_res = rem3[rem3["cand_res"] & (rem3["year"] >= 2025)].sample(n=min(50, int((rem3["cand_res"] & (rem3["year"] >= 2025)).sum())), random_state=2026)

    oversample_160 = pd.concat([s_tax, s_prop, s_res], ignore_index=True)
    if len(oversample_160) < 160:
        extra = rem3[~rem3["url"].isin(oversample_160["url"]) & (rem3["year"] >= 2025)].sample(n=160 - len(oversample_160), random_state=2026)
        oversample_160 = pd.concat([oversample_160, extra], ignore_index=True)
    oversample_160 = oversample_160.iloc[:160].copy()
    oversample_160["sample_id"] = range(240, 240 + len(oversample_160))
    oversample_160["is_rep240"] = 0
    oversample_160["stratum"] = "RARE_OVERSAMPLE_160"

    common_cols = ["sample_id", "is_rep240", "stratum", "pub_date", "week", "domain", "sitemap_paper", "in_sitemap_10", "url", "title", "lead", "body", "fp"]
    for c in common_cols:
        if c not in pool240.columns:
            pool240[c] = ""
        if c not in oversample_160.columns:
            oversample_160[c] = ""

    pool400 = pd.concat([pool240[common_cols], oversample_160[common_cols]], ignore_index=True)
    pool400["sample_id"] = pool400["sample_id"].astype(int)

    records = []
    for _, r in pool400.iterrows():
        ti = str(r["title"] if pd.notna(r["title"]) else "").strip()
        ld = str(r["lead"] if pd.notna(r["lead"]) else "").strip()
        bd = str(r["body"] if pd.notna(r["body"]) else "").strip()
        tier = "full_body" if len(bd) >= 200 else ("title_lead" if len(ti) + len(ld) >= 15 else "slug_only")
        txt_model = f"{ti} . {ld} . {bd[:2200]}".strip()
        records.append({
            "id": int(r["sample_id"]),
            "is_rep240": int(r["is_rep240"]),
            "stratum": str(r["stratum"]),
            "week": str(r["week"]),
            "domain": str(r["domain"]),
            "in_sitemap_10": bool(r["in_sitemap_10"]),
            "url": str(r["url"]),
            "content_tier": tier,
            "fp": str(r["fp"]),
            "text": txt_model,
        })

    out_jsonl = os.path.join(proc_dir, "pool_400_for_dual_pass.jsonl")
    with open(out_jsonl, "w", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    pool400.to_csv(os.path.join(proc_dir, "pool_400_internal.csv"), index=False)
    pd.DataFrame(records[:30]).drop(columns=["fp"]).to_csv(os.path.join(proc_dir, "blind_30_pilot_calibration.csv"), index=False)
    print(f"[B1 Pool] Saved {len(records)} items (240 rep + 160 rare oversample) -> {out_jsonl}")


if __name__ == "__main__":
    main()
