"""
VN-DARU Branch 3 (Micro / Corporate Finance) — Step 3: Panel Construction & Two-Way FE Econometrics
---------------------------------------------------------------------------------------------------
Merges frozen `VN-DARU 2.0` (`release_public/VN_DARU_2.0_BigData_Weekly_2021_2026.csv`, READ-ONLY)
with institutional accounting & daily equity data across 85 listed Vietnamese firms (2021-2026):
  - Panel A: High-Frequency Firm-Week Equity Panel (25,728 firm-weeks, Firm FE + Week FE)
  - Panel B: Corporate Finance Firm-Quarter VAS Panel (1,951 firm-quarters, Firm FE + Quarter FE)
  - Exact Two-Way Within Estimator (`reghdfe` equivalent) + Arellano Firm-Clustered SEs
  - Zero-mean macro index standardization prior to interaction + Full Bayesian Inference.
"""

import os
import numpy as np
import pandas as pd


def held_ott_min_bf10(z: float) -> float:
    az = abs(float(z))
    if az <= 1.0:
        return 1.0
    log_bf = 0.5 * az * az - np.log(az) - 0.5
    return float(np.exp(min(log_bf, 20.0)))


def wakefield_bf10(beta: float, se: float, prior_sd: float = 0.08) -> float:
    V = max(se ** 2, 1e-16)
    W = prior_sd ** 2
    z = beta / max(se, 1e-12)
    log_bf01 = 0.5 * np.log(1.0 + W / V) - 0.5 * (z ** 2) * (W / (V + W))
    return float(np.exp(-min(max(log_bf01, -20.0), 20.0)))


def zscore_s(s: pd.Series) -> pd.Series:
    sd = float(s.std(ddof=1))
    if sd == 0 or np.isnan(sd):
        return pd.Series(0.0, index=s.index)
    return (s - float(s.mean())) / sd


def winsorize_s(s: pd.Series, p: float = 0.01) -> pd.Series:
    valid = s.dropna()
    if len(valid) < 10:
        return s
    lo, hi = valid.quantile(p), valid.quantile(1.0 - p)
    return s.clip(lower=lo, upper=hi)


def twoway_demean(M: np.ndarray, firm_ids: np.ndarray, time_ids: np.ndarray, tol: float = 1e-11, max_iter: int = 150) -> np.ndarray:
    """Exact alternating-projections two-way within transformation for unbalanced panels."""
    X = M.astype(float).copy()
    f_codes, f_inv = np.unique(firm_ids, return_inverse=True)
    t_codes, t_inv = np.unique(time_ids, return_inverse=True)
    n_f, n_t = len(f_codes), len(t_codes)
    f_counts = np.bincount(f_inv, minlength=n_f)[:, None]
    t_counts = np.bincount(t_inv, minlength=n_t)[:, None]

    for _ in range(max_iter):
        prev = X.copy()
        f_sum = np.zeros((n_f, X.shape[1]))
        np.add.at(f_sum, f_inv, X)
        X -= (f_sum / np.maximum(f_counts, 1))[f_inv]
        t_sum = np.zeros((n_t, X.shape[1]))
        np.add.at(t_sum, t_inv, X)
        X -= (t_sum / np.maximum(t_counts, 1))[t_inv]
        if np.max(np.abs(X - prev)) < tol:
            break
    return X


def reghdfe_firm_cluster(df: pd.DataFrame, y_col: str, x_cols: list[str], firm_col: str, time_col: str, prior_sd: float = 0.08):
    """Two-way FE OLS (`Firm FE + Time FE`) with exact Arellano `vce(cluster firm)` SEs and Bayes factors.
    Standardizes `y` by its sample SD so `Beta` measures SD change in `y` per 1-unit (1-SD) shock in `X`.
    """
    sub = df[[firm_col, time_col, y_col] + x_cols].dropna().copy()
    f_cnt = sub[firm_col].value_counts()
    t_cnt = sub[time_col].value_counts()
    sub = sub[sub[firm_col].isin(f_cnt[f_cnt >= 2].index) & sub[time_col].isin(t_cnt[t_cnt >= 2].index)].reset_index(drop=True)

    n = len(sub)
    firms = sub[firm_col].values
    times = sub[time_col].values
    G = len(np.unique(firms))
    T = len(np.unique(times))
    k = len(x_cols)

    y_raw = sub[y_col].values.astype(float)
    y_sd = float(np.std(y_raw, ddof=1))
    if y_sd == 0:
        return []
    y_std = (y_raw - float(np.mean(y_raw))) / y_sd
    X_raw = sub[x_cols].values.astype(float)

    dm = twoway_demean(np.column_stack([y_std, X_raw]), firms, times)
    y_til = dm[:, 0]
    X_til = dm[:, 1:]

    XtX_inv = np.linalg.inv(X_til.T @ X_til)
    beta = XtX_inv @ (X_til.T @ y_til)
    resid = y_til - X_til @ beta

    _, f_inv = np.unique(firms, return_inverse=True)
    score_g = np.zeros((G, k))
    np.add.at(score_g, f_inv, X_til * resid[:, None])
    meat = score_g.T @ score_g

    df_absorbed = G + T - 1 + k
    dof_adj = (G / max(G - 1, 1)) * ((n - 1) / max(n - df_absorbed, 1))
    cov = dof_adj * (XtX_inv @ meat @ XtX_inv)
    se = np.sqrt(np.maximum(np.diag(cov), 1e-16))
    t_stat = beta / se
    denom = float(np.sum(y_til ** 2))
    within_r2 = 1.0 - float(np.sum(resid ** 2)) / denom if denom > 0 else 0.0

    out = []
    for j, col in enumerate(x_cols):
        out.append({
            "Regressor": col,
            "Std_Beta": round(float(beta[j]), 4),
            "Cluster_SE": round(float(se[j]), 4),
            "Cluster_t": round(float(t_stat[j]), 2),
            "minBF_BF10_le": round(held_ott_min_bf10(t_stat[j]), 2),
            "Wakefield_BF10": round(wakefield_bf10(beta[j], se[j], prior_sd=prior_sd), 2),
            "Within_R2_pct": round(100.0 * within_r2, 2),
            "N_obs": n,
            "N_firms": G,
            "N_periods": T,
        })
    return out


def main():
    base_dir = r"C:\Users\ZBOOK G6\Downloads\gemini.md\VN-DARU-Branch3-Micro"
    os.makedirs(os.path.join(base_dir, "outputs", "tables"), exist_ok=True)
    os.makedirs(os.path.join(base_dir, "data", "processed"), exist_ok=True)

    vndaru_path = r"C:\Users\ZBOOK G6\Downloads\gemini.md\VN-DARU-2.0\release_public\VN_DARU_2.0_BigData_Weekly_2021_2026.csv"
    vn_wk = pd.read_csv(vndaru_path)
    dae = pd.read_csv(os.path.join(base_dir, "data", "processed", "firm_digital_asset_exposure_85.csv"))
    q_raw = pd.read_csv(os.path.join(base_dir, "data", "raw", "firms_quarterly_vas_2020_2026.csv"))
    d_raw = pd.read_csv(os.path.join(base_dir, "data", "raw", "firms_daily_ohlcv_2021_2026.csv"))

    # --- Table 1: Institutional Universe & Exposure Summary ---
    sec_sum = dae.groupby("sector_group").agg(
        N_Firms=("ticker", "count"),
        Res05_Eligible_N=("res05_eligible", "sum"),
        Mean_Assets_24Q4_Bn=("assets_2024q4_bn", "mean"),
        Mean_Equity_24Q4_Bn=("eq_2024q4_bn", "mean"),
        Mean_Charter_24Q4_Bn=("charter_2024q4_bn", "mean"),
        Mean_Raw_DAE_Pre25=("raw_dae_pre2025", "mean"),
        Mean_Raw_DAE_Full=("raw_dae_full", "mean"),
        Mean_Z_DAE_Full=("Firm_DAE_Full", "mean"),
    ).reset_index().round(2)
    sec_sum.to_csv(os.path.join(base_dir, "outputs", "tables", "tab1_sector_exposure_summary.csv"), index=False, encoding="utf-8-sig")
    print("=== TABLE 1: INSTITUTIONAL UNIVERSE & DIGITAL-ASSET EXPOSURE SUMMARY (85 FIRMS) ===")
    print(sec_sum.to_string(index=False))

    # --- Zero-Mean Standardization of Frozen VN-DARU 2.0 Weekly & Quarterly Series ---
    vn_wk["dt"] = pd.to_datetime(vn_wk["week"])
    vn_wk["year"] = vn_wk["dt"].dt.year
    vn_wk["quarter"] = vn_wk["dt"].dt.quarter
    vn_wk["creating_share"] = 10000.0 * vn_wk["sm10_creating"] / vn_wk["tot_10papers"]
    vn_wk["resolving_share"] = 10000.0 * vn_wk["sm10_resolving"] / vn_wk["tot_10papers"]

    vn_wk["z_daru"] = zscore_s(vn_wk["VN_DARU_BBD_ucry"])
    vn_wk["z_lic"] = zscore_s(vn_wk["SUB_licensing_sandbox"])
    vn_wk["z_aml"] = zscore_s(vn_wk["SUB_aml_fatf"])
    vn_wk["z_tax"] = zscore_s(vn_wk["SUB_tax_accounting"])
    vn_wk["z_prop"] = zscore_s(vn_wk["SUB_property_payment"])
    vn_wk["z_creating"] = zscore_s(vn_wk["creating_share"])
    vn_wk["z_resolving"] = zscore_s(vn_wk["resolving_share"])

    vn_q = vn_wk.groupby(["year", "quarter"]).agg(
        qz_daru=("VN_DARU_BBD_ucry", "mean"),
        qz_lic=("SUB_licensing_sandbox", "mean"),
        qz_aml=("SUB_aml_fatf", "mean"),
        qz_tax=("SUB_tax_accounting", "mean"),
        qz_prop=("SUB_property_payment", "mean"),
        qz_creating=("creating_share", "mean"),
        qz_resolving=("resolving_share", "mean"),
    ).reset_index()
    for col in ["qz_daru", "qz_lic", "qz_aml", "qz_tax", "qz_prop", "qz_creating", "qz_resolving"]:
        vn_q[col] = zscore_s(vn_q[col])
    vn_q["post_2025"] = (vn_q["year"] >= 2025).astype(float)

    # --- Build Panel B: Corporate Finance Quarterly VAS Panel (2021Q1 - 2026Q3) ---
    qp = q_raw.merge(vn_q, on=["year", "quarter"], how="inner").merge(
        dae[["ticker", "Firm_DAE_Pre2025", "Firm_DAE_Full", "res05_eligible"]], on="ticker", how="left"
    ).sort_values(["ticker", "year", "quarter"]).reset_index(drop=True)

    qp["ln_assets"] = np.log(qp["total_assets"] / 1e9)
    qp["ln_gross_it"] = np.log1p(qp["gross_it_software"] / 1e6)  # log(1 + Gross Software/IT Capital Stock in Million VND)
    qp["it_to_assets_bps"] = winsorize_s(10000.0 * qp["gross_it_software"] / qp["total_assets"])
    qp["capex_bps"] = winsorize_s(10000.0 * qp["capex_q"] / qp["total_assets"])
    qp["cash_pct"] = winsorize_s(100.0 * qp["liquid_cash"] / qp["total_assets"])
    qp["equity_pct"] = winsorize_s(100.0 * qp["owners_equity"] / qp["total_assets"])
    qp["ln_charter"] = np.log(np.maximum(qp["charter_capital"] / 1e9, 1.0))
    qp["roa_ann_pct"] = winsorize_s(400.0 * qp["net_profit_q"] / qp["total_assets"])
    qp["opex_bps"] = winsorize_s(10000.0 * qp["opex_admin_q"] / qp["total_assets"])

    # YoY quarterly log growth of Gross IT/Software Stock & Charter Capital
    qp["d4_ln_gross_it"] = 100.0 * (qp["ln_gross_it"] - qp.groupby("ticker")["ln_gross_it"].shift(4))
    qp["d4_ln_charter"] = 100.0 * (qp["ln_charter"] - qp.groupby("ticker")["ln_charter"].shift(4))

    # Sector-specific bank & brokerage outcomes
    qp["bank_llr_pct"] = np.where(
        (qp["sector_group"] == "BANK") & (qp["gross_loans"] > 0),
        100.0 * qp["llr_stock"] / qp["gross_loans"],
        np.nan,
    )
    qp["bank_credit_cost_bps"] = np.where(
        (qp["sector_group"] == "BANK") & (qp["gross_loans"] > 0),
        10000.0 * qp["credit_prov_q"] / qp["gross_loans"],
        np.nan,
    )
    qp["brok_client_cash_pct"] = np.where(
        qp["sector_group"] == "BROKERAGE",
        100.0 * qp["client_settlement_cash"] / qp["total_assets"],
        np.nan,
    )
    qp["brok_margin_to_assets_pct"] = np.where(
        qp["sector_group"] == "BROKERAGE",
        100.0 * qp["brok_margin_loans"] / qp["total_assets"],
        np.nan,
    )
    qp["brok_fee_share_pct"] = np.where(
        (qp["sector_group"] == "BROKERAGE") & (qp["tot_rev_q"] > 0),
        100.0 * qp["brok_rev_q"] / qp["tot_rev_q"],
        np.nan,
    )

    for c in ["ln_assets", "equity_pct", "roa_ann_pct", "cash_pct"]:
        qp[f"{c}_lag1"] = qp.groupby("ticker")[c].shift(1)
        qp[f"z_{c}_lag1"] = zscore_s(qp[f"{c}_lag1"])

    qp21 = qp[qp["year"] >= 2021].copy().reset_index(drop=True)
    qp21["is_brok"] = (qp21["sector_group"] == "BROKERAGE").astype(float)
    qp21["is_bank"] = (qp21["sector_group"] == "BANK").astype(float)
    qp21["is_elig_brok"] = qp21["is_brok"] * qp21["res05_eligible"]
    qp21["is_elig_bank"] = qp21["is_bank"] * qp21["res05_eligible"]

    # Clean Zero-Mean Interaction Terms
    qp21["DARU_x_DAE_Full"] = qp21["qz_daru"] * qp21["Firm_DAE_Full"]
    qp21["DARU_x_DAE_Pre25"] = qp21["qz_daru"] * qp21["Firm_DAE_Pre2025"]
    qp21["Lic_x_DAE_Full"] = qp21["qz_lic"] * qp21["Firm_DAE_Full"]
    qp21["Lic_x_DAE_Pre25"] = qp21["qz_lic"] * qp21["Firm_DAE_Pre2025"]
    qp21["Lic_x_Res05"] = qp21["qz_lic"] * qp21["res05_eligible"]
    qp21["Post25_x_Res05"] = qp21["post_2025"] * qp21["res05_eligible"]
    qp21["Post25_x_DAE_Full"] = qp21["post_2025"] * qp21["Firm_DAE_Full"]
    qp21["AML_x_DAE_Pre25"] = qp21["qz_aml"] * qp21["Firm_DAE_Pre2025"]
    qp21["AML_x_DAE_Full"] = qp21["qz_aml"] * qp21["Firm_DAE_Full"]
    qp21["AML_x_Res05"] = qp21["qz_aml"] * qp21["res05_eligible"]
    qp21["Tax_x_Res05"] = qp21["qz_tax"] * qp21["res05_eligible"]

    qp21.to_csv(os.path.join(base_dir, "data", "processed", "panel_firm_quarter_2021_2026.csv"), index=False, encoding="utf-8-sig")

    # --- Build Panel A: High-Frequency Firm-Week Equity Panel (2021-2026) ---
    d_raw["dt"] = pd.to_datetime(d_raw["date"])
    d_raw = d_raw.sort_values(["ticker", "dt"]).reset_index(drop=True)
    d_raw["ret"] = d_raw.groupby("ticker")["close"].transform(lambda s: np.log(s / s.shift(1)))
    hl = np.log((d_raw["high"] / d_raw["low"]).clip(lower=1.0))
    d_raw["pk_var"] = np.where(hl > 0, (hl ** 2) / (4.0 * np.log(2.0)), d_raw["ret"] ** 2)
    d_raw["week"] = (d_raw["dt"] - pd.to_timedelta(d_raw["dt"].dt.weekday, unit="D")).dt.strftime("%Y-%m-%d")

    fw = d_raw.groupby(["ticker", "sector_group", "week"]).agg(
        rv_pk=("pk_var", lambda s: float(np.sqrt(s.mean()))),
        wk_ret=("ret", "sum"),
        max_dret=("ret", "max"),
        min_dret=("ret", "min"),
        log_vol=("volume", lambda s: float(np.log1p(s.sum()))),
        n_days=("close", "count"),
    ).reset_index()
    fw = fw[fw["n_days"] >= 2].copy()
    fw["rv_pct"] = winsorize_s(100.0 * fw["rv_pk"])
    fw["tail_asym"] = winsorize_s(100.0 * (fw["max_dret"] - fw["min_dret"].abs()))
    fw["z_rv_lag1"] = zscore_s(fw.groupby("ticker")["rv_pct"].shift(1))
    fw["z_lvol_lag1"] = zscore_s(fw.groupby("ticker")["log_vol"].shift(1))

    fw = fw.merge(
        vn_wk[["week", "year", "quarter", "z_daru", "z_lic", "z_aml", "z_tax", "z_creating", "z_resolving"]],
        on="week", how="inner"
    ).merge(
        dae[["ticker", "Firm_DAE_Pre2025", "Firm_DAE_Full", "res05_eligible"]],
        on="ticker", how="left"
    ).merge(
        qp[["ticker", "year", "quarter", "z_ln_assets_lag1", "z_equity_pct_lag1", "z_roa_ann_pct_lag1"]],
        on=["ticker", "year", "quarter"], how="left"
    )

    fw["is_elig_brok"] = ((fw["sector_group"] == "BROKERAGE") & (fw["res05_eligible"] == 1)).astype(float)
    fw["is_elig_bank"] = ((fw["sector_group"] == "BANK") & (fw["res05_eligible"] == 1)).astype(float)
    fw["is_elig_tech"] = ((fw["sector_group"] == "TECH") & (fw["res05_eligible"] == 1)).astype(float)

    fw["DARU_x_Res05"] = fw["z_daru"] * fw["res05_eligible"]
    fw["DARU_x_DAE_Full"] = fw["z_daru"] * fw["Firm_DAE_Full"]
    fw["Lic_x_Res05"] = fw["z_lic"] * fw["res05_eligible"]
    fw["Lic_x_DAE_Full"] = fw["z_lic"] * fw["Firm_DAE_Full"]
    fw["Lic_x_DAE_Pre25"] = fw["z_lic"] * fw["Firm_DAE_Pre2025"]
    fw["Lic_x_EligBrok"] = fw["z_lic"] * fw["is_elig_brok"]
    fw["Lic_x_EligBank"] = fw["z_lic"] * fw["is_elig_bank"]
    fw["Lic_x_EligTech"] = fw["z_lic"] * fw["is_elig_tech"]
    fw["Creating_x_Res05"] = fw["z_creating"] * fw["res05_eligible"]
    fw["Resolving_x_Res05"] = fw["z_resolving"] * fw["res05_eligible"]

    fw.to_csv(os.path.join(base_dir, "data", "processed", "panel_firm_week_2021_2026.csv"), index=False, encoding="utf-8-sig")
    print(f"\n[Panels Saved] Firm-Quarter N={len(qp21):,d} | Firm-Week N={len(fw):,d}")

    # =========================================================================
    # SUITE 1: FIRM-WEEK EQUITY VOLATILITY & TRADING ACTIVITY (FIRM FE + WEEK FE)
    # =========================================================================
    w_ctrls = ["z_rv_lag1", "z_ln_assets_lag1", "z_equity_pct_lag1", "z_roa_ann_pct_lag1"]
    fw_pilot = fw[fw["week"] >= "2025-01-06"].copy()

    eq_specs = [
        ("1. Full 2021-26 | Firm RV", fw, "rv_pct", ["DARU_x_Res05"] + w_ctrls),
        ("2. Full 2021-26 | Firm RV", fw, "rv_pct", ["Lic_x_Res05"] + w_ctrls),
        ("3. Full 2021-26 | Firm RV", fw, "rv_pct", ["Lic_x_DAE_Full"] + w_ctrls),
        ("4. Full 2021-26 | Firm RV (By Sector Tier)", fw, "rv_pct", ["Lic_x_EligBrok", "Lic_x_EligBank", "Lic_x_EligTech"] + w_ctrls),
        ("5. Pilot 2025-26 | Firm RV", fw_pilot, "rv_pct", ["Lic_x_Res05"] + w_ctrls),
        ("6. Pilot 2025-26 | Firm RV", fw_pilot, "rv_pct", ["Lic_x_DAE_Full"] + w_ctrls),
        ("7. Pilot 2025-26 | Firm RV (By Sector Tier)", fw_pilot, "rv_pct", ["Lic_x_EligBrok", "Lic_x_EligBank", "Lic_x_EligTech"] + w_ctrls),
        ("8. Full 2021-26 | Log Trading Volume", fw, "log_vol", ["Lic_x_Res05", "z_lvol_lag1", "z_ln_assets_lag1", "z_equity_pct_lag1", "z_roa_ann_pct_lag1"]),
        ("9. Full 2021-26 | Log Trading Volume", fw, "log_vol", ["Lic_x_DAE_Full", "z_lvol_lag1", "z_ln_assets_lag1", "z_equity_pct_lag1", "z_roa_ann_pct_lag1"]),
        ("10. Full 2021-26 | Firm RV (Creating vs Resolving)", fw, "rv_pct", ["Creating_x_Res05", "Resolving_x_Res05"] + w_ctrls),
    ]
    tab2_rows = []
    for lbl, d_in, y_c, x_cs in eq_specs:
        res = reghdfe_firm_cluster(d_in, y_c, x_cs, "ticker", "week", prior_sd=0.06)
        for r in res:
            if "_x_" in r["Regressor"]:
                tab2_rows.append({"Model": lbl, **r})
    tab2_df = pd.DataFrame(tab2_rows)
    tab2_df.to_csv(os.path.join(base_dir, "outputs", "tables", "tab2_panelA_firm_week_fe.csv"), index=False, encoding="utf-8-sig")
    print("\n=== TABLE 2: PANEL A — HIGH-FREQUENCY FIRM-WEEK TWO-WAY FE (FIRM FE + WEEK FE) ===")
    print(tab2_df.to_string(index=False))

    # =========================================================================
    # SUITE 2: CORPORATE FINANCE QUARTERLY DECISIONS (FIRM FE + QUARTER FE)
    # =========================================================================
    q_ctrls = ["z_ln_assets_lag1", "z_equity_pct_lag1", "z_roa_ann_pct_lag1"]
    cf_specs = [
        ("1a. Gross IT & Software Stock (ln)", qp21, "ln_gross_it", ["Lic_x_DAE_Full"] + q_ctrls),
        ("1b. Gross IT & Software Stock (ln)", qp21, "ln_gross_it", ["Post25_x_DAE_Full"] + q_ctrls),
        ("1c. YoY Gross IT & Software Growth (%)", qp21, "d4_ln_gross_it", ["Lic_x_Res05"] + q_ctrls),
        ("1d. YoY Gross IT & Software Growth (%)", qp21, "d4_ln_gross_it", ["Lic_x_DAE_Full"] + q_ctrls),
        ("2a. Charter Capital Scaling (ln)", qp21, "ln_charter", ["Lic_x_Res05", "z_ln_assets_lag1", "z_roa_ann_pct_lag1"]),
        ("2b. Charter Capital Scaling (ln)", qp21, "ln_charter", ["Post25_x_Res05", "z_ln_assets_lag1", "z_roa_ann_pct_lag1"]),
        ("2c. Charter Capital Scaling (ln)", qp21, "ln_charter", ["Lic_x_DAE_Full", "z_ln_assets_lag1", "z_roa_ann_pct_lag1"]),
        ("3a. Liquid Cash Buffer (% Assets)", qp21, "cash_pct", ["Lic_x_Res05"] + q_ctrls),
        ("3b. Liquid Cash Buffer (% Assets)", qp21, "cash_pct", ["Post25_x_Res05"] + q_ctrls),
        ("4a. Equity-to-Assets Capital Buffer (%)", qp21, "equity_pct", ["Lic_x_Res05", "z_ln_assets_lag1", "z_roa_ann_pct_lag1"]),
        ("4b. Admin & Tech OpEx (bps/Assets)", qp21, "opex_bps", ["Lic_x_Res05"] + q_ctrls),
    ]
    tab3_rows = []
    for lbl, d_in, y_c, x_cs in cf_specs:
        res = reghdfe_firm_cluster(d_in, y_c, x_cs, "ticker", "yq", prior_sd=0.10)
        for r in res:
            if "_x_" in r["Regressor"]:
                tab3_rows.append({"Outcome_Channel": lbl, **r})
    tab3_df = pd.DataFrame(tab3_rows)
    tab3_df.to_csv(os.path.join(base_dir, "outputs", "tables", "tab3_panelB_corporate_finance_fe.csv"), index=False, encoding="utf-8-sig")
    print("\n=== TABLE 3: PANEL B — CORPORATE FINANCE QUARTERLY TWO-WAY FE (FIRM FE + QUARTER FE) ===")
    print(tab3_df.to_string(index=False))

    # =========================================================================
    # SUITE 3: SECTOR-SPECIFIC BANK (27) & BROKERAGE (28) MECHANISMS
    # =========================================================================
    banks_q = qp21[qp21["sector_group"] == "BANK"].copy()
    broks_q = qp21[qp21["sector_group"] == "BROKERAGE"].copy()
    sec_specs = [
        ("Banks (27): Gross IT & Software Stock (ln)", banks_q, "ln_gross_it", ["Lic_x_DAE_Full"] + q_ctrls),
        ("Banks (27): Gross IT & Software Stock (ln)", banks_q, "ln_gross_it", ["Post25_x_DAE_Full"] + q_ctrls),
        ("Banks (27): Loan Loss Reserve (% Loans)", banks_q, "bank_llr_pct", ["AML_x_DAE_Pre25"] + q_ctrls),
        ("Banks (27): Credit Provision Cost (bps)", banks_q, "bank_credit_cost_bps", ["AML_x_DAE_Pre25", "z_ln_assets_lag1", "z_equity_pct_lag1"]),
        ("Brokerages (28): Client Cash Deposits (% Assets)", broks_q, "brok_client_cash_pct", ["Lic_x_Res05"] + q_ctrls),
        ("Brokerages (28): Client Cash Deposits (% Assets)", broks_q, "brok_client_cash_pct", ["Lic_x_DAE_Full"] + q_ctrls),
        ("Brokerages (28): Margin Loans (% Assets)", broks_q, "brok_margin_to_assets_pct", ["Lic_x_Res05"] + q_ctrls),
        ("Brokerages (28): Charter Capital Scaling (ln)", broks_q, "ln_charter", ["Lic_x_Res05", "z_ln_assets_lag1", "z_roa_ann_pct_lag1"]),
    ]
    tab4_rows = []
    for lbl, d_in, y_c, x_cs in sec_specs:
        res = reghdfe_firm_cluster(d_in, y_c, x_cs, "ticker", "yq", prior_sd=0.12)
        for r in res:
            if "_x_" in r["Regressor"]:
                tab4_rows.append({"Sector_Mechanism": lbl, **r})
    tab4_df = pd.DataFrame(tab4_rows)
    tab4_df.to_csv(os.path.join(base_dir, "outputs", "tables", "tab4_sector_mechanisms_fe.csv"), index=False, encoding="utf-8-sig")
    print("\n=== TABLE 4: WITHIN-SECTOR BANK & BROKERAGE MECHANISMS (FIRM FE + QUARTER FE) ===")
    print(tab4_df.to_string(index=False))


if __name__ == "__main__":
    main()
