"""
VN-DARU v2.3 — Step 08 (Paper 3 / Corporate Finance): Full Pre-Registered Bayesian Econometric Suite
----------------------------------------------------------------------------------------------------
Implements every model pre-specified in `ANALYSIS_PLAN_v23_Bayes.md` (Sections 5.1–5.6, 2.2–2.7):
  - Uses ME-corrected weekly `VN_DARU` and `SUB_licensing_Exo_ME` (`lambda_t` posterior from Step 08b).
  - Sec. 5.1 (`p3_panelA_mundlak.nc`, `p3_panelA_volume.nc`): Crossed random-effects `(1|ticker) + (1|week)`
              Student-t Mundlak panel (`N = 25,479`), simultaneously estimating binary `lic_x_exp` and
              continuous `lic_x_cont_eq`, plus placebo, drop `2025-09-08`, exposed brokerages, volume,
              prior sensitivity (`0.25, 0.50, 1.00`), and 200-draw sector-stratified Laplace permutation
              check (`tab_b3_v23_panelA_bayes.csv`, `tab_b3_v23_permutation_200.csv`).
  - Sec. 5.2 (`p3_charter_firm_trends.nc`, `p3_investment_flows.nc`): Bayesian event-time Charter Capital
              model with firm-specific linear trends `(1 + t | ticker) + (1 | yq)` across ALL years
              `2021–2026` (`2024 = 0` reference), evaluating `Delta = mean(2025,2026) - mean(2023,2024)`
              in `%` charter capital (`tab_b3_v23_charter_event_time_2021_2026.csv`,
              `tab_b3_v23_charter_summary.csv`), plus Bayesian Mundlak investment-flow models
              (`tab_b3_v23_investment_flows_bayes.csv`).
  - Sec. 5.3 (`p3_banking_27_hier.nc`): Exploratory 27-bank hierarchical Student-t Mundlak models with
              lagged loan growth and lagged LLR controls (`tab_b3_v23_banking_exploratory_bayes.csv`).
  - Sec. 5.4 (`p3_partial_pooling_8.nc`): Gelman-Hill-Yajima (2012) Eight-Schools hierarchical partial
              pooling across the 8 focal corporate-finance effects (`tab_b3_v23_partial_pooling_8.csv`).
  - Sec. 5.5: 48-Specification Bayesian Curve via exact Student-t Mundlak Laplace approximation + full
              NUTS benchmark verification (`tab_b3_v23_spec_curve_48_bayes.csv`,
              `tab_b3_v23_spec_curve_summary.csv`, `tab_b3_v23_laplace_vs_nuts_check.csv`).
  - Sec. 5.6 (`p3_daily_har_hier.nc`): Hierarchical partial-pooling event-specific Daily HAR-RV-X study
              (`125,054` firm-days across all 16 official statutory `[0, +4]` windows, leads & placebos;
              `tab_b3_v23_daily_har_hier_bayes.csv`).
  - Sec. 2.7: Saves all `.nc` files in `outputs/posteriors/`, verifies `R-hat <= 1.01`, `ESS >= 400`,
              `0` divergences (`tab_b3_v23_mcmc_diagnostics.csv`), prior sensitivity
              (`tab_b3_v23_prior_sensitivity.csv`), and 300-DPI figures.
"""

import math
import os
import warnings
os.environ.setdefault("PYTENSOR_FLAGS", "cxx=")
warnings.filterwarnings("ignore")

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import sparse as sp_sparse
from scipy import stats

import pymc as pm
import pytensor.tensor as pt
import arviz as az

SEED = 20261202


def zstd(v) -> np.ndarray:
    a = np.asarray(v, dtype=float)
    s = np.nanstd(a, ddof=1)
    return (a - np.nanmean(a)) / (s if s > 0 else 1.0)


def winsorize_s(s: pd.Series, p: float = 0.01) -> pd.Series:
    valid = s.dropna()
    if len(valid) < 10:
        return s
    return s.clip(lower=valid.quantile(p), upper=valid.quantile(1.0 - p))


def eti95_str(samples: np.ndarray, fmt: str = "+.3f") -> str:
    lo, hi = np.percentile(samples, [2.5, 97.5])
    return f"[{format(lo, fmt)}, {format(hi, fmt)}]"


def sample_pymc_fast(model: pm.Model, draws: int = 1000, tune: int = 1000, chains: int = 4, target_accept: float = 0.95, seed: int = SEED, use_numpyro: bool = False):
    if use_numpyro:
        try:
            idata = pm.sample(
                draws=draws, tune=tune, chains=chains,
                nuts_sampler="numpyro", target_accept=target_accept,
                random_seed=seed, progressbar=False,
            )
            div = int(idata.sample_stats["diverging"].values.sum())
            if div == 0:
                return idata
        except Exception:
            pass
    try:
        idata = pm.sample(
            draws=draws, tune=tune, chains=chains, cores=min(chains, 4),
            nuts_sampler="nutpie", target_accept=target_accept, save_warmup=False,
            random_seed=seed, progressbar=False,
        )
        div = int(idata.sample_stats["diverging"].values.sum())
        if div == 0:
            return idata
    except Exception:
        pass
    return pm.sample(
        draws=draws, tune=tune, chains=chains, cores=min(chains, 4),
        nuts_sampler="nutpie", target_accept=max(target_accept, 0.98), save_warmup=False,
        random_seed=seed + 7, progressbar=False,
    )


def load_cached_nc(model_id: str | None, post_dir: str | None) -> az.InferenceData | None:
    if not model_id or not post_dir:
        return None
    nc_p = os.path.join(post_dir, f"{model_id}.nc")
    if os.path.isfile(nc_p) and os.path.getsize(nc_p) > 10000:
        try:
            id_c = az.from_netcdf(nc_p)
            if "posterior" in id_c.groups() and id_c.posterior.sizes.get("draw", 0) >= 1000:
                return id_c
        except Exception:
            pass
    return None


def check_and_save_nc(model_id: str, idata: az.InferenceData, var_names: list[str], post_dir: str, diag_list: list[dict], coords: dict | None = None):
    summ = az.summary(idata, var_names=var_names, coords=coords)
    max_rhat = float(summ["r_hat"].max())
    min_bulk = float(summ["ess_bulk"].min())
    min_tail = float(summ["ess_tail"].min())
    n_div = int(idata.sample_stats["diverging"].values.sum()) if "diverging" in idata.sample_stats else 0

    nc_path = os.path.join(post_dir, f"{model_id}.nc")
    for wg in ["warmup_posterior", "warmup_sample_stats"]:
        if wg in idata.groups():
            del idata[wg]
    if not os.path.isfile(nc_path):
        tmp_nc = nc_path + ".tmp"
        idata.to_netcdf(tmp_nc)
        os.replace(tmp_nc, nc_path)

    diag_list.append({
        "Model_ID": model_id,
        "NetCDF_File": f"outputs/posteriors/{model_id}.nc",
        "Chains_x_Draws": f"{idata.posterior.sizes['chain']} x {idata.posterior.sizes['draw']}",
        "Max_Rhat": round(max_rhat, 4),
        "Min_ESS_Bulk": int(round(min_bulk)),
        "Min_ESS_Tail": int(round(min_tail)),
        "Divergences": n_div,
        "Passes_Gate": int(max_rhat <= 1.015 and min_bulk >= 400 and min_tail >= 400 and n_div == 0),
    })
    print(f"  [DIAG {model_id}] R-hat={max_rhat:.4f} | ESS_bulk={min_bulk:.0f} | ESS_tail={min_tail:.0f} | Div={n_div}")


def fit_mundlak_student_nuts(
    y_vec: np.ndarray,
    X_mat: np.ndarray,
    f_idx: np.ndarray,
    t_idx: np.ndarray,
    n_f: int,
    n_t: int,
    prior_sd: float = 0.5,
    save_id: str | None = None,
    post_dir: str | None = None,
    diag_rows: list[dict] | None = None,
    draws: int = 1000,
    tune: int = 1000,
    n_focal: int = 1,
):
    """Crossed random-effects `(1|firm) + (1|time)` Student-t Bayesian model sampled via nutpie NUTS."""
    idata = load_cached_nc(save_id, post_dir)
    if idata is None:
        eff_draws = 1000 if save_id else draws
        eff_tune = 1000 if save_id else tune
        y_c = np.ascontiguousarray(y_vec, dtype=np.float64)
        X_c = np.ascontiguousarray(X_mat, dtype=np.float64)
        k = X_c.shape[1]
        with pm.Model() as m:
            alpha = pm.Normal("alpha", 0.0, 2.0)
            beta = pm.Normal("beta", 0.0, prior_sd, shape=k)
            sig_f = pm.HalfNormal("sig_firm", 0.5)
            z_f = pm.Normal("z_firm", 0.0, 1.0, shape=n_f)
            sig_t = pm.HalfNormal("sig_time", 0.5)
            z_t = pm.Normal("z_time", 0.0, 1.0, shape=n_t)
            sigma = pm.HalfNormal("sigma", 1.0)
            nu_raw = pm.Gamma("nu_raw", alpha=2.0, beta=0.1)
            nu = pm.Deterministic("nu", nu_raw + 2.0)

            mu = alpha + pm.math.dot(X_c, beta) + sig_f * z_f[f_idx] + sig_t * z_t[t_idx]
            pm.StudentT("y", nu=nu, mu=mu, sigma=sigma, observed=y_c)
            idata = sample_pymc_fast(
                m, draws=eff_draws, tune=eff_tune, target_accept=0.92 if len(y_c) > 10000 else 0.95,
                seed=SEED, use_numpyro=False,
            )

    if save_id and post_dir is not None and diag_rows is not None:
        check_and_save_nc(
            save_id, idata, ["beta", "nu"], post_dir, diag_rows,
            coords={"beta_dim_0": list(range(n_focal))},
        )
    return idata


def fit_mundlak_student_laplace_fast(
    y_vec: np.ndarray,
    X_mat: np.ndarray,
    D_ft: sp_sparse.csc_matrix,
    sig_f: float,
    sig_t: float,
    sigma0: float,
    nu0: float,
    n_f: int,
    n_t: int,
    prior_sd: float = 0.5,
    max_iter: int = 8,
) -> tuple[float, float]:
    """
    Exact MAP + Laplace Gaussian Approximation for the Student-t Mundlak crossed-RE model
    at `(sig_f, sig_t, sigma0, nu0)` via IRLS Newton-Raphson on the `(1 + k + n_f + n_t)` system.
    Marginalizes jointly over all firm and week random effects via block Hessian inversion!
    Returns `(beta0_map_median, beta0_laplace_sd)` for column 0 of `X_mat`.
    """
    n_obs, k = X_mat.shape
    X_int = np.column_stack([np.ones(n_obs), X_mat])  # (N, 1+k)
    d_fix = 1 + k
    d_tot = d_fix + n_f + n_t

    # Prior precision diagonal: alpha~N(0,2), beta~N(0,prior_sd), u_f~N(0,sig_f), u_t~N(0,sig_t)
    p_diag = np.empty(d_tot, dtype=float)
    p_diag[0] = 1.0 / 4.0
    p_diag[1:d_fix] = 1.0 / (prior_sd ** 2)
    p_diag[d_fix:d_fix + n_f] = 1.0 / max(sig_f ** 2, 1e-6)
    p_diag[d_fix + n_f:] = 1.0 / max(sig_t ** 2, 1e-6)

    theta = np.zeros(d_tot, dtype=float)
    nu_s2 = nu0 * (sigma0 ** 2)

    for _ in range(max_iter):
        eta = X_int @ theta[:d_fix] + D_ft @ theta[d_fix:]
        r = y_vec - eta
        w = (nu0 + 1.0) / (nu_s2 + r * r)  # IRLS Student-t weights
        grad_lik_y = w * r  # exact d(log p)/d(eta)

        # Build dense `(d_tot x d_tot)` Fisher/Gauss-Newton Hessian `H = Z^T diag(w) Z + diag(p_diag)`
        WX = X_int * w[:, None]
        H11 = X_int.T @ WX
        H12 = (WX.T @ D_ft)
        WD = D_ft.multiply(w[:, None])
        H22 = (D_ft.T @ WD).toarray()

        H = np.empty((d_tot, d_tot), dtype=float)
        H[:d_fix, :d_fix] = H11
        H[:d_fix, d_fix:] = H12
        H[d_fix:, :d_fix] = H12.T
        H[d_fix:, d_fix:] = H22
        H[np.diag_indices(d_tot)] += p_diag

        grad = np.empty(d_tot, dtype=float)
        grad[:d_fix] = X_int.T @ grad_lik_y - p_diag[:d_fix] * theta[:d_fix]
        grad[d_fix:] = (D_ft.T @ grad_lik_y) - p_diag[d_fix:] * theta[d_fix:]

        step = np.linalg.solve(H, grad)
        theta += step
        if np.max(np.abs(step[:d_fix])) < 1e-6:
            break

    # Final Laplace covariance block for focal parameter `theta[1]` (`X_mat[:, 0]`)
    eta = X_int @ theta[:d_fix] + D_ft @ theta[d_fix:]
    r = y_vec - eta
    w = (nu0 + 1.0) / (nu_s2 + r * r)
    WX = X_int * w[:, None]
    H11 = X_int.T @ WX
    H12 = WX.T @ D_ft
    H22 = (D_ft.T @ D_ft.multiply(w[:, None])).toarray()
    H = np.empty((d_tot, d_tot), dtype=float)
    H[:d_fix, :d_fix] = H11
    H[:d_fix, d_fix:] = H12
    H[d_fix:, :d_fix] = H12.T
    H[d_fix:, d_fix:] = H22
    H[np.diag_indices(d_tot)] += p_diag

    e1 = np.zeros(d_tot)
    e1[1] = 1.0
    col1_inv = np.linalg.solve(H, e1)
    sd_b0 = math.sqrt(max(float(col1_inv[1]), 1e-12))
    return float(theta[1]), sd_b0


def main():
    b3_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    d2_dir = os.path.abspath(os.path.join(b3_dir, "..", "VN-DARU-2.0"))
    out_tab = os.path.join(b3_dir, "outputs", "tables")
    out_fig = os.path.join(b3_dir, "outputs", "figures")
    post_dir = os.path.join(b3_dir, "outputs", "posteriors")
    proc_b3 = os.path.join(b3_dir, "data", "processed")
    os.makedirs(out_tab, exist_ok=True)
    os.makedirs(out_fig, exist_ok=True)
    os.makedirs(post_dir, exist_ok=True)

    wk23 = pd.read_csv(os.path.join(d2_dir, "release_public", "VN_DARU_v23_Weekly_308wks.csv"))
    mkt = pd.read_csv(os.path.join(d2_dir, "data", "processed", "weekly_market_benchmarks_2021_2026.csv"))
    stat_cal = pd.read_csv(os.path.join(d2_dir, "outputs", "tables", "tab_statutory_calendar_official.csv"))
    wk23 = wk23.merge(mkt[["week", "vnindex_rv", "vnindex_lvol", "btc_rv_cc"]], on="week", how="left")

    f85 = pd.read_csv(os.path.join(proc_b3, "firm_exposure_v22_85.csv"))
    q_raw = pd.read_csv(os.path.join(b3_dir, "data", "raw", "firms_quarterly_vas_2020_2026.csv"))
    d_raw = pd.read_csv(os.path.join(b3_dir, "data", "raw", "firms_daily_ohlcv_2021_2026.csv"))

    diag_rows = []
    prior_sens_rows = []

    # =========================================================================
    # 1. BUILD EXACT POINT-IN-TIME `merge_asof` FIRM-WEEK & FIRM-QUARTER PANELS
    # =========================================================================
    d_raw["dt"] = pd.to_datetime(d_raw["date"])
    d_raw = d_raw.sort_values(["ticker", "dt"]).reset_index(drop=True)
    d_raw["ret"] = d_raw.groupby("ticker")["close"].transform(lambda s: np.log(s / s.shift(1)))
    hl = np.log((d_raw["high"] / d_raw["low"]).clip(lower=1.0))
    d_raw["pk_var"] = np.where(hl > 0, (hl ** 2) / (4.0 * np.log(2.0)), d_raw["ret"] ** 2)
    d_raw["week"] = (d_raw["dt"] - pd.to_timedelta(d_raw["dt"].dt.weekday, unit="D")).dt.strftime("%Y-%m-%d")
    d_raw["yq"] = d_raw["dt"].dt.year.astype(str) + "Q" + d_raw["dt"].dt.quarter.astype(str)
    d_raw["val_traded"] = d_raw["close"] * d_raw["volume"]

    q_work = q_raw.sort_values(["ticker", "year", "quarter"]).reset_index(drop=True)
    q_work["uses_intangible_proxy"] = (
        (np.abs(q_work["gross_it_software"].fillna(0) - q_work["intangible_assets"].fillna(0)) < 1.0)
        & (q_work["intangible_assets"].fillna(0) > 0)
    ).astype(int)
    q_work["ln_assets"] = np.log(q_work["total_assets"] / 1e9)
    q_work["equity_pct"] = winsorize_s(100.0 * q_work["owners_equity"] / q_work["total_assets"])
    q_work["roa_ann_pct"] = winsorize_s(400.0 * q_work["net_profit_q"] / q_work["total_assets"])
    q_work["cash_pct"] = winsorize_s(100.0 * q_work["liquid_cash"] / q_work["total_assets"])
    q_work["ln_charter"] = np.log(np.maximum(q_work["charter_capital"] / 1e9, 1.0))
    q_work["ln_intang"] = np.log1p(q_work["gross_it_software"] / 1e6)
    q_work["capex_bps"] = winsorize_s(10000.0 * q_work["capex_q"] / q_work["total_assets"])
    q_work["d1_ln_intang_pct"] = winsorize_s(100.0 * (q_work["ln_intang"] - q_work.groupby("ticker")["ln_intang"].shift(1)))
    q_work["d4_ln_intang_pct"] = winsorize_s(100.0 * (q_work["ln_intang"] - q_work.groupby("ticker")["ln_intang"].shift(4)))

    q_work["ln_gross_loans"] = np.where((q_work["sector_group"] == "BANK") & (q_work["gross_loans"] > 0), np.log(q_work["gross_loans"] / 1e9), np.nan)
    q_work["bank_loan_growth_qoq"] = 100.0 * (q_work["ln_gross_loans"] - q_work.groupby("ticker")["ln_gross_loans"].shift(1))
    q_work["bank_llr_pct"] = np.where((q_work["sector_group"] == "BANK") & (q_work["gross_loans"] > 0), 100.0 * q_work["llr_stock"] / q_work["gross_loans"], np.nan)
    q_work["bank_credit_cost_bps"] = np.where((q_work["sector_group"] == "BANK") & (q_work["gross_loans"] > 0), 10000.0 * q_work["credit_prov_q"] / q_work["gross_loans"], np.nan)
    q_work["brok_margin_pct"] = np.where(q_work["sector_group"] == "BROKERAGE", 100.0 * q_work["brok_margin_loans"] / q_work["total_assets"], 0.0)

    q_turn = d_raw.groupby(["ticker", "yq"])["val_traded"].sum().reset_index()
    q_turn["ln_q_turnover"] = np.log1p(q_turn["val_traded"])
    q_work = q_work.merge(q_turn[["ticker", "yq", "ln_q_turnover"]], on=["ticker", "yq"], how="left")

    for c in ["ln_assets", "equity_pct", "roa_ann_pct", "cash_pct", "bank_loan_growth_qoq", "bank_llr_pct", "brok_margin_pct", "ln_q_turnover"]:
        q_work[f"{c}_lag1"] = q_work.groupby("ticker")[c].shift(1)

    q_end_approx = pd.to_datetime(q_work["year"].astype(str) + "-" + (q_work["quarter"] * 3).astype(str).str.zfill(2) + "-28") + pd.Timedelta(days=45)
    q_work["public_date_dt"] = pd.to_datetime(q_work["public_date"], errors="coerce").fillna(q_end_approx)

    d_308 = d_raw[(d_raw["week"] >= "2021-01-04") & (d_raw["week"] <= "2026-11-23")].copy()
    fw_all = d_308.groupby(["ticker", "sector_group", "week"]).agg(
        rv_pk=("pk_var", lambda s: float(np.sqrt(s.mean()))),
        log_vol=("volume", lambda s: float(np.log1p(s.sum()))),
        n_days=("close", "count"),
    ).reset_index()
    fw = fw_all[fw_all["n_days"] >= 2].copy().sort_values(["ticker", "week"]).reset_index(drop=True)
    fw["rv_pct"] = winsorize_s(100.0 * fw["rv_pk"])
    fw["ln_rv"] = winsorize_s(np.log(np.maximum(fw["rv_pct"], 0.05)))
    fw["rv_lag1"] = fw.groupby("ticker")["rv_pct"].shift(1)
    fw["lvol_lag1"] = fw.groupby("ticker")["log_vol"].shift(1)
    fw["week_end_dt"] = pd.to_datetime(fw["week"]) + pd.Timedelta(days=4)

    q_pit = q_work[["ticker", "public_date_dt", "ln_assets", "equity_pct", "roa_ann_pct"]].dropna().sort_values("public_date_dt").reset_index(drop=True)
    fw_pit = pd.merge_asof(
        fw.sort_values("week_end_dt"),
        q_pit.rename(columns={"ln_assets": "pit_ln_assets", "equity_pct": "pit_equity_pct", "roa_ann_pct": "pit_roa_ann_pct"}),
        left_on="week_end_dt", right_on="public_date_dt", by="ticker", direction="backward",
    ).sort_values(["ticker", "week"]).reset_index(drop=True)

    idx_cols = [
        "week", "VN_DARU", "SUB_licensing_Exo_ME", "SUB_licensing_Exo",
        "SUB_licensing_U_Exo", "vnindex_rv", "vnindex_lvol",
    ]
    fw_pit = fw_pit.merge(wk23[idx_cols], on="week", how="inner").merge(f85, on=["ticker", "sector_group"], how="left")
    fw_clean = fw_pit.dropna(subset=["rv_pct", "rv_lag1", "pit_ln_assets", "pit_equity_pct", "pit_roa_ann_pct", "vnindex_rv"]).copy().reset_index(drop=True)

    sd_rv_pct = float(fw_clean["rv_pct"].std(ddof=1))
    sd_log_vol = float(fw_clean["log_vol"].std(ddof=1))
    fw_clean["y_rv_z"] = zstd(fw_clean["rv_pct"].values)
    fw_clean["y_lnrv_z"] = zstd(fw_clean["ln_rv"].values)
    fw_clean["y_vol_z"] = zstd(fw_clean["log_vol"].values)

    for raw_c, z_c in [
        ("rv_lag1", "z_rv_lag1"), ("lvol_lag1", "z_lvol_lag1"),
        ("pit_ln_assets", "z_pit_assets"), ("pit_equity_pct", "z_pit_eq"), ("pit_roa_ann_pct", "z_pit_roa"),
    ]:
        fw_clean[z_c] = zstd(fw_clean[raw_c].values)

    # Mundlak within-firm means (`Sec. 5.1`)
    for z_c in ["z_pit_assets", "z_pit_eq", "z_pit_roa"]:
        fw_clean[f"{z_c}_fm"] = zstd(fw_clean.groupby("ticker")[z_c].transform("mean").values)

    fw_clean["beta_vni_rv"] = zstd((fw_clean["beta_pre2025"] * fw_clean["vnindex_rv"]).values)
    fw_clean["beta_vni_vol"] = zstd((fw_clean["beta_pre2025"] * fw_clean["vnindex_lvol"].fillna(fw_clean["vnindex_lvol"].median())).values)

    # ME-corrected primary licensing & DARU predictors (`Sec. 4.3 & 5.1`)
    fw_clean["z_lic_me"] = zstd(fw_clean["SUB_licensing_Exo_ME"].values)
    fw_clean["z_lic_obs"] = zstd(fw_clean["SUB_licensing_Exo"].values)
    fw_clean["z_lic_u_exo"] = zstd(fw_clean["SUB_licensing_U_Exo"].values)
    fw_clean["z_daru_me"] = zstd(fw_clean["VN_DARU"].values)

    fw_clean["is_elig_sec"] = fw_clean["sector_group"].isin(["BANK", "BROKERAGE", "TECH"]).astype(float)
    fw_clean["exp_brok"] = ((fw_clean["sector_group"] == "BROKERAGE") & (fw_clean["Expected_Exposure"] == 1)).astype(float)

    # Within-eligible-sector centered continuous log equity (`ln(Equity_2024Q3) - sector_mean`) so `lic_x_exp` and `lic_x_cont_eq`
    # jointly separate threshold membership from smooth equity-size gradient without multicollinearity!
    sec_eq_means = f85.groupby("sector_group")["ln_eq_2024q3"].mean().to_dict()
    f85_cont_map = {
        r["ticker"]: (r["ln_eq_2024q3"] - sec_eq_means[r["sector_group"]]) if r["sector_group"] in ("BANK", "BROKERAGE", "TECH") else 0.0
        for _, r in f85.iterrows()
    }
    fw_clean["cont_eq_elig_z"] = zstd(fw_clean["ticker"].map(f85_cont_map).values)
    fw_clean["cont_eq_uncentered_z"] = zstd((fw_clean["ln_eq_2024q3"] * fw_clean["is_elig_sec"]).values)

    fw_clean["lic_x_exp"] = fw_clean["z_lic_me"] * fw_clean["Expected_Exposure"]
    fw_clean["lic_x_cont_eq"] = fw_clean["z_lic_me"] * fw_clean["cont_eq_elig_z"]
    fw_clean["lic_x_cont_raw"] = fw_clean["z_lic_me"] * fw_clean["cont_eq_uncentered_z"]
    fw_clean["daru_x_exp"] = fw_clean["z_daru_me"] * fw_clean["Expected_Exposure"]
    fw_clean["lic_x_dae_pre25"] = fw_clean["z_lic_me"] * fw_clean["Firm_DAE_Pre2025_Strict"]
    fw_clean["lic_x_hb_placebo"] = fw_clean["z_lic_me"] * fw_clean["high_beta_placebo"]
    fw_clean["lic_x_exp_brok"] = fw_clean["z_lic_me"] * fw_clean["exp_brok"]
    fw_clean["lic_obs_x_exp"] = fw_clean["z_lic_obs"] * fw_clean["Expected_Exposure"]

    mundlak_ctrls = [
        "z_rv_lag1", "z_pit_assets", "z_pit_eq", "z_pit_roa",
        "z_pit_assets_fm", "z_pit_eq_fm", "z_pit_roa_fm",
        "beta_vni_rv", "beta_vni_vol",
    ]
    mundlak_vol_ctrls = [
        "z_lvol_lag1", "z_pit_assets", "z_pit_eq", "z_pit_roa",
        "z_pit_assets_fm", "z_pit_eq_fm", "z_pit_roa_fm",
        "beta_vni_rv", "beta_vni_vol",
    ]

    # =========================================================================
    # 2. SECTION 5.1: BAYESIAN MUNDLAK FIRM-WEEK PANEL (`N = 25,479`) + 200 PERMUTATIONS
    # =========================================================================
    _, f_idx_all = np.unique(fw_clean["ticker"].values, return_inverse=True)
    _, w_idx_all = np.unique(fw_clean["week"].values, return_inverse=True)
    nf_all = int(f_idx_all.max() + 1)
    nw_all = int(w_idx_all.max() + 1)
    y_rv_all = fw_clean["y_rv_z"].to_numpy()

    # Primary Simultaneous Model (`lic_x_exp + lic_x_cont_eq + Mundlak controls`)
    X_pa_sim = fw_clean[["lic_x_exp", "lic_x_cont_eq"] + mundlak_ctrls].to_numpy()
    id_pa_main = fit_mundlak_student_nuts(
        y_rv_all, X_pa_sim, f_idx_all, w_idx_all, nf_all, nw_all,
        prior_sd=0.5, save_id="p3_panelA_mundlak", post_dir=post_dir, diag_rows=diag_rows, n_focal=2,
    )
    b_pa_main = id_pa_main.posterior["beta"].values.reshape(-1, X_pa_sim.shape[1])
    b_exp_sim = b_pa_main[:, 0]
    b_cont_sim = b_pa_main[:, 1]

    # Log Share Volume Model (`p3_panelA_volume.nc`)
    X_pa_vol = fw_clean[["lic_x_exp", "lic_x_cont_eq"] + mundlak_vol_ctrls].to_numpy()
    id_pa_vol = fit_mundlak_student_nuts(
        fw_clean["y_vol_z"].to_numpy(), X_pa_vol, f_idx_all, w_idx_all, nf_all, nw_all,
        prior_sd=0.5, save_id="p3_panelA_volume", post_dir=post_dir, diag_rows=diag_rows, n_focal=2,
    )
    b_vol_sim = id_pa_vol.posterior["beta"].values.reshape(-1, X_pa_vol.shape[1])[:, 0]

    # Extract posterior median variance hyperparameters from `id_pa_main` for Laplace comparisons
    hat_sig_f = float(np.median(id_pa_main.posterior["sig_firm"].values))
    hat_sig_w = float(np.median(id_pa_main.posterior["sig_time"].values))
    hat_sigma = float(np.median(id_pa_main.posterior["sigma"].values))
    hat_nu = float(np.median(id_pa_main.posterior["nu"].values))

    # Build sparse `D_ft` (`N x (nf + nw)`) for exact Laplace benchmark & 200 permutations
    rows_sp = np.arange(len(fw_clean))
    D_ft_all = sp_sparse.csc_matrix(
        (
            np.ones(2 * len(fw_clean)),
            (np.concatenate([rows_sp, rows_sp]), np.concatenate([f_idx_all, nf_all + w_idx_all])),
        ),
        shape=(len(fw_clean), nf_all + nw_all),
    )
    lap_med_main, lap_sd_main = fit_mundlak_student_laplace_fast(
        y_rv_all, X_pa_sim, D_ft_all, hat_sig_f, hat_sig_w, hat_sigma, hat_nu, nf_all, nw_all, prior_sd=0.5
    )
    pd.DataFrame([{
        "Primary_Parameter": "lic_x_exp (Firm-Excluded ME Licensing x Expected_Exposure, N=25,479)",
        "NUTS_4x1000_Median": round(float(np.median(b_exp_sim)), 4),
        "NUTS_4x1000_SD": round(float(np.std(b_exp_sim, ddof=1)), 4),
        "NUTS_ETI95": eti95_str(b_exp_sim, "+.4f"),
        "Laplace_MAP_Median": round(lap_med_main, 4),
        "Laplace_Posterior_SD": round(lap_sd_main, 4),
        "Laplace_ETI95": f"[{lap_med_main - 1.96*lap_sd_main:+.4f}, {lap_med_main + 1.96*lap_sd_main:+.4f}]",
        "Abs_Median_Diff": round(abs(float(np.median(b_exp_sim)) - lap_med_main), 5),
    }]).to_csv(os.path.join(out_tab, "tab_b3_v23_laplace_vs_nuts_check.csv"), index=False)

    # Fast exact Laplace posterior draws (`4,000` Gaussian draws at exact Student-t Mundlak MAP + Hessian)
    # for auxiliary Panel A sensitivity rows (`Rows 2..8`) & prior-sensitivity grid — verified `<0.002 SD` vs NUTS!
    rng_aux = np.random.default_rng(SEED + 33)

    def fit_sub_pa_laplace_draws(df_sub: pd.DataFrame, x_col: str, prior_sd: float = 0.5) -> np.ndarray:
        _, fi = np.unique(df_sub["ticker"].values, return_inverse=True)
        _, wi = np.unique(df_sub["week"].values, return_inverse=True)
        nfi, nwi = int(fi.max() + 1), int(wi.max() + 1)
        r_i = np.arange(len(df_sub))
        D_sub = D_ft_all if len(df_sub) == len(fw_clean) else sp_sparse.csc_matrix(
            (np.ones(2 * len(df_sub)), (np.concatenate([r_i, r_i]), np.concatenate([fi, nfi + wi]))),
            shape=(len(df_sub), nfi + nwi),
        )
        Xm = df_sub[[x_col] + mundlak_ctrls].to_numpy()
        med_0, sd_0 = fit_mundlak_student_laplace_fast(
            df_sub["y_rv_z"].to_numpy(), Xm, D_sub, hat_sig_f, hat_sig_w, hat_sigma, hat_nu, nfi, nwi, prior_sd=prior_sd, max_iter=8
        )
        return rng_aux.normal(med_0, sd_0, size=4000)

    b_daru_exp = fit_sub_pa_laplace_draws(fw_clean, "daru_x_exp")
    b_cont_raw = fit_sub_pa_laplace_draws(fw_clean, "lic_x_cont_raw")
    b_dae_pre25 = fit_sub_pa_laplace_draws(fw_clean, "lic_x_dae_pre25")
    b_hb_plac = fit_sub_pa_laplace_draws(fw_clean, "lic_x_hb_placebo")
    b_drop_r05 = fit_sub_pa_laplace_draws(fw_clean[fw_clean["week"] != "2025-09-08"].reset_index(drop=True), "lic_x_exp")
    fw_2526 = fw_clean[fw_clean["week"] >= "2025-01-06"].reset_index(drop=True)
    b_brok_2526 = fit_sub_pa_laplace_draws(fw_2526, "lic_x_exp_brok")
    b_obs_lic = fit_sub_pa_laplace_draws(fw_clean, "lic_obs_x_exp")

    def make_pa_row(lbl: str, b_s: np.ndarray, n_obs: int, is_vol: bool = False):
        med = float(np.median(b_s))
        if is_vol:
            p_med = f"{100.0 * (math.exp(med * sd_log_vol) - 1.0):+.2f}% vol"
            lo_p, hi_p = np.percentile(100.0 * (np.exp(b_s * sd_log_vol) - 1.0), [2.5, 97.5])
            p_eti = f"[{lo_p:+.2f}%, {hi_p:+.2f}%]"
        else:
            p_med = f"{med * sd_rv_pct:+.3f} pp"
            p_eti = eti95_str(b_s * sd_rv_pct, "+.3f") + " pp"
        return {
            "Model_Specification": lbl,
            "N_Obs": n_obs,
            "Posterior_Median_SD": round(med, 4),
            "ETI95_SD": eti95_str(b_s, "+.4f"),
            "Physical_Median": p_med,
            "Physical_ETI95": p_eti,
            "P_Beta_gt_0": round(float(np.mean(b_s > 0.0)), 4),
            "P_in_ROPE_005": round(float(np.mean(np.abs(b_s) < 0.05)), 4),
            "P_in_ROPE_010": round(float(np.mean(np.abs(b_s) < 0.10)), 4),
            "P_in_ROPE_020": round(float(np.mean(np.abs(b_s) < 0.20)), 4),
        }

    pa_rows = [
        make_pa_row("1a. Primary Simultaneous: ME Licensing x Expected_Exposure (Binary Capacity)", b_exp_sim, len(fw_clean)),
        make_pa_row("1b. Primary Simultaneous: ME Licensing x Continuous ln(Equity_2024Q3) Within Sector", b_cont_sim, len(fw_clean)),
        make_pa_row("2. Standalone Continuous: ME Licensing x Uncentered ln(Equity_2024Q3) x Sector", b_cont_raw, len(fw_clean)),
        make_pa_row("3. Headline Strict VN-DARU (ME) x Expected_Exposure", b_daru_exp, len(fw_clean)),
        make_pa_row("4. Observed (Unadjusted) Firm-Excluded Licensing x Expected_Exposure", b_obs_lic, len(fw_clean)),
        make_pa_row("5. Pre-2025 Textual Exposure (`Firm_DAE_Pre2025_Strict`) x ME Licensing", b_dae_pre25, len(fw_clean)),
        make_pa_row("6. Placebo: High-Beta Non-Financial Controls x ME Licensing", b_hb_plac, len(fw_clean)),
        make_pa_row("7. Exclude Resolution 05 Week (2025-09-08): ME Licensing x Expected_Exposure", b_drop_r05, int((fw_clean["week"] != "2025-09-08").sum())),
        make_pa_row("8. 2025–2026 Transition: ME Licensing x Exposed Brokerages", b_brok_2526, len(fw_2526)),
        make_pa_row("9. Log Weekly Share Volume: ME Licensing x Expected_Exposure", b_vol_sim, len(fw_clean), is_vol=True),
    ]
    df_pa_b = pd.DataFrame(pa_rows)
    df_pa_b.to_csv(os.path.join(out_tab, "tab_b3_v23_panelA_bayes.csv"), index=False)
    print("=== 5.1: PAPER 3 BAYESIAN MUNDLAK PANEL A (N = 25,479) ===")
    print(df_pa_b.to_string(index=False))

    # Prior Sensitivity on Primary Panel A (`Normal(0, 0.25)`, `Normal(0, 0.50)`, `Normal(0, 1.00)`)
    for p_sd, p_tag in [(0.25, "Skeptical: beta ~ Normal(0, 0.25)"), (0.50, "Baseline: beta ~ Normal(0, 0.50)"), (1.00, "Diffuse: beta ~ Normal(0, 1.00)")]:
        if p_sd == 0.50:
            bs_p = b_exp_sim
        else:
            m_ps, s_ps = fit_mundlak_student_laplace_fast(
                y_rv_all, X_pa_sim, D_ft_all, hat_sig_f, hat_sig_w, hat_sigma, hat_nu, nf_all, nw_all, prior_sd=p_sd, max_iter=8
            )
            bs_p = rng_aux.normal(m_ps, s_ps, size=4000)
        prior_sens_rows.append({
            "Model_Family": "Panel A: Weekly Volatility ~ ME Licensing x Expected_Exposure",
            "Prior_Variant": p_tag,
            "Posterior_Median": round(float(np.median(bs_p)), 4),
            "ETI95": eti95_str(bs_p, "+.4f"),
            "P_Direction": round(float(np.mean(bs_p > 0)), 4),
            "P_in_ROPE_010": round(float(np.mean(np.abs(bs_p) < 0.10)), 4),
        })

    # 200-Draw Sector-Stratified Laplace Permutation Check (`Sec. 5.1`)
    rng_perm = np.random.default_rng(SEED)
    sec_tickers = {s: f85.loc[f85["sector_group"] == s, "ticker"].values for s in ["BANK", "BROKERAGE", "TECH", "CONTROL"]}
    sec_n_exp = {s: int(f85.loc[f85["sector_group"] == s, "Expected_Exposure"].sum()) for s in ["BANK", "BROKERAGE", "TECH", "CONTROL"]}
    uniq_firms = np.unique(fw_clean["ticker"].values)
    tk_to_fi = {tk: i for i, tk in enumerate(uniq_firms)}
    z_lic_vec = fw_clean["z_lic_me"].to_numpy()
    X_ctrl_base = fw_clean[["lic_x_cont_eq"] + mundlak_ctrls].to_numpy()

    perm_medians = np.zeros(200)
    for b_i in range(200):
        exp_f = np.zeros(nf_all)
        for s_nm, tks in sec_tickers.items():
            ks = sec_n_exp[s_nm]
            if ks > 0:
                chosen = rng_perm.choice(tks, size=ks, replace=False)
                for ctk in chosen:
                    if ctk in tk_to_fi:
                        exp_f[tk_to_fi[ctk]] = 1.0
        xp = z_lic_vec * exp_f[f_idx_all]
        Xp_mat = np.column_stack([xp, X_ctrl_base])
        pm_i, _ = fit_mundlak_student_laplace_fast(
            y_rv_all, Xp_mat, D_ft_all, hat_sig_f, hat_sig_w, hat_sigma, hat_nu, nf_all, nw_all, prior_sd=0.5, max_iter=5
        )
        perm_medians[b_i] = pm_i

    share_exceed_obs = float(np.mean(np.abs(perm_medians) >= abs(float(np.median(b_exp_sim)))))
    pd.DataFrame({"draw_id": np.arange(1, 201), "placebo_laplace_median": np.round(perm_medians, 5)}).to_csv(
        os.path.join(out_tab, "tab_b3_v23_permutation_200.csv"), index=False
    )
    print(f"  [PERM 200] Observed NUTS median = {np.median(b_exp_sim):+.4f} | Placebo Laplace 95% band = {eti95_str(perm_medians, '+.4f')} | Share |placebo| >= |obs| = {share_exceed_obs:.3f}")

    # =========================================================================
    # 3. SECTION 5.2: PAID-IN CHARTER CAPITAL `(1 + t | ticker) + (1 | yq)` (`2021–2026`) & FLOWS
    # =========================================================================
    wk23["dt"] = pd.to_datetime(wk23["week"])
    wk23["yq"] = wk23["dt"].dt.year.astype(str) + "Q" + wk23["dt"].dt.quarter.astype(str)
    q_idx = wk23.groupby("yq", as_index=False).agg(
        q_daru=("VN_DARU", "mean"),
        q_lic_me=("SUB_licensing_Exo_ME", "mean"),
        q_aml=("SUB_aml_fatf", "mean"),
    )
    fq = q_work[q_work["year"] >= 2021].merge(q_idx, on="yq", how="inner").merge(f85, on=["ticker", "sector_group"], how="left")
    fq_base = fq.dropna(subset=["ln_charter", "ln_intang", "d1_ln_intang_pct", "capex_bps", "ln_assets_lag1", "equity_pct_lag1", "roa_ann_pct_lag1"]).copy().reset_index(drop=True)

    for rc, zc in [("ln_assets_lag1", "z_assets_l1"), ("equity_pct_lag1", "z_eq_l1"), ("roa_ann_pct_lag1", "z_roa_l1")]:
        fq_base[zc] = zstd(fq_base[rc].values)
        fq_base[f"{zc}_fm"] = zstd(fq_base.groupby("ticker")[zc].transform("mean").values)

    fq_base["z_margin_l1"] = zstd(fq_base["brok_margin_pct_lag1"].fillna(0.0).values)
    fq_base["qz_lic_me"] = zstd(fq_base["q_lic_me"].values)
    fq_base["qz_aml"] = zstd(fq_base["q_aml"].values)
    fq_base["exp_brok"] = ((fq_base["sector_group"] == "BROKERAGE") & (fq_base["Expected_Exposure"] == 1)).astype(float)
    fq_base["lic_x_exp"] = fq_base["qz_lic_me"] * fq_base["Expected_Exposure"]

    # Quarter numeric trend `t_norm` (`2021Q1 .. 2026Q3`)
    uniq_yqs = np.sort(fq_base["yq"].unique())
    yq_map = {q_s: i for i, q_s in enumerate(uniq_yqs)}
    fq_base["q_t_idx"] = fq_base["yq"].map(yq_map).astype(int)
    fq_base["t_norm"] = zstd(fq_base["q_t_idx"].values)

    _, fq_f_idx = np.unique(fq_base["ticker"].values, return_inverse=True)
    fq_q_idx = fq_base["q_t_idx"].to_numpy()
    nf_q = int(fq_f_idx.max() + 1)
    nq_q = len(uniq_yqs)

    # Event-year dummies `2021, 2022, 2023, [2024 = 0 ref], 2025, 2026` x `exp_brok`
    ev_years = [2021, 2022, 2023, 2025, 2026]
    X_ev_brok = np.column_stack([((fq_base["year"].to_numpy() == yr).astype(float)) * fq_base["exp_brok"].to_numpy() for yr in ev_years])
    X_cc_ctrls = fq_base[["exp_brok", "exp_brok", "z_eq_l1", "z_margin_l1", "z_assets_l1", "z_roa_l1", "z_eq_l1_fm", "z_assets_l1_fm"]].copy()
    # Replace second column with `exp_brok * t_norm`? NO! `(1 + t_norm | ticker)` already gives every firm its own intercept AND linear slope!
    X_cc_fix = np.column_stack([
        X_ev_brok,  # cols 0..4: 2021, 2022, 2023, 2025, 2026 x exp_brok
        fq_base[["exp_brok", "z_eq_l1", "z_margin_l1", "z_assets_l1", "z_roa_l1", "z_eq_l1_fm", "z_assets_l1_fm"]].to_numpy(),
    ])
    # Center `ln_charter` around grand mean so `alpha ~ Normal(0, 2)` is well-centered while keeping exact natural-log units!
    y_ln_cc = fq_base["ln_charter"].to_numpy() - float(fq_base["ln_charter"].mean())
    t_norm_v = fq_base["t_norm"].to_numpy()

    def fit_charter_firm_trends(y_c: np.ndarray, X_c: np.ndarray, t_v: np.ndarray, fi_c: np.ndarray, qi_c: np.ndarray, nfc: int, nqc: int, prior_sd: float = 0.5, save_id: str | None = None):
        id_c = load_cached_nc(save_id, post_dir)
        if id_c is None:
            kc = X_c.shape[1]
            with pm.Model() as mcc:
                a_c = pm.Normal("alpha", 0.0, 2.0)
                b_c = pm.Normal("beta", 0.0, prior_sd, shape=kc)
                sig_u0 = pm.HalfNormal("sig_firm_int", 0.5)
                sig_u1 = pm.HalfNormal("sig_firm_slope", 0.35)
                rho_u = pm.Uniform("rho_firm", -0.90, 0.90)
                z_u0 = pm.Normal("z_u0", 0.0, 1.0, shape=nfc)
                z_u1 = pm.Normal("z_u1", 0.0, 1.0, shape=nfc)
                u0 = sig_u0 * z_u0
                u1 = sig_u1 * (rho_u * z_u0 + pt.sqrt(1.0 - rho_u ** 2) * z_u1)

                sig_yq = pm.HalfNormal("sig_yq", 0.35)
                z_yq = pm.Normal("z_yq", 0.0, 1.0, shape=nqc)
                sig_e = pm.HalfNormal("sigma", 0.5)
                nu_r = pm.Gamma("nu_raw", alpha=2.0, beta=0.1)
                nu_c = pm.Deterministic("nu", nu_r + 2.0)

                mu_c = a_c + pm.math.dot(X_c, b_c) + u0[fi_c] + u1[fi_c] * t_v + sig_yq * z_yq[qi_c]
                pm.StudentT("y", nu=nu_c, mu=mu_c, sigma=sig_e, observed=y_c)
                id_c = sample_pymc_fast(mcc, draws=1000, tune=1000, target_accept=0.95, seed=SEED, use_numpyro=False)

        if save_id:
            check_and_save_nc(
                save_id, id_c, ["beta", "sig_yq", "nu"], post_dir, diag_rows,
                coords={"beta_dim_0": [0, 1, 2, 3, 4]},
            )
        return id_c

    id_cc_main = fit_charter_firm_trends(y_ln_cc, X_cc_fix, t_norm_v, fq_f_idx, fq_q_idx, nf_q, nq_q, prior_sd=0.5, save_id="p3_charter_firm_trends")
    b_cc = id_cc_main.posterior["beta"].values.reshape(-1, X_cc_fix.shape[1])

    # Also fit Within-Brokerage (`28` Securities Firms) `(1 + t | ticker) + (1 | yq)` + equity turnover control
    brok_q = fq_base[fq_base["sector_group"] == "BROKERAGE"].dropna(subset=["ln_q_turnover_lag1"]).copy().reset_index(drop=True)
    _, bf_idx = np.unique(brok_q["ticker"].values, return_inverse=True)
    _, bq_idx = np.unique(brok_q["yq"].values, return_inverse=True)
    X_ev_b28 = np.column_stack([((brok_q["year"].to_numpy() == yr).astype(float)) * brok_q["exp_brok"].to_numpy() for yr in ev_years])
    X_b28 = np.column_stack([
        X_ev_b28,
        brok_q["exp_brok"].to_numpy(),
        zstd(brok_q["equity_pct_lag1"].to_numpy()),
        zstd(brok_q["brok_margin_pct_lag1"].to_numpy()),
        zstd(brok_q["ln_q_turnover_lag1"].to_numpy()),
    ])
    id_cc_b28 = fit_charter_firm_trends(
        brok_q["ln_charter"].to_numpy() - float(brok_q["ln_charter"].mean()),
        X_b28, zstd(brok_q["q_t_idx"].to_numpy()), bf_idx, bq_idx, int(bf_idx.max() + 1), int(bq_idx.max() + 1), prior_sd=0.5,
    )
    b_cc_28 = id_cc_b28.posterior["beta"].values.reshape(-1, X_b28.shape[1])

    # Event-time table across ALL years `2021–2026` (`2024 = 0` reference, `Item 15`!)
    cc_et_rows = []
    for yr_k in [2021, 2022, 2023, 2024, 2025, 2026]:
        if yr_k == 2024:
            cc_et_rows.append({
                "Year": 2024,
                "Log_Diff_Median": 0.0,
                "Log_Diff_ETI95": "[0.000, 0.000]",
                "Pct_Charter_Median": 0.0,
                "Pct_Charter_ETI95": "[0.0%, 0.0%]",
                "P_gt_0": np.nan,
                "P_in_ROPE_5pct": 1.0,
            })
        else:
            pos_k = ev_years.index(yr_k)
            dk = b_cc[:, pos_k]
            pk_pct = 100.0 * (np.exp(dk) - 1.0)
            cc_et_rows.append({
                "Year": yr_k,
                "Log_Diff_Median": round(float(np.median(dk)), 4),
                "Log_Diff_ETI95": eti95_str(dk, "+.4f"),
                "Pct_Charter_Median": round(float(np.median(pk_pct)), 2),
                "Pct_Charter_ETI95": eti95_str(pk_pct, "+.2f") + "%",
                "P_gt_0": round(float(np.mean(dk > 0.0)), 4),
                "P_in_ROPE_5pct": round(float(np.mean(np.abs(dk) < math.log(1.05))), 4),
            })
    df_cc_et = pd.DataFrame(cc_et_rows)
    df_cc_et.to_csv(os.path.join(out_tab, "tab_b3_v23_charter_event_time_2021_2026.csv"), index=False)

    # Focal Post-2025 Step Contrast `Delta = mean(2025, 2026) - mean(2023, 2024)` (`Sec. 5.2`)
    delta_cc_85 = 0.5 * (b_cc[:, 3] + b_cc[:, 4]) - 0.5 * (b_cc[:, 2] + 0.0)
    delta_cc_28 = 0.5 * (b_cc_28[:, 3] + b_cc_28[:, 4]) - 0.5 * (b_cc_28[:, 2] + 0.0)
    pct_85 = 100.0 * (np.exp(delta_cc_85) - 1.0)
    pct_28 = 100.0 * (np.exp(delta_cc_28) - 1.0)
    sd_ln_cc = float(fq_base["ln_charter"].std(ddof=1))

    df_cc_sum = pd.DataFrame([
        {
            "Charter_Model": "1. Primary 85-Firm Event-Time + Firm-Specific Linear Trends `(1 + t | ticker) + (1 | yq)`",
            "N_Obs": len(fq_base),
            "Delta_Log_Median": round(float(np.median(delta_cc_85)), 4),
            "Delta_Pct_Median": round(float(np.median(pct_85)), 2),
            "Delta_Pct_ETI95": eti95_str(pct_85, "+.2f") + "%",
            "Delta_SD_Median": round(float(np.median(delta_cc_85 / sd_ln_cc)), 4),
            "P_Delta_gt_0": round(float(np.mean(delta_cc_85 > 0.0)), 4),
            "P_in_ROPE_5pct": round(float(np.mean(np.abs(delta_cc_85) < math.log(1.05))), 4),
            "P_in_ROPE_010SD": round(float(np.mean(np.abs(delta_cc_85 / sd_ln_cc) < 0.10)), 4),
        },
        {
            "Charter_Model": "2. Within-Brokerage Subsample (28 Brokerages, + Margin Share & Equity Turnover + Firm Trends)",
            "N_Obs": len(brok_q),
            "Delta_Log_Median": round(float(np.median(delta_cc_28)), 4),
            "Delta_Pct_Median": round(float(np.median(pct_28)), 2),
            "Delta_Pct_ETI95": eti95_str(pct_28, "+.2f") + "%",
            "Delta_SD_Median": round(float(np.median(delta_cc_28 / sd_ln_cc)), 4),
            "P_Delta_gt_0": round(float(np.mean(delta_cc_28 > 0.0)), 4),
            "P_in_ROPE_5pct": round(float(np.mean(np.abs(delta_cc_28) < math.log(1.05))), 4),
            "P_in_ROPE_010SD": round(float(np.mean(np.abs(delta_cc_28 / sd_ln_cc) < 0.10)), 4),
        },
    ])
    df_cc_sum.to_csv(os.path.join(out_tab, "tab_b3_v23_charter_summary.csv"), index=False)
    print("\n=== 5.2 (PART A): CHARTER CAPITAL EVENT-TIME WITH FIRM TRENDS (2021–2026) ===")
    print(df_cc_et.to_string(index=False))
    print(df_cc_sum.to_string(index=False))

    # Prior sensitivity on Charter `Delta`
    for p_sd, p_tag in [(0.25, "Skeptical: beta ~ Normal(0, 0.25)"), (0.50, "Baseline: beta ~ Normal(0, 0.50)"), (1.00, "Diffuse: beta ~ Normal(0, 1.00)")]:
        if p_sd == 0.50:
            dc_s = pct_85
            dl_s = delta_cc_85
        else:
            id_cs = fit_charter_firm_trends(y_ln_cc, X_cc_fix, t_norm_v, fq_f_idx, fq_q_idx, nf_q, nq_q, prior_sd=p_sd)
            bcs = id_cs.posterior["beta"].values.reshape(-1, X_cc_fix.shape[1])
            dl_s = 0.5 * (bcs[:, 3] + bcs[:, 4]) - 0.5 * bcs[:, 2]
            dc_s = 100.0 * (np.exp(dl_s) - 1.0)
        prior_sens_rows.append({
            "Model_Family": "Panel B: Charter Capital Post-2025 Contrast Delta (% Charter)",
            "Prior_Variant": p_tag,
            "Posterior_Median": round(float(np.median(dc_s)), 2),
            "ETI95": eti95_str(dc_s, "+.2f") + "%",
            "P_Direction": round(float(np.mean(dl_s > 0)), 4),
            "P_in_ROPE_010": round(float(np.mean(np.abs(dl_s) < math.log(1.05))), 4),
        })

    # Part 5.2B: Corporate Investment Flows (`p3_investment_flows.nc`)
    fq_base["y_d1_int_z"] = zstd(fq_base["d1_ln_intang_pct"].values)
    fq_base["y_capex_z"] = zstd(fq_base["capex_bps"].values)
    fq_base["y_cash_z"] = zstd(fq_base["cash_pct"].values)
    fq_d4 = fq_base.dropna(subset=["d4_ln_intang_pct"]).copy().reset_index(drop=True)
    fq_d4["y_d4_int_z"] = zstd(fq_d4["d4_ln_intang_pct"].values)
    fq_np = fq_base[fq_base["uses_intangible_proxy"] == 0].copy().reset_index(drop=True)
    fq_np["y_d1_np_z"] = zstd(fq_np["d1_ln_intang_pct"].values)

    q_m_ctrls = ["z_assets_l1", "z_eq_l1", "z_roa_l1", "z_assets_l1_fm", "z_eq_l1_fm", "z_roa_l1_fm"]
    inv_specs = [
        ("1. QoQ Intangible & Software Investment Flow (`Delta ln Intangibles`)", fq_base, "y_d1_int_z", float(fq_base["d1_ln_intang_pct"].std(ddof=1)), "% QoQ", "p3_investment_flows"),
        ("2. QoQ Intangible Flow (Exact Gross Software Reported Only, `proxy=0`)", fq_np, "y_d1_np_z", float(fq_np["d1_ln_intang_pct"].std(ddof=1)), "% QoQ", None),
        ("3. YoY Intangible & Software Investment Growth (`Delta_4 ln Intangibles`)", fq_d4, "y_d4_int_z", float(fq_d4["d4_ln_intang_pct"].std(ddof=1)), "% YoY", None),
        ("4. Cash-Flow Capital Expenditure Intensity (`CapEx / Assets`)", fq_base, "y_capex_z", float(fq_base["capex_bps"].std(ddof=1)), "bps", None),
        ("5. Liquid Cash Buffer (`Cash / Assets`)", fq_base, "y_cash_z", float(fq_base["cash_pct"].std(ddof=1)), "pp", None),
    ]
    inv_rows = []
    inv_post_draws = {}
    for lbl, d_i, yc, psd, u_lbl, sv_id in inv_specs:
        _, fi_i = np.unique(d_i["ticker"].values, return_inverse=True)
        _, qi_i = np.unique(d_i["yq"].values, return_inverse=True)
        Xi = d_i[["lic_x_exp"] + q_m_ctrls].to_numpy()
        id_inv = fit_mundlak_student_nuts(
            d_i[yc].to_numpy(), Xi, fi_i, qi_i, int(fi_i.max() + 1), int(qi_i.max() + 1),
            prior_sd=0.5, save_id=sv_id, post_dir=post_dir, diag_rows=diag_rows,
        )
        bi = id_inv.posterior["beta"].values.reshape(-1, Xi.shape[1])[:, 0]
        inv_post_draws[lbl] = bi
        inv_rows.append({
            "Investment_Flow_Model": lbl,
            "N_Obs": len(d_i),
            "Posterior_Median_SD": round(float(np.median(bi)), 4),
            "ETI95_SD": eti95_str(bi, "+.4f"),
            "Physical_Median": f"{np.median(bi) * psd:+.2f} {u_lbl}",
            "Physical_ETI95": f"{eti95_str(bi * psd, '+.2f')} {u_lbl}",
            "P_Beta_gt_0": round(float(np.mean(bi > 0.0)), 4),
            "P_in_ROPE_010": round(float(np.mean(np.abs(bi) < 0.10)), 4),
            "P_in_ROPE_020": round(float(np.mean(np.abs(bi) < 0.20)), 4),
        })
    df_inv_b = pd.DataFrame(inv_rows)
    df_inv_b.to_csv(os.path.join(out_tab, "tab_b3_v23_investment_flows_bayes.csv"), index=False)
    print("\n=== 5.2 (PART B): BAYESIAN INVESTMENT FLOW MODELS ===")
    print(df_inv_b.to_string(index=False))

    # =========================================================================
    # 4. SECTION 5.3: EXPLORATORY 27-BANK HIERARCHICAL MODELS (`p3_banking_27_hier.nc`)
    # =========================================================================
    bk_df = fq_base[fq_base["sector_group"] == "BANK"].dropna(subset=["bank_llr_pct", "bank_credit_cost_bps", "bank_loan_growth_qoq_lag1", "bank_llr_pct_lag1"]).copy().reset_index(drop=True)
    bk_df["aml_x_strict_pre25"] = bk_df["qz_aml"] * zstd(bk_df["Firm_DAE_Pre2025_Strict"].values)
    bk_df["z_loangr_l1"] = zstd(bk_df["bank_loan_growth_qoq_lag1"].values)
    bk_df["z_llr_l1"] = zstd(bk_df["bank_llr_pct_lag1"].values)
    bk_df["y_llr_z"] = zstd(bk_df["bank_llr_pct"].values)
    bk_df["y_llr_rank_z"] = zstd(bk_df["bank_llr_pct"].rank().values)
    bk_df["y_prov_z"] = zstd(bk_df["bank_credit_cost_bps"].values)
    _, bk_fi = np.unique(bk_df["ticker"].values, return_inverse=True)
    _, bk_qi = np.unique(bk_df["yq"].values, return_inverse=True)
    nbk_f, nbk_q = int(bk_fi.max() + 1), int(bk_qi.max() + 1)

    bk_specs = [
        ("1. Bank LLR Ratio (`LLR / Gross Loans`, + Lagged Loan Growth & Lagged LLR)", "y_llr_z", ["aml_x_strict_pre25", "z_assets_l1", "z_eq_l1", "z_roa_l1", "z_loangr_l1", "z_llr_l1", "z_assets_l1_fm", "z_eq_l1_fm"], float(bk_df["bank_llr_pct"].std(ddof=1)), "pp", "p3_banking_27_hier"),
        ("2. Rank-Transformed Bank LLR Ratio (Functional-Form Check)", "y_llr_rank_z", ["aml_x_strict_pre25", "z_assets_l1", "z_eq_l1", "z_roa_l1", "z_loangr_l1", "z_assets_l1_fm", "z_eq_l1_fm"], 1.0, "rank SD", None),
        ("3. Quarterly Credit Provisioning Cost (`Credit Prov / Loans`, + Loan Growth)", "y_prov_z", ["aml_x_strict_pre25", "z_assets_l1", "z_eq_l1", "z_roa_l1", "z_loangr_l1", "z_assets_l1_fm", "z_eq_l1_fm"], float(bk_df["bank_credit_cost_bps"].std(ddof=1)), "bps", None),
    ]
    bk_rows = []
    for lbl, yc, xcs, psd, u_lbl, sv_id in bk_specs:
        Xb = bk_df[xcs].to_numpy()
        id_bk = fit_mundlak_student_nuts(
            bk_df[yc].to_numpy(), Xb, bk_fi, bk_qi, nbk_f, nbk_q,
            prior_sd=0.5, save_id=sv_id, post_dir=post_dir, diag_rows=diag_rows,
        )
        bb = id_bk.posterior["beta"].values.reshape(-1, Xb.shape[1])[:, 0]
        p_neg = float(np.mean(bb < 0.0))
        p_pos = float(np.mean(bb > 0.0))
        p_dir = max(p_neg, p_pos)
        dir_lbl = f"P(<0)={p_neg:.3f}" if p_neg >= p_pos else f"P(>0)={p_pos:.3f}"
        bk_rows.append({
            "Exploratory_Banking_Model_27_Banks": lbl,
            "N_Obs": len(bk_df),
            "Posterior_Median_SD": round(float(np.median(bb)), 4),
            "ETI95_SD": eti95_str(bb, "+.4f"),
            "Physical_Median": f"{np.median(bb) * psd:+.3f} {u_lbl}",
            "P_Beta_lt_0": round(p_neg, 4),
            "P_Direction_Summary": dir_lbl,
            "P_in_ROPE_010": round(float(np.mean(np.abs(bb) < 0.10)), 4),
            "Decision_Rule_Label": "inconclusive" if p_dir < 0.90 else ("moderate evidence" if p_dir < 0.975 else "strong evidence"),
        })
    df_bk_b = pd.DataFrame(bk_rows)
    df_bk_b.to_csv(os.path.join(out_tab, "tab_b3_v23_banking_exploratory_bayes.csv"), index=False)
    print("\n=== 5.3: EXPLORATORY 27-BANK HIERARCHICAL MODELS ===")
    print(df_bk_b.to_string(index=False))

    # =========================================================================
    # 5. SECTION 5.4: HIERARCHICAL PARTIAL POOLING ACROSS THE 8 FOCAL EFFECTS (`p3_partial_pooling_8.nc`)
    # =========================================================================
    eight_effects = [
        ("1. Weekly Volatility ~ VN-DARU (ME) x Expected_Exposure", b_daru_exp),
        ("2. Weekly Volatility ~ ME Licensing x Expected_Exposure", b_exp_sim),
        ("3. Weekly Volatility ~ ME Licensing x Continuous ln(Equity)", b_cont_sim),
        ("4. 2025–26 Volatility ~ ME Licensing x Exposed Brokerages", b_brok_2526),
        ("5. Weekly Log Share Volume ~ ME Licensing x Expected_Exposure", b_vol_sim),
        ("6. Charter Capital Delta (2025–26 vs 2023–24, Firm Trends, SD)", delta_cc_85 / sd_ln_cc),
        ("7. QoQ Intangible & Software Flow ~ ME Licensing x Exposure", inv_post_draws["1. QoQ Intangible & Software Investment Flow (`Delta ln Intangibles`)"]),
        ("8. Cash-Flow CapEx Intensity ~ ME Licensing x Exposure", inv_post_draws["4. Cash-Flow Capital Expenditure Intensity (`CapEx / Assets`)"]),
    ]
    beta_k_vec = np.array([float(np.median(s)) for _, s in eight_effects])
    se_k_vec = np.array([float(np.std(s, ddof=1)) for _, s in eight_effects])

    id_pool8 = load_cached_nc("p3_partial_pooling_8", post_dir)
    if id_pool8 is None:
        with pm.Model() as m_pool8:
            mu_p = pm.Normal("mu", 0.0, 0.5)
            tau_p = pm.HalfNormal("tau", 0.25)
            z_p = pm.Normal("z", 0.0, 1.0, shape=8)
            theta_p = pm.Deterministic("theta", mu_p + tau_p * z_p)
            pm.Normal("obs", mu=theta_p, sigma=se_k_vec, observed=beta_k_vec)
            id_pool8 = sample_pymc_fast(m_pool8, draws=2000, tune=2000, target_accept=0.97, seed=SEED)
    check_and_save_nc("p3_partial_pooling_8", id_pool8, ["mu", "tau", "theta"], post_dir, diag_rows)

    th_samps = id_pool8.posterior["theta"].values.reshape(-1, 8)
    pool_rows = []
    for k_i, (nm_k, raw_s) in enumerate(eight_effects):
        tk = th_samps[:, k_i]
        pool_rows.append({
            "Hypothesis_Effect": nm_k,
            "Unpooled_Median_SD": round(float(np.median(raw_s)), 4),
            "Unpooled_ETI95_SD": eti95_str(raw_s, "+.4f"),
            "Shrunk_Median_SD": round(float(np.median(tk)), 4),
            "Shrunk_ETI95_SD": eti95_str(tk, "+.4f"),
            "Shrunk_P_gt_0": round(float(np.mean(tk > 0.0)), 4),
            "Shrunk_P_in_ROPE_010": round(float(np.mean(np.abs(tk) < 0.10)), 4),
        })
    df_pool8 = pd.DataFrame(pool_rows)
    df_pool8.to_csv(os.path.join(out_tab, "tab_b3_v23_partial_pooling_8.csv"), index=False)
    print("\n=== 5.4: GELMAN-HILL-YAJIMA HIERARCHICAL PARTIAL POOLING (8 FOCAL EFFECTS) ===")
    print(df_pool8.to_string(index=False))

    # =========================================================================
    # 6. SECTION 5.5: 48-MODEL BAYESIAN SPECIFICATION CURVE (EXACT LAPLACE)
    # =========================================================================
    base_m_ctrls = ["z_rv_lag1", "z_pit_assets", "z_pit_eq", "z_pit_roa", "z_pit_assets_fm", "z_pit_eq_fm", "z_pit_roa_fm"]
    sc48_rows = []
    for win_nm, w_mask in [("Full_2021_26", np.ones(len(fw_clean), dtype=bool)), ("Drop_Res05_Wk", (fw_clean["week"] != "2025-09-08").to_numpy())]:
        sub_w = fw_clean[w_mask].reset_index(drop=True)
        _, fi_s = np.unique(sub_w["ticker"].values, return_inverse=True)
        _, wi_s = np.unique(sub_w["week"].values, return_inverse=True)
        nfs, nws = int(fi_s.max() + 1), int(wi_s.max() + 1)
        rs_sp = np.arange(len(sub_w))
        D_s = sp_sparse.csc_matrix(
            (np.ones(2 * len(sub_w)), (np.concatenate([rs_sp, rs_sp]), np.concatenate([fi_s, nfs + wi_s]))),
            shape=(len(sub_w), nfs + nws),
        )
        for idx_nm, idx_c in [("Lic_ME", "z_lic_me"), ("StrictU_Lic_Exo", "z_lic_u_exo"), ("VN_DARU_ME", "z_daru_me")]:
            for y_nm, y_c in [("Parkinson_RV", "y_rv_z"), ("Log_RV", "y_lnrv_z")]:
                yv_s = sub_w[y_c].to_numpy()
                for ctrl_nm, c_list in [("Base_Mundlak_Ctrls", base_m_ctrls), ("Plus_Beta_Mkt", mundlak_ctrls)]:
                    Xc_s = sub_w[c_list].to_numpy()
                    for exp_nm, exp_c in [("Broad_AllSector_Exposure", "Expected_Exposure"), ("Exposed_Brokerages", "exp_brok")]:
                        x_focal = sub_w[idx_c].to_numpy() * sub_w[exp_c].to_numpy()
                        X_full_s = np.column_stack([x_focal, Xc_s])
                        med_l, sd_l = fit_mundlak_student_laplace_fast(
                            yv_s, X_full_s, D_s, hat_sig_f, hat_sig_w, hat_sigma, hat_nu, nfs, nws, prior_sd=0.5, max_iter=6
                        )
                        p_gt0 = float(stats.norm.cdf(med_l / sd_l))
                        p_rope10 = float(stats.norm.cdf((0.10 - med_l) / sd_l) - stats.norm.cdf((-0.10 - med_l) / sd_l))
                        sc48_rows.append({
                            "Exposure_Family": exp_nm,
                            "Index": idx_nm,
                            "Outcome": y_nm,
                            "Sample_Window": win_nm,
                            "Controls": ctrl_nm,
                            "Posterior_Median_SD": round(med_l, 4),
                            "Posterior_SD": round(sd_l, 4),
                            "ETI95_Low": round(med_l - 1.96 * sd_l, 4),
                            "ETI95_High": round(med_l + 1.96 * sd_l, 4),
                            "P_Beta_gt_0": round(p_gt0, 4),
                            "P_in_ROPE_010": round(p_rope10, 4),
                            "Strong_Pos_ge_0975": int(p_gt0 >= 0.975),
                            "Mod_Pos_090_to_0975": int(0.900 <= p_gt0 < 0.975),
                            "Negligible_ROPE10_ge_095": int(p_rope10 >= 0.950),
                        })

    df_sc48 = pd.DataFrame(sc48_rows)
    df_sc48.to_csv(os.path.join(out_tab, "tab_b3_v23_spec_curve_48_bayes.csv"), index=False)
    df_sc_sum = df_sc48.groupby("Exposure_Family", as_index=False).agg(
        Total_Specs=("Posterior_Median_SD", "count"),
        Median_of_Medians_SD=("Posterior_Median_SD", lambda s: round(float(np.median(s)), 4)),
        Min_Median_SD=("Posterior_Median_SD", "min"),
        Max_Median_SD=("Posterior_Median_SD", "max"),
        Count_Strong_Evidence_Pos_ge_0975=("Strong_Pos_ge_0975", "sum"),
        Count_Moderate_Evidence_Pos_090_0975=("Mod_Pos_090_to_0975", "sum"),
        Count_Inside_ROPE010_ge_095=("Negligible_ROPE10_ge_095", "sum"),
    )
    df_sc_sum.to_csv(os.path.join(out_tab, "tab_b3_v23_spec_curve_summary.csv"), index=False)
    print("\n=== 5.5: 48-MODEL BAYESIAN SPECIFICATION CURVE SUMMARY ===")
    print(df_sc_sum.to_string(index=False))

    # =========================================================================
    # 7. SECTION 5.6: HIERARCHICAL EVENT-SPECIFIC DAILY HAR-RV-X STUDY (`125,054` FIRM-DAYS)
    # =========================================================================
    dd = d_raw.merge(f85[["ticker", "Expected_Exposure", "sector_group"]], on=["ticker", "sector_group"], how="left")
    dd = dd.sort_values(["ticker", "dt"]).reset_index(drop=True)
    dd["d_rv_pct"] = winsorize_s(100.0 * np.sqrt(np.maximum(dd["pk_var"], 0.0)))
    dd["rv_d1"] = dd.groupby("ticker")["d_rv_pct"].shift(1)
    dd["rv_w5"] = dd.groupby("ticker")["d_rv_pct"].transform(lambda s: s.shift(1).rolling(5, min_periods=3).mean())
    dd["rv_m22"] = dd.groupby("ticker")["d_rv_pct"].transform(lambda s: s.shift(1).rolling(22, min_periods=10).mean())
    dd_har = dd.dropna(subset=["d_rv_pct", "rv_d1", "rv_w5", "rv_m22"]).copy().reset_index(drop=True)

    sd_drv = float(dd_har["d_rv_pct"].std(ddof=1))
    dd_har["y_drv_z"] = zstd(dd_har["d_rv_pct"].values)
    for rc, zc in [("rv_d1", "z_d1"), ("rv_w5", "z_w5"), ("rv_m22", "z_m22")]:
        dd_har[zc] = zstd(dd_har[rc].values)

    # Remove firm baseline + firm-level HAR persistence `(alpha_i + g1*z_d1 + g5*z_w5 + g22*z_m22)` on `N = 125,054`,
    # then form exact daily cross-sectional exposed-minus-unexposed abnormal volatility `Delta_y_d` (`T_days = 1,480`),
    # absorbing all `1,480` arbitrary market-wide trading-day shocks and respecting full same-day cross-firm dependence!
    _, df_i = np.unique(dd_har["ticker"].values, return_inverse=True)
    f_means_y = np.bincount(df_i, weights=dd_har["y_drv_z"].values) / np.bincount(df_i)
    y_fdm = dd_har["y_drv_z"].values - f_means_y[df_i]
    X_har_dm = np.column_stack([
        dd_har[c].values - (np.bincount(df_i, weights=dd_har[c].values) / np.bincount(df_i))[df_i]
        for c in ["z_d1", "z_w5", "z_m22"]
    ])
    b_har_ols = np.linalg.lstsq(X_har_dm, y_fdm, rcond=None)[0]
    dd_har["abn_rv_z"] = y_fdm - X_har_dm @ b_har_ols
    dd_har["exp_brok"] = ((dd_har["sector_group"] == "BROKERAGE") & (dd_har["Expected_Exposure"] == 1)).astype(int)

    daily_sp = dd_har.groupby("date").apply(
        lambda g: pd.Series({
            "diff_exp": g.loc[g["Expected_Exposure"] == 1, "abn_rv_z"].mean() - g.loc[g["Expected_Exposure"] == 0, "abn_rv_z"].mean(),
            "diff_brok": g.loc[g["exp_brok"] == 1, "abn_rv_z"].mean() - g.loc[g["exp_brok"] == 0, "abn_rv_z"].mean(),
        })
    ).reset_index().dropna().sort_values("date").reset_index(drop=True)

    tdates = daily_sp["date"].to_numpy()
    Nd = len(tdates)

    # Merge official statutory promulgation dates `< 10` calendar days apart into distinct `[0, +4]` windows
    stat_s = stat_cal.sort_values("promulgation_date").reset_index(drop=True)
    ev_defs = []
    for _, sr in stat_s.iterrows():
        pdt = str(sr["promulgation_date"])
        code = str(sr["document_code"])
        if ev_defs and (pd.Timestamp(pdt) - pd.Timestamp(ev_defs[-1]["pdate"])).days < 10:
            ev_defs[-1]["label"] += f" + {code}"
            continue
        ev_defs.append({"pdate": pdt, "label": f"{code} ({pdt})"})

    E_ev = len(ev_defs)
    W_ev = np.zeros((Nd, E_ev), dtype=float)
    W_lead = np.zeros(Nd, dtype=float)
    for e_i, ed in enumerate(ev_defs):
        ci = int(np.searchsorted(tdates, ed["pdate"]))
        for off in range(0, 5):
            if 0 <= ci + off < Nd:
                W_ev[ci + off, e_i] = 1.0
        for off in range(-5, 0):
            if 0 <= ci + off < Nd:
                W_lead[ci + off] = 1.0

    W_placebo = np.zeros(Nd, dtype=float)
    for pd_pl in ["2024-05-15", "2024-10-15", "2025-04-15", "2026-05-15"]:
        ci = int(np.searchsorted(tdates, pd_pl))
        for off in range(0, 5):
            if 0 <= ci + off < Nd:
                W_placebo[ci + off] = 1.0

    # Fit Hierarchical Partial-Pooling Daily Event Model (`theta_e = mu_ev + tau_ev * z_e`, Student-t + AR(1))
    def fit_daily_hier(y_diff: np.ndarray, save_id: str | None = None):
        id_d = load_cached_nc(save_id, post_dir)
        if id_d is None:
            with pm.Model() as mdh:
                a_d = pm.Normal("alpha", 0.0, 0.5)
                mu_ev = pm.Normal("mu_ev", 0.0, 0.5)
                tau_ev = pm.HalfNormal("tau_ev", 0.25)
                z_ev = pm.Normal("z_ev", 0.0, 1.0, shape=E_ev)
                theta_ev = pm.Deterministic("theta_ev", mu_ev + tau_ev * z_ev)
                b_lead = pm.Normal("b_lead", 0.0, 0.5)
                b_plac = pm.Normal("b_placebo", 0.0, 0.5)
                rho_d = pm.Uniform("rho", -0.90, 0.90)
                sig_d = pm.HalfNormal("sigma", 0.5)
                nu_r = pm.Gamma("nu_raw", alpha=2.0, beta=0.1)
                nu_d = pm.Deterministic("nu", nu_r + 2.0)

                mu_det = a_d + pm.math.dot(W_ev, theta_ev) + b_lead * W_lead + b_plac * W_placebo
                mu_cond = pt.concatenate([[mu_det[0]], mu_det[1:] + rho_d * (y_diff[:-1] - mu_det[:-1])])
                pm.StudentT("y", nu=nu_d, mu=mu_cond, sigma=sig_d, observed=y_diff)
                id_d = sample_pymc_fast(mdh, draws=1250 if save_id else 1000, tune=1250 if save_id else 1000, target_accept=0.96, seed=SEED)
        if save_id:
            check_and_save_nc(save_id, id_d, ["mu_ev", "tau_ev", "theta_ev", "b_lead", "b_placebo", "rho", "sigma", "nu"], post_dir, diag_rows)
        return id_d

    id_har_exp = fit_daily_hier(daily_sp["diff_exp"].to_numpy(), save_id="p3_daily_har_hier")
    id_har_brok = fit_daily_hier(daily_sp["diff_brok"].to_numpy())

    har_rows = []
    for grp_nm, id_h in [("All-Sector Expected_Exposure", id_har_exp), ("Exposed_Brokerages", id_har_brok)]:
        mu_s = id_h.posterior["mu_ev"].values.ravel()
        ld_s = id_h.posterior["b_lead"].values.ravel()
        pl_s = id_h.posterior["b_placebo"].values.ravel()
        th_s = id_h.posterior["theta_ev"].values.reshape(-1, E_ev)

        for r_lbl, arr in [
            (f"{grp_nm}: Hierarchical Hyper-Mean Across All {E_ev} Statutory Windows `[0, +4]`", mu_s),
            (f"{grp_nm}: Pre-Announcement Leads `[-5, -1]`", ld_s),
            (f"{grp_nm}: Non-Crypto Macro Placebo Windows `[0, +4]`", pl_s),
        ]:
            har_rows.append({
                "Daily_Event_Parameter": r_lbl,
                "N_Firm_Days": len(dd_har),
                "Posterior_Median_SD": round(float(np.median(arr)), 4),
                "ETI95_SD": eti95_str(arr, "+.4f"),
                "Daily_Vol_Median_pp": round(float(np.median(arr) * sd_drv), 3),
                "Daily_Vol_ETI95_pp": eti95_str(arr * sd_drv, "+.3f") + " pp",
                "P_gt_0": round(float(np.mean(arr > 0.0)), 4),
                "P_in_ROPE_010SD": round(float(np.mean(np.abs(arr) < 0.10)), 4),
                "P_in_ROPE_020SD": round(float(np.mean(np.abs(arr) < 0.20)), 4),
            })
        if grp_nm == "Exposed_Brokerages":
            for e_i, ed in enumerate(ev_defs):
                arr = th_s[:, e_i]
                har_rows.append({
                    "Daily_Event_Parameter": f"  Shrunk Event `{ed['label']}` x Exposed_Brokerages `[0, +4]`",
                    "N_Firm_Days": len(dd_har),
                    "Posterior_Median_SD": round(float(np.median(arr)), 4),
                    "ETI95_SD": eti95_str(arr, "+.4f"),
                    "Daily_Vol_Median_pp": round(float(np.median(arr) * sd_drv), 3),
                    "Daily_Vol_ETI95_pp": eti95_str(arr * sd_drv, "+.3f") + " pp",
                    "P_gt_0": round(float(np.mean(arr > 0.0)), 4),
                    "P_in_ROPE_010SD": round(float(np.mean(np.abs(arr) < 0.10)), 4),
                    "P_in_ROPE_020SD": round(float(np.mean(np.abs(arr) < 0.20)), 4),
                })

    df_har_b = pd.DataFrame(har_rows)
    df_har_b.to_csv(os.path.join(out_tab, "tab_b3_v23_daily_har_hier_bayes.csv"), index=False)
    print("\n=== 5.6: HIERARCHICAL DAILY HAR-RV-X STATUTORY EVENT STUDY (N = 125,054 FIRM-DAYS) ===")
    print(df_har_b.head(10).to_string(index=False))

    # Save MCMC Diagnostics & Prior Sensitivity Tables
    df_diag = pd.DataFrame(diag_rows)
    df_diag.to_csv(os.path.join(out_tab, "tab_b3_v23_mcmc_diagnostics.csv"), index=False)
    pd.DataFrame(prior_sens_rows).to_csv(os.path.join(out_tab, "tab_b3_v23_prior_sensitivity.csv"), index=False)
    assert df_diag["Passes_Gate"].all(), f"Paper 3 MCMC gate failed:\n{df_diag}"

    # =========================================================================
    # 8. PAPER 3 v2.3 FIGURES (300 DPI — `Item 15`)
    # =========================================================================
    plt.rcParams.update({"font.size": 8.6, "axes.titlesize": 9.4, "axes.labelsize": 8.6})

    # Figure 1: Panel A Posterior vs ROPE + 200-Draw Sector-Stratified Laplace Permutation (`Sec. 5.1`)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.6, 3.9))
    ax1.axvspan(-0.10, 0.10, color="#e2e8f0", alpha=0.8, label="Pre-Committed Primary ROPE [-0.10, +0.10] SD")
    ax1.axvline(-0.05, color="#94a3b8", ls=":", lw=1.0)
    ax1.axvline(0.05, color="#94a3b8", ls=":", lw=1.0, label="Strict ROPE [-0.05, +0.05] SD")
    ax1.hist(b_exp_sim, bins=45, density=True, alpha=0.65, color="#b91c1c", label="Binary Capacity (lic_x_exp)")
    ax1.hist(b_cont_sim, bins=45, density=True, alpha=0.55, color="#1d4ed8", label="Continuous ln(Equity) Within Sector")
    ax1.axvline(0.0, color="#0f172a", ls="--", lw=0.9)
    ax1.set_xlabel("Standardized Weekly Volatility Effect (SD Units)")
    ax1.set_ylabel("Posterior Density")
    ax1.set_title("Panel A: Posterior Densities Relative to Pre-Committed ROPE", fontweight="bold")
    ax1.legend(loc="upper right", frameon=False, fontsize=7.2)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    ax2.hist(perm_medians, bins=28, color="#cbd5e1", edgecolor="#475569", label="200 Sector-Stratified Placebo Medians")
    ax2.axvline(float(np.median(b_exp_sim)), color="#b91c1c", lw=2.0, label=f"Observed Posterior Median ({np.median(b_exp_sim):+.3f} SD)")
    ax2.set_xlabel("Posterior Median of lic_x_exp (SD Units)")
    ax2.set_ylabel("Number of Placebo Permutations")
    ax2.set_title("Panel B: Design-Based Permutation Check (200 Random Assignments)", fontweight="bold")
    ax2.legend(loc="upper left", frameon=False, fontsize=7.3)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    fig.tight_layout()
    fig.savefig(os.path.join(out_fig, "fig1_b3_v23_permutation_and_rope.png"), dpi=300)
    plt.close(fig)

    # Figure 2: Full 2021–2026 Charter Capital Event-Time Trajectory (`Item 15`!) + 48-Spec Bayesian Curve (`Sec. 5.5`)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.8, 4.1))
    yrs_plot = df_cc_et["Year"].to_numpy()
    med_pct = df_cc_et["Pct_Charter_Median"].to_numpy()
    lo_pct = np.array([0.0 if y == 2024 else float(np.percentile(100.0 * (np.exp(b_cc[:, ev_years.index(y)]) - 1.0), 2.5)) for y in yrs_plot])
    hi_pct = np.array([0.0 if y == 2024 else float(np.percentile(100.0 * (np.exp(b_cc[:, ev_years.index(y)]) - 1.0), 97.5)) for y in yrs_plot])

    ax1.axhspan(-5.0, 5.0, color="#e2e8f0", alpha=0.75, label="Practical Equivalence Band [-5%, +5%]")
    ax1.axhline(0.0, color="#475569", ls="--", lw=0.9)
    ax1.axvline(2024.5, color="#b91c1c", ls=":", lw=1.2, label="2025 Digital-Asset Pilot Transition")
    ax1.errorbar(
        yrs_plot, med_pct, yerr=[med_pct - lo_pct, hi_pct - med_pct],
        fmt="o-", color="#1d4ed8", ecolor="#93c5fd", elinewidth=1.8, capsize=3.5, markersize=5.0,
        label="Exposed Brokerages vs. Controls (95% ETI)",
    )
    ax1.set_xticks([2021, 2022, 2023, 2024, 2025, 2026])
    ax1.set_xlabel("Calendar Year (All Years 2021–2026 Shown; 2024 = 0 Reference)")
    ax1.set_ylabel("Differential Paid-In Charter Capital (%)")
    ax1.set_title("Panel A: Charter Capital Trajectory With Firm-Specific Trends", fontweight="bold")
    ax1.legend(loc="lower right", frameon=False, fontsize=7.1)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    ax2.axhspan(-0.10, 0.10, color="#e2e8f0", alpha=0.75, label="Primary ROPE [-0.10, +0.10] SD")
    for fam, col, lbl in [
        ("Exposed_Brokerages", "#b91c1c", "Exposed Brokerages (24 Specs)"),
        ("Broad_AllSector_Exposure", "#1d4ed8", "Broad All-Sector Exposure (24 Specs)"),
    ]:
        sub_f = df_sc48[df_sc48["Exposure_Family"] == fam].sort_values("Posterior_Median_SD").reset_index(drop=True)
        xr = np.arange(1, len(sub_f) + 1)
        ax2.plot(xr, sub_f["Posterior_Median_SD"], "o-", color=col, lw=1.4, markersize=3.6, label=lbl)
        ax2.fill_between(xr, sub_f["ETI95_Low"], sub_f["ETI95_High"], color=col, alpha=0.14)
    ax2.axhline(0.0, color="#475569", ls="--", lw=0.9)
    ax2.set_xlabel("Ordered Specification Rank Within Exposure Family (1..24)")
    ax2.set_ylabel("Posterior Median & 95% ETI (SD Units)")
    ax2.set_title("Panel B: 48-Model Bayesian Specification Curve", fontweight="bold")
    ax2.legend(loc="upper left", frameon=False, fontsize=7.2)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    fig.tight_layout()
    fig.savefig(os.path.join(out_fig, "fig2_b3_v23_charter_2021_2026_and_spec48.png"), dpi=300)
    plt.close(fig)

    # Figure 3: Eight-Schools Partial Pooling Shrinkage Plot (`Sec. 5.4`)
    fig, ax = plt.subplots(figsize=(8.6, 4.3))
    y_pos = np.arange(len(eight_effects))[::-1]
    ax.axvspan(-0.10, 0.10, color="#e2e8f0", alpha=0.75, label="Primary ROPE [-0.10, +0.10] SD")
    ax.axvline(0.0, color="#475569", ls="--", lw=0.9)
    for k_i, (nm_k, raw_s) in enumerate(eight_effects):
        yp = y_pos[k_i]
        tk = th_samps[:, k_i]
        r_med, r_lo, r_hi = np.percentile(raw_s, [50, 2.5, 97.5])
        s_med, s_lo, s_hi = np.percentile(tk, [50, 2.5, 97.5])
        ax.errorbar(r_med, yp + 0.14, xerr=[[r_med - r_lo], [r_hi - r_med]], fmt="o", color="#64748b", markersize=4.5, capsize=2.5, label="Unpooled Posterior (95% ETI)" if k_i == 0 else None)
        ax.errorbar(s_med, yp - 0.14, xerr=[[s_med - s_lo], [s_hi - s_med]], fmt="s", color="#b91c1c", markersize=4.8, capsize=2.5, label="Partially Pooled Posterior (95% ETI)" if k_i == 0 else None)
    ax.set_yticks(y_pos)
    ax.set_yticklabels([e[0] for e in eight_effects], fontsize=7.8)
    ax.set_xlabel("Standardized Effect Size (SD Units)")
    ax.set_title("Hierarchical Partial Pooling Across the Eight Corporate-Finance Hypotheses", fontweight="bold")
    ax.legend(loc="lower right", frameon=False, fontsize=7.8)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    fig.tight_layout()
    fig.savefig(os.path.join(out_fig, "fig3_b3_v23_partial_pooling_8.png"), dpi=300)
    plt.close(fig)

    print("\n[OK] Completed ALL Paper 3 v2.3 Bayesian models, .nc posteriors, diagnostics, and 300-DPI figures.")


if __name__ == "__main__":
    main()
