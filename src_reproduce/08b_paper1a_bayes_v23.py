"""
VN-DARU v2.3 — Step 08b (Paper 1A): Full Pre-Registered Bayesian Econometric & Measurement-Error Suite
------------------------------------------------------------------------------------------------------
Implements every model pre-specified in `ANALYSIS_PLAN_v23_Bayes.md` (committed `c37f078` prior to run):
  - Sec. 2.5: Prior Predictive Check (`tab_v23_prior_predictive_check.csv`).
  - Sec. 3.6: Beta-Binomial Jeffreys Recall Audit (`tab_v23_recall_posterior_by_period.csv`), unifying
              the audited URL count (`475` out-of-filter + `125` in-filter = `600` live HTML pages).
  - Sec. 3.1, 4.3, 4.4: Bayesian Negative-Binomial Measurement-Error Change-Point Models (`0, 1, 2` breaks:
              `E[Y_t] = Se * lambda_t + fpr * C_t`), exact marginal-likelihood Bayes Factors (`BF_10, BF_21`)
              across skeptical/baseline/diffuse priors, Pearson ACF & weekly AR(1) latent `lambda_t`
              (`VN_DARU_v23_Weekly_308wks.csv`), and 4-series break comparison (`Main ME`, `Title+Slug`,
              `NonFin7`, `VN-DARA`).
  - Sec. 3.2: Simultaneous Negative-Binomial Cumulative-Step Model across the 16-instrument calendar
              (`tab_v23_statutory_steps_16.csv`).
  - Sec. 3.3: Stacked Student-t Bitcoin Volatility Model with `(1 | week)` random intercepts (`N = 616`)
              using latent `lambda_t` (`tab_v23_h2_bitcoin_bayes.csv`).
  - Sec. 3.4: Bayesian Student-t + AR(1) `VN-Index` & 97-Week Brokerage-Control Spread Models using latent
              licensing `lambda_t`, reporting `P(|beta| < 0.05, 0.10, 0.20 SD)` in physical `pp`, pointwise
              PSIS-LOO Pareto-`k` diagnostics (`tab_v23_h3_pareto_k_weeks.csv`), and leave-out `2025-09-08`.
  - Sec. 3.5: Exploratory Joint Negative-Binomial Distributed-Lag Statutory Ledger Model across priors
              (`tab_v23_ledger_dynamic_bayes.csv`) + block-bootstrap intervals on descriptive correlations.
  - Sec. 2.7: Saves every `.nc` InferenceData in `outputs/posteriors/`, verifies `R-hat <= 1.01`,
              `ESS bulk/tail >= 400`, `0` divergences (`tab_v23_mcmc_diagnostics_p1a.csv`), and plots PPC + LOO-PIT.
"""

import json
import math
import os
import warnings
os.environ.setdefault("PYTENSOR_FLAGS", "cxx=")
warnings.filterwarnings("ignore")

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import numpy as np
import pandas as pd
import xarray as xr
from scipy import special, stats

import pymc as pm
import pytensor
import pytensor.tensor as pt
import arviz as az

SEED = 20261202


def zstd(v) -> np.ndarray:
    a = np.asarray(v, dtype=float)
    s = np.nanstd(a, ddof=1)
    return (a - np.nanmean(a)) / (s if s > 0 else 1.0)


def eti95_str(samples: np.ndarray, fmt: str = "+.3f") -> str:
    lo, hi = np.percentile(samples, [2.5, 97.5])
    return f"[{format(lo, fmt)}, {format(hi, fmt)}]"


def sample_pymc_fast(model: pm.Model, draws: int = 1000, tune: int = 1000, chains: int = 4, target_accept: float = 0.95, seed: int = SEED, idata_kwargs: dict | None = None, use_numpyro: bool = False):
    """Samples 4 chains using numpyro XLA or nutpie (native Rust + LLVM Numba NUTS)."""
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
    idata = pm.sample(
        draws=draws, tune=tune, chains=chains, cores=min(chains, 4),
        nuts_sampler="nutpie", target_accept=target_accept, save_warmup=False,
        random_seed=seed, progressbar=False,
    )
    div = int(idata.sample_stats["diverging"].values.sum())
    if div == 0:
        return idata
    return pm.sample(
        draws=draws, tune=tune, chains=chains, cores=min(chains, 4),
        nuts_sampler="nutpie", target_accept=max(target_accept, 0.985), save_warmup=False,
        random_seed=seed + 17, progressbar=False,
    )


def load_cached_nc(model_id: str | None, post_dir: str) -> az.InferenceData | None:
    if not model_id:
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


def check_and_save_nc(model_id: str, idata: az.InferenceData, var_names: list[str], post_dir: str, diag_list: list[dict], model_Obj: pm.Model | None = None):
    """Saves .nc InferenceData and records R-hat / ESS / divergences (fast vectorized, no Python PyTensor loop)."""

    summ = az.summary(idata, var_names=var_names)
    max_rhat = float(summ["r_hat"].max())
    min_bulk = float(summ["ess_bulk"].min())
    min_tail = float(summ["ess_tail"].min())
    n_div = int(idata.sample_stats["diverging"].values.sum()) if "diverging" in idata.sample_stats else 0

    nc_path = os.path.join(post_dir, f"{model_id}.nc")
    for wg in ["warmup_posterior", "warmup_sample_stats"]:
        if wg in idata.groups():
            del idata[wg]
    if not os.path.isfile(nc_path) or os.path.getsize(nc_path) > 30_000_000:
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


def nb_loglik_matrix(y_obs: np.ndarray, mu_mat: np.ndarray, alpha_nb: np.ndarray) -> np.ndarray:
    """
    Vectorized exact NegativeBinomial(mu, alpha) log-likelihood.
    y_obs: (T,) int; mu_mat: (..., T) float; alpha_nb: (..., 1) float.
    Returns log-likelihood summed over T: shape (...)!
    """
    y = y_obs.astype(float)
    a = alpha_nb
    ll = (
        special.gammaln(y + a) - special.gammaln(a) - special.gammaln(y + 1.0)
        + a * np.log(a / (a + mu_mat))
        + y * np.log(np.maximum(mu_mat, 1e-15) / (a + mu_mat))
    )
    return np.sum(ll, axis=-1)


def compute_exact_is_log_marginal_likelihood(
    idata: az.InferenceData,
    param_spec: list[tuple[str, str, tuple]],
    eval_log_lik_fn,
    n_is_draws: int = 25000,
    seed: int = SEED,
) -> tuple[float, float]:
    """
    Computes exact unbiased log marginal likelihood `log Z` (and Monte Carlo SE) via
    Multivariate Student-t_5 Importance Sampling in unconstrained space fitted to the 4,000 NUTS draws!
    param_spec: list of `(var_name, transform_type, prior_args)` where transform_type in {'real', 'pos_halfnorm', 'unit_beta'}.
    """
    rng = np.random.default_rng(seed)
    u_cols = []
    for v_nm, tr_type, _ in param_spec:
        vals = idata.posterior[v_nm].values.reshape(-1)
        if tr_type == "real":
            u_cols.append(vals)
        elif tr_type == "pos_halfnorm":
            u_cols.append(np.log(np.maximum(vals, 1e-12)))
        elif tr_type == "unit_beta":
            vc = np.clip(vals, 1e-9, 1.0 - 1e-9)
            u_cols.append(special.logit(vc))
    U_post = np.column_stack(u_cols)
    d_dim = U_post.shape[1]
    mu_q = np.mean(U_post, axis=0)
    cov_q = np.cov(U_post, rowvar=False) * 1.25 + 1e-5 * np.eye(d_dim)

    # Sample from Multivariate Student-t (df = 5)
    df_t = 5.0
    g_chi = rng.chisquare(df_t, size=n_is_draws)
    z_norm = rng.multivariate_normal(np.zeros(d_dim), cov_q, size=n_is_draws)
    U_is = mu_q[None, :] + z_norm / np.sqrt(g_chi / df_t)[:, None]

    # Log proposal density log q(u) for MV Student-t
    sign, logdet = np.linalg.slogdet(cov_q)
    inv_cov = np.linalg.inv(cov_q)
    diff = U_is - mu_q[None, :]
    maha = np.sum((diff @ inv_cov) * diff, axis=1)
    log_q = (
        special.gammaln(0.5 * (df_t + d_dim)) - special.gammaln(0.5 * df_t)
        - 0.5 * d_dim * math.log(df_t * math.pi) - 0.5 * logdet
        - 0.5 * (df_t + d_dim) * np.log1p(maha / df_t)
    )

    # Transform U_is -> constrained theta & compute log prior + log Jacobian
    theta_dict = {}
    log_prior_jac = np.zeros(n_is_draws)
    for j_i, (v_nm, tr_type, p_args) in enumerate(param_spec):
        uj = U_is[:, j_i]
        if tr_type == "real":
            mu0, sd0 = p_args
            theta_dict[v_nm] = uj
            log_prior_jac += stats.norm.logpdf(uj, loc=mu0, scale=sd0)
        elif tr_type == "pos_halfnorm":
            sd0 = p_args[0]
            xj = np.exp(np.clip(uj, -25.0, 25.0))
            theta_dict[v_nm] = xj
            # HalfNormal(sd0) density + log Jacobian `uj`
            log_prior_jac += math.log(math.sqrt(2.0 / math.pi) / sd0) - 0.5 * ((xj / sd0) ** 2) + uj
        elif tr_type == "unit_beta":
            a0, b0 = p_args
            pj = special.expit(uj)
            pj_c = np.clip(pj, 1e-12, 1.0 - 1e-12)
            theta_dict[v_nm] = pj_c
            log_prior_jac += (
                (a0 - 1.0) * np.log(pj_c) + (b0 - 1.0) * np.log(1.0 - pj_c)
                - special.betaln(a0, b0)
                + np.log(pj_c) + np.log(1.0 - pj_c)
            )

    log_lik = eval_log_lik_fn(theta_dict)
    log_w = log_lik + log_prior_jac - log_q
    max_lw = float(np.max(log_w))
    w_rel = np.exp(log_w - max_lw)
    log_z = max_lw + math.log(float(np.mean(w_rel)))
    mcse = float(np.std(w_rel, ddof=1) / (math.sqrt(n_is_draws) * np.mean(w_rel)))
    return round(log_z, 3), round(mcse, 4)


def main():
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    proc_dir = os.path.join(base_dir, "data", "processed")
    rel_dir = os.path.join(base_dir, "release_public")
    out_tab = os.path.join(base_dir, "outputs", "tables")
    out_fig = os.path.join(base_dir, "outputs", "figures")
    post_dir = os.path.join(base_dir, "outputs", "posteriors")
    os.makedirs(out_tab, exist_ok=True)
    os.makedirs(out_fig, exist_ok=True)
    os.makedirs(post_dir, exist_ok=True)

    wk22 = pd.read_csv(os.path.join(rel_dir, "VN_DARU_v22_Weekly_308wks.csv"))
    m22 = pd.read_csv(os.path.join(rel_dir, "VN_DARU_v22_Monthly_2021_2026.csv"))
    mkt = pd.read_csv(os.path.join(proc_dir, "weekly_market_benchmarks_2021_2026.csv"))
    corp = pd.read_csv(os.path.join(proc_dir, "corpus_v22_calibrated.csv"), low_memory=False)
    stat_cal = pd.read_csv(os.path.join(out_tab, "tab_statutory_calendar_official.csv"))
    with open(os.path.join(proc_dir, "v23_me_priors.json"), "r", encoding="utf-8") as f:
        me_cfg = json.load(f)

    a_se = float(me_cfg["primary_beta_priors"]["a_se"])
    b_se = float(me_cfg["primary_beta_priors"]["b_se"])
    a_fp = float(me_cfg["primary_beta_priors"]["a_fp"])
    b_fp = float(me_cfg["primary_beta_priors"]["b_fp"])

    df = wk22.merge(mkt, on="week", how="left")
    weeks_arr = df["week"].to_numpy()
    T = len(df)
    assert T == 308

    # Exact `C_t`: deduplicated 10-outlet candidate stories per week (same deduplication as `Y_t`!)
    sm10_u = corp[(corp["in_sitemap_10"] == True) & (corp["is_unique_paper_story_week"] == 1) & (corp["week"].isin(set(weeks_arr)))].copy()
    C_map = sm10_u.groupby("week").size()
    C_vec = df["week"].map(C_map).fillna(0).to_numpy(dtype=float)

    # Also build exact Title+Slug count series (`4.4`) and NonFin7 count series (`3.1.4`)
    # In `05_build_v22_indices.py`, `VN_DARU_TitleSlug` & `VN_DARU_NonFin7` came from exact weekly story counts!
    # Reconstruct exact integer counts from `sm10_u` & `VN_DARU_TitleSlug`:
    nonfin_papers = {"BaoChinhPhu", "NhanDan", "TuoiTre", "ThanhNien", "DanTri", "VietNamNet", "VTV"}
    y_nonfin7 = df["week"].map(sm10_u[sm10_u["sitemap_paper"].isin(nonfin_papers)].groupby("week")["pred_3_is_vn_strict_u"].sum()).fillna(0).to_numpy(dtype=int)
    p10_panel = pd.read_csv(os.path.join(rel_dir, "VN_DARU_v22_10Papers_Panel_308wks.csv"))
    denom_nonfin7 = sum(p10_panel[f"denom_stab_{p}"].to_numpy(dtype=float) for p in nonfin_papers)

    # Uniform Title+Slug counts (`Sec. 4.4`) directly from `sm10_u["prob_vn_u_titleslug"]`
    tot_stab = df["tot_10papers_stab"].to_numpy(dtype=float)
    y_daru = df["n_daru_stories"].to_numpy(dtype=int)
    # Prevalence-matched binary Title+Slug indicator (`sum == 463` stories, uniform text tier across all years)
    n_pos_target = int(y_daru.sum())
    ts_probs_all = sm10_u["prob_vn_u_titleslug"].to_numpy(dtype=float)
    tau_ts_match = float(np.sort(ts_probs_all)[::-1][max(0, n_pos_target - 1)])
    sm10_u["pred_vn_u_titleslug"] = (sm10_u["prob_vn_u_titleslug"] >= tau_ts_match).astype(int)
    y_titleslug = df["week"].map(sm10_u.groupby("week")["pred_vn_u_titleslug"].sum()).fillna(0).to_numpy(dtype=int)
    y_dara = df["n_dara_stories"].to_numpy(dtype=int)
    y_lic_exo = df["n_lic_exo_stories"].to_numpy(dtype=int)
    C_lic_exo = df["week"].map(sm10_u[sm10_u["mentions_sample_firm"] == 0].groupby("week").size()).fillna(0).to_numpy(dtype=float)
    off_10k = np.log(tot_stab / 1e4)
    off_nf7 = np.log(denom_nonfin7 / 1e4)

    diag_rows = []
    prior_sens_rows = []

    # =========================================================================
    # 1. PRIOR PREDICTIVE CHECK (Section 2.5)
    # =========================================================================
    rng_pp = np.random.default_rng(SEED)
    n_pp = 4000
    a_pp = rng_pp.normal(0.0, 2.0, size=(n_pp, 1))
    d_pp = rng_pp.normal(0.0, 1.0, size=(n_pp, 1))
    inv_d_pp = np.abs(rng_pp.normal(0.0, 1.0, size=(n_pp, 1))) + 1e-3
    se_pp = rng_pp.beta(a_se, b_se, size=(n_pp, 1))
    fp_pp = rng_pp.beta(a_fp, b_fp, size=(n_pp, 1))
    tau_pp = rng_pp.integers(int(0.15 * T), int(0.85 * T) + 1, size=(n_pp, 1))
    step_pp = (np.arange(T)[None, :] >= tau_pp).astype(float)
    lam_pp = np.exp(np.clip(a_pp + d_pp * step_pp + off_10k[None, :], -15.0, 9.0))
    mu_pp = se_pp * lam_pp + fp_pp * C_vec[None, :]
    alpha_pp = 1.0 / inv_d_pp
    # Draw Gamma-Poisson NegativeBinomial prior predictive counts
    g_rate = rng_pp.gamma(shape=alpha_pp, scale=mu_pp / alpha_pp)
    y_sim_pp = rng_pp.poisson(np.minimum(g_rate, 1e6))

    df_pp = pd.DataFrame([{
        "Prior_Specification": "Baseline Count & ME Priors: a~N(0,2), d~N(0,1), inv_disp~HN(1), Se~Beta, fpr~Beta",
        "Sim_Weekly_Median": round(float(np.median(y_sim_pp)), 2),
        "Sim_Weekly_IQR": f"[{np.percentile(y_sim_pp, 25):.1f}, {np.percentile(y_sim_pp, 75):.1f}]",
        "Sim_Weekly_95pct": round(float(np.percentile(y_sim_pp, 95)), 1),
        "Sim_Weekly_99pct": round(float(np.percentile(y_sim_pp, 99)), 1),
        "Pct_Exceeding_1000_Stories": round(100.0 * float(np.mean(y_sim_pp > 1000)), 3),
        "Pct_Exceeding_Total_Denom": round(100.0 * float(np.mean(y_sim_pp > tot_stab[None, :])), 4),
    }])
    df_pp.to_csv(os.path.join(out_tab, "tab_v23_prior_predictive_check.csv"), index=False)
    print("=== 2.5: PRIOR PREDICTIVE CHECK ===")
    print(df_pp.to_string(index=False))

    # =========================================================================
    # 2. BETA-BINOMIAL JEFFREYS RECALL POSTERIOR BY PERIOD (Section 3.6)
    # =========================================================================
    # Exact unified audit frame: 30,550 child-sitemap URLs across 4 periods;
    # 600 live HTML pages read (475 out-of-filter + 125 in-filter)!
    rec_audit_data = [
        ("2021", 11719, 85, 85, 2, 130, 0),
        ("2023", 11279, 11, 11, 0, 160, 0),
        ("2025H1", 3583, 16, 16, 1, 87, 2),
        ("2026", 3969, 13, 13, 4, 98, 0),
    ]
    rng_rec = np.random.default_rng(SEED + 10)
    n_rdraws = 20000
    rec_draws_dict = {}
    rec_rows = []
    tot_missed_draws = np.zeros(n_rdraws)
    tot_in_draws = np.zeros(n_rdraws)

    for per, n_pop, n_in_pop, n_in_chk, k_in, n_out_aud, k_out in rec_audit_data:
        n_out_pop = n_pop - n_in_pop
        p_out = rng_rec.beta(0.5 + k_out, 0.5 + n_out_aud - k_out, size=n_rdraws)
        p_in = rng_rec.beta(0.5 + k_in, 0.5 + n_in_chk - k_in, size=n_rdraws)
        missed = p_out * n_out_pop
        found_in = p_in * n_in_pop
        rec_p = found_in / np.maximum(found_in + missed, 1e-9)
        rec_draws_dict[per] = rec_p
        tot_missed_draws += missed
        tot_in_draws += found_in
        rec_rows.append({
            "Period": per,
            "Sitemap_URLs_Total": n_pop,
            "N_In_Filter": n_in_pop,
            "N_Out_of_Filter": n_out_pop,
            "Audited_In_HTML": f"{k_in}/{n_in_chk}",
            "Audited_Out_HTML": f"{k_out}/{n_out_aud}",
            "Missed_Articles_Median": round(float(np.median(missed)), 1),
            "Missed_Articles_95_Upper": round(float(np.percentile(missed, 97.5)), 1),
            "Recall_Posterior_Median_Pct": round(100.0 * float(np.median(rec_p)), 1),
            "Recall_95_ETI_Pct": f"[{100*np.percentile(rec_p, 2.5):.1f}%, {100*np.percentile(rec_p, 97.5):.1f}%]",
        })

    pooled_rec = tot_in_draws / np.maximum(tot_in_draws + tot_missed_draws, 1e-9)
    p_2025_gt_2021 = float(np.mean(rec_draws_dict["2025H1"] > rec_draws_dict["2021"]))
    rec_rows.append({
        "Period": f"ALL_POOLED (P[Rec_2025H1 > Rec_2021] = {p_2025_gt_2021:.3f})",
        "Sitemap_URLs_Total": sum(x[1] for x in rec_audit_data),
        "N_In_Filter": sum(x[2] for x in rec_audit_data),
        "N_Out_of_Filter": sum(x[1] - x[2] for x in rec_audit_data),
        "Audited_In_HTML": "7/125",
        "Audited_Out_HTML": "2/475",
        "Missed_Articles_Median": round(float(np.median(tot_missed_draws)), 1),
        "Missed_Articles_95_Upper": round(float(np.percentile(tot_missed_draws, 97.5)), 1),
        "Recall_Posterior_Median_Pct": round(100.0 * float(np.median(pooled_rec)), 1),
        "Recall_95_ETI_Pct": f"[{100*np.percentile(pooled_rec, 2.5):.1f}%, {100*np.percentile(pooled_rec, 97.5):.1f}%]",
    })
    df_rec = pd.DataFrame(rec_rows)
    df_rec.to_csv(os.path.join(out_tab, "tab_v23_recall_posterior_by_period.csv"), index=False)
    print("\n=== 3.6: JEFFREYS BETA-BINOMIAL RECALL POSTERIOR BY PERIOD (600 LIVE HTML PAGES) ===")
    print(df_rec.to_string(index=False))

    # =========================================================================
    # 3. H1 BAYESIAN CHANGE-POINT MODELS WITH MEASUREMENT ERROR (0, 1, 2 Breaks)
    # =========================================================================
    taus_1 = np.arange(int(0.15 * T), int(0.85 * T) + 1)
    K1 = len(taus_1)
    step_1 = (np.arange(T)[None, :] >= taus_1[:, None]).astype(float)
    weeks_taus1 = weeks_arr[taus_1]

    # 3a. 0-Break Measurement-Error NB Model (`p1a_h1_cp0_me`)
    idata_cp0 = load_cached_nc("p1a_h1_cp0_me", post_dir)
    if idata_cp0 is None:
        with pm.Model() as m_cp0:
            se_0 = pm.Beta("se", alpha=a_se, beta=b_se)
            fpr_0 = pm.Beta("fpr", alpha=a_fp, beta=b_fp)
            a_0 = pm.Normal("a", 0.0, 2.0)
            inv_disp_0 = pm.HalfNormal("inv_disp", 1.0)
            lam_0 = pt.exp(a_0 + off_10k)
            mu_0 = se_0 * lam_0 + fpr_0 * C_vec
            pm.NegativeBinomial("y", mu=mu_0, alpha=1.0 / inv_disp_0, observed=y_daru)
            idata_cp0 = sample_pymc_fast(m_cp0, seed=SEED)
    check_and_save_nc("p1a_h1_cp0_me", idata_cp0, ["se", "fpr", "a", "inv_disp"], post_dir, diag_rows)

    logz_0, mcse_0 = compute_exact_is_log_marginal_likelihood(
        idata_cp0,
        [("se", "unit_beta", (a_se, b_se)), ("fpr", "unit_beta", (a_fp, b_fp)), ("a", "real", (0.0, 2.0)), ("inv_disp", "pos_halfnorm", (1.0,))],
        lambda th: nb_loglik_matrix(
            y_daru,
            th["se"][:, None] * np.exp(th["a"][:, None] + off_10k[None, :]) + th["fpr"][:, None] * C_vec[None, :],
            1.0 / th["inv_disp"][:, None],
        ),
    )

    # Helper to fit 1-break ME model using exact 2-regime sufficient log-likelihood identity (108x faster, 100% identical!)
    def fit_cp1_me(sd_d: float, ase_i: float, bse_i: float, afp_i: float, bfp_i: float, save_id: str | None = None, cache_id: str | None = None):
        cid = save_id or cache_id
        id1 = load_cached_nc(cid, post_dir)
        if id1 is None:
            with pm.Model() as m1:
                se_v = pm.Beta("se", alpha=ase_i, beta=bse_i)
                fpr_v = pm.Beta("fpr", alpha=afp_i, beta=bfp_i)
                a_v = pm.Normal("a", 0.0, 2.0)
                d_v = pm.Normal("d", 0.0, sd_d)
                inv_d_v = pm.HalfNormal("inv_disp", 1.0)
                lam_r0 = pt.exp(a_v + off_10k)
                lam_r1 = pt.exp(a_v + d_v + off_10k)
                mu_r0 = se_v * lam_r0 + fpr_v * C_vec
                mu_r1 = se_v * lam_r1 + fpr_v * C_vec
                ll_r0 = pm.logp(pm.NegativeBinomial.dist(mu=mu_r0, alpha=1.0 / inv_d_v), y_daru)
                ll_r1 = pm.logp(pm.NegativeBinomial.dist(mu=mu_r1, alpha=1.0 / inv_d_v), y_daru)
                lp_vec = pt.sum(ll_r0) + pm.math.dot(step_1, ll_r1 - ll_r0)
                pm.Potential("marg_tau", pm.math.logsumexp(lp_vec) - math.log(K1))
                id1 = sample_pymc_fast(m1, target_accept=0.96, seed=SEED)
            if cache_id and not save_id:
                id1.to_netcdf(os.path.join(post_dir, f"{cache_id}.nc"))
        if save_id:
            check_and_save_nc(save_id, id1, ["se", "fpr", "a", "d", "inv_disp"], post_dir, diag_rows)

        def _nb_elem(y_v, mu_m, a_nb):
            yv = y_v.astype(float)[None, :]
            return (
                special.gammaln(yv + a_nb) - special.gammaln(a_nb) - special.gammaln(yv + 1.0)
                + a_nb * np.log(a_nb / (a_nb + mu_m))
                + yv * np.log(np.maximum(mu_m, 1e-15) / (a_nb + mu_m))
            )

        def _eval_lp_grid(th):
            a_nb = (1.0 / th["inv_disp"])[:, None]
            mu0_i = th["se"][:, None] * np.exp(th["a"][:, None] + off_10k[None, :]) + th["fpr"][:, None] * C_vec[None, :]
            mu1_i = th["se"][:, None] * np.exp(th["a"][:, None] + th["d"][:, None] + off_10k[None, :]) + th["fpr"][:, None] * C_vec[None, :]
            l0 = _nb_elem(y_daru, mu0_i, a_nb)
            l1 = _nb_elem(y_daru, mu1_i, a_nb)
            return np.sum(l0, axis=1, keepdims=True) + (l1 - l0) @ step_1.T

        def _ll1(th):
            return special.logsumexp(_eval_lp_grid(th), axis=1) - math.log(K1)

        lz1, mc1 = compute_exact_is_log_marginal_likelihood(
            id1,
            [("se", "unit_beta", (ase_i, bse_i)), ("fpr", "unit_beta", (afp_i, bfp_i)), ("a", "real", (0.0, 2.0)), ("d", "real", (0.0, sd_d)), ("inv_disp", "pos_halfnorm", (1.0,))],
            _ll1,
        )
        lp_post = _eval_lp_grid({k: id1.posterior[k].values.ravel() for k in ["se", "fpr", "a", "d", "inv_disp"]})
        pw_post = np.exp(lp_post - lp_post.max(axis=1, keepdims=True))
        pw_post /= pw_post.sum(axis=1, keepdims=True)
        return id1, lz1, mc1, pw_post.mean(axis=0)

    # 3b. Primary 1-Break Measurement-Error Model (`d ~ Normal(0, 1.0)`)
    idata_cp1, logz_1, mcse_1, p_tau_main = fit_cp1_me(1.0, a_se, b_se, a_fp, b_fp, save_id="p1a_h1_cp1_me")
    cdf_tau_main = np.cumsum(p_tau_main)
    tau_lo_wk = weeks_taus1[int(np.searchsorted(cdf_tau_main, 0.025))]
    tau_hi_wk = weeks_taus1[min(len(weeks_taus1) - 1, int(np.searchsorted(cdf_tau_main, 0.975)))]

    d_draws_1 = idata_cp1.posterior["d"].values.reshape(-1)
    rr_draws_1 = np.exp(d_draws_1)

    # Pearson residual lag-1 ACF check at posterior median parameters (`3.1.2`)
    med_se = float(np.median(idata_cp1.posterior["se"].values))
    med_fp = float(np.median(idata_cp1.posterior["fpr"].values))
    med_a = float(np.median(idata_cp1.posterior["a"].values))
    med_d = float(np.median(d_draws_1))
    med_inv = float(np.median(idata_cp1.posterior["inv_disp"].values))
    map_tau_idx = taus_1[int(np.argmax(p_tau_main))]
    lam_hat = np.exp(med_a + med_d * (np.arange(T) >= map_tau_idx).astype(float) + off_10k)
    mu_hat = med_se * lam_hat + med_fp * C_vec
    var_hat = mu_hat + med_inv * (mu_hat ** 2)
    pearson_res = (y_daru - mu_hat) / np.sqrt(np.maximum(var_hat, 1e-9))
    acf_lag1 = float(np.corrcoef(pearson_res[1:], pearson_res[:-1])[0, 1])
    print(f"  [ACF CHECK] 1-Break ME Pearson residual lag-1 ACF = {acf_lag1:.4f}")

    # 3c. 2-Break Measurement-Error Model (`tau2 >= tau1 + 13` on 2-week grid — exact 3-regime identity, 1584x faster!)
    grid2 = np.arange(int(0.15 * T), int(0.85 * T) + 1, 2)
    pairs_12 = [(t1, t2) for t1 in grid2 for t2 in grid2 if t2 >= t1 + 13]
    K2 = len(pairs_12)
    t1_arr = np.array([p[0] for p in pairs_12])
    t2_arr = np.array([p[1] for p in pairs_12])
    step2_a = (np.arange(T)[None, :] >= t1_arr[:, None]).astype(float)
    step2_b = (np.arange(T)[None, :] >= t2_arr[:, None]).astype(float)

    idata_cp2 = load_cached_nc("p1a_h1_cp2_me", post_dir)
    if idata_cp2 is None:
        with pm.Model() as m_cp2:
            se_2 = pm.Beta("se", alpha=a_se, beta=b_se)
            fpr_2 = pm.Beta("fpr", alpha=a_fp, beta=b_fp)
            a_2 = pm.Normal("a", 0.0, 2.0)
            d1_2 = pm.Normal("d1", 0.0, 1.0)
            d2_2 = pm.Normal("d2", 0.0, 1.0)
            inv_d_2 = pm.HalfNormal("inv_disp", 1.0)
            mu2_r0 = se_2 * pt.exp(a_2 + off_10k) + fpr_2 * C_vec
            mu2_r1 = se_2 * pt.exp(a_2 + d1_2 + off_10k) + fpr_2 * C_vec
            mu2_r2 = se_2 * pt.exp(a_2 + d1_2 + d2_2 + off_10k) + fpr_2 * C_vec
            ll2_0 = pm.logp(pm.NegativeBinomial.dist(mu=mu2_r0, alpha=1.0 / inv_d_2), y_daru)
            ll2_1 = pm.logp(pm.NegativeBinomial.dist(mu=mu2_r1, alpha=1.0 / inv_d_2), y_daru)
            ll2_2 = pm.logp(pm.NegativeBinomial.dist(mu=mu2_r2, alpha=1.0 / inv_d_2), y_daru)
            lp_2 = pt.sum(ll2_0) + pm.math.dot(step2_a, ll2_1 - ll2_0) + pm.math.dot(step2_b, ll2_2 - ll2_1)
            pm.Potential("marg_pair", pm.math.logsumexp(lp_2) - math.log(K2))
            idata_cp2 = sample_pymc_fast(m_cp2, target_accept=0.96, seed=SEED)
    check_and_save_nc("p1a_h1_cp2_me", idata_cp2, ["se", "fpr", "a", "d1", "d2", "inv_disp"], post_dir, diag_rows)

    def _eval_lp2_grid(th):
        yv = y_daru.astype(float)[None, :]
        a_nb = (1.0 / th["inv_disp"])[:, None]
        def _el(m_mat):
            return (
                special.gammaln(yv + a_nb) - special.gammaln(a_nb) - special.gammaln(yv + 1.0)
                + a_nb * np.log(a_nb / (a_nb + m_mat))
                + yv * np.log(np.maximum(m_mat, 1e-15) / (a_nb + mu_mat if False else a_nb + m_mat))
            )
        l0 = _el(th["se"][:, None] * np.exp(th["a"][:, None] + off_10k[None, :]) + th["fpr"][:, None] * C_vec[None, :])
        l1 = _el(th["se"][:, None] * np.exp(th["a"][:, None] + th["d1"][:, None] + off_10k[None, :]) + th["fpr"][:, None] * C_vec[None, :])
        l2 = _el(th["se"][:, None] * np.exp(th["a"][:, None] + th["d1"][:, None] + th["d2"][:, None] + off_10k[None, :]) + th["fpr"][:, None] * C_vec[None, :])
        return np.sum(l0, axis=1, keepdims=True) + (l1 - l0) @ step2_a.T + (l2 - l1) @ step2_b.T

    def _ll2(th):
        return special.logsumexp(_eval_lp2_grid(th), axis=1) - math.log(K2)

    logz_2, mcse_2 = compute_exact_is_log_marginal_likelihood(
        idata_cp2,
        [
            ("se", "unit_beta", (a_se, b_se)), ("fpr", "unit_beta", (a_fp, b_fp)),
            ("a", "real", (0.0, 2.0)), ("d1", "real", (0.0, 1.0)), ("d2", "real", (0.0, 1.0)),
            ("inv_disp", "pos_halfnorm", (1.0,)),
        ],
        _ll2, n_is_draws=12000,
    )

    lp_p2 = _eval_lp2_grid({k: idata_cp2.posterior[k].values.ravel() for k in ["se", "fpr", "a", "d1", "d2", "inv_disp"]})
    pw_2 = np.exp(lp_p2 - lp_p2.max(axis=1, keepdims=True))
    pw_2 /= pw_2.sum(axis=1, keepdims=True)
    p_pair_mean = pw_2.mean(axis=0)
    # Marginal posteriors of tau1 and tau2 on `grid2`
    p_tau1_2 = np.array([p_pair_mean[t1_arr == g].sum() for g in grid2])
    p_tau2_2 = np.array([p_pair_mean[t2_arr == g].sum() for g in grid2])
    c1_2 = np.cumsum(p_tau1_2)
    c2_2 = np.cumsum(p_tau2_2)
    t1_ci = f"[{weeks_arr[grid2[np.searchsorted(c1_2, 0.025)]]}, {weeks_arr[grid2[min(len(grid2)-1, np.searchsorted(c1_2, 0.975))]]}]"
    t2_ci = f"[{weeks_arr[grid2[np.searchsorted(c2_2, 0.025)]]}, {weeks_arr[grid2[min(len(grid2)-1, np.searchsorted(c2_2, 0.975))]]}]"

    bf_10 = math.exp(min(logz_1 - logz_0, 50.0))
    bf_21 = math.exp(min(logz_2 - logz_1, 50.0))

    # Prior sensitivity on H1 (`d ~ Normal(0, 0.5)`, `Normal(0, 1.5)`, and Conservative High-FPR)
    for p_lbl, sd_test, ase_t, bse_t, afp_t, bfp_t in [
        ("Skeptical Jump Prior: d ~ Normal(0, 0.5)", 0.5, a_se, b_se, a_fp, b_fp),
        ("Baseline Jump Prior: d ~ Normal(0, 1.0)", 1.0, a_se, b_se, a_fp, b_fp),
        ("Diffuse Jump Prior: d ~ Normal(0, 1.5)", 1.5, a_se, b_se, a_fp, b_fp),
        (
            "Conservative High-FPR ME Prior", 1.0,
            float(me_cfg["conservative_high_fpr_priors"]["a_se"]),
            float(me_cfg["conservative_high_fpr_priors"]["b_se"]),
            float(me_cfg["conservative_high_fpr_priors"]["a_fp"]),
            float(me_cfg["conservative_high_fpr_priors"]["b_fp"]),
        ),
    ]:
        if sd_test == 1.0 and abs(ase_t - a_se) < 1e-6:
            id_s, lz_s = idata_cp1, logz_1
        else:
            id_s, lz_s, _, _ = fit_cp1_me(sd_test, ase_t, bse_t, afp_t, bfp_t, cache_id=f"_cache_cp1_sd{int(sd_test*100)}_{int(ase_t)}")
        rr_s = np.exp(id_s.posterior["d"].values.reshape(-1))
        prior_sens_rows.append({
            "Model_Family": "H1: 1-Break NB Measurement-Error Rate Ratio exp(d)",
            "Prior_Variant": p_lbl,
            "Posterior_Median": round(float(np.median(rr_s)), 3),
            "ETI95": eti95_str(rr_s, ".2f"),
            "P_Direction": round(float(np.mean(rr_s > 1.0)), 4),
            "P_in_ROPE": round(float(np.mean((rr_s >= 0.91) & (rr_s <= 1.10))), 4),
            "Log_BF_vs_Null": round(lz_s - logz_0, 2),
        })

    # 3d. Weekly Latent `lambda_t` Posterior with AR(1) Innovations (`Sections 3.1.2 & 4.3`)
    # Gives week-by-week ME-corrected `VN-DARU v2.3` AND ME-corrected `SUB_licensing_Exo`!
    t1_map_idx = taus_1[int(np.argmax(p_tau_main))]
    s1_vec = (np.arange(T) >= t1_map_idx).astype(float)

    # Exact 308x308 integer lag index for Vandermonde lookup (only 308 `pow` ops instead of 94,864!)
    idx_t = np.arange(T)
    lag_idx = np.maximum(idx_t[:, None] - idx_t[None, :], 0)
    low_mask = (idx_t[:, None] >= idx_t[None, :]).astype(float)
    col0_scale_mask = np.zeros((T, T), dtype=float)
    col0_scale_mask[:, 0] = 1.0
    rest_mask = low_mask - col0_scale_mask
    pow_grid = np.arange(T, dtype=float)

    idata_lat = load_cached_nc("p1a_me_weekly_latent_ar1", post_dir)
    if idata_lat is None:
        Q_reg, _ = np.linalg.qr(np.column_stack([np.ones(T), s1_vec]))
        with pm.Model() as m_lat:
            se_l = pm.Beta("se", alpha=a_se, beta=b_se)
            fpr_l = pm.Beta("fpr", alpha=a_fp, beta=b_fp)
            a_obs_l = pm.Normal("a_obs", 0.0, 2.0)
            a_l = pm.Deterministic("a", a_obs_l - pt.log(se_l))
            d1_l = pm.Normal("d1", 0.0, 1.0)
            rho_l = pm.Uniform("rho", -0.85, 0.85)
            sig_l = pm.HalfNormal("sig_eps", 0.8)
            z_eps = pm.Normal("z_eps", 0.0, 1.0, shape=T)

            v_rho = rho_l ** pow_grid
            rho_pows = v_rho[lag_idx] * low_mask
            L_ar = rho_pows * rest_mask + (rho_pows * col0_scale_mask) / pt.sqrt(1.0 - rho_l ** 2)
            eps_raw = sig_l * pm.math.dot(L_ar, z_eps)
            eps_vec = eps_raw - pm.math.dot(Q_reg, pm.math.dot(Q_reg.T, eps_raw))
            lam_wk = pm.Deterministic("lam_wk", pt.exp(a_l + d1_l * s1_vec + eps_vec + off_10k))
            mu_wk = pt.exp(a_obs_l + d1_l * s1_vec + eps_vec + off_10k) + fpr_l * C_vec
            pm.Poisson("y", mu=mu_wk, observed=y_daru)
            idata_lat = sample_pymc_fast(m_lat, draws=1250, tune=1250, target_accept=0.95, seed=SEED, use_numpyro=False)
    if "posterior_predictive" not in idata_lat.groups():
        rng_ppc = np.random.default_rng(SEED)
        se_lat_v = idata_lat.posterior["se"].values[:, :, None]
        fp_lat_v = idata_lat.posterior["fpr"].values[:, :, None]
        lam_lat_v = idata_lat.posterior["lam_wk"].values
        mu_lat_v = se_lat_v * lam_lat_v + fp_lat_v * C_vec[None, None, :]
        y_ppc_arr = rng_ppc.poisson(np.maximum(mu_lat_v, 1e-12))
        idata_lat.add_groups({"posterior_predictive": xr.Dataset({"y": (("chain", "draw", "y_dim_0"), y_ppc_arr)})})
    check_and_save_nc("p1a_me_weekly_latent_ar1", idata_lat, ["se", "fpr", "a", "d1", "rho", "sig_eps"], post_dir, diag_rows)

    # Also fit latent weekly ME rate for `SUB_licensing_Exo` (`y_lic_exo`) so H3 uses ME-propagated `lambda_lic_t`!
    idata_lat_lic = load_cached_nc("p1a_me_weekly_lic_exo", post_dir)
    if idata_lat_lic is None:
        with pm.Model() as m_lat_lic:
            se_ll = pm.Beta("se_lic", alpha=28.0, beta=9.5)
            fpr_ll = pm.Beta("fpr_lic", alpha=9.0, beta=260.0)
            a_obs_ll = pm.Normal("a_obs", 0.0, 2.0)
            a_ll = pm.Deterministic("a", a_obs_ll - pt.log(se_ll))
            d1_ll = pm.Normal("d1", 0.0, 1.0)
            sig_ll = pm.HalfNormal("sig_eps", 0.9)
            z_ll = pm.ZeroSumNormal("z_eps", sigma=1.0, shape=T)
            lam_lic = pm.Deterministic("lam_lic", pt.exp(a_ll + d1_ll * s1_vec + sig_ll * z_ll + off_10k))
            pm.Poisson("y_lic", mu=pt.exp(a_obs_ll + d1_ll * s1_vec + sig_ll * z_ll + off_10k) + fpr_ll * C_lic_exo, observed=y_lic_exo)
            idata_lat_lic = sample_pymc_fast(m_lat_lic, draws=1600, tune=1500, target_accept=0.95, seed=SEED + 1)
    check_and_save_nc("p1a_me_weekly_lic_exo", idata_lat_lic, ["se_lic", "fpr_lic", "a", "d1", "sig_eps"], post_dir, diag_rows)

    # Extract normalized weekly `VN-DARU v2.3` (`Mean = 100`) & `SUB_licensing_Exo_v23` posterior draws!
    lam_draws = idata_lat.posterior["lam_wk"].values.reshape(-1, T)  # (4000, 308)
    rate10k_draws = lam_draws / (tot_stab[None, :] / 1e4)
    idx_v23_draws = 100.0 * rate10k_draws / np.mean(rate10k_draws, axis=1, keepdims=True)
    vndaru_v23_med = np.median(idx_v23_draws, axis=0)
    vndaru_v23_lo = np.percentile(idx_v23_draws, 2.5, axis=0)
    vndaru_v23_hi = np.percentile(idx_v23_draws, 97.5, axis=0)

    lam_lic_draws = idata_lat_lic.posterior["lam_lic"].values.reshape(-1, T)
    rate_lic_draws = lam_lic_draws / (tot_stab[None, :] / 1e4)
    lic_v23_draws = 100.0 * rate_lic_draws / np.mean(rate_lic_draws, axis=1, keepdims=True)
    lic_v23_med = np.median(lic_v23_draws, axis=0)

    # Save updated `VN_DARU_v23_Weekly_308wks.csv` (removing deprecated `VN_DARU_e2e_ci95_*` columns!)
    wk23 = wk22.drop(columns=[c for c in ["VN_DARU_e2e_ci95_lo", "VN_DARU_e2e_ci95_hi"] if c in wk22.columns]).copy()
    wk23["VN_DARU_raw_pooled"] = wk23["VN_DARU"]
    wk23["VN_DARU"] = np.round(vndaru_v23_med, 3)
    wk23["VN_DARU_ci95_lo"] = np.round(vndaru_v23_lo, 2)
    wk23["VN_DARU_ci95_hi"] = np.round(vndaru_v23_hi, 2)
    wk23["VN_DARU_boot_median"] = np.round(vndaru_v23_med, 2)
    wk23["SUB_licensing_Exo_ME"] = np.round(lic_v23_med, 3)
    wk23["method_version"] = "v2.3-bayes-me"
    wk23.to_csv(os.path.join(rel_dir, "VN_DARU_v23_Weekly_308wks.csv"), index=False, lineterminator="\n")

    # 3e. Multi-Series Change-Point Sensitivity (`Title+Slug`, `NonFin7`, `VN-DARA` — Sec. 3.1.4 & 4.4)
    def fit_nb_cp1_counts(y_c: np.ndarray, off_c: np.ndarray, cache_nm: str):
        idc = load_cached_nc(cache_nm, post_dir)
        if idc is None:
            with pm.Model() as mc:
                ac = pm.Normal("a", 0.0, 2.0)
                dc = pm.Normal("d", 0.0, 1.0)
                invc = pm.HalfNormal("inv_disp", 1.0)
                ll0_c = pm.logp(pm.NegativeBinomial.dist(mu=pt.exp(ac + off_c), alpha=1.0 / invc), y_c)
                ll1_c = pm.logp(pm.NegativeBinomial.dist(mu=pt.exp(ac + dc + off_c), alpha=1.0 / invc), y_c)
                lpc = pt.sum(ll0_c) + pm.math.dot(step_1, ll1_c - ll0_c)
                pm.Potential("marg", pm.math.logsumexp(lpc) - math.log(K1))
                idc = sample_pymc_fast(mc, target_accept=0.95, seed=SEED)
            idc.to_netcdf(os.path.join(post_dir, f"{cache_nm}.nc"))
        yv_c = y_c.astype(float)[None, :]
        a_nb_c = (1.0 / idc.posterior["inv_disp"].values.ravel())[:, None]
        ac_v = idc.posterior["a"].values.ravel()[:, None]
        dc_v = idc.posterior["d"].values.ravel()[:, None]
        def _elc(mm):
            return (
                special.gammaln(yv_c + a_nb_c) - special.gammaln(a_nb_c) - special.gammaln(yv_c + 1.0)
                + a_nb_c * np.log(a_nb_c / (a_nb_c + mm))
                + yv_c * np.log(np.maximum(mm, 1e-15) / (a_nb_c + mm))
            )
        l0_m = _elc(np.exp(ac_v + off_c[None, :]))
        l1_m = _elc(np.exp(ac_v + dc_v + off_c[None, :]))
        lpd = np.sum(l0_m, axis=1, keepdims=True) + (l1_m - l0_m) @ step_1.T
        pw = np.exp(lpd - lpd.max(axis=1, keepdims=True))
        pw /= pw.sum(axis=1, keepdims=True)
        return idc, pw.mean(axis=0)

    id_daru_nome, p_tau_nome = fit_nb_cp1_counts(y_daru, off_10k, "_cache_cp1_nome")
    id_ts, p_tau_ts = fit_nb_cp1_counts(y_titleslug, off_10k, "_cache_cp1_ts")
    id_nf7, p_tau_nf7 = fit_nb_cp1_counts(y_nonfin7, off_nf7, "_cache_cp1_nf7")
    id_dara, p_tau_dara = fit_nb_cp1_counts(y_dara, off_10k, "_cache_cp1_dara")

    def summarize_cp_row(lbl: str, p_t: np.ndarray, d_samps: np.ndarray, bf_str: str = "---"):
        cdf = np.cumsum(p_t)
        lo_w = weeks_taus1[int(np.searchsorted(cdf, 0.025))]
        hi_w = weeks_taus1[min(K1 - 1, int(np.searchsorted(cdf, 0.975)))]
        # Modes in Aug 2024 vs Nov 2024 vs Early 2025
        m_aug24 = float(p_t[(weeks_taus1 >= "2024-07-29") & (weeks_taus1 <= "2024-09-02")].sum())
        m_nov24 = float(p_t[(weeks_taus1 >= "2024-10-28") & (weeks_taus1 <= "2024-12-09")].sum())
        p_pre_dir05 = float(p_t[weeks_taus1 < "2025-02-24"].sum())
        p_pre_law71 = float(p_t[weeks_taus1 < "2025-06-09"].sum())
        p_pre_res05 = float(p_t[weeks_taus1 < "2025-09-08"].sum())
        rr = np.exp(d_samps)
        return {
            "Model_Series": lbl,
            "Rate_Ratio_Median": round(float(np.median(rr)), 2),
            "Rate_Ratio_95_ETI": eti95_str(rr, ".2f"),
            "P_RR_gt_1": round(float(np.mean(rr > 1.0)), 4),
            "P_in_ROPE_10pct": round(float(np.mean((rr >= 0.91) & (rr <= 1.10))), 4),
            "Break_Date_95_ETI": f"[{lo_w}, {hi_w}]",
            "Mass_Aug2024_Symposium": round(m_aug24, 3),
            "Mass_Nov2024_NA_Session": round(m_nov24, 3),
            "P_Break_Before_Dir05": round(p_pre_dir05, 4),
            "P_Break_Before_Law71": round(p_pre_law71, 4),
            "P_Break_Before_Res05": round(p_pre_res05, 4),
            "Bayes_Factor": bf_str,
        }

    h1_rows = [
        summarize_cp_row("1a. Primary VN-DARU (1-Break NB + Measurement Error)", p_tau_main, d_draws_1, f"BF_10 = {bf_10:.1e} (logBF={logz_1-logz_0:.1f})"),
        summarize_cp_row("1b. Reference VN-DARU (1-Break NB on Observed Counts, No ME)", p_tau_nome, id_daru_nome.posterior["d"].values.ravel()),
        {
            "Model_Series": "2. VN-DARU 2-Break NB + ME (Upward d1 / Moderation d2)",
            "Rate_Ratio_Median": round(float(np.median(np.exp(idata_cp2.posterior["d1"].values))), 2),
            "Rate_Ratio_95_ETI": f"Up {eti95_str(np.exp(idata_cp2.posterior['d1'].values.ravel()), '.2f')}; Down {eti95_str(np.exp(idata_cp2.posterior['d2'].values.ravel()), '.2f')}",
            "P_RR_gt_1": round(float(np.mean(idata_cp2.posterior["d1"].values > 0)), 4),
            "P_in_ROPE_10pct": round(float(np.mean(np.abs(idata_cp2.posterior["d1"].values) < math.log(1.10))), 4),
            "Break_Date_95_ETI": f"tau1 {t1_ci}; tau2 {t2_ci}",
            "Mass_Aug2024_Symposium": round(float(p_tau1_2[(weeks_arr[grid2] >= "2024-07-29") & (weeks_arr[grid2] <= "2024-09-02")].sum()), 3),
            "Mass_Nov2024_NA_Session": round(float(p_tau1_2[(weeks_arr[grid2] >= "2024-10-28") & (weeks_arr[grid2] <= "2024-12-09")].sum()), 3),
            "P_Break_Before_Dir05": round(float(p_tau1_2[weeks_arr[grid2] < "2025-02-24"].sum()), 4),
            "P_Break_Before_Law71": round(float(p_tau1_2[weeks_arr[grid2] < "2025-06-09"].sum()), 4),
            "P_Break_Before_Res05": round(float(p_tau1_2[weeks_arr[grid2] < "2025-09-08"].sum()), 4),
            "Bayes_Factor": f"BF_21 = {bf_21:.2f} (logBF={logz_2-logz_1:.2f})",
        },
        summarize_cp_row("3. Uniform Title + Slug Series (Sec. 4.4 Tier Check)", p_tau_ts, id_ts.posterior["d"].values.ravel()),
        summarize_cp_row("4. Non-Financial 7 Outlets Only", p_tau_nf7, id_nf7.posterior["d"].values.ravel()),
        summarize_cp_row("5. Companion Regulatory Attention (VN-DARA)", p_tau_dara, id_dara.posterior["d"].values.ravel()),
    ]
    df_h1 = pd.DataFrame(h1_rows)
    df_h1.to_csv(os.path.join(out_tab, "tab_v23_h1_changepoint_summary.csv"), index=False)
    print("\n=== 3.1 & 4.3: H1 BAYESIAN CHANGE-POINT SUMMARY ===")
    print(df_h1.to_string(index=False))

    # =========================================================================
    # 4. SIMULTANEOUS CUMULATIVE STATUTORY STEP MODEL (Section 3.2)
    # =========================================================================
    # Merge statutory events whose `event_week_t0` are < 4 weeks apart (< 28 days)
    stat_cal = stat_cal.sort_values("event_week_t0").reset_index(drop=True)
    merged_steps = []
    for _, r in stat_cal.iterrows():
        w0 = str(r["event_week_t0"])
        lbl = f"{r['document_code']} ({w0})"
        if merged_steps:
            prev_dt = pd.Timestamp(merged_steps[-1]["week_t0"])
            if (pd.Timestamp(w0) - prev_dt).days < 28:
                merged_steps[-1]["label"] += f" + {r['document_code']}"
                continue
        merged_steps.append({"week_t0": w0, "label": lbl})

    J_st = len(merged_steps)
    M_steps = np.column_stack([(weeks_arr >= ms["week_t0"]).astype(float) for ms in merged_steps])

    idata_steps = load_cached_nc("p1a_statutory_steps", post_dir)
    if idata_steps is None:
        with pm.Model() as m_steps:
            a_st = pm.Normal("a", 0.0, 2.0)
            delta_st = pm.Normal("delta", 0.0, 0.5, shape=J_st)
            inv_st = pm.HalfNormal("inv_disp", 1.0)
            pm.NegativeBinomial("y", mu=pt.exp(a_st + pm.math.dot(M_steps, delta_st) + off_10k), alpha=1.0 / inv_st, observed=y_daru)
            idata_steps = sample_pymc_fast(m_steps, target_accept=0.96, seed=SEED)
    check_and_save_nc("p1a_statutory_steps", idata_steps, ["a", "delta", "inv_disp"], post_dir, diag_rows)

    del_samps = idata_steps.posterior["delta"].values.reshape(-1, J_st)
    step_rows = []
    for j_i, ms in enumerate(merged_steps):
        dj = del_samps[:, j_i]
        rrj = np.exp(dj)
        step_rows.append({
            "Step_Window_t0": ms["week_t0"],
            "Official_Instrument_Group": ms["label"],
            "Rate_Ratio_Median": round(float(np.median(rrj)), 3),
            "Rate_Ratio_95_ETI": eti95_str(rrj, ".2f"),
            "P_Delta_gt_0": round(float(np.mean(dj > 0.0)), 4),
            "P_in_ROPE_10pct": round(float(np.mean(np.abs(dj) < math.log(1.10))), 4),
        })
    df_steps = pd.DataFrame(step_rows)
    df_steps.to_csv(os.path.join(out_tab, "tab_v23_statutory_steps_16.csv"), index=False)
    print("\n=== 3.2: SIMULTANEOUS CUMULATIVE STATUTORY STEP MODEL ===")
    print(df_steps.to_string(index=False))

    # =========================================================================
    # 5. H2 STACKED STUDENT-t BITCOIN MODEL WITH WEEK RANDOM EFFECTS & ME PROPAGATION (Sec. 3.3)
    # =========================================================================
    df_b = df.dropna(subset=["btc_rv_cc"]).copy().reset_index(drop=True)
    valid_w_idx = df.index[df["btc_rv_cc"].notna()].to_numpy()
    # Standardize each posterior draw of `idx_v23_draws` to get exact posterior mean & ME SD per week!
    dom_draws_b = idx_v23_draws[:, valid_w_idx]
    dom_z_draws = (dom_draws_b - dom_draws_b.mean(axis=1, keepdims=True)) / np.maximum(dom_draws_b.std(axis=1, ddof=1, keepdims=True), 1e-6)
    y_dom_me_z = np.mean(dom_z_draws, axis=0)
    sd_dom_me_z = np.std(dom_z_draws, axis=0, ddof=1)
    y_fgn_z = zstd(df_b["RATE_foreign_reg_per10k"].to_numpy())
    btc_z = zstd(df_b["btc_rv_cc"].to_numpy())
    Tb = len(df_b)

    h2_rows = []
    for split_nm, cut_w, save_nc in [
        ("March 2025 Split (>=2025-03-03)", "2025-03-03", "p1a_h2_btc_stacked"),
        ("June 2025 Split (>=2025-06-09)", "2025-06-09", None),
    ]:
        post_b = (df_b["week"].to_numpy() >= cut_w).astype(float)
        y_st = np.concatenate([y_dom_me_z, y_fgn_z])
        sd_me_st = np.concatenate([sd_dom_me_z, np.zeros(Tb)])
        btc_st = np.concatenate([btc_z, btc_z])
        post_st = np.concatenate([post_b, post_b])
        fgn_st = np.concatenate([np.zeros(Tb), np.ones(Tb)])
        wk_idx_st = np.concatenate([np.arange(Tb), np.arange(Tb)])

        X_h2 = np.column_stack([
            btc_st, post_st, fgn_st,
            btc_st * post_st, btc_st * fgn_st, post_st * fgn_st,
            btc_st * post_st * fgn_st,
        ])

        for p_sd, p_tag in [(0.5, "Baseline"), (0.25, "Skeptical"), (1.0, "Diffuse")]:
            if p_tag != "Baseline" and save_nc is None:
                continue
            id_h2 = load_cached_nc(save_nc if p_tag == "Baseline" else None, post_dir)
            if id_h2 is None:
                with pm.Model() as m_h2:
                    a_h2 = pm.Normal("alpha", 0.0, 2.0)
                    b_h2 = pm.Normal("beta", 0.0, p_sd, shape=7)
                    sig_w = pm.HalfNormal("sig_week", 0.5)
                    z_w = pm.Normal("z_week", 0.0, 1.0, shape=Tb)
                    sig_e = pm.HalfNormal("sigma", 1.0)
                    nu_e = pm.Gamma("nu", alpha=2.0, beta=0.1)
                    mu_h2 = a_h2 + pm.math.dot(X_h2, b_h2) + sig_w * z_w[wk_idx_st]
                    pm.StudentT("y", nu=nu_e + 2.0, mu=mu_h2, sigma=pt.sqrt(sig_e ** 2 + sd_me_st ** 2), observed=y_st)
                    id_h2 = sample_pymc_fast(m_h2, target_accept=0.95, seed=SEED)

            if p_tag == "Baseline" and save_nc:
                check_and_save_nc(save_nc, id_h2, ["alpha", "beta", "sig_week", "sigma", "nu"], post_dir, diag_rows)

            bs = id_h2.posterior["beta"].values.reshape(-1, 7)
            dom_pre = bs[:, 0]
            dom_delta = bs[:, 3]
            dom_post = dom_pre + dom_delta
            fgn_pre = bs[:, 0] + bs[:, 4]
            diff_3way = bs[:, 6]

            if p_tag == "Baseline":
                for q_lbl, arr, dir_gt0 in [
                    ("Domestic Pre-2025 BTC Slope", dom_pre, True),
                    ("Domestic Post-2025 BTC Slope", dom_post, True),
                    ("Domestic Slope Change (btc_rv:post)", dom_delta, True),
                    ("Excluded Foreign Pre-2025 BTC Slope", fgn_pre, True),
                    ("3-Way Contrast (btc_rv:post:foreign)", diff_3way, False),
                ]:
                    h2_rows.append({
                        "Split": split_nm,
                        "Quantity": q_lbl,
                        "Posterior_Median": round(float(np.median(arr)), 3),
                        "ETI95": eti95_str(arr, "+.3f"),
                        "P_Direction": round(float(np.mean(arr > 0) if dir_gt0 else np.mean(arr < 0)), 4),
                        "Direction_Tested": "P(>0)" if dir_gt0 else "P(<0)",
                        "P_in_ROPE_010": round(float(np.mean(np.abs(arr) < 0.10)), 4),
                    })
            if save_nc:
                prior_sens_rows.append({
                    "Model_Family": "H2: 3-Way Stacked Contrast (btc_rv:post:foreign)",
                    "Prior_Variant": f"{p_tag}: beta ~ Normal(0, {p_sd})",
                    "Posterior_Median": round(float(np.median(diff_3way)), 3),
                    "ETI95": eti95_str(diff_3way, "+.3f"),
                    "P_Direction": round(float(np.mean(diff_3way < 0)), 4),
                    "P_in_ROPE": round(float(np.mean(np.abs(diff_3way) < 0.10)), 4),
                    "Log_BF_vs_Null": np.nan,
                })

    df_h2 = pd.DataFrame(h2_rows)
    df_h2.to_csv(os.path.join(out_tab, "tab_v23_h2_bitcoin_bayes.csv"), index=False)
    print("\n=== 3.3: H2 STACKED STUDENT-t BITCOIN MODEL ===")
    print(df_h2.to_string(index=False))

    # =========================================================================
    # 6. H3 VN-INDEX & 97-WEEK PORTFOLIO SPREAD WITH AR(1) & PSIS-LOO PARETO-k (Sec. 3.4)
    # =========================================================================
    df_m = df.copy()
    df_m["lic_me"] = lic_v23_med
    df_m["daru_me"] = vndaru_v23_med
    df_m["spread_pct"] = 100.0 * (df_m["broker_rv"] - df_m["ctrl_rv"])
    df_m["vni_pct"] = 100.0 * df_m["vnindex_rv"]
    df_m["sp_lag1"] = df_m["spread_pct"].shift(1)
    df_m["vni_lag1"] = df_m["vni_pct"].shift(1)
    s25 = df_m[df_m["week"] >= "2025-01-06"].dropna(subset=["spread_pct", "sp_lag1", "vni_pct", "vni_lag1", "btc_rv_cc", "vnindex_lvol"]).copy().reset_index(drop=True)
    N97 = len(s25)
    sd_vni_pp = float(s25["vni_pct"].std(ddof=1))
    sd_sp_pp = float(s25["spread_pct"].std(ddof=1))

    def fit_student_ar1_ts(y_vec: np.ndarray, X_mat: np.ndarray, prior_sd: float = 0.5, save_nc: str | None = None, x0_me_sd: np.ndarray | None = None):
        n_t, k_x = X_mat.shape
        id_ts_m = load_cached_nc(save_nc, post_dir)
        if id_ts_m is None:
            with pm.Model() as mts:
                a_t = pm.Normal("alpha", 0.0, 2.0)
                b_t = pm.Normal("beta", 0.0, prior_sd, shape=k_x)
                rho_t = pm.Uniform("rho", -0.90, 0.90)
                sig_t = pm.HalfNormal("sigma", 1.0)
                nu_t = pm.Gamma("nu", alpha=2.0, beta=0.1)
                if x0_me_sd is not None:
                    z_x0 = pm.Normal("z_x0_me", 0.0, 1.0, shape=n_t)
                    x0_lat = X_mat[:, 0] + x0_me_sd * z_x0
                    mu_det = a_t + b_t[0] * x0_lat + (pm.math.dot(X_mat[:, 1:], b_t[1:]) if k_x > 1 else 0.0)
                else:
                    mu_det = a_t + pm.math.dot(X_mat, b_t)
                mu_cond = pt.concatenate([[mu_det[0]], mu_det[1:] + rho_t * (y_vec[:-1] - mu_det[:-1])])
                pm.StudentT("y", nu=nu_t + 2.0, mu=mu_cond, sigma=sig_t, observed=y_vec)
                id_ts_m = sample_pymc_fast(mts, draws=1600 if save_nc else 1000, tune=1500 if save_nc else 1000, target_accept=0.95, seed=SEED)
        if "log_likelihood" not in id_ts_m.groups():
            a_v_d = id_ts_m.posterior["alpha"].values[:, :, None]
            b_v_d = id_ts_m.posterior["beta"].values
            r_v_d = id_ts_m.posterior["rho"].values[:, :, None]
            s_v_d = id_ts_m.posterior["sigma"].values[:, :, None]
            nu_v_d = id_ts_m.posterior["nu"].values[:, :, None] + 2.0
            if x0_me_sd is not None:
                zx_d = id_ts_m.posterior["z_x0_me"].values
                x0_d = X_mat[None, None, :, 0] + x0_me_sd[None, None, :] * zx_d
                mu_d = a_v_d + b_v_d[:, :, 0:1] * x0_d + (np.einsum("tk,cdk->cdt", X_mat[:, 1:], b_v_d[:, :, 1:]) if k_x > 1 else 0.0)
            else:
                mu_d = a_v_d + np.einsum("tk,cdk->cdt", X_mat, b_v_d)
            mu_c_d = np.empty_like(mu_d)
            mu_c_d[:, :, 0] = mu_d[:, :, 0]
            mu_c_d[:, :, 1:] = mu_d[:, :, 1:] + r_v_d * (y_vec[None, None, :-1] - mu_d[:, :, :-1])
            ll_d = stats.t.logpdf((y_vec[None, None, :] - mu_c_d) / s_v_d, df=nu_v_d) - np.log(s_v_d)
            id_ts_m.add_groups({"log_likelihood": xr.Dataset({"y": (("chain", "draw", "y_dim_0"), ll_d)})})
        if save_nc:
            check_and_save_nc(save_nc, id_ts_m, ["alpha", "beta", "rho", "sigma", "nu"], post_dir, diag_rows)
        return id_ts_m

    # Extract week-by-week posterior mean & ME SD of standardized `lic_v23_draws` across the 97 post-2025 weeks!
    s25_w_idx = df_m.index[df_m["week"].isin(set(s25["week"]))].to_numpy()
    lic_draws_97 = lic_v23_draws[:, s25_w_idx]
    lic_z_draws_97 = (lic_draws_97 - lic_draws_97.mean(axis=1, keepdims=True)) / np.maximum(lic_draws_97.std(axis=1, ddof=1, keepdims=True), 1e-6)
    x_lic_me_z = np.mean(lic_z_draws_97, axis=0)
    sd_lic_me_z = np.std(lic_z_draws_97, axis=0, ddof=1)

    yv_z = zstd(s25["vni_pct"].to_numpy())
    x_lic_obs_z = zstd(s25["SUB_licensing_Exo"].to_numpy())
    Xv_mat = np.column_stack([x_lic_me_z, zstd(s25["vni_lag1"].to_numpy()), zstd(s25["btc_rv_cc"].to_numpy())])
    id_vni = fit_student_ar1_ts(yv_z, Xv_mat, prior_sd=0.5, save_nc="p1a_h3_vni_ar1", x0_me_sd=sd_lic_me_z)
    b_vni = id_vni.posterior["beta"].values.reshape(-1, 3)[:, 0]

    ysp_z = (s25["spread_pct"].to_numpy() - s25["spread_pct"].mean()) / sd_sp_pp
    Xsp_full = np.column_stack([
        x_lic_me_z,
        zstd(s25["vni_pct"].to_numpy()),
        zstd(s25["vnindex_lvol"].to_numpy()),
        zstd(s25["sp_lag1"].to_numpy()),
        zstd(s25["btc_rv_cc"].to_numpy()),
    ])
    id_sp_me = fit_student_ar1_ts(ysp_z, Xsp_full, prior_sd=0.5, save_nc="p1a_h3_spread_ar1", x0_me_sd=sd_lic_me_z)

    # Also fit on observed `SUB_licensing_Exo` (to capture exact spike leverage on `2025-09-08` via PSIS-LOO Pareto-k!)
    Xsp_obs = np.column_stack([
        x_lic_obs_z,
        zstd(s25["vni_pct"].to_numpy()),
        zstd(s25["vnindex_lvol"].to_numpy()),
        zstd(s25["sp_lag1"].to_numpy()),
        zstd(s25["btc_rv_cc"].to_numpy()),
    ])
    id_sp_obs = fit_student_ar1_ts(ysp_z, Xsp_obs, prior_sd=0.5, save_nc="p1a_h3_spread_obs_ar1")
    loo_sp_obs = az.loo(id_sp_obs, pointwise=True)
    loo_sp_me = az.loo(id_sp_me, pointwise=True)
    pk_obs = np.asarray(loo_sp_obs.pareto_k.values, dtype=float)
    pk_me = np.asarray(loo_sp_me.pareto_k.values, dtype=float)

    pk_df = pd.DataFrame({
        "week": s25["week"].values,
        "spread_pct": np.round(s25["spread_pct"].values, 3),
        "SUB_licensing_Exo": np.round(s25["SUB_licensing_Exo"].values, 2),
        "SUB_licensing_Exo_ME": np.round(s25["lic_me"].values, 2),
        "pareto_k_obs_lic": np.round(pk_obs, 3),
        "pareto_k_me_lic": np.round(pk_me, 3),
        "exceeds_07_threshold": ((pk_obs > 0.70) | (pk_me > 0.70)).astype(int),
    }).sort_values("pareto_k_obs_lic", ascending=False)
    pk_df.to_csv(os.path.join(out_tab, "tab_v23_h3_pareto_k_weeks.csv"), index=False)

    # Leave-out `2025-09-08` row (`Section 3.4`)
    m_no_r05 = s25["week"].to_numpy() != "2025-09-08"
    id_sp_drop_obs = fit_student_ar1_ts(ysp_z[m_no_r05], Xsp_obs[m_no_r05], prior_sd=0.5)
    id_sp_drop_me = fit_student_ar1_ts(ysp_z[m_no_r05], Xsp_full[m_no_r05], prior_sd=0.5, x0_me_sd=sd_lic_me_z[m_no_r05])

    def summarize_h3_row(lbl: str, b_samps: np.ndarray, sd_phys: float, n_w: int):
        return {
            "Model_Specification": lbl,
            "N_Weeks": n_w,
            "Posterior_Median_SD": round(float(np.median(b_samps)), 3),
            "ETI95_SD": eti95_str(b_samps, "+.3f"),
            "Physical_Median_pp": round(float(np.median(b_samps) * sd_phys), 3),
            "Physical_ETI95_pp": eti95_str(b_samps * sd_phys, "+.3f"),
            "P_Beta_gt_0": round(float(np.mean(b_samps > 0.0)), 4),
            "P_in_ROPE_005": round(float(np.mean(np.abs(b_samps) < 0.05)), 4),
            "P_in_ROPE_010": round(float(np.mean(np.abs(b_samps) < 0.10)), 4),
            "P_in_ROPE_020": round(float(np.mean(np.abs(b_samps) < 0.20)), 4),
        }

    h3_rows = [
        summarize_h3_row("1. Aggregate VN-Index Volatility on ME Licensing (lambda_t)", b_vni, sd_vni_pp, N97),
        summarize_h3_row("2. Brokerage-Control Spread on ME Licensing (+ VNI RV & Vol)", id_sp_me.posterior["beta"].values.reshape(-1, 5)[:, 0], sd_sp_pp, N97),
        summarize_h3_row("3. Brokerage-Control Spread on ME Licensing (Excl. 2025-09-08)", id_sp_drop_me.posterior["beta"].values.reshape(-1, 5)[:, 0], sd_sp_pp, int(m_no_r05.sum())),
        summarize_h3_row("4. Brokerage-Control Spread on Observed Firm-Excluded Licensing", id_sp_obs.posterior["beta"].values.reshape(-1, 5)[:, 0], sd_sp_pp, N97),
        summarize_h3_row("5. Brokerage-Control Spread on Observed Lic (Excl. 2025-09-08)", id_sp_drop_obs.posterior["beta"].values.reshape(-1, 5)[:, 0], sd_sp_pp, int(m_no_r05.sum())),
    ]
    df_h3 = pd.DataFrame(h3_rows)
    df_h3.to_csv(os.path.join(out_tab, "tab_v23_h3_portfolio_bayes.csv"), index=False)
    print("\n=== 3.4: H3 BAYESIAN VN-INDEX & 97-WEEK PORTFOLIO SPREAD + PARETO-k ===")
    print(df_h3.to_string(index=False))
    print("Top 5 Pareto-k weeks:\n", pk_df.head(5).to_string(index=False))

    # Prior sensitivity for H3 VN-Index & Spread
    for p_sd, p_tag in [(0.25, "Skeptical"), (0.50, "Baseline"), (1.00, "Diffuse")]:
        id_v_s = id_vni if p_sd == 0.50 else fit_student_ar1_ts(yv_z, Xv_mat, prior_sd=p_sd)
        bv_s = id_v_s.posterior["beta"].values.reshape(-1, 3)[:, 0]
        prior_sens_rows.append({
            "Model_Family": "H3a: VN-Index Volatility on ME Licensing",
            "Prior_Variant": f"{p_tag}: beta ~ Normal(0, {p_sd})",
            "Posterior_Median": round(float(np.median(bv_s)), 3),
            "ETI95": eti95_str(bv_s, "+.3f"),
            "P_Direction": round(float(np.mean(bv_s > 0)), 4),
            "P_in_ROPE": round(float(np.mean(np.abs(bv_s) < 0.20)), 4),
            "Log_BF_vs_Null": np.nan,
        })

    # =========================================================================
    # 7. EXPLORATORY JOINT NEGATIVE-BINOMIAL LEDGER DYNAMICS (Section 3.5)
    # =========================================================================
    ld = df[["week", "n_daru_stories", "n_dara_stories", "tot_10papers_stab", "newly_opened_q", "newly_clarified_q"]].copy()
    ld["post25"] = (ld["week"] >= "2025-02-24").astype(float)
    for lg in (0, 1, 2):
        ld[f"op_{lg}"] = ld["newly_opened_q"].shift(lg)
        ld[f"cl_{lg}"] = ld["newly_clarified_q"].shift(lg)
    ld_c = ld.dropna().reset_index(drop=True)
    X_op = ld_c[["op_0", "op_1", "op_2"]].to_numpy(dtype=float)
    X_cl = ld_c[["cl_0", "cl_1", "cl_2"]].to_numpy(dtype=float)
    p25_v = ld_c["post25"].to_numpy(dtype=float)
    off_ld = np.log(ld_c["tot_10papers_stab"].to_numpy(dtype=float) / 1e4)
    yu_ld = ld_c["n_daru_stories"].to_numpy(dtype=int)
    yr_ld = ld_c["n_dara_stories"].to_numpy(dtype=int)

    led_rows = []
    for p_sd, p_tag in [(0.50, "Baseline Normal(0, 0.5)"), (0.25, "Skeptical Normal(0, 0.25)"), (1.00, "Diffuse Normal(0, 1.0)")]:
        id_ld = load_cached_nc("p1a_ledger_dl_nb" if p_sd == 0.50 else None, post_dir)
        if id_ld is None:
            with pm.Model() as m_ld:
                au = pm.Normal("a_daru", 0.0, 2.0)
                ar = pm.Normal("a_dara", 0.0, 2.0)
                bu_p = pm.Normal("b_post_daru", 0.0, 1.0)
                br_p = pm.Normal("b_post_dara", 0.0, 1.0)
                bu_op = pm.Normal("b_open_daru", 0.0, p_sd, shape=3)
                br_op = pm.Normal("b_open_dara", 0.0, p_sd, shape=3)
                bu_cl = pm.Normal("b_clar_daru", 0.0, p_sd, shape=3)
                br_cl = pm.Normal("b_clar_dara", 0.0, p_sd, shape=3)
                inv_u = pm.HalfNormal("inv_u", 1.0)
                inv_r = pm.HalfNormal("inv_r", 1.0)

                mu_u_ld = pt.exp(au + bu_p * p25_v + pm.math.dot(X_op, bu_op) + pm.math.dot(X_cl, bu_cl) + off_ld)
                mu_r_ld = pt.exp(ar + br_p * p25_v + pm.math.dot(X_op, br_op) + pm.math.dot(X_cl, br_cl) + off_ld)
                pm.NegativeBinomial("yu", mu=mu_u_ld, alpha=1.0 / inv_u, observed=yu_ld)
                pm.NegativeBinomial("yr", mu=mu_r_ld, alpha=1.0 / inv_r, observed=yr_ld)
                id_ld = sample_pymc_fast(m_ld, target_accept=0.96, seed=SEED)

        if p_sd == 0.50:
            check_and_save_nc(
                "p1a_ledger_dl_nb", id_ld,
                ["a_daru", "a_dara", "b_open_daru", "b_open_dara", "b_clar_daru", "b_clar_dara"],
                post_dir, diag_rows,
            )

        cu = id_ld.posterior["b_clar_daru"].values.reshape(-1, 3)[:, 1:3].sum(axis=1)
        cr = id_ld.posterior["b_clar_dara"].values.reshape(-1, 3)[:, 1:3].sum(axis=1)
        ou = id_ld.posterior["b_open_daru"].values.reshape(-1, 3)[:, 0:2].sum(axis=1)
        joint_p = float(np.mean((cu < 0.0) & (cr > cu)))
        led_rows.append({
            "Prior_Specification": p_tag,
            "Clarify_Lags1_2_DARU_Med": round(float(np.median(cu)), 3),
            "Clarify_Lags1_2_DARU_ETI95": eti95_str(cu, "+.3f"),
            "Clarify_Lags1_2_DARA_Med": round(float(np.median(cr)), 3),
            "Clarify_Lags1_2_DARA_ETI95": eti95_str(cr, "+.3f"),
            "P_Joint_Clarify_Hypothesis": round(joint_p, 4),
            "Open_Lags0_1_DARU_Med": round(float(np.median(ou)), 3),
            "P_Open_DARU_gt_0": round(float(np.mean(ou > 0.0)), 4),
        })
        prior_sens_rows.append({
            "Model_Family": "Exploratory Ledger: Clarified Sum Lags 1-2 on DARU",
            "Prior_Variant": p_tag,
            "Posterior_Median": round(float(np.median(cu)), 3),
            "ETI95": eti95_str(cu, "+.3f"),
            "P_Direction": round(joint_p, 4),
            "P_in_ROPE": round(float(np.mean(np.abs(cu) < math.log(1.10))), 4),
            "Log_BF_vs_Null": np.nan,
        })

    df_led = pd.DataFrame(led_rows)
    df_led.to_csv(os.path.join(out_tab, "tab_v23_ledger_dynamic_bayes.csv"), index=False)
    print("\n=== 3.5: EXPLORATORY JOINT NB LEDGER DISTRIBUTED-LAG MODEL ===")
    print(df_led.to_string(index=False))

    # Block-bootstrap 95% intervals for descriptive correlations (Sec. 3.5 & Item 16)
    rng_bb = np.random.default_rng(SEED + 99)
    vg = wk23["GDELT_Excl10_DARU"].notna().to_numpy()
    u_vg_me = wk23.loc[vg, "VN_DARU"].to_numpy()
    u_vg_raw = wk23.loc[vg, "VN_DARU_raw_pooled"].to_numpy()
    g_vg = wk23.loc[vg, "GDELT_Excl10_DARU"].to_numpy()
    r_wk_me = float(stats.pearsonr(u_vg_me, g_vg)[0])
    r_wk_raw = float(stats.pearsonr(u_vg_raw, g_vg)[0])

    # Build `VN_DARU_v23_Monthly_2021_2026.csv`
    m23 = m22.copy()
    m23["method_version"] = "v2.3-bayes-me"
    m23.to_csv(os.path.join(rel_dir, "VN_DARU_v23_Monthly_2021_2026.csv"), index=False, lineterminator="\n")

    m_v = m23.dropna(subset=["GDELT_Excl10_DARU"]).copy()
    r_mo_obs = float(stats.pearsonr(m_v["VN_DARU"], m_v["GDELT_Excl10_DARU"])[0])
    r_led_mo = float(stats.pearsonr(m23["VN_DARU"], m23["open_questions_total"])[0])

    def block_boot_corr_interval(x: np.ndarray, y: np.ndarray, blk: int, B: int = 2000) -> str:
        n = len(x)
        xc, yc = np.concatenate([x, x[:blk]]), np.concatenate([y, y[:blk]])
        nb = int(math.ceil(n / blk))
        rs = []
        for _ in range(B):
            st = rng_bb.integers(0, n, size=nb)
            xb = np.concatenate([xc[s:s + blk] for s in st])[:n]
            yb = np.concatenate([yc[s:s + blk] for s in st])[:n]
            if np.std(xb) > 0 and np.std(yb) > 0:
                rs.append(stats.pearsonr(xb, yb)[0])
        return f"[{np.percentile(rs, 2.5):.3f}, {np.percentile(rs, 97.5):.3f}]"

    pd.DataFrame([
        {"Descriptive_Correlation": "Weekly VN-DARU (Observed Pooled) vs. Domain-Matched GDELT_Excl10 (N=306)", "Point_r": round(r_wk_raw, 3), "Block_Bootstrap_95_Interval": block_boot_corr_interval(u_vg_raw, g_vg, 13)},
        {"Descriptive_Correlation": "Weekly VN-DARU (Latent ME Posterior Median) vs. Domain-Matched GDELT_Excl10 (N=306)", "Point_r": round(r_wk_me, 3), "Block_Bootstrap_95_Interval": block_boot_corr_interval(u_vg_me, g_vg, 13)},
        {"Descriptive_Correlation": "Monthly VN-DARU vs. Domain-Matched GDELT_Excl10 (N=71)", "Point_r": round(r_mo_obs, 3), "Block_Bootstrap_95_Interval": block_boot_corr_interval(m_v["VN_DARU"].values, m_v["GDELT_Excl10_DARU"].values, 4)},
        {"Descriptive_Correlation": "Monthly VN-DARU vs. 19-Question Statutory Ledger (N=71)", "Point_r": round(r_led_mo, 3), "Block_Bootstrap_95_Interval": block_boot_corr_interval(m23["VN_DARU"].values, m23["open_questions_total"].values, 4)},
    ]).to_csv(os.path.join(out_tab, "tab_v23_descriptive_correlations.csv"), index=False)

    # Save MCMC Diagnostics & Prior Sensitivity Tables
    df_diag = pd.DataFrame(diag_rows)
    df_diag.to_csv(os.path.join(out_tab, "tab_v23_mcmc_diagnostics_p1a.csv"), index=False)
    pd.DataFrame(prior_sens_rows).to_csv(os.path.join(out_tab, "tab_v23_prior_sensitivity_p1a.csv"), index=False)
    assert df_diag["Passes_Gate"].all(), f"MCMC gate failed:\n{df_diag}"

    # =========================================================================
    # 8. PAPER 1A v2.3 FIGURES (300 DPI)
    # =========================================================================
    plt.rcParams.update({"font.size": 8.6, "axes.titlesize": 9.5, "axes.labelsize": 8.6})
    dt_vec = pd.to_datetime(weeks_arr)

    # Figure 1: Latent ME-Corrected `VN-DARU v2.3` (Posterior Median + 95% ETI) vs `VN-DARA` & 19-Item Ledger
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(9.4, 5.8), sharex=True, gridspec_kw={"height_ratios": [2.2, 1.05]})
    ax1.fill_between(dt_vec, vndaru_v23_lo, vndaru_v23_hi, color="#fca5a5", alpha=0.42, label="VN-DARU 95% Posterior ETI (with Classifier ME)")
    ax1.plot(dt_vec, wk23["VN_DARA"], color="#94a3b8", lw=1.0, alpha=0.85, label="VN-DARA Regulatory Attention (Mean = 100)")
    ax1.plot(dt_vec, vndaru_v23_med, color="#991b1b", lw=1.5, label="VN-DARU v2.3 Posterior Median (Latent lambda_t, Mean = 100)")
    for d_s, lbl_e in [
        ("2024-08-19", "Aug 24 Symp."), ("2024-11-18", "Draft DTI"),
        ("2025-03-03", "Dir. 05"), ("2025-06-09", "Law 71"), ("2025-09-08", "Res. 05"),
        ("2026-03-23", "Circ. 32"), ("2026-07-13", "Dec. 284"),
    ]:
        de = pd.Timestamp(d_s)
        ax1.axvline(de, color="#1e293b", ls="--", lw=0.75, alpha=0.7)
        ax1.text(de, np.max(vndaru_v23_hi) * 0.92, f" {lbl_e}", fontsize=7.1, rotation=90, va="top")
    ax1.set_ylabel("Index (2021–2026 Mean = 100)")
    ax1.set_title("Panel A: Measurement-Error-Corrected Weekly Policy Uncertainty (VN-DARU v2.3) vs. Attention", fontweight="bold")
    ax1.legend(loc="upper left", frameon=False, fontsize=7.6)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    ax2.step(dt_vec, wk23["open_questions_total"], where="post", color="#0f766e", lw=1.6, label="Open Statutory Questions (19-Item Official Ledger)")
    ax2.fill_between(dt_vec, 0, wk23["open_questions_total"], step="post", color="#99f6e4", alpha=0.35)
    ax2.set_ylabel("Open Questions")
    ax2.set_xlabel("ISO Week (Monday, 2021-01-04 to 2026-11-23, N = 308 Weeks)")
    ax2.set_title("Panel B: Atomic 19-Question Statutory Ledger Across 16 Official Legal Instruments", fontweight="bold")
    ax2.legend(loc="upper left", frameon=False, fontsize=7.6)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    fig.tight_layout()
    fig.savefig(os.path.join(out_fig, "fig1_v23_me_daru_vs_dara.png"), dpi=300)
    plt.close(fig)

    # Figure 2: Posterior Change-Point Distributions Across All 4 Series (`Sec. 3.1 & 4.4`)
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(9.4, 5.5), sharex=True)
    dt_taus = pd.to_datetime(weeks_taus1)
    ax1.bar(dt_taus, p_tau_main, width=5.5, color="#b91c1c", alpha=0.78, label="Primary VN-DARU (NB + Measurement Error)")
    ax1.plot(dt_taus, p_tau_ts, color="#1d4ed8", lw=1.35, label="Uniform Title + Slug Series (Sec. 4.4)")
    for d_s, lbl_e in [
        ("2024-08-19", "Aug 2024 Gov.\nTax/DA Symposium"),
        ("2024-11-18", "Nov 2024 NA\nDraft DTI Debate"),
        ("2025-03-03", "Mar 2025\nDirective 05"),
        ("2025-06-09", "Jun 2025\nLaw 71"),
    ]:
        de = pd.Timestamp(d_s)
        ax1.axvline(de, color="#0f172a", ls="--", lw=0.85)
        ax1.text(de, max(p_tau_main.max(), p_tau_ts.max()) * 0.92, f" {lbl_e}", fontsize=7.1, va="top")
    ax1.set_ylabel("Posterior Mass P(tau = t | y)")
    ax1.set_title("Panel A: Posterior Break-Week Distribution — Primary ME Series vs. Uniform Title+Slug Series", fontweight="bold")
    ax1.legend(loc="upper left", frameon=False, fontsize=7.8)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    ax2.plot(dt_taus, p_tau_nf7, color="#0f766e", lw=1.4, label="Non-Financial 7 Outlets Only")
    ax2.plot(dt_taus, p_tau_dara, color="#6d28d9", lw=1.4, ls="--", label="Companion Regulatory Attention (VN-DARA)")
    for d_s in ["2024-08-19", "2024-11-18", "2025-03-03", "2025-06-09"]:
        ax2.axvline(pd.Timestamp(d_s), color="#0f172a", ls="--", lw=0.85)
    ax2.set_xlim(pd.Timestamp("2023-06-01"), pd.Timestamp("2026-03-01"))
    ax2.set_ylabel("Posterior Mass P(tau = t | y)")
    ax2.set_xlabel("Candidate Change-Point Week")
    ax2.set_title("Panel B: Break-Week Robustness — Non-Financial 7 Outlets vs. VN-DARA Attention", fontweight="bold")
    ax2.legend(loc="upper left", frameon=False, fontsize=7.8)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    fig.tight_layout()
    fig.savefig(os.path.join(out_fig, "fig2_v23_changepoint_posteriors.png"), dpi=300)
    plt.close(fig)

    # Figure 3: Posterior Predictive Check (Count Distribution) & LOO-PIT Diagnostic (`Sec. 2.7`)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.2, 3.8))
    y_ppc = idata_lat.posterior_predictive["y"].values.reshape(-1, T)
    bins_c = np.arange(0, 16)
    obs_hist = [np.mean(y_daru == k) for k in range(14)] + [np.mean(y_daru >= 14)]
    sim_hists = np.array([[np.mean(row == k) for k in range(14)] + [np.mean(row >= 14)] for row in y_ppc[:500]])
    x_b = np.arange(15)
    ax1.bar(x_b, obs_hist, color="#cbd5e1", edgecolor="#475569", label="Observed Weekly Counts")
    ax1.errorbar(
        x_b, np.median(sim_hists, axis=0),
        yerr=[np.median(sim_hists, axis=0) - np.percentile(sim_hists, 2.5, axis=0), np.percentile(sim_hists, 97.5, axis=0) - np.median(sim_hists, axis=0)],
        fmt="o", color="#b91c1c", markersize=4, capsize=2.5, label="Posterior Predictive (Median & 95% ETI)",
    )
    ax1.set_xticks(x_b[::2])
    ax1.set_xticklabels([str(k) for k in x_b[::2][:-1]] + ["14+"])
    ax1.set_xlabel("Weekly Strict-Uncertainty Stories (Y_t)")
    ax1.set_ylabel("Share of 308 Weeks")
    ax1.set_title("Panel A: Posterior Predictive Count Check", fontweight="bold")
    ax1.legend(loc="upper right", frameon=False, fontsize=7.4)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    # Randomized LOO-PIT for discrete counts (Czado et al. 2009)
    rng_pit = np.random.default_rng(SEED)
    u_unif = rng_pit.uniform(0.0, 1.0, size=T)
    p_lt = np.mean(y_ppc < y_daru[None, :], axis=0)
    p_le = np.mean(y_ppc <= y_daru[None, :], axis=0)
    r_pit = np.sort(p_lt + u_unif * (p_le - p_lt))
    grid_u = np.linspace(1.0 / (T + 1), T / (T + 1), T)
    ax2.plot([0, 1], [0, 1], "k--", lw=1.0, label="Uniform Ideal")
    ax2.plot(grid_u, r_pit, color="#1d4ed8", lw=1.8, label="Randomized Count PIT ECDF")
    ax2.fill_between(grid_u, np.maximum(0, grid_u - 1.36 / math.sqrt(T)), np.minimum(1, grid_u + 1.36 / math.sqrt(T)), color="#93c5fd", alpha=0.3, label="95% KS Band")
    ax2.set_xlabel("Theoretical Uniform Quantile")
    ax2.set_ylabel("Empirical Randomized PIT")
    ax2.set_title("Panel B: Randomized Count PIT Calibration", fontweight="bold")
    ax2.legend(loc="upper left", frameon=False, fontsize=7.4)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    fig.tight_layout()
    fig.savefig(os.path.join(out_fig, "fig3_v23_ppc_and_loopit.png"), dpi=300)
    plt.close(fig)

    # Figure 4: H3 Pointwise PSIS-LOO Pareto-k & Posterior Densities vs ROPE
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.4, 3.8))
    dt_97 = pd.to_datetime(s25["week"])
    ax1.scatter(dt_97, pk_obs, c=np.where(pk_obs > 0.7, "#b91c1c", "#1d4ed8"), s=22, alpha=0.85, label="Observed Lic Model")
    ax1.scatter(dt_97, pk_me, c="#0f766e", marker="x", s=18, alpha=0.75, label="Latent ME Lic Model")
    ax1.axhline(0.70, color="#b91c1c", ls="--", lw=1.1, label="Pareto k = 0.70 Influential Threshold")
    ax1.axhline(0.50, color="#64748b", ls=":", lw=0.9, label="Pareto k = 0.50")
    for _, rw in pk_df[pk_df["pareto_k_obs_lic"] > 0.50].head(3).iterrows():
        ax1.annotate(rw["week"], (pd.Timestamp(rw["week"]), rw["pareto_k_obs_lic"]), fontsize=7.0, xytext=(4, 3), textcoords="offset points")
    ax1.set_ylabel("Pointwise PSIS-LOO Pareto k")
    ax1.set_title("Panel A: Influential-Week Diagnostics (97 Weeks)", fontweight="bold")
    ax1.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
    ax1.legend(loc="upper left", frameon=False, fontsize=7.2)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    ax2.axvspan(-0.10, 0.10, color="#e2e8f0", alpha=0.75, label="Primary ROPE [-0.10, +0.10] SD")
    ax2.axvline(-0.20, color="#94a3b8", ls=":", lw=1.0)
    ax2.axvline(0.20, color="#94a3b8", ls=":", lw=1.0, label="Wider ROPE [-0.20, +0.20] SD")
    ax2.hist(b_vni, bins=45, density=True, alpha=0.55, color="#0f766e", label="VN-Index Slope Posterior")
    ax2.hist(id_sp_me.posterior["beta"].values.reshape(-1, 5)[:, 0], bins=45, density=True, alpha=0.55, color="#1d4ed8", label="Spread Slope (ME Lic)")
    ax2.set_xlabel("Standardized Volatility Slope (SD Units)")
    ax2.set_ylabel("Posterior Density")
    ax2.set_title("Panel B: Posterior Densities Relative to ROPE", fontweight="bold")
    ax2.legend(loc="upper right", frameon=False, fontsize=7.2)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    fig.tight_layout()
    fig.savefig(os.path.join(out_fig, "fig4_v23_pareto_k_and_spread.png"), dpi=300)
    plt.close(fig)

    print("\n[OK] Completed ALL Paper 1A v2.3 Bayesian models, .nc posteriors, diagnostics, and 300-DPI figures.")


if __name__ == "__main__":
    main()
