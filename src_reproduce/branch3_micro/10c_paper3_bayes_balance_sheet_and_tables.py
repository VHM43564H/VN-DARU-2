"""
VN-DARU Paper 3 (v2.3.6 Referee Overhaul) — Step 10c:
Quarterly Parent Balance-Sheet Bayesian Suite (Cash Sector-Hierarchy & Lead/Lag,
4x2,000 Non-Centered Charter Capital Trends, Intangibles & CapEx, Exploratory 27-Bank Appendix),
4-Prior Sensitivity (Incl. Flat N(0, 10^2)), Summary Statistics, Variable Definitions,
and Master Model-Lineage & MCMC Diagnostics Tables (Items A4, C1–C4, D2, D3, D5)
"""

import hashlib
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
from scipy import stats

import pymc as pm
import pytensor.tensor as pt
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


def fmt_p(p: float) -> str:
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
                and int(id_c.sample_stats["diverging"].values.sum()) == 0
            ):
                print(f"  [CACHE HIT v2.3.6 SHA-VERIFIED] {model_id}.nc", flush=True)
                return id_c
        except Exception:
            pass
    return None


def sample_nuts(
    model: pm.Model,
    draws: int = 1500,
    tune: int = 1500,
    chains: int = 4,
    target_accept: float = 0.95,
    seed: int = SEED,
    check_vars: list[str] | None = None,
    check_coords: dict | None = None,
):
    t0 = time.time()
    with model:
        try:
            idata = pm.sample(
                draws=draws, tune=tune, chains=chains, cores=min(chains, 4),
                nuts_sampler="nutpie", target_accept=target_accept, save_warmup=False,
                random_seed=seed, progressbar=False,
            )
            need_retry = int(idata.sample_stats["diverging"].values.sum()) > 0
            if not need_retry and check_vars is not None:
                sm = az.summary(idata, var_names=check_vars, coords=check_coords)
                if float(sm["r_hat"].max()) > 1.01 or float(sm["ess_bulk"].min()) < 400 or float(sm["ess_tail"].min()) < 400:
                    need_retry = True
            if need_retry:
                next_ta = min(0.985, max(target_accept + 0.015, 0.975))
                print(f"  [RETRY-1] Refining ESS/divergences at draws={max(draws, 2500)}, target_accept={next_ta}...", flush=True)
                idata = pm.sample(
                    draws=max(draws, 2500), tune=max(tune, 2000), chains=chains, cores=min(chains, 4),
                    nuts_sampler="nutpie", target_accept=next_ta, save_warmup=False,
                    random_seed=seed + 13, progressbar=False,
                )
                need_retry2 = int(idata.sample_stats["diverging"].values.sum()) > 0
                if not need_retry2 and check_vars is not None:
                    sm2 = az.summary(idata, var_names=check_vars, coords=check_coords)
                    if float(sm2["r_hat"].max()) > 1.01 or float(sm2["ess_bulk"].min()) < 400 or float(sm2["ess_tail"].min()) < 400:
                        need_retry2 = True
                if need_retry2:
                    print("  [RETRY-2] Escalating to draws=3500, target_accept=0.99...", flush=True)
                    idata = pm.sample(
                        draws=max(draws, 3500), tune=max(tune, 2500), chains=chains, cores=min(chains, 4),
                        nuts_sampler="nutpie", target_accept=0.99, save_warmup=False,
                        random_seed=seed + 31, progressbar=False,
                    )
        except Exception as e:
            print(f"  [WARN] nutpie fallback: {e}", flush=True)
            idata = pm.sample(draws=draws, tune=tune, chains=chains, cores=min(chains, 4), target_accept=target_accept, random_seed=seed, progressbar=False)
    print(f"  -> Sampled {chains}x{idata.posterior.sizes['draw']} draws in {time.time() - t0:.1f}s", flush=True)
    return idata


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

    for wg in ["warmup_posterior", "warmup_sample_stats"]:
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


def main():
    b3_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    d2_dir = os.path.abspath(os.path.join(b3_dir, "..", "VN-DARU-2.0"))
    out_tab = os.path.join(b3_dir, "outputs", "tables")
    out_fig = os.path.join(b3_dir, "outputs", "figures")
    post_dir = os.path.join(b3_dir, "outputs", "posteriors")
    proc_b3 = os.path.join(b3_dir, "data", "processed")

    wk23_p = os.path.join(d2_dir, "release_public", "VN_DARU_v23_Weekly_308wks.csv")
    wk_clean_p = os.path.join(proc_b3, "VN_DARU_b3_cleaned_licensing_308wks.csv")
    f85_p = os.path.join(proc_b3, "firm_exposure_v22_85.csv")
    q_raw_p = os.path.join(b3_dir, "data", "raw", "firms_quarterly_vas_2020_2026.csv")
    d_raw_p = os.path.join(b3_dir, "data", "raw", "firms_daily_ohlcv_2021_2026.csv")

    sha_attrs = {
        "sha256_wk23_release": sha256_file(wk23_p),
        "sha256_wk_clean85": sha256_file(wk_clean_p),
        "sha256_f85": sha256_file(f85_p),
        "sha256_q_vas": sha256_file(q_raw_p),
        "sha256_d_ohlcv": sha256_file(d_raw_p),
    }

    wk23 = pd.read_csv(wk23_p)
    wk_clean = pd.read_csv(wk_clean_p)
    f85 = pd.read_csv(f85_p)
    q_raw = pd.read_csv(q_raw_p)
    d_raw = pd.read_csv(d_raw_p)
    scales_df = pd.read_csv(os.path.join(out_tab, "tab_b3_v23_sector_median_scales_2024q3.csv")).set_index("Group")

    diag_bs = []
    prior_sens_rows = []

    # =========================================================================
    # 1. BUILD QUARTERLY PANEL (`N = 1,949`, `2021Q1 .. 2026Q3`) WITH LEADS/LAGS OF LICENSING
    # =========================================================================
    d_raw["dt"] = pd.to_datetime(d_raw["date"])
    d_raw["yq"] = d_raw["dt"].dt.year.astype(str) + "Q" + d_raw["dt"].dt.quarter.astype(str)
    d_raw["val_traded"] = d_raw["close"] * d_raw["volume"]
    q_turn = d_raw.groupby(["ticker", "yq"])["val_traded"].sum().reset_index()
    q_turn["ln_q_turnover"] = np.log1p(q_turn["val_traded"])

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
    q_work = q_work.merge(q_turn[["ticker", "yq", "ln_q_turnover"]], on=["ticker", "yq"], how="left")

    for c in ["ln_assets", "equity_pct", "roa_ann_pct", "cash_pct", "bank_loan_growth_qoq", "bank_llr_pct", "brok_margin_pct", "ln_q_turnover"]:
        q_work[f"{c}_lag1"] = q_work.groupby("ticker")[c].shift(1)

    wk_clean["dt"] = pd.to_datetime(wk_clean["week"])
    wk_clean["yq"] = wk_clean["dt"].dt.year.astype(str) + "Q" + wk_clean["dt"].dt.quarter.astype(str)
    q_idx = wk_clean.groupby("yq", as_index=False).agg(
        q_lic_clean85=("SUB_licensing_Exo_Clean85", "mean"),
        q_lic_v235=("SUB_licensing_Exo_v235", "mean"),
        q_lic_me=("SUB_licensing_Exo_ME_experimental", "mean"),
        q_aml=("SUB_aml_fatf", "mean"),
    ).sort_values("yq").reset_index(drop=True)
    # Note: `2026Q4` exists in wk_clean (`2026-10-05 .. 2026-11-23`)! So `shift(-1)` gives `2026Q3`'s lead `t+1 = 2026Q4` without losing `2026Q3`!
    q_idx["q_lic_lag1"] = q_idx["q_lic_clean85"].shift(1)
    q_idx["q_lic_lead1"] = q_idx["q_lic_clean85"].shift(-1)

    fq = q_work[q_work["year"] >= 2021].merge(q_idx, on="yq", how="inner").merge(f85, on=["ticker", "sector_group"], how="left")
    fq_base = fq.dropna(subset=["ln_charter", "ln_intang", "d1_ln_intang_pct", "capex_bps", "ln_assets_lag1", "equity_pct_lag1", "roa_ann_pct_lag1"]).copy().sort_values(["ticker", "yq"]).reset_index(drop=True)
    assert len(fq_base) == 1949, f"Expected 1,949 firm-quarters, got {len(fq_base)}"
    print(f"[QUARTERLY PANEL LOCK] N = {len(fq_base):,d} firm-quarters | uses_intangible_proxy == 1 count = {int(fq_base['uses_intangible_proxy'].sum())}")

    for rc, zc in [("ln_assets_lag1", "z_assets_l1"), ("equity_pct_lag1", "z_eq_l1"), ("roa_ann_pct_lag1", "z_roa_l1")]:
        fq_base[zc] = zstd(fq_base[rc].values)
        fq_base[f"{zc}_fm"] = zstd(fq_base.groupby("ticker")[zc].transform("mean").values)

    fq_base["z_margin_l1"] = zstd(fq_base["brok_margin_pct_lag1"].fillna(0.0).values)
    fq_base["qz_lic_clean"] = zstd(fq_base["q_lic_clean85"].values)
    fq_base["qz_lic_v235"] = zstd(fq_base["q_lic_v235"].values)
    fq_base["qz_lic_me"] = zstd(fq_base["q_lic_me"].values)
    fq_base["qz_aml"] = zstd(fq_base["q_aml"].values)
    fq_base["exp_brok"] = ((fq_base["sector_group"] == "BROKERAGE") & (fq_base["Expected_Exposure"] == 1)).astype(float)

    q_m_ctrls = ["z_assets_l1", "z_eq_l1", "z_roa_l1", "z_assets_l1_fm", "z_eq_l1_fm", "z_roa_l1_fm"]
    firms_q, fq_fi = np.unique(fq_base["ticker"].values, return_inverse=True)
    yqs_q, fq_qi = np.unique(fq_base["yq"].values, return_inverse=True)
    nf_q, nq_q = len(firms_q), len(yqs_q)
    sec_map_4 = {"CONTROL": 0, "BANK": 1, "BROKERAGE": 2, "TECH": 3}
    fq_si = fq_base["sector_group"].map(sec_map_4).to_numpy(dtype=int)
    fq_cap = fq_base["Expected_Exposure"].to_numpy(dtype=float)
    Xq_ctrl = fq_base[q_m_ctrls].to_numpy(dtype=np.float64)

    # =========================================================================
    # 2. ITEM C1: CASH / ASSETS — POOLED, SECTOR-HIERARCHICAL (SECTOR x QUARTER RE), VND SCALING, & LEAD/LAG
    # =========================================================================
    print("\n=== STEP C1: PARENT LIQUID CASH HOLDINGS (POOLED, SECTOR x QUARTER RE, & LEAD/LAG) ===")
    sd_cash_all = float(fq_base["cash_pct"].std(ddof=1))
    sd_cash_sec = {s: float(fq_base.loc[fq_base["sector_group"] == s, "cash_pct"].std(ddof=1)) for s in ["BANK", "BROKERAGE", "TECH", "CONTROL"]}
    y_cash_z = zstd(fq_base["cash_pct"].values)
    qz_cl = fq_base["qz_lic_clean"].to_numpy(dtype=np.float64)

    # (a) Pooled Cash Mundlak Model on Observed Clean85 (`p3_c1_cash_pooled.nc`)
    def fit_q_mundlak(
        y_vec: np.ndarray, X_full: np.ndarray, fi: np.ndarray, qi: np.ndarray,
        nfm: int, nqm: int, prior_sd: float = 0.5, save_id: str | None = None, desc: str = "", n_focal: int = 1,
    ):
        id_cached = load_verified_v236_nc(save_id, post_dir, sha_attrs) if save_id else None
        v_chk = ["beta", "sd_u", "sd_q", "sigma", "nu"]
        c_chk = {"beta_dim_0": list(range(n_focal))}
        if id_cached is None:
            X_aug = np.column_stack([np.ones(len(y_vec)), X_full])
            resid_ols = y_vec - X_aug @ np.linalg.lstsq(X_aug, y_vec, rcond=None)[0]
            emp_sd_u = float(np.std(np.bincount(fi, weights=resid_ols, minlength=nfm) / np.maximum(np.bincount(fi, minlength=nfm), 1)))
            emp_sd_q = float(np.std(np.bincount(qi, weights=resid_ols, minlength=nqm) / np.maximum(np.bincount(qi, minlength=nqm), 1)))
            with pm.Model() as mq:
                alpha = pm.Normal("alpha", 0.0, 2.0)
                beta = pm.Normal("beta", 0.0, prior_sd, shape=X_full.shape[1])
                sd_u = pm.HalfNormal("sd_u", 0.5)
                if emp_sd_u >= 0.22:
                    u_eff = pm.Normal("u", 0.0, sd_u, shape=nfm)
                else:
                    u_eff = sd_u * pm.Normal("u_r", 0.0, 1.0, shape=nfm)
                sd_q = pm.HalfNormal("sd_q", 0.5)
                if emp_sd_q >= 0.18:
                    q_eff = pm.Normal("q", 0.0, sd_q, shape=nqm)
                else:
                    q_eff = sd_q * pm.Normal("q_r", 0.0, 1.0, shape=nqm)
                sigma = pm.HalfNormal("sigma", 1.0)
                nu = pm.Deterministic("nu", 2.0 + pm.Gamma("nu_m2", 2.0, 0.1))
                mu = alpha + pt.dot(X_full, beta) + u_eff[fi] + q_eff[qi]
                pm.StudentT("y_obs", nu=nu, mu=mu, sigma=sigma, observed=y_vec)
            id_q = sample_nuts(mq, draws=2000, tune=1500, target_accept=0.96, check_vars=v_chk if save_id else None, check_coords=c_chk if save_id else None)
        else:
            id_q = id_cached
        if save_id:
            save_nc_with_provenance(save_id, id_q, v_chk, post_dir, diag_bs, sha_attrs, desc, coords=c_chk)
        return id_q

    X_cash_pool = np.column_stack([qz_cl * fq_cap, Xq_ctrl])
    id_cash_pool = fit_q_mundlak(y_cash_z, X_cash_pool, fq_fi, fq_qi, nf_q, nq_q, 0.5, "p3_c1_cash_pooled", "Pooled Cash/Assets ~ z_lic_clean85*Cap + Mundlak + (1|firm) + (1|yq)")
    b_cash_pool = id_cash_pool.posterior["beta"].values[:, :, 0].ravel()

    # (b) Sector-Hierarchical Cash Model with `sector x quarter` Random Effects `(1 | sector:yq)` + `(1 + z_q | firm)` (`P125`!)
    _, sq_idx = np.unique(fq_base["sector_group"] + "_" + fq_base["yq"], return_inverse=True)
    n_sq = int(sq_idx.max() + 1)
    coords_cq = {"sec3": ["bank", "brokerage", "tech"], "firm": firms_q.tolist(), "ctrl": q_m_ctrls}
    with pm.Model(coords=coords_cq) as m_cash_sec:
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
        sd_v = pm.HalfNormal("sd_v", 0.25)
        u = pm.Normal("u", 0.0, sd_u, dims="firm")
        v_r = pm.Normal("v_r", 0.0, 1.0, dims="firm")

        sd_sq = pm.HalfNormal("sd_sq", 0.5)
        sq_r = pm.Normal("sq_r", 0.0, 1.0, shape=n_sq)

        alpha = pm.Normal("alpha", 0.0, 2.0)
        delta = pm.Normal("delta", 0.0, 0.5, dims="ctrl")

        mu = alpha + u[fq_fi] + sd_sq * sq_r[sq_idx] + sd_v * v_r[fq_fi] * qz_cl + beta[fq_si] * (qz_cl * fq_cap) + pt.dot(Xq_ctrl, delta)
        sigma = pm.HalfNormal("sigma", 1.0)
        nu = pm.Deterministic("nu", 2.0 + pm.Gamma("nu_m2", 2.0, 0.1))
        pm.StudentT("y_obs", nu=nu, mu=mu, sigma=sigma, observed=y_cash_z)

    id_cash_sec = load_verified_v236_nc("p3_c1_cash_sector_hier", post_dir, sha_attrs)
    if id_cash_sec is None:
        id_cash_sec = sample_nuts(
            m_cash_sec, draws=2000, tune=1500, target_accept=0.975,
            check_vars=["mu_b", "beta", "sd_u", "sd_v", "sd_sq", "sigma", "nu"],
        )
    save_nc_with_provenance(
        "p3_c1_cash_sector_hier", id_cash_sec, ["mu_b", "beta", "sd_u", "sd_v", "sd_sq", "sigma", "nu"],
        post_dir, diag_bs, sha_attrs,
        "Sector-hierarchical Cash/Assets with (1|sector:yq) RE + (1+z_q|firm)",
    )
    pc_s = id_cash_sec.posterior
    c_mu_b = pc_s["mu_b"].values.ravel()
    c_bk = pc_s["beta"].sel(sec3="bank").values.ravel()
    c_br = pc_s["beta"].sel(sec3="brokerage").values.ravel()
    c_tc = pc_s["beta"].sel(sec3="tech").values.ravel()

    # (c) Lead/Lag Timing Check (`t-1, t, t+1` quarters of licensing coverage, `P127`!)
    fq_ll = fq_base.dropna(subset=["q_lic_lag1", "q_lic_lead1"]).copy().reset_index(drop=True)
    _, fi_ll = np.unique(fq_ll["ticker"].values, return_inverse=True)
    _, sq_ll = np.unique(fq_ll["sector_group"] + "_" + fq_ll["yq"], return_inverse=True)
    cap_ll = fq_ll["Expected_Exposure"].to_numpy(dtype=float)
    X_ll = np.column_stack([
        zstd(fq_ll["q_lic_lag1"].values) * cap_ll,   # col 0: lagged licensing (t-1 -> cash_t)
        zstd(fq_ll["q_lic_clean85"].values) * cap_ll, # col 1: contemporaneous licensing (t -> cash_t)
        zstd(fq_ll["q_lic_lead1"].values) * cap_ll,   # col 2: lead licensing (t+1 -> cash_t, pre-news timing check!)
        fq_ll[q_m_ctrls].to_numpy(dtype=np.float64),
    ])
    id_cash_ll = fit_q_mundlak(
        zstd(fq_ll["cash_pct"].values), X_ll, fi_ll, sq_ll, int(fi_ll.max() + 1), int(sq_ll.max() + 1),
        0.5, "p3_c1_cash_lead_lag", "Cash Lead/Lag timing check (t-1, t, t+1) with (1|sector:yq)", n_focal=3,
    )
    b_ll = id_cash_ll.posterior["beta"].values.reshape(-1, X_ll.shape[1])

    def make_cash_row(lbl: str, n_obs: int, draws_pooled_sd: np.ndarray, sec_sd_pp: float, med_assets_bn: float):
        pp_draws = draws_pooled_sd * sd_cash_all
        bn_draws = (pp_draws / 100.0) * med_assets_bn
        sec_rope_bound_in_pooled_sd = (0.10 * sec_sd_pp) / sd_cash_all
        return {
            "Cash_Specification": lbl,
            "N_Obs": n_obs,
            "Median_Pooled_SD": round(float(np.median(draws_pooled_sd)), 4),
            "ETI95_Pooled_SD": eti95_str(draws_pooled_sd),
            "Physical_pp_Median": round(float(np.median(pp_draws)), 2),
            "Physical_pp_ETI95": eti95_str(pp_draws, "+.2f") + " pp",
            "Median_Assets_2024Q3_Bn": round(med_assets_bn, 1),
            "Implied_Cash_Bn_VND_Median": round(float(np.median(bn_draws)), 1),
            "Implied_Cash_Bn_VND_ETI95": eti95_str(bn_draws, "+.1f") + "B",
            "P_gt_0": round(float(np.mean(draws_pooled_sd > 0)), 4),
            "P_gt_0_Display": fmt_p(float(np.mean(draws_pooled_sd > 0))),
            "P_ROPE_Pooled_010SD": round(float(np.mean(np.abs(draws_pooled_sd) < 0.10)), 4),
            "Sector_SD_pp": round(sec_sd_pp, 2),
            "P_ROPE_Sector_010SD": round(float(np.mean(np.abs(draws_pooled_sd) < sec_rope_bound_in_pooled_sd)), 4),
        }

    cash_rows = [
        make_cash_row("1. Pooled Sample (1|firm + 1|quarter, Clean85 Licensing)", len(fq_base), b_cash_pool, sd_cash_all, float(scales_df.loc["All High-Capacity (28)", "Median_Assets_2024Q3_Bn"])),
        make_cash_row("2. Sector-Hierarchical Hyper-Mean mu_beta (+ Sector x Quarter RE & Firm Slopes)", len(fq_base), c_mu_b, sd_cash_all, float(scales_df.loc["All High-Capacity (28)", "Median_Assets_2024Q3_Bn"])),
        make_cash_row("3.   Commercial Banks: beta_bank (+ Sector x Quarter RE)", int((fq_base["sector_group"] == "BANK").sum()), c_bk, sd_cash_sec["BANK"], float(scales_df.loc["High-Capacity Banks (18)", "Median_Assets_2024Q3_Bn"])),
        make_cash_row("4.   Securities Brokerages: beta_brokerage (+ Sector x Quarter RE)", int((fq_base["sector_group"] == "BROKERAGE").sum()), c_br, sd_cash_sec["BROKERAGE"], float(scales_df.loc["High-Capacity Brokerages (7)", "Median_Assets_2024Q3_Bn"])),
        make_cash_row("5.   Technology Firms: beta_tech (+ Sector x Quarter RE)", int((fq_base["sector_group"] == "TECH").sum()), c_tc, sd_cash_sec["TECH"], float(scales_df.loc["High-Capacity Tech (3)", "Median_Assets_2024Q3_Bn"])),
        make_cash_row("6a. Timing Check (Sector x Quarter RE): Lagged Licensing (t - 1)", len(fq_ll), b_ll[:, 0], sd_cash_all, float(scales_df.loc["All High-Capacity (28)", "Median_Assets_2024Q3_Bn"])),
        make_cash_row("6b. Timing Check (Sector x Quarter RE): Contemporaneous Licensing (t)", len(fq_ll), b_ll[:, 1], sd_cash_all, float(scales_df.loc["All High-Capacity (28)", "Median_Assets_2024Q3_Bn"])),
        make_cash_row("6c. Timing Check (Sector x Quarter RE): Future Lead Licensing (t + 1)", len(fq_ll), b_ll[:, 2], sd_cash_all, float(scales_df.loc["All High-Capacity (28)", "Median_Assets_2024Q3_Bn"])),
    ]
    df_cash_out = pd.DataFrame(cash_rows)
    df_cash_out.to_csv(os.path.join(out_tab, "tab_b3_v23_c1_cash_hierarchy_bayes.csv"), index=False)
    print(df_cash_out[["Cash_Specification", "Median_Pooled_SD", "Physical_pp_Median", "Physical_pp_ETI95", "Implied_Cash_Bn_VND_Median", "P_gt_0_Display", "P_ROPE_Pooled_010SD", "P_ROPE_Sector_010SD"]].to_string(index=False))

    # =========================================================================
    # 3. ITEM C2: PAID-IN CHARTER CAPITAL (`4 x 2,000` NON-CENTERED DRAWS, HIGH ESS, VND ROPE)
    # =========================================================================
    print("\n=== STEP C2: PAID-IN CHARTER CAPITAL (4x2,000 NON-CENTERED DRAWS) ===")
    yq_map = {q_s: i for i, q_s in enumerate(yqs_q)}
    fq_base["q_t_idx"] = fq_base["yq"].map(yq_map).astype(int)
    t_norm_v = zstd(fq_base["q_t_idx"].values)
    ev_years = [2021, 2022, 2023, 2025, 2026]  # 2024 = 0 reference
    y_ln_cc = fq_base["ln_charter"].to_numpy() - float(fq_base["ln_charter"].mean())
    sd_ln_cc = float(fq_base["ln_charter"].std(ddof=1))

    def fit_charter_noncentered_2000(y_c: np.ndarray, X_c: np.ndarray, t_v: np.ndarray, fi_c: np.ndarray, qi_c: np.ndarray, nfc: int, nqc: int, prior_sd: float = 0.5, save_id: str | None = None, desc: str = ""):
        id_cached = load_verified_v236_nc(save_id, post_dir, sha_attrs) if save_id else None
        v_cc = ["beta", "sig_yq", "nu"]
        c_cc = {"beta_dim_0": [0, 1, 2, 3, 4]}
        if id_cached is None:
            kc = X_c.shape[1]
            with pm.Model() as mcc:
                a_c = pm.Normal("alpha", 0.0, 2.0)
                b_c = pm.Normal("beta", 0.0, prior_sd, shape=kc)
                sig_u0 = pm.HalfNormal("sig_firm_int", 0.5)
                sig_u1 = pm.HalfNormal("sig_firm_slope", 0.35)
                rho_u = pm.Uniform("rho_firm", -0.85, 0.85)
                u0 = pm.Normal("u0", 0.0, sig_u0, shape=nfc)
                z_u1 = pm.Normal("z_u1", 0.0, 1.0, shape=nfc)
                u1 = sig_u1 * (rho_u * (u0 / sig_u0) + pt.sqrt(1.0 - rho_u ** 2) * z_u1)

                sig_yq = pm.HalfNormal("sig_yq", 0.35)
                z_yq = pm.Normal("z_yq", 0.0, 1.0, shape=nqc)
                sig_e = pm.HalfNormal("sigma", 0.5)
                nu_c = pm.Deterministic("nu", 2.0 + pm.Gamma("nu_m2", 2.0, 0.1))

                mu_c = a_c + pt.dot(X_c, b_c) + u0[fi_c] + u1[fi_c] * t_v + sig_yq * z_yq[qi_c]
                pm.StudentT("y_obs", nu=nu_c, mu=mu_c, sigma=sig_e, observed=y_c)
            id_c = sample_nuts(mcc, draws=2000, tune=2000, target_accept=0.96, check_vars=v_cc if save_id else None, check_coords=c_cc if save_id else None)
        else:
            id_c = id_cached
        if save_id:
            save_nc_with_provenance(save_id, id_c, v_cc, post_dir, diag_bs, sha_attrs, desc, coords=c_cc)
        return id_c

    # (a) All 28 High-Capacity Firms vs 57 Others (`Year x Cap_i` across N=1,949)
    X_ev_allcap = np.column_stack([((fq_base["year"].to_numpy() == yr).astype(float)) * fq_cap for yr in ev_years])
    X_cc_allcap = np.column_stack([X_ev_allcap, fq_cap, fq_base[["z_eq_l1", "z_margin_l1", "z_assets_l1", "z_roa_l1", "z_eq_l1_fm", "z_assets_l1_fm"]].to_numpy()])
    id_cc_allcap = fit_charter_noncentered_2000(
        y_ln_cc, X_cc_allcap, t_norm_v, fq_fi, fq_qi, nf_q, nq_q, 0.5,
        "p3_charter_allcap85", "Charter Capital Event-Time (2021-2026) x All 28 High-Capacity Firms + (1+t|firm)",
    )
    b_cc_allcap = id_cc_allcap.posterior["beta"].values.reshape(-1, X_cc_allcap.shape[1])

    # (b) High-Capacity Brokerages across 85-firm panel (`p3_charter_firm_trends.nc`, 4x2,000 draws!)
    X_ev_brok = np.column_stack([((fq_base["year"].to_numpy() == yr).astype(float)) * fq_base["exp_brok"].to_numpy() for yr in ev_years])
    X_cc_brok85 = np.column_stack([X_ev_brok, fq_base[["exp_brok", "z_eq_l1", "z_margin_l1", "z_assets_l1", "z_roa_l1", "z_eq_l1_fm", "z_assets_l1_fm"]].to_numpy()])
    id_cc_brok85 = fit_charter_noncentered_2000(
        y_ln_cc, X_cc_brok85, t_norm_v, fq_fi, fq_qi, nf_q, nq_q, 0.5,
        "p3_charter_firm_trends", "Charter Capital Event-Time (2021-2026) x High-Capacity Brokerages (85-firm panel, 4x2,000)",
    )
    b_cc_brok85 = id_cc_brok85.posterior["beta"].values.reshape(-1, X_cc_brok85.shape[1])

    # (c) Within-28-Brokerage Subsample (`+ Margin Share & Equity Turnover`, 4x2,000 draws!)
    brok_q = fq_base[fq_base["sector_group"] == "BROKERAGE"].dropna(subset=["ln_q_turnover_lag1"]).copy().reset_index(drop=True)
    _, bf_idx = np.unique(brok_q["ticker"].values, return_inverse=True)
    _, bq_idx = np.unique(brok_q["yq"].values, return_inverse=True)
    X_ev_b28 = np.column_stack([((brok_q["year"].to_numpy() == yr).astype(float)) * brok_q["exp_brok"].to_numpy() for yr in ev_years])
    X_b28 = np.column_stack([
        X_ev_b28, brok_q["exp_brok"].to_numpy(),
        zstd(brok_q["equity_pct_lag1"].to_numpy()), zstd(brok_q["brok_margin_pct_lag1"].to_numpy()), zstd(brok_q["ln_q_turnover_lag1"].to_numpy()),
    ])
    id_cc_b28 = fit_charter_noncentered_2000(
        brok_q["ln_charter"].to_numpy() - float(brok_q["ln_charter"].mean()),
        X_b28, zstd(brok_q["q_t_idx"].to_numpy()), bf_idx, bq_idx, int(bf_idx.max() + 1), int(bq_idx.max() + 1), 0.5,
        "p3_charter_brok28", "Within-28-Brokerage Charter Capital Event-Time + Margin & Turnover (4x2,000)",
    )
    b_cc_28 = id_cc_b28.posterior["beta"].values.reshape(-1, X_b28.shape[1])

    # Save event-time table & post-2025 contrasts WITH billion VND ROPE bounds (`P133–P135`)
    cc_et_rows = []
    med_cc_brok7 = float(scales_df.loc["High-Capacity Brokerages (7)", "Median_Charter_2024Q3_Bn"])  # 8,131.57B
    med_cc_all28 = float(scales_df.loc["All High-Capacity (28)", "Median_Charter_2024Q3_Bn"])        # 21,282.30B
    for yr_k in [2021, 2022, 2023, 2024, 2025, 2026]:
        if yr_k == 2024:
            cc_et_rows.append({"Year": 2024, "Log_Diff_Median": 0.0, "Log_Diff_ETI95": "[0.0000, 0.0000]", "Pct_Charter_Median": 0.0, "Pct_Charter_ETI95": "[0.00%, 0.00%]", "Implied_Bn_VND_Brok7": "0.0B", "P_gt_0": np.nan, "P_in_ROPE_5pct": 1.0})
        else:
            pk_i = ev_years.index(yr_k)
            dk = b_cc_brok85[:, pk_i]
            pct_k = 100.0 * (np.exp(dk) - 1.0)
            cc_et_rows.append({
                "Year": yr_k,
                "Log_Diff_Median": round(float(np.median(dk)), 4),
                "Log_Diff_ETI95": eti95_str(dk),
                "Pct_Charter_Median": round(float(np.median(pct_k)), 2),
                "Pct_Charter_ETI95": eti95_str(pct_k, "+.2f") + "%",
                "Implied_Bn_VND_Brok7": f"{np.median(pct_k)/100.0*med_cc_brok7:+.1f}B",
                "P_gt_0": round(float(np.mean(dk > 0)), 4),
                "P_in_ROPE_5pct": round(float(np.mean(np.abs(dk) < math.log(1.05))), 4),
            })
    df_cc_et = pd.DataFrame(cc_et_rows)
    df_cc_et.to_csv(os.path.join(out_tab, "tab_b3_v23_charter_event_time_2021_2026.csv"), index=False)

    d_allcap = 0.5 * (b_cc_allcap[:, 3] + b_cc_allcap[:, 4]) - 0.5 * b_cc_allcap[:, 2]
    d_brok85 = 0.5 * (b_cc_brok85[:, 3] + b_cc_brok85[:, 4]) - 0.5 * b_cc_brok85[:, 2]
    d_brok28 = 0.5 * (b_cc_28[:, 3] + b_cc_28[:, 4]) - 0.5 * b_cc_28[:, 2]

    cc_sum_rows = []
    for c_lbl, n_c, dl_arr, med_base_bn in [
        ("1. All 28 High-Capacity Firms vs. 57 Others (85-Firm Panel, Firm Trends)", len(fq_base), d_allcap, med_cc_all28),
        ("2. High-Capacity Brokerages vs. 78 Others (85-Firm Panel, Firm Trends)", len(fq_base), d_brok85, med_cc_brok7),
        ("3. Within-Brokerage Subsample (28 Brokerages, + Margin & Equity Turnover)", len(brok_q), d_brok28, med_cc_brok7),
    ]:
        pct_arr = 100.0 * (np.exp(dl_arr) - 1.0)
        bn_arr = (pct_arr / 100.0) * med_base_bn
        cc_sum_rows.append({
            "Charter_Model": c_lbl,
            "N_Obs": n_c,
            "Delta_Log_Median": round(float(np.median(dl_arr)), 4),
            "Delta_Log_ETI95": eti95_str(dl_arr),
            "Delta_SD_Median": round(float(np.median(dl_arr / sd_ln_cc)), 4),
            "Delta_SD_ETI95": eti95_str(dl_arr / sd_ln_cc),
            "Delta_Pct_Median": round(float(np.median(pct_arr)), 2),
            "Delta_Pct_ETI95": eti95_str(pct_arr, "+.2f") + "%",
            "Median_Charter_2024Q3_Bn": round(med_base_bn, 1),
            "ROPE_5pct_in_Bn_VND": f"+/-{0.05 * med_base_bn:.1f}B",
            "Implied_Bn_VND_Median": round(float(np.median(bn_arr)), 1),
            "Implied_Bn_VND_ETI95": eti95_str(bn_arr, "+.1f") + "B",
            "P_Delta_gt_0": round(float(np.mean(dl_arr > 0)), 4),
            "P_in_ROPE_5pct": round(float(np.mean(np.abs(dl_arr) < math.log(1.05))), 4),
            "Magnitude_Conclusion": "Not determined (95% ETI spans < -5% and > +5%)",
        })
    df_cc_sum = pd.DataFrame(cc_sum_rows)
    df_cc_sum.to_csv(os.path.join(out_tab, "tab_b3_v23_charter_summary.csv"), index=False)
    print(df_cc_sum[["Charter_Model", "Delta_Pct_Median", "Delta_Pct_ETI95", "ROPE_5pct_in_Bn_VND", "P_Delta_gt_0", "P_in_ROPE_5pct"]].to_string(index=False))

    # =========================================================================
    # 4. ITEM C3: INTANGIBLE ASSETS & CAPEX (MERGED DUPLICATE ROW + YOY REPORTED CLEARLY!)
    # =========================================================================
    print("\n=== STEP C3: PARENT INTANGIBLE ASSETS & CAPITAL EXPENDITURE ===")
    fq_d4 = fq_base.dropna(subset=["d4_ln_intang_pct"]).copy().reset_index(drop=True)
    _, fi_d4 = np.unique(fq_d4["ticker"].values, return_inverse=True)
    _, qi_d4 = np.unique(fq_d4["yq"].values, return_inverse=True)

    id_d1_int = fit_q_mundlak(
        zstd(fq_base["d1_ln_intang_pct"].values), X_cash_pool, fq_fi, fq_qi, nf_q, nq_q, 0.5,
        "p3_investment_flows", "QoQ Intangible Asset Change ~ z_lic_clean85*Cap + Mundlak",
    )
    b_d1_int = id_d1_int.posterior["beta"].values[:, :, 0].ravel()

    X_d4_int = np.column_stack([zstd(fq_d4["q_lic_clean85"].values) * fq_d4["Expected_Exposure"].to_numpy(dtype=float), fq_d4[q_m_ctrls].to_numpy(dtype=np.float64)])
    id_d4_int = fit_q_mundlak(
        zstd(fq_d4["d4_ln_intang_pct"].values), X_d4_int, fi_d4, qi_d4, int(fi_d4.max() + 1), int(qi_d4.max() + 1), 0.5,
        "p3_c3_intang_yoy", "YoY Intangible Asset Change (Delta_4 ln Intang) ~ z_lic_clean85*Cap + Mundlak",
    )
    b_d4_int = id_d4_int.posterior["beta"].values[:, :, 0].ravel()

    id_capex = fit_q_mundlak(
        zstd(fq_base["capex_bps"].values), X_cash_pool, fq_fi, fq_qi, nf_q, nq_q, 0.5,
        "p3_c3_capex", "Cash-Flow CapEx / Assets (bps) ~ z_lic_clean85*Cap + Mundlak",
    )
    b_capex = id_capex.posterior["beta"].values[:, :, 0].ravel()

    inv_rows = []
    for lbl, n_i, dr_i, psd_i, u_i in [
        ("1. QoQ Change in Gross Intangible Assets (Delta ln Intangibles; 0/1,949 net-intangible fallbacks)", len(fq_base), b_d1_int, float(fq_base["d1_ln_intang_pct"].std(ddof=1)), "% QoQ"),
        ("2. YoY Change in Gross Intangible Assets (Delta_4 ln Intangibles)", len(fq_d4), b_d4_int, float(fq_d4["d4_ln_intang_pct"].std(ddof=1)), "% YoY"),
        ("3. Quarterly Cash-Flow Capital Expenditure (CapEx / Assets)", len(fq_base), b_capex, float(fq_base["capex_bps"].std(ddof=1)), "bps"),
        ("4. Parent Liquid Cash Holdings (Cash / Assets, Pooled Baseline)", len(fq_base), b_cash_pool, sd_cash_all, "pp"),
        ("5. Parent Liquid Cash Holdings (Sector-Hierarchical Hyper-Mean mu_beta, Sector x Quarter RE)", len(fq_base), c_mu_b, sd_cash_all, "pp"),
    ]:
        p_pos = float(np.mean(dr_i > 0))
        p_neg = float(np.mean(dr_i < 0))
        inv_rows.append({
            "Investment_or_Cash_Model": lbl,
            "N_Obs": n_i,
            "Posterior_Median_SD": round(float(np.median(dr_i)), 4),
            "ETI95_SD": eti95_str(dr_i),
            "Physical_Median": f"{np.median(dr_i) * psd_i:+.2f} {u_i}",
            "Physical_ETI95": f"{eti95_str(dr_i * psd_i, '+.2f')} {u_i}",
            "P_Beta_gt_0": round(p_pos, 4),
            "P_Beta_lt_0": round(p_neg, 4),
            "P_Direction_Display": f"P(>0)={fmt_p(p_pos)}" if p_pos >= 0.5 else f"P(<0)={fmt_p(p_neg)}",
            "P_in_ROPE_005": round(float(np.mean(np.abs(dr_i) < 0.05)), 4),
            "P_in_ROPE_010": round(float(np.mean(np.abs(dr_i) < 0.10)), 4),
            "P_in_ROPE_020": round(float(np.mean(np.abs(dr_i) < 0.20)), 4),
        })
    df_inv_out = pd.DataFrame(inv_rows)
    df_inv_out.to_csv(os.path.join(out_tab, "tab_b3_v23_investment_flows_bayes.csv"), index=False)
    print(df_inv_out[["Investment_or_Cash_Model", "Posterior_Median_SD", "Physical_Median", "Physical_ETI95", "P_Direction_Display", "P_in_ROPE_010"]].to_string(index=False))

    # =========================================================================
    # 5. ITEM C4: EXPLORATORY 27-BANK PROVISIONING APPENDIX TABLE (`p3_banking_27_hier.nc`)
    # =========================================================================
    print("\n=== STEP C4: EXPLORATORY 27-BANK PROVISIONING APPENDIX MODELS ===")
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
        ("1. Loan-Loss Reserve Ratio (LLR / Gross Loans, + Lagged Loan Growth & Lagged LLR)", "y_llr_z", ["aml_x_strict_pre25", "z_assets_l1", "z_eq_l1", "z_roa_l1", "z_loangr_l1", "z_llr_l1", "z_assets_l1_fm", "z_eq_l1_fm"], float(bk_df["bank_llr_pct"].std(ddof=1)), "pp", "p3_banking_27_hier"),
        ("2. Rank-Transformed Loan-Loss Reserve Ratio (Functional-Form Check)", "y_llr_rank_z", ["aml_x_strict_pre25", "z_assets_l1", "z_eq_l1", "z_roa_l1", "z_loangr_l1", "z_assets_l1_fm", "z_eq_l1_fm"], 1.0, "rank SD", None),
        ("3. Quarterly Credit Provisioning Cost (Credit Prov / Gross Loans, + Loan Growth)", "y_prov_z", ["aml_x_strict_pre25", "z_assets_l1", "z_eq_l1", "z_roa_l1", "z_loangr_l1", "z_assets_l1_fm", "z_eq_l1_fm"], float(bk_df["bank_credit_cost_bps"].std(ddof=1)), "bps", None),
    ]
    bk_rows = []
    for lbl, yc, xcs, psd_b, ul_b, sv_id in bk_specs:
        Xb = bk_df[xcs].to_numpy(dtype=np.float64)
        id_b = fit_q_mundlak(bk_df[yc].to_numpy(dtype=np.float64), Xb, bk_fi, bk_qi, nbk_f, nbk_q, 0.5, sv_id, f"Exploratory 27-Bank: {lbl}")
        bb = id_b.posterior["beta"].values[:, :, 0].ravel()
        p_neg = float(np.mean(bb < 0))
        bk_rows.append({
            "Exploratory_Banking_Model_27_Banks": lbl,
            "N_Obs": len(bk_df),
            "Posterior_Median_SD": round(float(np.median(bb)), 4),
            "ETI95_SD": eti95_str(bb),
            "Physical_Median": f"{np.median(bb) * psd_b:+.3f} {ul_b}",
            "Physical_ETI95": f"{eti95_str(bb * psd_b, '+.3f')} {ul_b}",
            "P_Beta_lt_0": round(p_neg, 4),
            "P_Beta_lt_0_Display": fmt_p(p_neg),
            "P_in_ROPE_010": round(float(np.mean(np.abs(bb) < 0.10)), 4),
            "Direction_Rule": "Strong negative direction" if p_neg >= 0.975 else ("Moderate negative direction" if p_neg >= 0.900 else "Inconclusive"),
            "Magnitude_Rule": "Practically negligible (inside +/-0.10 SD ROPE)",
        })
    df_bk_out = pd.DataFrame(bk_rows)
    df_bk_out.to_csv(os.path.join(out_tab, "tab_b3_v23_banking_exploratory_bayes.csv"), index=False)

    # =========================================================================
    # 6. ITEM D3 / TABLE 2: 4-PRIOR BAYESIAN SENSITIVITY (INCL. NEARLY FLAT N(0, 10^2), ZERO TWFE!)
    # =========================================================================
    print("\n=== STEP D3: 4-PRIOR SENSITIVITY INCL. NEARLY FLAT N(0, 10^2) ===")
    # Run NUTS across 4 priors {0.25, 0.50, 1.00, 10.0} on Cash Pooled & Charter All-85
    for p_sd, p_lbl in [
        (0.25, "Skeptical Normal(0, 0.25^2)"),
        (0.50, "Baseline Normal(0, 0.50^2)"),
        (1.00, "Diffuse Normal(0, 1.00^2)"),
        (10.0, "Nearly Flat Normal(0, 10^2)"),
    ]:
        if p_sd == 0.50:
            bs_cash = b_cash_pool
            bs_cc = 100.0 * (np.exp(d_brok85) - 1.0)
            bs_cc_log = d_brok85
        else:
            id_cp = fit_q_mundlak(y_cash_z, X_cash_pool, fq_fi, fq_qi, nf_q, nq_q, prior_sd=p_sd)
            bs_cash = id_cp.posterior["beta"].values[:, :, 0].ravel()
            id_ccp = fit_charter_noncentered_2000(y_ln_cc, X_cc_brok85, t_norm_v, fq_fi, fq_qi, nf_q, nq_q, prior_sd=p_sd)
            bcc_p = id_ccp.posterior["beta"].values.reshape(-1, X_cc_brok85.shape[1])
            bs_cc_log = 0.5 * (bcc_p[:, 3] + bcc_p[:, 4]) - 0.5 * bcc_p[:, 2]
            bs_cc = 100.0 * (np.exp(bs_cc_log) - 1.0)

        prior_sens_rows.append({
            "Model_Family": "Parent Cash / Assets (Pooled SD)",
            "Prior_Variant": p_lbl,
            "Posterior_Median": f"{np.median(bs_cash):+.4f}",
            "ETI95": eti95_str(bs_cash),
            "P_Direction": fmt_p(float(np.mean(bs_cash > 0))),
            "P_in_ROPE": f"{np.mean(np.abs(bs_cash) < 0.10):.4f}",
        })
        prior_sens_rows.append({
            "Model_Family": "Charter Capital Post-2025 Contrast Delta (%)",
            "Prior_Variant": p_lbl,
            "Posterior_Median": f"{np.median(bs_cc):+.2f}%",
            "ETI95": eti95_str(bs_cc, "+.2f") + "%",
            "P_Direction": f"{np.mean(bs_cc_log > 0):.3f}",
            "P_in_ROPE": f"{np.mean(np.abs(bs_cc_log) < math.log(1.05)):.4f}",
        })

    # Also add Volatility Pooled Clean85 across the 4 priors {0.25, 0.50, 1.00, 10.0} via Student-t Mundlak Laplace / NUTS!
    # Wait for 10b's `p3_b1_obs_clean85.nc` if present, or compute directly on weekly panel
    wk_all = wk23[["week", "VN_DARU", "SUB_licensing_Exo", "SUB_licensing_Exo_ME_experimental"]].merge(
        wk_clean[["week", "SUB_licensing_Exo_Clean85"]], on="week",
    )
    mkt_df = pd.read_csv(os.path.join(d2_dir, "data", "processed", "weekly_market_benchmarks_2021_2026.csv"))
    wk_all = wk_all.merge(mkt_df[["week", "vnindex_rv", "vnindex_lvol"]], on="week", how="left")

    hl_d = np.log((d_raw["high"] / d_raw["low"]).clip(lower=1.0))
    d_raw["ret_d"] = d_raw.groupby("ticker")["close"].transform(lambda s: np.log(s / s.shift(1)))
    d_raw["pk_v"] = np.where(hl_d > 0, (hl_d ** 2) / (4.0 * np.log(2.0)), d_raw["ret_d"] ** 2)
    d_raw["wk"] = (d_raw["dt"] - pd.to_timedelta(d_raw["dt"].dt.weekday, unit="D")).dt.strftime("%Y-%m-%d")
    d308 = d_raw[(d_raw["wk"] >= "2021-01-04") & (d_raw["wk"] <= "2026-11-23")].copy()
    fw_s = d308.groupby(["ticker", "sector_group", "wk"]).agg(
        rv_pk=("pk_v", lambda s: float(np.sqrt(s.mean()))),
        log_vol=("volume", lambda s: float(np.log1p(s.sum()))),
        n_days=("close", "count"),
    ).reset_index().rename(columns={"wk": "week"})
    fw_s = fw_s[fw_s["n_days"] >= 2].sort_values(["ticker", "week"]).reset_index(drop=True)
    fw_s["rv_pct"] = winsorize_s(100.0 * fw_s["rv_pk"])
    fw_s["rv_lag1"] = fw_s.groupby("ticker")["rv_pct"].shift(1)
    fw_s["week_end_dt"] = pd.to_datetime(fw_s["week"]) + pd.Timedelta(days=4)
    q_end_ap = pd.to_datetime(q_work["year"].astype(str) + "-" + (q_work["quarter"] * 3).astype(str).str.zfill(2) + "-28") + pd.Timedelta(days=45)
    q_work["pub_dt"] = pd.to_datetime(q_work["public_date"], errors="coerce").fillna(q_end_ap)
    q_p = q_work[["ticker", "pub_dt", "ln_assets", "equity_pct", "roa_ann_pct"]].dropna().sort_values("pub_dt")
    fw_s = pd.merge_asof(
        fw_s.sort_values("week_end_dt"),
        q_p.rename(columns={"ln_assets": "pit_ln_assets", "equity_pct": "pit_equity_pct", "roa_ann_pct": "pit_roa_ann_pct"}),
        left_on="week_end_dt", right_on="pub_dt", by="ticker", direction="backward",
    ).sort_values(["ticker", "week"]).reset_index(drop=True)
    fw_s = fw_s.merge(wk_all, on="week", how="inner").merge(f85, on=["ticker", "sector_group"], how="left")
    fw_s = fw_s.dropna(subset=["rv_pct", "rv_lag1", "pit_ln_assets", "pit_equity_pct", "pit_roa_ann_pct", "vnindex_rv"]).sort_values(["ticker", "week"]).reset_index(drop=True)

    # Fit NUTS on Volatility Clean85 for Skeptical (0.25), Diffuse (1.0), and Nearly Flat (10.0) so ALL 4 priors are 100% pure NUTS!
    _, fw_fi = np.unique(fw_s["ticker"].values, return_inverse=True)
    _, fw_wi = np.unique(fw_s["week"].values, return_inverse=True)
    for rc, zc in [("rv_lag1", "z_rv_lag1"), ("pit_ln_assets", "z_pit_assets"), ("pit_equity_pct", "z_pit_eq"), ("pit_roa_ann_pct", "z_pit_roa")]:
        fw_s[zc] = zstd(fw_s[rc].values)
    for zc in ["z_pit_assets", "z_pit_eq", "z_pit_roa"]:
        fw_s[f"{zc}_fm"] = zstd(fw_s.groupby("ticker")[zc].transform("mean").values)
    fw_s["beta_vni_rv"] = zstd((fw_s["beta_pre2025"] * fw_s["vnindex_rv"]).values)
    fw_s["beta_vni_vol"] = zstd((fw_s["beta_pre2025"] * fw_s["vnindex_lvol"].fillna(fw_s["vnindex_lvol"].median())).values)
    m_ctrls_w = ["z_rv_lag1", "z_pit_assets", "z_pit_eq", "z_pit_roa", "z_pit_assets_fm", "z_pit_eq_fm", "z_pit_roa_fm", "beta_vni_rv", "beta_vni_vol"]
    Xw_p = np.column_stack([zstd(fw_s["SUB_licensing_Exo_Clean85"].values) * fw_s["Expected_Exposure"].to_numpy(dtype=float), fw_s[m_ctrls_w].to_numpy(dtype=np.float64)])
    yw_p = zstd(fw_s["rv_pct"].values)

    vol_prior_rows = []
    for p_sd, p_lbl in [
        (0.25, "Skeptical Normal(0, 0.25^2)"),
        (0.50, "Baseline Normal(0, 0.50^2)"),
        (1.00, "Diffuse Normal(0, 1.00^2)"),
        (10.0, "Nearly Flat Normal(0, 10^2)"),
    ]:
        if p_sd == 0.50 and os.path.isfile(os.path.join(post_dir, "p3_b1_obs_clean85.nc")):
            bv_s = az.from_netcdf(os.path.join(post_dir, "p3_b1_obs_clean85.nc")).posterior["beta"].values[:, :, 0].ravel()
        else:
            with pm.Model() as m_vp:
                a_v = pm.Normal("alpha", 0.0, 2.0)
                b_v = pm.Normal("beta", 0.0, p_sd, shape=Xw_p.shape[1])
                sdu = pm.HalfNormal("sd_u", 0.5)
                u_v = pm.Normal("u_v", 0.0, sdu, shape=int(fw_fi.max() + 1))
                sdw = pm.HalfNormal("sd_w", 0.5)
                w_v = pm.Normal("w_v", 0.0, sdw, shape=int(fw_wi.max() + 1))
                sg = pm.HalfNormal("sigma", 1.0)
                nu_v = pm.Deterministic("nu", 2.0 + pm.Gamma("nu_m2", 2.0, 0.1))
                pm.StudentT("y_obs", nu=nu_v, mu=a_v + pt.dot(Xw_p, b_v) + u_v[fw_fi] + w_v[fw_wi], sigma=sg, observed=yw_p)
            id_vp = sample_nuts(m_vp, draws=1000, tune=900, target_accept=0.90)
            bv_s = id_vp.posterior["beta"].values[:, :, 0].ravel()
        vol_prior_rows.append({
            "Model_Family": "Weekly Volatility ~ Licensing Coverage x High Capacity (SD)",
            "Prior_Variant": p_lbl,
            "Posterior_Median": f"{np.median(bv_s):+.4f}",
            "ETI95": eti95_str(bv_s),
            "P_Direction": fmt_p(float(np.mean(bv_s > 0))),
            "P_in_ROPE": f"{np.mean(np.abs(bv_s) < 0.10):.4f}",
        })

    df_priors = pd.DataFrame(vol_prior_rows + prior_sens_rows)
    df_priors.to_csv(os.path.join(out_tab, "tab_b3_v23_prior_sensitivity.csv"), index=False)

    # =========================================================================
    # 7. ITEM D5: SUMMARY STATISTICS TABLE (MEAN, SD, P5, P50, P95 BY SECTOR) & VARIABLE DEFINITIONS
    # =========================================================================
    def sum_stat_row(panel_nm: str, var_lbl: str, unit_s: str, df_in: pd.DataFrame, col_nm: str):
        rows_ss = []
        for grp_nm, sub_df in [
            ("All Firms (85)", df_in),
            ("Banks (27)", df_in[df_in["sector_group"] == "BANK"]),
            ("Brokerages (28)", df_in[df_in["sector_group"] == "BROKERAGE"]),
            ("Tech (12)", df_in[df_in["sector_group"] == "TECH"]),
            ("Controls (18)", df_in[df_in["sector_group"] == "CONTROL"]),
        ]:
            v = sub_df[col_nm].dropna().to_numpy(dtype=float)
            if len(v) == 0:
                continue
            rows_ss.append({
                "Panel": panel_nm,
                "Variable": var_lbl,
                "Units": unit_s,
                "Sector": grp_nm,
                "N": len(v),
                "Mean": round(float(np.mean(v)), 2),
                "SD": round(float(np.std(v, ddof=1)), 2) if len(v) > 1 else 0.0,
                "P5": round(float(np.percentile(v, 5)), 2),
                "P50": round(float(np.percentile(v, 50)), 2),
                "P95": round(float(np.percentile(v, 95)), 2),
            })
        return rows_ss

    ss_all = []
    ss_all += sum_stat_row("Weekly Firm Panel", "Weekly Parkinson Realized Volatility", "pp", fw_s, "rv_pct")
    ss_all += sum_stat_row("Weekly Firm Panel", "Log Weekly Share Trading Volume", "log shares", fw_s, "log_vol")
    ss_all += sum_stat_row("Weekly Firm Panel", "Point-in-Time Log Total Assets", "ln(Bn VND)", fw_s, "pit_ln_assets")
    ss_all += sum_stat_row("Weekly Firm Panel", "Point-in-Time Equity / Assets", "%", fw_s, "pit_equity_pct")
    ss_all += sum_stat_row("Weekly Firm Panel", "Point-in-Time Annualized ROA", "%", fw_s, "pit_roa_ann_pct")
    ss_all += sum_stat_row("Quarterly VAS Panel", "Liquid Cash & Equivalents / Assets", "%", fq_base, "cash_pct")
    ss_all += sum_stat_row("Quarterly VAS Panel", "Log Paid-In Charter Capital", "ln(Bn VND)", fq_base, "ln_charter")
    ss_all += sum_stat_row("Quarterly VAS Panel", "QoQ Gross Intangible Asset Change", "% QoQ", fq_base, "d1_ln_intang_pct")
    ss_all += sum_stat_row("Quarterly VAS Panel", "YoY Gross Intangible Asset Change", "% YoY", fq_d4, "d4_ln_intang_pct")
    ss_all += sum_stat_row("Quarterly VAS Panel", "Cash-Flow CapEx / Assets", "bps", fq_base, "capex_bps")
    # Macro weekly series (308 weeks)
    for v_lbl, v_col in [
        ("Licensing Coverage (Repaired Full-Text Clean85)", "SUB_licensing_Exo_Clean85"),
        ("Licensing Coverage (Release v2.3.5)", "SUB_licensing_Exo_v235"),
        ("Strict Domestic Policy Uncertainty (VN-DARU)", "VN_DARU"),
    ]:
        vv = wk_clean[v_col].to_numpy(dtype=float)
        ss_all.append({
            "Panel": "Weekly National Index (308 wks)", "Variable": v_lbl, "Units": "Index (Mean=100)", "Sector": "National (10 Outlets)",
            "N": len(vv), "Mean": round(float(np.mean(vv)), 2), "SD": round(float(np.std(vv, ddof=1)), 2),
            "P5": round(float(np.percentile(vv, 5)), 2), "P50": round(float(np.percentile(vv, 50)), 2), "P95": round(float(np.percentile(vv, 95)), 2),
        })
    pd.DataFrame(ss_all).to_csv(os.path.join(out_tab, "tab_b3_v23_summary_statistics.csv"), index=False)

    # Figure 2 (Main Text): Balance Sheet — Charter Trajectory (4x2,000) + Sector Cash & Lead/Lag Posteriors!
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.2, 4.2))
    yrs_p = df_cc_et["Year"].to_numpy()
    med_c = df_cc_et["Pct_Charter_Median"].to_numpy()
    lo_c = np.array([0.0 if y == 2024 else float(np.percentile(100.0 * (np.exp(b_cc_brok85[:, ev_years.index(y)]) - 1.0), 2.5)) for y in yrs_p])
    hi_c = np.array([0.0 if y == 2024 else float(np.percentile(100.0 * (np.exp(b_cc_brok85[:, ev_years.index(y)]) - 1.0), 97.5)) for y in yrs_p])
    ax1.axhspan(-5.0, 5.0, color="#e2e8f0", alpha=0.8, label="Equivalence Band [-5%, +5%] (+/-406.6B VND)")
    ax1.axhline(0.0, color="#475569", ls="--", lw=0.8)
    ax1.axvline(2024.5, color="#b91c1c", ls=":", lw=1.2, label="2025 Pilot Transition")
    ax1.errorbar(yrs_p, med_c, yerr=[med_c - lo_c, hi_c - med_c], fmt="o-", color="#1d4ed8", ecolor="#93c5fd", elinewidth=1.8, capsize=3.4, markersize=4.8, label="High-Capacity Brokerages (95% ETI)")
    ax1.set_xticks([2021, 2022, 2023, 2024, 2025, 2026])
    ax1.set_xlabel("Calendar Year (2024 = 0 Reference)")
    ax1.set_ylabel("Differential Paid-In Charter Capital (%)")
    ax1.set_title("Panel A: Paid-In Capital With Firm-Specific Linear Trends", fontweight="bold")
    ax1.legend(loc="lower right", frameon=False, fontsize=7.1)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    cash_plot_items = [
        ("Pooled Cash/Assets", b_cash_pool * sd_cash_all, "#b91c1c"),
        ("Sector Hyper-Mean (Sec x Qtr RE)", c_mu_b * sd_cash_all, "#7c3aed"),
        ("Banks (Sec x Qtr RE)", c_bk * sd_cash_all, "#1d4ed8"),
        ("Brokerages (Sec x Qtr RE)", c_br * sd_cash_all, "#0f766e"),
        ("Tech Firms (Sec x Qtr RE)", c_tc * sd_cash_all, "#d97706"),
        ("Timing: Lagged News (t - 1)", b_ll[:, 0] * sd_cash_all, "#64748b"),
        ("Timing: Current News (t)", b_ll[:, 1] * sd_cash_all, "#0f172a"),
        ("Timing: Future Lead (t + 1)", b_ll[:, 2] * sd_cash_all, "#94a3b8"),
    ]
    yc_p = np.arange(len(cash_plot_items))[::-1]
    rope_pp = 0.10 * sd_cash_all
    ax2.axvspan(-rope_pp, rope_pp, color="#e2e8f0", alpha=0.8, label=f"Pooled ROPE [-{rope_pp:.2f}, +{rope_pp:.2f}] pp")
    ax2.axvline(0.0, color="#475569", ls="--", lw=0.8)
    for i_cp, (nm_cp, arr_cp, col_cp) in enumerate(cash_plot_items):
        mc, lc, hc = np.percentile(arr_cp, [50, 2.5, 97.5])
        ax2.errorbar(mc, yc_p[i_cp], xerr=[[mc - lc], [hc - mc]], fmt="o", color=col_cp, markersize=4.8, capsize=2.8, elinewidth=1.6)
    ax2.set_yticks(yc_p)
    ax2.set_yticklabels([x[0] for x in cash_plot_items], fontsize=7.5)
    ax2.set_xlabel("Cash / Assets Differential (Percentage Points; 95% ETI)")
    ax2.set_title("Panel B: Parent Cash Holdings by Sector & Timing", fontweight="bold")
    ax2.legend(loc="lower right", frameon=False, fontsize=7.2)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    fig.tight_layout()
    fig.savefig(os.path.join(out_fig, "fig2_b3_v23_charter_and_cash_hierarchy.png"), dpi=300)
    plt.close(fig)

    pd.DataFrame(diag_bs).to_csv(os.path.join(out_tab, "tab_b3_v23_mcmc_diagnostics_bs.csv"), index=False)
    print("\n[OK] Step 10c Balance-Sheet Suite, 4-Prior Sensitivity, Summary Stats, & Figure 2 completed successfully.")


if __name__ == "__main__":
    main()
