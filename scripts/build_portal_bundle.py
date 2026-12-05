"""
VN-DARU Open Data Portal — v2.3.0 Bayesian Measurement-Error Bundle & SHA-256 Verifier
--------------------------------------------------------------------------------------
Implements Round-3 Bayesian Overhaul (`Sections 4.3, 6.1–6.5`, Checklist Items `8, 17`):
  1. Copies `v2.3` measurement-error-corrected CSV releases (`VN_DARU_v23_Weekly_308wks.csv`,
     `VN_DARU_v23_Monthly_2021_2026.csv`), removes deprecated `VN_DARU_e2e_ci95_*` bootstrap
     columns/files (`Item 8`), copies two-phase human validation workbooks/tables, and mirrors
     all `.nc` `InferenceData` posteriors into `VN-DARU-2/outputs/posteriors/` (`Item 17`).
  2. Automatically scans EVERY file in `docs/downloads/` (excluding `VN_DARU_Metadata.json`)
     to record exact `bytes` and `sha256` hashes in `VN_DARU_Metadata.json`.
  3. Enforces `--verify-checksums` gate in CI: verifies SHA-256 + byte lengths, zero copyrighted
     prose columns (`title`, `lead`, `body`), and zero deprecated `VN_DARU_e2e_ci95_*` columns.
"""

import argparse
import datetime as dt
import hashlib
import json
import os
import shutil
import subprocess
import sys
import numpy as np
import pandas as pd
from scipy.stats import gamma as sp_gamma


def _load_portal_spillovers(up_d2: str, up_b3: str) -> list[dict]:
    """Reads exact v2.3 Bayesian posterior medians, SDs, P(direction), and P(|beta|<ROPE)."""
    p_h3 = os.path.join(up_d2, "outputs", "tables", "tab_v23_h3_portfolio_bayes.csv")
    p_pa = os.path.join(up_b3, "outputs", "tables", "tab_b3_v23_panelA_bayes.csv")
    if os.path.isfile(p_h3) and os.path.isfile(p_pa):
        dh3 = pd.read_csv(p_h3)
        dpa = pd.read_csv(p_pa)

        def _sd_from_eti(eti_s: str) -> float:
            nums = [float(x.strip(" []%+p")) for x in str(eti_s).replace("[", "").replace("]", "").split(",")]
            return round((nums[1] - nums[0]) / 3.92, 4)

        r_vni = dh3[dh3["Model_Specification"].str.contains("Observed Firm-Excluded", regex=False)].iloc[0]
        r_sp = dh3[dh3["Model_Specification"].str.contains("Spread on Observed Firm-Excluded", regex=False)].iloc[0]
        r_sp_drop = dh3[dh3["Model_Specification"].str.contains("Observed Lic (Excl.", regex=False)].iloc[0]
        r_pa_exp = dpa.iloc[0]
        r_pa_cont = dpa.iloc[1]
        r_pa_pl = dpa.iloc[5]
        return [
            {
                "tier_vi": f"1. Thị trường chung VN-Index (ROPE ±0,10 SD={r_vni['P_in_ROPE_010']:.2f}; ±0,20={r_vni['P_in_ROPE_020']:.2f})",
                "tier_en": f"1. Aggregate VN-Index (ROPE ±0.10 SD={r_vni['P_in_ROPE_010']:.2f}; ±0.20={r_vni['P_in_ROPE_020']:.2f})",
                "beta": float(r_vni["Posterior_Median_SD"]),
                "se": _sd_from_eti(r_vni["ETI95_SD"]),
                "p_dir": float(r_vni["P_Beta_gt_0"]),
                "p_rope": float(r_vni["P_in_ROPE_010"]),
                "group": "macro",
            },
            {
                "tier_vi": f"2. Giả dược Phi tài chính Beta cao (P(|β|<0.10 SD)={r_pa_pl['P_in_ROPE_010']:.2f})",
                "tier_en": f"2. High-Beta Non-Financial Placebo (P(|β|<0.10 SD)={r_pa_pl['P_in_ROPE_010']:.2f})",
                "beta": float(r_pa_pl["Posterior_Median_SD"]),
                "se": _sd_from_eti(r_pa_pl["ETI95_SD"]),
                "p_dir": float(r_pa_pl["P_Beta_gt_0"]),
                "p_rope": float(r_pa_pl["P_in_ROPE_010"]),
                "group": "panel",
            },
            {
                "tier_vi": f"3. Panel 85 DN: Cấp phép (ME) × Vượt ngưỡng Vốn (P(>0)={r_pa_exp['P_Beta_gt_0']:.3f})",
                "tier_en": f"3. 85-Firm Panel: ME Lic × Capacity Threshold (P(>0)={r_pa_exp['P_Beta_gt_0']:.3f})",
                "beta": float(r_pa_exp["Posterior_Median_SD"]),
                "se": _sd_from_eti(r_pa_exp["ETI95_SD"]),
                "p_dir": float(r_pa_exp["P_Beta_gt_0"]),
                "p_rope": float(r_pa_exp["P_in_ROPE_010"]),
                "group": "panel",
            },
            {
                "tier_vi": f"4. Panel 85 DN: Quy mô Vốn Liên tục ln(Equity) (P(|β|<0.10)={r_pa_cont['P_in_ROPE_010']:.2f})",
                "tier_en": f"4. 85-Firm Panel: Continuous ln(Equity) Gradient (P(|β|<0.10)={r_pa_cont['P_in_ROPE_010']:.2f})",
                "beta": float(r_pa_cont["Posterior_Median_SD"]),
                "se": _sd_from_eti(r_pa_cont["ETI95_SD"]),
                "p_dir": float(r_pa_cont["P_Beta_gt_0"]),
                "p_rope": float(r_pa_cont["P_in_ROPE_010"]),
                "group": "panel",
            },
            {
                "tier_vi": f"5. Chênh lệch Danh mục CTCK - ĐC (95 tuần Obs Lic, P(>0)={r_sp['P_Beta_gt_0']:.3f})",
                "tier_en": f"5. Brokerage-Control Spread (95w Obs Lic, P(>0)={r_sp['P_Beta_gt_0']:.3f})",
                "beta": float(r_sp["Posterior_Median_SD"]),
                "se": _sd_from_eti(r_sp["ETI95_SD"]),
                "p_dir": float(r_sp["P_Beta_gt_0"]),
                "p_rope": float(r_sp["P_in_ROPE_010"]),
                "group": "spread",
            },
            {
                "tier_vi": f"6. Chênh lệch Danh mục (Bỏ tuần NQ 05 2025-09-08, P(>0)={r_sp_drop['P_Beta_gt_0']:.2f})",
                "tier_en": f"6. Brokerage-Control Spread (Excl. 2025-09-08, P(>0)={r_sp_drop['P_Beta_gt_0']:.2f})",
                "beta": float(r_sp_drop["Posterior_Median_SD"]),
                "se": _sd_from_eti(r_sp_drop["ETI95_SD"]),
                "p_dir": float(r_sp_drop["P_Beta_gt_0"]),
                "p_rope": float(r_sp_drop["P_in_ROPE_010"]),
                "group": "spread",
            },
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
    """Strict F2, F3 & Item 8 CI gate: verifies SHA-256 + byte size, 0 prose leaks, & 0 e2e bootstrap columns."""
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
            cols_orig = set(pd.read_csv(fp, nrows=1).columns)
            cols_low = {c.lower() for c in cols_orig}
            leaked = cols_low & {"title", "lead", "body"}
            if leaked:
                errors.append(f"F3 Copyright guard triggered on {fn}: forbidden prose columns {leaked}")
            dep_e2e = cols_orig & {"VN_DARU_e2e_ci95_lo", "VN_DARU_e2e_ci95_hi", "VN_DARU_boot_median", "VN_DARA_boot_median", "VN_DARU_post_median"}
            if dep_e2e:
                errors.append(f"Item 7/8/A1 guard triggered on {fn}: deprecated columns {dep_e2e}")
            if fn in {"VN_DARU_v23_Weekly_308wks.csv", "VN_DARU_Weekly_Index.csv"}:
                df_chk = pd.read_csv(fp, nrows=308)
                m_u = float(df_chk["VN_DARU"].dropna().mean())
                if abs(m_u - 100.0) > 0.05:
                    errors.append(f"Issue 5 Mean=100 guard triggered on {fn}: mean(VN_DARU)={m_u:.4f} != 100.0")
                if "VN_DARU_raw_pooled" in df_chk.columns:
                    max_d = float((df_chk["VN_DARU"] - df_chk["VN_DARU_raw_pooled"]).abs().max())
                    if max_d > 0.01:
                        errors.append(f"Item A1 Observed-Primary guard triggered on {fn}: max|VN_DARU - VN_DARU_raw_pooled|={max_d:.4f}")

    if errors:
        for e in errors:
            print(f"[VERIFY ERROR] {e}", file=sys.stderr)
        sys.exit(1)
    print(f"[VERIFY PASS] All {len(actual_files)} files in docs/downloads/ match exact SHA-256, byte size, zero-prose & v2.3 ME guards.")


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
    repo_post_dir = os.path.join(repo_root, "outputs", "posteriors")
    os.makedirs(dl_dir, exist_ok=True)
    os.makedirs(data_dir, exist_ok=True)
    os.makedirs(models_dir, exist_ok=True)
    os.makedirs(prompts_dir, exist_ok=True)
    os.makedirs(repo_post_dir, exist_ok=True)

    if args.verify_checksums:
        verify_downloads_integrity(dl_dir)
        return

    up_d2 = os.path.abspath(os.path.join(repo_root, "..", "VN-DARU-2.0"))
    up_b3 = os.path.abspath(os.path.join(repo_root, "..", "VN-DARU-Branch3-Micro"))

    if not args.verify_only_source and os.path.isdir(up_d2):
        corp_v22 = os.path.join(up_d2, "data", "processed", "corpus_v22_calibrated.csv")
        man_rel = os.path.join(up_d2, "release_public", "VN_DARU_v23_Article_Manifest_Public.csv")
        if os.path.isfile(corp_v22):
            build_copyright_safe_manifest(corp_v22, man_rel)

        # Remove stale v2.1 & v2.2 files and deprecated bootstrap tables (`Item 8`)
        for old_fn in [
            "VN_DARU_v21_Weekly_308wks.csv",
            "VN_DARU_v21_Monthly_2021_2026.csv",
            "VN_DARU_v21_10Papers_Panel_308wks.csv",
            "VN_DARU_v21_Article_Manifest_Public.csv",
            "VN_DARU_v22_Weekly_308wks.csv",
            "VN_DARU_v22_Monthly_2021_2026.csv",
            "VN_DARU_v22_10Papers_Panel_308wks.csv",
            "VN_DARU_v22_Article_Manifest_Public.csv",
            "tab_v21_exante_2024Q4_firm_classification.csv",
            "tab_v22_end_to_end_bootstrap_200.csv",
            "tab_v23_end_to_end_bootstrap_200.csv",
            "dual_coder_verification_workbook_240.csv",
            "tab_v23_recall_gdelt_capture_recapture.csv",
            "tab_v23_gdelt_overlap_benchmark.csv",
        ]:
            old_p = os.path.join(dl_dir, old_fn)
            if os.path.isfile(old_p):
                os.remove(old_p)

        # Update scaling constants JSON with v2.3.2 DARA-conditioned ME Beta prior hyperparameters
        me_json_p = os.path.join(up_d2, "data", "processed", "v23_me_priors.json")
        sc_json_p = os.path.join(up_d2, "data", "processed", "v22_scaling_constants.json")
        if os.path.isfile(sc_json_p) and os.path.isfile(me_json_p):
            sc_obj = json.load(open(sc_json_p, "r", encoding="utf-8"))
            me_obj = json.load(open(me_json_p, "r", encoding="utf-8"))
            sc_obj["me_a_se"] = me_obj["primary_beta_priors"]["a_se"]
            sc_obj["me_b_se"] = me_obj["primary_beta_priors"]["b_se"]
            sc_obj["me_a_g"] = me_obj["primary_beta_priors"]["a_g"]
            sc_obj["me_b_g"] = me_obj["primary_beta_priors"]["b_g"]
            with open(sc_json_p, "w", encoding="utf-8", newline="\n") as f_sc:
                json.dump(sc_obj, f_sc, indent=2)

        copies = [
            (os.path.join(up_d2, "release_public", "VN_DARU_v23_Weekly_308wks.csv"), os.path.join(dl_dir, "VN_DARU_v23_Weekly_308wks.csv")),
            (os.path.join(up_d2, "release_public", "VN_DARU_v23_Weekly_308wks.csv"), os.path.join(dl_dir, "VN_DARU_Weekly_Index.csv")),
            (os.path.join(up_d2, "release_public", "VN_DARU_v23_Monthly_2021_2026.csv"), os.path.join(dl_dir, "VN_DARU_v23_Monthly_2021_2026.csv")),
            (os.path.join(up_d2, "release_public", "VN_DARU_v22_10Papers_Panel_308wks.csv"), os.path.join(dl_dir, "VN_DARU_v23_10Papers_Panel_308wks.csv")),
            (os.path.join(up_d2, "release_public", "VN_DARU_v22_10Papers_Panel_308wks.csv"), os.path.join(dl_dir, "VN_DARU_10Papers_Panel.csv")),
            (man_rel, os.path.join(dl_dir, "VN_DARU_v23_Article_Manifest_Public.csv")),
            (man_rel, os.path.join(dl_dir, "VN_DARU_Article_Manifest_Public.csv")),
            (os.path.join(up_d2, "data", "processed", "workbook_400_public_sanitized.csv"), os.path.join(dl_dir, "workbook_400_public_sanitized.csv")),
            (os.path.join(up_d2, "data", "human_audit_v23", "prefilled_150_ai_suggestions.csv"), os.path.join(dl_dir, "prefilled_150_ai_suggestions.csv")),
            (os.path.join(up_d2, "data", "human_audit_v23", "completed_human_150_adjudicated.csv"), os.path.join(dl_dir, "completed_human_150_adjudicated.csv")),
            (os.path.join(up_d2, "outputs", "tables", "tab_v23_coauthor_19_adjudications.csv"), os.path.join(dl_dir, "tab_v23_coauthor_19_adjudications.csv")),
            (os.path.join(up_d2, "outputs", "tables", "tab_v23_loao_sensitivity_150.csv"), os.path.join(dl_dir, "tab_v23_loao_sensitivity_150.csv")),
            (os.path.join(up_d2, "outputs", "tables", "tab_v23_human_validation.csv"), os.path.join(dl_dir, "tab_v23_human_validation.csv")),
            (os.path.join(up_d2, "outputs", "tables", "tab_v23_oof_vs_llm_reference_400.csv"), os.path.join(dl_dir, "tab_v23_oof_vs_llm_reference_400.csv")),
            (os.path.join(up_d2, "outputs", "tables", "tab_v23_two_phase_sampling_weights_150.csv"), os.path.join(dl_dir, "tab_v23_two_phase_sampling_weights_150.csv")),
            (os.path.join(up_d2, "outputs", "tables", "tab_v23_recall_targeted_econ_law_tech.csv"), os.path.join(dl_dir, "tab_v23_recall_targeted_econ_law_tech.csv")),
            (os.path.join(up_d2, "outputs", "tables", "tab_v23_recall_prior_pooling_sensitivity.csv"), os.path.join(dl_dir, "tab_v23_recall_prior_pooling_sensitivity.csv")),
            (os.path.join(up_d2, "outputs", "tables", "tab_v23_sitemap_coverage_vs_gdelt.csv"), os.path.join(dl_dir, "tab_v23_sitemap_coverage_vs_gdelt.csv")),
            (os.path.join(up_d2, "outputs", "tables", "tab_v23_conditional_share_pi_bayes.csv"), os.path.join(dl_dir, "tab_v23_conditional_share_pi_bayes.csv")),
            (os.path.join(up_d2, "outputs", "tables", "tab_v23_conditional_share_by_tier.csv"), os.path.join(dl_dir, "tab_v23_conditional_share_by_tier.csv")),
            (os.path.join(up_d2, "outputs", "tables", "tab_v23_ledger_dynamic_bayes.csv"), os.path.join(dl_dir, "tab_v23_ledger_dynamic_bayes.csv")),
            (os.path.join(up_d2, "outputs", "tables", "tab_v23_post_apr2026_divergence.csv"), os.path.join(dl_dir, "tab_v23_post_apr2026_divergence.csv")),
            (os.path.join(up_d2, "outputs", "tables", "tab_v23_pre_analysis_deviations.csv"), os.path.join(dl_dir, "tab_v23_pre_analysis_deviations.csv")),
            (os.path.join(up_d2, "outputs", "tables", "tab_licensing_open_questions_ledger.csv"), os.path.join(dl_dir, "tab_licensing_open_questions_ledger.csv")),
            (os.path.join(up_d2, "outputs", "tables", "tab_statutory_calendar_official.csv"), os.path.join(dl_dir, "tab_statutory_calendar_official.csv")),
            (os.path.join(up_b3, "outputs", "tables", "tab_b3_v22_firm_consortium_dossiers_85.csv"), os.path.join(dl_dir, "tab_b3_v22_firm_consortium_dossiers_85.csv")),
            (os.path.join(up_d2, "prompts", "CODEBOOK_VN_DARU_v2_2.md"), os.path.join(prompts_dir, "CODEBOOK_VN_DARU_v2_2.md")),
            (os.path.join(up_d2, "data", "processed", "v22_multitask_models.pkl"), os.path.join(models_dir, "v22_multitask_models.pkl")),
            (os.path.join(up_d2, "data", "processed", "v22_scaling_constants.json"), os.path.join(models_dir, "v22_scaling_constants.json")),
            (os.path.join(up_d2, "data", "processed", "v23_me_priors.json"), os.path.join(models_dir, "v23_me_priors.json")),
        ]
        for s_p, d_p in copies:
            if os.path.isfile(s_p):
                shutil.copy2(s_p, d_p)

        # Mirror all primary `.nc` posteriors (`<50 MB`, excluding `_cache_*`) into `VN-DARU-2/outputs/posteriors/` (`Item 17`)
        for src_post in [os.path.join(up_d2, "outputs", "posteriors"), os.path.join(up_b3, "outputs", "posteriors")]:
            if os.path.isdir(src_post):
                for fn_nc in sorted(os.listdir(src_post)):
                    if fn_nc.endswith(".nc") and not fn_nc.startswith("_cache_"):
                        fp_nc = os.path.join(src_post, fn_nc)
                        if os.path.getsize(fp_nc) < 50 * 1024 * 1024:
                            shutil.copy2(fp_nc, os.path.join(repo_post_dir, fn_nc))

    wk = pd.read_csv(os.path.join(dl_dir, "VN_DARU_Weekly_Index.csv"))

    cv_meta = {
        "llm_training_pool_n": 400,
        "two_phase_human_validation_n": 150,
        "two_phase_strata": "60/60 LLM DARU=1; 50/109 LLM DARA=1 & DARU=0; 40/231 LLM DARA=0",
        "deduplicated_10outlet_candidates_C_sum": 12898,
        "predicted_10outlet_dara_D_sum": 2943,
        "sitemap_10domain_coverage_on_slug_gdelt_daru_pct": 80.7,
        "domain_matched_gdelt_weekly_n": 301,
        "domain_matched_gdelt_missing_weeks": ["2022-10-31", "2023-03-20", "2023-03-27", "2023-04-03", "2023-04-10", "2025-06-16", "2025-06-23"],
        "domain_matched_gdelt_weekly_r": 0.702,
        "domain_matched_gdelt_monthly_r": 0.885,
        "statutory_ledger_monthly_r": 0.716,
    }
    hv_p = os.path.join(up_d2, "outputs", "tables", "tab_v23_human_validation.csv")
    if os.path.isfile(hv_p):
        hv_df = pd.read_csv(hv_p)
        col_st = "Benchmark_Status" if "Benchmark_Status" in hv_df.columns else "Validation_Status"
        cv_meta["validation_status"] = str(hv_df[col_st].iloc[0])
        r_u = hv_df[hv_df["Task_Code"] == "3_is_vn_strict_u"].iloc[0]
        if "Human_Human_Alpha_150" in hv_df.columns and pd.notna(r_u["Human_Human_Alpha_150"]):
            cv_meta["coauthor_alpha_150_daru"] = round(float(r_u["Human_Human_Alpha_150"]), 4)
        cv_meta["stream10_precision_daru"] = round(float(r_u["Stream10_Precision_Med"]), 3)
        cv_meta["stream10_se_daru"] = round(float(r_u["Stream10_Se_Recall_Med"]), 3)
        cv_meta["stream10_g_per_dara"] = round(float(r_u["Stream10_g_per_DARA_Med"]), 4)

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
        "canonical_title": "VN-DARU and VN-DARA: Weekly and Monthly Indices of Digital-Asset Regulatory Uncertainty and Regulatory Attention in Vietnam, 2021-2026 (Release v2.3.5)",
        "version": "2.3.5",
        "method_version": "v2.3.5-obs-primary",
        "authors": [
            {"name": "Huynh Tan Toi", "affiliation": "Agribank, Ho Chi Minh City, Vietnam", "email": "Huynhtantoi.law@gmail.com", "orcid": "0009-0008-2542-6645"},
            {"name": "Tran Thi My Huong", "affiliation": "Faculty of Economic Law, Banking University of Ho Chi Minh City, Vietnam", "email": "Huongttm@hub.edu.vn", "orcid": "0009-0000-8579-680X", "corresponding": True},
        ],
        "license": "CC-BY-4.0",
        "portal_url": "https://vhm43564h.github.io/VN-DARU-2/",
        "repo_url": "https://github.com/VHM43564H/VN-DARU-2",
        "pre_analysis_plan": "ANALYSIS_PLAN_v23_Bayes.md",
        "period_start": str(wk["week"].iloc[0]),
        "period_end": str(wk["week"].iloc[-1]),
        "n_weeks": int(len(wk)),
        "baseline_308wk_10outlet_sitemap_items": 3573983,
        "baseline_308wk_bq_vn_articles": 13772017,
        "selected_panel_note": "Selected panel of 10 national Vietnamese outlets (BaoChinhPhu, NhanDan, CafeF, VnEconomy, TinNhanhCK, TuoiTre, ThanhNien, DanTri, VietNamNet, VTV)",
        "validation_summary": cv_meta,
        "sha256_checksums": checksums,
        "files": files_arr,
    }
    with open(os.path.join(dl_dir, "VN_DARU_Metadata.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(meta_out, f, indent=2, ensure_ascii=False)

    if os.path.isdir(os.path.join(up_d2, "release_public")):
        shutil.copy2(os.path.join(dl_dir, "VN_DARU_Metadata.json"), os.path.join(up_d2, "release_public", "VN_DARU_v23_Metadata.json"))

    # Auto-generate exact file-dimensions LaTeX table for Paper 1B directly from `docs/downloads/` (`Item 4.4`)
    p1b_dir = os.path.join(up_d2, "manuscripts", "Paper1B_DataInBrief")
    if os.path.isdir(p1b_dir):
        core_specs = [
            ("VN_DARU_v23_Weekly_308wks.csv", "Master weekly index panel (alias \\texttt{VN\\_DARU\\_Weekly\\_Index.csv})"),
            ("VN_DARU_v23_Monthly_2021_2026.csv", "Calendar-month index panel (\\texttt{2021-01} to \\texttt{2026-11})"),
            ("VN_DARU_v23_10Papers_Panel_308wks.csv", "10-outlet weekly counts and denominators (alias \\texttt{VN\\_DARU\\_10Papers\\_Panel.csv})"),
            ("VN_DARU_v23_Article_Manifest_Public.csv", "Public candidate-URL manifest, prose-free (alias \\texttt{VN\\_DARU\\_Article\\_Manifest\\_Public.csv})"),
            ("workbook_400_public_sanitized.csv", "Sanitized $N=400$ LLM training workbook (prose-free)"),
            ("prefilled_150_ai_suggestions.csv", "AI pre-filled provisional labels ($N=150$, prose-free)"),
            ("completed_human_150_adjudicated.csv", "Co-author-reviewed and adjudicated reference labels ($N=150$, prose-free)"),
            ("tab_v23_coauthor_19_adjudications.csv", "Itemized log of 19 co-author disagreements and resolutions"),
            ("tab_v23_loao_sensitivity_150.csv", "Leave-one-article-out sensitivity check ($150$ iterations)"),
            ("tab_v23_human_validation.csv", "Out-of-fold classifier metrics against $N=150$ reviewed labels"),
            ("tab_v23_oof_vs_llm_reference_400.csv", "Out-of-fold classifier metrics against $N=400$ LLM training labels"),
            ("tab_v23_recall_prior_pooling_sensitivity.csv", "HTML URL-slug recall posteriors across prior and pooling choices"),
            ("tab_v23_sitemap_coverage_vs_gdelt.csv", "10-domain XML sitemap completeness on slug-matched GDELT articles"),
            ("tab_licensing_open_questions_ledger.csv", "Ledger of 19 statutory questions with open/partial/resolved dates"),
            ("tab_statutory_calendar_official.csv", "Chronology of 16 official legal instruments (2021--2026)"),
        ]
        tex_lines = [
            "% Auto-generated by VN-DARU-2/scripts/build_portal_bundle.py directly from docs/downloads/ files",
            "\\begin{table}[htbp]",
            "\\centering",
            "\\scriptsize",
            "\\begin{threeparttable}",
            "\\setlength{\\tabcolsep}{3.5pt}",
            "\\caption{Exact Dimensions and Byte Sizes of Primary Release CSV Files in \\texttt{docs/downloads/} (Auto-Generated from Release Files)}",
            "\\label{tab:file_dims}",
            "\\begin{tabularx}{\\textwidth}{lrr>{\\raggedright\\arraybackslash}X}",
            "\\toprule",
            "Release File Name & Rows $\\times$ Cols & Bytes & Contents \\\\",
            "\\midrule",
        ]
        for fn_c, desc_c in core_specs:
            fp_c = os.path.join(dl_dir, fn_c)
            if os.path.isfile(fp_c):
                df_h = pd.read_csv(fp_c, nrows=2)
                n_r = sum(1 for _ in open(fp_c, "r", encoding="utf-8")) - 1
                n_c = len(df_h.columns)
                bz_c = os.path.getsize(fp_c)
                fn_tex = fn_c.replace("_", "\\_")
                tex_lines.append(f"\\texttt{{{fn_tex}}} & ${n_r:,} \\times {n_c}$ & {bz_c:,} & {desc_c} \\\\")
        tex_lines.extend([
            "\\bottomrule",
            "\\end{tabularx}",
            "\\begin{tablenotes}[flushleft]",
            "\\footnotesize",
            "\\item \\textit{Notes:} Generated programmatically by \\path{scripts/build_portal_bundle.py} at bundle build time; SHA-256 hashes for all files in \\texttt{docs/downloads/} are recorded in \\texttt{VN\\_DARU\\_Metadata.json}.",
            "\\end{tablenotes}",
            "\\end{threeparttable}",
            "\\end{table}",
        ])
        with open(os.path.join(p1b_dir, "tab_release_file_dimensions.tex"), "w", encoding="utf-8", newline="\n") as f_td:
            f_td.write("\n".join(tex_lines) + "\n")

    wk_dt = pd.to_datetime(wk["week"])
    wk_q = wk.copy()
    wk_q["active_daru"] = wk_q["VN_DARU"].where(wk_q["VN_DARU"].notna(), wk_q["VN_DARU_Realtime_OneSided"])
    wk_q["yq"] = wk_dt.dt.year.astype(str) + "Q" + wk_dt.dt.quarter.astype(str)
    lic_col = "SUB_licensing_Exo"
    q_grp = (
        wk_q.groupby("yq", as_index=False)
        .agg(
            n_weeks=("week", "count"),
            bbd=("active_daru", "mean"),
            dara=("VN_DARA", "mean"),
            sub_lic=(lic_col, "mean"),
            sub_aml=("SUB_aml_fatf", "mean"),
            sub_tax=("SUB_tax_accounting", "mean"),
            sub_prop=("SUB_property_payment", "mean"),
        )
        .round(2)
    )
    gdelt_clean = [None if pd.isna(x) else round(float(x), 2) for x in wk["GDELT_Excl10_DARU"]]

    def _clean_num_list(s: pd.Series, ndig: int = 2) -> list:
        return [None if pd.isna(v) else round(float(v), ndig) for v in s]

    sc_cfg_p = os.path.join(models_dir, "v22_scaling_constants.json")
    mu_u_cfg = float(json.load(open(sc_cfg_p, "r", encoding="utf-8"))["mu_rate_daru_per10k"]) if os.path.isfile(sc_cfg_p) else 1.0
    act_ci_lo, act_ci_hi = [], []
    for _, r_w in wk.iterrows():
        if pd.notna(r_w.get("VN_DARU_ci95_lo", np.nan)) and pd.notna(r_w.get("VN_DARU_ci95_hi", np.nan)):
            act_ci_lo.append(round(float(r_w["VN_DARU_ci95_lo"]), 2))
            act_ci_hi.append(round(float(r_w["VN_DARU_ci95_hi"]), 2))
        else:
            y_v = max(0.0, float(r_w.get("n_daru_stories", 0.0) or 0.0))
            dm_v = float(r_w.get("tot_10papers_onesided", 10000.0) or 10000.0)
            mult = 100.0 * (10000.0 / max(dm_v, 1.0)) / max(mu_u_cfg, 1e-6)
            lo_q = 0.0 if y_v == 0.0 else float(sp_gamma.ppf(0.025, y_v + 0.5, scale=1.0))
            hi_q = float(sp_gamma.ppf(0.975, y_v + 0.5, scale=1.0))
            act_ci_lo.append(round(lo_q * mult, 2))
            act_ci_hi.append(round(hi_q * mult, 2))

    active_bbd = wk_q["active_daru"].dropna()
    valid_bbd = wk["VN_DARU"].dropna()
    portal_bundle = {
        "meta": {
            **meta_out,
            "generated_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "latest_bbd": round(float(active_bbd.iloc[-1]), 2),
            "latest_bbd_4w_ma": round(float(active_bbd.tail(4).mean()), 2),
            "peak_week": str(wk.loc[active_bbd.idxmax(), "week"]),
            "peak_bbd": round(float(active_bbd.max()), 2),
            "post_law71_mean": round(float(wk[wk["week"] >= "2025-06-09"]["VN_DARU"].dropna().mean()), 2),
            "pre_law71_mean": round(float(wk[wk["week"] < "2025-06-09"]["VN_DARU"].dropna().mean()), 2),
        },
        "weekly": {
            "week": wk["week"].tolist(),
            "bbd": _clean_num_list(wk["VN_DARU"], 2),
            "active_daru": _clean_num_list(wk_q["active_daru"], 2),
            "me_experimental": _clean_num_list(wk["VN_DARU_ME_experimental"], 2) if "VN_DARU_ME_experimental" in wk.columns else [],
            "ci_lo": act_ci_lo,
            "ci_hi": act_ci_hi,
            "realtime_onesided": _clean_num_list(wk["VN_DARU_Realtime_OneSided"], 2),
            "dara": _clean_num_list(wk["VN_DARA"], 2),
            "nonfin7": _clean_num_list(wk["VN_DARU_NonFin7"], 2),
            "gdelt_excl10": gdelt_clean,
            "daai": _clean_num_list(wk["VN_DAAI"], 2),
            "sub_lic": _clean_num_list(wk[lic_col], 2),
            "sub_aml": wk["SUB_aml_fatf"].round(2).tolist(),
            "sub_tax": wk["SUB_tax_accounting"].round(2).tolist(),
            "sub_prop": wk["SUB_property_payment"].round(2).tolist(),
            "open_q": wk["open_questions_total"].astype(int).tolist(),
            "is_provisional": wk["is_provisional"].astype(int).tolist(),
        },
        "quarterly": q_grp.to_dict(orient="records"),
        "events": [
            {"week": "2024-08-19", "code": "HT Thuế", "vi": "Tọa đàm Cổng TTĐT Chính phủ (21/08/2024): Thuế tài sản số & rà soát Dự thảo Luật CNCNS", "en": "Gov. Web Portal Symposium (21 Aug 2024): Digital-asset taxation & pre-plenary DTI review"},
            {"week": "2024-11-18", "code": "Dự thảo", "vi": "Kỳ họp thứ 8 Quốc hội khóa XV thảo luận Dự thảo Luật Công nghiệp Công nghệ số", "en": "8th NA Session plenary debate on Draft Law on Digital Technology Industry"},
            {"week": "2025-03-03", "code": "CT 05", "vi": "Chỉ thị 05/CT-TTg (01/03/2025): Giao BTC & NHNN đề xuất khung pháp lý tài sản số", "en": "PM Directive 05/CT-TTg mandates MoF & SBV digital-asset legal framework"},
            {"week": "2025-06-09", "code": "Luật 71", "vi": "Quốc hội thông qua Luật Công nghiệp Công nghệ số 71/2025/QH15 (14/06/2025)", "en": "Law No. 71/2025/QH15 enacted recognizing digital/crypto assets as civil property"},
            {"week": "2025-09-08", "code": "NQ 05", "vi": "Nghị quyết 05/2025/NQ-CP thí điểm thị trường tài sản mã hóa (Điều 8: vốn VASP >=10.000 tỷ)", "en": "Resolution 05/2025/NQ-CP launches 5-year crypto pilot (Art. 8: >=10,000B VND VASP capital)"},
            {"week": "2026-03-23", "code": "TT 32", "vi": "Thông tư 32/2026/TT-BTC (27/03/2026) ấn định thuế TNCN 0,1% & TNDN 20% (DARA cao, DARU hạ nhiệt)", "en": "Circular 32/2026/TT-BTC clarifies 0.1% PIT & 20% CIT on crypto transfers"},
            {"week": "2026-07-13", "code": "NĐ 284", "vi": "Nghị định 284/2026/NĐ-CP (16/07/2026) quy định chế tài xử phạt vi phạm hành chính tài sản mã hóa", "en": "Decree 284/2026/ND-CP establishes administrative sanctions for crypto violations"},
        ],
        "spillovers": _load_portal_spillovers(up_d2, up_b3),
        "asean_daru": [
            {"iso": "VN", "name_vi": "Việt Nam (VN-DARU v2.3.5)", "name_en": "Vietnam (VN-DARU v2.3.5)", "regime": "Law 71/2025, Res 05/2025 & 2026 MoF Circulars", "status": "LIVE v2.3.5 Observed-Primary (308 Weeks)"},
            {"iso": "SG", "name_vi": "Singapore (SG-DARU)", "name_en": "Singapore (SG-DARU)", "regime": "MAS Payment Services Act & DTSP Framework", "status": "ASEAN-DARU Phase 2 Schema"},
            {"iso": "TH", "name_vi": "Thái Lan (TH-DARU)", "name_en": "Thailand (TH-DARU)", "regime": "SEC Royal Decree on Digital Asset Businesses", "status": "ASEAN-DARU Phase 2 Schema"},
            {"iso": "ID", "name_vi": "Indonesia (ID-DARU)", "name_en": "Indonesia (ID-DARU)", "regime": "P2SK Law Transition (Bappebti to OJK)", "status": "ASEAN-DARU Phase 2 Schema"},
            {"iso": "MY", "name_vi": "Malaysia (MY-DARU)", "name_en": "Malaysia (MY-DARU)", "regime": "SC Recognized Market Operators (DAX)", "status": "ASEAN-DARU Phase 2 Schema"},
            {"iso": "PH", "name_vi": "Philippines (PH-DARU)", "name_en": "Philippines (PH-DARU)", "regime": "BSP Circular 1108 VASP & SEC CASP Rules", "status": "ASEAN-DARU Phase 2 Schema"},
        ],
        "changelog": [
            {
                "version": "v2.3.5-live",
                "date": "2026-12-05",
                "title_vi": "Tự Động Hóa Cào XML Sitemap & Xuất Báo Cáo Song Ngữ Sáng Thứ Hai (08:00 ICT)",
                "title_en": "Automated Monday 08:00 ICT XML Sitemap Crawl & Bilingual Weekly Monitoring Report",
                "details_vi": "Kích hoạt lịch chạy tự động 08:00 sáng Thứ Hai hàng tuần (01:00 UTC) qua GitHub Actions: trích xuất ngày đăng thực từ HTML (article:published_time), ghi nối tiếp vào các cột quan sát một phía (VN_DARU_Realtime_OneSided, giữ nguyên NaN ở cột lịch sử hai phía và cột thử nghiệm MCMC), đồng thời tự động xuất Báo cáo Giám sát Tuần song ngữ VI–EN (HTML/PDF/JSON tại docs/reports/) bám sát thuật ngữ và chuẩn phương pháp của Paper 1A.",
                "details_en": "Activates scheduled Monday 08:00 ICT (01:00 UTC) GitHub Actions runs: extracts HTML article:published_time, appends backward-looking one-sided observed columns (VN_DARU_Realtime_OneSided, keeping centered historical and experimental MCMC columns NaN), and auto-generates the bilingual Weekly Monitoring Report (HTML/PDF/JSON in docs/reports/) aligned strictly with revised Paper 1A.",
            },
            {
                "version": "v2.3.5",
                "date": "2026-12-04",
                "title_vi": "Phiên bản v2.3.5: Khai báo Kế hoạch Phân tích Tuần tự & Bảng Sai lệch (D1–D6), Mô hình 13 Cửa sổ Bước nhảy Pháp lý, ETI Chuẩn Sổ cái & Phân rã Hậu 04/2026",
                "title_en": "Release v2.3.5: Sequential Bayesian Plan & Deviations Log (`D1–D6`), 13-Step-Window Statutory Model (16 Instruments), Exact Ledger 95% ETI & Post-April 2026 Cross-Archive Decomposition",
                "details_vi": "Hoàn tất rà soát có hỗ trợ AI và phân xử nhãn N = 150 bài của hai đồng tác giả (completed_human_150_adjudicated.csv, tab_v23_coauthor_19_adjudications.csv, kiểm tra bỏ từng bài tab_v23_loao_sensitivity_150.csv; Krippendorff alpha thô = 0,811–0,949, VN-DARU alpha = 0,928, Precision = 0,555, Se = 0,213, g = 0,0700 song song với chuẩn LLM N = 400); làm rõ định danh yếu qua dạng hàm của g; công bố nhật ký sai lệch D1–D6 (tab_v23_pre_analysis_deviations.csv); chuẩn hóa mô hình 13 cửa sổ bước nhảy bao phủ 16 văn bản pháp lý; xuất đúng 95% ETI [+0,055; +1,015] của câu hỏi mở mới; và phân rã chênh lệch hậu 04/2026 giữa 10 báo (1,95x) và GDELT ngoài 10 báo (0,94x).",
                "details_en": "Completes AI-assisted co-author review and adjudication on the two-phase N = 150 sample (completed_human_150_adjudicated.csv, tab_v23_coauthor_19_adjudications.csv, and leave-one-article-out Se check tab_v23_loao_sensitivity_150.csv; raw pre-adjudication Krippendorff alpha = 0.811-0.949, VN-DARU alpha = 0.928, Precision = 0.555, Se = 0.213, g = 0.0700 alongside the N = 400 LLM codebook reference); documents weak functional-form identification of free g; publishes the 6-item deviations log (tab_v23_pre_analysis_deviations.csv); standardizes the 13-step-window model covering all 16 statutory instruments; exports the exact [+0.055, +1.015] 95% ETI for newly opened statutory questions; and decomposes post-April 2026 divergence between 10-outlet VN-DARU (1.95x) and disjoint GDELT_Excl10_DARU (0.94x).",
            },
            {
                "version": "v2.3.4",
                "date": "2026-12-04",
                "title_vi": "Phiên bản v2.3.4: Chuẩn Quan sát Chính (Mean = 100), Phân rã Tỷ trọng theo Tầng Văn bản, Bảng Độ nhạy Recall & Đủ 7 Tuần GDELT NaN (N = 301)",
                "title_en": "Release v2.3.4: Observed-Primary Series (`Mean = 100.00`), Tier-Stratified Exploratory Conditional Shares, Recall Sensitivity Matrix & Exact 7-Week GDELT NaN Accounting (`N = 301`)",
                "details_vi": "Ghi nhận đủ 7 tuần GDELT NaN (N = 301 tuần hợp lệ, r = 0,702); xuất ma trận độ nhạy recall theo cách chia giai đoạn và prior (tab_v23_recall_prior_pooling_sensitivity.csv) và bỏ median recall khỏi tóm tắt; gắn nhãn mô hình Beta-Binomial tỷ trọng pi_t là phân tích khám phá hậu kiểm dưới giả định sai số bất biến trong từng tầng văn bản kèm bảng phân rã theo tầng (tab_v23_conditional_share_by_tier.csv).",
                "details_en": "Documents all 7 GDELT missing weeks (N = 301 valid weeks, r = 0.702); exports the Prior x Pooling recall sensitivity matrix (tab_v23_recall_prior_pooling_sensitivity.csv) and drops prior-driven recall medians from abstracts; labels the Beta-Binomial conditional share pi_t check as post-hoc exploratory under time-constant within-tier error rates paired with content-tier disaggregation (tab_v23_conditional_share_by_tier.csv).",
            },
        ],
    }

    bundle_path = os.path.join(data_dir, "vndaru_portal_data.json")
    js_bundle_path = os.path.join(data_dir, "vndaru_portal_data.js")
    raw_json = json.dumps(portal_bundle, separators=(",", ":"), ensure_ascii=False)
    with open(bundle_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(raw_json)
    with open(js_bundle_path, "w", encoding="utf-8", newline="\n") as f:
        f.write("window.VNDARU_DATA = " + raw_json + ";\n")

    rep_script = os.path.join(repo_root, "scripts", "generate_weekly_report.py")
    if os.path.isfile(rep_script):
        subprocess.check_call([sys.executable, rep_script])

    verify_downloads_integrity(dl_dir)
    print(f"[OK] Portal v2.3.5 bundle & weekly report built & verified: {bundle_path} ({len(dl_files)} checksummed files).")


if __name__ == "__main__":
    main()
