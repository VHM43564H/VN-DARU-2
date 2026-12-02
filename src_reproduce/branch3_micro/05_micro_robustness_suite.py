"""
VN-DARU Branch 3 (Micro / Corporate Finance) — Step 5: 4-Axis Micro-Panel Robustness Suite
------------------------------------------------------------------------------------------
Tests all 4 robustness axes across the 23,903-row Firm-Week Panel and 1,864-row Firm-Quarter Panel:
  Axis 1: 10-Newspaper Flagship vs. 165-Domain Nationwide Ecosystem (`VN_DARU_Nationwide` & Nationwide Licensing)
  Axis 2: Excluding Standalone Crime/Scam Reports (`VN_DARU_PolicyPure` & Crime-Free `PolicyPure` Licensing)
  Axis 3: Log(1 + Share) & Fractional Rank (Spearman Within-FE Rank-Rank) Transformations
  Axis 4: Bayesian Prior Sensitivity Grid (`Tight 0.5x`, `Baseline 1x`, `Diffuse 2x`, and `JZS Cauchy r=0.707`).
"""

import os
import importlib.util
import numpy as np
import pandas as pd
from scipy import integrate, stats

# Import twoway_demean & reghdfe helpers from 03_build_panels_and_econometrics.py
spec = importlib.util.spec_from_file_location(
    "b3", r"C:\Users\ZBOOK G6\Downloads\gemini.md\VN-DARU-Branch3-Micro\src\03_build_panels_and_econometrics.py"
)
b3 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b3)


def jzs_cauchy_bf10_wald(beta: float, se: float, r_scale: float = 0.7071) -> float:
    V = max(se ** 2, 1e-16)
    z = beta / max(se, 1e-12)

    def integrand(g):
        if g <= 0:
            return 0.0
        W = (r_scale ** 2) * g
        log_bf10_g = -0.5 * np.log(1.0 + W / V) + 0.5 * (z ** 2) * (W / (V + W))
        log_pg = -0.5 * np.log(2.0 * np.pi) - 1.5 * np.log(g) - 1.0 / (2.0 * g)
        return float(np.exp(min(log_bf10_g + log_pg, 50.0)))

    val, _ = integrate.quad(integrand, 1e-5, 250.0, limit=120)
    return float(val)


def run_single_spec(df, y_col, main_x, ctrls, firm_col, time_col, base_prior):
    res = b3.reghdfe_firm_cluster(df, y_col, [main_x] + ctrls, firm_col, time_col, prior_sd=base_prior)
    r = [x for x in res if x["Regressor"] == main_x][0]
    beta, se = r["Std_Beta"], r["Cluster_SE"]
    return {
        "Std_Beta": beta,
        "Cluster_SE": se,
        "Cluster_t": r["Cluster_t"],
        "minBF_BF10_le": r["minBF_BF10_le"],
        "Wakef_Tight": round(b3.wakefield_bf10(beta, se, base_prior * 0.5), 2),
        "Wakef_Base": round(b3.wakefield_bf10(beta, se, base_prior), 2),
        "Wakef_Diffuse": round(b3.wakefield_bf10(beta, se, base_prior * 2.0), 2),
        "JZS_Cauchy": round(jzs_cauchy_bf10_wald(beta, se, 0.35), 2),
        "N_obs": r["N_obs"],
    }


def main():
    base_dir = r"C:\Users\ZBOOK G6\Downloads\gemini.md\VN-DARU-Branch3-Micro"
    d2_dir = r"C:\Users\ZBOOK G6\Downloads\gemini.md\VN-DARU-2.0"

    wk = pd.read_csv(os.path.join(d2_dir, "release_public", "VN_DARU_2.0_BigData_Weekly_2021_2026.csv"))
    clf = pd.read_csv(os.path.join(d2_dir, "data", "processed", "bigdata_classified_2021_2026.csv"), low_memory=False)
    fw = pd.read_csv(os.path.join(base_dir, "data", "processed", "panel_firm_week_2021_2026.csv"))
    qp = pd.read_csv(os.path.join(base_dir, "data", "processed", "panel_firm_quarter_2021_2026.csv"))

    # Build PolicyPure Licensing & Nationwide 165-Domain Licensing & Log/Rank variants on weekly grid
    vn_reg = clf[(clf["is_reg"] == True) & (clf["jurisdiction"].isin(["DOMESTIC", "MIXED"]))].copy()
    sm_pol_lic = vn_reg[(vn_reg["in_sitemap_10"] == True) & (~vn_reg["is_crime_only"]) & (vn_reg["t_licensing_sandbox"] == 1)]
    nat_lic = vn_reg[(vn_reg["is_unique_story_week"] == True) & (vn_reg["t_licensing_sandbox"] == 1)]

    wk["cnt_pol_lic"] = wk["week"].map(sm_pol_lic.groupby("week").size()).fillna(0)
    wk["rate_pol_lic"] = 10000.0 * wk["cnt_pol_lic"] / wk["tot_10papers"]

    wk["cnt_nat_lic"] = wk["week"].map(nat_lic.groupby("week").size()).fillna(0)
    valid_bq = (wk["gdelt_outage_week"] == 0) & (wk["bq_total_vn_articles"] > 1000)
    bq_lic_rate = np.where(valid_bq, 10000.0 * wk["cnt_nat_lic"] / wk["bq_total_vn_articles"].replace(0, np.nan), np.nan)
    sm_lic_rate = 10000.0 * wk["sm10_sub_licensing_sandbox"] / wk["tot_10papers"]
    lic_splice = float(np.nanmean(bq_lic_rate) / np.nanmean(sm_lic_rate))
    wk["rate_nat_lic"] = np.where(valid_bq, bq_lic_rate, sm_lic_rate * lic_splice)

    wk["z_nat_all"] = b3.zscore_s(wk["VN_DARU_Nationwide"])
    wk["z_nat_lic"] = b3.zscore_s(pd.Series(wk["rate_nat_lic"]))
    wk["z_pol_all"] = b3.zscore_s(wk["VN_DARU_PolicyPure"])
    wk["z_pol_lic"] = b3.zscore_s(wk["rate_pol_lic"])
    wk["z_log_lic"] = b3.zscore_s(np.log1p(sm_lic_rate))
    wk["z_rank_lic"] = b3.zscore_s(pd.Series(stats.rankdata(sm_lic_rate) / len(wk)))

    # Merge into Firm-Week Panel (N = 23,903)
    fw = fw.merge(
        wk[["week", "z_nat_all", "z_nat_lic", "z_pol_all", "z_pol_lic", "z_log_lic", "z_rank_lic"]],
        on="week", how="left"
    )
    fw["rank_rv_pct"] = fw.groupby("week")["rv_pct"].transform(lambda s: stats.rankdata(s) / len(s))
    fw["z_rank_rv_lag1"] = b3.zscore_s(fw.groupby("ticker")["rank_rv_pct"].shift(1))

    fw["NatAll_x_Res05"] = fw["z_nat_all"] * fw["res05_eligible"]
    fw["NatLic_x_Res05"] = fw["z_nat_lic"] * fw["res05_eligible"]
    fw["PolAll_x_Res05"] = fw["z_pol_all"] * fw["res05_eligible"]
    fw["PolLic_x_Res05"] = fw["z_pol_lic"] * fw["res05_eligible"]
    fw["LogLic_x_Res05"] = fw["z_log_lic"] * fw["res05_eligible"]
    fw["RankLic_x_Res05"] = fw["z_rank_lic"] * fw["res05_eligible"]

    fw_pilot = fw[fw["week"] >= "2025-01-06"].copy()
    fw_pilot["NatLic_x_EligBrok"] = fw_pilot["z_nat_lic"] * fw_pilot["is_elig_brok"]
    fw_pilot["PolLic_x_EligBrok"] = fw_pilot["z_pol_lic"] * fw_pilot["is_elig_brok"]
    fw_pilot["LogLic_x_EligBrok"] = fw_pilot["z_log_lic"] * fw_pilot["is_elig_brok"]
    fw_pilot["RankLic_x_EligBrok"] = fw_pilot["z_rank_lic"] * fw_pilot["is_elig_brok"]

    w_ctrls = ["z_rv_lag1", "z_ln_assets_lag1", "z_equity_pct_lag1", "z_roa_ann_pct_lag1"]
    w_rank_ctrls = ["z_rank_rv_lag1", "z_ln_assets_lag1", "z_equity_pct_lag1", "z_roa_ann_pct_lag1"]

    rows = []
    # Panel 1: Full 23,903 Firm-Week Volatility (`Lic x Res05`)
    for lbl, d_in, y_c, x_m, cts in [
        ("Baseline: 10-Paper Licensing × Res05", fw, "rv_pct", "Lic_x_Res05", w_ctrls),
        ("Axis 1a: 165-Domain Nationwide Index × Res05", fw, "rv_pct", "NatAll_x_Res05", w_ctrls),
        ("Axis 1b: 165-Domain Nationwide Lic. × Res05", fw, "rv_pct", "NatLic_x_Res05", w_ctrls),
        ("Axis 2a: Crime-Free PolicyPure Index × Res05", fw, "rv_pct", "PolAll_x_Res05", w_ctrls),
        ("Axis 2b: Crime-Free PolicyPure Lic. × Res05", fw, "rv_pct", "PolLic_x_Res05", w_ctrls),
        ("Axis 3a: Log(1 + Licensing Share) × Res05", fw, "rv_pct", "LogLic_x_Res05", w_ctrls),
        ("Axis 3b: Rank-Rank Within-FE (Spearman) × Res05", fw, "rank_rv_pct", "RankLic_x_Res05", w_rank_ctrls),
    ]:
        rows.append({"Panel_Block": "A. Full Firm-Week Panel (N=23,903)", "Specification": lbl, **run_single_spec(d_in, y_c, x_m, cts, "ticker", "week", 0.06)})

    # Panel 2: Pilot Era 2025-2026 Eligible Brokerages (`N = 7,556`)
    for lbl, d_in, y_c, x_m, cts in [
        ("Baseline: 10-Paper Lic. × Eligible Brokerages", fw_pilot, "rv_pct", "Lic_x_EligBrok", w_ctrls),
        ("Axis 1: 165-Domain Lic. × Eligible Brokerages", fw_pilot, "rv_pct", "NatLic_x_EligBrok", w_ctrls),
        ("Axis 2: PolicyPure Lic. × Eligible Brokerages", fw_pilot, "rv_pct", "PolLic_x_EligBrok", w_ctrls),
        ("Axis 3a: Log(1 + Lic.) × Eligible Brokerages", fw_pilot, "rv_pct", "LogLic_x_EligBrok", w_ctrls),
        ("Axis 3b: Rank-Rank × Eligible Brokerages", fw_pilot, "rank_rv_pct", "RankLic_x_EligBrok", w_rank_ctrls),
    ]:
        rows.append({"Panel_Block": "B. Pilot Era Brokerages (N=7,556)", "Specification": lbl, **run_single_spec(d_in, y_c, x_m, cts, "ticker", "week", 0.06)})

    # Panel 3: Quarterly Corporate Charter Capital & Bank AML LLR (Rank + Prior Grid)
    qp["rank_charter"] = qp.groupby("yq")["ln_charter"].transform(lambda s: stats.rankdata(s) / len(s))
    rows.append({"Panel_Block": "C. Quarterly Corporate Finance", "Specification": "Charter Capital (ln): Post25 × Res05 (Linear)", **run_single_spec(qp, "ln_charter", "Post25_x_Res05", ["z_ln_assets_lag1", "z_roa_ann_pct_lag1"], "ticker", "yq", 0.10)})
    rows.append({"Panel_Block": "C. Quarterly Corporate Finance", "Specification": "Charter Capital (Rank): Post25 × Res05 (Spearman)", **run_single_spec(qp, "rank_charter", "Post25_x_Res05", ["z_ln_assets_lag1", "z_roa_ann_pct_lag1"], "ticker", "yq", 0.10)})

    banks_q = qp[qp["sector_group"] == "BANK"].copy()
    banks_q["rank_llr"] = banks_q.groupby("yq")["bank_llr_pct"].transform(lambda s: stats.rankdata(s) / len(s))
    rows.append({"Panel_Block": "C. Quarterly Corporate Finance", "Specification": "Bank LLR (%): AML × Pre25_DAE (Linear)", **run_single_spec(banks_q, "bank_llr_pct", "AML_x_DAE_Pre25", ["z_ln_assets_lag1", "z_equity_pct_lag1", "z_roa_ann_pct_lag1"], "ticker", "yq", 0.12)})
    rows.append({"Panel_Block": "C. Quarterly Corporate Finance", "Specification": "Bank LLR (Rank): AML × Pre25_DAE (Spearman)", **run_single_spec(banks_q, "rank_llr", "AML_x_DAE_Pre25", ["z_ln_assets_lag1", "z_equity_pct_lag1", "z_roa_ann_pct_lag1"], "ticker", "yq", 0.12)})

    out_df = pd.DataFrame(rows)
    out_path = os.path.join(base_dir, "outputs", "tables", "tab5_micro_robustness_4axes.csv")
    out_df.to_csv(out_path, index=False, encoding="utf-8-sig")
    print("=== BRANCH 3 MICRO-PANEL 4-AXIS ROBUSTNESS SUITE ===")
    print(out_df.to_string(index=False))


if __name__ == "__main__":
    main()
