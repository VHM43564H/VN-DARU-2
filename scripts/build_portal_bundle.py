"""
VN-DARU Open Data Portal — Bundle & Frozen Model Parameter Builder
------------------------------------------------------------------
Synchronizes public CSV releases into `docs/downloads/`, exports frozen 2021-2026
Baker-Bloom-Davis scaling constants (`models/bbd_scaling_and_lexicon.json`), verifies
SHA-256 cryptographic checksums, and builds `docs/data/vndaru_portal_data.json` for
the bilingual GitHub Pages / vndaru.org interactive portal.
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
    os.makedirs(dl_dir, exist_ok=True)
    os.makedirs(data_dir, exist_ok=True)
    os.makedirs(models_dir, exist_ok=True)

    upstream_dir = os.path.abspath(os.path.join(repo_root, "..", "VN-DARU-2.0", "release_public"))
    if not args.verify_only_source and os.path.isdir(upstream_dir):
        file_map = {
            "VN_DARU_2.0_BigData_Weekly_2021_2026.csv": "VN_DARU_Weekly_Index.csv",
            "VN_DARU_2.0_10Papers_Panel_2021_2026.csv": "VN_DARU_10Papers_Panel.csv",
            "VN_DARU_2.0_Article_Manifest_Public.csv": "VN_DARU_Article_Manifest_Public.csv",
        }
        for src_name, dst_name in file_map.items():
            src_p = os.path.join(upstream_dir, src_name)
            dst_p = os.path.join(dl_dir, dst_name)
            if os.path.isfile(src_p):
                shutil.copy2(src_p, dst_p)

    wk_path = os.path.join(dl_dir, "VN_DARU_Weekly_Index.csv")
    p10_path = os.path.join(dl_dir, "VN_DARU_10Papers_Panel.csv")
    man_path = os.path.join(dl_dir, "VN_DARU_Article_Manifest_Public.csv")

    wk = pd.read_csv(wk_path)
    p10 = pd.read_csv(p10_path)
    assert int(wk.isna().sum().sum()) == 0, "Weekly CSV contains unexpected NaN values!"
    assert int(p10.isna().sum().sum()) == 0, "10-Papers Panel CSV contains unexpected NaN values!"

    # Compute exact frozen 2021-2026 (first 309 weeks) BBD scaling constants for incremental Monday updates
    base_wk = wk.iloc[:309].copy()
    base_p10 = p10.iloc[:309].copy()
    paper_params = {}
    norm_shares = []
    for p in PAPERS_10:
        tot_c = f"tot_{p}"
        reg_c = f"n_reg_{p}"
        sh = np.where(base_p10[tot_c] >= 20, 10000.0 * base_p10[reg_c] / base_p10[tot_c], np.nan)
        s_ser = pd.Series(sh)
        sd_p = float(s_ser.std(ddof=1))
        norm_shares.append(s_ser / sd_p)
        paper_params[p] = {
            "total_articles_baseline": int(base_p10[tot_c].sum()),
            "vn_reg_articles_baseline": int(base_p10[reg_c].sum()),
            "share_sd_per_10k": round(sd_p, 6),
        }

    avg_norm = pd.concat(norm_shares, axis=1).mean(axis=1)
    bbd_mean = float(avg_norm.mean())
    bbd_sd = float(avg_norm.std(ddof=1))

    sub_rate_stats = {}
    for raw_c, sub_name in [
        ("sm10_sub_property_payment", "SUB_property_payment"),
        ("sm10_sub_licensing_sandbox", "SUB_licensing_sandbox"),
        ("sm10_sub_tax_accounting", "SUB_tax_accounting"),
        ("sm10_sub_aml_fatf", "SUB_aml_fatf"),
        ("sm10_da_attention", "VN_DAAI_attention"),
        ("sm10_vn_policy_pure", "VN_DARU_PolicyPure"),
    ]:
        rate = np.where(base_wk["tot_10papers"] > 0, 10000.0 * base_wk[raw_c] / base_wk["tot_10papers"], 0.0)
        r_ser = pd.Series(rate)
        sub_rate_stats[sub_name] = {
            "raw_col": raw_c,
            "mean_per_10k": round(float(r_ser.mean()), 6),
            "sd_per_10k": round(float(r_ser.std(ddof=1)), 6),
        }

    model_cfg = {
        "brand": "VN-DARU / ASEAN-DARU",
        "baseline_freeze_window": "2021-01-04 to 2026-11-30",
        "baseline_n_weeks": 309,
        "bbd_normalization_mean_raw": round(bbd_mean, 6),
        "bbd_normalization_sd_raw": round(bbd_sd, 6),
        "papers_10_scaling": paper_params,
        "subindex_rate_scaling": sub_rate_stats,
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
        "index_family": "VN-DARU 2 (Big Data Edition)",
        "canonical_title": "VN-DARU 2 (Big Data Edition): Vietnam Digital-Asset Regulatory Uncertainty Index",
        "version": "2.0.0",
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
        "total_10paper_articles_indexed": int(wk["tot_10papers"].sum()),
        "total_bq_vn_articles_indexed": int(wk["bq_total_vn_articles"].sum()),
        "distinct_vn_domains_in_corpus": 165,
        "ml_validation": {"blind_gold_n": 240, "oof_roc_auc_vn_reg": 0.9354, "cohen_kappa": 0.6436},
        "sha256_checksums": checksums,
    }
    with open(os.path.join(dl_dir, "VN_DARU_Metadata.json"), "w", encoding="utf-8") as f:
        json.dump(meta_out, f, indent=2, ensure_ascii=False)

    # Quarterly aggregation for portal table & Policy Brief explorer
    wk_dt = pd.to_datetime(wk["week"])
    wk_q = wk.copy()
    wk_q["yq"] = wk_dt.dt.year.astype(str) + "Q" + wk_dt.dt.quarter.astype(str)
    q_grp = (
        wk_q.groupby("yq", as_index=False)
        .agg(
            n_weeks=("week", "count"),
            bbd=("VN_DARU_BBD", "mean"),
            bbd_ucry=("VN_DARU_BBD_ucry", "mean"),
            policy_pure=("VN_DARU_PolicyPure", "mean"),
            nationwide=("VN_DARU_Nationwide", "mean"),
            sub_lic=("SUB_licensing_sandbox", "mean"),
            sub_aml=("SUB_aml_fatf", "mean"),
            sub_tax=("SUB_tax_accounting", "mean"),
            sub_prop=("SUB_property_payment", "mean"),
            vn_articles=("sm10_vn_relevant", "sum"),
        )
        .round(2)
    )

    portal_bundle = {
        "meta": {
            **meta_out,
            "generated_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "latest_bbd": round(float(wk["VN_DARU_BBD"].iloc[-1]), 2),
            "latest_bbd_4w_ma": round(float(wk["VN_DARU_BBD"].tail(4).mean()), 2),
            "peak_week": str(wk.loc[wk["VN_DARU_BBD"].idxmax(), "week"]),
            "peak_bbd": round(float(wk["VN_DARU_BBD"].max()), 2),
            "post_law71_mean": round(float(wk[wk["week"] >= "2025-06-09"]["VN_DARU_BBD"].mean()), 2),
            "pre_law71_mean": round(float(wk[wk["week"] < "2025-06-09"]["VN_DARU_BBD"].mean()), 2),
        },
        "weekly": {
            "week": wk["week"].tolist(),
            "bbd": wk["VN_DARU_BBD"].round(2).tolist(),
            "bbd_ucry": wk["VN_DARU_BBD_ucry"].round(2).tolist(),
            "policy_pure": wk["VN_DARU_PolicyPure"].round(2).tolist(),
            "nationwide": wk["VN_DARU_Nationwide"].round(2).tolist(),
            "daai": wk["VN_DAAI_attention"].round(2).tolist(),
            "sub_lic": wk["SUB_licensing_sandbox"].round(2).tolist(),
            "sub_aml": wk["SUB_aml_fatf"].round(2).tolist(),
            "sub_tax": wk["SUB_tax_accounting"].round(2).tolist(),
            "sub_prop": wk["SUB_property_payment"].round(2).tolist(),
            "creating": wk["sm10_creating"].astype(int).tolist(),
            "resolving": wk["sm10_resolving"].astype(int).tolist(),
            "tot_10p": wk["tot_10papers"].astype(int).tolist(),
        },
        "quarterly": q_grp.to_dict(orient="records"),
        "events": [
            {"week": "2021-06-14", "code": "QĐ 942", "vi": "QĐ 942/QĐ-TTg: Chiến lược Chính phủ số & nghiên cứu tiền số", "en": "PM Decision 942/QD-TTg: Digital Government & virtual asset research"},
            {"week": "2024-02-26", "code": "QĐ 194", "vi": "QĐ 194/QĐ-TTg: Kế hoạch quốc gia cam kết FATF/PCRT tài sản ảo", "en": "PM Decision 194/QD-TTg: National AML/FATF Virtual Asset Action Plan"},
            {"week": "2025-03-03", "code": "CT 05", "vi": "Chỉ thị TTg 03/2025: Giao BTC & NHNN trình khung thí điểm sàn tài sản số", "en": "PM Directive (Mar 2025): Mandates MoF & SBV crypto sandbox draft"},
            {"week": "2025-06-09", "code": "Luật 71", "vi": " Quốc hội thông qua Luật Công nghiệp Công nghệ số 71/2025/QH15 & NQ 222", "en": "Law No. 71/2025/QH15 & IFC Resolution 222/2025/QH15 enacted"},
            {"week": "2025-09-08", "code": "NQ 05", "vi": "Chính phủ ban hành Nghị quyết 05/2025/NQ-CP thí điểm thị trường tài sản mã hóa (đỉnh 572,0)", "en": "Resolution 05/2025/NQ-CP launches 5-year crypto market pilot (Peak 572.0)"},
            {"week": "2026-01-19", "code": "QĐ 96", "vi": "Bộ Tài chính ban hành Quyết định 96/QĐ-BTC mở thủ tục cấp phép sàn thí điểm", "en": "MoF Decision 96/QD-BTC opens formal pilot exchange licensing procedures"},
            {"week": "2026-07-13", "code": "AML H2", "vi": "Đợt cao điểm rà soát PCRT/e-KYC & truy quét tội phạm tài sản số xuyên biên giới", "en": "Mid-2026 cross-border AML/FATF & e-KYC compliance enforcement wave"},
            {"week": "2026-10-12", "code": "Thuế Q4", "vi": "Thảo luận khung thuế chuyển nhượng tài sản mã hóa & chuẩn mực kế toán VAS", "en": "Crypto-asset transfer taxation & VAS accounting standard consultations"},
        ],
        "spillovers": [
            {"tier_vi": "1. Thị trường chung (VN-Index)", "tier_en": "1. Broad Stock Market (VN-Index)", "beta": 0.056, "se": 0.084, "bf10": 0.29, "group": "macro"},
            {"tier_vi": "2. Bluechip ngoài thí điểm (Đối chứng)", "tier_en": "2. Non-Pilot Bluechips (Control)", "beta": 0.052, "se": 0.082, "bf10": 0.28, "group": "macro"},
            {"tier_vi": "3. Rổ Tài chính HOSE (VNFIN)", "tier_en": "3. Financial Sector ETF (VNFIN)", "beta": 0.175, "se": 0.110, "bf10": 0.94, "group": "macro"},
            {"tier_vi": "4. Ngân hàng tư nhân hệ sinh thái", "tier_en": "4. Ecosystem Private Banks (TCB/MBB/VPB)", "beta": 0.190, "se": 0.088, "bf10": 2.20, "group": "macro"},
            {"tier_vi": "5. CTCK ứng viên thí điểm (Top 5)", "tier_en": "5. Pilot-Candidate Brokerages (Top 5)", "beta": 0.237, "se": 0.099, "bf10": 3.93, "group": "macro"},
            {"tier_vi": "6. Chênh lệch CTCK - Đối chứng (Chuẩn gốc)", "tier_en": "6. Brokerage-Control Spread (Baseline)", "beta": 0.244, "se": 0.086, "bf10": 10.89, "group": "spread"},
            {"tier_vi": "7. Chênh lệch CTCK - Đối chứng (PolicyPure)", "tier_en": "7. Brokerage-Control Spread (Crime-Free PolicyPure)", "beta": 0.245, "se": 0.078, "bf10": 22.53, "group": "spread"},
        ],
        "micro_highlights": {
            "n_firms": 85,
            "n_firm_weeks": 25728,
            "n_quarters": 1951,
            "twoway_fe_bf10_base": 287.1,
            "twoway_fe_bf10_165dom": 28475.6,
            "twoway_fe_bf10_policypure": 796.4,
            "broker_charter_growth_pct": 51.4,
            "control_charter_growth_pct": 5.3,
            "bank_aml_llr_bf10": 11.44,
        },
        "asean_daru": [
            {"iso": "VN", "name_vi": "Việt Nam (VN-DARU)", "name_en": "Vietnam (VN-DARU)", "regime": "Law 71/2025 & Res 05/2025 Pilot (2025–2030)", "status": "LIVE v2.0.0 (Weekly Monday Cron)"},
            {"iso": "SG", "name_vi": "Singapore (SG-DARU)", "name_en": "Singapore (SG-DARU)", "regime": "MAS Payment Services Act & DTSP Framework", "status": "ASEAN-DARU Phase 2 Schema Locked"},
            {"iso": "TH", "name_vi": "Thái Lan (TH-DARU)", "name_en": "Thailand (TH-DARU)", "regime": "SEC Royal Decree on Digital Asset Businesses", "status": "ASEAN-DARU Phase 2 Schema Locked"},
            {"iso": "ID", "name_vi": "Indonesia (ID-DARU)", "name_en": "Indonesia (ID-DARU)", "regime": "P2SK Law Transition (Bappebti to OJK 2025)", "status": "ASEAN-DARU Phase 2 Schema Locked"},
            {"iso": "MY", "name_vi": "Malaysia (MY-DARU)", "name_en": "Malaysia (MY-DARU)", "regime": "SC Recognized Market Operators (DAX/IEO)", "status": "ASEAN-DARU Phase 2 Schema Locked"},
            {"iso": "PH", "name_vi": "Philippines (PH-DARU)", "name_en": "Philippines (PH-DARU)", "regime": "BSP Circular 1108 VASP & SEC CASP Rules", "status": "ASEAN-DARU Phase 2 Schema Locked"},
        ],
        "changelog": [
            {
                "version": "v2.0.0",
                "date": "2026-12-02",
                "title_vi": "Đóng băng chuẩn Big Data đa kho lưu trữ (309 tuần) & Kích hoạt GitHub Actions Thứ Hai",
                "title_en": "Multi-Archive Big Data Baseline Freeze (309 Weeks) & Automated Monday Cron Launch",
                "details_vi": "Tích hợp 3,58 triệu bài từ XML Sitemap 10 báo chủ lực + 14,26 triệu bài GDELT toàn quốc (165 tên miền); mô hình học máy toàn văn ROC-AUC = 0,9354 loại bỏ 36,4% tin ngoại lai; kiểm định độ vững 4 trục; phát hành Policy Brief Số 01.",
                "details_en": "Integrated 3.58M articles across 10 flagship newspaper XML sitemaps + 14.26M nationwide GDELT records (165 domains); full-text ML classifier (ROC-AUC = 0.9354) purging 36.4% foreign news; 4-axis robustness verified; Policy Brief Issue 01 released.",
            }
        ],
    }

    bundle_path = os.path.join(data_dir, "vndaru_portal_data.json")
    js_bundle_path = os.path.join(data_dir, "vndaru_portal_data.js")
    raw_json = json.dumps(portal_bundle, separators=(",", ":"), ensure_ascii=False)
    with open(bundle_path, "w", encoding="utf-8") as f:
        f.write(raw_json)
    with open(js_bundle_path, "w", encoding="utf-8") as f:
        f.write("window.VNDARU_DATA = " + raw_json + ";\n")

    print(f"[OK] Portal bundle built: {bundle_path} ({os.path.getsize(bundle_path)/1024:.1f} KB)")
    print(f"[OK] Coverage: {meta_out['period_start']} .. {meta_out['period_end']} ({meta_out['n_weeks']} weeks, 0 NaNs)")
    for k, v in checksums.items():
        print(f"     SHA-256 [{k}]: {v[:24]}...")


if __name__ == "__main__":
    main()
