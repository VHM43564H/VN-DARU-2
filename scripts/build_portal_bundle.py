"""
VN-DARU Open Data Portal — v2.2.0 Bundle, Copyright-Safe Manifest & SHA-256 Verifier
------------------------------------------------------------------------------------
Addresses Referee Critiques A1, F2, F3, F5, F6:
  1. Copies v2.2 CSV releases (`308` complete ISO weeks, `3,573,983` 10-outlet sitemap items,
     `13,772,017` Vietnamese GDELT articles), copyright-safe verification workbooks/manifests
     (ZERO newspaper title/lead/body prose!), 19-question legal ledger, and serialized `v2.2`
     models (`v22_multitask_models.pkl`, `v22_scaling_constants.json`) into `VN-DARU-2`.
  2. Automatically scans EVERY file in `docs/downloads/` (excluding `VN_DARU_Metadata.json`)
     to record exact `bytes` and `sha256` hashes in `VN_DARU_Metadata.json`.
  3. Provides `--verify-checksums` gate for GitHub Actions CI: fails with exit code 1 if any
     file in `docs/downloads/` has a byte-size or SHA-256 mismatch or contains forbidden
     copyrighted prose columns (`title`, `lead`, `body`).
"""

import argparse
import datetime as dt
import hashlib
import json
import os
import shutil
import sys
import numpy as np
import pandas as pd


def _load_portal_spillovers(up_d2: str, up_b3: str) -> list[dict]:
    """Reads exact v2.2 portfolio & firm-panel spillover estimates if upstream CSVs exist, else preserves stored bundle rows."""
    p_tost = os.path.join(up_d2, "outputs", "tables", "tab_v22_vni_tost_equivalence.csv")
    p_sp = os.path.join(up_d2, "outputs", "tables", "tab_v22_h3_portfolio_spread_97wks.csv")
    p_pa = os.path.join(up_b3, "outputs", "tables", "tab_b3_v22_panelA_firm_week.csv")
    if os.path.isfile(p_tost) and os.path.isfile(p_sp) and os.path.isfile(p_pa):
        dtost = pd.read_csv(p_tost)
        dsp = pd.read_csv(p_sp)
        dpa = pd.read_csv(p_pa)
        def _bf_num(s):
            s = str(s).strip()
            return 100.0 if s.startswith(">") else float(s)
        r_vni = dtost.iloc[2]  # +/- 0.20 SD
        r_sp_exo = dsp.iloc[1]
        r_sp_vni = dsp.iloc[4]
        r_pa_exp = dpa.iloc[1]
        r_pa_pl = dpa.iloc[5]
        r_pa_drop = dpa.iloc[6]
        return [
            {"tier_vi": f"1. Thị trường chung VN-Index (TOST p={r_vni['TOST_p_value']:.3f})", "tier_en": f"1. Aggregate VN-Index (TOST p={r_vni['TOST_p_value']:.3f})", "beta": float(r_vni["VNIndex_Std_Beta"]), "se": float(r_vni["HAC_SE"]), "bf10": _bf_num(r_vni["Approx_JZS_BF10"]), "group": "macro"},
            {"tier_vi": "2. Giả dược Phi tài chính Beta cao (85 DN)", "tier_en": "2. High-Beta Non-Financial Placebo (85 Firms)", "beta": float(r_pa_pl["Std_Beta"]), "se": float(r_pa_pl["TwoWay_SE"]), "bf10": _bf_num(r_pa_pl["Approx_JZS_BF10"]), "group": "panel"},
            {"tier_vi": "3. Panel 85 DN: Cấp phép (Lọc Tên DN) × Dự kiến Tham gia", "tier_en": "3. 85-Firm Panel: Firm-Excl. Lic × Expected Exposure", "beta": float(r_pa_exp["Std_Beta"]), "se": float(r_pa_exp["TwoWay_SE"]), "bf10": _bf_num(r_pa_exp["Approx_JZS_BF10"]), "group": "panel"},
            {"tier_vi": "4. Panel 85 DN (Bỏ tuần NQ 05 2025-09-08)", "tier_en": "4. 85-Firm Panel (Excl. Res 05 Week 2025-09-08)", "beta": float(r_pa_drop["Std_Beta"]), "se": float(r_pa_drop["TwoWay_SE"]), "bf10": _bf_num(r_pa_drop["Approx_JZS_BF10"]), "group": "panel"},
            {"tier_vi": "5. Chênh lệch Danh mục CTCK - ĐC (Lọc Tên DN, 97 tuần)", "tier_en": "5. Weekly Brokerage-Control Spread (Firm-Excl., 97w)", "beta": float(r_sp_exo["Std_Beta"]), "se": float(r_sp_exo["HAC_SE"]), "bf10": _bf_num(r_sp_exo["Approx_JZS_BF10"]), "group": "spread"},
            {"tier_vi": "6. Chênh lệch Danh mục (+ Kiểm soát VNI RV & Thanh khoản)", "tier_en": "6. Weekly Spread (+ VN-Index RV & Turnover Controls)", "beta": float(r_sp_vni["Std_Beta"]), "se": float(r_sp_vni["HAC_SE"]), "bf10": _bf_num(r_sp_vni["Approx_JZS_BF10"]), "group": "spread"},
        ]
    old_bundle = os.path.join(os.path.dirname(__file__), "..", "docs", "data", "vndaru_portal_data.json")
    if os.path.isfile(old_bundle):
        try:
            return json.load(open(old_bundle, "r", encoding="utf-8")).get("spillovers", [])
        except Exception:
            pass
    return []


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def build_copyright_safe_manifest(corp_csv: str, out_csv: str):
    """Exports public article manifest with ZERO copyrighted prose (`title`, `lead`, `body` excluded — F3!)."""
    corp = pd.read_csv(corp_csv, low_memory=False)
    safe_cols = [
        "pub_date", "week", "in_sitemap_10", "sitemap_paper", "domain", "url",
        "content_tier", "is_unique_paper_story_week", "mentions_sample_firm",
        "prob_1_is_reg", "pred_1_is_reg",
        "prob_2_is_vn_reg", "pred_2_is_vn_reg",
        "prob_3_is_vn_strict_u", "pred_3_is_vn_strict_u",
        "prob_4a_sub_lic", "pred_4a_sub_lic",
        "prob_4b_sub_aml", "pred_4b_sub_aml",
        "prob_4c_sub_tax", "pred_4c_sub_tax",
        "prob_4d_sub_prop", "pred_4d_sub_prop",
        "pred_5a_creating", "pred_5b_resolving", "pred_6_crime_only",
    ]
    keep = [c for c in safe_cols if c in corp.columns]
    man = corp[keep].copy()
    man.to_csv(out_csv, index=False, lineterminator="\n")


def verify_downloads_integrity(dl_dir: str):
    """Strict F2 & F3 CI gate: verifies SHA-256 + byte size of every file in docs/downloads/ & 0 prose leaks."""
    meta_p = os.path.join(dl_dir, "VN_DARU_Metadata.json")
    assert os.path.isfile(meta_p), "Missing VN_DARU_Metadata.json"
    with open(meta_p, "r", encoding="utf-8") as f:
        meta = json.load(f)

    rec_sha = meta.get("sha256_checksums", {})
    rec_files = {x["file"]: x for x in meta.get("files", [])}
    actual_files = sorted(
        fn for fn in os.listdir(dl_dir)
        if os.path.isfile(os.path.join(dl_dir, fn)) and fn != "VN_DARU_Metadata.json"
    )

    errors = []
    if set(actual_files) != set(rec_sha.keys()):
        errors.append(f"File list mismatch: disk={actual_files} vs metadata={sorted(rec_sha.keys())}")

    for fn in actual_files:
        fp = os.path.join(dl_dir, fn)
        actual_h = sha256_file(fp)
        actual_b = os.path.getsize(fp)
        if rec_sha.get(fn) != actual_h:
            errors.append(f"SHA-256 mismatch on {fn}: expected {rec_sha.get(fn)}, got {actual_h}")
        if fn in rec_files and int(rec_files[fn]["bytes"]) != actual_b:
            errors.append(f"Byte-length mismatch on {fn}: expected {rec_files[fn]['bytes']}, got {actual_b}")
        if fn.endswith(".csv"):
            cols_low = {c.lower() for c in pd.read_csv(fp, nrows=1).columns}
            leaked = cols_low & {"title", "lead", "body"}
            if leaked:
                errors.append(f"F3 Copyright guard triggered on {fn}: forbidden prose columns {leaked}")

    if errors:
        for e in errors:
            print(f"[VERIFY ERROR] {e}", file=sys.stderr)
        sys.exit(1)
    print(f"[VERIFY PASS] All {len(actual_files)} files in docs/downloads/ match exact SHA-256, byte size, and zero-prose guard.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--verify-only-source", action="store_true", help="Rebuild metadata/bundle strictly from docs/downloads/ (CI mode)")
    parser.add_argument("--verify-checksums", action="store_true", help="Verify existing docs/downloads/ against VN_DARU_Metadata.json and exit")
    args = parser.parse_args()

    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    dl_dir = os.path.join(repo_root, "docs", "downloads")
    data_dir = os.path.join(repo_root, "docs", "data")
    models_dir = os.path.join(repo_root, "models")
    prompts_dir = os.path.join(repo_root, "prompts")
    os.makedirs(dl_dir, exist_ok=True)
    os.makedirs(data_dir, exist_ok=True)
    os.makedirs(models_dir, exist_ok=True)
    os.makedirs(prompts_dir, exist_ok=True)

    if args.verify_checksums:
        verify_downloads_integrity(dl_dir)
        return

    up_d2 = os.path.abspath(os.path.join(repo_root, "..", "VN-DARU-2.0"))
    up_b3 = os.path.abspath(os.path.join(repo_root, "..", "VN-DARU-Branch3-Micro"))

    if not args.verify_only_source and os.path.isdir(up_d2):
        # Build copyright-safe public article manifest first
        corp_v22 = os.path.join(up_d2, "data", "processed", "corpus_v22_calibrated.csv")
        man_rel = os.path.join(up_d2, "release_public", "VN_DARU_v22_Article_Manifest_Public.csv")
        if os.path.isfile(corp_v22):
            build_copyright_safe_manifest(corp_v22, man_rel)

        # Remove stale v2.1 duplicate files from docs/downloads/ so repository is 100% clean v2.2
        for old_fn in [
            "VN_DARU_v21_Weekly_308wks.csv",
            "VN_DARU_v21_Monthly_2021_2026.csv",
            "VN_DARU_v21_10Papers_Panel_308wks.csv",
            "VN_DARU_v21_Article_Manifest_Public.csv",
            "tab_v21_exante_2024Q4_firm_classification.csv",
            "dual_coder_verification_workbook_240.csv",
        ]:
            old_p = os.path.join(dl_dir, old_fn)
            if os.path.isfile(old_p):
                os.remove(old_p)

        copies = [
            (os.path.join(up_d2, "release_public", "VN_DARU_v22_Weekly_308wks.csv"), os.path.join(dl_dir, "VN_DARU_v22_Weekly_308wks.csv")),
            (os.path.join(up_d2, "release_public", "VN_DARU_v22_Weekly_308wks.csv"), os.path.join(dl_dir, "VN_DARU_Weekly_Index.csv")),
            (os.path.join(up_d2, "release_public", "VN_DARU_v22_Monthly_2021_2026.csv"), os.path.join(dl_dir, "VN_DARU_v22_Monthly_2021_2026.csv")),
            (os.path.join(up_d2, "release_public", "VN_DARU_v22_10Papers_Panel_308wks.csv"), os.path.join(dl_dir, "VN_DARU_v22_10Papers_Panel_308wks.csv")),
            (os.path.join(up_d2, "release_public", "VN_DARU_v22_10Papers_Panel_308wks.csv"), os.path.join(dl_dir, "VN_DARU_10Papers_Panel.csv")),
            (man_rel, os.path.join(dl_dir, "VN_DARU_v22_Article_Manifest_Public.csv")),
            (man_rel, os.path.join(dl_dir, "VN_DARU_Article_Manifest_Public.csv")),
            (os.path.join(up_d2, "data", "processed", "workbook_400_public_sanitized.csv"), os.path.join(dl_dir, "workbook_400_public_sanitized.csv")),
            (os.path.join(up_d2, "outputs", "tables", "tab_licensing_open_questions_ledger.csv"), os.path.join(dl_dir, "tab_licensing_open_questions_ledger.csv")),
            (os.path.join(up_d2, "outputs", "tables", "tab_statutory_calendar_official.csv"), os.path.join(dl_dir, "tab_statutory_calendar_official.csv")),
            (os.path.join(up_b3, "outputs", "tables", "tab_b3_v22_firm_consortium_dossiers_85.csv"), os.path.join(dl_dir, "tab_b3_v22_firm_consortium_dossiers_85.csv")),
            (os.path.join(up_d2, "prompts", "CODEBOOK_VN_DARU_v2_2.md"), os.path.join(prompts_dir, "CODEBOOK_VN_DARU_v2_2.md")),
            (os.path.join(up_d2, "data", "processed", "v22_multitask_models.pkl"), os.path.join(models_dir, "v22_multitask_models.pkl")),
            (os.path.join(up_d2, "data", "processed", "v22_scaling_constants.json"), os.path.join(models_dir, "v22_scaling_constants.json")),
        ]
        for s_p, d_p in copies:
            if os.path.isfile(s_p):
                shutil.copy2(s_p, d_p)

    wk = pd.read_csv(os.path.join(dl_dir, "VN_DARU_Weekly_Index.csv"))

    # Read exact v2.2 CV & validity metrics from upstream tables if available, else keep stored metadata
    cv_meta = {
        "reference_pool_n": 400,
        "representative_stratum_n": 240,
        "vn_dara_roc_auc_pool400": 0.946,
        "vn_daru_roc_auc_pool400": 0.893,
        "licensing_roc_auc_pool400": 0.944,
    }
    cv_p = os.path.join(up_d2, "outputs", "tables", "tab_v22_nested_cv_multitask.csv")
    val_p = os.path.join(up_d2, "outputs", "tables", "tab_v22_validity_diagnostics.csv")
    if os.path.isfile(cv_p):
        cv_df = pd.read_csv(cv_p).set_index("Task_Code")
        cv_meta["vn_dara_roc_auc_pool400"] = float(cv_df.loc["2_is_vn_reg", "ROC_AUC_Pool400"])
        cv_meta["vn_daru_roc_auc_pool400"] = float(cv_df.loc["3_is_vn_strict_u", "ROC_AUC_Pool400"])
        cv_meta["licensing_roc_auc_pool400"] = float(cv_df.loc["4a_sub_lic", "ROC_AUC_Pool400"])
    if os.path.isfile(val_p):
        v_df = pd.read_csv(val_p)
        m_row = v_df[v_df["Metric"].str.contains("Monthly, N=71", regex=False)]
        if not m_row.empty:
            cv_meta["domain_matched_gdelt_monthly_r"] = float(m_row["Value"].iloc[0])

    # Automatically scan ALL files in `docs/downloads/` (excluding VN_DARU_Metadata.json) for exact SHA-256 & byte count! (F2)
    dl_files = sorted(
        fn for fn in os.listdir(dl_dir)
        if os.path.isfile(os.path.join(dl_dir, fn)) and fn != "VN_DARU_Metadata.json"
    )
    checksums = {}
    files_arr = []
    for fn in dl_files:
        fp = os.path.join(dl_dir, fn)
        sh = sha256_file(fp)
        bz = os.path.getsize(fp)
        checksums[fn] = sh
        files_arr.append({"file": fn, "bytes": bz, "sha256": sh})

    meta_out = {
        "index_family": "VN-DARU / ASEAN-DARU",
        "canonical_title": "VN-DARU: Vietnam Digital-Asset Regulatory Uncertainty Index (v2.2)",
        "version": "2.2.0",
        "method_version": "v2.2",
        "authors": [
            {"name": "Huynh Tan Toi", "affiliation": "Agribank, Ho Chi Minh City, Vietnam", "email": "Huynhtantoi.law@gmail.com"},
            {"name": "Tran Thi My Huong", "affiliation": "Faculty of Economic Law, Banking University of Ho Chi Minh City, Vietnam", "email": "Huongttm@hub.edu.vn", "corresponding": True},
        ],
        "license": "CC-BY-4.0",
        "portal_url": "https://vhm43564h.github.io/VN-DARU-2/",
        "repo_url": "https://github.com/VHM43564H/VN-DARU-2",
        "period_start": str(wk["week"].iloc[0]),
        "period_end": str(wk["week"].iloc[-1]),
        "n_weeks": int(len(wk)),
        "baseline_308wk_10outlet_sitemap_items": 3573983,
        "baseline_308wk_bq_vn_articles": 13772017,
        "selected_panel_note": "Selected panel of 10 national Vietnamese outlets (BaoChinhPhu, NhanDan, CafeF, VnEconomy, TinNhanhCK, TuoiTre, ThanhNien, DanTri, VietNamNet, VTV)",
        "nested_cv_validation": cv_meta,
        "sha256_checksums": checksums,
        "files": files_arr,
    }
    with open(os.path.join(dl_dir, "VN_DARU_Metadata.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(meta_out, f, indent=2, ensure_ascii=False)

    # Also copy VN_DARU_v22_Metadata.json into upstream VN-DARU-2.0/release_public/
    if os.path.isdir(os.path.join(up_d2, "release_public")):
        shutil.copy2(os.path.join(dl_dir, "VN_DARU_Metadata.json"), os.path.join(up_d2, "release_public", "VN_DARU_v22_Metadata.json"))

    wk_dt = pd.to_datetime(wk["week"])
    wk_q = wk.copy()
    wk_q["yq"] = wk_dt.dt.year.astype(str) + "Q" + wk_dt.dt.quarter.astype(str)
    q_grp = (
        wk_q.groupby("yq", as_index=False)
        .agg(
            n_weeks=("week", "count"),
            bbd=("VN_DARU", "mean"),
            dara=("VN_DARA", "mean"),
            sub_lic=("SUB_licensing_Exo", "mean"),
            sub_aml=("SUB_aml_fatf", "mean"),
            sub_tax=("SUB_tax_accounting", "mean"),
            sub_prop=("SUB_property_payment", "mean"),
        )
        .round(2)
    )
    gdelt_clean = [None if pd.isna(x) else round(float(x), 2) for x in wk["GDELT_Excl10_DARU"]]

    portal_bundle = {
        "meta": {
            **meta_out,
            "generated_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "latest_bbd": round(float(wk["VN_DARU"].iloc[-1]), 2),
            "latest_bbd_4w_ma": round(float(wk["VN_DARU"].tail(4).mean()), 2),
            "peak_week": str(wk.loc[wk["VN_DARU"].idxmax(), "week"]),
            "peak_bbd": round(float(wk["VN_DARU"].max()), 2),
            "post_law71_mean": round(float(wk[wk["week"] >= "2025-06-09"]["VN_DARU"].mean()), 2),
            "pre_law71_mean": round(float(wk[wk["week"] < "2025-06-09"]["VN_DARU"].mean()), 2),
        },
        "weekly": {
            "week": wk["week"].tolist(),
            "bbd": wk["VN_DARU"].round(2).tolist(),
            "boot_median": wk["VN_DARU_boot_median"].round(2).tolist(),
            "ci_lo": wk["VN_DARU_ci95_lo"].round(2).tolist(),
            "ci_hi": wk["VN_DARU_ci95_hi"].round(2).tolist(),
            "dara": wk["VN_DARA"].round(2).tolist(),
            "nonfin7": wk["VN_DARU_NonFin7"].round(2).tolist(),
            "gdelt_excl10": gdelt_clean,
            "daai": wk["VN_DAAI"].round(2).tolist(),
            "sub_lic": wk["SUB_licensing_Exo"].round(2).tolist(),
            "sub_aml": wk["SUB_aml_fatf"].round(2).tolist(),
            "sub_tax": wk["SUB_tax_accounting"].round(2).tolist(),
            "sub_prop": wk["SUB_property_payment"].round(2).tolist(),
            "open_q": wk["open_questions_total"].astype(int).tolist(),
            "is_provisional": wk["is_provisional"].astype(int).tolist(),
        },
        "quarterly": q_grp.to_dict(orient="records"),
        "events": [
            {"week": "2025-03-03", "code": "CT 05", "vi": "Chỉ thị 05/CT-TTg (01/03/2025): Giao BTC & NHNN trình khung thí điểm tài sản số", "en": "PM Directive 05/CT-TTg mandates MoF & SBV digital-asset pilot framework"},
            {"week": "2025-06-09", "code": "Luật 71", "vi": "Quốc hội thông qua Luật Công nghiệp Công nghệ số 71/2025/QH15 (14/06/2025)", "en": "Law No. 71/2025/QH15 enacted recognizing digital/crypto assets as civil property"},
            {"week": "2025-09-08", "code": "NQ 05", "vi": "Chính phủ ban hành Nghị quyết 05/2025/NQ-CP thí điểm thị trường tài sản mã hóa (Điều 8: vốn điều lệ VASP >=10.000 tỷ)", "en": "Resolution 05/2025/NQ-CP launches 5-year crypto pilot (Art. 8: >=10,000B VND VASP capital)"},
            {"week": "2026-01-19", "code": "QĐ 96", "vi": "Bộ Tài chính ban hành Quyết định 96/QĐ-BTC (20/01/2026) mở thủ tục tiếp nhận hồ sơ cấp phép sàn", "en": "MoF Decision 96/QD-BTC opens SSC exchange-licensing dossier intake"},
            {"week": "2026-03-23", "code": "TT 32", "vi": "Thông tư 32/2026/TT-BTC (27/03/2026) ấn định thuế TNCN 0,1% & TNDN 20% (DARA cao, DARU hạ nhiệt)", "en": "Circular 32/2026/TT-BTC clarifies 0.1% PIT & 20% CIT on crypto transfers"},
            {"week": "2026-07-13", "code": "NĐ 284", "vi": "Nghị định 284/2026/NĐ-CP (16/07/2026) quy định chế tài xử phạt vi phạm hành chính tài sản mã hóa", "en": "Decree 284/2026/ND-CP establishes administrative sanctions for crypto violations"},
        ],
        "spillovers": _load_portal_spillovers(up_d2, up_b3),
        "asean_daru": [
            {"iso": "VN", "name_vi": "Việt Nam (VN-DARU v2.2)", "name_en": "Vietnam (VN-DARU v2.2)", "regime": "Law 71/2025, Res 05/2025 & 2026 MoF Circulars", "status": "LIVE v2.2.0 (308 Complete Weeks)"},
            {"iso": "SG", "name_vi": "Singapore (SG-DARU)", "name_en": "Singapore (SG-DARU)", "regime": "MAS Payment Services Act & DTSP Framework", "status": "ASEAN-DARU Phase 2 Schema"},
            {"iso": "TH", "name_vi": "Thái Lan (TH-DARU)", "name_en": "Thailand (TH-DARU)", "regime": "SEC Royal Decree on Digital Asset Businesses", "status": "ASEAN-DARU Phase 2 Schema"},
            {"iso": "ID", "name_vi": "Indonesia (ID-DARU)", "name_en": "Indonesia (ID-DARU)", "regime": "P2SK Law Transition (Bappebti to OJK)", "status": "ASEAN-DARU Phase 2 Schema"},
            {"iso": "MY", "name_vi": "Malaysia (MY-DARU)", "name_en": "Malaysia (MY-DARU)", "regime": "SC Recognized Market Operators (DAX)", "status": "ASEAN-DARU Phase 2 Schema"},
            {"iso": "PH", "name_vi": "Philippines (PH-DARU)", "name_en": "Philippines (PH-DARU)", "regime": "BSP Circular 1108 VASP & SEC CASP Rules", "status": "ASEAN-DARU Phase 2 Schema"},
        ],
        "changelog": [
            {
                "version": "v2.2.0",
                "date": "2026-12-02",
                "title_vi": "Phiên bản v2.2: Tỷ lệ Gộp Chuẩn hóa (Mean=100), Tập Tham chiếu N=400, GDELT Khớp Tên miền & Sổ cái 19 Câu hỏi Pháp lý (gồm TT 15, TT 32, TT 41, NĐ 284/2026)",
                "title_en": "Release v2.2: Pooled-Rate Headline Index (Mean=100), N=400 Calibrated Pool, Domain-Matched GDELT Benchmark & 19-Question Legal Ledger (incl. 2026 Circulars 15, 32, 41 & Decree 284)",
                "details_vi": "Thống nhất 3.573.983 mục Sitemap trên mẫu 10 báo quốc gia được chọn (308 tuần đầy đủ); nâng chuỗi chính sang tỷ lệ gộp vật lý trên 10.000 bài báo ổn định (kèm trung vị trượt 13 tuần một phía cho thời gian thực & cờ provisional 4 tuần cuối); mở rộng kiểm toán recall 1.240 URL ngoài bộ lọc; huấn luyện phân loại đa tác vụ hiệu chuẩn Platt trên N=400 bài (0 vi phạm phân cấp DARU <= DARA \\ CrimeOnly); tích hợp 200 vòng bootstrap cụm tin toàn trình và cập nhật sổ cái 19 câu hỏi pháp lý tới tháng 11/2026.",
                "details_en": "Unified 3,573,983 sitemap entries across the selected panel of 10 national outlets (308 complete weeks); promoted pooled physical rate per 10,000 stabilized articles (Mean=100) as headline series with operational one-sided 13-week rolling median & 4-week provisional flag; expanded out-of-filter recall audit to 1,240 URLs; Platt-calibrated multi-task classifiers on N=400 articles enforcing strict post-prediction hierarchy; 200-iteration end-to-end story-cluster bootstrap; updated 19-question statutory ledger through November 2026.",
            }
        ],
    }

    bundle_path = os.path.join(data_dir, "vndaru_portal_data.json")
    js_bundle_path = os.path.join(data_dir, "vndaru_portal_data.js")
    raw_json = json.dumps(portal_bundle, separators=(",", ":"), ensure_ascii=False)
    with open(bundle_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(raw_json)
    with open(js_bundle_path, "w", encoding="utf-8", newline="\n") as f:
        f.write("window.VNDARU_DATA = " + raw_json + ";\n")

    verify_downloads_integrity(dl_dir)
    print(f"[OK] Portal v2.2.0 bundle built & verified: {bundle_path} ({len(dl_files)} checksummed files).")


if __name__ == "__main__":
    main()
