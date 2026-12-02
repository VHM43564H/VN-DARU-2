"""
VN-DARU v2.1 — Step 02b: Empirical Archive Completeness, CMS-ID Validation & Slug Recall Audit
----------------------------------------------------------------------------------------------
Addresses Referee Critiques B1, B2, B3, B4, B5, D3, V1, and V2:
  1. Truncates sample to 308 COMPLETE ISO weeks (2021-01-04 .. 2026-11-23), dropping partial week 2026-11-30.
  2. Audits sitemap weekly denominators across all 10 flagship newspapers (3,080 paper-weeks) for
     thin (<40% annual median) and batch-lastmod spike (>200% annual median) anomalies, and cross-checks
     weekly sitemap counts against sequential CMS article-ID spans (`Δpost_id`) on numeric-ID outlets
     (NhanDan, TinNhanhCK, VietNamNet).
  3. Quantifies exact content-recovery tiers (`Full Body >=200c`, `Title+Lead Only`, `URL Slug Only`)
     across Newspaper x Year, resolving the empty-body `has_live_html` discrepancy.
  4. Measures out-of-filter URL-slug recall empirically by sampling live child XML sitemaps of CafeF,
     VnEconomy, TinNhanhCK, and BaoChinhPhu across 6 peak/routine weeks in two strata:
       - Stratum A: Adjacent policy slugs not in the 26 DA slugs (`nghi-quyet-05`, `96-qd-btc`, `vasp`,
         `cong-nghiep-cong-nghe-so`, `thi-diem-thi-truong`, `san-giao-dich-tai-san`)
       - Stratum B: Stratified random sample of N=300 completely non-matching URLs
     Fetches live `<title>`, `<meta description>`, and `<article>` body to compute IPW recall & Wilson CIs.
"""

import concurrent.futures
import datetime as dt
import os
import random
import re
from bs4 import BeautifulSoup
import numpy as np
import pandas as pd
import requests
from scipy import stats

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    )
}

PAPERS_10 = [
    "BaoChinhPhu", "NhanDan", "CafeF", "VnEconomy", "TinNhanhCK",
    "TuoiTre", "ThanhNien", "DanTri", "VietNamNet", "VTV",
]

RE_ORIG_26_SLUG = re.compile(
    r"(tai-san-so|tai-san-ma-hoa|tai-san-ao|tien-ma-hoa|tien-ao|tien-ky-thuat-so|"
    r"tien-so|tien-dien-tu|dong-tien-so|bitcoin|ethereum|blockchain|chuoi-khoi|"
    r"crypto|cryptocurrency|stablecoin|usdt|cbdc|web3|defi|nft|token|"
    r"san-tien-so|san-tien-ao|dao-tien-ao|luat-cong-nghiep-cong-nghe-so)",
    re.I,
)

RE_ADJACENT_POLICY_SLUG = re.compile(
    r"(nghi-quyet-05|05-2025-nq-cp|96-qd-btc|nghi-quyet-222|luat-71|71-2025-qh15|"
    r"vasp|san-giao-dich-tai-san|thi-diem-tai-san|cong-nghiep-cong-nghe-so|sandbox)",
    re.I,
)

RE_DA_BODY_VERIFY = re.compile(
    r"(tài sản mã hóa|tài sản ảo|tiền mã hóa|tiền ảo|tiền kỹ thuật số|"
    r"thị trường tài sản số|sàn giao dịch tài sản số|bitcoin|ethereum|stablecoin|\busdt\b|"
    r"blockchain|\bcrypto\b|\bvasp\b|\bcbdc\b)",
    re.I,
)
RE_REG_BODY_VERIFY = re.compile(
    r"(pháp lý|khung pháp lý|luật|nghị quyết|nghị định|thông tư|quyết định|chỉ thị|"
    r"cấp phép|thí điểm|sandbox|quốc hội|chính phủ|bộ tài chính|ngân hàng nhà nước|\bnhnn\b|"
    r"ủy ban chứng khoán|\bubcknn\b|thuế|rửa tiền|\bfatf\b)",
    re.I,
)
RE_VN_BODY_VERIFY = re.compile(
    r"(việt nam|quốc hội|chính phủ|thủ tướng|bộ tài chính|ngân hàng nhà nước|\bnhnn\b|"
    r"ủy ban chứng khoán|\bubcknn\b|tp\.?\s*hcm|đà nẵng|hà nội|tỷ đồng|71/2025|05/2025|96/qđ-btc)",
    re.I,
)


def wilson_ci(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return 0.0, 0.0
    p = k / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = (z * np.sqrt((p * (1 - p) + z * z / (4 * n)) / n)) / denom
    return max(0.0, float(center - half)), min(1.0, float(center + half))


def fetch_page_summary(url: str) -> dict:
    try:
        r = requests.get(url, headers=HEADERS, timeout=9)
        if r.status_code != 200:
            return {"url": url, "ok": False, "title": "", "text": ""}
        soup = BeautifulSoup(r.text, "lxml")
        for t in soup(["script", "style", "aside", "nav", "footer", "header", "iframe"]):
            t.decompose()
        h1 = soup.find("h1")
        title = h1.get_text(" ", strip=True) if h1 else (soup.title.get_text(" ", strip=True) if soup.title else "")
        meta_d = soup.find("meta", attrs={"name": "description"}) or soup.find("meta", attrs={"property": "og:description"})
        lead = meta_d.get("content", "").strip() if meta_d else ""
        art = soup.find("article") or soup.find("div", class_=re.compile(r"(detail|content|article|fck_detail|maincontent)", re.I))
        body = art.get_text(" ", strip=True) if art else " ".join(p.get_text(" ", strip=True) for p in soup.find_all("p")[:20])
        full = f"{title} {lead} {body}".replace("hoá", "hóa")
        is_da = bool(RE_DA_BODY_VERIFY.search(full))
        is_reg = bool(RE_REG_BODY_VERIFY.search(full))
        is_vn = bool(RE_VN_BODY_VERIFY.search(full))
        return {
            "url": url,
            "ok": True,
            "title": title[:220],
            "is_vn_da_reg": bool(is_da and is_reg and is_vn),
            "is_da_any": is_da,
        }
    except Exception:
        return {"url": url, "ok": False, "title": "", "is_vn_da_reg": False, "is_da_any": False}


def main():
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    out_tab_dir = os.path.join(base_dir, "outputs", "tables")
    os.makedirs(out_tab_dir, exist_ok=True)

    # 1. Sitemap Denominator Integrity & CMS Sequential-ID Cross-Check (308 complete weeks)
    sm_tot = pd.read_csv(os.path.join(base_dir, "data", "raw", "sitemap_paper_weekly_totals.csv"))
    sm_tot = sm_tot[sm_tot["week"] <= "2026-11-23"].copy().reset_index(drop=True)
    sm_tot["year"] = pd.to_datetime(sm_tot["week"]).dt.year

    sm_cands = pd.read_csv(os.path.join(base_dir, "data", "raw", "sitemap_candidates.csv"), low_memory=False)
    sm_cands = sm_cands[sm_cands["week"] <= "2026-11-23"].copy()

    anom_rows = []
    for p in PAPERS_10:
        col = f"tot_{p}"
        ann_med = sm_tot.groupby("year")[col].transform("median")
        roll_med = sm_tot[col].rolling(13, center=True, min_periods=5).median()
        thin_40 = int((sm_tot[col] < 0.40 * ann_med).sum())
        spike_200 = int((sm_tot[col] > 2.00 * ann_med).sum())
        min_v = int(sm_tot[col].min())
        med_v = float(sm_tot[col].median())
        max_v = int(sm_tot[col].max())
        g_21_26 = round(100.0 * (sm_tot[sm_tot["year"] == 2026][col].mean() / max(1.0, sm_tot[sm_tot["year"] == 2021][col].mean()) - 1.0), 1)

        # Sequential CMS ID correlation where numeric sequential IDs exist in URL
        cms_r = np.nan
        p_col_cands = "sitemap_paper" if "sitemap_paper" in sm_cands.columns else "paper"
        sub_c = sm_cands[sm_cands[p_col_cands] == p].copy()
        if p in ("NhanDan", "TinNhanhCK"):
            sub_c["cms_id"] = sub_c["url"].str.extract(r"post(\d{5,8})", expand=False).astype(float)
        elif p == "VietNamNet":
            sub_c["cms_id"] = sub_c["url"].str.extract(r"-(\d{7})\.html", expand=False).astype(float)
        else:
            sub_c["cms_id"] = np.nan

        if sub_c["cms_id"].notna().sum() >= 80:
            wk_span = sub_c.dropna(subset=["cms_id"]).groupby("week").agg(
                id_min=("cms_id", "min"), id_max=("cms_id", "max"), n_pts=("cms_id", "count")
            )
            wk_span = wk_span[wk_span["n_pts"] >= 2].copy()
            wk_span["id_span"] = wk_span["id_max"] - wk_span["id_min"]
            wk_span = wk_span[(wk_span["id_span"] > 0) & (wk_span["id_span"] < 15000)]
            m_id = sm_tot[["week", col]].merge(wk_span, on="week", how="inner")
            if len(m_id) >= 15:
                cms_r = round(float(stats.spearmanr(m_id[col], m_id["id_span"])[0]), 3)

        anom_rows.append({
            "Newspaper": p,
            "Median_Weekly_Articles": round(med_v, 1),
            "Min_Week": min_v,
            "Max_Week": max_v,
            "Thin_Weeks_lt40pct": thin_40,
            "Spike_Weeks_gt200pct": spike_200,
            "Anomalous_Pct": round(100.0 * (thin_40 + spike_200) / len(sm_tot), 2),
            "Mean_Growth_2021_to_2026_Pct": g_21_26,
            "CMS_SeqID_Spearman_r": cms_r,
        })

    df_anom = pd.DataFrame(anom_rows)
    df_anom.to_csv(os.path.join(out_tab_dir, "tab_sitemap_denominator_audit.csv"), index=False)
    print("=== 1. SITEMAP DENOMINATOR & CMS-ID AUDIT (N=308 COMPLETE WEEKS) ===")
    print(df_anom.to_string(index=False))

    # 2. Content Completeness Matrix across 308 complete weeks (Resolving V2 & B5)
    corp = pd.read_csv(os.path.join(base_dir, "data", "raw", "bigdata_corpus_2021_2026.csv"), low_memory=False)
    corp = corp[corp["week"] <= "2026-11-23"].copy()
    corp["year"] = pd.to_datetime(corp["week"]).dt.year
    t_len = corp["title"].fillna("").astype(str).str.strip().str.len()
    l_len = corp["lead"].fillna("").astype(str).str.strip().str.len()
    b_len = corp["body"].fillna("").astype(str).str.strip().str.len()

    corp["content_tier"] = np.where(
        b_len >= 200, "1_Full_Body_ge200c",
        np.where((t_len > 0) | (l_len > 0), "2_Title_or_Lead_Only", "3_Slug_Metadata_Only")
    )
    corp["outlet_group"] = np.where(corp["in_sitemap_10"] == True, corp["sitemap_paper"], "Non_Flagship_GDELT")

    tier_yr = (
        corp.groupby(["in_sitemap_10", "year", "content_tier"])
        .size()
        .unstack(fill_value=0)
        .reset_index()
    )
    tier_yr["Total_URLs"] = tier_yr.iloc[:, 2:].sum(axis=1)
    tier_yr["Full_Body_Pct"] = (100.0 * tier_yr.get("1_Full_Body_ge200c", 0) / tier_yr["Total_URLs"]).round(1)
    tier_yr["Title_Lead_Pct"] = (100.0 * tier_yr.get("2_Title_or_Lead_Only", 0) / tier_yr["Total_URLs"]).round(1)
    tier_yr["Slug_Only_Pct"] = (100.0 * tier_yr.get("3_Slug_Metadata_Only", 0) / tier_yr["Total_URLs"]).round(1)
    tier_yr.to_csv(os.path.join(out_tab_dir, "tab_content_tiers_by_year.csv"), index=False)
    print("\n=== 2. CONTENT COMPLETENESS TIERS BY ARCHIVE x YEAR (N=308 WEEKS) ===")
    print(tier_yr.to_string(index=False))

    # Also check short-slug substring vs word-boundary false positives (`btc`, `eth`, `nft`, `token`)
    for tok in ["nft", "token", "web3", "defi"]:
        m_sub = corp["url"].str.contains(tok, case=False, na=False)
        m_bnd = corp["url"].str.contains(rf"(?:^|[-_/]){tok}(?:[-_/.]|$)", case=False, na=False)
        print(f"  Slug boundary check [{tok:6s}]: substring_hits={int(m_sub.sum()):4d} | hyphen_boundary_hits={int(m_bnd.sum()):4d}")

    # 3. Empirical Out-of-Filter URL-Slug Recall Audit across Live Child XML Sitemaps (B4 & V1)
    CHILD_XMLS = [
        ("CafeF", "2025-03", "https://cafef.vn/sitemaps/sitemaps-2025-3-1-5.xml"),
        ("CafeF", "2025-09", "https://cafef.vn/sitemaps/sitemaps-2025-9-6-10.xml"),
        ("CafeF", "2026-01", "https://cafef.vn/sitemaps/sitemaps-2026-1-16-20.xml"),
        ("CafeF", "2024-08", "https://cafef.vn/sitemaps/sitemaps-2024-8-11-15.xml"),
        ("BaoChinhPhu", "2025-09", "https://baochinhphu.vn/StaticSitemaps/sitemaps-2025-9-6-10.xml"),
        ("BaoChinhPhu", "2025-06", "https://baochinhphu.vn/StaticSitemaps/sitemaps-2025-6-11-15.xml"),
        ("VnEconomy", "2025-09", "https://vneconomy.vn/sitemap/news-2025-09.xml"),
        ("TinNhanhCK", "2025-09", "https://www.tinnhanhchungkhoan.vn/sitemaps/news-2025-9.xml"),
    ]

    in_filter_urls = []
    adj_policy_urls = []
    pure_other_urls = []

    for paper, win_lbl, xml_u in CHILD_XMLS:
        try:
            r = requests.get(xml_u, headers=HEADERS, timeout=15)
            locs = [x.replace("&amp;", "&").strip() for x in re.findall(r"<loc>(https?://[^<]+)</loc>", r.text)]
            # Exclude image CDN urls and root homepages
            locs = [u for u in locs if not re.search(r"\.(jpg|jpeg|png|webp|gif|svg)(\?|$)", u, re.I) and len(u) > 32]
            for u in locs:
                slug_part = u.split("?")[0].lower()
                if RE_ORIG_26_SLUG.search(slug_part):
                    in_filter_urls.append((paper, win_lbl, u))
                elif RE_ADJACENT_POLICY_SLUG.search(slug_part):
                    adj_policy_urls.append((paper, win_lbl, u))
                else:
                    pure_other_urls.append((paper, win_lbl, u))
        except Exception as e:
            print(f"  [WARN] XML fetch {xml_u}: {e}")

    in_filter_urls = list({u: (p, w, u) for p, w, u in in_filter_urls}.values())
    adj_policy_urls = list({u: (p, w, u) for p, w, u in adj_policy_urls}.values())
    pure_other_urls = list({u: (p, w, u) for p, w, u in pure_other_urls}.values())

    rng = random.Random(20261202)
    sample_adj = adj_policy_urls if len(adj_policy_urls) <= 150 else rng.sample(adj_policy_urls, 150)
    sample_other = rng.sample(pure_other_urls, min(300, len(pure_other_urls)))
    sample_in = in_filter_urls if len(in_filter_urls) <= 150 else rng.sample(in_filter_urls, 150)

    print(f"\n=== 3. OUT-OF-FILTER SLUG RECALL AUDIT POOL ===")
    print(f"  Total Sitemap URLs in sampled windows : {len(in_filter_urls) + len(adj_policy_urls) + len(pure_other_urls):,d}")
    print(f"    Stratum 0 (In 26-Slug Filter)       : N_pop={len(in_filter_urls):5d} | N_sampled={len(sample_in):3d}")
    print(f"    Stratum A (Adjacent Policy Slugs)   : N_pop={len(adj_policy_urls):5d} | N_sampled={len(sample_adj):3d}")
    print(f"    Stratum B (Pure Non-Matching Slugs) : N_pop={len(pure_other_urls):5d} | N_sampled={len(sample_other):3d}")

    to_fetch = [("In_Filter", p, w, u) for p, w, u in sample_in] + \
               [("Out_Adjacent_Policy", p, w, u) for p, w, u in sample_adj] + \
               [("Out_Random_NonMatch", p, w, u) for p, w, u in sample_other]

    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=24) as ex:
        fut_map = {ex.submit(fetch_page_summary, u): (st_name, p, w, u) for st_name, p, w, u in to_fetch}
        for fut in concurrent.futures.as_completed(fut_map):
            st_name, p, w, u = fut_map[fut]
            d = fut.result()
            d["stratum"] = st_name
            d["paper"] = p
            d["window"] = w
            results.append(d)

    df_rec = pd.DataFrame(results)
    df_rec.to_csv(os.path.join(out_tab_dir, "tab_slug_recall_audit_samples.csv"), index=False)

    pop_map = {
        "In_Filter": len(in_filter_urls),
        "Out_Adjacent_Policy": len(adj_policy_urls),
        "Out_Random_NonMatch": len(pure_other_urls),
    }
    rec_summary = []
    est_true_by_stratum = {}
    for st_name in ["In_Filter", "Out_Adjacent_Policy", "Out_Random_NonMatch"]:
        sub_s = df_rec[(df_rec["stratum"] == st_name) & (df_rec["ok"] == True)]
        n_ok = len(sub_s)
        k_hit = int(sub_s["is_vn_da_reg"].sum())
        lo, hi = wilson_ci(k_hit, n_ok)
        rate = k_hit / max(1, n_ok)
        est_pop_hits = rate * pop_map[st_name]
        est_true_by_stratum[st_name] = est_pop_hits
        rec_summary.append({
            "Stratum": st_name,
            "N_Population": pop_map[st_name],
            "N_Fetched_OK": n_ok,
            "Verified_VN_DA_Reg_Hits": k_hit,
            "Hit_Rate_Pct": round(100.0 * rate, 2),
            "Wilson_95CI_Low_Pct": round(100.0 * lo, 2),
            "Wilson_95CI_High_Pct": round(100.0 * hi, 2),
            "IPW_Estimated_Pop_Articles": round(est_pop_hits, 2),
        })

    df_rec_sum = pd.DataFrame(rec_summary)
    tot_est = sum(est_true_by_stratum.values())
    ipw_recall_orig = 100.0 * est_true_by_stratum["In_Filter"] / max(1e-6, tot_est)
    ipw_recall_plus_adj = 100.0 * (est_true_by_stratum["In_Filter"] + est_true_by_stratum["Out_Adjacent_Policy"]) / max(1e-6, tot_est)
    print("\n=== 4. IPW SLUG RECALL AUDIT RESULTS ===")
    print(df_rec_sum.to_string(index=False))
    print(f"  -> IPW Estimated Recall of Original 26-Slug Filter : {ipw_recall_orig:.1f}%")
    print(f"  -> IPW Estimated Recall Adding Adjacent Slugs      : {ipw_recall_plus_adj:.1f}%")
    df_rec_sum.to_csv(os.path.join(out_tab_dir, "tab_slug_recall_summary.csv"), index=False)


if __name__ == "__main__":
    main()
