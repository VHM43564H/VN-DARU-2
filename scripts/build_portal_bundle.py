"""
VN-DARU Open Data Portal — v2.1.0 Bundle & Frozen Model Parameter Builder
-------------------------------------------------------------------------
Synchronizes v2.1 public CSV releases (`308` complete ISO weeks, `2021-01-04` to `2026-11-23`),
codebook, and statutory ledger into `docs/downloads/`, exports frozen Empirical-Bayes BBD
scaling constants (`models/bbd_scaling_and_lexicon.json`), verifies SHA-256 checksums, and
builds `docs/data/vndaru_portal_data.json` + `.js` for the bilingual GitHub Pages portal.
"""

import argparse
import datetime as dt
import hashlib
import json
import os
import shutil
import numpy as np
import pandas as pd

PAPERS_10 = [
    "BaoChinhPhu", "NhanDan", "CafeF", "VnEconomy", "TinNhanhCK",
    "TuoiTre", "ThanhNien", "DanTri", "VietNamNet", "VTV",
]


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--verify-only-source", action="store_true",
                        help="Build JSON bundle directly from docs/downloads/ (for GitHub Actions)")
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

    upstream_root = os.path.abspath(os.path.join(repo_root, "..", "VN-DARU-2.0"))
    upstream_rel = os.path.join(upstream_root, "release_public")
    upstream_tab = os.path.join(upstream_root, "outputs", "tables")
    if not args.verify_only_source and os.path.isdir(upstream_rel):
        copies = [
            (os.path.join(upstream_rel, "VN_DARU_v21_Weekly_308wks.csv"), os.path.join(dl_dir, "VN_DARU_v21_Weekly_308wks.csv")),
            (os.path.join(upstream_rel, "VN_DARU_v21_Weekly_308wks.csv"), os.path.join(dl_dir, "VN_DARU_Weekly_Index.csv")),
            (os.path.join(upstream_rel, "VN_DARU_v21_Monthly_2021_2026.csv"), os.path.join(dl_dir, "VN_DARU_v21_Monthly_2021_2026.csv")),
            (os.path.join(upstream_rel, "VN_DARU_v21_10Papers_Panel_308wks.csv"), os.path.join(dl_dir, "VN_DARU_v21_10Papers_Panel_308wks.csv")),
            (os.path.join(upstream_rel, "VN_DARU_v21_10Papers_Panel_308wks.csv"), os.path.join(dl_dir, "VN_DARU_10Papers_Panel.csv")),
            (os.path.join(upstream_rel, "VN_DARU_v21_Article_Manifest_Public.csv"), os.path.join(dl_dir, "VN_DARU_v21_Article_Manifest_Public.csv")),
            (os.path.join(upstream_rel, "VN_DARU_v21_Article_Manifest_Public.csv"), os.path.join(dl_dir, "VN_DARU_Article_Manifest_Public.csv")),
            (os.path.join(upstream_root, "prompts", "CODEBOOK_VN_DARU_v2_1.md"), os.path.join(prompts_dir, "CODEBOOK_VN_DARU_v2_1.md")),
            (os.path.join(upstream_tab, "tab_licensing_open_questions_ledger.csv"), os.path.join(dl_dir, "tab_licensing_open_questions_ledger.csv")),
            (os.path.join(upstream_tab, "tab_v21_exante_2024Q4_firm_classification.csv"), os.path.join(dl_dir, "tab_v21_exante_2024Q4_firm_classification.csv")),
            (os.path.join(upstream_root, "data", "processed", "dual_coder_verification_workbook_240.csv"), os.path.join(dl_dir, "dual_coder_verification_workbook_240.csv")),
        ]
        for s_p, d_p in copies:
            if os.path.isfile(s_p):
                shutil.copy2(s_p, d_p)

    wk_path = os.path.join(dl_dir, "VN_DARU_Weekly_Index.csv")
    p10_path = os.path.join(dl_dir, "VN_DARU_10Papers_Panel.csv")
    man_path = os.path.join(dl_dir, "VN_DARU_Article_Manifest_Public.csv")

    wk = pd.read_csv(wk_path)
    p10 = pd.read_csv(p10_path)

    # Compute Empirical-Bayes shrunk scaling constants on the 308-week baseline
    base_p10 = p10.iloc[:308].copy()
    raw_vars = []
    n_pos_list = []
    raw_shares_list = []
    for p in PAPERS_10:
        sh = 10000.0 * base_p10[f"daru_{p}"].values / np.maximum(base_p10[f"denom_stab_{p}"].values, 1.0)
        raw_shares_list.append(sh)
        raw_vars.append(float(np.var(sh, ddof=1)))
        n_pos_list.append(float(base_p10[f"daru_{p}"].sum()))

    mean_var = float(np.mean(raw_vars))
    kappa0 = 50.0
    paper_params = {}
    norm_mat = []
    for j, p in enumerate(PAPERS_10):
        w_j = n_pos_list[j] / (n_pos_list[j] + kappa0)
        eb_sd = float(np.sqrt(w_j * raw_vars[j] + (1.0 - w_j) * mean_var))
        norm_mat.append(raw_shares_list[j] / eb_sd)
        paper_params[p] = {
            "median_weekly_denom": round(float(base_p10[f"denom_stab_{p}"].median()), 1),
            "dara_stories_baseline": int(base_p10[f"dara_{p}"].sum()),
            "daru_stories_baseline": int(base_p10[f"daru_{p}"].sum()),
            "eb_shrunk_sd_per_10k": round(eb_sd, 6),
        }

    z_series = np.mean(np.column_stack(norm_mat), axis=1)
    bbd_mean = float(np.mean(z_series))

    model_cfg = {
        "brand": "VN-DARU / ASEAN-DARU",
        "version": "2.1.0",
        "baseline_freeze_window": "2021-01-04 to 2026-11-23",
        "baseline_n_weeks": 308,
        "eb_shrinkage_kappa0": kappa0,
        "bbd_normalization_mean_raw": round(bbd_mean, 6),
        "papers_10_scaling": paper_params,
    }
    with open(os.path.join(models_dir, "bbd_scaling_and_lexicon.json"), "w", encoding="utf-8") as f:
        json.dump(model_cfg, f, indent=2, ensure_ascii=False)

    checksums = {
        "VN_DARU_Weekly_Index.csv": sha256_file(wk_path),
        "VN_DARU_10Papers_Panel.csv": sha256_file(p10_path),
    }
    if os.path.isfile(man_path):
        checksums["VN_DARU_Article_Manifest_Public.csv"] = sha256_file(man_path)

    meta_out = {
        "index_family": "VN-DARU / ASEAN-DARU",
        "canonical_title": "VN-DARU: Vietnam Digital-Asset Regulatory Uncertainty Index (v2.1)",
        "version": "2.1.0",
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
        "total_10paper_articles_indexed": 3578216,
        "total_bq_vn_articles_indexed": 14257610,
        "nested_cv_validation": {
            "reference_n": 240,
            "vn_dara_roc_auc": 0.906,
            "vn_dara_oot_auc": 0.912,
            "vn_daru_roc_auc": 0.813,
            "vn_daru_oot_auc": 0.817,
            "licensing_roc_auc": 0.914,
            "disjoint_gdelt_monthly_r": 0.901,
        },
        "sha256_checksums": checksums,
    }
    with open(os.path.join(dl_dir, "VN_DARU_Metadata.json"), "w", encoding="utf-8") as f:
        json.dump(meta_out, f, indent=2, ensure_ascii=False)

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
            "post_law71_mean": round(float(wk[wk["week"] >= "2025-02-24"]["VN_DARU"].mean()), 2),
            "pre_law71_mean": round(float(wk[wk["week"] < "2025-02-24"]["VN_DARU"].mean()), 2),
        },
        "weekly": {
            "week": wk["week"].tolist(),
            "bbd": wk["VN_DARU"].round(2).tolist(),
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
        },
        "quarterly": q_grp.to_dict(orient="records"),
        "events": [
            {"week": "2024-11-25", "code": "DTI Draft", "vi": "Kỳ họp thứ 8 QH15 thảo luận lần đầu Dự thảo Luật Công nghiệp Công nghệ số", "en": "15th NA 8th Session first plenary reading of Draft DTI Law"},
            {"week": "2025-03-03", "code": "CT 05", "vi": "Chỉ thị 05/CT-TTg (01/03/2025): Giao BTC & NHNN trình khung thí điểm tài sản số", "en": "PM Directive 05/CT-TTg mandates MoF & SBV digital-asset pilot framework"},
            {"week": "2025-06-09", "code": "Luật 71", "vi": "Quốc hội thông qua Luật Công nghiệp Công nghệ số 71/2025/QH15 (14/06/2025)", "en": "Law No. 71/2025/QH15 enacted recognizing digital/crypto assets as civil property"},
            {"week": "2025-09-08", "code": "NQ 05", "vi": "Chính phủ ban hành Nghị quyết 05/2025/NQ-CP thí điểm thị trường tài sản mã hóa (Điều 8: vốn >=10.000 tỷ)", "en": "Resolution 05/2025/NQ-CP launches 5-year crypto pilot (Art. 8: >=10,000B VND capital)"},
            {"week": "2026-01-19", "code": "QĐ 96", "vi": "Bộ Tài chính ban hành Quyết định 96/QĐ-BTC (20/01/2026) mở thủ tục tiếp nhận hồ sơ cấp phép sàn", "en": "MoF Decision 96/QD-BTC opens SSC exchange-licensing dossier intake"},
        ],
        "spillovers": [
            {"tier_vi": "1. Thị trường chung VN-Index (TOST p=0,044)", "tier_en": "1. Broad VN-Index (TOST equiv. p=0.044)", "beta": 0.035, "se": 0.097, "bf10": 0.12, "group": "macro"},
            {"tier_vi": "2. Giả dược Phi tài chính Beta cao (85 DN)", "tier_en": "2. High-Beta Non-Financial Placebo (85 Firms)", "beta": -0.000, "se": 0.015, "bf10": 0.12, "group": "panel"},
            {"tier_vi": "3. Panel 85 DN: Exo-Lic × Đủ chuẩn NQ 05", "tier_en": "3. 85-Firm Panel: Exo-Lic × Ex-Ante Eligible", "beta": 0.038, "se": 0.012, "bf10": 12.38, "group": "panel"},
            {"tier_vi": "4. Panel 85 DN (Bỏ tuần NQ 05 2025-09-08)", "tier_en": "4. 85-Firm Panel (Excl. Res 05 Week 2025-09-08)", "beta": 0.041, "se": 0.013, "bf10": 11.52, "group": "panel"},
            {"tier_vi": "5. Chênh lệch Tuần CTCK - ĐC (Cấp phép Ngoại sinh)", "tier_en": "5. Weekly Brokerage-Control Spread (Exo-Lic)", "beta": 0.250, "se": 0.094, "bf10": 2.99, "group": "spread"},
            {"tier_vi": "6. Chênh lệch Tuần (+ Kiểm soát Thanh khoản VNI)", "tier_en": "6. Weekly Spread (+ VNI RV & Turnover Controls)", "beta": 0.162, "se": 0.082, "bf10": 0.73, "group": "spread"},
        ],
        "asean_daru": [
            {"iso": "VN", "name_vi": "Việt Nam (VN-DARU v2.1)", "name_en": "Vietnam (VN-DARU v2.1)", "regime": "Law 71/2025 & Res 05/2025 Pilot (2025–2030)", "status": "LIVE v2.1.0 (308 Complete Weeks)"},
            {"iso": "SG", "name_vi": "Singapore (SG-DARU)", "name_en": "Singapore (SG-DARU)", "regime": "MAS Payment Services Act & DTSP Framework", "status": "ASEAN-DARU Phase 2 Schema"},
            {"iso": "TH", "name_vi": "Thái Lan (TH-DARU)", "name_en": "Thailand (TH-DARU)", "regime": "SEC Royal Decree on Digital Asset Businesses", "status": "ASEAN-DARU Phase 2 Schema"},
            {"iso": "ID", "name_vi": "Indonesia (ID-DARU)", "name_en": "Indonesia (ID-DARU)", "regime": "P2SK Law Transition (Bappebti to OJK)", "status": "ASEAN-DARU Phase 2 Schema"},
            {"iso": "MY", "name_vi": "Malaysia (MY-DARU)", "name_en": "Malaysia (MY-DARU)", "regime": "SC Recognized Market Operators (DAX)", "status": "ASEAN-DARU Phase 2 Schema"},
            {"iso": "PH", "name_vi": "Philippines (PH-DARU)", "name_en": "Philippines (PH-DARU)", "regime": "BSP Circular 1108 VASP & SEC CASP Rules", "status": "ASEAN-DARU Phase 2 Schema"},
        ],
        "changelog": [
            {
                "version": "v2.1.0",
                "date": "2026-12-02",
                "title_vi": "Nâng cấp Định lượng Toàn diện v2.1: Tách VN-DARU (D×R×U) & VN-DARA, Co giãn Empirical-Bayes, Dải Tin cậy Bootstrap & Sổ cái Pháp luật 14 Câu hỏi",
                "title_en": "Comprehensive Quantitative Upgrade v2.1: Strict VN-DARU (D×R×U) vs. VN-DARA, Empirical-Bayes Shrinkage, Bootstrap 95% CIs & 14-Question Legal Ledger",
                "details_vi": "Chuẩn hóa 308 tuần ISO đầy đủ (2021-01-04 đến 2026-11-23); ổn định mẫu số Sitemap trung vị trượt 13 tuần; kiểm toán recall ngoài bộ lọc (397 URL); kiểm định chéo lồng nhau 5-fold theo cụm tin & kiểm định ngoại mẫu 2025–2026 (OOT AUC = 0,912 / 0,817); đối chiếu GDELT độc lập không trùng 10 báo (r = 0,901 theo tháng); lọc tên 85 doanh nghiệp khỏi chỉ số cấp phép ngoại sinh (SUB_licensing_Exo) với sai số chuẩn cụm hai chiều.",
                "details_en": "Standardized to 308 complete ISO weeks (2021-01-04 to 2026-11-23); 13-week rolling-median sitemap denominator stabilization; 397-URL out-of-filter recall audit; 5-fold story-grouped nested CV & 2025–2026 out-of-time validation (OOT AUC = 0.912 / 0.817); strictly disjoint non-10-paper GDELT benchmark (monthly r = 0.901); firm-purged exogenous licensing sub-index (SUB_licensing_Exo) evaluated under two-way clustered standard errors.",
            },
            {
                "version": "v2.0.0",
                "date": "2026-12-02",
                "title_vi": "Khởi tạo Hạ tầng Đa kho lưu trữ & GitHub Actions Thứ Hai",
                "title_en": "Initial Multi-Archive Infrastructure & Monday GitHub Actions Cron",
                "details_vi": "Thiết lập kho lưu trữ kép 10 báo XML Sitemap (3,58M URL) + GDELT BigQuery (14,26M bản ghi) và tự động hóa cập nhật sáng Thứ Hai.",
                "details_en": "Initial dual-archive harvest across 10 national newspaper sitemaps (3.58M URLs) + GDELT BigQuery (14.26M records) and automated Monday workflow.",
            },
        ],
    }

    bundle_path = os.path.join(data_dir, "vndaru_portal_data.json")
    js_bundle_path = os.path.join(data_dir, "vndaru_portal_data.js")
    raw_json = json.dumps(portal_bundle, separators=(",", ":"), ensure_ascii=False)
    with open(bundle_path, "w", encoding="utf-8") as f:
        f.write(raw_json)
    with open(js_bundle_path, "w", encoding="utf-8") as f:
        f.write("window.VNDARU_DATA = " + raw_json + ";\n")

    print(f"[OK] Portal v2.1.0 bundle built: {bundle_path} ({os.path.getsize(bundle_path)/1024:.1f} KB)")
    print(f"[OK] Coverage: {meta_out['period_start']} .. {meta_out['period_end']} ({meta_out['n_weeks']} complete weeks)")
    for k, v in checksums.items():
        print(f"     SHA-256 [{k}]: {v[:24]}...")


if __name__ == "__main__":
    main()
