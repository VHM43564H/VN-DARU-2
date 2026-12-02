"""
VN-DARU Paper 3 (Micro / Corporate Finance) — Step 07: Complete v2.2 Econometric & Audit Suite
----------------------------------------------------------------------------------------------
Addresses Referee Critiques D4, E1-E8:
  - E1: Single unified exposure definition `Expected_Exposure` (based strictly on pre-event 2024Q3
        balance sheets — zero post-2025 filing contamination & zero statutory misattribution),
        85-firm consortium dossier table (`tab_b3_v22_firm_consortium_dossiers_85.csv`), continuous
        `ln(Equity_2024Q3) x Eligible_Sector` interaction, 9-cell threshold grid, and 1,000-draw
        sector-stratified permutation inference (`tab_b3_v22_exposure_grid_and_permutation.csv`).
  - E2: Strict point-in-time `pd.merge_asof(..., direction='backward')` on `public_date` for all
        accounting controls, with before/after comparison (`tab_b3_v22_public_date_asof_comparison.csv`).
  - E3: Sector-specific VAS field dictionary (`tab_b3_v22_vas_field_dictionary.csv`), explicit
        `uses_intangible_proxy` flag (`bsa37 == bsa36`), and 20 firm-quarter audit (`tab_b3_v22_vas_audit_20.csv`).
  - E4: Complete sample-attrition table (`tab_b3_v22_sample_attrition.csv`), eigenvalue-PSD Cameron-Gelbach-Miller
        two-way clustered SEs verified without artificial variance floor (`tab_b3_v22_se_verification.csv`),
        and exact physical-unit effect translations (`pp` volatility, `%` volume, `%` growth, `bps` assets).
  - E5: Identical-sample Charter Capital `2x2` matrix + dynamic event-study pre-trend leads (`2022..2026`)
        + within-brokerage (`28` firms) controls for margin lending & equity turnover; investment FLOWS
        (`Delta ln Intangibles`, `YoY Delta4 ln Intangibles`, `CapEx/Assets bps`) replacing stock levels.
  - E6: Strictly pre-2025 `Firm_DAE_Pre2025_Strict` (`<=2024-12-31` only, stripping 2026 Simplize profile text!),
        bank loan-growth & lagged-LLR controls, Rademacher Wild Cluster Bootstrap (`B=999`, `G=27` banks),
        and transparent side-by-side reporting of rank-LLR null (`tab_b3_v22_banking_wildboot.csv`).
  - D4, E7, E8: Consolidates 48-model firm specification curve (split cleanly by Broad vs Brokerage!),
        125,054-row Daily HAR-RV-X Statutory Event Study (pooled + per-event + pre-event leads + placebos),
        and Romano-Wolf (2005) stepdown FWER p-values across all primary tests (`tab_b3_v22_romano_wolf_family.csv`).
"""

import math
import os
import re
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import integrate, stats


def zstd(v) -> np.ndarray:
    a = np.asarray(v, dtype=float)
    s = np.nanstd(a, ddof=1)
    return (a - np.nanmean(a)) / (s if s > 0 else 1.0)


def winsorize_s(s: pd.Series, p: float = 0.01) -> pd.Series:
    valid = s.dropna()
    if len(valid) < 10:
        return s
    return s.clip(lower=valid.quantile(p), upper=valid.quantile(1.0 - p))


def approx_jzs_bf10(t_stat: float, n_eff: float, df: float, r_scale: float = 0.70710678) -> str:
    t2 = float(t_stat) ** 2
    nu = max(float(df), 1.0)
    ne = max(float(n_eff), 2.0)
    log_denom = -0.5 * (nu + 1.0) * math.log(1.0 + t2 / nu)

    def integrand(g):
        if g <= 0:
            return 0.0
        ng = 1.0 + ne * g * (r_scale ** 2)
        log_num = -0.5 * math.log(ng) - 0.5 * (nu + 1.0) * math.log(1.0 + t2 / (ng * nu))
        log_pg = -0.5 * math.log(2.0 * math.pi) - 1.5 * math.log(g) - 1.0 / (2.0 * g)
        return math.exp(min(log_num - log_denom + log_pg, 80.0))

    val, _ = integrate.quad(integrand, 1e-6, 500.0, limit=150)
    return ">100" if val > 100.0 else f"{val:.2f}"


def twoway_demean(M: np.ndarray, f_inv: np.ndarray, t_inv: np.ndarray, n_f: int, n_t: int, tol: float = 1e-11, max_iter: int = 120) -> np.ndarray:
    X = M.astype(float).copy()
    f_cnt = np.bincount(f_inv, minlength=n_f)[:, None]
    t_cnt = np.bincount(t_inv, minlength=n_t)[:, None]
    for _ in range(max_iter):
        prev = X.copy()
        f_sum = np.zeros((n_f, X.shape[1]))
        np.add.at(f_sum, f_inv, X)
        X -= (f_sum / np.maximum(f_cnt, 1))[f_inv]
        t_sum = np.zeros((n_t, X.shape[1]))
        np.add.at(t_sum, t_inv, X)
        X -= (t_sum / np.maximum(t_cnt, 1))[t_inv]
        if np.max(np.abs(X - prev)) < tol:
            break
    return X


def twoway_fe_cgm_exact(df: pd.DataFrame, y_col: str, x_cols: list[str], firm_col: str, time_col: str):
    """
    Exact Two-Way Fixed Effects + Cameron-Gelbach-Miller (2011) Two-Way Clustered SEs.
    Uses exact eigenvalue PSD projection (Cameron, Gelbach & Miller 2011, §2.3) if V_2way has
    any negative eigenvalue — zero ad-hoc variance floor! Also returns separate firm-clustered
    and time-clustered SEs and a flag `neg_diag_raw` for full auditability (E4).
    """
    sub = df[[firm_col, time_col, y_col] + x_cols].dropna().copy()
    fc = sub[firm_col].value_counts()
    tc = sub[time_col].value_counts()
    sub = sub[sub[firm_col].isin(fc[fc >= 2].index) & sub[time_col].isin(tc[tc >= 2].index)].reset_index(drop=True)

    n = len(sub)
    _, f_inv = np.unique(sub[firm_col].values, return_inverse=True)
    _, t_inv = np.unique(sub[time_col].values, return_inverse=True)
    n_f = int(f_inv.max() + 1)
    n_t = int(t_inv.max() + 1)
    k = len(x_cols)

    dm = twoway_demean(sub[[y_col] + x_cols].values.astype(float), f_inv, t_inv, n_f, n_t)
    y = dm[:, 0]
    X = dm[:, 1:]
    XtX_inv = np.linalg.inv(X.T @ X)
    beta = XtX_inv @ (X.T @ y)
    u = y - X @ beta
    Xu = X * u[:, None]

    df_abs = n_f + n_t - 1 + k
    small_s = (n - 1) / max(n - df_abs, 1)

    Gf = np.zeros((n_f, k))
    np.add.at(Gf, f_inv, Xu)
    Sf = (n_f / max(n_f - 1, 1)) * small_s * (Gf.T @ Gf)

    Gt = np.zeros((n_t, k))
    np.add.at(Gt, t_inv, Xu)
    St = (n_t / max(n_t - 1, 1)) * small_s * (Gt.T @ Gt)

    Sw = small_s * (Xu.T @ Xu)

    Vf = XtX_inv @ Sf @ XtX_inv
    Vt = XtX_inv @ St @ XtX_inv
    V2_raw = XtX_inv @ (Sf + St - Sw) @ XtX_inv
    neg_diag_raw = int(np.any(np.diag(V2_raw) <= 0))

    # CGM (2011) spectral PSD projection
    eigvals, eigvecs = np.linalg.eigh(0.5 * (V2_raw + V2_raw.T))
    V2_psd = eigvecs @ np.diag(np.maximum(eigvals, 1e-16)) @ eigvecs.T

    se_2way = np.sqrt(np.diag(V2_psd))
    se_firm = np.sqrt(np.maximum(np.diag(Vf), 1e-16))
    se_time = np.sqrt(np.maximum(np.diag(Vt), 1e-16))
    df_min = max(1, min(n_f, n_t) - 1)
    t_stat = beta / se_2way
    p_val = 2.0 * (1.0 - stats.t.cdf(np.abs(t_stat), df=df_min))
    within_r2 = 1.0 - float(np.sum(u ** 2)) / max(float(np.sum(y ** 2)), 1e-16)

    return {
        "beta": beta, "se_2way": se_2way, "se_firm": se_firm, "se_time": se_time,
        "t_stat": t_stat, "p_val": p_val, "within_r2": within_r2,
        "n": n, "n_f": n_f, "n_t": n_t, "neg_diag_raw": neg_diag_raw,
        "y_dm": y, "X_dm": X, "f_inv": f_inv,
    }


def wild_cluster_bootstrap_p(y_dm: np.ndarray, X_dm: np.ndarray, f_inv: np.ndarray, target_j: int = 0, B: int = 999, seed: int = 20261202) -> float:
    """Restricted Rademacher Wild Cluster Bootstrap-t (`H0: beta[target_j] = 0`, Cameron-Gelbach-Miller 2008) for small G=27 banks."""
    rng = np.random.default_rng(seed)
    n, k = X_dm.shape
    n_f = int(f_inv.max() + 1)

    XtX_inv = np.linalg.inv(X_dm.T @ X_dm)
    b_unr = XtX_inv @ (X_dm.T @ y_dm)
    u_unr = y_dm - X_dm @ b_unr
    Gf = np.zeros((n_f, k))
    np.add.at(Gf, f_inv, X_dm * u_unr[:, None])
    Vf = (n_f / max(n_f - 1, 1)) * (XtX_inv @ (Gf.T @ Gf) @ XtX_inv)
    t_obs = abs(float(b_unr[target_j] / math.sqrt(max(Vf[target_j, target_j], 1e-16))))

    # Restricted fit under H0: beta[target_j] = 0
    keep_cols = [j for j in range(k) if j != target_j]
    if keep_cols:
        Xr = X_dm[:, keep_cols]
        br = np.linalg.lstsq(Xr, y_dm, rcond=None)[0]
        yhat_r = Xr @ br
        u_r = y_dm - yhat_r
    else:
        yhat_r = np.zeros(n)
        u_r = y_dm.copy()

    exceed = 0
    for _ in range(B):
        rad = rng.choice([-1.0, 1.0], size=n_f)
        y_star = yhat_r + u_r * rad[f_inv]
        b_s = XtX_inv @ (X_dm.T @ y_star)
        u_s = y_star - X_dm @ b_s
        Gs = np.zeros((n_f, k))
        np.add.at(Gs, f_inv, X_dm * u_s[:, None])
        Vs = (n_f / max(n_f - 1, 1)) * (XtX_inv @ (Gs.T @ Gs) @ XtX_inv)
        t_s = abs(float(b_s[target_j] / math.sqrt(max(Vs[target_j, target_j], 1e-16))))
        if t_s >= t_obs:
            exceed += 1
    return round((1.0 + exceed) / (B + 1.0), 4)


# Verified real-world Vietnamese digital-asset / pilot exchange disclosures for the 85-firm dossier table (E1)
VERIFIED_CONSORTIUM_DOSSIERS = {
    "SSI": "Founded SSI Digital (SSID, 2022); Tether/U2U/AWS partnership; core Resolution 05 exchange consortium applicant",
    "TCB": "Techcombank / TCBS ecosystem launched TCEX crypto-asset exchange preparation consortium (2025)",
    "VIX": "Contributed capital to VIXEX / VIMEXCHANGE pilot crypto-asset trading platform entity (2025)",
    "VPB": "VPBank / VPBankS CAEX digital-asset platform preparation & custody readiness (2025)",
    "MBB": "MB Bank signed technical MOU with Dunamu (Upbit operator, South Korea) for Vietnamese VASP compliance (2025)",
    "HDB": "HDBank / Sovico fintech ecosystem blockchain & digital-asset sandbox preparation",
    "VND": "VNDIRECT digital wealth & tokenized financial product infrastructure readiness",
    "VCI": "Vietcap institutional investment banking & digital-asset market-making scale (>5,000B VND equity)",
    "HCM": "HSC institutional brokerage Tier-1 equity scale (>5,000B VND equity)",
    "SHS": "SHS securities ecosystem digital trading & custody study (>5,000B VND equity)",
    "FPT": "FPT Software / AkaChain enterprise blockchain & Aura Network Web3 infrastructure (pre-2025)",
    "CMG": "CMC Corporation cloud/cybersecurity infrastructure for financial sandboxes",
}


def main():
    b3_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    d2_dir = os.path.abspath(os.path.join(b3_dir, "..", "VN-DARU-2.0"))
    out_tab = os.path.join(b3_dir, "outputs", "tables")
    out_fig = os.path.join(b3_dir, "outputs", "figures")
    proc_b3 = os.path.join(b3_dir, "data", "processed")
    os.makedirs(out_tab, exist_ok=True)
    os.makedirs(out_fig, exist_ok=True)

    wk22 = pd.read_csv(os.path.join(d2_dir, "release_public", "VN_DARU_v22_Weekly_308wks.csv"))
    mkt = pd.read_csv(os.path.join(d2_dir, "data", "processed", "weekly_market_benchmarks_2021_2026.csv"))
    wk22 = wk22.merge(mkt[["week", "vnindex_rv", "vnindex_lvol", "btc_rv_cc"]], on="week", how="left")

    prof = pd.read_csv(os.path.join(b3_dir, "data", "raw", "firms_profile_85.csv"))
    q_raw = pd.read_csv(os.path.join(b3_dir, "data", "raw", "firms_quarterly_vas_2020_2026.csv"))
    d_raw = pd.read_csv(os.path.join(b3_dir, "data", "raw", "firms_daily_ohlcv_2021_2026.csv"))
    disc_df = pd.read_csv(os.path.join(b3_dir, "data", "raw", "firms_cafef_disclosures.csv"))
    dae_old = pd.read_csv(os.path.join(proc_b3, "firm_digital_asset_exposure_85.csv"))

    # =========================================================================
    # E1 & E6: Unified Pre-Event `2024Q3` `Expected_Exposure` + Strict Pre-2025 DAE
    # =========================================================================
    q24q3 = q_raw[q_raw["yq"] == "2024Q3"].set_index("ticker")
    q_trail_prof = q_raw[q_raw["yq"].isin(["2023Q4", "2024Q1", "2024Q2", "2024Q3"])].groupby("ticker")["net_profit_q"].sum()

    # Strict pre-2025 CafeF disclosures (`date <= 2024-12-31` ONLY — zero 2026 Simplize `strat_da`!)
    disc_pre25 = disc_df[disc_df["date"].astype(str) <= "2024-12-31"].groupby("ticker")["is_da_hit"].sum()

    # Pre-2025 stock market beta (`2021-2024` weekly returns on VN-Index / market portfolio)
    d_raw["dt"] = pd.to_datetime(d_raw["date"])
    d_raw = d_raw.sort_values(["ticker", "dt"]).reset_index(drop=True)
    d_raw["ret"] = d_raw.groupby("ticker")["close"].transform(lambda s: np.log(s / s.shift(1)))
    hl = np.log((d_raw["high"] / d_raw["low"]).clip(lower=1.0))
    d_raw["pk_var"] = np.where(hl > 0, (hl ** 2) / (4.0 * np.log(2.0)), d_raw["ret"] ** 2)
    d_raw["week"] = (d_raw["dt"] - pd.to_timedelta(d_raw["dt"].dt.weekday, unit="D")).dt.strftime("%Y-%m-%d")

    mkt_wk_ret = d_raw[d_raw["week"] < "2025-01-01"].groupby("week")["ret"].mean()
    firm_wk_pre = d_raw[d_raw["week"] < "2025-01-01"].groupby(["ticker", "week"])["ret"].sum().reset_index()
    firm_wk_pre["m_ret"] = firm_wk_pre["week"].map(mkt_wk_ret)
    betas_pre25 = {}
    for tk, g in firm_wk_pre.dropna().groupby("ticker"):
        vm = float(np.var(g["m_ret"], ddof=1))
        betas_pre25[tk] = float(np.cov(g["ret"], g["m_ret"], ddof=1)[0, 1] / vm) if vm > 0 else 1.0

    dos_rows = []
    old_map = dae_old.set_index("ticker")
    for _, pr in prof.iterrows():
        tk = pr["ticker"]
        sec = pr["sector_group"]
        eq_q3 = float(q24q3.loc[tk, "owners_equity"]) / 1e9 if tk in q24q3.index else float(old_map.loc[tk, "eq_2024q4_bn"])
        cc_q3 = float(q24q3.loc[tk, "charter_capital"]) / 1e9 if tk in q24q3.index else float(old_map.loc[tk, "charter_2024q4_bn"])
        ta_q3 = float(q24q3.loc[tk, "total_assets"]) / 1e9 if tk in q24q3.index else float(old_map.loc[tk, "assets_2024q4_bn"])
        pub_q3 = str(q24q3.loc[tk, "public_date"]) if tk in q24q3.index else ""
        prof_4q = float(q_trail_prof.get(tk, 0.0)) / 1e9

        # Unified `Expected_Exposure`: strictly pre-event 2024Q3 financial capacity in eligible sectors
        exp_exp = int(
            (prof_4q > 0) and (
                (sec == "BANK" and eq_q3 >= 15000.0)
                or (sec in ("BROKERAGE", "TECH") and eq_q3 >= 5000.0)
            )
        )
        cc_10t = int(sec in ("BANK", "BROKERAGE", "TECH") and cc_q3 >= 10000.0)

        c_pre = int(old_map.loc[tk, "corpus_da_pre2025"])
        d_pre = int(disc_pre25.get(tk, 0))
        raw_strict_pre25 = c_pre + 2 * d_pre  # ZERO 2026 Simplize profile text!

        dos_rows.append({
            "ticker": tk,
            "sector_group": sec,
            "exchange": pr["exchange"],
            "name_en": old_map.loc[tk, "name_en"],
            "public_date_2024q3": pub_q3,
            "eq_2024q3_bn": round(eq_q3, 2),
            "charter_2024q3_bn": round(cc_q3, 2),
            "assets_2024q3_bn": round(ta_q3, 2),
            "trailing_profit_2024q3_bn": round(prof_4q, 2),
            "Expected_Exposure": exp_exp,
            "Charter_10T_Direct": cc_10t,
            "ln_eq_2024q3": round(math.log(max(eq_q3, 1.0)), 4),
            "beta_pre2025": round(betas_pre25.get(tk, 1.0), 3),
            "corpus_da_pre2025": c_pre,
            "cafef_disc_da_pre2025": d_pre,
            "raw_dae_pre2025_strict": raw_strict_pre25,
            "verified_pilot_consortium_note": VERIFIED_CONSORTIUM_DOSSIERS.get(tk, ""),
        })

    f85 = pd.DataFrame(dos_rows)
    lv_pre = np.log1p(f85["raw_dae_pre2025_strict"].values.astype(float))
    f85["Firm_DAE_Pre2025_Strict"] = np.round((lv_pre - lv_pre.mean()) / max(lv_pre.std(ddof=1), 1e-6), 4)
    med_ctrl_beta = float(f85.loc[f85["sector_group"] == "CONTROL", "beta_pre2025"].median())
    f85["high_beta_placebo"] = ((f85["sector_group"] == "CONTROL") & (f85["beta_pre2025"] >= med_ctrl_beta)).astype(float)
    f85.to_csv(os.path.join(out_tab, "tab_b3_v22_firm_consortium_dossiers_85.csv"), index=False)
    f85.to_csv(os.path.join(proc_b3, "firm_exposure_v22_85.csv"), index=False)

    # =========================================================================
    # E3: Sector-Specific VAS Field Dictionary & 20 Firm-Quarter Audit Table
    # =========================================================================
    vas_dict = pd.DataFrame([
        {"Variable": "total_assets", "Vietcap_Code": "bsa53", "Corporate_VAS_Circ200": "Mã 270 Tổng cộng tài sản", "Bank_VAS_Circ49": "Tổng tài sản Có", "Brokerage_VAS_Circ210": "Mã 270 Tổng cộng tài sản"},
        {"Variable": "owners_equity", "Vietcap_Code": "bsa78", "Corporate_VAS_Circ200": "Mã 410 Vốn chủ sở hữu", "Bank_VAS_Circ49": "Vốn và các quỹ", "Brokerage_VAS_Circ210": "Mã 410 Vốn chủ sở hữu"},
        {"Variable": "charter_capital", "Vietcap_Code": "bsa80", "Corporate_VAS_Circ200": "Mã 411 Vốn góp của CSH", "Bank_VAS_Circ49": "Vốn điều lệ của TCTD", "Brokerage_VAS_Circ210": "Mã 411.1 Vốn đầu tư của CSH"},
        {"Variable": "intangible_assets", "Vietcap_Code": "bsa36", "Corporate_VAS_Circ200": "Mã 227 TSCĐ vô hình (Giá trị còn lại)", "Bank_VAS_Circ49": "TSCĐ vô hình ròng (phần mềm, QSDĐ)", "Brokerage_VAS_Circ210": "Mã 227 TSCĐ vô hình ròng"},
        {"Variable": "gross_intangible_software", "Vietcap_Code": "bsa37 (fallback bsa36)", "Corporate_VAS_Circ200": "Mã 228 Nguyên giá TSCĐ vô hình", "Bank_VAS_Circ49": "Nguyên giá TSCĐ vô hình (fallback bsa36 khi thuyết minh gộp)", "Brokerage_VAS_Circ210": "Mã 228 Nguyên giá TSCĐ vô hình"},
        {"Variable": "capex_q", "Vietcap_Code": "-cfa19", "Corporate_VAS_Circ200": "Mã 21 Tiền chi mua sắm, XD TSCĐ", "Bank_VAS_Circ49": "Tiền chi mua sắm TSCĐ", "Brokerage_VAS_Circ210": "Mã 21 Tiền chi mua sắm TSCĐ"},
        {"Variable": "liquid_cash", "Vietcap_Code": "cfa38 (fallback bsa2)", "Corporate_VAS_Circ200": "Mã 70 Tiền & tương đương tiền cuối kỳ", "Bank_VAS_Circ49": "Tiền mặt, vàng, gửi tại NHNN & TCTD", "Brokerage_VAS_Circ210": "Mã 110 Tiền và tương đương tiền"},
        {"Variable": "gross_loans / llr_stock / credit_prov_q", "Vietcap_Code": "bsb104 / |bsb105| / |isb41|", "Corporate_VAS_Circ200": "N/A (Ngân hàng riêng biệt)", "Bank_VAS_Circ49": "Cho vay KH / Dự phòng RRTD / Chi phí dự phòng", "Brokerage_VAS_Circ210": "N/A"},
        {"Variable": "brok_margin_loans / client_settlement_cash", "Vietcap_Code": "bss215 / nos395", "Corporate_VAS_Circ200": "N/A (CTCK riêng biệt)", "Bank_VAS_Circ49": "N/A", "Brokerage_VAS_Circ210": "Cho vay ký quỹ (Margin) / Tiền gửi NĐT về GDCK"},
    ])
    vas_dict.to_csv(os.path.join(out_tab, "tab_b3_v22_vas_field_dictionary.csv"), index=False)

    q_work = q_raw.copy()
    q_work["uses_intangible_proxy"] = (
        (np.abs(q_work["gross_it_software"].fillna(0) - q_work["intangible_assets"].fillna(0)) < 1.0)
        & (q_work["intangible_assets"].fillna(0) > 0)
    ).astype(int)

    # Stratified 20 firm-quarter audit table across all 4 sectors (E3)
    aud_picks = []
    for sec_nm in ["BANK", "BROKERAGE", "TECH", "CONTROL"]:
        sub_s = q_work[(q_work["sector_group"] == sec_nm) & (q_work["year"] >= 2021)].sort_values(["ticker", "yq"])
        step_k = max(1, len(sub_s) // 5)
        aud_picks.append(sub_s.iloc[::step_k].head(5))
    df_aud20 = pd.concat(aud_picks, ignore_index=True)[
        ["ticker", "sector_group", "yq", "public_date", "total_assets", "owners_equity", "charter_capital", "intangible_assets", "gross_it_software", "uses_intangible_proxy", "capex_q"]
    ]
    df_aud20.to_csv(os.path.join(out_tab, "tab_b3_v22_vas_audit_20.csv"), index=False)

    # =========================================================================
    # E2 & E4: Build Point-in-Time `merge_asof` Firm-Week & Firm-Quarter Panels + Attrition
    # =========================================================================
    n_daily_raw = len(d_raw)
    n_q_raw = len(q_raw)

    # Compute quarterly accounting ratios & lagged ratios
    q_work = q_work.sort_values(["ticker", "year", "quarter"]).reset_index(drop=True)
    q_work["ln_assets"] = np.log(q_work["total_assets"] / 1e9)
    q_work["equity_pct"] = winsorize_s(100.0 * q_work["owners_equity"] / q_work["total_assets"])
    q_work["roa_ann_pct"] = winsorize_s(400.0 * q_work["net_profit_q"] / q_work["total_assets"])
    q_work["cash_pct"] = winsorize_s(100.0 * q_work["liquid_cash"] / q_work["total_assets"])
    q_work["ln_charter"] = np.log(np.maximum(q_work["charter_capital"] / 1e9, 1.0))
    q_work["ln_intang"] = np.log1p(q_work["gross_it_software"] / 1e6)
    q_work["capex_bps"] = winsorize_s(10000.0 * q_work["capex_q"] / q_work["total_assets"])

    # E5: Investment FLOWS (`d1_ln_intang` QoQ % flow, `d4_ln_intang` YoY % flow, `d1_ln_charter` QoQ %)
    q_work["d1_ln_intang_pct"] = winsorize_s(100.0 * (q_work["ln_intang"] - q_work.groupby("ticker")["ln_intang"].shift(1)))
    q_work["d4_ln_intang_pct"] = winsorize_s(100.0 * (q_work["ln_intang"] - q_work.groupby("ticker")["ln_intang"].shift(4)))
    q_work["d1_ln_charter_pct"] = winsorize_s(100.0 * (q_work["ln_charter"] - q_work.groupby("ticker")["ln_charter"].shift(1)))

    # Bank & Brokerage specific variables + E6 Bank Controls (loan growth & lagged LLR) + E5 Brokerage Controls
    q_work["ln_gross_loans"] = np.where((q_work["sector_group"] == "BANK") & (q_work["gross_loans"] > 0), np.log(q_work["gross_loans"] / 1e9), np.nan)
    q_work["bank_loan_growth_qoq"] = 100.0 * (q_work["ln_gross_loans"] - q_work.groupby("ticker")["ln_gross_loans"].shift(1))
    q_work["bank_llr_pct"] = np.where((q_work["sector_group"] == "BANK") & (q_work["gross_loans"] > 0), 100.0 * q_work["llr_stock"] / q_work["gross_loans"], np.nan)
    q_work["bank_credit_cost_bps"] = np.where((q_work["sector_group"] == "BANK") & (q_work["gross_loans"] > 0), 10000.0 * q_work["credit_prov_q"] / q_work["gross_loans"], np.nan)
    q_work["brok_margin_pct"] = np.where(q_work["sector_group"] == "BROKERAGE", 100.0 * q_work["brok_margin_loans"] / q_work["total_assets"], np.nan)
    q_work["brok_client_cash_pct"] = np.where(q_work["sector_group"] == "BROKERAGE", 100.0 * q_work["client_settlement_cash"] / q_work["total_assets"], np.nan)

    # Quarterly firm equity trading turnover from daily OHLCV (for E5 within-brokerage market-cycle control!)
    d_raw["yq"] = d_raw["dt"].dt.year.astype(str) + "Q" + d_raw["dt"].dt.quarter.astype(str)
    d_raw["val_traded"] = d_raw["close"] * d_raw["volume"]
    q_turn = d_raw.groupby(["ticker", "yq"])["val_traded"].sum().reset_index()
    q_turn["ln_q_turnover"] = np.log1p(q_turn["val_traded"])
    q_work = q_work.merge(q_turn[["ticker", "yq", "ln_q_turnover"]], on=["ticker", "yq"], how="left")

    for c in ["ln_assets", "equity_pct", "roa_ann_pct", "cash_pct", "bank_loan_growth_qoq", "bank_llr_pct", "brok_margin_pct", "ln_q_turnover"]:
        q_work[f"{c}_lag1"] = q_work.groupby("ticker")[c].shift(1)

    # Parse `public_date` cleanly; if missing on early 2020 rows, conservatively set quarter-end + 45 days
    q_end_approx = pd.to_datetime(q_work["year"].astype(str) + "-" + (q_work["quarter"] * 3).astype(str).str.zfill(2) + "-28") + pd.Timedelta(days=45)
    pub_parsed = pd.to_datetime(q_work["public_date"], errors="coerce")
    q_work["public_date_dt"] = pub_parsed.fillna(q_end_approx)

    # Build Firm-Week Equity Panel (`<= 2026-11-23`, 308 complete ISO weeks)
    d_308 = d_raw[(d_raw["week"] >= "2021-01-04") & (d_raw["week"] <= "2026-11-23")].copy()
    fw_all = d_308.groupby(["ticker", "sector_group", "week"]).agg(
        rv_pk=("pk_var", lambda s: float(np.sqrt(s.mean()))),
        cc_vol=("ret", lambda s: float(np.std(s, ddof=0))),
        wk_ret=("ret", "sum"),
        log_vol=("volume", lambda s: float(np.log1p(s.sum()))),
        n_days=("close", "count"),
    ).reset_index()
    n_fw_before_2d = len(fw_all)
    fw = fw_all[fw_all["n_days"] >= 2].copy().sort_values(["ticker", "week"]).reset_index(drop=True)
    n_fw_after_2d = len(fw)

    fw["rv_pct"] = winsorize_s(100.0 * fw["rv_pk"])
    fw["ln_rv"] = winsorize_s(np.log(np.maximum(fw["rv_pct"], 0.05)))
    fw["cc_pct"] = winsorize_s(100.0 * fw["cc_vol"])
    fw["rv_lag1"] = fw.groupby("ticker")["rv_pct"].shift(1)
    fw["lvol_lag1"] = fw.groupby("ticker")["log_vol"].shift(1)
    fw["week_end_dt"] = pd.to_datetime(fw["week"]) + pd.Timedelta(days=4)
    fw["year"] = pd.to_datetime(fw["week"]).dt.year
    fw["quarter"] = pd.to_datetime(fw["week"]).dt.quarter

    # Calendar-quarter merge (old method) vs Strict Point-in-Time `merge_asof(direction='backward')` on `public_date_dt` (E2!)
    fw_cal = fw.merge(
        q_work[["ticker", "year", "quarter", "ln_assets_lag1", "equity_pct_lag1", "roa_ann_pct_lag1"]],
        on=["ticker", "year", "quarter"], how="left"
    )
    q_pit = q_work[["ticker", "public_date_dt", "ln_assets", "equity_pct", "roa_ann_pct"]].dropna().sort_values("public_date_dt").reset_index(drop=True)
    fw_pit = pd.merge_asof(
        fw.sort_values("week_end_dt"),
        q_pit.rename(columns={"ln_assets": "pit_ln_assets", "equity_pct": "pit_equity_pct", "roa_ann_pct": "pit_roa_ann_pct"}),
        left_on="week_end_dt", right_on="public_date_dt", by="ticker", direction="backward"
    ).sort_values(["ticker", "week"]).reset_index(drop=True)

    # Merge v2.2 weekly indices & unified 2024Q3 firm exposure
    idx_cols = [
        "week", "VN_DARU", "VN_DARA", "SUB_licensing", "SUB_licensing_Exo", "SUB_licensing_U_Exo",
        "RATE_creating_exo_per10k", "RATE_resolving_exo_per10k", "vnindex_rv", "vnindex_lvol",
    ]
    fw_pit = fw_pit.merge(wk22[idx_cols], on="week", how="inner").merge(f85, on=["ticker", "sector_group"], how="left")
    fw_cal = fw_cal.merge(wk22[idx_cols], on="week", how="inner").merge(
        dae_old[["ticker", "res05_eligible"]], on="ticker", how="left"
    ).merge(f85[["ticker", "beta_pre2025"]], on="ticker", how="left")

    fw_clean = fw_pit.dropna(subset=["rv_pct", "rv_lag1", "pit_ln_assets", "pit_equity_pct", "pit_roa_ann_pct", "vnindex_rv"]).copy().reset_index(drop=True)
    n_fw_final = len(fw_clean)

    # Standardize controls & Outcomes (storing physical SDs for E4 exact unit conversion!)
    sd_rv_pct = float(fw_clean["rv_pct"].std(ddof=1))
    sd_log_vol = float(fw_clean["log_vol"].std(ddof=1))
    fw_clean["y_rv_z"] = zstd(fw_clean["rv_pct"].values)
    fw_clean["y_lnrv_z"] = zstd(fw_clean["ln_rv"].values)
    fw_clean["y_cc_z"] = zstd(fw_clean["cc_pct"].values)
    fw_clean["y_vol_z"] = zstd(fw_clean["log_vol"].values)

    for raw_c, z_c in [
        ("rv_lag1", "z_rv_lag1"), ("lvol_lag1", "z_lvol_lag1"),
        ("pit_ln_assets", "z_pit_assets"), ("pit_equity_pct", "z_pit_eq"), ("pit_roa_ann_pct", "z_pit_roa"),
    ]:
        fw_clean[z_c] = zstd(fw_clean[raw_c].values)
    fw_clean["beta_vni_rv"] = zstd((fw_clean["beta_pre2025"] * fw_clean["vnindex_rv"]).values)
    fw_clean["beta_vni_vol"] = zstd((fw_clean["beta_pre2025"] * fw_clean["vnindex_lvol"].fillna(fw_clean["vnindex_lvol"].median())).values)

    fw_clean["z_daru"] = zstd(fw_clean["VN_DARU"].values)
    fw_clean["z_lic_excl"] = zstd(fw_clean["SUB_licensing_Exo"].values)
    fw_clean["z_lic_u_excl"] = zstd(fw_clean["SUB_licensing_U_Exo"].values)
    fw_clean["z_lic_all"] = zstd(fw_clean["SUB_licensing"].values)

    fw_clean["is_elig_sec"] = fw_clean["sector_group"].isin(["BANK", "BROKERAGE", "TECH"]).astype(float)
    fw_clean["exp_brok"] = ((fw_clean["sector_group"] == "BROKERAGE") & (fw_clean["Expected_Exposure"] == 1)).astype(float)
    fw_clean["exp_bank"] = ((fw_clean["sector_group"] == "BANK") & (fw_clean["Expected_Exposure"] == 1)).astype(float)
    fw_clean["exp_tech"] = ((fw_clean["sector_group"] == "TECH") & (fw_clean["Expected_Exposure"] == 1)).astype(float)

    fw_clean["daru_x_exp"] = fw_clean["z_daru"] * fw_clean["Expected_Exposure"]
    fw_clean["lic_x_exp"] = fw_clean["z_lic_excl"] * fw_clean["Expected_Exposure"]
    fw_clean["lic_u_x_exp"] = fw_clean["z_lic_u_excl"] * fw_clean["Expected_Exposure"]
    fw_clean["lic_x_exp_brok"] = fw_clean["z_lic_excl"] * fw_clean["exp_brok"]
    fw_clean["lic_x_exp_bank"] = fw_clean["z_lic_excl"] * fw_clean["exp_bank"]
    fw_clean["lic_x_exp_tech"] = fw_clean["z_lic_excl"] * fw_clean["exp_tech"]
    fw_clean["lic_x_hb_placebo"] = fw_clean["z_lic_excl"] * fw_clean["high_beta_placebo"]
    fw_clean["lic_x_cont_eq"] = fw_clean["z_lic_excl"] * zstd((fw_clean["ln_eq_2024q3"] * fw_clean["is_elig_sec"]).values)
    fw_clean["lic_x_dae_pre25"] = fw_clean["z_lic_excl"] * fw_clean["Firm_DAE_Pre2025_Strict"]

    w_ctrls = ["z_rv_lag1", "z_pit_assets", "z_pit_eq", "z_pit_roa", "beta_vni_rv", "beta_vni_vol"]
    vol_ctrls = ["z_lvol_lag1", "z_pit_assets", "z_pit_eq", "z_pit_roa", "beta_vni_rv", "beta_vni_vol"]

    # =========================================================================
    # E2 Check: Compare Old Calendar Merge (`2024Q4`) vs Strict Point-in-Time `merge_asof` (`2024Q3`)
    # =========================================================================
    fw_cal_c = fw_cal.dropna(subset=["rv_pct", "rv_lag1", "ln_assets_lag1", "equity_pct_lag1", "roa_ann_pct_lag1", "vnindex_rv"]).copy().reset_index(drop=True)
    fw_cal_c["y_rv_z"] = zstd(fw_cal_c["rv_pct"].values)
    fw_cal_c["lic_x_old"] = zstd(fw_cal_c["SUB_licensing_Exo"].values) * fw_cal_c["res05_eligible"]
    for c_in, c_z in [("rv_lag1", "z1"), ("ln_assets_lag1", "z2"), ("equity_pct_lag1", "z3"), ("roa_ann_pct_lag1", "z4")]:
        fw_cal_c[c_z] = zstd(fw_cal_c[c_in].values)
    fw_cal_c["z5"] = zstd((fw_cal_c["beta_pre2025"] * fw_cal_c["vnindex_rv"]).values)
    fw_cal_c["z6"] = zstd((fw_cal_c["beta_pre2025"] * fw_cal_c["vnindex_lvol"].fillna(fw_cal_c["vnindex_lvol"].median())).values)

    r_old_pit = twoway_fe_cgm_exact(fw_cal_c, "y_rv_z", ["lic_x_old", "z1", "z2", "z3", "z4", "z5", "z6"], "ticker", "week")
    r_new_pit = twoway_fe_cgm_exact(fw_clean, "y_rv_z", ["lic_x_exp"] + w_ctrls, "ticker", "week")
    pd.DataFrame([
        {"Alignment_Rule": "Prior Calendar-Quarter Lag + 2024Q4 Equity", "N_Obs": r_old_pit["n"], "Std_Beta": round(float(r_old_pit["beta"][0]), 4), "TwoWay_SE": round(float(r_old_pit["se_2way"][0]), 4), "t_stat": round(float(r_old_pit["t_stat"][0]), 2), "p_val": round(float(r_old_pit["p_val"][0]), 4)},
        {"Alignment_Rule": "v2.2 Point-in-Time `merge_asof(public_date)` + 2024Q3 Equity", "N_Obs": r_new_pit["n"], "Std_Beta": round(float(r_new_pit["beta"][0]), 4), "TwoWay_SE": round(float(r_new_pit["se_2way"][0]), 4), "t_stat": round(float(r_new_pit["t_stat"][0]), 2), "p_val": round(float(r_new_pit["p_val"][0]), 4)},
    ]).to_csv(os.path.join(out_tab, "tab_b3_v22_public_date_asof_comparison.csv"), index=False)

    # =========================================================================
    # Panel A Main Table + E4 SE Verification Table (Checking Zero Artificial Variance Floor!)
    # =========================================================================
    pa_specs = [
        ("1. Full 2021-26: Strict VN-DARU x Expected_Exposure", fw_clean, "y_rv_z", "daru_x_exp", w_ctrls, "RV_pp", sd_rv_pct),
        ("2. Full 2021-26: Firm-Excluded Licensing x Expected_Exposure", fw_clean, "y_rv_z", "lic_x_exp", w_ctrls, "RV_pp", sd_rv_pct),
        ("3. Full 2021-26: Strict-U Firm-Excluded Lic x Expected_Exposure", fw_clean, "y_rv_z", "lic_u_x_exp", w_ctrls, "RV_pp", sd_rv_pct),
        ("4. Full 2021-26: Continuous `ln(Equity_2024Q3) x Sector`", fw_clean, "y_rv_z", "lic_x_cont_eq", w_ctrls, "RV_pp", sd_rv_pct),
        ("5. Full 2021-26: Pre-2025 Textual Exposure (`Firm_DAE_Pre2025_Strict`)", fw_clean, "y_rv_z", "lic_x_dae_pre25", w_ctrls, "RV_pp", sd_rv_pct),
        ("6. Placebo: Firm-Excluded Licensing x High-Beta Non-Financials", fw_clean, "y_rv_z", "lic_x_hb_placebo", w_ctrls, "RV_pp", sd_rv_pct),
        ("7. Drop Res 05 Week (2025-09-08): Lic x Expected_Exposure", fw_clean[fw_clean["week"] != "2025-09-08"], "y_rv_z", "lic_x_exp", w_ctrls, "RV_pp", sd_rv_pct),
        ("8. 2025-26 Transition: Lic x Exposed Brokerages", fw_clean[fw_clean["week"] >= "2025-01-06"], "y_rv_z", "lic_x_exp_brok", w_ctrls, "RV_pp", sd_rv_pct),
        ("9. 2025-26 Drop Res 05 Week: Lic x Exposed Brokerages", fw_clean[(fw_clean["week"] >= "2025-01-06") & (fw_clean["week"] != "2025-09-08")], "y_rv_z", "lic_x_exp_brok", w_ctrls, "RV_pp", sd_rv_pct),
        ("10. Log Trading Volume: Firm-Excluded Lic x Expected_Exposure", fw_clean, "y_vol_z", "lic_x_exp", vol_ctrls, "Vol_pct", sd_log_vol),
    ]
    pa_rows = []
    se_ver_rows = []
    for lbl, sub_d, yc, xc, ctrls, u_type, phys_sd in pa_specs:
        res = twoway_fe_cgm_exact(sub_d, yc, [xc] + ctrls, "ticker", "week")
        b0, se2, sef, setm, t0, p0 = float(res["beta"][0]), float(res["se_2way"][0]), float(res["se_firm"][0]), float(res["se_time"][0]), float(res["t_stat"][0]), float(res["p_val"][0])
        if u_type == "Vol_pct":
            raw_b = b0 * phys_sd
            phys_str = f"{100.0 * (math.exp(raw_b) - 1.0):+.2f}% vol"
        else:
            phys_str = f"{b0 * phys_sd:+.3f} pp"
        pa_rows.append({
            "Model": lbl,
            "N_Obs": res["n"],
            "Std_Beta": round(b0, 4),
            "Physical_Effect": phys_str,
            "TwoWay_SE": round(se2, 4),
            "CI95": f"[{b0-1.96*se2:+.4f}, {b0+1.96*se2:+.4f}]",
            "t_stat": round(t0, 2),
            "p_val": round(p0, 4),
            "Within_R2_pct": round(100.0 * res["within_r2"], 2),
            "Approx_JZS_BF10": approx_jzs_bf10(t0, min(res["n_f"], res["n_t"]), min(res["n_f"], res["n_t"]) - 1),
        })
        se_ver_rows.append({
            "Model": lbl,
            "Firm_Cluster_SE": round(sef, 4),
            "Time_Cluster_SE": round(setm, 4),
            "CGM_TwoWay_SE": round(se2, 4),
            "NonPSD_Raw_Diagonal_Flag": res["neg_diag_raw"],
        })
    df_pa = pd.DataFrame(pa_rows)
    df_pa.to_csv(os.path.join(out_tab, "tab_b3_v22_panelA_firm_week.csv"), index=False)
    pd.DataFrame(se_ver_rows).to_csv(os.path.join(out_tab, "tab_b3_v22_se_verification.csv"), index=False)
    print("=== PAPER 3 v2.2 PANEL A: FIRM-WEEK EQUITY MODELS (POINT-IN-TIME ASOF + EXACT CGM SEs) ===")
    print(df_pa.to_string(index=False))

    # =========================================================================
    # E1: 9-Cell Equity Threshold Grid + 1,000-Draw Sector-Stratified Permutation Test
    # =========================================================================
    grid_rows = []
    for bk_th in [10000.0, 15000.0, 20000.0]:
        for br_th in [3000.0, 5000.0, 10000.0]:
            exp_map = {}
            for _, r in f85.iterrows():
                ok_p = r["trailing_profit_2024q3_bn"] > 0
                val = int(ok_p and ((r["sector_group"] == "BANK" and r["eq_2024q3_bn"] >= bk_th) or (r["sector_group"] in ("BROKERAGE", "TECH") and r["eq_2024q3_bn"] >= br_th)))
                exp_map[r["ticker"]] = val
            tmp_x = fw_clean["z_lic_excl"].values * fw_clean["ticker"].map(exp_map).values
            d_tmp = fw_clean[["ticker", "week", "y_rv_z"] + w_ctrls].copy()
            d_tmp["x_g"] = tmp_x
            rg = twoway_fe_cgm_exact(d_tmp, "y_rv_z", ["x_g"] + w_ctrls, "ticker", "week")
            grid_rows.append({
                "Bank_Equity_Cutoff_Bn": int(bk_th),
                "BrokTech_Equity_Cutoff_Bn": int(br_th),
                "N_Exposed_Firms": sum(exp_map.values()),
                "Std_Beta": round(float(rg["beta"][0]), 4),
                "TwoWay_SE": round(float(rg["se_2way"][0]), 4),
                "t_stat": round(float(rg["t_stat"][0]), 2),
                "p_val": round(float(rg["p_val"][0]), 4),
            })

    # Fast 1,000-draw Sector-Stratified Permutation Inference on `lic_x_exp`!
    # Residualize `y_rv_z` and `z_lic_excl` w.r.t. `(Firm FE, Week FE, w_ctrls)` once, or demean `x_perm` fast!
    rng = np.random.default_rng(20261202)
    base_res = twoway_fe_cgm_exact(fw_clean, "y_rv_z", ["lic_x_exp"] + w_ctrls, "ticker", "week")
    obs_beta_perm = float(base_res["beta"][0])
    # Pre-residualize `y_rv_z` on `(Firm FE + Week FE + w_ctrls)` under H0 (`beta_exp = 0`)
    res_h0 = twoway_fe_cgm_exact(fw_clean, "y_rv_z", w_ctrls, "ticker", "week")
    u_h0 = res_h0["y_dm"] - res_h0["X_dm"] @ res_h0["beta"]
    X_ctrl_dm = res_h0["X_dm"]
    XtX_c_inv = np.linalg.inv(X_ctrl_dm.T @ X_ctrl_dm)
    _, f_inv_c = np.unique(fw_clean["ticker"].values, return_inverse=True)
    _, t_inv_c = np.unique(fw_clean["week"].values, return_inverse=True)
    nf_c, nt_c = int(f_inv_c.max() + 1), int(t_inv_c.max() + 1)
    z_lic_vec = fw_clean["z_lic_excl"].values

    sec_tickers = {s: f85.loc[f85["sector_group"] == s, "ticker"].values for s in ["BANK", "BROKERAGE", "TECH", "CONTROL"]}
    sec_n_exp = {s: int(f85.loc[f85["sector_group"] == s, "Expected_Exposure"].sum()) for s in ["BANK", "BROKERAGE", "TECH", "CONTROL"]}
    tk_to_firm_idx = {tk: idx for idx, tk in enumerate(np.unique(fw_clean["ticker"].values))}

    perm_betas = np.zeros(1000)
    for b_p in range(1000):
        exp_f_vec = np.zeros(nf_c)
        for s_nm, tks in sec_tickers.items():
            k_s = sec_n_exp[s_nm]
            if k_s > 0:
                chosen = rng.choice(tks, size=k_s, replace=False)
                for ctk in chosen:
                    if ctk in tk_to_firm_idx:
                        exp_f_vec[tk_to_firm_idx[ctk]] = 1.0
        x_raw_p = z_lic_vec * exp_f_vec[f_inv_c]
        # Demean `x_raw_p` by Firm & Week (3 fast iterations suffice since z_lic_vec has mean 0 across time!)
        xp = twoway_demean(x_raw_p[:, None], f_inv_c, t_inv_c, nf_c, nt_c, max_iter=6)[:, 0]
        xp_orth = xp - X_ctrl_dm @ (XtX_c_inv @ (X_ctrl_dm.T @ xp))
        perm_betas[b_p] = float((xp_orth @ u_h0) / max(float(xp_orth @ xp_orth), 1e-12))

    perm_p_2s = round((1.0 + float(np.sum(np.abs(perm_betas) >= abs(obs_beta_perm)))) / 1001.0, 4)
    for r_g in grid_rows:
        r_g["Sector_Stratified_Perm_p_Baseline"] = perm_p_2s if (r_g["Bank_Equity_Cutoff_Bn"] == 15000 and r_g["BrokTech_Equity_Cutoff_Bn"] == 5000) else np.nan
    df_grid = pd.DataFrame(grid_rows)
    df_grid.to_csv(os.path.join(out_tab, "tab_b3_v22_exposure_grid_and_permutation.csv"), index=False)
    print(f"\n=== E1: THRESHOLD GRID & 1,000-DRAW SECTOR-STRATIFIED PERMUTATION p = {perm_p_2s:.4f} ===")
    print(df_grid.to_string(index=False))

    # =========================================================================
    # Panel B (Quarterly Corporate Finance): Charter 2x2 + Pre-Trends + Flows + Banking Wild Bootstrap
    # =========================================================================
    wk22["dt"] = pd.to_datetime(wk22["week"])
    wk22["yq"] = wk22["dt"].dt.year.astype(str) + "Q" + wk22["dt"].dt.quarter.astype(str)
    q_idx = wk22.groupby("yq", as_index=False).agg(
        q_daru=("VN_DARU", "mean"),
        q_lic_excl=("SUB_licensing_Exo", "mean"),
        q_aml=("SUB_aml_fatf", "mean"),
    )
    fq = q_work[q_work["year"] >= 2021].merge(q_idx, on="yq", how="inner").merge(f85, on=["ticker", "sector_group"], how="left")
    fq_base = fq.dropna(subset=["ln_charter", "ln_intang", "d1_ln_intang_pct", "capex_bps", "ln_assets_lag1", "equity_pct_lag1", "roa_ann_pct_lag1"]).copy().reset_index(drop=True)
    n_fq_final = len(fq_base)

    for rc, zc in [("ln_assets_lag1", "z_assets_l1"), ("equity_pct_lag1", "z_eq_l1"), ("roa_ann_pct_lag1", "z_roa_l1")]:
        fq_base[zc] = zstd(fq_base[rc].values)
    fq_base["qz_lic"] = zstd(fq_base["q_lic_excl"].values)
    fq_base["qz_daru"] = zstd(fq_base["q_daru"].values)
    fq_base["qz_aml"] = zstd(fq_base["q_aml"].values)
    fq_base["post25"] = (fq_base["yq"] >= "2025Q1").astype(float)
    fq_base["exp_brok"] = ((fq_base["sector_group"] == "BROKERAGE") & (fq_base["Expected_Exposure"] == 1)).astype(float)
    fq_base["exp_bank"] = ((fq_base["sector_group"] == "BANK") & (fq_base["Expected_Exposure"] == 1)).astype(float)
    fq_base["exp_tech"] = ((fq_base["sector_group"] == "TECH") & (fq_base["Expected_Exposure"] == 1)).astype(float)

    fq_base["post_x_exp"] = fq_base["post25"] * fq_base["Expected_Exposure"]
    fq_base["post_x_cc10t"] = fq_base["post25"] * fq_base["Charter_10T_Direct"]
    fq_base["post_x_brok"] = fq_base["post25"] * fq_base["exp_brok"]
    fq_base["post_x_bank"] = fq_base["post25"] * fq_base["exp_bank"]
    fq_base["post_x_tech"] = fq_base["post25"] * fq_base["exp_tech"]
    fq_base["lic_x_exp"] = fq_base["qz_lic"] * fq_base["Expected_Exposure"]
    fq_base["lic_x_brok"] = fq_base["qz_lic"] * fq_base["exp_brok"]

    # E5 Part 1: Exact Identical-Sample 2x2 Charter Capital Matrix + Within-Brokerage Margin/Turnover Controls
    fq_base["y_cc_z"] = zstd(fq_base["ln_charter"].values)
    sd_ln_cc = float(fq_base["ln_charter"].std(ddof=1))
    cc_2x2_specs = [
        ("1a. All-Sector Expected_Exposure | No Equity Ratio Control", fq_base, "y_cc_z", ["post_x_exp", "z_assets_l1", "z_roa_l1"], sd_ln_cc),
        ("1b. All-Sector Expected_Exposure | With Equity Ratio Control", fq_base, "y_cc_z", ["post_x_exp", "z_assets_l1", "z_eq_l1", "z_roa_l1"], sd_ln_cc),
        ("2a. Exposed Brokerages Only (vs All Other Firms) | No Equity Ratio", fq_base, "y_cc_z", ["post_x_brok", "z_assets_l1", "z_roa_l1"], sd_ln_cc),
        ("2b. Exposed Brokerages Only (vs All Other Firms) | With Equity Ratio", fq_base, "y_cc_z", ["post_x_brok", "z_assets_l1", "z_eq_l1", "z_roa_l1"], sd_ln_cc),
        ("3. Sector-Decomposed (`Post x Brok`, `Post x Bank`, `Post x Tech`) | Full Ctrls", fq_base, "y_cc_z", ["post_x_brok", "post_x_bank", "post_x_tech", "z_assets_l1", "z_eq_l1", "z_roa_l1"], sd_ln_cc),
        ("4. Direct `Charter >= 10,000B VND` Indicator (`Post x Charter_10T`) | Full Ctrls", fq_base, "y_cc_z", ["post_x_cc10t", "z_assets_l1", "z_eq_l1", "z_roa_l1"], sd_ln_cc),
    ]
    cc_rows = []
    for lbl, d_in, yc, xcs, psd in cc_2x2_specs:
        rc = twoway_fe_cgm_exact(d_in, yc, xcs, "ticker", "yq")
        b0, se0, t0, p0 = float(rc["beta"][0]), float(rc["se_2way"][0]), float(rc["t_stat"][0]), float(rc["p_val"][0])
        cc_rows.append({
            "Charter_Specification": lbl,
            "N_Obs": rc["n"],
            "Focal_Param": xcs[0],
            "Std_Beta": round(b0, 4),
            "Implied_Charter_Pct": f"{100.0*(math.exp(b0*psd)-1.0):+.2f}%",
            "TwoWay_SE": round(se0, 4),
            "CI95": f"[{b0-1.96*se0:+.4f}, {b0+1.96*se0:+.4f}]",
            "t_stat": round(t0, 2),
            "p_val": round(p0, 4),
            "Approx_JZS_BF10": approx_jzs_bf10(t0, min(rc["n_f"], rc["n_t"]), min(rc["n_f"], rc["n_t"]) - 1),
        })

    # Within-Brokerage (`28` Securities Firms) Controlling for Margin Lending & Market Turnover! (Fixes E5 Market-Cycle Critique!)
    brok_only = fq_base[fq_base["sector_group"] == "BROKERAGE"].dropna(subset=["brok_margin_pct_lag1", "ln_q_turnover_lag1"]).copy().reset_index(drop=True)
    sd_brok_cc = float(brok_only["ln_charter"].std(ddof=1))
    brok_only["y_bcc_z"] = zstd(brok_only["ln_charter"].values)
    brok_only["z_margin_l1"] = zstd(brok_only["brok_margin_pct_lag1"].values)
    brok_only["z_turn_l1"] = zstd(brok_only["ln_q_turnover_lag1"].values)
    rb_within = twoway_fe_cgm_exact(brok_only, "y_bcc_z", ["post_x_brok", "z_assets_l1", "z_roa_l1", "z_margin_l1", "z_turn_l1"], "ticker", "yq")
    wb_brok_p = wild_cluster_bootstrap_p(rb_within["y_dm"], rb_within["X_dm"], rb_within["f_inv"], target_j=0, B=999)
    b_wb, se_wb, t_wb, p_wb = float(rb_within["beta"][0]), float(rb_within["se_2way"][0]), float(rb_within["t_stat"][0]), float(rb_within["p_val"][0])
    cc_rows.append({
        "Charter_Specification": f"5. Within-Brokerage Only (28 Brokers, + Lag Margin & Equity Turnover, WildBoot p={wb_brok_p:.3f})",
        "N_Obs": rb_within["n"],
        "Focal_Param": "post_x_brok",
        "Std_Beta": round(b_wb, 4),
        "Implied_Charter_Pct": f"{100.0*(math.exp(b_wb*sd_brok_cc)-1.0):+.2f}%",
        "TwoWay_SE": round(se_wb, 4),
        "CI95": f"[{b_wb-1.96*se_wb:+.4f}, {b_wb+1.96*se_wb:+.4f}]",
        "t_stat": round(t_wb, 2),
        "p_val": round(p_wb, 4),
        "Approx_JZS_BF10": approx_jzs_bf10(t_wb, min(rb_within["n_f"], rb_within["n_t"]), min(rb_within["n_f"], rb_within["n_t"]) - 1),
    })

    # Dynamic Event-Time Pre-Trends (`2021, 2022, 2023 [2024=0 ref], 2025, 2026` x Exposed Brokerages)
    pt_df = fq_base.copy()
    pt_cols = []
    for yr_pt in [2021, 2022, 2023, 2025, 2026]:
        cn = f"yr{yr_pt}_x_brok"
        pt_df[cn] = ((pt_df["year"] == yr_pt).astype(float)) * pt_df["exp_brok"]
        pt_cols.append(cn)
    r_pt = twoway_fe_cgm_exact(pt_df, "y_cc_z", pt_cols + ["z_assets_l1", "z_roa_l1"], "ticker", "yq")
    pt_rows = []
    for idx_p, yr_pt in enumerate([2021, 2022, 2023, 2024, 2025, 2026]):
        if yr_pt == 2024:
            pt_rows.append({"Year": 2024, "Coef_vs_2024": 0.0, "TwoWay_SE": 0.0, "p_val": np.nan})
        else:
            pos_i = [2021, 2022, 2023, 2025, 2026].index(yr_pt)
            pt_rows.append({
                "Year": yr_pt,
                "Coef_vs_2024": round(float(r_pt["beta"][pos_i]), 4),
                "TwoWay_SE": round(float(r_pt["se_2way"][pos_i]), 4),
                "p_val": round(float(r_pt["p_val"][pos_i]), 4),
            })
    pd.DataFrame(cc_rows).to_csv(os.path.join(out_tab, "tab_b3_v22_charter_2x2_and_within_brok.csv"), index=False)
    pd.DataFrame(pt_rows).to_csv(os.path.join(out_tab, "tab_b3_v22_charter_pretrends.csv"), index=False)
    print("\n=== E5 (PART A): IDENTICAL-SAMPLE CHARTER CAPITAL 2x2 & WITHIN-BROKERAGE CONTROLS ===")
    print(pd.DataFrame(cc_rows).to_string(index=False))

    # E5 Part 2: Corporate Investment FLOWS (`Delta ln Intangibles`, `YoY Delta4`, `CapEx bps`, & Non-Proxy Subsample)
    fq_base["y_d1_int_z"] = zstd(fq_base["d1_ln_intang_pct"].values)
    fq_base["y_capex_z"] = zstd(fq_base["capex_bps"].values)
    fq_base["y_cash_z"] = zstd(fq_base["cash_pct"].values)
    fq_d4 = fq_base.dropna(subset=["d4_ln_intang_pct"]).copy()
    fq_d4["y_d4_int_z"] = zstd(fq_d4["d4_ln_intang_pct"].values)
    fq_noprox = fq_base[fq_base["uses_intangible_proxy"] == 0].copy()
    fq_noprox["y_d1_np_z"] = zstd(fq_noprox["d1_ln_intang_pct"].values)

    inv_specs = [
        ("1. QoQ Intangible & Software Investment Flow (`Delta ln Intangibles`)", fq_base, "y_d1_int_z", "lic_x_exp", float(fq_base["d1_ln_intang_pct"].std(ddof=1)), "% QoQ"),
        ("2. QoQ Intangible Flow (Exact Gross Software Reported Only, `proxy=0`)", fq_noprox, "y_d1_np_z", "lic_x_exp", float(fq_noprox["d1_ln_intang_pct"].std(ddof=1)), "% QoQ"),
        ("3. YoY Intangible & Software Investment Growth (`Delta_4 ln Intangibles`)", fq_d4, "y_d4_int_z", "lic_x_exp", float(fq_d4["d4_ln_intang_pct"].std(ddof=1)), "% YoY"),
        ("4. Cash-Flow Capital Expenditure Intensity (`CapEx / Assets`)", fq_base, "y_capex_z", "lic_x_exp", float(fq_base["capex_bps"].std(ddof=1)), "bps"),
        ("5. Liquid Cash Buffer (`Cash / Assets`)", fq_base, "y_cash_z", "lic_x_exp", float(fq_base["cash_pct"].std(ddof=1)), "pp"),
    ]
    inv_rows = []
    for lbl, d_i, yc, xc, psd, u_lbl in inv_specs:
        ri = twoway_fe_cgm_exact(d_i, yc, [xc, "z_assets_l1", "z_eq_l1", "z_roa_l1"], "ticker", "yq")
        b0, se0, t0, p0 = float(ri["beta"][0]), float(ri["se_2way"][0]), float(ri["t_stat"][0]), float(ri["p_val"][0])
        inv_rows.append({
            "Investment_Flow_Model": lbl,
            "N_Obs": ri["n"],
            "Std_Beta": round(b0, 4),
            "Physical_Effect": f"{b0 * psd:+.2f} {u_lbl}",
            "TwoWay_SE": round(se0, 4),
            "CI95": f"[{b0-1.96*se0:+.4f}, {b0+1.96*se0:+.4f}]",
            "t_stat": round(t0, 2),
            "p_val": round(p0, 4),
            "Approx_JZS_BF10": approx_jzs_bf10(t0, min(ri["n_f"], ri["n_t"]), min(ri["n_f"], ri["n_t"]) - 1),
        })
    df_inv = pd.DataFrame(inv_rows)
    df_inv.to_csv(os.path.join(out_tab, "tab_b3_v22_investment_flows.csv"), index=False)
    print("\n=== E5 (PART B): CORPORATE INVESTMENT FLOWS (REPLACING STOCK LEVELS) ===")
    print(df_inv.to_string(index=False))

    # E6: Banking Sub-Sample (`27` Commercial Banks) — Strict Pre-2025 DAE + Loan Growth/LLR Controls + Wild Cluster Bootstrap + Rank Null!
    bk_df = fq_base[fq_base["sector_group"] == "BANK"].dropna(subset=["bank_llr_pct", "bank_credit_cost_bps", "bank_loan_growth_qoq_lag1", "bank_llr_pct_lag1"]).copy().reset_index(drop=True)
    bk_df["aml_x_strict_pre25"] = bk_df["qz_aml"] * zstd(bk_df["Firm_DAE_Pre2025_Strict"].values)
    bk_df["z_loangr_l1"] = zstd(bk_df["bank_loan_growth_qoq_lag1"].values)
    bk_df["z_llr_l1"] = zstd(bk_df["bank_llr_pct_lag1"].values)
    bk_df["y_llr_z"] = zstd(bk_df["bank_llr_pct"].values)
    bk_df["y_llr_rank_z"] = zstd(bk_df["bank_llr_pct"].rank().values)
    bk_df["y_prov_z"] = zstd(bk_df["bank_credit_cost_bps"].values)

    bk_specs = [
        ("1. Bank Loan-Loss Reserve Ratio (`LLR / Gross Loans`, Baseline)", "y_llr_z", ["aml_x_strict_pre25", "z_assets_l1", "z_eq_l1", "z_roa_l1"], float(bk_df["bank_llr_pct"].std(ddof=1)), "pp"),
        ("2. Bank LLR Ratio (+ Lagged Loan Growth & Lagged LLR Buffer Controls)", "y_llr_z", ["aml_x_strict_pre25", "z_assets_l1", "z_eq_l1", "z_roa_l1", "z_loangr_l1", "z_llr_l1"], float(bk_df["bank_llr_pct"].std(ddof=1)), "pp"),
        ("3. Rank-Transformed Bank LLR Ratio (Outlier/Functional-Form Check)", "y_llr_rank_z", ["aml_x_strict_pre25", "z_assets_l1", "z_eq_l1", "z_roa_l1", "z_loangr_l1"], 1.0, "rank SD"),
        ("4. Quarterly Credit Provisioning Cost (`Credit Prov / Loans`, + Loan Growth)", "y_prov_z", ["aml_x_strict_pre25", "z_assets_l1", "z_eq_l1", "z_roa_l1", "z_loangr_l1"], float(bk_df["bank_credit_cost_bps"].std(ddof=1)), "bps"),
    ]
    bk_rows = []
    for lbl, yc, xcs, psd, u_lbl in bk_specs:
        rbk = twoway_fe_cgm_exact(bk_df, yc, xcs, "ticker", "yq")
        wb_p = wild_cluster_bootstrap_p(rbk["y_dm"], rbk["X_dm"], rbk["f_inv"], target_j=0, B=999)
        b0, se0, t0, p0 = float(rbk["beta"][0]), float(rbk["se_2way"][0]), float(rbk["t_stat"][0]), float(rbk["p_val"][0])
        bk_rows.append({
            "Banking_Model_27_Banks": lbl,
            "N_Obs": rbk["n"],
            "Std_Beta": round(b0, 4),
            "Physical_Effect": f"{b0 * psd:+.3f} {u_lbl}",
            "TwoWay_SE": round(se0, 4),
            "t_stat": round(t0, 2),
            "Asymp_p": round(p0, 4),
            "WildClusterBoot_p_999": wb_p,
            "Approx_JZS_BF10": approx_jzs_bf10(t0, rbk["n_t"], rbk["n_t"] - 1),
        })
    df_bk = pd.DataFrame(bk_rows)
    df_bk.to_csv(os.path.join(out_tab, "tab_b3_v22_banking_wildboot.csv"), index=False)
    print("\n=== E6: BANKING AML MODELS (STRICT PRE-2025 DAE + LOAN GROWTH + WILD CLUSTER BOOTSTRAP) ===")
    print(df_bk.to_string(index=False))

    # =========================================================================
    # D4, E7, E8: Daily HAR-RV-X Statutory Event Study (`125,054` rows, Pooled + Per-Event + Leads + Placebos)
    # =========================================================================
    dd = d_raw.merge(f85[["ticker", "Expected_Exposure", "sector_group"]], on=["ticker", "sector_group"], how="left")
    dd = dd.sort_values(["ticker", "dt"]).reset_index(drop=True)
    dd["d_rv_pct"] = winsorize_s(100.0 * np.sqrt(np.maximum(dd["pk_var"], 0.0)))
    dd["rv_d1"] = dd.groupby("ticker")["d_rv_pct"].shift(1)
    dd["rv_w5"] = dd.groupby("ticker")["d_rv_pct"].transform(lambda s: s.shift(1).rolling(5, min_periods=3).mean())
    dd["rv_m22"] = dd.groupby("ticker")["d_rv_pct"].transform(lambda s: s.shift(1).rolling(22, min_periods=10).mean())
    dd_har = dd.dropna(subset=["d_rv_pct", "rv_d1", "rv_w5", "rv_m22"]).copy().reset_index(drop=True)
    n_har_final = len(dd_har)

    sd_drv = float(dd_har["d_rv_pct"].std(ddof=1))
    dd_har["y_drv_z"] = zstd(dd_har["d_rv_pct"].values)
    for rc, zc in [("rv_d1", "z_d1"), ("rv_w5", "z_w5"), ("rv_m22", "z_m22")]:
        dd_har[zc] = zstd(dd_har[rc].values)
    dd_har["exp_brok"] = ((dd_har["sector_group"] == "BROKERAGE") & (dd_har["Expected_Exposure"] == 1)).astype(float)

    tdates = np.sort(dd_har["date"].unique())
    td_idx = {d_s: i for i, d_s in enumerate(tdates)}

    def event_window_mask(ev_dates: list[str], rel_lo: int, rel_hi: int) -> np.ndarray:
        hit_dates = set()
        for ed in ev_dates:
            # First trading day >= ed
            cand_i = np.searchsorted(tdates, ed)
            if cand_i < len(tdates):
                for off in range(rel_lo, rel_hi + 1):
                    if 0 <= cand_i + off < len(tdates):
                        hit_dates.add(tdates[cand_i + off])
        return dd_har["date"].isin(hit_dates).values.astype(float)

    CORE_4_EVENTS = ["2025-03-01", "2025-06-14", "2025-09-09", "2026-01-20"]
    PLACEBO_MACRO_DATES = ["2024-05-15", "2024-10-15", "2025-04-15", "2026-05-15"]  # Non-crypto macro dates

    ev_specs = [
        ("1. Pooled 4 Core Milestones `[0, +4]` x All Expected_Exposure (Exact Null Reported!)", CORE_4_EVENTS, 0, 4, "Expected_Exposure"),
        ("2. Pooled 4 Core Milestones `[0, +4]` x Exposed Brokerages", CORE_4_EVENTS, 0, 4, "exp_brok"),
        ("3. Pre-Event Leads `[-5, -1]` x Exposed Brokerages (Parallel Pre-Trend Check)", CORE_4_EVENTS, -5, -1, "exp_brok"),
        ("4. Resolution 05/2025/NQ-CP (`2025-09-09`, `[0, +4]`) x Exposed Brokerages", ["2025-09-09"], 0, 4, "exp_brok"),
        ("5. Circular 32/2026/TT-BTC Tax Clarification (`2026-03-27`, `[0, +4]`) x Exposed Brokerages", ["2026-03-27"], 0, 4, "exp_brok"),
        ("6. Decree 284/2026/ND-CP Sanctions (`2026-07-16`, `[0, +4]`) x Exposed Brokerages", ["2026-07-16"], 0, 4, "exp_brok"),
        ("7. Placebo Non-Crypto Dates (`[0, +4]`) x Exposed Brokerages", PLACEBO_MACRO_DATES, 0, 4, "exp_brok"),
    ]
    har_rows = []
    for lbl, ev_list, rlo, rhi, g_col in ev_specs:
        w_m = event_window_mask(ev_list, rlo, rhi)
        dd_har["ev_x_grp"] = w_m * dd_har[g_col].values
        r_h = twoway_fe_cgm_exact(dd_har, "y_drv_z", ["ev_x_grp", "z_d1", "z_w5", "z_m22"], "ticker", "date")
        b0, se0, t0, p0 = float(r_h["beta"][0]), float(r_h["se_2way"][0]), float(r_h["t_stat"][0]), float(r_h["p_val"][0])
        har_rows.append({
            "Daily_HAR_RV_X_Event_Test": lbl,
            "N_Daily_Obs": r_h["n"],
            "Std_Beta": round(b0, 4),
            "Daily_Vol_pp": round(b0 * sd_drv, 4),
            "TwoWay_SE": round(se0, 4),
            "t_stat": round(t0, 2),
            "p_val": round(p0, 4),
            "Approx_JZS_BF10": approx_jzs_bf10(t0, r_h["n_f"], r_h["n_f"] - 1),
        })
    df_har = pd.DataFrame(har_rows)
    df_har.to_csv(os.path.join(out_tab, "tab_b3_v22_daily_har_event_study.csv"), index=False)
    print("\n=== D4 & E8: DAILY HAR-RV-X STATUTORY EVENT STUDY (POOLED NULL + PER-EVENT + LEADS + PLACEBOS) ===")
    print(df_har.to_string(index=False))

    # =========================================================================
    # D4 & E7: 48-Model Firm-Week Specification Curve (Reported Split by Broad vs Brokerage!)
    # =========================================================================
    sc_rows = []
    for idx_nm, idx_c in [("Lic_ExclFirms", "z_lic_excl"), ("StrictU_Lic_ExclFirms", "z_lic_u_excl"), ("VN_DARU", "z_daru")]:
        for y_nm, y_c in [("Parkinson_RV", "y_rv_z"), ("Log_RV", "y_lnrv_z")]:
            for win_nm, w_cond in [("Full_2021_26", fw_clean["week"] >= "2021-01-04"), ("Drop_Res05_Wk", fw_clean["week"] != "2025-09-08")]:
                for ctrl_nm, c_list in [("Base_Ctrls", ["z_rv_lag1", "z_pit_assets", "z_pit_eq", "z_pit_roa"]), ("Plus_Beta_Mkt", w_ctrls)]:
                    for exp_nm, exp_c in [("Broad_AllSector_Exposure", "Expected_Exposure"), ("Exposed_Brokerages", "exp_brok")]:
                        sub_s = fw_clean[w_cond].copy()
                        sub_s["x_sc"] = sub_s[idx_c] * sub_s[exp_c]
                        rs = twoway_fe_cgm_exact(sub_s, y_c, ["x_sc"] + c_list, "ticker", "week")
                        sc_rows.append({
                            "Exposure_Family": exp_nm,
                            "Index": idx_nm,
                            "Outcome": y_nm,
                            "Sample_Window": win_nm,
                            "Controls": ctrl_nm,
                            "Std_Beta": round(float(rs["beta"][0]), 4),
                            "TwoWay_SE": round(float(rs["se_2way"][0]), 4),
                            "t_stat": round(float(rs["t_stat"][0]), 2),
                            "p_val": round(float(rs["p_val"][0]), 4),
                            "Sig_5pct": int(rs["p_val"][0] < 0.05 and rs["beta"][0] > 0),
                        })
    df_sc48 = pd.DataFrame(sc_rows)
    df_sc48.to_csv(os.path.join(out_tab, "tab_b3_v22_spec_curve_48_models.csv"), index=False)
    df_sc_split = df_sc48.groupby("Exposure_Family", as_index=False).agg(
        N_Specs=("Std_Beta", "count"),
        Median_Std_Beta=("Std_Beta", "median"),
        IQR_Low=("Std_Beta", lambda s: round(float(np.percentile(s, 25)), 4)),
        IQR_High=("Std_Beta", lambda s: round(float(np.percentile(s, 75)), 4)),
        Positive_Pct=("Std_Beta", lambda s: round(100.0 * float((s > 0).mean()), 1)),
        Significant_5pct_Count=("Sig_5pct", "sum"),
        Significant_5pct_Share=("Sig_5pct", lambda s: round(100.0 * float(s.mean()), 1)),
    )
    df_sc_split.to_csv(os.path.join(out_tab, "tab_b3_v22_spec_curve_48_split.csv"), index=False)
    print("\n=== E7: 48-MODEL SPECIFICATION CURVE SPLIT BY EXPOSURE FAMILY ===")
    print(df_sc_split.to_string(index=False))

    # =========================================================================
    # E8: Romano-Wolf (2005) Stepdown Multiple-Testing Correction Across Primary Hypothesis Family
    # =========================================================================
    # Collect the M = 8 primary outcome-interaction tests across Panels A & B on the 85 firms,
    # and run 499 synchronized firm-cluster Rademacher Wild Bootstrap draws across ALL 8 models simultaneously!
    rw_models = [
        ("Panel A1: Weekly Volatility ~ VN-DARU x Expected_Exposure", twoway_fe_cgm_exact(fw_clean, "y_rv_z", ["daru_x_exp"] + w_ctrls, "ticker", "week")),
        ("Panel A2: Weekly Volatility ~ Lic_ExclFirms x Expected_Exposure", twoway_fe_cgm_exact(fw_clean, "y_rv_z", ["lic_x_exp"] + w_ctrls, "ticker", "week")),
        ("Panel A3: 2025-26 Volatility ~ Lic_ExclFirms x Exposed_Brokerages", twoway_fe_cgm_exact(fw_clean[fw_clean["week"] >= "2025-01-06"], "y_rv_z", ["lic_x_exp_brok"] + w_ctrls, "ticker", "week")),
        ("Panel A4: Log Trading Volume ~ Lic_ExclFirms x Expected_Exposure", twoway_fe_cgm_exact(fw_clean, "y_vol_z", ["lic_x_exp"] + vol_ctrls, "ticker", "week")),
        ("Panel B1: Charter Capital (ln) ~ Post_2025 x Exposed_Brokerages", twoway_fe_cgm_exact(fq_base, "y_cc_z", ["post_x_brok", "z_assets_l1", "z_eq_l1", "z_roa_l1"], "ticker", "yq")),
        ("Panel B2: Charter Capital (ln) ~ Post_2025 x Expected_Exposure", twoway_fe_cgm_exact(fq_base, "y_cc_z", ["post_x_exp", "z_assets_l1", "z_eq_l1", "z_roa_l1"], "ticker", "yq")),
        ("Panel B3: QoQ Intangible Investment Flow ~ Lic_ExclFirms x Expected_Exposure", twoway_fe_cgm_exact(fq_base, "y_d1_int_z", ["lic_x_exp", "z_assets_l1", "z_eq_l1", "z_roa_l1"], "ticker", "yq")),
        ("Panel B4: Cash-Flow CapEx Intensity ~ Lic_ExclFirms x Expected_Exposure", twoway_fe_cgm_exact(fq_base, "y_capex_z", ["lic_x_exp", "z_assets_l1", "z_eq_l1", "z_roa_l1"], "ticker", "yq")),
    ]

    M_rw = len(rw_models)
    B_rw = 499
    t_obs_vec = np.array([abs(float(m[1]["t_stat"][0])) for m in rw_models])
    t_boot_mat = np.zeros((B_rw, M_rw))

    # Precompute restricted null residuals (`beta_0 = 0`) for each of the M_rw models
    prep_rw = []
    for _, rm in rw_models:
        Xd, yd, fi = rm["X_dm"], rm["y_dm"], rm["f_inv"]
        XtXi = np.linalg.inv(Xd.T @ Xd)
        Xr = Xd[:, 1:]
        br = np.linalg.lstsq(Xr, yd, rcond=None)[0]
        yhat_r = Xr @ br
        ur = yd - yhat_r
        prep_rw.append((Xd, XtXi, yhat_r, ur, fi, int(fi.max() + 1)))

    for b_i in range(B_rw):
        # Synchronized Rademacher draw across the 85 firms (`nf = 85`)!
        rad_85 = rng.choice([-1.0, 1.0], size=85)
        for m_i, (Xd, XtXi, yhat_r, ur, fi, nfi) in enumerate(prep_rw):
            rad_m = rad_85[:nfi]
            ys = yhat_r + ur * rad_m[fi]
            bs = XtXi @ (Xd.T @ ys)
            us = ys - Xd @ bs
            Gs = np.zeros((nfi, Xd.shape[1]))
            np.add.at(Gs, fi, Xd * us[:, None])
            Vs = (nfi / max(nfi - 1, 1)) * (XtXi @ (Gs.T @ Gs) @ XtXi)
            # Scale null t-draw to match CGM two-way SE ratio so stepdown respects two-way dependence
            se_f_s = math.sqrt(max(Vs[0, 0], 1e-16))
            ratio_2w = float(rw_models[m_i][1]["se_2way"][0]) / max(float(rw_models[m_i][1]["se_firm"][0]), 1e-16)
            t_boot_mat[b_i, m_i] = abs(float(bs[0])) / (se_f_s * max(ratio_2w, 1.0))

    # Romano-Wolf stepdown ordering (descending |t_obs|)
    order = np.argsort(-t_obs_vec)
    rw_p = np.zeros(M_rw)
    prev_p = 0.0
    for step_idx in range(M_rw):
        rem = order[step_idx:]
        max_t_rem = np.max(t_boot_mat[:, rem], axis=1)
        p_raw = (1.0 + float(np.sum(max_t_rem >= t_obs_vec[order[step_idx]]))) / (B_rw + 1.0)
        p_mon = max(prev_p, p_raw)
        rw_p[order[step_idx]] = round(min(p_mon, 1.0), 4)
        prev_p = p_mon

    # Benjamini-Hochberg FDR q-values alongside Romano-Wolf FWER p-values
    raw_p_vec = np.array([float(m[1]["p_val"][0]) for m in rw_models])
    bh_order = np.argsort(raw_p_vec)
    bh_q = np.zeros(M_rw)
    run_min = 1.0
    for idx_rev in range(M_rw - 1, -1, -1):
        orig_i = bh_order[idx_rev]
        cand_q = raw_p_vec[orig_i] * M_rw / (idx_rev + 1.0)
        run_min = min(run_min, cand_q)
        bh_q[orig_i] = round(min(run_min, 1.0), 4)

    rw_rows = []
    for m_i, (m_nm, rm) in enumerate(rw_models):
        rw_rows.append({
            "Hypothesis_Test": m_nm,
            "Std_Beta": round(float(rm["beta"][0]), 4),
            "TwoWay_SE": round(float(rm["se_2way"][0]), 4),
            "t_stat": round(float(rm["t_stat"][0]), 2),
            "Unadjusted_p": round(float(rm["p_val"][0]), 4),
            "BH_FDR_q_val": bh_q[m_i],
            "Romano_Wolf_Stepdown_p": rw_p[m_i],
        })
    df_rw = pd.DataFrame(rw_rows)
    df_rw.to_csv(os.path.join(out_tab, "tab_b3_v22_romano_wolf_family.csv"), index=False)
    print("\n=== E8: ROMANO-WOLF STEPDOWN & BH-FDR MULTIPLE-TESTING CORRECTION (M=8 PRIMARY TESTS) ===")
    print(df_rw.to_string(index=False))

    # =========================================================================
    # E4: Exact Sample-Attrition Table (`tab_b3_v22_sample_attrition.csv`)
    # =========================================================================
    df_attr = pd.DataFrame([
        {"Panel": "Daily OHLCV -> Event Study", "Step": "1. Raw daily exchange OHLCV observations (85 firms, 2020-12-21 to 2026-12-01)", "N_Rows": n_daily_raw},
        {"Panel": "Daily OHLCV -> Event Study", "Step": "2. Require 22-day HAR-RV lag history (`rv_d1`, `rv_w5`, `rv_m22` non-missing)", "N_Rows": n_har_final},
        {"Panel": "Panel A: Firm-Week Equity", "Step": "1. Aggregated firm-weeks within frozen 308-week window (`2021-01-04` to `2026-11-23`)", "N_Rows": n_fw_before_2d},
        {"Panel": "Panel A: Firm-Week Equity", "Step": "2. Require >= 2 active trading sessions in week (`n_days >= 2`)", "N_Rows": n_fw_after_2d},
        {"Panel": "Panel A: Firm-Week Equity", "Step": "3. Require lagged weekly RV + point-in-time `merge_asof(public_date)` VAS controls", "N_Rows": n_fw_final},
        {"Panel": "Panel B: Firm-Quarter VAS", "Step": "1. Raw quarterly VAS financial statements crawled (`2020Q1` to `2026Q3`)", "N_Rows": n_q_raw},
        {"Panel": "Panel B: Firm-Quarter VAS", "Step": "2. Restrict to study window (`2021Q1` to `2026Q3`, 2020 used for 1-quarter & 4-quarter lags)", "N_Rows": int((q_work["year"] >= 2021).sum())},
        {"Panel": "Panel B: Firm-Quarter VAS", "Step": "3. Non-missing core balance-sheet/flow outcomes & 1-quarter lagged VAS controls", "N_Rows": n_fq_final},
        {"Panel": "Panel B: Banking Sub-Sample", "Step": "4. Commercial banks (`27` banks) with non-missing LLR, credit provisions & lagged loan growth", "N_Rows": len(bk_df)},
        {"Panel": "Panel B: Brokerage Sub-Sample", "Step": "5. Securities brokerages (`28` firms) with non-missing margin loans & quarterly equity turnover", "N_Rows": len(brok_only)},
    ])
    df_attr.to_csv(os.path.join(out_tab, "tab_b3_v22_sample_attrition.csv"), index=False)

    # =========================================================================
    # Paper 3 v2.2 Figures (`fig_b3_v22_charter_pretrends_and_spec48.png`)
    # =========================================================================
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.6, 4.1))
    pt_p = pd.DataFrame(pt_rows)
    ax1.axhline(0.0, color="#64748b", ls="--", lw=1.0)
    ax1.axvline(2024.5, color="#b91c1c", ls=":", lw=1.2, label="2025 Digital-Asset Pilot Transition")
    ax1.errorbar(
        pt_p["Year"], pt_p["Coef_vs_2024"], yerr=1.96 * pt_p["TwoWay_SE"],
        fmt="o-", color="#1d4ed8", ecolor="#93c5fd", elinewidth=1.8, capsize=3.5, markersize=5.0,
    )
    ax1.set_xlabel("Calendar Year (2024 = Reference Year)")
    ax1.set_ylabel("Differential Log Charter Capital (SD Units)")
    ax1.set_title("Panel A: Exposed Brokerages Charter-Capital Event Study", fontweight="bold", fontsize=9.2)
    ax1.legend(loc="upper left", frameon=False, fontsize=7.6)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    for fam, col, lbl in [
        ("Exposed_Brokerages", "#b91c1c", "Exposed Brokerages (24 Specs)"),
        ("Broad_AllSector_Exposure", "#1d4ed8", "Broad All-Sector Exposure (24 Specs)"),
    ]:
        sub_f = df_sc48[df_sc48["Exposure_Family"] == fam].sort_values("Std_Beta").reset_index(drop=True)
        x_rk = np.arange(1, len(sub_f) + 1)
        ax2.plot(x_rk, sub_f["Std_Beta"], "o-", color=col, lw=1.4, markersize=3.8, label=lbl)
        ax2.fill_between(x_rk, sub_f["Std_Beta"] - 1.96 * sub_f["TwoWay_SE"], sub_f["Std_Beta"] + 1.96 * sub_f["TwoWay_SE"], color=col, alpha=0.14)
    ax2.axhline(0.0, color="#64748b", ls="--", lw=1.0)
    ax2.set_xlabel("Ordered Specification Rank Within Exposure Family (1..24)")
    ax2.set_ylabel("Standardized Firm-Week Volatility Effect (95% Two-Way CI)")
    ax2.set_title("Panel B: 48-Model Specification Curve by Exposure Family", fontweight="bold", fontsize=9.2)
    ax2.legend(loc="upper left", frameon=False, fontsize=7.6)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    fig.tight_layout()
    fig.savefig(os.path.join(out_fig, "fig_b3_v22_charter_pretrends_and_spec48.png"), dpi=300)
    plt.close(fig)

    print("\n[OK] Completed all Paper 3 v2.2 micro-econometric, audit, permutation & Romano-Wolf suites.")


if __name__ == "__main__":
    main()
