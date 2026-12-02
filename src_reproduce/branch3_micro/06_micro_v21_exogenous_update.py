"""
VN-DARU Branch 3 (Micro / Corporate Finance) — Step 06: Exogenous v2.1 Re-Estimation
------------------------------------------------------------------------------------
Updates Branch 3 firm-week and firm-quarter econometric tables using:
  1. Rebuilt 308-complete-week `VN-DARU v2.1` series (`VN_DARU_v21_Weekly_308wks.csv`),
     strictly purging all sample-firm mentions (`SUB_licensing_Exo` & `SUB_licensing_U_Exo`).
  2. Pre-2025 market-beta × market volatility/turnover controls and High-Beta Non-Financial Placebo.
  3. Two-Way Clustered Standard Errors (`Firm × Week` / `Firm × Quarter`, Cameron-Gelbach-Miller 2011)
     alongside single pre-committed JZS Cauchy (`r = 0.707`) Bayes factors and 95% CIs.
"""

import importlib.util
import os
import numpy as np
import pandas as pd

spec = importlib.util.spec_from_file_location(
    "econ21",
    os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "VN-DARU-2.0", "src", "08_09_rigorous_econometrics_and_figures.py")),
)
econ21 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(econ21)


def main():
    b3_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    d2_dir = os.path.abspath(os.path.join(b3_dir, "..", "VN-DARU-2.0"))
    out_tab = os.path.join(b3_dir, "outputs", "tables")
    os.makedirs(out_tab, exist_ok=True)

    wk21 = pd.read_csv(os.path.join(d2_dir, "release_public", "VN_DARU_v21_Weekly_308wks.csv"))
    mkt = pd.read_csv(os.path.join(d2_dir, "data", "processed", "weekly_market_benchmarks_2021_2026.csv"))
    wk21 = wk21.merge(mkt[["week", "vnindex_rv", "vnindex_lvol"]], on="week", how="left")

    fw = pd.read_csv(os.path.join(b3_dir, "data", "processed", "panel_firm_week_2021_2026.csv"))
    fq = pd.read_csv(os.path.join(b3_dir, "data", "processed", "panel_firm_quarter_2021_2026.csv"))
    f_ex = pd.read_csv(os.path.join(d2_dir, "outputs", "tables", "tab_v21_exante_2024Q4_firm_classification.csv"))

    # --- 1. Firm-Week Panel (Restricted to <= 2026-11-23 complete weeks, Firm-Purged Exo Indices) ---
    fw = fw[fw["week"] <= "2026-11-23"].copy()
    fw = fw.merge(
        wk21[["week", "VN_DARU", "SUB_licensing_Exo", "SUB_licensing_U_Exo", "RATE_creating_exo_per10k", "RATE_resolving_exo_per10k", "vnindex_rv", "vnindex_lvol"]],
        on="week", how="inner"
    )
    fw = fw.merge(f_ex[["ticker", "beta_pre2025", "high_beta_placebo"]], on="ticker", how="left")
    fw = fw.dropna(subset=["rv_pct", "z_rv_lag1", "z_ln_assets_lag1", "z_equity_pct_lag1", "z_roa_ann_pct_lag1", "vnindex_rv"]).copy().reset_index(drop=True)

    fw["y_rv_z"] = econ21.zstd(fw["rv_pct"].values)
    fw["y_vol_z"] = econ21.zstd(fw["log_vol"].values)
    fw["beta_vni_rv"] = econ21.zstd((fw["beta_pre2025"] * fw["vnindex_rv"]).values)
    fw["beta_vni_vol"] = econ21.zstd((fw["beta_pre2025"] * fw["vnindex_lvol"].fillna(fw["vnindex_lvol"].median())).values)

    fw["daru_z"] = econ21.zstd(fw["VN_DARU"].values)
    fw["lic_exo_z"] = econ21.zstd(fw["SUB_licensing_Exo"].values)
    fw["lic_u_exo_z"] = econ21.zstd(fw["SUB_licensing_U_Exo"].values)

    fw["daru_x_res05"] = fw["daru_z"] * fw["res05_eligible"]
    fw["lic_exo_x_res05"] = fw["lic_exo_z"] * fw["res05_eligible"]
    fw["lic_u_exo_x_res05"] = fw["lic_u_exo_z"] * fw["res05_eligible"]
    fw["lic_exo_x_brok"] = fw["lic_exo_z"] * fw["is_elig_brok"]
    fw["lic_exo_x_hbplacebo"] = fw["lic_exo_z"] * fw["high_beta_placebo"]

    base_ctrls = ["z_rv_lag1", "z_ln_assets_lag1", "z_equity_pct_lag1", "z_roa_ann_pct_lag1", "beta_vni_rv", "beta_vni_vol"]
    vol_ctrls = ["z_lvol_lag1", "z_ln_assets_lag1", "z_equity_pct_lag1", "z_roa_ann_pct_lag1", "beta_vni_rv", "beta_vni_vol"]

    rows_w = []
    for lbl, sub_d, y_c, x_c, ctrls in [
        ("1. Full 2021-26: Strict VN-DARU × Res05_Eligible", fw, "y_rv_z", "daru_x_res05", base_ctrls),
        ("2. Full 2021-26: Exo-Licensing × Res05_Eligible", fw, "y_rv_z", "lic_exo_x_res05", base_ctrls),
        ("3. Full 2021-26: Strict-U Exo-Lic × Res05_Eligible", fw, "y_rv_z", "lic_u_exo_x_res05", base_ctrls),
        ("4. Full 2021-26: Exo-Licensing × High-Beta Placebo", fw, "y_rv_z", "lic_exo_x_hbplacebo", base_ctrls),
        ("5. Drop Res 05 Week (2025-09-08): Exo-Lic × Res05", fw[fw["week"] != "2025-09-08"], "y_rv_z", "lic_exo_x_res05", base_ctrls),
        ("6. 2025-26 Transition: Exo-Lic × Eligible Brokers", fw[fw["week"] >= "2025-01-06"], "y_rv_z", "lic_exo_x_brok", base_ctrls),
        ("7. 2025-26 Drop Res 05 Week: Exo-Lic × Eligible Brokers", fw[(fw["week"] >= "2025-01-06") & (fw["week"] != "2025-09-08")], "y_rv_z", "lic_exo_x_brok", base_ctrls),
        ("8. Trading Volume (ln): Exo-Lic × Res05_Eligible", fw, "y_vol_z", "lic_exo_x_res05", vol_ctrls),
    ]:
        b, se, t_st, pv, r2, n_o, nf, nt = econ21.twoway_fe_cgm(sub_d, y_c, [x_c] + ctrls, "ticker", "week")
        rows_w.append({
            "Model": lbl,
            "Beta": round(float(b[0]), 4),
            "TwoWay_SE": round(float(se[0]), 4),
            "CI95": f"[{b[0]-1.96*se[0]:+.4f}, {b[0]+1.96*se[0]:+.4f}]",
            "t_stat": round(float(t_st[0]), 2),
            "p_val": round(float(pv[0]), 4),
            "JZS_BF10": econ21.fmt_bf(econ21.jzs_t_bf10(t_st[0], n_eff=min(nf, nt), df=min(nf, nt) - 1)),
            "Within_R2_pct": round(100.0 * r2, 2),
            "N_Obs": n_o,
        })
    df_rw = pd.DataFrame(rows_w)
    df_rw.to_csv(os.path.join(out_tab, "tab_b3_v21_equity_twoway_cluster.csv"), index=False)
    print("=== BRANCH 3 v2.1: EXOGENOUS FIRM-WEEK EQUITY MODELS (TWO-WAY CLUSTERED SEs) ===")
    print(df_rw.to_string(index=False))

    # --- 2. Quarterly Corporate Finance & Banking Channels (v2.1 Quarterly Aggregated Indices) ---
    wk21["dt"] = pd.to_datetime(wk21["week"])
    wk21["yq"] = wk21["dt"].dt.year.astype(str) + "Q" + wk21["dt"].dt.quarter.astype(str)
    q_idx = wk21.groupby("yq", as_index=False).agg(
        q_lic_exo=("SUB_licensing_Exo", "mean"),
        q_aml_v21=("SUB_aml_fatf", "mean"),
    )
    fq = fq.merge(q_idx, on="yq", how="inner")
    fq = fq.dropna(subset=["z_ln_assets_lag1", "z_equity_pct_lag1", "z_roa_ann_pct_lag1"]).copy().reset_index(drop=True)
    fq["q_lic_exo_z"] = econ21.zstd(fq["q_lic_exo"].values)
    fq["q_aml_z"] = econ21.zstd(fq["q_aml_v21"].values)
    fq["post25_x_res05"] = (fq["yq"] >= "2025Q1").astype(float) * fq["res05_eligible"]
    fq["post25_x_brok"] = (fq["yq"] >= "2025Q1").astype(float) * fq["is_elig_brok"]
    fq["lic_exo_x_res05"] = fq["q_lic_exo_z"] * fq["res05_eligible"]
    fq["aml_x_pre25dae"] = fq["q_aml_z"] * econ21.zstd(fq["Firm_DAE_Pre2025"].values)

    q_ctrls_full = ["z_ln_assets_lag1", "z_equity_pct_lag1", "z_roa_ann_pct_lag1"]
    q_ctrls_nocollider = ["z_roa_ann_pct_lag1"]
    rows_q = []
    for lbl, sub_q, y_raw_c, x_c, q_c in [
        ("1a. Charter Capital (ln): Post_2025 × Res05_Brokers (No Equity Collider)", fq.dropna(subset=["ln_charter"]), "ln_charter", "post25_x_brok", q_ctrls_nocollider),
        ("1b. Charter Capital (ln): Post_2025 × Res05_Eligible (Full Controls)", fq.dropna(subset=["ln_charter"]), "ln_charter", "post25_x_res05", q_ctrls_full),
        ("2. Gross IT & Software Stock (ln): Exo-Lic × Res05_Eligible", fq.dropna(subset=["ln_gross_it"]), "ln_gross_it", "lic_exo_x_res05", q_ctrls_full),
        ("3. Banks Loan-Loss Reserve (% Loans): AML × Pre25_DAE", fq[(fq["sector_group"] == "BANK")].dropna(subset=["bank_llr_pct"]), "bank_llr_pct", "aml_x_pre25dae", q_ctrls_full),
        ("4. Banks Credit Provisioning (bps): AML × Pre25_DAE", fq[(fq["sector_group"] == "BANK")].dropna(subset=["bank_credit_cost_bps"]), "bank_credit_cost_bps", "aml_x_pre25dae", q_ctrls_full),
    ]:
        d_sub = sub_q.copy()
        d_sub["y_z"] = econ21.zstd(d_sub[y_raw_c].values)
        b, se, t_st, pv, r2, n_o, nf, nt = econ21.twoway_fe_cgm(d_sub, "y_z", [x_c] + q_c, "ticker", "yq")
        rows_q.append({
            "Quarterly_Model": lbl,
            "Beta": round(float(b[0]), 4),
            "TwoWay_SE": round(float(se[0]), 4),
            "CI95": f"[{b[0]-1.96*se[0]:+.4f}, {b[0]+1.96*se[0]:+.4f}]",
            "t_stat": round(float(t_st[0]), 2),
            "p_val": round(float(pv[0]), 4),
            "JZS_BF10": econ21.fmt_bf(econ21.jzs_t_bf10(t_st[0], n_eff=min(nf, nt), df=min(nf, nt) - 1)),
            "Within_R2_pct": round(100.0 * r2, 2),
            "N_Obs": n_o,
        })
    df_rq = pd.DataFrame(rows_q)
    df_rq.to_csv(os.path.join(out_tab, "tab_b3_v21_quarterly_twoway_cluster.csv"), index=False)
    print("\n=== BRANCH 3 v2.1: QUARTERLY VAS CORPORATE FINANCE & BANKING CHANNELS ===")
    print(df_rq.to_string(index=False))


if __name__ == "__main__":
    main()
