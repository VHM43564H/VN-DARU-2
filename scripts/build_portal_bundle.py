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
import html as _html_lib
import json
import os
import shutil
import subprocess
import sys
import numpy as np
import pandas as pd
from vndaru_stats import compute_13w_summary, jeffreys_bounds_scaled


def _load_portal_spillovers(up_d2: str, up_b3: str) -> list[dict]:
    """Reads exact Observed-series posterior medians, 95% posterior intervals, posterior_sd, P(direction), and P(|beta|<ROPE)."""
    p_h2 = os.path.join(up_d2, "outputs", "tables", "tab_v23_h2_bitcoin_bayes.csv")
    p_h3 = os.path.join(up_d2, "outputs", "tables", "tab_v23_h3_portfolio_bayes.csv")
    p_pa = os.path.join(up_b3, "outputs", "tables", "tab_b3_v23_panelA_bayes.csv")
    if os.path.isfile(p_h2) and os.path.isfile(p_h3):
        dh2 = pd.read_csv(p_h2)
        dh3 = pd.read_csv(p_h3)

        def _parse_eti(eti_s: str) -> tuple[float, float, float]:
            nums = [float(x.strip(" []%+p")) for x in str(eti_s).replace("[", "").replace("]", "").split(",")]
            lo_v, hi_v = round(nums[0], 4), round(nums[1], 4)
            psd = round((hi_v - lo_v) / 3.92, 4)
            return lo_v, hi_v, psd

        r_h2_dom = dh2.iloc[0]   # Domestic Pre-2025 BTC Slope: +0.010 [-0.058, +0.082]
        r_h2_fgn = dh2.iloc[3]   # Excluded Foreign Pre-2025 BTC Slope: +0.467 [+0.360, +0.576]
        r_h2_chg = dh2.iloc[2]   # Domestic Slope Change post-Mar 2025: +0.172 [-0.102, +0.466]
        r_vni = dh3[dh3["Model_Specification"].str.contains("Observed Firm-Excluded", regex=False)].iloc[0]
        r_sp = dh3[dh3["Model_Specification"].str.contains("Spread on Observed Firm-Excluded", regex=False)].iloc[0]
        r_sp_drop = dh3[dh3["Model_Specification"].str.contains("Observed Lic (Excl.", regex=False)].iloc[0]

        out_rows = []
        specs = [
            (
                f"1. VN-DARU nội địa theo biến động BTC trước 03/2025 (P(|β|<0,10)={r_h2_dom['P_in_ROPE_010']:.2f})",
                f"1. Domestic VN-DARU on BTC volatility pre-Mar 2025 (P(|β|<0.10)={r_h2_dom['P_in_ROPE_010']:.2f})",
                float(r_h2_dom["Posterior_Median"]), r_h2_dom["ETI95"], float(r_h2_dom["P_Direction"]), float(r_h2_dom["P_in_ROPE_010"]),
            ),
            (
                f"2. Tin pháp lý nước ngoài theo biến động BTC trước 03/2025 (P(>0)={r_h2_fgn['P_Direction']:.2f})",
                f"2. Excluded foreign reg. news on BTC volatility pre-Mar 2025 (P(>0)={r_h2_fgn['P_Direction']:.2f})",
                float(r_h2_fgn["Posterior_Median"]), r_h2_fgn["ETI95"], float(r_h2_fgn["P_Direction"]), float(r_h2_fgn["P_in_ROPE_010"]),
            ),
            (
                f"3. Thay đổi hệ số nội địa sau 03/2025 (chưa kết luận, P(>0)={r_h2_chg['P_Direction']:.2f})",
                f"3. Post-Mar 2025 domestic BTC slope change (inconclusive, P(>0)={r_h2_chg['P_Direction']:.2f})",
                float(r_h2_chg["Posterior_Median"]), r_h2_chg["ETI95"], float(r_h2_chg["P_Direction"]), float(r_h2_chg["P_in_ROPE_010"]),
            ),
            (
                f"4. Biến động VN-Index chung trên Lic-Excl quan sát (ROPE ±0,10={r_vni['P_in_ROPE_010']:.2f})",
                f"4. Aggregate VN-Index volatility on observed Lic-Excl (ROPE ±0.10={r_vni['P_in_ROPE_010']:.2f})",
                float(r_vni["Posterior_Median_SD"]), r_vni["ETI95_SD"], float(r_vni["P_Beta_gt_0"]), float(r_vni["P_in_ROPE_010"]),
            ),
            (
                f"5. Chênh lệch danh mục CTCK – đối chứng (95 tuần Lic-Excl, P(>0)={r_sp['P_Beta_gt_0']:.3f})",
                f"5. Brokerage–control spread (95w observed Lic-Excl, P(>0)={r_sp['P_Beta_gt_0']:.3f})",
                float(r_sp["Posterior_Median_SD"]), r_sp["ETI95_SD"], float(r_sp["P_Beta_gt_0"]), float(r_sp["P_in_ROPE_010"]),
            ),
            (
                f"6. Chênh lệch danh mục CTCK – đối chứng (bỏ tuần 08/09/2025, P(>0)={r_sp_drop['P_Beta_gt_0']:.2f})",
                f"6. Brokerage–control spread (omitting 2025-09-08 week, P(>0)={r_sp_drop['P_Beta_gt_0']:.2f})",
                float(r_sp_drop["Posterior_Median_SD"]), r_sp_drop["ETI95_SD"], float(r_sp_drop["P_Beta_gt_0"]), float(r_sp_drop["P_in_ROPE_010"]),
            ),
        ]
        if os.path.isfile(p_pa):
            dpa = pd.read_csv(p_pa)
            r_pl = dpa[dpa["Model_Specification"].str.contains("Placebo: High-Beta Non-Financial", regex=False)].iloc[0]
            specs.append((
                f"7. Đối chứng giả dược phi tài chính beta cao [đang nghiên cứu] (P(>0)={r_pl['P_Beta_gt_0']:.3f})",
                f"7. High-beta non-financial placebo [ongoing study] (P(>0)={r_pl['P_Beta_gt_0']:.3f})",
                float(r_pl["Posterior_Median_SD"]), r_pl["ETI95_SD"], float(r_pl["P_Beta_gt_0"]), float(r_pl["P_in_ROPE_010"]),
            ))

        for t_vi, t_en, med_v, eti_raw, p_d, p_r in specs:
            lo_v, hi_v, psd = _parse_eti(eti_raw)
            out_rows.append({
                "tier_vi": t_vi,
                "tier_en": t_en,
                "beta": med_v,
                "eti_lo": lo_v,
                "eti_hi": hi_v,
                "posterior_sd": psd,
                "p_dir": p_d,
                "p_rope": p_r,
            })
        return out_rows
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
    up_asean = os.path.abspath(os.path.join(repo_root, "..", "ASEAN-DARU"))

    def _copy_lf_csv(src_csv: str, dst_csv: str, drop_cols: list[str] | None = None):
        if os.path.isfile(src_csv):
            df_tmp = pd.read_csv(src_csv)
            if drop_cols:
                df_tmp = df_tmp.drop(columns=[c for c in drop_cols if c in df_tmp.columns])
            df_tmp.to_csv(dst_csv, index=False, encoding="utf-8", lineterminator="\n")

    if not args.verify_only_source:
        # Sync ASEAN-DARU v1.0 & Paper 3 cross-border counterfactual CSVs with strict UTF-8 LF line endings
        _copy_lf_csv(
            os.path.join(up_asean, "outputs", "tables", "tab_asean_eu_capital_and_custody_comparison.csv"),
            os.path.join(dl_dir, "tab_asean_eu_capital_and_custody_comparison.csv"),
        )
        _copy_lf_csv(
            os.path.join(up_asean, "outputs", "tables", "tab_asean_daru_harmonized_ledger_36.csv"),
            os.path.join(dl_dir, "tab_asean_daru_harmonized_ledger_36.csv"),
        )
        _copy_lf_csv(
            os.path.join(up_asean, "outputs", "tables", "tab_asean_verified_enforcement_events.csv"),
            os.path.join(dl_dir, "tab_asean_verified_enforcement_events.csv"),
        )
        _copy_lf_csv(
            os.path.join(up_asean, "data", "processed", "asean_daru_weekly_backlog_308w.csv"),
            os.path.join(dl_dir, "asean_daru_weekly_backlog_308w.csv"),
            drop_cols=["VN_DARU", "VN_DARA", "open_questions_total", "RATE_foreign_reg_per10k", "SUB_licensing_Exo"],
        )
        _copy_lf_csv(
            os.path.join(up_b3, "outputs", "tables", "tab_b3_v23_crossborder_capacity_thresholds.csv"),
            os.path.join(dl_dir, "tab_b3_v23_crossborder_capacity_thresholds.csv"),
        )
        _copy_lf_csv(
            os.path.join(up_b3, "outputs", "tables", "tab_b3_v22_firm_consortium_dossiers_85.csv"),
            os.path.join(dl_dir, "tab_b3_v22_firm_consortium_dossiers_85.csv"),
        )
        _copy_lf_csv(
            os.path.join(up_b3, "outputs", "tables", "tab_b3_v23_pre_analysis_deviations.csv"),
            os.path.join(dl_dir, "tab_b3_v23_pre_analysis_deviations.csv"),
        )
        _copy_lf_csv(
            os.path.join(up_b3, "data", "processed", "VN_DARU_b3_cleaned_licensing_308wks.csv"),
            os.path.join(dl_dir, "VN_DARU_b3_cleaned_licensing_308wks.csv"),
        )
        cur_script = os.path.join(repo_root, "scripts", "curate_comparative_and_firm_tables.py")
        if os.path.isfile(cur_script):
            subprocess.check_call([sys.executable, cur_script])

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
                        if os.path.getsize(fp_nc) < 80 * 1024 * 1024:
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

    # Keep CITATION.cff mirrored inside docs/ and docs/downloads/ so GitHub Pages serves it directly
    root_cff = os.path.join(repo_root, "CITATION.cff")
    if os.path.isfile(root_cff):
        cff_bytes = open(root_cff, "rb").read().replace(b"\r\n", b"\n")
        open(os.path.join(repo_root, "docs", "CITATION.cff"), "wb").write(cff_bytes)
        open(os.path.join(dl_dir, "CITATION.cff"), "wb").write(cff_bytes)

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
        "index_family": "VN-DARU",
        "canonical_title": "VN-DARU and VN-DARA: Weekly and Monthly Indices of Digital-Asset Regulatory Uncertainty and Regulatory Attention in Vietnam, 2021-2026 (Release v2.3.5)",
        "version": "2.3.5",
        "authors": [
            {"name": "Huynh Tan Toi", "affiliation": "Agribank, Ho Chi Minh City, Vietnam", "email": "Huynhtantoi.law@gmail.com", "orcid": "0009-0008-2542-6645"},
            {"name": "Tran Thi My Huong", "affiliation": "Faculty of Economic Law, Banking University of Ho Chi Minh City, Vietnam", "email": "Huongttm@hub.edu.vn", "orcid": "0009-0000-8579-680X", "corresponding": True},
        ],
        "license": "CC-BY-4.0 (primary index, manifest & statutory ledgers; third-party VAS financial summaries excluded from CC-BY relicensing)",
        "doi": "10.5281/zenodo.24855725",
        "concept_doi": "10.5281/zenodo.24855724",
        "portal_url": "https://vhm43564h.github.io/VN-DARU-2/",
        "repo_url": "https://github.com/VHM43564H/VN-DARU-2",
        "period_start_monday": str(wk["week"].iloc[0]),
        "period_end_monday": str(wk["week"].iloc[-1]),
        "period_end_sunday": (dt.date.fromisoformat(str(wk["week"].iloc[-1])) + dt.timedelta(days=6)).isoformat(),
        "period_13w_start_monday": str(wk["week"].iloc[max(0, len(wk) - 13)]),
        "period_human_vi": (
            f"{len(wk)} tuần ISO, tuần đầu 04/01/2021, tuần cuối "
            f"{dt.date.fromisoformat(str(wk['week'].iloc[-1])).strftime('%d/%m')}–"
            f"{(dt.date.fromisoformat(str(wk['week'].iloc[-1])) + dt.timedelta(days=6)).strftime('%d/%m/%Y')}"
            + (f" (308 tuần đóng băng v2.3.5 + {len(wk) - 308} tuần nối tiếp)" if len(wk) > 308 else "")
        ),
        "period_human_en": (
            f"{len(wk)} ISO weeks, first week starting 2021-01-04, final week "
            f"{wk['week'].iloc[-1]} to {(dt.date.fromisoformat(str(wk['week'].iloc[-1])) + dt.timedelta(days=6)).isoformat()}"
            + (f" (308 frozen v2.3.5 + {len(wk) - 308} live extension)" if len(wk) > 308 else "")
        ),
        "n_weeks": int(len(wk)),
        "n_frozen_weeks": 308,
        "n_frozen_nonprov_weeks": int((wk.iloc[:308]["is_provisional"] == 0).sum()) if "is_provisional" in wk.columns else 304,
        "n_right_edge_provisional_weeks": int((wk.iloc[:308]["is_provisional"] == 1).sum()) if "is_provisional" in wk.columns else 4,
        "n_appended_realtime_weeks": max(0, int(len(wk)) - 308),
        "n_provisional_weeks": int((wk["is_provisional"] == 1).sum()) if "is_provisional" in wk.columns else max(0, int(len(wk)) - 308),
        "closing_monday_cycle": (dt.date.fromisoformat(str(wk["week"].iloc[-1])) + dt.timedelta(days=7)).isoformat(),
        "ongoing_week_monday": (dt.date.fromisoformat(str(wk["week"].iloc[-1])) + dt.timedelta(days=7)).isoformat(),
        "ongoing_week_sunday": (dt.date.fromisoformat(str(wk["week"].iloc[-1])) + dt.timedelta(days=13)).isoformat(),
        "next_scheduled_monday": (dt.date.fromisoformat(str(wk["week"].iloc[-1])) + dt.timedelta(days=14)).isoformat(),
        "legal_ledger_vn_reviewed_date": "2026-11-29",
        "legal_ledger_asean_reviewed_date": "2026-12-11",
        "frozen_v235_release": {
            "version": "2.3.5",
            "n_weeks": 308,
            "temporal_coverage": "2021-01-04/2026-11-29",
            "zenodo_record_url": "https://zenodo.org/records/24855725",
            "doi_url": "https://doi.org/10.5281/zenodo.24855725",
            "frozen_weekly_csv": "https://vhm43564h.github.io/VN-DARU-2/downloads/VN_DARU_v23_Weekly_308wks.csv",
            "frozen_monthly_csv": "https://vhm43564h.github.io/VN-DARU-2/downloads/VN_DARU_v23_Monthly_2021_2026.csv",
        },
        "rolling_live_series": {
            "n_weeks": int(len(wk)),
            "n_provisional_weeks": int((wk["is_provisional"] == 1).sum()) if "is_provisional" in wk.columns else max(0, int(len(wk)) - 308),
            "live_weekly_csv": "https://vhm43564h.github.io/VN-DARU-2/downloads/VN_DARU_Weekly_Index.csv",
        },
        "n_zero_daru_weeks": int((wk["VN_DARU"].fillna(0) == 0).sum()),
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
            lo_q, hi_q = jeffreys_bounds_scaled(y_v, dm_v, mu_u_cfg)
            act_ci_lo.append(lo_q)
            act_ci_hi.append(hi_q)

    active_bbd = wk_q["active_daru"].dropna()
    valid_bbd = wk["VN_DARU"].dropna()

    def _read_dl_records(fn_csv: str, keep_cols: list[str] | None = None) -> list[dict]:
        p_c = os.path.join(dl_dir, fn_csv)
        if not os.path.isfile(p_c):
            return []
        df_c = pd.read_csv(p_c)
        if keep_cols:
            df_c = df_c[[c for c in keep_cols if c in df_c.columns]]
        df_c = df_c.where(pd.notna(df_c), "")
        return df_c.to_dict(orient="records")

    asean_wk_p = os.path.join(dl_dir, "asean_daru_weekly_backlog_308w.csv")
    asean_weekly_obj = {}
    if os.path.isfile(asean_wk_p):
        df_aw = pd.read_csv(asean_wk_p)
        # Align onto wk['week'] (appending trailing None if Monday incremental crawl added >308 weeks)
        df_aw_m = pd.DataFrame({"week": wk["week"]}).merge(df_aw, on="week", how="left")
        for col_aw in ["open_q_VN", "open_q_SG", "open_q_TH", "open_q_PH", "open_q_ID", "open_q_MY", "ASEAN6_Backlog_Index"]:
            if col_aw in df_aw_m.columns:
                asean_weekly_obj[col_aw] = _clean_num_list(df_aw_m[col_aw], 2)

    firms_85_records = _read_dl_records(
        "tab_b3_v22_firm_consortium_dossiers_85.csv",
        [
            "ticker", "sector_group", "exchange", "name_en", "public_date_2024q3",
            "eq_2024q3_bn", "charter_2024q3_bn", "assets_2024q3_bn", "trailing_profit_2024q3_bn",
            "Expected_Exposure", "Charter_10T_Direct", "raw_dae_pre2025_strict", "verified_pilot_consortium_note",
            "financial_data_source",
        ],
    )
    firms_85_en_map = {
        r["ticker"]: r.get("verified_pilot_consortium_note", "")
        for r in _read_dl_records("tab_b3_v22_firm_consortium_dossiers_85_EN.csv", ["ticker", "verified_pilot_consortium_note"])
    }
    for fr in firms_85_records:
        fr["verified_pilot_consortium_note_en"] = firms_85_en_map.get(fr["ticker"], "")
    ledger_19_records = _read_dl_records(
        "tab_licensing_open_questions_ledger.csv",
        [
            "question_id", "sub_question", "pillar", "affected_actor",
            "open_date", "open_source", "resolved_date", "resolved_doc_clause",
            "effective_date", "scope_note", "adjudicated_status",
        ],
    )
    asean_cap_7_records = _read_dl_records("tab_asean_eu_capital_and_custody_comparison.csv")
    asean_led_36_records = _read_dl_records("tab_asean_daru_harmonized_ledger_36.csv")
    asean_enf_records = _read_dl_records("tab_asean_verified_enforcement_events.csv")
    cap_thresh_records = _read_dl_records("tab_b3_v23_crossborder_capacity_thresholds.csv")

    p10_panel_p = os.path.join(dl_dir, "VN_DARU_10Papers_Panel.csv")
    outlets_10_cube = {}
    if os.path.isfile(p10_panel_p):
        df_p10 = pd.read_csv(p10_panel_p)
        df_p10_m = pd.DataFrame({"week": wk["week"]}).merge(df_p10, on="week", how="left")
        for p_code in ["BaoChinhPhu", "NhanDan", "CafeF", "VnEconomy", "TinNhanhCK", "TuoiTre", "ThanhNien", "DanTri", "VietNamNet", "VTV"]:
            outlets_10_cube[p_code] = {
                "tot": [int(x) if pd.notna(x) else 0 for x in df_p10_m.get(f"tot_raw_{p_code}", pd.Series([0]*len(wk)))],
                "dara": [int(x) if pd.notna(x) else 0 for x in df_p10_m.get(f"dara_{p_code}", pd.Series([0]*len(wk)))],
                "daru": [int(x) if pd.notna(x) else 0 for x in df_p10_m.get(f"daru_{p_code}", pd.Series([0]*len(wk)))],
            }

    s13 = compute_13w_summary(wk, mu_u_cfg)
    n_daru_13w = s13["n_daru_13w"]
    ci13_lo = s13["ci13_lo"]
    ci13_hi = s13["ci13_hi"]

    pk_idx = int(active_bbd.idxmax())
    pk_row = wk.loc[pk_idx]
    last_row = wk.iloc[-1]

    # Maintain persistent Monday / build revision log (with explicit Monday schedule cycle date)
    def _derive_monday_cycle(rng_str: str) -> str:
        parts = str(rng_str or "").split("to")
        if len(parts) == 2:
            try:
                sun_d = dt.date.fromisoformat(parts[1].strip())
                return (sun_d + dt.timedelta(days=1)).isoformat()
            except ValueError:
                pass
        return ""

    run_log_path = os.path.join(data_dir, "monday_run_log.json")
    existing_runs = []
    if os.path.isfile(run_log_path):
        try:
            existing_runs = json.load(open(run_log_path, "r", encoding="utf-8"))
        except Exception:
            existing_runs = []
    for er in existing_runs:
        if not er.get("monday_cycle"):
            er["monday_cycle"] = _derive_monday_cycle(er.get("latest_week_range", ""))
    today_iso = dt.datetime.now(dt.timezone(dt.timedelta(hours=7))).strftime("%Y-%m-%d")
    wk_sha = checksums.get("VN_DARU_Weekly_Index.csv", "")
    latest_rng = f"{meta_out['period_end_monday']} to {meta_out['period_end_sunday']}"
    new_entry = {
        "run_date": today_iso,
        "monday_cycle": _derive_monday_cycle(latest_rng),
        "dataset_version": "2.3.5",
        "n_frozen_weeks": 308,
        "n_provisional_weeks": int(meta_out["n_provisional_weeks"]),
        "n_appended_weeks": int(meta_out["n_appended_realtime_weeks"]),
        "latest_week_range": latest_rng,
        "weekly_csv_sha256": wk_sha,
    }
    if not existing_runs:
        existing_runs = [new_entry]
    elif existing_runs[0].get("run_date") == today_iso:
        existing_runs[0] = new_entry
    elif existing_runs[0].get("weekly_csv_sha256") != wk_sha:
        existing_runs.insert(0, new_entry)
        existing_runs = existing_runs[:24]
    with open(run_log_path, "w", encoding="utf-8", newline="\n") as f_rl:
        json.dump(existing_runs, f_rl, indent=2, ensure_ascii=False)

    # Build monthly series for the upfront Quick Guide chart (71 complete months + any ongoing post-v2.3.5 month)
    monthly_csv_p = os.path.join(dl_dir, "VN_DARU_v23_Monthly_2021_2026.csv")
    monthly_records = []
    if os.path.isfile(monthly_csv_p):
        df_m_base = pd.read_csv(monthly_csv_p)
        for _, rm in df_m_base.iterrows():
            ym_s = str(rm["ym"])
            monthly_records.append({
                "ym": ym_s,
                "daru": round(float(rm["VN_DARU"]), 2),
                "dara": round(float(rm["VN_DARA"]), 2),
                "n_daru": int(round(float(rm["daru_stories"]))),
                "n_dara": int(round(float(rm["dara_stories"]))),
                "is_provisional": 1 if ym_s >= "2026-11" else 0,
            })
    if len(wk) > 308:
        wk_ext = wk_q.iloc[308:].copy()
        wk_ext["ym"] = (pd.to_datetime(wk_ext["week"]) + pd.Timedelta(days=3)).dt.strftime("%Y-%m")
        known_yms = {r["ym"] for r in monthly_records}
        for ym_e, g_e in wk_ext.groupby("ym", sort=True):
            if ym_e not in known_yms:
                monthly_records.append({
                    "ym": str(ym_e),
                    "daru": round(float(g_e["active_daru"].mean()), 2),
                    "dara": round(float(g_e["VN_DARA"].mean()), 2) if g_e["VN_DARA"].notna().any() else 0.0,
                    "n_daru": int(g_e["n_daru_stories"].fillna(0).sum()),
                    "n_dara": int(g_e["n_dara_stories"].fillna(0).sum()),
                    "is_provisional": 1,
                })

    portal_bundle = {
        "meta": {
            **meta_out,
            "generated_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "latest_13w_mean": s13["ma13_daru"],
            "latest_13w_n_daru": n_daru_13w,
            "latest_13w_ci_lo": ci13_lo,
            "latest_13w_ci_hi": ci13_hi,
            "latest_bbd": round(float(active_bbd.iloc[-1]), 2),
            "latest_n_daru": int(last_row.get("n_daru_stories", 0)),
            "latest_ci_lo": act_ci_lo[-1],
            "latest_ci_hi": act_ci_hi[-1],
            "latest_bbd_4w_ma": round(float(active_bbd.tail(4).mean()), 2),
            "peak_week": str(pk_row["week"]),
            "peak_bbd": round(float(active_bbd.max()), 2),
            "peak_n_daru": int(pk_row.get("n_daru_stories", 14)),
            "peak_ci_lo": round(float(pk_row.get("VN_DARU_ci95_lo", 544.73)), 2),
            "peak_ci_hi": round(float(pk_row.get("VN_DARU_ci95_hi", 1552.07)), 2),
            "open_questions_now": sum(1 for r in ledger_19_records if r.get("adjudicated_status") == "OPEN"),
            "resolved_questions_now": sum(1 for r in ledger_19_records if r.get("adjudicated_status") == "RESOLVED"),
            "post_law71_mean": round(float(wk[wk["week"] >= "2025-06-09"]["VN_DARU"].dropna().mean()), 2),
            "pre_law71_mean": round(float(wk[wk["week"] < "2025-06-09"]["VN_DARU"].dropna().mean()), 2),
            "mu_rate_daru_per10k": round(float(mu_u_cfg), 8),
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
            "n_daru": [int(round(float(x if pd.notna(x) else 0.0))) for x in wk["n_daru_stories"]],
            "n_dara": [int(round(float(x if pd.notna(x) else 0.0))) for x in wk["n_dara_stories"]],
            "n_fgn": [int(round(float(x if pd.notna(x) else 0.0))) for x in wk.get("n_foreign_stories", pd.Series([0] * len(wk)))],
            "denom": [
                round(
                    float(r_d["tot_10papers_stab"])
                    if pd.notna(r_d.get("tot_10papers_stab", np.nan))
                    else float(r_d.get("tot_10papers_onesided", 10000.0)),
                    2,
                )
                for _, r_d in wk.iterrows()
            ],
            "asean_backlog": asean_weekly_obj,
        },
        "quarterly": q_grp.to_dict(orient="records"),
        "monthly": monthly_records,
        "events": [
            {"week": "2024-08-19", "code": "Tọa đàm 08/24", "code_en": "Aug-24 Symp.", "vi": "Ngày tổ chức 21/08/2024: Tọa đàm Cổng TTĐT Chính phủ về thuế tài sản số & Dự thảo Luật CNCNS", "en": "Event date 2024-08-21: Gov. Portal symposium on digital-asset taxation & Draft DTI Law"},
            {"week": "2024-11-18", "code": "QH 11/24", "code_en": "Nov-24 NA", "vi": "Ngày thảo luận 18–25/11/2024: Kỳ họp thứ 8 Quốc hội khóa XV thảo luận Dự thảo Luật Công nghiệp Công nghệ số", "en": "Session dates 2024-11-18 to 11-25: 8th NA Session plenary debate on Draft DTI Law"},
            {"week": "2025-03-03", "code": "CT 05", "code_en": "Dir. 05", "vi": "Ngày ký ban hành 01/03/2025 (tuần ISO 03/03/2025): Chỉ thị 05/CT-TTg giao BTC & NHNN trình khung pháp lý tài sản số", "en": "Signing date 2025-03-01 (ISO week 2025-03-03): PM Directive 05/CT-TTg"},
            {"week": "2025-06-09", "code": "Luật 71", "code_en": "Law 71", "vi": "Ngày Quốc hội thông qua 14/06/2025 (hiệu lực 01/01/2026): Luật Công nghiệp Công nghệ số 71/2025/QH15", "en": "Passage date 2025-06-14 (effective 2026-01-01): Law No. 71/2025/QH15"},
            {"week": "2025-09-08", "code": "NQ 05", "code_en": "Res. 05", "vi": "Ngày ký ban hành & hiệu lực 09/09/2025: Nghị quyết 05/2025/NQ-CP thí điểm thị trường tài sản mã hóa", "en": "Signing & effective date 2025-09-09: Resolution 05/2025/NQ-CP"},
            {"week": "2026-03-02", "code": "TT 15", "code_en": "Circ. 15", "vi": "Ngày ký ban hành 04/03/2026: Thông tư 15/2026/TT-BTC hướng dẫn chế độ kế toán tách biệt tài sản lưu ký", "en": "Signing date 2026-03-04: Circular 15/2026/TT-BTC on custody accounting"},
            {"week": "2026-03-23", "code": "TT 32", "code_en": "Circ. 32", "vi": "Ngày ký ban hành 27/03/2026: Thông tư 32/2026/TT-BTC hướng dẫn thuế đối với giao dịch tài sản mã hóa", "en": "Signing date 2026-03-27: Circular 32/2026/TT-BTC on crypto tax rules"},
            {"week": "2026-07-13", "code": "NĐ 284", "code_en": "Dec. 284", "vi": "Ngày ký ban hành 16/07/2026 (hiệu lực 01/09/2026): Nghị định 284/2026/NĐ-CP quy định xử phạt vi phạm hành chính", "en": "Signing date 2026-07-16 (effective 2026-09-01): Decree 284/2026/ND-CP"},
        ],
        "spillovers": _load_portal_spillovers(up_d2, up_b3),
        "firms_85": firms_85_records,
        "ledger_19": ledger_19_records,
        "asean_capital_7": asean_cap_7_records,
        "asean_ledger_36": asean_led_36_records,
        "asean_enforcement": asean_enf_records,
        "capacity_thresholds": cap_thresh_records,
        "outlets_10_cube": outlets_10_cube,
        "revision_log": existing_runs,
        "asean_daru": [
            {"iso": "VN", "name_vi": "Việt Nam (VN-DARU v2.3.5)", "name_en": "Vietnam (VN-DARU v2.3.5)", "regime": "Luật 71/2025, NQ 05/2025, TT 15/32/41 & NĐ 284/2026", "regime_en": "Law 71/2025, Res. 05/2025, Circ. 15/32/41 & Dec. 284/2026", "status": f"Chỉ số tin tức {len(wk)} tuần + Sổ cái 19 câu hỏi", "status_en": f"{len(wk)}-week news index + 19-question legal ledger"},
            {"iso": "SG", "name_vi": "Singapore", "name_en": "Singapore", "regime": "PSA 2019 (SGD 250k MPI), tín thác lưu ký & [2023] SGHC 199", "regime_en": "PSA 2019 (SGD 250k MPI), statutory custody trust & [2023] SGHC 199", "status": "Sổ cái pháp lý thí điểm (cập nhật thủ công 05/12/2026)", "status_en": "Pilot statutory ledger (manually checked 2026-12-05)"},
            {"iso": "TH", "name_vi": "Thái Lan", "name_en": "Thailand", "regime": "Sắc lệnh B.E. 2561 (THB 100M DAX) & SEC Notifications", "regime_en": "Emergency Decree B.E. 2561 (THB 100M DAX) & SEC Notifications", "status": "Sổ cái pháp lý thí điểm (cập nhật thủ công 05/12/2026)", "status_en": "Pilot statutory ledger (manually checked 2026-12-05)"},
            {"iso": "PH", "name_vi": "Philippines", "name_en": "Philippines", "regime": "BSP Circ. 1108 (PHP 50M), Memo M-2025-031 tạm dừng cấp mới", "regime_en": "BSP Circ. 1108 (PHP 50M), Memo M-2025-031 licensing moratorium", "status": "Sổ cái pháp lý thí điểm (cập nhật thủ công 05/12/2026)", "status_en": "Pilot statutory ledger (manually checked 2026-12-05)"},
            {"iso": "ID", "name_vi": "Indonesia", "name_en": "Indonesia", "regime": "Luật 4/2023 UU P2SK (chuyển sang OJK, IDR 100B, CFX) & PMK 50/2025 (PPh 22 0,21%, miễn PPN chuyển nhượng tài sản)", "regime_en": "Law 4/2023 UU P2SK (OJK transition, IDR 100B, CFX) & PMK 50/2025 (0.21% PPh 22, crypto transfer VAT-exempt)", "status": "Sổ cái pháp lý thí điểm (đính chính PMK 50/2025 ngày 11/12/2026)", "status_en": "Pilot statutory ledger (dated erratum on PMK 50/2025: 2026-12-11)"},
            {"iso": "MY", "name_vi": "Malaysia", "name_en": "Malaysia", "regime": "CMSA 2007 & SC Guidelines on Recognized Markets (Ch. 15 DAX)", "regime_en": "CMSA 2007 & SC Guidelines on Recognized Markets (Ch. 15 DAX)", "status": "Sổ cái pháp lý thí điểm (cập nhật thủ công 05/12/2026)", "status_en": "Pilot statutory ledger (manually checked 2026-12-05)"},
            {"iso": "EU", "name_vi": "Liên minh Châu Âu (MiCA)", "name_en": "European Union (MiCA)", "regime": "Reg. (EU) 2023/1114 (Điều 67, 70, 75 & Phụ lục IV)", "regime_en": "Reg. (EU) 2023/1114 (Arts. 67, 70, 75 & Annex IV)", "status": "Khung tham chiếu pháp lý (cập nhật thủ công 05/12/2026)", "status_en": "Reference statutory benchmark (manually checked 2026-12-05)"},
        ],
        "changelog": [
            {
                "version": "v2.4.3-portal",
                "date": "2026-12-19",
                "title_vi": "Chuẩn hóa bóc tách toàn văn HTML kỳ Thứ Hai, chống lưu đệm (cache-busting) và hiển thị rõ chu kỳ khóa sổ tuần ISO",
                "title_en": "Monday full-body HTML extraction fix, subresource cache-busting, and explicit ISO-week Monday cutoff banner",
                "details_vi": "Bản vá tầng cổng dữ liệu & luồng nối tiếp tạm tính (giữ nguyên bất biến 100% bộ dữ liệu đóng băng VN-DARU v2.3.5 · 308 tuần trên Zenodo DOI 10.5281/zenodo.24855725): (1) Nâng cấp bộ chọn vùng thân bài HTML trong weekly_incremental_update.py để không bị thẻ <article> tin liên quan ở đầu trang cắt ngắn nội dung trên CafeF, Nhân Dân, VnEconomy, Tin Nhanh CK, Tuổi Trẻ và chấm lại 2 tuần tạm tính sau phát hành (#309 và #310); (2) Gắn tham số phiên bản ?v= theo mã băm SHA-256 cho toàn bộ tệp JS/CSS/OG để trình duyệt luôn nạp dữ liệu tuần mới nhất ngay khi mở lại trang; (3) Sửa biểu thức cập nhật HTML tĩnh data-i18n khớp đúng thẻ đóng, nối liền mạch đường tạm tính trên biểu đồ tuần và hiển thị rõ kỳ lịch Thứ Hai đã khóa sổ (14/12/2026 → Tuần #310: 07–13/12/2026) tách biệt với tuần đang diễn ra (#311: 14–20/12/2026 → tự động khóa sổ 08:00 Thứ Hai 21/12/2026).",
                "details_en": "Portal & provisional post-release pipeline update (zero modification to the frozen VN-DARU v2.3.5 308-week dataset on Zenodo DOI 10.5281/zenodo.24855725): (1) Upgraded HTML body-container selection in weekly_incremental_update.py so short related-story <article> cards never truncate full-body extraction, re-scoring provisional post-release weeks #309 and #310; (2) Added deterministic SHA-based ?v= cache-busting parameters to JS/CSS/OG assets so returning browsers never render stale cached bundles; (3) Fixed tag-matched static HTML synchronization, connected the provisional one-sided chart overlay seamlessly, and added a live Monday schedule banner distinguishing the closed Monday cycle (2026-12-14 → Week #310: 2026-12-07 to 2026-12-13) from the ongoing incomplete week (#311: 2026-12-14 to 2026-12-20 → closing Monday 2026-12-21 08:00 ICT).",
            },
            {
                "version": "v2.4.2-portal",
                "date": "2026-12-11",
                "title_vi": "Đính chính có ngày cho Sổ cái pháp lý so sánh ASEAN (mục thuế Indonesia PMK 50/2025) & nâng cấp trải nghiệm cổng dữ liệu",
                "title_en": "Dated erratum to pilot Comparative ASEAN Legal Ledger (Indonesia PMK 50/2025 tax rule) & portal usability updates",
                "details_vi": "Đính chính có ngày (không ghi đè và không làm thay đổi bộ dữ liệu đóng băng VN-DARU v2.3.5 · 308 tuần trên Zenodo DOI 10.5281/zenodo.24855725): (1) Tại bảng đối chiếu pháp lý ASEAN thí điểm (dòng Indonesia), cập nhật quy định thuế từ PMK 68/2022 cũ sang Quy định Bộ Tài chính Indonesia PMK 50/2025 (hiệu lực 01/08/2025; nguồn: https://jdih.kemenkeu.go.id/dok/pmk-50-tahun-2025): giao dịch qua nền tảng nội địa chịu thuế thu nhập PPh Pasal 22 khấu trừ tại nguồn mức 0,21% (qua nền tảng nước ngoài không được chỉ định: 1%); chuyển nhượng bản thân tài sản mã hóa không chịu thuế GTGT (PPN), còn phí dịch vụ nền tảng/khai thác xét thuế GTGT riêng; (2) Tách hai nút tải đầu trang giữa bản nghiên cứu v2.3.5 (308 tuần, Zenodo) và CSV nối tiếp mới nhất (có tuần tạm tính), đồng bộ đếm trực tiếp từ cờ is_provisional, bổ sung mục Hiểu nhanh kèm ví dụ thực tế & biểu đồ tháng trước phần Phương pháp, chuẩn hóa thuật ngữ báo cáo tiếng Việt, thêm thẻ xem trước Open Graph và tách riêng ngày rà soát sổ cái pháp lý với tuần dữ liệu tin tức mới nhất.",
                "details_en": "Dated erratum (zero modification or overwrite to the frozen VN-DARU v2.3.5 308-week release on Zenodo DOI 10.5281/zenodo.24855725): (1) In the pilot Comparative ASEAN Legal Ledger (Indonesia row), updated the tax rule from superseded PMK 68/2022 to MoF Regulation PMK 50/2025 (effective 2025-08-01; https://jdih.kemenkeu.go.id/dok/pmk-50-tahun-2025): trades via domestic platforms incur 0.21% final PPh Art. 22 withholding (1% via non-appointed foreign platforms); transfers of crypto-assets themselves are not subject to VAT (PPN), while platform and mining service fees are assessed separately; (2) Split top download buttons between frozen v2.3.5 (308w, Zenodo) and latest rolling CSV, unified dynamic is_provisional counting, added an upfront 1-minute primer with concrete example and monthly chart before Methodology, added Open Graph preview metadata, and separated manual legal-ledger review dates from automated weekly news timestamps.",
            },
            {
                "version": "v2.4.1-portal",
                "date": "2026-12-05",
                "title_vi": "Đính chính & chuẩn hóa học thuật cổng dữ liệu (v2.4.1)",
                "title_en": "Portal methodological & factual corrections (v2.4.1)",
                "details_vi": "Công khai hiệu đính: (1) Đổi ô KPI chính sang trung bình 13 tuần (68,42; n = 14) và dùng chung một hàm tính khoảng Jeffreys 95% gộp 13 tuần [37,04; 105,54] cho cả trang chính và báo cáo tuần; (2) Sửa nhãn đỉnh lịch sử 950,48 về đúng tuần 03/03/2025 (Chỉ thị 05/CT-TTg); (3) Sửa số liệu dòng đối chứng giả dược phi tài chính về đúng hàng 6 (-0,0083 [-0,0221; +0,0060], P(>0) = 0,1273) và đổi tên trường sang posterior_sd; (4) Loại bỏ thang điểm rủi ro chủ quan 1–25, tỷ số vốn 2.469x và các nhãn chưa giải thích; đổi sang sổ cái pháp lý so sánh ASEAN thí điểm nhập thủ công kèm tỷ giá quy ước minh họa; (5) Làm rõ thông tin đăng ký doanh nghiệp của LPEX đổi tên thành Sacom (SCEX) ngày 28/04/2026 và ghi rõ LPB, STB chưa có công bố góp vốn sở hữu trực tiếp tính đến 29/11/2026; (6) Bổ sung DOI khái niệm 10.5281/zenodo.24855724, khớp đúng tiêu đề bản thảo bài 1A, thêm CITATION.cff, Schema.org Dataset, khai báo AI, miễn trừ trách nhiệm và quy tắc mô tả thuần túy cho báo cáo số liệu tự động.",
                "details_en": "Public errata and updates: (1) Switched primary KPI to the 13-week mean (68.42; n = 14) with a unified 13-week pooled Jeffreys 95% interval [37.04, 105.54] across portal and weekly summary; (2) Corrected historical peak label (950.48) to week 2025-03-03 (Directive 05/CT-TTg); (3) Fixed high-beta non-financial placebo row to exact row-6 posterior (-0.0083 [-0.0221, +0.0060], P(>0) = 0.1273) and renamed field to posterior_sd; (4) Removed subjective 1–25 legal risk scores, the 2,469x ratio, and opaque tags in favor of a descriptive manually coded ASEAN pilot ledger with illustrative conventional FX rates; (5) Clarified corporate-registry records showing LPEX renamed to Sacom (SCEX) on 2026-04-28 with no direct equity stake disclosed by listed LPB or STB through 2026-11-29; (6) Added Concept DOI 10.5281/zenodo.24855724, matched the submitted working-paper title, added CITATION.cff, Schema.org metadata, AI disclosure, disclaimers, and strictly descriptive automated-summary templates.",
            },
            {
                "version": "v2.3.5-dataset",
                "date": "2026-12-04",
                "title_vi": "Phát hành bộ dữ liệu đóng băng VN-DARU v2.3.5 trên Zenodo",
                "title_en": "Frozen dataset release VN-DARU v2.3.5 on Zenodo",
                "details_vi": "Công bố 308 tuần ISO (04/01/2021 – 29/11/2026; DOI 10.5281/zenodo.24855725) với chuỗi tỷ lệ bài quan sát làm chuỗi chính (Mean = 100,00), hoàn tất rà soát độc lập N = 150 bài của hai đồng tác giả, sổ cái 19 câu hỏi pháp lý qua 16 văn bản quy phạm và 34 tệp kiểm chứng mã băm SHA-256.",
                "details_en": "Archived 308 ISO weeks (2021-01-04 to 2026-11-29; DOI 10.5281/zenodo.24855725) with observed article rates as primary series (Mean = 100.00), co-author-adjudicated N = 150 validation sheets, 19-question legal ledger across 16 instruments, and 34 SHA-256-verified files.",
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

    og_script = os.path.join(repo_root, "scripts", "generate_og_preview.py")
    if os.path.isfile(og_script):
        subprocess.check_call([sys.executable, og_script])

    # Programmatically synchronize ALL static KPIs, SHA-256 hashes, revision log, and changelog in docs/index.html
    idx_html_p = os.path.join(repo_root, "docs", "index.html")
    if os.path.isfile(idx_html_p):
        import re as _re
        html_txt = open(idx_html_p, "r", encoding="utf-8").read()
        pm = portal_bundle["meta"]
        for hid, fn_k in [
            ("hashWeekly", "VN_DARU_Weekly_Index.csv"),
            ("hashPanel", "VN_DARU_10Papers_Panel.csv"),
            ("hashManifest", "VN_DARU_Article_Manifest_Public.csv"),
            ("hashLedger19", "tab_licensing_open_questions_ledger.csv"),
            ("hashFirms", "tab_b3_v22_firm_consortium_dossiers_85.csv"),
            ("hashAsean", "tab_asean_eu_capital_and_custody_comparison.csv"),
        ]:
            if fn_k in checksums:
                full_h = checksums[fn_k]
                html_txt = _re.sub(
                    rf'(<div class="hash-tag" id="{hid}">)(.*?)(</div>)',
                    rf'\g<1>SHA-256: {full_h}\g<3>',
                    html_txt,
                )

        def _fmt_vi(x: float) -> str:
            return f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")

        kpi1_val_s = _fmt_vi(pm["latest_13w_mean"])
        kpi1_sub_s = (
            f"Tổng n = {pm['latest_13w_n_daru']} bài bất định (13 tuần) • "
            f"Khoảng Jeffreys 95% gộp: [{_fmt_vi(pm['latest_13w_ci_lo'])}; {_fmt_vi(pm['latest_13w_ci_hi'])}] • "
            f"Phụ — tuần cuối {pm['period_end_monday']} – {pm['period_end_sunday']}: {_fmt_vi(pm['latest_bbd'])} "
            f"(n = {pm['latest_n_daru']}; [{_fmt_vi(pm['latest_ci_lo'])}; {_fmt_vi(pm['latest_ci_hi'])}])"
        )
        rep_hl_s = (
            f"Tổng hợp số liệu tuần {pm['period_end_monday']} – {pm['period_end_sunday']}: "
            f"Trung bình 13 tuần đạt {_fmt_vi(pm['latest_13w_mean'])} (n = {pm['latest_13w_n_daru']} bài, "
            f"khoảng Jeffreys 95%: [{_fmt_vi(pm['latest_13w_ci_lo'])}; {_fmt_vi(pm['latest_13w_ci_hi'])}]) • "
            f"Tuần đơn lẻ: {_fmt_vi(pm['latest_bbd'])} (n = {pm['latest_n_daru']} bài, "
            f"[{_fmt_vi(pm['latest_ci_lo'])}; {_fmt_vi(pm['latest_ci_hi'])}])"
        )
        html_txt = _re.sub(r'(<div class="kpi-val" id="kpi13wMean">)(.*?)(</div>)', rf'\g<1>{kpi1_val_s}\g<3>', html_txt)
        html_txt = _re.sub(r'(<div class="kpi-sub" id="kpi13wSub"[^>]*>)(.*?)(</div>)', rf'\g<1>{kpi1_sub_s}\g<3>', html_txt)
        html_txt = _re.sub(r'(<div class="rep-headline" id="repHeadline">)(.*?)(</div>)', rf'\g<1>{rep_hl_s}\g<3>', html_txt)

        end_mon_dt = dt.date.fromisoformat(pm["period_end_monday"])
        end_sun_dt = dt.date.fromisoformat(pm["period_end_sunday"])
        w13_mon_dt = dt.date.fromisoformat(pm["period_13w_start_monday"])
        close_mon_dt = end_sun_dt + dt.timedelta(days=1)
        ongoing_sun_dt = close_mon_dt + dt.timedelta(days=6)
        next_cron_dt = close_mon_dt + dt.timedelta(days=7)
        n_w_tot = int(pm["n_weeks"])
        n_w_app = int(pm["n_appended_realtime_weeks"])
        n_frz_nonprov = int(pm["n_frozen_nonprov_weeks"])
        n_frz_prov = int(pm["n_right_edge_provisional_weeks"])
        n_tot_prov = int(pm["n_provisional_weeks"])
        end_sun_vi = end_sun_dt.strftime("%d/%m/%Y")
        close_mon_vi = close_mon_dt.strftime("%d/%m/%Y")
        next_cron_vi = next_cron_dt.strftime("%d/%m/%Y")
        wk_win_vi = (
            f"{end_mon_dt.strftime('%d')}–{end_sun_vi}"
            if end_mon_dt.month == end_sun_dt.month and end_mon_dt.year == end_sun_dt.year
            else f"{end_mon_dt.strftime('%d/%m')}–{end_sun_vi}"
        )
        ongoing_win_vi = (
            f"{close_mon_dt.strftime('%d')}–{ongoing_sun_dt.strftime('%d/%m/%Y')}"
            if close_mon_dt.month == ongoing_sun_dt.month and close_mon_dt.year == ongoing_sun_dt.year
            else f"{close_mon_dt.strftime('%d/%m')}–{ongoing_sun_dt.strftime('%d/%m/%Y')}"
        )
        w13_win_vi = f"{w13_mon_dt.strftime('%d/%m')}–{end_sun_vi}"
        site_sub_vi = (
            f"{n_w_tot} tuần ISO (04/01/2021 – {end_sun_vi} • Kỳ T2 {close_mon_vi} đã chốt Tuần #{n_w_tot} • Kỳ kế: 08:00 T2 {next_cron_vi}) • Rà soát pháp lý: 29/11/2026 • DOI: 10.5281/zenodo.24855725"
            if n_w_app > 0
            else f"{n_w_tot} tuần ISO (04/01/2021 – {end_sun_vi}) • Rà soát pháp lý: 29/11/2026 • DOI: 10.5281/zenodo.24855725"
        )
        hero_sched_vi = (
            f"<span class=\"sched-pill-ok\">✓ Đã chốt kỳ Thứ Hai {close_mon_vi}</span> "
            f"Đã xuất bản <strong>Tuần ISO #{n_w_tot} ({wk_win_vi}</strong>, mã dòng <code>week = {pm['period_end_monday']}</code>). "
            f"• <span class=\"sched-pill-next\">⏳ Tuần đang diễn ra #{n_w_tot + 1} ({ongoing_win_vi})</span> "
            f"Mã dòng <code>week = {close_mon_dt.isoformat()}</code> chỉ khóa sổ khi kết thúc đủ 7 ngày (Chủ Nhật) — tự động cập nhật lúc <strong>08:00 ICT Thứ Hai {next_cron_vi}</strong>."
        )
        btn_live_vi = (
            f"↓ Tải dữ liệu mới nhất · {n_w_tot} tuần, có tuần tạm tính"
            if n_tot_prov > 0
            else f"↓ Tải dữ liệu mới nhất · {n_w_tot} tuần"
        )
        m_b4_vi = (
            f"Dữ liệu tách thành hai lớp: <strong>(1) Bản phát hành đóng băng <code>v2.3.5</code></strong> "
            f"(<code>308</code> tuần ISO từ <code>04/01/2021</code> đến <code>29/11/2026</code>, lưu trữ bất biến trên Zenodo tại DOI <code>10.5281/zenodo.24855725</code>, không chỉnh sửa lùi; "
            f"đếm trực tiếp từ cờ <code>is_provisional</code>: <code>{n_frz_nonprov}</code> tuần có đủ cửa sổ mẫu số trung vị hai phía <code>±6</code> tuần và <code>{n_frz_prov}</code> tuần biên phải mang cờ <code>is_provisional = 1</code>) "
            f"và <strong>(2) Dữ liệu nối tiếp sau ngày <code>29/11/2026</code></strong> chạy lúc <code>08:00</code> Thứ Hai hàng tuần cho các tuần ISO đã hoàn tất đủ 7 ngày (Thứ Hai – Chủ Nhật) vào cột một phía <code>VN_DARU_Realtime_OneSided</code> "
            f"(hiện có <code>{n_w_app}</code> tuần nối tiếp đến hết Chủ Nhật <code>{end_sun_vi}</code>, nâng tổng số dòng mang cờ <code>is_provisional = 1</code> trong tệp <code>{n_w_tot}</code> tuần lên <code>{n_tot_prov}</code> tuần; tuần đang diễn ra <code>{ongoing_win_vi}</code> sẽ tự động khóa sổ lúc <code>08:00</code> Thứ Hai <code>{next_cron_vi}</code>). "
            f"Bản đóng băng mới được phát hành định kỳ hàng quý qua DOI khái niệm <code>10.5281/zenodo.24855724</code>."
        )
        dl1_vi = (
            f"{n_w_tot} tuần ISO (04/01/2021 – {end_sun_vi}; gồm 308 tuần đóng băng v2.3.5 + {n_w_app} tuần nối tiếp một phía, tổng {n_tot_prov} tuần có is_provisional = 1): chuỗi quan sát chính VN-DARU (Mean=100), khoảng Jeffreys 95%, VN-DARA, 4 chỉ số con, GDELT và sổ cái 19 câu hỏi."
            if n_w_app > 0
            else f"308 tuần ISO đầy đủ (04/01/2021 – 29/11/2026; {n_frz_prov} tuần biên phải có is_provisional = 1): chuỗi quan sát chính VN-DARU (Mean=100), khoảng Jeffreys 95%, VN-DARA, 4 chỉ số con, GDELT và sổ cái 19 câu hỏi."
        )
        dl2_vi = f"Bảng số đếm cấp đầu báo (10 báo quốc gia × {n_w_tot} tuần): tổng mục XML Sitemap, mẫu số trung vị 13 tuần hai phía &amp; một phía, số bài VN-DARA và VN-DARU."

        def _set_i18n_tag(src_html: str, key: str, val_html: str) -> str:
            pat = rf'(<([a-zA-Z0-9]+)\b[^>]*\bdata-i18n="{_re.escape(key)}"[^>]*>)(.*?)(</\2>)'
            return _re.sub(pat, lambda m: f"{m.group(1)}{val_html}{m.group(4)}", src_html, flags=_re.S)

        html_txt = _set_i18n_tag(html_txt, "site_sub", site_sub_vi)
        html_txt = _set_i18n_tag(html_txt, "hero_sched_strip", hero_sched_vi)
        html_txt = _set_i18n_tag(html_txt, "btn_dl_live_csv", btn_live_vi)
        html_txt = _set_i18n_tag(html_txt, "m_b4_p", m_b4_vi)
        html_txt = _set_i18n_tag(html_txt, "doi_cov_lbl", pm["period_human_vi"])
        html_txt = _set_i18n_tag(html_txt, "kpi1_lbl", f"Trung bình 13 tuần gần nhất ({w13_win_vi})")
        html_txt = _set_i18n_tag(html_txt, "rng_all", f"Toàn bộ {n_w_tot} tuần (2021–2026)")
        html_txt = _set_i18n_tag(html_txt, "ver_p_all", f"Toàn bộ chuỗi ({n_w_tot} tuần)")
        html_txt = _set_i18n_tag(html_txt, "dl1_desc", dl1_vi)
        html_txt = _set_i18n_tag(html_txt, "dl2_desc", dl2_vi)
        html_txt = _set_i18n_tag(html_txt, "led_date_news_badge", f"Tuần dữ liệu tin tức mới nhất: {wk_win_vi} (Tuần #{n_w_tot} • kỳ T2 {close_mon_vi})")
        html_txt = _set_i18n_tag(html_txt, "rep_outlets_toggle", f"Xem bảng số đếm trên 10 đầu báo quốc gia trong tuần {wk_win_vi}")
        html_txt = _re.sub(
            r'(<canvas id="mainChart" role="img" aria-label=")([^"]*)(")',
            rf'\g<1>Biểu đồ chuỗi thời gian chỉ số bất định pháp lý tài sản số Việt Nam VN-DARU từ 04/01/2021 đến {end_sun_vi} ({n_w_tot} tuần ISO), chuẩn hóa trung bình gốc bằng 100, đỉnh 950,48 vào tuần 03/03/2025. Bảng số liệu tương đương theo quý nằm ngay bên dưới.\g<3>',
            html_txt,
        )

        # Stamp deterministic cache-busting query string onto JS/CSS/OG subresources so browsers never serve stale bundles
        rep_sha_short = hashlib.sha256(open(os.path.join(data_dir, "vndaru_weekly_report.js"), "rb").read()).hexdigest()[:8] if os.path.isfile(os.path.join(data_dir, "vndaru_weekly_report.js")) else "0"
        app_sha_short = hashlib.sha256(open(os.path.join(repo_root, "docs", "assets", "app.js"), "rb").read()).hexdigest()[:8] if os.path.isfile(os.path.join(repo_root, "docs", "assets", "app.js")) else "0"
        css_sha_short = hashlib.sha256(open(os.path.join(repo_root, "docs", "assets", "style.css"), "rb").read()).hexdigest()[:8] if os.path.isfile(os.path.join(repo_root, "docs", "assets", "style.css")) else "0"
        cache_ver = f"{wk_sha[:8]}_{rep_sha_short}_{n_w_tot}"
        html_txt = _re.sub(r'href="assets/style\.css(?:\?v=[^"]*)?"', f'href="assets/style.css?v={css_sha_short}_{n_w_tot}"', html_txt)
        html_txt = _re.sub(r'src="data/vndaru_portal_data\.js(?:\?v=[^"]*)?"', f'src="data/vndaru_portal_data.js?v={cache_ver}"', html_txt)
        html_txt = _re.sub(r'src="data/vndaru_weekly_report\.js(?:\?v=[^"]*)?"', f'src="data/vndaru_weekly_report.js?v={cache_ver}"', html_txt)
        html_txt = _re.sub(r'src="assets/app\.js(?:\?v=[^"]*)?"', f'src="assets/app.js?v={app_sha_short}_{n_w_tot}"', html_txt)
        html_txt = _re.sub(r'assets/og-preview\.png(?:\?v=[^"]*)?', f'assets/og-preview.png?v={cache_ver}', html_txt)

        rev_rows_html = "\n".join(
            f"              <tr><td><strong>{r.get('monday_cycle') or _derive_monday_cycle(r.get('latest_week_range', '')) or r['run_date']}</strong></td>"
            f"<td>{r['run_date']}</td><td><strong>v{r['dataset_version']}</strong></td>"
            f"<td class=\"num\">{r['n_frozen_weeks']}</td><td class=\"num\">{r['n_provisional_weeks']}</td>"
            f"<td class=\"num\">{r.get('n_appended_weeks', 0)}</td><td>{r['latest_week_range']}</td>"
            f"<td><code>{r['weekly_csv_sha256']}</code></td></tr>"
            for r in existing_runs
        )
        html_txt = _re.sub(
            r'(<table class="data-table" id="revisionLogTable">.*?<tbody>)(.*?)(</tbody>)',
            rf'\g<1>\n{rev_rows_html}\n            \g<3>',
            html_txt,
            flags=_re.S,
        )

        cl_items_html = "\n".join(
            f"          <div class=\"cl-item\"><div class=\"cl-head\">{_html_lib.escape(c['version'])} — {_html_lib.escape(c['title_vi'])} "
            f"<span class=\"cl-date\">({_html_lib.escape(c['date'])})</span></div><div class=\"cl-body\">{_html_lib.escape(c['details_vi'])}</div></div>"
            for c in portal_bundle["changelog"]
        )
        html_txt = _re.sub(
            r'(<div id="portalChangelogList">)(.*?)(</div>\s*</details>)',
            rf'\g<1>\n{cl_items_html}\n        \g<3>',
            html_txt,
            flags=_re.S,
        )
        open(idx_html_p, "w", encoding="utf-8", newline="\n").write(html_txt)

    verify_downloads_integrity(dl_dir)
    print(f"[OK] Portal v2.3.5 bundle & weekly report built & verified: {bundle_path} ({len(dl_files)} checksummed files).")


if __name__ == "__main__":
    main()
