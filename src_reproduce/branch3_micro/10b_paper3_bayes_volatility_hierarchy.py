"""
VN-DARU Paper 3 (v2.3.6 Referee Overhaul) — Step 10b:
Complete Bayesian Volatility, Sector-Hierarchical, Temporal-Dependence, Threshold/Size LOO,
and Daily HAR-RV-X Contrasts Suite (Items A4, B1–B6, D5)
-------------------------------------------------------------------------------------------
Estimates all models strictly via Bayesian inference (PyMC NUTS 4 chains + Rubin 1981 block
Bayesian bootstrap + Student-t Mundlak Laplace grid checks), embeds SHA-256 input hashes in
every NetCDF `.nc` archive (`idata.attrs`), and prints the exact B2 Title-Selection Rule check.
"""

import hashlib
import json
import math
import os
import time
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
import xarray as xr
import arviz as az

SEED = 20261202


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def zstd(v) -> np.ndarray:
    a = np.asarray(v, dtype=float)
    s = np.nanstd(a, ddof=1)
    return (a - np.nanmean(a)) / (s if s > 0 else 1.0)


def winsorize_s(s: pd.Series, p: float = 0.01) -> pd.Series:
    valid = s.dropna()
    if len(valid) < 10:
        return s
    return s.clip(lower=valid.quantile(p), upper=valid.quantile(1.0 - p))


def eti95_str(samples: np.ndarray, fmt: str = "+.4f") -> str:
    lo, hi = np.percentile(samples, [2.5, 97.5])
    return f"[{format(lo, fmt)}, {format(hi, fmt)}]"


def fmt_p_dir(p: float) -> str:
    return ">0.999" if p > 0.999 else ("<0.001" if p < 0.001 else f"{p:.3f}")


def load_verified_v236_nc(model_id: str, post_dir: str, sha_attrs: dict[str, str]) -> az.InferenceData | None:
    nc_p = os.path.join(post_dir, f"{model_id}.nc")
    if os.path.isfile(nc_p) and os.path.getsize(nc_p) > 10000:
        try:
            id_c = az.from_netcdf(nc_p)
            if (
                id_c.attrs.get("script_ver") == "v2.3.6"
                and id_c.attrs.get("sha256_wk_clean85") == sha_attrs["sha256_wk_clean85"]
                and "posterior" in id_c.groups()
                and id_c.posterior.sizes.get("draw", 0) >= 1000
            ):
                print(f"  [CACHE HIT v2.3.6 SHA-VERIFIED] {model_id}.nc", flush=True)
                return id_c
        except Exception:
            pass
    return None


def sample_nuts(
    model: pm.Model,
    draws: int = 1000,
    tune: int = 1000,
    chains: int = 4,
    target_accept: float = 0.90,
    seed: int = SEED,
) -> az.InferenceData:
    t0 = time.time()
    idata = None
    with model:
        try:
            idata = pm.sample(
                draws=draws, tune=tune, chains=chains, cores=min(chains, 4),
                nuts_sampler="nutpie", target_accept=target_accept, save_warmup=False,
                random_seed=seed, progressbar=False,
            )
            n_div = int(idata.sample_stats["diverging"].values.sum())
            if n_div > 0:
                next_ta = min(0.985, max(target_accept + 0.015, 0.975))
                print(f"  [RETRY-1] {n_div} divergences at target_accept={target_accept}; retrying at {next_ta}...", flush=True)
                idata = pm.sample(
                    draws=max(draws, 1750), tune=max(tune, 1500), chains=chains, cores=min(chains, 4),
                    nuts_sampler="nutpie", target_accept=next_ta, save_warmup=False,
                    random_seed=seed + 11, progressbar=False,
                )
                n_div2 = int(idata.sample_stats["diverging"].values.sum())
                if n_div2 > 0:
                    print(f"  [RETRY-2] {n_div2} divergences at target_accept={next_ta}; retrying at 0.992...", flush=True)
                    idata = pm.sample(
                        draws=max(draws, 2000), tune=max(tune, 1750), chains=chains, cores=min(chains, 4),
                        nuts_sampler="nutpie", target_accept=0.992, save_warmup=False,
                        random_seed=seed + 29, progressbar=False,
                    )
        except Exception as e:
            print(f"  [WARN] nutpie fallback to PyMC default sampler: {e}", flush=True)
            idata = pm.sample(
                draws=draws, tune=tune, chains=chains, cores=min(chains, 4),
                target_accept=target_accept, random_seed=seed, progressbar=False,
            )
    print(f"  -> Sampled {chains}x{draws} draws in {time.time() - t0:.1f}s", flush=True)
    return idata


def attach_pooled_student_t_loglik(idata: az.InferenceData, y_obs: np.ndarray, X_mat: np.ndarray, fi: np.ndarray, wi: np.ndarray):
    """Exact C-vectorized pointwise Student-t log-likelihood `(chain, draw, obs_id)` for PSIS-LOO (`az.compare`)."""
    post = idata.posterior
    n_ch, n_dr = post.sizes["chain"], post.sizes["draw"]
    n_obs = len(y_obs)
    ll = np.empty((n_ch, n_dr, n_obs), dtype=np.float32)
    alpha_v = post["alpha"].values
    beta_v = post["beta"].values
    u_v = post["u"].values if "u" in post else (post["sd_u"].values[:, :, None] * post["u_raw"].values)
    w_v = post["w"].values if "w" in post else (post["sd_w"].values[:, :, None] * post["w_raw"].values)
    sig_v = post["sigma"].values
    nu_v = post["nu"].values
    for c_i in range(n_ch):
        for d0 in range(0, n_dr, 250):
            d1 = min(d0 + 250, n_dr)
            mu_blk = (
                alpha_v[c_i, d0:d1, None]
                + beta_v[c_i, d0:d1, :] @ X_mat.T
                + u_v[c_i, d0:d1, :][:, fi]
                + w_v[c_i, d0:d1, :][:, wi]
            )
            sg_blk = sig_v[c_i, d0:d1, None]
            nu_blk = nu_v[c_i, d0:d1, None]
            z_blk = (y_obs[None, :] - mu_blk) / sg_blk
            ll[c_i, d0:d1, :] = (stats.t.logpdf(z_blk, df=nu_blk) - np.log(sg_blk)).astype(np.float32)
    if "log_likelihood" in idata.groups():
        del idata["log_likelihood"]
    idata.add_groups({"log_likelihood": xr.Dataset({"y_obs": (("chain", "draw", "obs_id"), ll)})})


def save_nc_with_provenance(
    model_id: str,
    idata: az.InferenceData,
    var_names: list[str],
    post_dir: str,
    diag_rows: list[dict],
    sha_attrs: dict[str, str],
    formula_desc: str,
    coords: dict | None = None,
):
    summ = az.summary(idata, var_names=var_names, coords=coords)
    max_rhat = float(summ["r_hat"].max())
    min_bulk = float(summ["ess_bulk"].min())
    min_tail = float(summ["ess_tail"].min())
    n_div = int(idata.sample_stats["diverging"].values.sum()) if "diverging" in idata.sample_stats else 0

    for wg in ["warmup_posterior", "warmup_sample_stats", "log_likelihood"]:
        if wg in idata.groups():
            del idata[wg]

    idata.attrs["script_ver"] = "v2.3.6"
    idata.attrs["model_id"] = model_id
    idata.attrs["formula"] = formula_desc
    idata.attrs["random_seed"] = str(SEED)
    for k_s, v_s in sha_attrs.items():
        idata.attrs[k_s] = str(v_s)

    passes = int(max_rhat <= 1.01 and min_bulk >= 400 and min_tail >= 400 and n_div == 0)
    print(f"  [DIAG {model_id}] R-hat={max_rhat:.4f} | ESS_bulk={min_bulk:.0f} | ESS_tail={min_tail:.0f} | Div={n_div} | Gate={passes}", flush=True)
    assert passes == 1, f"MCMC Gate failed for {model_id}: Rhat={max_rhat}, ESS=({min_bulk},{min_tail}), Div={n_div}"

    nc_path = os.path.join(post_dir, f"{model_id}.nc")
    tmp_nc = nc_path + ".tmp"
    idata.to_netcdf(tmp_nc)
    os.replace(tmp_nc, nc_path)

    diag_rows.append({
        "Model_ID": model_id,
        "NetCDF_File": f"outputs/posteriors/{model_id}.nc",
        "Formula_Summary": formula_desc,
        "Chains_x_Draws": f"{idata.posterior.sizes['chain']} x {idata.posterior.sizes['draw']}",
        "Max_Rhat": round(max_rhat, 4),
        "Min_ESS_Bulk": int(round(min_bulk)),
        "Min_ESS_Tail": int(round(min_tail)),
        "Divergences": n_div,
        "Passes_Gate": passes,
    })


def fit_mundlak_student_laplace_weighted(
    y_vec: np.ndarray,
    X_mat: np.ndarray,
    D_ft: sp_sparse.csc_matrix,
    sig_f: float,
    sig_t: float,
    sigma0: float,
    nu0: float,
    n_f: int,
    n_t: int,
    obs_weights: np.ndarray | None = None,
    prior_sd: float = 0.5,
    max_iter: int = 8,
    return_cov_01: bool = False,
):
    """Exact (optionally Dirichlet-weighted) Student-t Mundlak MAP + Laplace Gaussian Hessian."""
    n_obs, k = X_mat.shape
    X_int = np.column_stack([np.ones(n_obs), X_mat])
    d_fix = 1 + k
    d_tot = d_fix + n_f + n_t

    p_diag = np.empty(d_tot, dtype=float)
    p_diag[0] = 1.0 / 4.0
    p_diag[1:d_fix] = 1.0 / (prior_sd ** 2)
    p_diag[d_fix:d_fix + n_f] = 1.0 / max(sig_f ** 2, 1e-6)
    p_diag[d_fix + n_f:] = 1.0 / max(sig_t ** 2, 1e-6)

    theta = np.zeros(d_tot, dtype=float)
    nu_s2 = nu0 * (sigma0 ** 2)
    wt_obs = np.ones(n_obs, dtype=float) if obs_weights is None else obs_weights

    for _ in range(max_iter):
        eta = X_int @ theta[:d_fix] + D_ft @ theta[d_fix:]
        r = y_vec - eta
        w = wt_obs * (nu0 + 1.0) / (nu_s2 + r * r)
        grad_lik_y = w * r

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

        grad = np.empty(d_tot, dtype=float)
        grad[:d_fix] = X_int.T @ grad_lik_y - p_diag[:d_fix] * theta[:d_fix]
        grad[d_fix:] = (D_ft.T @ grad_lik_y) - p_diag[d_fix:] * theta[d_fix:]

        step = np.linalg.solve(H, grad)
        theta += step
        if np.max(np.abs(step[:d_fix])) < 1e-6:
            break

    if obs_weights is not None and not return_cov_01:
        return float(theta[1]), 0.0

    eta = X_int @ theta[:d_fix] + D_ft @ theta[d_fix:]
    r = y_vec - eta
    w = wt_obs * (nu0 + 1.0) / (nu_s2 + r * r)
    WX = X_int * w[:, None]
    H = np.empty((d_tot, d_tot), dtype=float)
    H[:d_fix, :d_fix] = X_int.T @ WX
    H[:d_fix, d_fix:] = WX.T @ D_ft
    H[d_fix:, :d_fix] = H[:d_fix, d_fix:].T
    H[d_fix:, d_fix:] = (D_ft.T @ D_ft.multiply(w[:, None])).toarray()
    H[np.diag_indices(d_tot)] += p_diag

    e1 = np.zeros(d_tot)
    e1[1] = 1.0
    col1_inv = np.linalg.solve(H, e1)
    sd_b0 = math.sqrt(max(float(col1_inv[1]), 1e-12))
    return float(theta[1]), sd_b0


def summarize_draws(
    row_id: str,
    label: str,
    n_firms_str: str,
    n_obs: int,
    draws_sd: np.ndarray,
    phys_scale: float,
    unit_lbl: str = "pp",
    method_str: str = "NUTS (4x1,000)",
    is_log_vol: bool = False,
) -> dict:
    med = float(np.median(draws_sd))
    lo, hi = np.percentile(draws_sd, [2.5, 97.5])
    p_pos = float(np.mean(draws_sd > 0.0))
    p_neg = float(np.mean(draws_sd < 0.0))
    if is_log_vol:
        p_med = 100.0 * (math.exp(med * phys_scale) - 1.0)
        p_lo, p_hi = np.percentile(100.0 * (np.exp(draws_sd * phys_scale) - 1.0), [2.5, 97.5])
        phys_med_s = f"{p_med:+.2f}%"
        phys_eti_s = f"[{p_lo:+.2f}%, {p_hi:+.2f}%]"
    else:
        p_med = med * phys_scale
        p_lo, p_hi = lo * phys_scale, hi * phys_scale
        phys_med_s = f"{p_med:+.3f} {unit_lbl}"
        phys_eti_s = f"[{p_lo:+.3f}, {p_hi:+.3f}] {unit_lbl}"

    return {
        "Row": row_id,
        "Specification": label,
        "Firms_HighCap": n_firms_str,
        "N_Obs": n_obs,
        "Median_SD": round(med, 4),
        "ETI95_SD": f"[{lo:+.4f}, {hi:+.4f}]",
        "Physical_Median": phys_med_s,
        "Physical_ETI95": phys_eti_s,
        "P_gt_0": round(p_pos, 4),
        "P_gt_0_Display": fmt_p_dir(p_pos),
        "P_lt_0": round(p_neg, 4),
        "P_ROPE_005": round(float(np.mean(np.abs(draws_sd) < 0.05)), 4),
        "P_ROPE_010": round(float(np.mean(np.abs(draws_sd) < 0.10)), 4),
        "P_ROPE_020": round(float(np.mean(np.abs(draws_sd) < 0.20)), 4),
        "Estimation": method_str,
    }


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

    wk23_p = os.path.join(d2_dir, "release_public", "VN_DARU_v23_Weekly_308wks.csv")
    wk_clean_p = os.path.join(proc_b3, "VN_DARU_b3_cleaned_licensing_308wks.csv")
    mkt_p = os.path.join(d2_dir, "data", "processed", "weekly_market_benchmarks_2021_2026.csv")
    f85_p = os.path.join(proc_b3, "firm_exposure_v22_85.csv")
    q_raw_p = os.path.join(b3_dir, "data", "raw", "firms_quarterly_vas_2020_2026.csv")
    d_raw_p = os.path.join(b3_dir, "data", "raw", "firms_daily_ohlcv_2021_2026.csv")
    stat_cal_p = os.path.join(d2_dir, "outputs", "tables", "tab_statutory_calendar_official.csv")

    sha_attrs = {
        "sha256_wk23_release": sha256_file(wk23_p),
        "sha256_wk_clean85": sha256_file(wk_clean_p),
        "sha256_f85": sha256_file(f85_p),
        "sha256_q_vas": sha256_file(q_raw_p),
        "sha256_d_ohlcv": sha256_file(d_raw_p),
    }

    wk23 = pd.read_csv(wk23_p)
    wk_clean = pd.read_csv(wk_clean_p)
    mkt = pd.read_csv(mkt_p)
    f85 = pd.read_csv(f85_p)
    f85_audit = pd.read_csv(os.path.join(out_tab, "tab_b3_v23_firm_85_asof_audit.csv"))
    q_raw = pd.read_csv(q_raw_p)
    d_raw = pd.read_csv(d_raw_p)
    stat_cal = pd.read_csv(stat_cal_p)

    # Merge exact v2.3.5 release column names + cleaned dictionary series (Fixes A4!)
    wk_all = wk23[["week", "VN_DARU", "VN_DARU_ME_experimental", "SUB_licensing_Exo", "SUB_licensing_U_Exo", "SUB_licensing_Exo_ME_experimental", "SUB_aml_fatf"]].merge(
        wk_clean[["week", "SUB_licensing_Exo_HCMFix", "SUB_licensing_Exo_Clean85", "SUB_licensing_U_Exo_Clean85", "n_lic_exo_clean85", "n_lic_exo_v235_590"]],
        on="week", how="inner",
    ).merge(mkt[["week", "vnindex_rv", "vnindex_lvol", "btc_rv_cc"]], on="week", how="left")

    # =========================================================================
    # 1. POINT-IN-TIME `merge_asof` PANEL CONSTRUCTION (`N = 25,479`)
    # =========================================================================
    d_raw["dt"] = pd.to_datetime(d_raw["date"])
    d_raw = d_raw.sort_values(["ticker", "dt"]).reset_index(drop=True)
    d_raw["ret"] = d_raw.groupby("ticker")["close"].transform(lambda s: np.log(s / s.shift(1)))
    hl = np.log((d_raw["high"] / d_raw["low"]).clip(lower=1.0))
    d_raw["pk_var"] = np.where(hl > 0, (hl ** 2) / (4.0 * np.log(2.0)), d_raw["ret"] ** 2)
    d_raw["week"] = (d_raw["dt"] - pd.to_timedelta(d_raw["dt"].dt.weekday, unit="D")).dt.strftime("%Y-%m-%d")
    d_raw["yq"] = d_raw["dt"].dt.year.astype(str) + "Q" + d_raw["dt"].dt.quarter.astype(str)

    q_work = q_raw.sort_values(["ticker", "year", "quarter"]).reset_index(drop=True)
    q_work["ln_assets"] = np.log(q_work["total_assets"] / 1e9)
    q_work["equity_pct"] = winsorize_s(100.0 * q_work["owners_equity"] / q_work["total_assets"])
    q_work["roa_ann_pct"] = winsorize_s(400.0 * q_work["net_profit_q"] / q_work["total_assets"])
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

    f85 = f85.merge(f85_audit[["ticker", "ln_eq_strict_pre_nov18", "strict_pre_nov18_eq_bn", "strict_pre_nov18_charter_bn", "strict_pre_nov18_prof4q_bn"]], on="ticker", how="left")
    fw_pit = fw_pit.merge(wk_all, on="week", how="inner").merge(f85, on=["ticker", "sector_group"], how="left")
    fw_clean = fw_pit.dropna(subset=["rv_pct", "rv_lag1", "pit_ln_assets", "pit_equity_pct", "pit_roa_ann_pct", "vnindex_rv"]).copy().sort_values(["ticker", "week"]).reset_index(drop=True)

    assert len(fw_clean) == 25479, f"Expected N=25,479, got {len(fw_clean)}"
    sd_rv_pct = float(fw_clean["rv_pct"].std(ddof=1))
    sd_log_vol = float(fw_clean["log_vol"].std(ddof=1))
    print(f"[PANEL LOCK] N = {len(fw_clean):,d} firm-weeks | 1 SD weekly Parkinson RV = {sd_rv_pct:.4f} pp | 1 SD log vol = {sd_log_vol:.4f}")

    fw_clean["y_rv_z"] = zstd(fw_clean["rv_pct"].values)
    fw_clean["y_lnrv_z"] = zstd(fw_clean["ln_rv"].values)
    fw_clean["y_vol_z"] = zstd(fw_clean["log_vol"].values)

    for raw_c, z_c in [
        ("rv_lag1", "z_rv_lag1"), ("lvol_lag1", "z_lvol_lag1"),
        ("pit_ln_assets", "z_pit_assets"), ("pit_equity_pct", "z_pit_eq"), ("pit_roa_ann_pct", "z_pit_roa"),
    ]:
        fw_clean[z_c] = zstd(fw_clean[raw_c].values)

    for z_c in ["z_pit_assets", "z_pit_eq", "z_pit_roa"]:
        fw_clean[f"{z_c}_fm"] = zstd(fw_clean.groupby("ticker")[z_c].transform("mean").values)

    fw_clean["beta_vni_rv"] = zstd((fw_clean["beta_pre2025"] * fw_clean["vnindex_rv"]).values)
    fw_clean["beta_vni_vol"] = zstd((fw_clean["beta_pre2025"] * fw_clean["vnindex_lvol"].fillna(fw_clean["vnindex_lvol"].median())).values)

    # Unambiguous standardized predictors matching v2.3.5 column names (Fixes A4!)
    fw_clean["z_lic_obs_v235"] = zstd(fw_clean["SUB_licensing_Exo"].values)
    fw_clean["z_lic_obs_clean85"] = zstd(fw_clean["SUB_licensing_Exo_Clean85"].values)
    fw_clean["z_lic_obs_hcmfix"] = zstd(fw_clean["SUB_licensing_Exo_HCMFix"].values)
    fw_clean["z_lic_u_clean85"] = zstd(fw_clean["SUB_licensing_U_Exo_Clean85"].values)
    fw_clean["z_lic_me_exp"] = zstd(fw_clean["SUB_licensing_Exo_ME_experimental"].values)
    fw_clean["z_vn_daru_obs"] = zstd(fw_clean["VN_DARU"].values)

    # Continuous log equity (strictly pre-Nov 18 `ln_eq_strict_pre_nov18`, standardized across eligible sectors & overall)
    f85["is_elig"] = f85["sector_group"].isin(["BANK", "BROKERAGE", "TECH"]).astype(float)
    r_corr_all85 = float(stats.pearsonr(f85["Expected_Exposure"], f85["ln_eq_strict_pre_nov18"])[0])
    f67 = f85[f85["is_elig"] == 1]
    r_corr_elig67 = float(stats.pearsonr(f67["Expected_Exposure"], f67["ln_eq_strict_pre_nov18"])[0])
    sec_eq_means = f85.groupby("sector_group")["ln_eq_strict_pre_nov18"].mean().to_dict()
    cont_within_map = {
        r["ticker"]: (r["ln_eq_strict_pre_nov18"] - sec_eq_means[r["sector_group"]]) if r["sector_group"] in ("BANK", "BROKERAGE", "TECH") else 0.0
        for _, r in f85.iterrows()
    }
    cont_elig_std_map = {
        r["ticker"]: ((r["ln_eq_strict_pre_nov18"] - float(f67["ln_eq_strict_pre_nov18"].mean())) / float(f67["ln_eq_strict_pre_nov18"].std(ddof=1))) if r["sector_group"] in ("BANK", "BROKERAGE", "TECH") else 0.0
        for _, r in f85.iterrows()
    }
    fw_clean["cont_eq_within_z"] = zstd(fw_clean["ticker"].map(cont_within_map).values)
    fw_clean["cont_eq_elig_z"] = fw_clean["ticker"].map(cont_elig_std_map).to_numpy(dtype=float)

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

    firms_uniq, f_idx = np.unique(fw_clean["ticker"].values, return_inverse=True)
    weeks_uniq, w_idx = np.unique(fw_clean["week"].values, return_inverse=True)
    nf, nw = len(firms_uniq), len(weeks_uniq)
    sec_map_4 = {"CONTROL": 0, "BANK": 1, "BROKERAGE": 2, "TECH": 3}
    sec_idx = fw_clean["sector_group"].map(sec_map_4).to_numpy(dtype=int)
    cap_vec = fw_clean["Expected_Exposure"].to_numpy(dtype=float)
    y_rv = np.ascontiguousarray(fw_clean["y_rv_z"].to_numpy(), dtype=np.float64)
    X_ctrl = np.ascontiguousarray(fw_clean[mundlak_ctrls].to_numpy(), dtype=np.float64)

    diag_rows = []
    lineage_rows = []
    main_table_rows = []

    def build_pooled_mundlak_model(y_obs: np.ndarray, X_focal_and_ctrl: np.ndarray, fi: np.ndarray, wi: np.ndarray, n_f_m: int, n_w_m: int, prior_sd: float = 0.5):
        with pm.Model() as m:
            alpha = pm.Normal("alpha", 0.0, 2.0)
            beta = pm.Normal("beta", 0.0, prior_sd, shape=X_focal_and_ctrl.shape[1])
            sd_u = pm.HalfNormal("sd_u", 0.5)
            u = pm.Normal("u", 0.0, sd_u, shape=n_f_m)
            sd_w = pm.HalfNormal("sd_w", 0.5)
            w = pm.Normal("w", 0.0, sd_w, shape=n_w_m)
            sigma = pm.HalfNormal("sigma", 1.0)
            nu = pm.Deterministic("nu", 2.0 + pm.Gamma("nu_m2", alpha=2.0, beta=0.1))
            mu = alpha + pt.dot(X_focal_and_ctrl, beta) + u[fi] + w[wi]
            pm.StudentT("y_obs", nu=nu, mu=mu, sigma=sigma, observed=y_obs)
        return m

    # =========================================================================
    # 2. ITEM B1: PRIMARY POOLED NUTS ON OBSERVED LICENSING COVERAGE (CLEAN85 & RELEASE v2.3.5)
    # =========================================================================
    print("\n=== STEP B1: PRIMARY POOLED NUTS ON OBSERVED LICENSING COVERAGE ===")
    z_clean = fw_clean["z_lic_obs_clean85"].to_numpy(dtype=np.float64)
    z_v235 = fw_clean["z_lic_obs_v235"].to_numpy(dtype=np.float64)
    z_me = fw_clean["z_lic_me_exp"].to_numpy(dtype=np.float64)

    # Row 1 (Clean85 repaired dictionary)
    X_b1_clean = np.column_stack([z_clean * cap_vec, X_ctrl])
    id_b1_clean = load_verified_v236_nc("p3_b1_obs_clean85", post_dir, sha_attrs)
    if id_b1_clean is None:
        m_b1_clean = build_pooled_mundlak_model(y_rv, X_b1_clean, f_idx, w_idx, nf, nw)
        id_b1_clean = sample_nuts(m_b1_clean, draws=1000, tune=1000, target_accept=0.90)
    save_nc_with_provenance(
        "p3_b1_obs_clean85", id_b1_clean, ["beta", "sd_u", "sd_w", "sigma", "nu"], post_dir, diag_rows, sha_attrs,
        "y_rv_z ~ z(SUB_licensing_Exo_Clean85)*Cap + Mundlak_Ctrls + (1|firm) + (1|week), Student-t",
        coords={"beta_dim_0": [0]},
    )
    b_b1_clean = id_b1_clean.posterior["beta"].values[:, :, 0].ravel()

    # Row 1_v235 (Release v2.3.5 column `SUB_licensing_Exo` directly, full NUTS!)
    X_b1_v235 = np.column_stack([z_v235 * cap_vec, X_ctrl])
    id_b1_v235 = load_verified_v236_nc("p3_b1_obs_v235", post_dir, sha_attrs)
    if id_b1_v235 is None:
        m_b1_v235 = build_pooled_mundlak_model(y_rv, X_b1_v235, f_idx, w_idx, nf, nw)
        id_b1_v235 = sample_nuts(m_b1_v235, draws=1000, tune=1000, target_accept=0.90)
    save_nc_with_provenance(
        "p3_b1_obs_v235", id_b1_v235, ["beta", "sd_u", "sd_w", "sigma", "nu"], post_dir, diag_rows, sha_attrs,
        "y_rv_z ~ z(SUB_licensing_Exo_v235)*Cap + Mundlak_Ctrls + (1|firm) + (1|week), Student-t",
        coords={"beta_dim_0": [0]},
    )
    b_b1_v235 = id_b1_v235.posterior["beta"].values[:, :, 0].ravel()

    # Posterior Predictive Check (PPC) on `m_b1_clean` (B1, P81: right tail P95/P99, kurtosis, skewness)
    rng_ppc = np.random.default_rng(SEED + 99)
    post_cl = id_b1_clean.posterior
    n_ppc = 200
    ch_draws = post_cl["alpha"].values.size
    ppc_idx = rng_ppc.choice(ch_draws, size=n_ppc, replace=False)
    alpha_f = post_cl["alpha"].values.ravel()
    beta_f = post_cl["beta"].values.reshape(ch_draws, -1)
    u_f = (post_cl["u"].values if "u" in post_cl else (post_cl["sd_u"].values[:, :, None] * post_cl["u_raw"].values)).reshape(ch_draws, nf)
    w_f = (post_cl["w"].values if "w" in post_cl else (post_cl["sd_w"].values[:, :, None] * post_cl["w_raw"].values)).reshape(ch_draws, nw)
    sig_f_p = post_cl["sigma"].values.ravel()
    nu_f_p = post_cl["nu"].values.ravel()

    ppc_p95, ppc_p99, ppc_kurt, ppc_skew, ppc_iqr = [], [], [], [], []
    y_rep_keep = []
    for k_d, di in enumerate(ppc_idx):
        mu_d = alpha_f[di] + X_b1_clean @ beta_f[di] + u_f[di, f_idx] + w_f[di, w_idx]
        y_rep = mu_d + sig_f_p[di] * rng_ppc.standard_t(df=nu_f_p[di], size=len(y_rv))
        ppc_p95.append(float(np.percentile(y_rep, 95)))
        ppc_p99.append(float(np.percentile(y_rep, 99)))
        ppc_iqr.append(float(np.percentile(y_rep, 75) - np.percentile(y_rep, 25)))
        ppc_skew.append(float(stats.skew(y_rep)))
        ppc_kurt.append(float(stats.kurtosis(y_rep, fisher=True)))
        if k_d < 25:
            y_rep_keep.append(y_rep)

    df_ppc = pd.DataFrame([
        {"Statistic": "Interquartile Range (P75 - P25, SD)", "Observed": round(float(np.percentile(y_rv, 75) - np.percentile(y_rv, 25)), 3), "PPC_Median": round(float(np.median(ppc_iqr)), 3), "PPC_ETI95": eti95_str(np.array(ppc_iqr), ".3f")},
        {"Statistic": "Right Tail 95th Percentile (P95, SD)", "Observed": round(float(np.percentile(y_rv, 95)), 3), "PPC_Median": round(float(np.median(ppc_p95)), 3), "PPC_ETI95": eti95_str(np.array(ppc_p95), ".3f")},
        {"Statistic": "Extreme Right Tail 99th Percentile (P99, SD)", "Observed": round(float(np.percentile(y_rv, 99)), 3), "PPC_Median": round(float(np.median(ppc_p99)), 3), "PPC_ETI95": eti95_str(np.array(ppc_p99), ".3f")},
        {"Statistic": "Sample Skewness", "Observed": round(float(stats.skew(y_rv)), 3), "PPC_Median": round(float(np.median(ppc_skew)), 3), "PPC_ETI95": eti95_str(np.array(ppc_skew), ".3f")},
        {"Statistic": "Excess Kurtosis (Student-t heavy tails, median nu = " + f"{np.median(nu_f_p):.2f})", "Observed": round(float(stats.kurtosis(y_rv, fisher=True)), 3), "PPC_Median": round(float(np.median(ppc_kurt)), 3), "PPC_ETI95": eti95_str(np.array(ppc_kurt), ".3f")},
    ])
    df_ppc.to_csv(os.path.join(out_tab, "tab_b3_v23_ppc_volatility_summary.csv"), index=False)

    # Exact Laplace check on `X_b1_clean` and `X_b1_v235`
    hat_sd_u = float(np.median(post_cl["sd_u"].values))
    hat_sd_w = float(np.median(post_cl["sd_w"].values))
    hat_sigma = float(np.median(post_cl["sigma"].values))
    hat_nu = float(np.median(post_cl["nu"].values))
    rows_sp = np.arange(len(y_rv))
    D_ft = sp_sparse.csc_matrix(
        (np.ones(2 * len(y_rv)), (np.concatenate([rows_sp, rows_sp]), np.concatenate([f_idx, nf + w_idx]))),
        shape=(len(y_rv), nf + nw),
    )
    lap_med_cl, lap_sd_cl = fit_mundlak_student_laplace_weighted(y_rv, X_b1_clean, D_ft, hat_sd_u, hat_sd_w, hat_sigma, hat_nu, nf, nw)
    lap_med_v235, lap_sd_v235 = fit_mundlak_student_laplace_weighted(y_rv, X_b1_v235, D_ft, hat_sd_u, hat_sd_w, hat_sigma, hat_nu, nf, nw)

    pd.DataFrame([
        {
            "Series": "Observed Licensing Coverage (Repaired Full-Text Clean85)",
            "NUTS_Median": round(float(np.median(b_b1_clean)), 4),
            "NUTS_SD": round(float(np.std(b_b1_clean, ddof=1)), 4),
            "NUTS_ETI95": eti95_str(b_b1_clean),
            "Laplace_Median": round(lap_med_cl, 4),
            "Laplace_SD": round(lap_sd_cl, 4),
            "Laplace_ETI95": f"[{lap_med_cl - 1.96*lap_sd_cl:+.4f}, {lap_med_cl + 1.96*lap_sd_cl:+.4f}]",
            "SD_Ratio_Laplace_to_NUTS": round(lap_sd_cl / float(np.std(b_b1_clean, ddof=1)), 3),
        },
        {
            "Series": "Observed Licensing Coverage (Release v2.3.5 SUB_licensing_Exo)",
            "NUTS_Median": round(float(np.median(b_b1_v235)), 4),
            "NUTS_SD": round(float(np.std(b_b1_v235, ddof=1)), 4),
            "NUTS_ETI95": eti95_str(b_b1_v235),
            "Laplace_Median": round(lap_med_v235, 4),
            "Laplace_SD": round(lap_sd_v235, 4),
            "Laplace_ETI95": f"[{lap_med_v235 - 1.96*lap_sd_v235:+.4f}, {lap_med_v235 + 1.96*lap_sd_v235:+.4f}]",
            "SD_Ratio_Laplace_to_NUTS": round(lap_sd_v235 / float(np.std(b_b1_v235, ddof=1)), 3),
        },
    ]).to_csv(os.path.join(out_tab, "tab_b3_v23_laplace_vs_nuts_check.csv"), index=False)

    # =========================================================================
    # 3. ITEM B2: SECTOR-HIERARCHICAL MODEL (EXACT SPEC FROM P197!) + SUBSAMPLES
    # =========================================================================
    print("\n=== STEP B2: SECTOR-HIERARCHICAL MODEL (DECISIVE FOR PAPER TITLE!) ===")

    def fit_sector_hier_p197(z_vec: np.ndarray, save_id: str, label_tag: str):
        coords = {
            "sec3": ["bank", "brokerage", "tech"],
            "firm": firms_uniq.tolist(),
            "week": weeks_uniq.tolist(),
            "ctrl": mundlak_ctrls,
        }
        with pm.Model(coords=coords) as m_sec:
            # Exact orthogonal Helmert parameterization of:
            #   mu_b ~ Normal(0, 0.5), tau_b ~ HalfNormal(0.25), beta_s | mu_b, tau_b ~ Normal(mu_b, tau_b^2)
            tau_b = pm.HalfNormal("tau_b", 0.25)
            b_bar = pm.Normal("b_bar", 0.0, pt.sqrt(0.25 + (tau_b ** 2) / 3.0))
            c_raw = pm.Normal("c_raw", 0.0, 1.0, shape=2)
            c1 = tau_b * c_raw[0]
            c2 = tau_b * c_raw[1]
            s2, s6, s23 = math.sqrt(2.0), math.sqrt(6.0), math.sqrt(2.0 / 3.0)
            beta3 = pm.Deterministic(
                "beta",
                pt.stack([b_bar - c1 / s2 - c2 / s6, b_bar + c1 / s2 - c2 / s6, b_bar + s23 * c2]),
                dims="sec3",
            )
            z_mu = pm.Normal("z_mu", 0.0, 1.0)
            denom = 0.75 + tau_b ** 2
            mu_b = pm.Deterministic("mu_b", (0.75 / denom) * b_bar + (0.5 * tau_b / pt.sqrt(denom)) * z_mu)
            beta = pt.concatenate([pt.zeros(1), beta3])  # control = 0

            gamma3 = pm.Normal("gamma", 0.0, 0.5, dims="sec3")
            gamma = pt.concatenate([pt.zeros(1), gamma3])  # control = 0

            sd_u = pm.HalfNormal("sd_u", 0.5)
            u = pm.Normal("u", 0.0, sd_u, dims="firm")
            sd_v = pm.HalfNormal("sd_v", 0.25)
            v_raw = pm.Normal("v_raw", 0.0, 1.0, dims="firm")

            sd_w = pm.HalfNormal("sd_w", 0.5)
            w = pm.Normal("w", 0.0, sd_w, dims="week")

            alpha = pm.Normal("alpha", 0.0, 2.0)
            delta = pm.Normal("delta", 0.0, 0.5, dims="ctrl")

            mu = (
                alpha + u[f_idx] + w[w_idx]
                + (gamma[sec_idx] + sd_v * v_raw[f_idx]) * z_vec
                + beta[sec_idx] * (z_vec * cap_vec)
                + pt.dot(X_ctrl, delta)
            )
            sigma = pm.HalfNormal("sigma", 1.0)
            nu = pm.Deterministic("nu", 2.0 + pm.Gamma("nu_m2", 2.0, 0.1))
            pm.StudentT("y_obs", nu=nu, mu=mu, sigma=sigma, observed=y_rv)

        id_s = load_verified_v236_nc(save_id, post_dir, sha_attrs)
        if id_s is None:
            id_s = sample_nuts(m_sec, draws=1750, tune=1500, target_accept=0.975)
        save_nc_with_provenance(
            save_id, id_s, ["mu_b", "beta", "gamma", "sd_u", "sd_v", "sd_w", "sigma", "nu"],
            post_dir, diag_rows, sha_attrs,
            f"Sector-hierarchical P197 ({label_tag}): y ~ gamma_s*z + beta_s*(z*Cap) + (1+z|firm) + (1|week) + Mundlak",
        )
        return id_s

    id_sec_clean = fit_sector_hier_p197(z_clean, "p3_b2_sector_hier", "Clean85")

    ps_cl = id_sec_clean.posterior
    mu_b_s = ps_cl["mu_b"].values.ravel()
    tau_b_s = ps_cl["tau_b"].values.ravel()
    b_bank_s = ps_cl["beta"].sel(sec3="bank").values.ravel()
    b_brok_s = ps_cl["beta"].sel(sec3="brokerage").values.ravel()
    b_tech_s = ps_cl["beta"].sel(sec3="tech").values.ravel()
    g_bank_s = ps_cl["gamma"].sel(sec3="bank").values.ravel()
    g_brok_s = ps_cl["gamma"].sel(sec3="brokerage").values.ravel()
    g_tech_s = ps_cl["gamma"].sel(sec3="tech").values.ravel()
    diff_tech_bank = b_tech_s - b_bank_s
    diff_tech_brok = b_tech_s - b_brok_s

    p_dir_bank = max(float(np.mean(b_bank_s > 0)), float(np.mean(b_bank_s < 0)))
    p_dir_brok = max(float(np.mean(b_brok_s > 0)), float(np.mean(b_brok_s < 0)))
    print(f"\n  [TITLE DECISION GATE B2 - Clean85]")
    print(f"    mu_b          = {np.median(mu_b_s):+.4f} {eti95_str(mu_b_s)} | P(>0)={np.mean(mu_b_s>0):.4f}")
    print(f"    tau_b         = {np.median(tau_b_s):.4f} {eti95_str(tau_b_s, '.4f')}")
    print(f"    beta_bank     = {np.median(b_bank_s):+.4f} {eti95_str(b_bank_s)} | P(>0)={np.mean(b_bank_s>0):.4f} | P(dir)={p_dir_bank:.4f}")
    print(f"    beta_broker   = {np.median(b_brok_s):+.4f} {eti95_str(b_brok_s)} | P(>0)={np.mean(b_brok_s>0):.4f} | P(dir)={p_dir_brok:.4f}")
    print(f"    beta_tech     = {np.median(b_tech_s):+.4f} {eti95_str(b_tech_s)} | P(>0)={np.mean(b_tech_s>0):.4f}")
    print(f"    tech - bank   = {np.median(diff_tech_bank):+.4f} {eti95_str(diff_tech_bank)} | P(>0)={np.mean(diff_tech_bank>0):.4f}")
    print(f"    tech - brok   = {np.median(diff_tech_brok):+.4f} {eti95_str(diff_tech_brok)} | P(>0)={np.mean(diff_tech_brok>0):.4f}")

    # Companion B2 models: (a) Exclude Tech (N=73 firms, 25 high-cap), (b) Banks Only (27), (c) Brokerages Only (28), (d) Sector x Week RE
    # (a1) Exclude Tech — pooled Mundlak (matching Row 1 structure so reader sees exact effect of dropping 12 tech firms!)
    sub_notech = fw_clean[fw_clean["sector_group"] != "TECH"].copy().reset_index(drop=True)
    _, fi_nt = np.unique(sub_notech["ticker"].values, return_inverse=True)
    _, wi_nt = np.unique(sub_notech["week"].values, return_inverse=True)
    z_nt = sub_notech["z_lic_obs_clean85"].to_numpy(dtype=np.float64)
    cap_nt = sub_notech["Expected_Exposure"].to_numpy(dtype=np.float64)
    X_nt = np.column_stack([z_nt * cap_nt, sub_notech[mundlak_ctrls].to_numpy(dtype=np.float64)])
    m_nt = build_pooled_mundlak_model(sub_notech["y_rv_z"].to_numpy(dtype=np.float64), X_nt, fi_nt, wi_nt, int(fi_nt.max() + 1), int(wi_nt.max() + 1))
    id_nt = load_verified_v236_nc("p3_b2_no_tech", post_dir, sha_attrs)
    if id_nt is None:
        id_nt = sample_nuts(m_nt, draws=1000, tune=1000, target_accept=0.90)
    save_nc_with_provenance(
        "p3_b2_no_tech", id_nt, ["beta", "sd_u", "sd_w", "sigma", "nu"], post_dir, diag_rows, sha_attrs,
        "Exclude Tech (73 firms, 25 high-cap): y_rv_z ~ z_clean85*Cap + Mundlak + (1|firm) + (1|week)",
        coords={"beta_dim_0": [0]},
    )
    b_no_tech_mundlak = id_nt.posterior["beta"].values[:, :, 0].ravel()

    # (a2) Exclude Tech WITH sector slopes + firm random slopes `(1 + z | firm)`
    sec_nt_map = {"CONTROL": 0, "BANK": 1, "BROKERAGE": 2}
    si_nt = sub_notech["sector_group"].map(sec_nt_map).to_numpy(dtype=int)
    with pm.Model() as m_nt_rs:
        alpha = pm.Normal("alpha", 0.0, 2.0)
        beta_cap = pm.Normal("beta_cap", 0.0, 0.5)
        g2 = pm.Normal("gamma2", 0.0, 0.5, shape=2)
        g_vec = pt.concatenate([pt.zeros(1), g2])
        sd_u = pm.HalfNormal("sd_u", 0.5)
        u = pm.Normal("u", 0.0, sd_u, shape=int(fi_nt.max() + 1))
        sd_v = pm.HalfNormal("sd_v", 0.25)
        v_r = pm.Normal("v_r", 0.0, 1.0, shape=int(fi_nt.max() + 1))
        sd_w = pm.HalfNormal("sd_w", 0.5)
        w = pm.Normal("w", 0.0, sd_w, shape=int(wi_nt.max() + 1))
        delta = pm.Normal("delta", 0.0, 0.5, shape=len(mundlak_ctrls))
        sigma = pm.HalfNormal("sigma", 1.0)
        nu = pm.Deterministic("nu", 2.0 + pm.Gamma("nu_m2", 2.0, 0.1))
        mu = alpha + u[fi_nt] + w[wi_nt] + (g_vec[si_nt] + sd_v * v_r[fi_nt]) * z_nt + beta_cap * (z_nt * cap_nt) + pt.dot(sub_notech[mundlak_ctrls].to_numpy(dtype=np.float64), delta)
        pm.StudentT("y_obs", nu=nu, mu=mu, sigma=sigma, observed=sub_notech["y_rv_z"].to_numpy(dtype=np.float64))
    id_nt_rs = sample_nuts(m_nt_rs, draws=1500, tune=1250, target_accept=0.96)
    b_no_tech_rslope = id_nt_rs.posterior["beta_cap"].values.ravel()

    # (b) Banks Only (27 firms, 18 high-cap) & (c) Brokerages Only (28 firms, 7 high-cap) — with `(1 + z | firm) + (1 | week)`
    def fit_single_sector_rslope(sec_name: str, save_id: str):
        sub_s = fw_clean[fw_clean["sector_group"] == sec_name].copy().reset_index(drop=True)
        _, fi_s = np.unique(sub_s["ticker"].values, return_inverse=True)
        _, wi_s = np.unique(sub_s["week"].values, return_inverse=True)
        zs = sub_s["z_lic_obs_clean85"].to_numpy(dtype=np.float64)
        cs = sub_s["Expected_Exposure"].to_numpy(dtype=np.float64)
        Xs = sub_s[mundlak_ctrls].to_numpy(dtype=np.float64)
        ys = sub_s["y_rv_z"].to_numpy(dtype=np.float64)
        nfs, nws = int(fi_s.max() + 1), int(wi_s.max() + 1)
        with pm.Model() as ms:
            alpha = pm.Normal("alpha", 0.0, 2.0)
            beta_cap = pm.Normal("beta_cap", 0.0, 0.5)
            sd_u = pm.HalfNormal("sd_u", 0.5)
            u = pm.Normal("u", 0.0, sd_u, shape=nfs)
            sd_v = pm.HalfNormal("sd_v", 0.25)
            v_r = pm.Normal("v_r", 0.0, 1.0, shape=nfs)
            sd_w = pm.HalfNormal("sd_w", 0.5)
            w = pm.Normal("w", 0.0, sd_w, shape=nws)
            delta = pm.Normal("delta", 0.0, 0.5, shape=Xs.shape[1])
            sigma = pm.HalfNormal("sigma", 1.0)
            nu = pm.Deterministic("nu", 2.0 + pm.Gamma("nu_m2", 2.0, 0.1))
            mu = alpha + u[fi_s] + w[wi_s] + sd_v * v_r[fi_s] * zs + beta_cap * (zs * cs) + pt.dot(Xs, delta)
            pm.StudentT("y_obs", nu=nu, mu=mu, sigma=sigma, observed=ys)
        id_sub = load_verified_v236_nc(save_id, post_dir, sha_attrs)
        if id_sub is None:
            id_sub = sample_nuts(ms, draws=1500, tune=1500, target_accept=0.965)
        save_nc_with_provenance(
            save_id, id_sub, ["beta_cap", "sd_u", "sd_v", "sd_w", "sigma", "nu"], post_dir, diag_rows, sha_attrs,
            f"Single-sector {sec_name} subsample: y ~ beta_cap*(z*Cap) + (1+z|firm) + (1|week) + Mundlak",
        )
        return id_sub, len(sub_s)

    id_bk_only, n_bk_only = fit_single_sector_rslope("BANK", "p3_b2_banks_only")
    id_br_only, n_br_only = fit_single_sector_rslope("BROKERAGE", "p3_b2_brok_only")
    id_tc_only, n_tc_only = fit_single_sector_rslope("TECH", "p3_b2_tech_only")

    # (d) Sector-Hierarchical Model Replacing `w_t` with `sector x week` Random Effects (`P86`)
    _, sw_idx = np.unique(fw_clean["sector_group"] + "_" + fw_clean["week"], return_inverse=True)
    n_sw = int(sw_idx.max() + 1)
    coords_sw = {"sec3": ["bank", "brokerage", "tech"], "firm": firms_uniq.tolist(), "ctrl": mundlak_ctrls}
    with pm.Model(coords=coords_sw) as m_sec_sw:
        tau_b = pm.HalfNormal("tau_b", 0.25)
        b_bar = pm.Normal("b_bar", 0.0, pt.sqrt(0.25 + (tau_b ** 2) / 3.0))
        c_raw = pm.Normal("c_raw", 0.0, 1.0, shape=2)
        c1 = tau_b * c_raw[0]
        c2 = tau_b * c_raw[1]
        s2, s6, s23 = math.sqrt(2.0), math.sqrt(6.0), math.sqrt(2.0 / 3.0)
        beta3 = pm.Deterministic(
            "beta",
            pt.stack([b_bar - c1 / s2 - c2 / s6, b_bar + c1 / s2 - c2 / s6, b_bar + s23 * c2]),
            dims="sec3",
        )
        z_mu = pm.Normal("z_mu", 0.0, 1.0)
        denom = 0.75 + tau_b ** 2
        mu_b = pm.Deterministic("mu_b", (0.75 / denom) * b_bar + (0.5 * tau_b / pt.sqrt(denom)) * z_mu)
        beta = pt.concatenate([pt.zeros(1), beta3])

        sd_u = pm.HalfNormal("sd_u", 0.5)
        u = pm.Normal("u", 0.0, sd_u, dims="firm")
        sd_v = pm.HalfNormal("sd_v", 0.25)
        v_r = pm.Normal("v_r", 0.0, 1.0, dims="firm")

        sd_sw = pm.HalfNormal("sd_sw", 0.5)
        sw = pm.Normal("sw", 0.0, sd_sw, shape=n_sw)

        alpha = pm.Normal("alpha", 0.0, 2.0)
        delta = pm.Normal("delta", 0.0, 0.5, dims="ctrl")

        mu = alpha + u[f_idx] + sw[sw_idx] + sd_v * v_r[f_idx] * z_clean + beta[sec_idx] * (z_clean * cap_vec) + pt.dot(X_ctrl, delta)
        sigma = pm.HalfNormal("sigma", 1.0)
        nu = pm.Deterministic("nu", 2.0 + pm.Gamma("nu_m2", 2.0, 0.1))
        pm.StudentT("y_obs", nu=nu, mu=mu, sigma=sigma, observed=y_rv)

    id_sec_sw = load_verified_v236_nc("p3_b2_sector_week_re", post_dir, sha_attrs)
    if id_sec_sw is None:
        id_sec_sw = sample_nuts(m_sec_sw, draws=1750, tune=1500, target_accept=0.975)
    save_nc_with_provenance(
        "p3_b2_sector_week_re", id_sec_sw, ["mu_b", "beta", "sd_u", "sd_v", "sd_sw", "sigma", "nu"],
        post_dir, diag_rows, sha_attrs,
        "Sector-hierarchical with (1|sector:week) RE + (1+z|firm)",
    )

    # Save comprehensive B2 sector decomposition table (`tab_b3_v23_sector_hierarchy_bayes.csv`)
    sec_rows = [
        summarize_draws("B2.1", "Sector-Hierarchical Hyper-Mean mu_beta (Clean85)", "85 (28)", len(fw_clean), mu_b_s, sd_rv_pct),
        summarize_draws("B2.2", "Sector-Hierarchical Between-Sector SD tau_beta", "85 (28)", len(fw_clean), tau_b_s, sd_rv_pct),
        summarize_draws("B2.3", "Sector Capacity Differential: beta_bank", "27 (18)", n_bk_only, b_bank_s, sd_rv_pct),
        summarize_draws("B2.4", "Sector Capacity Differential: beta_brokerage", "28 (7)", n_br_only, b_brok_s, sd_rv_pct),
        summarize_draws("B2.5", "Sector Capacity Differential: beta_tech", "12 (3)", n_tc_only, b_tech_s, sd_rv_pct),
        summarize_draws("B2.6", "Contrast: beta_tech - beta_bank", "39 (21)", n_tc_only + n_bk_only, diff_tech_bank, sd_rv_pct),
        summarize_draws("B2.7", "Contrast: beta_tech - beta_brokerage", "40 (10)", n_tc_only + n_br_only, diff_tech_brok, sd_rv_pct),
        summarize_draws("B2.8", "Common Sector Licensing Slope: gamma_bank (vs Control)", "27 (18)", n_bk_only, g_bank_s, sd_rv_pct),
        summarize_draws("B2.9", "Common Sector Licensing Slope: gamma_brokerage (vs Control)", "28 (7)", n_br_only, g_brok_s, sd_rv_pct),
        summarize_draws("B2.10", "Common Sector Licensing Slope: gamma_tech (vs Control)", "12 (3)", n_tc_only, g_tech_s, sd_rv_pct),
        summarize_draws("B2.11", "Exclude Technology Sector (Pooled Mundlak, N=73)", "73 (25)", len(sub_notech), b_no_tech_mundlak, sd_rv_pct),
        summarize_draws("B2.12", "Exclude Technology Sector (+ Sector Slopes & Firm Random Slopes)", "73 (25)", len(sub_notech), b_no_tech_rslope, sd_rv_pct),
        summarize_draws("B2.13", "Banks-Only Subsample (+ Firm Random Slopes)", "27 (18)", n_bk_only, id_bk_only.posterior["beta_cap"].values.ravel(), sd_rv_pct),
        summarize_draws("B2.14", "Brokerages-Only Subsample (+ Firm Random Slopes)", "28 (7)", n_br_only, id_br_only.posterior["beta_cap"].values.ravel(), sd_rv_pct),
        summarize_draws("B2.15", "Technology-Only Subsample (+ Firm Random Slopes)", "12 (3)", n_tc_only, id_tc_only.posterior["beta_cap"].values.ravel(), sd_rv_pct),
        summarize_draws("B2.16", "Sector-Hierarchical with Sector x Week RE: mu_beta", "85 (28)", len(fw_clean), id_sec_sw.posterior["mu_b"].values.ravel(), sd_rv_pct),
        summarize_draws("B2.17", "Sector-Hierarchical with Sector x Week RE: beta_bank", "27 (18)", n_bk_only, id_sec_sw.posterior["beta"].sel(sec3="bank").values.ravel(), sd_rv_pct),
        summarize_draws("B2.18", "Sector-Hierarchical with Sector x Week RE: beta_brokerage", "28 (7)", n_br_only, id_sec_sw.posterior["beta"].sel(sec3="brokerage").values.ravel(), sd_rv_pct),
        summarize_draws("B2.19", "Sector-Hierarchical with Sector x Week RE: beta_tech", "12 (3)", n_tc_only, id_sec_sw.posterior["beta"].sel(sec3="tech").values.ravel(), sd_rv_pct),
    ]
    df_sec_b = pd.DataFrame(sec_rows)
    df_sec_b.to_csv(os.path.join(out_tab, "tab_b3_v23_sector_hierarchy_bayes.csv"), index=False)

    # =========================================================================
    # 4. ITEM B3: TEMPORAL DEPENDENCE & EFFECTIVE INFORMATION (ALL 4 METHODS!)
    # =========================================================================
    print("\n=== STEP B3: FIRM RANDOM SLOPES, FIRM AR(1), RUBIN BLOCK BOOTSTRAP, & PEAK WEEKS ===")

    # (i) Pooled + Firm Random Slopes `(1 + z | ticker)` (Row 7)
    with pm.Model() as m_rslope:
        alpha = pm.Normal("alpha", 0.0, 2.0)
        beta_cap = pm.Normal("beta_cap", 0.0, 0.5)
        sd_u = pm.HalfNormal("sd_u", 0.5)
        u = pm.Normal("u", 0.0, sd_u, shape=nf)
        sd_v = pm.HalfNormal("sd_v", 0.25)
        v_r = pm.Normal("v_r", 0.0, 1.0, shape=nf)
        sd_w = pm.HalfNormal("sd_w", 0.5)
        w = pm.Normal("w", 0.0, sd_w, shape=nw)
        delta = pm.Normal("delta", 0.0, 0.5, shape=len(mundlak_ctrls))
        sigma = pm.HalfNormal("sigma", 1.0)
        nu = pm.Deterministic("nu", 2.0 + pm.Gamma("nu_m2", 2.0, 0.1))
        mu = alpha + u[f_idx] + w[w_idx] + sd_v * v_r[f_idx] * z_clean + beta_cap * (z_clean * cap_vec) + pt.dot(X_ctrl, delta)
        pm.StudentT("y_obs", nu=nu, mu=mu, sigma=sigma, observed=y_rv)
    id_rslope = load_verified_v236_nc("p3_b3_firm_rslope", post_dir, sha_attrs)
    if id_rslope is None:
        id_rslope = sample_nuts(m_rslope, draws=1500, tune=1500, target_accept=0.965)
    save_nc_with_provenance(
        "p3_b3_firm_rslope", id_rslope, ["beta_cap", "sd_u", "sd_v", "sd_w", "sigma", "nu"],
        post_dir, diag_rows, sha_attrs,
        "Pooled + Firm Random Slopes: y ~ beta_cap*(z*Cap) + (1+z|firm) + (1|week) + Mundlak",
    )
    b_firm_rslope = id_rslope.posterior["beta_cap"].values.ravel()

    # (ii) Pooled + Firm-Level AR(1) Residuals (`eps_it = rho * eps_{i,t-1} + eta_it`)
    # Note: remove `z_rv_lag1` from X when modeling exact AR(1) residuals OR include Mundlak accounting/market controls so AR(1) captures serial persistence cleanly without Nickell/lagged-Y feedback; let's check with non-lag Mundlak controls AND full controls!
    ar1_ctrls = [c for c in mundlak_ctrls if c != "z_rv_lag1"]
    X_ar1 = np.ascontiguousarray(fw_clean[ar1_ctrls].to_numpy(), dtype=np.float64)
    w_iso_idx = pd.to_datetime(fw_clean["week"]).map(lambda d: (d - pd.Timestamp("2021-01-04")).days // 7).to_numpy(dtype=int)
    is_consec = ((f_idx[1:] == f_idx[:-1]) & (w_iso_idx[1:] == w_iso_idx[:-1] + 1)).astype(np.float64)

    with pm.Model() as m_ar1:
        alpha = pm.Normal("alpha", 0.0, 2.0)
        beta_cap = pm.Normal("beta_cap", 0.0, 0.5)
        rho = pm.Uniform("rho", -0.95, 0.95)
        sd_u = pm.HalfNormal("sd_u", 0.5)
        u = pm.Normal("u", 0.0, sd_u, shape=nf)
        sd_w = pm.HalfNormal("sd_w", 0.5)
        w = pm.Normal("w", 0.0, sd_w, shape=nw)
        delta = pm.Normal("delta", 0.0, 0.5, shape=X_ar1.shape[1])
        sigma = pm.HalfNormal("sigma", 1.0)
        nu = pm.Deterministic("nu", 2.0 + pm.Gamma("nu_m2", 2.0, 0.1))

        mu_lat = alpha + u[f_idx] + w[w_idx] + beta_cap * (z_clean * cap_vec) + pt.dot(X_ar1, delta)
        mu_cond = pt.concatenate([mu_lat[:1], mu_lat[1:] + is_consec * rho * (y_rv[:-1] - mu_lat[:-1])])
        sig_stat = sigma / pt.sqrt(1.0 - rho ** 2)
        sig_cond = pt.concatenate([pt.repeat(sig_stat, 1), is_consec * sigma + (1.0 - is_consec) * sig_stat])
        pm.StudentT("y_obs", nu=nu, mu=mu_cond, sigma=sig_cond, observed=y_rv)

    id_ar1 = load_verified_v236_nc("p3_b3_ar1", post_dir, sha_attrs)
    if id_ar1 is None:
        id_ar1 = sample_nuts(m_ar1, draws=1000, tune=1000, target_accept=0.90)
    save_nc_with_provenance(
        "p3_b3_ar1", id_ar1, ["beta_cap", "rho", "sd_u", "sd_w", "sigma", "nu"],
        post_dir, diag_rows, sha_attrs,
        "Firm-level AR(1) Student-t panel: eps_it = rho*eps_{i,t-1} + eta_it",
    )
    b_ar1 = id_ar1.posterior["beta_cap"].values.ravel()
    rho_ar1 = id_ar1.posterior["rho"].values.ravel()
    print(f"  [AR(1) POSTERIOR] rho median = {np.median(rho_ar1):+.4f} {eti95_str(rho_ar1)} | beta_cap = {np.median(b_ar1):+.4f} {eti95_str(b_ar1)}")

    # (iii) Rubin (1981) 4-Week Block Bayesian Bootstrap (`1,000` Dirichlet block-weight draws via weighted Student-t Mundlak MAP)
    rng_bb = np.random.default_rng(SEED)
    block4 = w_iso_idx // 4
    nb4 = int(block4.max() + 1)
    bb4_draws = np.empty(1000, dtype=float)
    t_bb = time.time()
    for b_iter in range(1000):
        wt_blk = rng_bb.dirichlet(np.ones(nb4)) * nb4
        wt_obs = wt_blk[block4]
        b_hat, _ = fit_mundlak_student_laplace_weighted(
            y_rv, X_b1_clean, D_ft, hat_sd_u, hat_sd_w, hat_sigma, hat_nu, nf, nw,
            obs_weights=wt_obs, prior_sd=0.5, max_iter=6,
        )
        bb4_draws[b_iter] = b_hat
    print(f"  [BLOCK BAYES BOOTSTRAP 1,000x 4-wk] Completed in {time.time() - t_bb:.1f}s | median={np.median(bb4_draws):+.4f} {eti95_str(bb4_draws)} | P(>0)={np.mean(bb4_draws>0):.4f}")
    pd.DataFrame({"draw": np.arange(1, 1001), "beta_block4_bb": np.round(bb4_draws, 5)}).to_csv(
        os.path.join(out_tab, "tab_b3_v23_block_bayes_bootstrap_1000.csv"), index=False
    )

    # (iv) Row 9: Experimental Measurement-Error Series (`SUB_licensing_Exo_ME_experimental`, full NUTS!)
    X_b1_me = np.column_stack([z_me * cap_vec, X_ctrl])
    m_b1_me = build_pooled_mundlak_model(y_rv, X_b1_me, f_idx, w_idx, nf, nw)
    id_b1_me = load_verified_v236_nc("p3_b1_me_exp", post_dir, sha_attrs)
    if id_b1_me is None:
        id_b1_me = sample_nuts(m_b1_me, draws=1000, tune=1000, target_accept=0.90)
    save_nc_with_provenance(
        "p3_b1_me_exp", id_b1_me, ["beta", "sd_u", "sd_w", "sigma", "nu"], post_dir, diag_rows, sha_attrs,
        "Sensitivity: y_rv_z ~ z(SUB_licensing_Exo_ME_experimental)*Cap + Mundlak + (1|firm) + (1|week)",
        coords={"beta_dim_0": [0]},
    )
    b_me_exp = id_b1_me.posterior["beta"].values[:, :, 0].ravel()

    # (v) Row 10 & Leave-Out Peak Weeks (`5` single-week leave-outs + `1` drop-all-5-peak-weeks in full NUTS!)
    wk_counts_in_panel = wk_clean[wk_clean["week"].isin(weeks_uniq)].sort_values("n_lic_exo_clean85", ascending=False)
    top5_wks = wk_counts_in_panel.head(5)["week"].tolist()
    top5_cnts = wk_counts_in_panel.head(5)["n_lic_exo_clean85"].tolist()
    print("  Top 5 peak weeks in panel:", list(zip(top5_wks, top5_cnts)))

    # Full NUTS on Drop-All-5-Peak-Weeks (`p3_b3_drop_top5_weeks.nc`)
    sub_no5 = fw_clean[~fw_clean["week"].isin(top5_wks)].copy().reset_index(drop=True)
    _, fi_n5 = np.unique(sub_no5["ticker"].values, return_inverse=True)
    _, wi_n5 = np.unique(sub_no5["week"].values, return_inverse=True)
    X_n5 = np.column_stack([
        zstd(sub_no5["SUB_licensing_Exo_Clean85"].values) * sub_no5["Expected_Exposure"].to_numpy(dtype=float),
        sub_no5[mundlak_ctrls].to_numpy(dtype=np.float64),
    ])
    m_n5 = build_pooled_mundlak_model(sub_no5["y_rv_z"].to_numpy(dtype=np.float64), X_n5, fi_n5, wi_n5, int(fi_n5.max() + 1), int(wi_n5.max() + 1))
    id_n5 = load_verified_v236_nc("p3_b3_drop_top5_weeks", post_dir, sha_attrs)
    if id_n5 is None:
        id_n5 = sample_nuts(m_n5, draws=1000, tune=1000, target_accept=0.90)
    save_nc_with_provenance(
        "p3_b3_drop_top5_weeks", id_n5, ["beta", "sd_u", "sd_w", "sigma", "nu"], post_dir, diag_rows, sha_attrs,
        f"Drop all 5 peak licensing weeks ({', '.join(top5_wks)}): Student-t Mundlak",
        coords={"beta_dim_0": [0]},
    )
    b_drop_top5 = id_n5.posterior["beta"].values[:, :, 0].ravel()

    # Also fit each single-week leave-out (`5` runs) via Student-t Mundlak Laplace + Gaussian posterior
    rng_lo = np.random.default_rng(SEED + 55)
    lo_peak_rows = []
    for wk_om, cnt_om in zip(top5_wks, top5_cnts):
        sub_1 = fw_clean[fw_clean["week"] != wk_om].reset_index(drop=True)
        _, fi_1 = np.unique(sub_1["ticker"].values, return_inverse=True)
        _, wi_1 = np.unique(sub_1["week"].values, return_inverse=True)
        nf1, nw1 = int(fi_1.max() + 1), int(wi_1.max() + 1)
        r1 = np.arange(len(sub_1))
        D1 = sp_sparse.csc_matrix((np.ones(2 * len(sub_1)), (np.concatenate([r1, r1]), np.concatenate([fi_1, nf1 + wi_1]))), shape=(len(sub_1), nf1 + nw1))
        X1 = np.column_stack([zstd(sub_1["SUB_licensing_Exo_Clean85"].values) * sub_1["Expected_Exposure"].to_numpy(), sub_1[mundlak_ctrls].to_numpy()])
        m1, s1 = fit_mundlak_student_laplace_weighted(sub_1["y_rv_z"].to_numpy(), X1, D1, hat_sd_u, hat_sd_w, hat_sigma, hat_nu, nf1, nw1)
        dr1 = rng_lo.normal(m1, s1, size=4000)
        lo_peak_rows.append(summarize_draws(f"Drop {wk_om}", f"Omit Peak Week {wk_om} ({cnt_om} articles)", "85 (28)", len(sub_1), dr1, sd_rv_pct, method_str="Laplace"))
    lo_peak_rows.append(summarize_draws("Drop All 5 Peak Weeks", f"Omit All 5 Peak Weeks ({sum(top5_cnts)} articles)", "85 (28)", len(sub_no5), b_drop_top5, sd_rv_pct, method_str="NUTS (4x1,000)"))
    df_lo_peaks = pd.DataFrame(lo_peak_rows)
    df_lo_peaks.to_csv(os.path.join(out_tab, "tab_b3_v23_leaveout_peak_weeks.csv"), index=False)

    # Also check: Drop CMG & ITD (`N = 83` firms, A1 sensitivity!), Strict Licensing Uncertainty (`SUB_licensing_U_Exo_Clean85`), HCMFix-only, and Log Volume (`p3_b1_volume.nc`)
    sub_83 = fw_clean[~fw_clean["ticker"].isin(["CMG", "ITD"])].reset_index(drop=True)
    _, fi_83 = np.unique(sub_83["ticker"].values, return_inverse=True)
    _, wi_83 = np.unique(sub_83["week"].values, return_inverse=True)
    nf83, nw83 = int(fi_83.max() + 1), int(wi_83.max() + 1)
    r83 = np.arange(len(sub_83))
    D83 = sp_sparse.csc_matrix((np.ones(2 * len(sub_83)), (np.concatenate([r83, r83]), np.concatenate([fi_83, nf83 + wi_83]))), shape=(len(sub_83), nf83 + nw83))
    X83 = np.column_stack([sub_83["z_lic_obs_clean85"].to_numpy() * sub_83["Expected_Exposure"].to_numpy(), sub_83[mundlak_ctrls].to_numpy()])
    m83, s83 = fit_mundlak_student_laplace_weighted(sub_83["y_rv_z"].to_numpy(), X83, D83, hat_sd_u, hat_sd_w, hat_sigma, hat_nu, nf83, nw83)
    b_drop_cmg_itd = rng_lo.normal(m83, s83, size=4000)

    X_hcm = np.column_stack([fw_clean["z_lic_obs_hcmfix"].to_numpy() * cap_vec, X_ctrl])
    mhcm, shcm = fit_mundlak_student_laplace_weighted(y_rv, X_hcm, D_ft, hat_sd_u, hat_sd_w, hat_sigma, hat_nu, nf, nw)
    b_hcmfix = rng_lo.normal(mhcm, shcm, size=4000)

    X_ustr = np.column_stack([fw_clean["z_lic_u_clean85"].to_numpy() * cap_vec, X_ctrl])
    mu_u, su_u = fit_mundlak_student_laplace_weighted(y_rv, X_ustr, D_ft, hat_sd_u, hat_sd_w, hat_sigma, hat_nu, nf, nw)
    b_lic_u = rng_lo.normal(mu_u, su_u, size=4000)

    # Log Weekly Share Volume on Observed Clean85 (`p3_b1_volume.nc`)
    X_vol_cl = np.column_stack([z_clean * cap_vec, fw_clean[mundlak_vol_ctrls].to_numpy(dtype=np.float64)])
    m_vol_cl = build_pooled_mundlak_model(fw_clean["y_vol_z"].to_numpy(dtype=np.float64), X_vol_cl, f_idx, w_idx, nf, nw)
    id_vol_cl = load_verified_v236_nc("p3_b1_volume", post_dir, sha_attrs)
    if id_vol_cl is None:
        id_vol_cl = sample_nuts(m_vol_cl, draws=1000, tune=1000, target_accept=0.90)
    save_nc_with_provenance(
        "p3_b1_volume", id_vol_cl, ["beta", "sd_u", "sd_w", "sigma", "nu"], post_dir, diag_rows, sha_attrs,
        "Log Weekly Share Volume: y_vol_z ~ z_clean85*Cap + Mundlak_Vol_Ctrls + (1|firm) + (1|week)",
        coords={"beta_dim_0": [0]},
    )
    b_vol_clean = id_vol_cl.posterior["beta"].values[:, :, 0].ravel()

    # Assemble Master Main Table (`tab_b3_v23_main_volatility_table.csv` — exact structure of Referee TABLE 3 + checks!)
    main_table_rows = [
        summarize_draws("1", "Pooled Sample, Observed Licensing Coverage (Repaired Clean85)", "85 (28)", len(fw_clean), b_b1_clean, sd_rv_pct, method_str="NUTS"),
        summarize_draws("1R", "Pooled Sample, Release v2.3.5 Licensing Coverage (SUB_licensing_Exo)", "85 (28)", len(fw_clean), b_b1_v235, sd_rv_pct, method_str="NUTS"),
        summarize_draws("2", "Sector-Hierarchical Hyper-Mean: mu_beta (+ Sector & Firm Slopes)", "85 (28)", len(fw_clean), mu_b_s, sd_rv_pct, method_str="NUTS"),
        summarize_draws("3", "  Sector Capacity Differential: beta_bank", "27 (18)", n_bk_only, b_bank_s, sd_rv_pct, method_str="NUTS"),
        summarize_draws("4", "  Sector Capacity Differential: beta_brokerage", "28 (7)", n_br_only, b_brok_s, sd_rv_pct, method_str="NUTS"),
        summarize_draws("5", "  Sector Capacity Differential: beta_tech", "12 (3)", n_tc_only, b_tech_s, sd_rv_pct, method_str="NUTS"),
        summarize_draws("6", "Exclude Technology Sector (Pooled Specification, N=73)", "73 (25)", len(sub_notech), b_no_tech_mundlak, sd_rv_pct, method_str="NUTS"),
        summarize_draws("6b", "Exclude Technology Sector (+ Sector & Firm Random Slopes, N=73)", "73 (25)", len(sub_notech), b_no_tech_rslope, sd_rv_pct, method_str="NUTS"),
        summarize_draws("7", "Pooled + Firm Random Slopes (1 + Z_t | firm)", "85 (28)", len(fw_clean), b_firm_rslope, sd_rv_pct, method_str="NUTS"),
        summarize_draws("8a", "Pooled + Firm-Level AR(1) Residuals (rho = " + f"{np.median(rho_ar1):.2f})", "85 (28)", len(fw_clean), b_ar1, sd_rv_pct, method_str="NUTS"),
        summarize_draws("8b", "Pooled + 4-Week Block Bayesian Bootstrap (Rubin 1981)", "85 (28)", len(fw_clean), bb4_draws, sd_rv_pct, method_str="Dirichlet Laplace x 1,000"),
        summarize_draws("9", "Measurement-Error-Adjusted Licensing Series (Sensitivity)", "85 (28)", len(fw_clean), b_me_exp, sd_rv_pct, method_str="NUTS"),
        summarize_draws("10", "Exclude Top 5 Peak Licensing Weeks", "85 (28)", len(sub_no5), b_drop_top5, sd_rv_pct, method_str="NUTS"),
        summarize_draws("11", "Exclude Non-Calendar Fiscal Filers CMG & ITD (N=83)", "83 (28)", len(sub_83), b_drop_cmg_itd, sd_rv_pct, method_str="Laplace"),
        summarize_draws("12", "Strict Licensing Uncertainty Subset (SUB_licensing_U_Exo_Clean85)", "85 (28)", len(fw_clean), b_lic_u, sd_rv_pct, method_str="Laplace"),
        summarize_draws("13", "Log Weekly Share Trading Volume (Observed Clean85)", "85 (28)", len(fw_clean), b_vol_clean, sd_log_vol, method_str="NUTS", is_log_vol=True),
    ]
    df_main_vol = pd.DataFrame(main_table_rows)
    df_main_vol.to_csv(os.path.join(out_tab, "tab_b3_v23_main_volatility_table.csv"), index=False)
    print("\n=== MASTER MAIN VOLATILITY TABLE (ITEMS B1–B3) ===")
    print(df_main_vol[["Row", "Specification", "Firms_HighCap", "Median_SD", "ETI95_SD", "Physical_Median", "P_gt_0_Display", "P_ROPE_010", "Estimation"]].to_string(index=False))

    # =========================================================================
    # 5. ITEM B4: BINARY THRESHOLD VS CONTINUOUS SIZE (ELPD-LOO + 2D JOINT + 9+2 GRID)
    # =========================================================================
    print("\n=== STEP B4: THRESHOLD VS CONTINUOUS SIZE (ELPD-LOO & BAYESIAN THRESHOLD GRID) ===")
    cont_elig_vec = fw_clean["cont_eq_elig_z"].to_numpy(dtype=np.float64)

    # Continuous-only NUTS (`id_cont`)
    X_b4_cont = np.column_stack([z_clean * cont_elig_vec, X_ctrl])
    m_b4_cont = build_pooled_mundlak_model(y_rv, X_b4_cont, f_idx, w_idx, nf, nw)
    id_b4_cont = sample_nuts(m_b4_cont, draws=1000, tune=1000, target_accept=0.90)
    save_nc_with_provenance(
        "p3_b4_cont_only", id_b4_cont, ["beta", "sigma", "nu"], post_dir, diag_rows, sha_attrs,
        "B4 Continuous Only: y_rv_z ~ z_clean85*cont_lnEq_elig + Mundlak + (1|firm) + (1|week)",
        coords={"beta_dim_0": [0]},
    )

    # Joint Binary + Continuous NUTS (`id_both`)
    X_b4_both = np.column_stack([z_clean * cap_vec, z_clean * cont_elig_vec, X_ctrl])
    m_b4_both = build_pooled_mundlak_model(y_rv, X_b4_both, f_idx, w_idx, nf, nw)
    id_b4_both = sample_nuts(m_b4_both, draws=1000, tune=1000, target_accept=0.90)
    save_nc_with_provenance(
        "p3_b4_both_joint", id_b4_both, ["beta", "sigma", "nu"], post_dir, diag_rows, sha_attrs,
        "B4 Joint Binary + Continuous: y_rv_z ~ z_clean85*Cap + z_clean85*cont_lnEq_elig + Mundlak",
        coords={"beta_dim_0": [0, 1]},
    )

    # Attach exact C-vectorized pointwise Student-t log_likelihood in memory for PSIS-LOO comparison (`az.compare`)!
    attach_pooled_student_t_loglik(id_b1_clean, y_rv, X_b1_clean, f_idx, w_idx)
    attach_pooled_student_t_loglik(id_b4_cont, y_rv, X_b4_cont, f_idx, w_idx)
    attach_pooled_student_t_loglik(id_b4_both, y_rv, X_b4_both, f_idx, w_idx)

    b_joint_bin = id_b4_both.posterior["beta"].values[:, :, 0].ravel()
    b_joint_cont = id_b4_both.posterior["beta"].values[:, :, 1].ravel()
    b_only_cont = id_b4_cont.posterior["beta"].values[:, :, 0].ravel()
    r_post_2d = float(stats.pearsonr(b_joint_bin, b_joint_cont)[0])

    loo_cmp = az.compare({"binary_only": id_b1_clean, "continuous_only": id_b4_cont, "both_joint": id_b4_both}, ic="loo")
    loo_cmp_df = loo_cmp.reset_index().rename(columns={"index": "Model"})
    loo_cmp_df["Corr_Cap_lnEq_85"] = round(r_corr_all85, 4)
    loo_cmp_df["Corr_Cap_lnEq_Elig67"] = round(r_corr_elig67, 4)
    loo_cmp_df["Joint_Posterior_Corr_bBin_bCont"] = round(r_post_2d, 4)
    loo_cmp_df.to_csv(os.path.join(out_tab, "tab_b3_v23_b4_loo_comparison.csv"), index=False)
    print("  [B4 CORRELATIONS] r(Cap, lnEq) all85 =", round(r_corr_all85, 3), "| elig67 =", round(r_corr_elig67, 3), "| posterior corr(b_bin, b_cont) =", round(r_post_2d, 3))
    print(loo_cmp_df[["Model", "elpd_loo", "p_loo", "elpd_diff", "se", "dse", "weight"]].to_string(index=False))

    # Bayesian 9-Cell Equity Cutoff Grid + 2 Statutory Charter Cutoffs (`P101–P102`)
    grid_defs = []
    for bk_cut in [10000.0, 15000.0, 20000.0]:
        for bt_cut in [3000.0, 5000.0, 10000.0]:
            ind_map = {
                r["ticker"]: float(
                    (r["strict_pre_nov18_prof4q_bn"] > 0) and (
                        (r["sector_group"] == "BANK" and r["strict_pre_nov18_eq_bn"] >= bk_cut)
                        or (r["sector_group"] in ("BROKERAGE", "TECH") and r["strict_pre_nov18_eq_bn"] >= bt_cut)
                    )
                )
                for _, r in f85.iterrows()
            }
            grid_defs.append((f"Bank>={int(bk_cut//1000)}T / Brok-Tech>={int(bt_cut//1000)}T Eq.", ind_map))

    # Add 2 statutory charter-capital definitions (`P102`)
    for st_lbl, cc_cut in [
        ("Statutory Floor: Charter >= 10,000B & Profitable", 10000.0),
        ("Illustrative Co-Anchor: Charter >= 1,750B & Profitable", 1750.0),
    ]:
        ind_map = {
            r["ticker"]: float(
                (r["strict_pre_nov18_prof4q_bn"] > 0)
                and (r["sector_group"] in ("BANK", "BROKERAGE", "TECH"))
                and (r["strict_pre_nov18_charter_bn"] >= cc_cut)
            )
            for _, r in f85.iterrows()
        }
        grid_defs.append((st_lbl, ind_map))

    grid_rows = []
    rng_gr = np.random.default_rng(SEED + 77)
    for g_lbl, g_map in grid_defs:
        n_qual = int(sum(g_map.values()))
        c_g = fw_clean["ticker"].map(g_map).to_numpy(dtype=float)
        Xg = np.column_stack([z_clean * c_g, X_ctrl])
        mg, sg = fit_mundlak_student_laplace_weighted(y_rv, Xg, D_ft, hat_sd_u, hat_sd_w, hat_sigma, hat_nu, nf, nw)
        dr_g = rng_gr.normal(mg, sg, size=4000)
        row_g = summarize_draws("Grid", g_lbl, f"85 ({n_qual})", len(fw_clean), dr_g, sd_rv_pct, method_str="Student-t Mundlak Laplace")
        row_g["N_Qualifying_Firms"] = n_qual
        row_g["ETI95_Lo_SD"] = round(mg - 1.96 * sg, 4)
        row_g["ETI95_Hi_SD"] = round(mg + 1.96 * sg, 4)
        grid_rows.append(row_g)
    df_grid = pd.DataFrame(grid_rows)
    df_grid.to_csv(os.path.join(out_tab, "tab_b3_v23_b4_threshold_grid_bayes.csv"), index=False)

    # B5: 200 Within-Sector Random Exposure Permutations (Descriptive Evidence of Common Sector Slope!)
    rng_perm = np.random.default_rng(SEED)
    sec_tks = {s: f85.loc[f85["sector_group"] == s, "ticker"].values for s in ["BANK", "BROKERAGE", "TECH", "CONTROL"]}
    sec_k = {s: int(f85.loc[f85["sector_group"] == s, "Expected_Exposure"].sum()) for s in ["BANK", "BROKERAGE", "TECH", "CONTROL"]}
    tk_to_i = {tk: i for i, tk in enumerate(firms_uniq)}
    perm_meds = np.empty(200, dtype=float)
    for p_i in range(200):
        ef = np.zeros(nf)
        for snm, tks in sec_tks.items():
            if sec_k[snm] > 0:
                for ctk in rng_perm.choice(tks, size=sec_k[snm], replace=False):
                    ef[tk_to_i[ctk]] = 1.0
        Xp = np.column_stack([z_clean * ef[f_idx], X_ctrl])
        pm_m, _ = fit_mundlak_student_laplace_weighted(y_rv, Xp, D_ft, hat_sd_u, hat_sd_w, hat_sigma, hat_nu, nf, nw, max_iter=5)
        perm_meds[p_i] = pm_m
    pd.DataFrame({"perm_id": np.arange(1, 201), "posterior_median_sd": np.round(perm_meds, 5)}).to_csv(
        os.path.join(out_tab, "tab_b3_v23_permutation_200.csv"), index=False
    )
    print(f"  [B5 PERMUTATION DESCRIPTIVE] Center median = {np.median(perm_meds):+.4f} SD | 95% range of medians = {eti95_str(perm_meds)}")

    # =========================================================================
    # 6. ITEM B6: DAILY HAR-RV-X DIRECT POSTERIOR CONTRASTS (`124,200` FIRM-DAYS)
    # =========================================================================
    print("\n=== STEP B6: DAILY HAR-RV-X DIRECT POSTERIOR CONTRASTS (16 & 17 EVENTS) ===")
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

    daily_sp = dd_har.groupby("date").agg(
        abn_exp1=("abn_rv_z", lambda s: float(s[dd_har.loc[s.index, "Expected_Exposure"] == 1].mean())),
        abn_exp0=("abn_rv_z", lambda s: float(s[dd_har.loc[s.index, "Expected_Exposure"] == 0].mean())),
        abn_br1=("abn_rv_z", lambda s: float(s[dd_har.loc[s.index, "exp_brok"] == 1].mean())),
        abn_br0=("abn_rv_z", lambda s: float(s[dd_har.loc[s.index, "exp_brok"] == 0].mean())),
    ).reset_index().dropna().sort_values("date").reset_index(drop=True)
    daily_sp["diff_exp"] = daily_sp["abn_exp1"] - daily_sp["abn_exp0"]
    daily_sp["diff_brok"] = daily_sp["abn_br1"] - daily_sp["abn_br0"]
    # Also within-brokerage abnormal spread (`7 high-cap brokerages minus 21 other brokerages`)!
    dd_brok_only = dd_har[dd_har["sector_group"] == "BROKERAGE"]
    br_sp = dd_brok_only.groupby("date").apply(
        lambda g: float(g.loc[g["Expected_Exposure"] == 1, "abn_rv_z"].mean() - g.loc[g["Expected_Exposure"] == 0, "abn_rv_z"].mean())
    ).rename("diff_within_brok")
    daily_sp = daily_sp.merge(br_sp, on="date", how="left")

    tdates = daily_sp["date"].to_numpy()
    Nd = len(tdates)
    print(f"  Daily HAR panel: {len(dd_har):,d} firm-days -> {Nd} trading days ({tdates[0]} .. {tdates[-1]}), 1 SD daily RV = {sd_drv:.3f} pp")

    def build_event_matrices(include_circ165: bool = False):
        stat_s = stat_cal.sort_values("promulgation_date").reset_index(drop=True)
        ev_list = [(str(r["promulgation_date"]), str(r["document_code"])) for _, r in stat_s.iterrows()]
        if include_circ165:
            ev_list.append(("2026-11-03", "Circular 165/2026/TT-BTC"))
            ev_list.sort(key=lambda x: x[0])
        ev_defs = []
        for pdt, code in ev_list:
            if ev_defs and (pd.Timestamp(pdt) - pd.Timestamp(ev_defs[-1]["pdate"])).days < 10:
                ev_defs[-1]["label"] += f" + {code}"
                continue
            ev_defs.append({"pdate": pdt, "label": f"{code} ({pdt})"})
        E_k = len(ev_defs)
        W_ev = np.zeros((Nd, E_k), dtype=float)
        W_ld = np.zeros(Nd, dtype=float)
        for e_i, ed in enumerate(ev_defs):
            ci = int(np.searchsorted(tdates, ed["pdate"]))
            for off in range(0, 5):
                if 0 <= ci + off < Nd:
                    W_ev[ci + off, e_i] = 1.0
            for off in range(-5, 0):
                if 0 <= ci + off < Nd:
                    W_ld[ci + off] = 1.0
        W_pl = np.zeros(Nd, dtype=float)
        for pd_pl in ["2024-05-15", "2024-10-15", "2025-04-15", "2026-05-15"]:
            ci = int(np.searchsorted(tdates, pd_pl))
            for off in range(0, 5):
                if 0 <= ci + off < Nd:
                    W_pl[ci + off] = 1.0
        return ev_defs, W_ev, W_ld, W_pl

    ev16_defs, W_ev16, W_ld16, W_pl16 = build_event_matrices(include_circ165=False)
    ev17_defs, W_ev17, W_ld17, W_pl17 = build_event_matrices(include_circ165=True)

    def fit_daily_har_nuts(y_diff: np.ndarray, W_ev_m: np.ndarray, W_ld_v: np.ndarray, W_pl_v: np.ndarray, save_id: str | None = None, desc: str = ""):
        E_k = W_ev_m.shape[1]
        with pm.Model() as mdh:
            a_d = pm.Normal("alpha", 0.0, 0.5)
            mu_ev = pm.Normal("mu_ev", 0.0, 0.5)
            tau_ev = pm.HalfNormal("tau_ev", 0.25)
            z_ev = pm.Normal("z_ev", 0.0, 1.0, shape=E_k)
            theta_ev = pm.Deterministic("theta_ev", mu_ev + tau_ev * z_ev)
            b_lead = pm.Normal("b_lead", 0.0, 0.5)
            b_plac = pm.Normal("b_placebo", 0.0, 0.5)
            rho_d = pm.Uniform("rho", -0.90, 0.90)
            sig_d = pm.HalfNormal("sigma", 0.5)
            nu_d = pm.Deterministic("nu", 2.0 + pm.Gamma("nu_m2", 2.0, 0.1))

            mu_det = a_d + pt.dot(W_ev_m, theta_ev) + b_lead * W_ld_v + b_plac * W_pl_v
            mu_cond = pt.concatenate([mu_det[:1], mu_det[1:] + rho_d * (y_diff[:-1] - mu_det[:-1])])
            pm.StudentT("y_obs", nu=nu_d, mu=mu_cond, sigma=sig_d, observed=y_diff)

        id_d = sample_nuts(mdh, draws=1250, tune=1250, target_accept=0.96)
        if save_id:
            save_nc_with_provenance(
                save_id, id_d, ["mu_ev", "tau_ev", "theta_ev", "b_lead", "b_placebo", "rho", "sigma", "nu"],
                post_dir, diag_rows, sha_attrs, desc,
            )
        return id_d

    id_har_all16 = fit_daily_har_nuts(daily_sp["diff_exp"].to_numpy(), W_ev16, W_ld16, W_pl16, "p3_daily_har_hier", "Daily HAR-RV-X 16 statutory milestones (All High-Capacity vs Others)")
    id_har_brok16 = fit_daily_har_nuts(daily_sp["diff_brok"].to_numpy(), W_ev16, W_ld16, W_pl16, "p3_daily_har_brok", "Daily HAR-RV-X 16 statutory milestones (High-Capacity Brokerages vs Others)")
    id_har_all17 = fit_daily_har_nuts(daily_sp["diff_exp"].to_numpy(), W_ev17, W_ld17, W_pl17, None, "17-event check incl. Circular 165/2026/TT-BTC")

    har_rows = []
    for grp_lbl, id_h, ev_d in [
        ("All High-Capacity (28 vs 57, 16 Milestones)", id_har_all16, ev16_defs),
        ("High-Capacity Brokerages (7 vs 78, 16 Milestones)", id_har_brok16, ev16_defs),
        ("All High-Capacity + Circular 165/2026/TT-BTC (17 Milestones)", id_har_all17, ev17_defs),
    ]:
        mu_s = id_h.posterior["mu_ev"].values.ravel()
        ld_s = id_h.posterior["b_lead"].values.ravel()
        pl_s = id_h.posterior["b_placebo"].values.ravel()
        diff_pl = mu_s - pl_s
        diff_ld = mu_s - ld_s
        for r_nm, arr in [
            (f"{grp_lbl}: Post-Milestone Window Hyper-Mean mu_ev [0, +4]", mu_s),
            (f"{grp_lbl}: Pre-Milestone Lead Window [-5, -1]", ld_s),
            (f"{grp_lbl}: Non-Crypto Placebo Windows [0, +4]", pl_s),
            (f"{grp_lbl}: Posterior Difference (Post [0,+4] minus Placebo)", diff_pl),
            (f"{grp_lbl}: Posterior Difference (Post [0,+4] minus Pre [-5,-1])", diff_ld),
        ]:
            har_rows.append(summarize_draws("HAR", r_nm, "85", len(dd_har), arr, sd_drv, method_str="NUTS (4x1,250)"))

    # Individual shrunk event posteriors for Forest Plot (Appendix, P118)
    ev_forest_rows = []
    th_all16 = id_har_all16.posterior["theta_ev"].values.reshape(-1, len(ev16_defs))
    th_br16 = id_har_brok16.posterior["theta_ev"].values.reshape(-1, len(ev16_defs))
    th_all17 = id_har_all17.posterior["theta_ev"].values.reshape(-1, len(ev17_defs))
    for e_i, ed in enumerate(ev17_defs):
        s_a = th_all17[:, e_i]
        ev_forest_rows.append({
            "Window_No": e_i + 1,
            "Event_Window_Label": ed["label"],
            "All_HighCap_Median_SD": round(float(np.median(s_a)), 4),
            "All_HighCap_Lo95": round(float(np.percentile(s_a, 2.5)), 4),
            "All_HighCap_Hi95": round(float(np.percentile(s_a, 97.5)), 4),
            "All_HighCap_P_gt_0": round(float(np.mean(s_a > 0)), 4),
            "All_HighCap_P_ROPE_010": round(float(np.mean(np.abs(s_a) < 0.10)), 4),
        })
    df_har_out = pd.DataFrame(har_rows)
    df_har_out.to_csv(os.path.join(out_tab, "tab_b3_v23_daily_har_hier_bayes.csv"), index=False)
    df_ev_forest = pd.DataFrame(ev_forest_rows)
    df_ev_forest.to_csv(os.path.join(out_tab, "tab_b3_v23_daily_har_shrunk_events.csv"), index=False)
    print(df_har_out[["Specification", "Median_SD", "ETI95_SD", "P_gt_0_Display", "P_ROPE_010"]].to_string(index=False))

    # =========================================================================
    # 7. GENERATE PUBLICATION-GRADE 300-DPI FIGURES FOR VOLATILITY & APPENDIX
    # =========================================================================
    plt.rcParams.update({"font.size": 8.5, "axes.titlesize": 9.3, "axes.labelsize": 8.5})

    # Figure 1 (Main Text): Pooled vs Sector-Hierarchical Posteriors (`B1 + B2`)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.0, 4.1))
    ax1.axvspan(-0.10, 0.10, color="#e2e8f0", alpha=0.8, label="Primary ROPE [-0.10, +0.10] SD")
    ax1.axvline(-0.05, color="#94a3b8", ls=":", lw=1.0)
    ax1.axvline(0.05, color="#94a3b8", ls=":", lw=1.0, label="Strict ROPE [-0.05, +0.05] SD")
    ax1.hist(b_b1_clean, bins=45, density=True, alpha=0.65, color="#b91c1c", label="Pooled NUTS (Clean85 Licensing)")
    ax1.hist(b_firm_rslope, bins=45, density=True, alpha=0.55, color="#1d4ed8", label="+ Firm Random Slopes (1 + Z_t | firm)")
    ax1.hist(bb4_draws, bins=38, density=True, alpha=0.45, color="#0f766e", label="4-Week Block Bayesian Bootstrap")
    ax1.axvline(0.0, color="#0f172a", ls="--", lw=0.9)
    ax1.set_xlabel(f"Weekly Volatility Differential (SD Units; 1 SD = {sd_rv_pct:.3f} pp)")
    ax1.set_ylabel("Posterior Density")
    ax1.set_title("Panel A: Pooled Capacity Posteriors vs. ROPE", fontweight="bold")
    ax1.legend(loc="upper left", frameon=False, fontsize=7.2)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    sec_plot_items = [
        ("Pooled All-Sector (85)", b_b1_clean, "#b91c1c"),
        ("Sector Hyper-Mean mu_beta", mu_b_s, "#7c3aed"),
        ("Commercial Banks (27)", b_bank_s, "#1d4ed8"),
        ("Securities Brokerages (28)", b_brok_s, "#0f766e"),
        ("Technology Firms (12)", b_tech_s, "#d97706"),
        ("Exclude Tech (73)", b_no_tech_mundlak, "#475569"),
    ]
    yp = np.arange(len(sec_plot_items))[::-1]
    ax2.axvspan(-0.10, 0.10, color="#e2e8f0", alpha=0.8, label="Primary ROPE [-0.10, +0.10] SD")
    ax2.axvline(0.0, color="#0f172a", ls="--", lw=0.9)
    for i_p, (nm_p, arr_p, col_p) in enumerate(sec_plot_items):
        m_p, l_p, h_p = np.percentile(arr_p, [50, 2.5, 97.5])
        ax2.errorbar(m_p, yp[i_p], xerr=[[m_p - l_p], [h_p - m_p]], fmt="o", color=col_p, markersize=5.2, elinewidth=1.8, capsize=3.2)
    ax2.set_yticks(yp)
    ax2.set_yticklabels([x[0] for x in sec_plot_items], fontsize=8.0)
    ax2.set_xlabel("Posterior Median & 95% ETI (SD Units)")
    ax2.set_title("Panel B: Sector-Hierarchical Capacity Decomposition", fontweight="bold")
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    fig.tight_layout()
    fig.savefig(os.path.join(out_fig, "fig1_b3_v23_sector_hierarchy_and_rope.png"), dpi=300)
    plt.close(fig)

    # Figure B4 (Main/Appendix): Joint 2D Posterior Density (Binary vs Continuous) + 9+2 Bayesian Threshold Grid
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.2, 4.2))
    hb = ax1.hexbin(b_joint_bin, b_joint_cont, gridsize=34, cmap="Blues", mincnt=1)
    ax1.axhline(0.0, color="#475569", ls="--", lw=0.8)
    ax1.axvline(0.0, color="#475569", ls="--", lw=0.8)
    ax1.plot(np.median(b_joint_bin), np.median(b_joint_cont), "ro", markersize=5.5, label=f"Joint Median ({np.median(b_joint_bin):+.3f}, {np.median(b_joint_cont):+.3f})")
    ax1.set_xlabel("Binary Capacity Slope beta_binary (SD)")
    ax1.set_ylabel("Continuous Size Slope beta_continuous (SD)")
    ax1.set_title(f"Panel A: Joint Posterior Density (r = {r_post_2d:.2f})", fontweight="bold")
    ax1.legend(loc="upper right", frameon=False, fontsize=7.4)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    yg = np.arange(len(df_grid))[::-1]
    ax2.axvspan(-0.10, 0.10, color="#e2e8f0", alpha=0.8, label="ROPE [-0.10, +0.10] SD")
    ax2.axvline(0.0, color="#0f172a", ls="--", lw=0.8)
    for i_g, rg in df_grid.iterrows():
        col_g = "#b91c1c" if "15T / Brok-Tech>=5T" in rg["Specification"] else ("#0f766e" if i_g >= 9 else "#1d4ed8")
        ax2.errorbar(
            rg["Median_SD"], yg[i_g],
            xerr=[[rg["Median_SD"] - rg["ETI95_Lo_SD"]], [rg["ETI95_Hi_SD"] - rg["Median_SD"]]],
            fmt="o", color=col_g, markersize=4.5, capsize=2.6, elinewidth=1.5,
        )
    ax2.set_yticks(yg)
    ax2.set_yticklabels([f"{r['Specification']} (n={r['N_Qualifying_Firms']})" for _, r in df_grid.iterrows()], fontsize=7.1)
    ax2.set_xlabel("Posterior Median & 95% ETI (SD Units)")
    ax2.set_title("Panel B: Bayesian 9-Cell Equity & 2 Statutory Cutoffs", fontweight="bold")
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    fig.tight_layout()
    fig.savefig(os.path.join(out_fig, "fig_b3_v23_threshold_grid_and_joint2d.png"), dpi=300)
    plt.close(fig)

    # Figure B3/B5 (Appendix): Peak-Week Leave-Out Sensitivity + Descriptive Permutation Distribution (`P94` & `P108`)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.0, 3.9))
    yl = np.arange(len(df_lo_peaks) + 1)[::-1]
    ax1.axvspan(-0.10, 0.10, color="#e2e8f0", alpha=0.8)
    ax1.axvline(0.0, color="#0f172a", ls="--", lw=0.8)
    # Full sample baseline at top
    m0, l0, h0 = np.percentile(b_b1_clean, [50, 2.5, 97.5])
    ax1.errorbar(m0, yl[0], xerr=[[m0 - l0], [h0 - m0]], fmt="s", color="#b91c1c", markersize=5.0, capsize=3.0, label="Full 308-Week Sample")
    lbls_lo = ["Full Sample (308 Weeks)"]
    for i_l, rl in df_lo_peaks.iterrows():
        pts = [float(x) for x in rl["ETI95_SD"].strip("[]").split(",")]
        col_l = "#0f766e" if "All 5" in rl["Row"] else "#1d4ed8"
        ax1.errorbar(rl["Median_SD"], yl[i_l + 1], xerr=[[rl["Median_SD"] - pts[0]], [pts[1] - rl["Median_SD"]]], fmt="o", color=col_l, markersize=4.6, capsize=2.8)
        lbls_lo.append(rl["Row"])
    ax1.set_yticks(yl)
    ax1.set_yticklabels(lbls_lo, fontsize=7.8)
    ax1.set_xlabel("Posterior Median & 95% ETI (SD Units)")
    ax1.set_title("Panel A: Peak Licensing Week Leave-Out Posteriors", fontweight="bold")
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    ax2.hist(perm_meds, bins=26, color="#cbd5e1", edgecolor="#475569", label="200 Random Within-Sector Assignments")
    ax2.axvline(float(np.median(perm_meds)), color="#1d4ed8", ls="--", lw=1.6, label=f"Random-Assignment Center ({np.median(perm_meds):+.3f} SD)")
    ax2.axvline(0.0, color="#0f172a", ls=":", lw=1.0)
    ax2.set_xlabel("Posterior Median Under Random Within-Sector Assignment (SD)")
    ax2.set_ylabel("Count of Random Assignments")
    ax2.set_title("Panel B: Common Sector Response Diagnostic", fontweight="bold")
    ax2.legend(loc="upper right", frameon=False, fontsize=7.3)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    fig.tight_layout()
    fig.savefig(os.path.join(out_fig, "fig_b3_v23_leaveout_peaks_and_perm.png"), dpi=300)
    plt.close(fig)

    # Figure PPC & Daily Event Shrunk Forest Plot (`P81` & `P118`)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.4, 4.5))
    grid_x = np.linspace(-2.2, 4.8, 160)
    for yr_k in y_rep_keep:
        kde_r = stats.gaussian_kde(np.clip(yr_k, -2.5, 5.5))
        ax1.plot(grid_x, kde_r(grid_x), color="#93c5fd", alpha=0.35, lw=0.9)
    kde_o = stats.gaussian_kde(np.clip(y_rv, -2.5, 5.5))
    ax1.plot(grid_x, kde_o(grid_x), color="#0f172a", lw=1.9, label="Observed Weekly Volatility (y_rv_z)")
    ax1.plot([], [], color="#93c5fd", lw=1.4, label="Student-t Posterior Predictive Draws")
    ax1.set_xlabel("Standardized Weekly Realized Volatility (SD Units)")
    ax1.set_ylabel("Density")
    ax1.set_title(f"Panel A: Posterior Predictive Check (nu = {np.median(nu_f_p):.2f})", fontweight="bold")
    ax1.legend(loc="upper right", frameon=False, fontsize=7.5)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    ye = np.arange(len(df_ev_forest))[::-1]
    ax2.axvspan(-0.10, 0.10, color="#e2e8f0", alpha=0.8, label="ROPE [-0.10, +0.10] SD")
    ax2.axvline(0.0, color="#0f172a", ls="--", lw=0.8)
    for i_e, re_r in df_ev_forest.iterrows():
        col_e = "#0f766e" if "165/2026" in re_r["Event_Window_Label"] else "#1d4ed8"
        ax2.errorbar(
            re_r["All_HighCap_Median_SD"], ye[i_e],
            xerr=[[re_r["All_HighCap_Median_SD"] - re_r["All_HighCap_Lo95"]], [re_r["All_HighCap_Hi95"] - re_r["All_HighCap_Median_SD"]]],
            fmt="o", color=col_e, markersize=4.0, capsize=2.2, elinewidth=1.3,
        )
    ax2.set_yticks(ye)
    ax2.set_yticklabels([r["Event_Window_Label"][:42] for _, r in df_ev_forest.iterrows()], fontsize=6.8)
    ax2.set_xlabel("Shrunk [0, +4] Event Posterior Median & 95% ETI (SD)")
    ax2.set_title("Panel B: Shrunk Milestone Event Posteriors (Incl. Circ. 165)", fontweight="bold")
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    fig.tight_layout()
    fig.savefig(os.path.join(out_fig, "fig_b3_v23_ppc_and_event_forest.png"), dpi=300)
    plt.close(fig)

    pd.DataFrame(diag_rows).to_csv(os.path.join(out_tab, "tab_b3_v23_mcmc_diagnostics_vol.csv"), index=False)
    print("\n[OK] Step 10b Volatility, Sector-Hierarchical, B3–B6 Models & Figures completed successfully.")


if __name__ == "__main__":
    main()
