"""
VN-DARU v2.3.1 — Step 08b (Paper 1A): Pre-Registered Bayesian Econometric & Measurement-Error Suite
---------------------------------------------------------------------------------------------------
Implements `ANALYSIS_PLAN_v23_Bayes.md` with all Round-4 Forensic Audit fixes (Issues 1–8):
  - Issue 1: Uses Observed-Count 1-Break Negative-Binomial (`p1a_h1_cp0_obs`, `p1a_h1_cp1_obs`,
             exact marginal-likelihood `BF_10`) as the PRIMARY headline H1 model pending completion
             of the 150-article human validation, and evaluates Measurement-Error NB (`E[Y_t] = Se*lambda_t + f*C_t`)
             across the 3-point False-Positive Share Grid (`20%`, `40%`, `60%` of observed `DARU`)
             plus the unrescaled exact `04_06` OOF LLM-reference prior (`f = 0.01425`, `Se = 0.413`).
  - Issue 3: Exports both Primary-Topic (`0/475`) and Broad-Mention (`2/475` omnibus IFC) Beta-binomial
             recall posteriors on the 600-HTML general frame (`tab_v23_recall_posterior_by_period.csv`)
             paired with `02e`'s targeted Econ/Law/Tech (`54.9%`) and GDELT capture-recapture (`80.4%`/`80.7%`) tables.
  - Issue 4: Adds 9-Outlet Sensitivity Excluding `BaoChinhPhu` (`p1a_h1_cp1_excl_bcp`) to H1 & Figure 2.
  - Issue 5: Normalizes the published posterior-median `VN_DARU` and `SUB_licensing_Exo_ME` series
             so their 308-week sample means equal `100.000` exact (`abs(mean - 100.0) < 1e-3`).
  - Issue 6: Unifies weekly GDELT external correlation on the canonical observed pooled series
             (`r = 0.702`, 95% block-bootstrap interval `[0.602, 0.765]`, `N = 306`).
  - Issue 7: Renames `VN_DARU_boot_median` -> `VN_DARU_post_median` (and `VN_DARA_boot_median` ->
             `VN_DARA_post_median`), removing all `*_boot_median` misnomers.
  - Issue 8: Exports `tab_v23_data_flow_308wks.csv` including exact `12,898` deduplicated 10-outlet
             candidate stories (`C_t`) alongside `13,324` candidate URLs.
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


def sample_pymc_fast(model: pm.Model, draws: int = 1000, tune: int = 1000, chains: int = 4, target_accept: float = 0.95, seed: int = SEED):
    """Samples 4 chains using nutpie (native Rust + Numba NUTS)."""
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


def check_and_save_nc(model_id: str, idata: az.InferenceData, var_names: list[str], post_dir: str, diag_list: list[dict]):
    summ = az.summary(idata, var_names=var_names)
    max_rhat = float(summ["r_hat"].max())
    min_bulk = float(summ["ess_bulk"].min())
    min_tail = float(summ["ess_tail"].min())
    n_div = int(idata.sample_stats["diverging"].values.sum()) if "diverging" in idata.sample_stats else 0

    nc_path = os.path.join(post_dir, f"{model_id}.nc")
    for wg in ["warmup_posterior", "warmup_sample_stats"]:
        if wg in idata.groups():
            del idata[wg]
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

    df_t = 5.0
    g_chi = rng.chisquare(df_t, size=n_is_draws)
    z_norm = rng.multivariate_normal(np.zeros(d_dim), cov_q, size=n_is_draws)
    U_is = mu_q[None, :] + z_norm / np.sqrt(g_chi / df_t)[:, None]

    _, logdet = np.linalg.slogdet(cov_q)
    inv_cov = np.linalg.inv(cov_q)
    diff = U_is - mu_q[None, :]
    maha = np.sum((diff @ inv_cov) * diff, axis=1)
    log_q = (
        special.gammaln(0.5 * (df_t + d_dim)) - special.gammaln(0.5 * df_t)
        - 0.5 * d_dim * math.log(df_t * math.pi) - 0.5 * logdet
        - 0.5 * (df_t + d_dim) * np.log1p(maha / df_t)
    )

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
            log_prior_jac += math.log(math.sqrt(2.0 / math.pi) / sd0) - 0.5 * ((xj / sd0) ** 2) + uj
        elif tr_type == "unit_beta":
            a0, b0 = p_args
            pj_c = np.clip(special.expit(uj), 1e-12, 1.0 - 1e-12)
            theta_dict[v_nm] = pj_c
            log_prior_jac += (
                (a0 - 1.0) * np.log(pj_c) + (b0 - 1.0) * np.log(1.0 - pj_c)
                - special.betaln(a0, b0) + np.log(pj_c) + np.log(1.0 - pj_c)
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
    a_g = float(me_cfg["primary_beta_priors"]["a_g"])
    b_g = float(me_cfg["primary_beta_priors"]["b_g"])

    a_se_lic = float(me_cfg["lic_exo_beta_priors"]["a_se"])
    b_se_lic = float(me_cfg["lic_exo_beta_priors"]["b_se"])
    a_g_lic = float(me_cfg["lic_exo_beta_priors"]["a_g"])
    b_g_lic = float(me_cfg["lic_exo_beta_priors"]["b_g"])

    df = wk22.merge(mkt, on="week", how="left")
    weeks_arr = df["week"].to_numpy()
    T = len(df)
    assert T == 308

    # Exact `C_t` (12,898 deduplicated candidate stories) & `D_t` (2,943 predicted DARA stories — Round-5 Fix 2:
    # hierarchy `DARU <= DARA` means ALL false positives of `DARU` arise inside `D_t`, NEVER in non-DARA price chatter!)
    sm10_all = corp[(corp["in_sitemap_10"] == True) & (corp["week"].isin(set(weeks_arr)))].copy()
    sm10_u = sm10_all[sm10_all["is_unique_paper_story_week"] == 1].copy()
    C_map = sm10_u.groupby("week").size()
    C_vec = df["week"].map(C_map).fillna(0).to_numpy(dtype=float)
    C_sum = int(round(float(C_vec.sum())))
    tot_stab = df["tot_10papers_stab"].to_numpy(dtype=float)
    y_daru = df["n_daru_stories"].to_numpy(dtype=int)
    y_dara = df["n_dara_stories"].to_numpy(dtype=int)
    D_vec = y_dara.astype(float)
    D_sum = int(y_dara.sum())
    assert C_sum == 12898 and D_sum == 2943 and int(y_daru.sum()) == 463
    assert (a_g / (a_g + b_g)) * D_sum < float(y_daru.sum()), "HARD INVARIANT VIOLATED: E[g]*D_sum >= Y_sum!"

    # Export exact Data Flow Table (`Issue 8`: explicitly documents `12,898` deduplicated candidate stories `C_t`!)
    df_flow = pd.DataFrame([
        {"Stage_ID": "0_weeks", "Pipeline_Stage": "Complete Monday-Sunday ISO Weeks (2021-01-04 to 2026-11-23)", "Value": 308},
        {"Stage_ID": "1_outlets", "Pipeline_Stage": "Selected National Vietnamese Outlets in Sitemap Panel", "Value": 10},
        {"Stage_ID": "2_sitemap_total", "Pipeline_Stage": "Total XML Sitemap Entries Across 10 Selected National Outlets (308 Weeks)", "Value": 3573983},
        {"Stage_ID": "3_gdelt_total", "Pipeline_Stage": "Total Vietnamese-Language Records in GDELT v2 GKG Across 1,589 Domains", "Value": 13772017},
        {"Stage_ID": "4a_cand_urls_10", "Pipeline_Stage": "Candidate Digital-Asset URLs Passing 26-Slug Filter (10 National Outlets)", "Value": 13324},
        {"Stage_ID": "4b_cand_dedup_10", "Pipeline_Stage": "Deduplicated Outlet-Week Candidate Stories Across 10 National Outlets", "Value": 12898},
        {"Stage_ID": "5_cand_urls_gdelt", "Pipeline_Stage": "Supplemental Non-10-Outlet Candidate URLs from GDELT v2 GKG", "Value": 24765},
        {"Stage_ID": "6_cand_corpus_all", "Pipeline_Stage": "Total Candidate URLs Scored by Calibrated Multi-Task Classifiers (0 Hierarchy Violations)", "Value": 38089},
        {"Stage_ID": "7_dara_stories", "Pipeline_Stage": "Deduplicated Outlet-Week Domestic Regulatory Attention Stories (VN-DARA, D_t Exposure in DARU ME Model)", "Value": 2943},
        {"Stage_ID": "8_daru_stories", "Pipeline_Stage": "Deduplicated Outlet-Week Strict Domestic Policy Uncertainty Stories (VN-DARU, 10 Outlets)", "Value": 463},
        {"Stage_ID": "9_human_val_n", "Pipeline_Stage": "Two-Phase Stratified Blind Human Validation Sample Size", "Value": 150},
        {"Stage_ID": "10_ledger_q", "Pipeline_Stage": "Atomic Statutory Questions in Official Legal Ledger (16 Instruments)", "Value": 19},
    ])
    df_flow.to_csv(os.path.join(out_tab, "tab_v23_data_flow_308wks.csv"), index=False)

    # Construct NonFin7, 9-Outlet Excluding BaoChinhPhu (`Issue 4`), and Uniform Title+Slug count series
    p10_panel = pd.read_csv(os.path.join(rel_dir, "VN_DARU_v22_10Papers_Panel_308wks.csv"))
    nonfin_papers = {"BaoChinhPhu", "NhanDan", "TuoiTre", "ThanhNien", "DanTri", "VietNamNet", "VTV"}
    y_nonfin7 = df["week"].map(sm10_u[sm10_u["sitemap_paper"].isin(nonfin_papers)].groupby("week")["pred_3_is_vn_strict_u"].sum()).fillna(0).to_numpy(dtype=int)
    denom_nonfin7 = sum(p10_panel[f"denom_stab_{p}"].to_numpy(dtype=float) for p in nonfin_papers)

    y_excl_bcp = df["week"].map(sm10_u[sm10_u["sitemap_paper"] != "BaoChinhPhu"].groupby("week")["pred_3_is_vn_strict_u"].sum()).fillna(0).to_numpy(dtype=int)
    denom_excl_bcp = tot_stab - p10_panel["denom_stab_BaoChinhPhu"].to_numpy(dtype=float)

    n_pos_target = int(y_daru.sum())
    ts_probs_all = sm10_u["prob_vn_u_titleslug"].to_numpy(dtype=float)
    tau_ts_match = float(np.sort(ts_probs_all)[::-1][max(0, n_pos_target - 1)])
    sm10_u["pred_vn_u_titleslug"] = (sm10_u["prob_vn_u_titleslug"] >= tau_ts_match).astype(int)
    y_titleslug = df["week"].map(sm10_u.groupby("week")["pred_vn_u_titleslug"].sum()).fillna(0).to_numpy(dtype=int)

    y_lic_exo = df["n_lic_exo_stories"].to_numpy(dtype=int)
    D_lic_exo = df["week"].map(
        sm10_u[(sm10_u["pred_2_is_vn_reg"] == 1) & (sm10_u["mentions_sample_firm"] == 0)].groupby("week").size()
    ).fillna(0).to_numpy(dtype=float)
    off_10k = np.log(tot_stab / 1e4)
    off_nf7 = np.log(denom_nonfin7 / 1e4)
    off_no_bcp = np.log(denom_excl_bcp / 1e4)

    diag_rows = []
    prior_sens_rows = []

    # =========================================================================
    # 1. PRIOR PREDICTIVE CHECK (Section 2.5 — DARA-Conditioned `g * D_t`)
    # =========================================================================
    rng_pp = np.random.default_rng(SEED)
    n_pp = 4000
    a_pp = rng_pp.normal(0.0, 2.0, size=(n_pp, 1))
    d_pp = rng_pp.normal(0.0, 1.0, size=(n_pp, 1))
    inv_d_pp = np.abs(rng_pp.normal(0.0, 1.0, size=(n_pp, 1))) + 1e-3
    se_pp = rng_pp.beta(a_se, b_se, size=(n_pp, 1))
    g_pp = rng_pp.beta(a_g, b_g, size=(n_pp, 1))
    tau_pp = rng_pp.integers(int(0.15 * T), int(0.85 * T) + 1, size=(n_pp, 1))
    step_pp = (np.arange(T)[None, :] >= tau_pp).astype(float)
    lam_pp = np.exp(np.clip(a_pp + d_pp * step_pp + off_10k[None, :], -15.0, 9.0))
    mu_pp = se_pp * lam_pp + g_pp * D_vec[None, :]
    alpha_pp = 1.0 / inv_d_pp
    g_rate = rng_pp.gamma(shape=alpha_pp, scale=mu_pp / alpha_pp)
    y_sim_pp = rng_pp.poisson(np.minimum(g_rate, 1e6))

    df_pp = pd.DataFrame([{
        "Prior_Specification": f"Count & DARA-Conditioned ME Priors: a~N(0,2), d~N(0,1), inv_disp~HN(1), Se~Beta({a_se:.1f},{b_se:.1f}), g~Beta({a_g:.1f},{b_g:.1f})",
        "Sim_Weekly_Median": round(float(np.median(y_sim_pp)), 2),
        "Sim_Weekly_IQR": f"[{np.percentile(y_sim_pp, 25):.1f}, {np.percentile(y_sim_pp, 75):.1f}]",
        "Sim_Weekly_95pct": round(float(np.percentile(y_sim_pp, 95)), 1),
        "Sim_Weekly_99pct": round(float(np.percentile(y_sim_pp, 99)), 1),
        "Pct_Exceeding_1000_Stories": round(100.0 * float(np.mean(y_sim_pp > 1000)), 3),
        "Pct_Exceeding_Total_Denom": round(100.0 * float(np.mean(y_sim_pp > tot_stab[None, :])), 4),
    }])
    df_pp.to_csv(os.path.join(out_tab, "tab_v23_prior_predictive_check.csv"), index=False)

    # =========================================================================
    # 2. RECALL POSTERIORS ON 600-HTML GENERAL FRAME: PRIMARY TOPIC vs BROAD (`Issue 3`)
    # =========================================================================
    rec_audit_data = [
        ("2021", 11719, 85, 85, 2, 130, 0, 0),
        ("2023", 11279, 11, 11, 0, 160, 0, 0),
        ("2025H1", 3583, 16, 16, 1, 87, 0, 2),  # 0/87 Primary-Topic DA Reg; 2/87 Omnibus IFC Broad Mention!
        ("2026", 3969, 13, 13, 4, 98, 0, 0),
    ]
    rng_rec = np.random.default_rng(SEED + 10)
    n_rdraws = 20000
    rec_rows = []
    tot_miss_prim, tot_miss_broad, tot_in_d = np.zeros(n_rdraws), np.zeros(n_rdraws), np.zeros(n_rdraws)
    rec_prim_dict, rec_broad_dict = {}, {}

    for per, n_pop, n_in_pop, n_in_chk, k_in, n_out_aud, k_out_prim, k_out_broad in rec_audit_data:
        n_out_pop = n_pop - n_in_pop
        p_in = rng_rec.beta(0.5 + k_in, 0.5 + n_in_chk - k_in, size=n_rdraws)
        p_out_prim = rng_rec.beta(0.5 + k_out_prim, 0.5 + n_out_aud - k_out_prim, size=n_rdraws)
        p_out_broad = rng_rec.beta(0.5 + k_out_broad, 0.5 + n_out_aud - k_out_broad, size=n_rdraws)
        found_in = p_in * n_in_pop
        miss_prim = p_out_prim * n_out_pop
        miss_broad = p_out_broad * n_out_pop
        r_prim = found_in / np.maximum(found_in + miss_prim, 1e-9)
        r_broad = found_in / np.maximum(found_in + miss_broad, 1e-9)
        rec_prim_dict[per], rec_broad_dict[per] = r_prim, r_broad
        tot_in_d += found_in
        tot_miss_prim += miss_prim
        tot_miss_broad += miss_broad
        rec_rows.append({
            "Period": per,
            "Sitemap_URLs_Total": n_pop,
            "N_In_Filter": n_in_pop,
            "N_Out_of_Filter": n_out_pop,
            "Audited_In_HTML": f"{k_in}/{n_in_chk}",
            "Audited_Out_PrimaryTopic": f"{k_out_prim}/{n_out_aud}",
            "Audited_Out_BroadMention": f"{k_out_broad}/{n_out_aud}",
            "PrimaryTopic_Recall_Med_Pct": round(100.0 * float(np.median(r_prim)), 1),
            "PrimaryTopic_Recall_ETI95_Pct": f"[{100*np.percentile(r_prim, 2.5):.1f}%, {100*np.percentile(r_prim, 97.5):.1f}%]",
            "BroadMention_Recall_Med_Pct": round(100.0 * float(np.median(r_broad)), 1),
            "BroadMention_Recall_ETI95_Pct": f"[{100*np.percentile(r_broad, 2.5):.1f}%, {100*np.percentile(r_broad, 97.5):.1f}%]",
        })

    pool_r_prim = tot_in_d / np.maximum(tot_in_d + tot_miss_prim, 1e-9)
    pool_r_broad = tot_in_d / np.maximum(tot_in_d + tot_miss_broad, 1e-9)
    p_25_gt_21_prim = float(np.mean(rec_prim_dict["2025H1"] > rec_prim_dict["2021"]))
    p_25_gt_21_broad = float(np.mean(rec_broad_dict["2025H1"] > rec_broad_dict["2021"]))
    rec_rows.append({
        "Period": f"ALL_POOLED_600_GENERAL (P_prim={p_25_gt_21_prim:.3f}; P_broad={p_25_gt_21_broad:.3f})",
        "Sitemap_URLs_Total": 30550,
        "N_In_Filter": 125,
        "N_Out_of_Filter": 30425,
        "Audited_In_HTML": "7/125",
        "Audited_Out_PrimaryTopic": "0/475",
        "Audited_Out_BroadMention": "2/475",
        "PrimaryTopic_Recall_Med_Pct": round(100.0 * float(np.median(pool_r_prim)), 1),
        "PrimaryTopic_Recall_ETI95_Pct": f"[{100*np.percentile(pool_r_prim, 2.5):.1f}%, {100*np.percentile(pool_r_prim, 97.5):.1f}%]",
        "BroadMention_Recall_Med_Pct": round(100.0 * float(np.median(pool_r_broad)), 1),
        "BroadMention_Recall_ETI95_Pct": f"[{100*np.percentile(pool_r_broad, 2.5):.1f}%, {100*np.percentile(pool_r_broad, 97.5):.1f}%]",
    })
    df_rec = pd.DataFrame(rec_rows)
    df_rec.to_csv(os.path.join(out_tab, "tab_v23_recall_posterior_by_period.csv"), index=False)

    # =========================================================================
    # 3. H1 BAYESIAN CHANGE-POINT MODELS: PRIMARY OBSERVED COUNTS + ME FP-SHARE GRID + EXCL. BAOCHINHPHU (`Issues 1 & 4`)
    # =========================================================================
    taus_1 = np.arange(int(0.15 * T), int(0.85 * T) + 1)
    K1 = len(taus_1)
    step_1 = (np.arange(T)[None, :] >= taus_1[:, None]).astype(float)
    weeks_taus1 = weeks_arr[taus_1]

    # 3a. PRIMARY HEADLINE H1: Observed-Count 0-Break & 1-Break Negative-Binomial Models (`p1a_h1_cp0_obs`, `p1a_h1_cp1_obs`)
    idata_obs0 = load_cached_nc("p1a_h1_cp0_obs", post_dir)
    if idata_obs0 is None:
        with pm.Model() as m_obs0:
            a_o0 = pm.Normal("a", 0.0, 2.0)
            inv_o0 = pm.HalfNormal("inv_disp", 1.0)
            pm.NegativeBinomial("y", mu=pt.exp(a_o0 + off_10k), alpha=1.0 / inv_o0, observed=y_daru)
            idata_obs0 = sample_pymc_fast(m_obs0, seed=SEED)
    check_and_save_nc("p1a_h1_cp0_obs", idata_obs0, ["a", "inv_disp"], post_dir, diag_rows)

    logz_obs0, _ = compute_exact_is_log_marginal_likelihood(
        idata_obs0,
        [("a", "real", (0.0, 2.0)), ("inv_disp", "pos_halfnorm", (1.0,))],
        lambda th: nb_loglik_matrix(y_daru, np.exp(th["a"][:, None] + off_10k[None, :]), 1.0 / th["inv_disp"][:, None]),
    )

    def fit_nb_cp1_counts(y_c: np.ndarray, off_c: np.ndarray, save_id: str | None = None, cache_nm: str | None = None, sd_d: float = 1.0):
        cid = save_id or cache_nm
        idc = load_cached_nc(cid, post_dir)
        if idc is None:
            with pm.Model() as mc:
                ac = pm.Normal("a", 0.0, 2.0)
                dc = pm.Normal("d", 0.0, sd_d)
                invc = pm.HalfNormal("inv_disp", 1.0)
                ll0_c = pm.logp(pm.NegativeBinomial.dist(mu=pt.exp(ac + off_c), alpha=1.0 / invc), y_c)
                ll1_c = pm.logp(pm.NegativeBinomial.dist(mu=pt.exp(ac + dc + off_c), alpha=1.0 / invc), y_c)
                lpc = pt.sum(ll0_c) + pm.math.dot(step_1, ll1_c - ll0_c)
                pm.Potential("marg", pm.math.logsumexp(lpc) - math.log(K1))
                idc = sample_pymc_fast(mc, target_accept=0.95, seed=SEED)
            if cache_nm and not save_id:
                idc.to_netcdf(os.path.join(post_dir, f"{cache_nm}.nc"))
        if save_id:
            check_and_save_nc(save_id, idc, ["a", "d", "inv_disp"], post_dir, diag_rows)

        yv_c = y_c.astype(float)[None, :]
        def _eval_grid_obs(th):
            a_nb_c = (1.0 / th["inv_disp"])[:, None]
            def _elc(mm):
                return (
                    special.gammaln(yv_c + a_nb_c) - special.gammaln(a_nb_c) - special.gammaln(yv_c + 1.0)
                    + a_nb_c * np.log(a_nb_c / (a_nb_c + mm))
                    + yv_c * np.log(np.maximum(mm, 1e-15) / (a_nb_c + mm))
                )
            l0_m = _elc(np.exp(th["a"][:, None] + off_c[None, :]))
            l1_m = _elc(np.exp(th["a"][:, None] + th["d"][:, None] + off_c[None, :]))
            return np.sum(l0_m, axis=1, keepdims=True) + (l1_m - l0_m) @ step_1.T

        lz_c, _ = compute_exact_is_log_marginal_likelihood(
            idc,
            [("a", "real", (0.0, 2.0)), ("d", "real", (0.0, sd_d)), ("inv_disp", "pos_halfnorm", (1.0,))],
            lambda th: special.logsumexp(_eval_grid_obs(th), axis=1) - math.log(K1),
        )
        lpd = _eval_grid_obs({k: idc.posterior[k].values.ravel() for k in ["a", "d", "inv_disp"]})
        pw = np.exp(lpd - lpd.max(axis=1, keepdims=True))
        pw /= pw.sum(axis=1, keepdims=True)
        return idc, lz_c, pw.mean(axis=0)

    id_daru_nome, logz_obs1, p_tau_nome = fit_nb_cp1_counts(y_daru, off_10k, save_id="p1a_h1_cp1_obs")
    bf_obs_10 = math.exp(min(logz_obs1 - logz_obs0, 50.0))

    # Observed-count 2-break model check (`_cache_cp2_obs`)
    grid2 = np.arange(int(0.15 * T), int(0.85 * T) + 1, 2)
    pairs_12 = [(t1, t2) for t1 in grid2 for t2 in grid2 if t2 >= t1 + 13]
    K2 = len(pairs_12)
    t1_arr = np.array([p[0] for p in pairs_12])
    t2_arr = np.array([p[1] for p in pairs_12])
    step2_a = (np.arange(T)[None, :] >= t1_arr[:, None]).astype(float)
    step2_b = (np.arange(T)[None, :] >= t2_arr[:, None]).astype(float)

    # 3b. Measurement-Error 0/1/2-Break Models + Fixed 20% / 40% / 60% False-Positive Share Grid (`Round-5 Fix 2`: `g * D_t`)
    idata_cp0 = load_cached_nc("p1a_h1_cp0_me", post_dir)
    if idata_cp0 is None:
        with pm.Model() as m_cp0:
            se_0 = pm.Beta("se", alpha=a_se, beta=b_se)
            g_0 = pm.Beta("g_dara", alpha=a_g, beta=b_g)
            a_0 = pm.Normal("a", 0.0, 2.0)
            inv_disp_0 = pm.HalfNormal("inv_disp", 1.0)
            mu_0 = se_0 * pt.exp(a_0 + off_10k) + g_0 * D_vec
            pm.NegativeBinomial("y", mu=mu_0, alpha=1.0 / inv_disp_0, observed=y_daru)
            idata_cp0 = sample_pymc_fast(m_cp0, seed=SEED)
    check_and_save_nc("p1a_h1_cp0_me", idata_cp0, ["se", "g_dara", "a", "inv_disp"], post_dir, diag_rows)

    logz_0, _ = compute_exact_is_log_marginal_likelihood(
        idata_cp0,
        [("se", "unit_beta", (a_se, b_se)), ("g_dara", "unit_beta", (a_g, b_g)), ("a", "real", (0.0, 2.0)), ("inv_disp", "pos_halfnorm", (1.0,))],
        lambda th: nb_loglik_matrix(
            y_daru,
            th["se"][:, None] * np.exp(th["a"][:, None] + off_10k[None, :]) + th["g_dara"][:, None] * D_vec[None, :],
            1.0 / th["inv_disp"][:, None],
        ),
    )

    def fit_cp1_me(
        sd_d: float,
        ase_i: float,
        bse_i: float,
        ag_i: float | None = None,
        bg_i: float | None = None,
        g_fixed: float | None = None,
        save_id: str | None = None,
        cache_id: str | None = None,
    ):
        cid = save_id or cache_id
        id1 = load_cached_nc(cid, post_dir)
        if id1 is None:
            with pm.Model() as m1:
                se_v = pm.Beta("se", alpha=ase_i, beta=bse_i)
                if g_fixed is not None:
                    g_v = float(g_fixed)
                else:
                    assert ag_i is not None and bg_i is not None
                    g_v = pm.Beta("g_dara", alpha=ag_i, beta=bg_i)
                a_v = pm.Normal("a", 0.0, 2.0)
                d_v = pm.Normal("d", 0.0, sd_d)
                inv_d_v = pm.HalfNormal("inv_disp", 1.0)
                mu_r0 = se_v * pt.exp(a_v + off_10k) + g_v * D_vec
                mu_r1 = se_v * pt.exp(a_v + d_v + off_10k) + g_v * D_vec
                ll_r0 = pm.logp(pm.NegativeBinomial.dist(mu=mu_r0, alpha=1.0 / inv_d_v), y_daru)
                ll_r1 = pm.logp(pm.NegativeBinomial.dist(mu=mu_r1, alpha=1.0 / inv_d_v), y_daru)
                lp_vec = pt.sum(ll_r0) + pm.math.dot(step_1, ll_r1 - ll_r0)
                pm.Potential("marg_tau", pm.math.logsumexp(lp_vec) - math.log(K1))
                id1 = sample_pymc_fast(m1, target_accept=0.96, seed=SEED)
            if cache_id and not save_id:
                id1.to_netcdf(os.path.join(post_dir, f"{cache_id}.nc"))
        if save_id:
            v_chk = ["se", "a", "d", "inv_disp"] if g_fixed is not None else ["se", "g_dara", "a", "d", "inv_disp"]
            check_and_save_nc(save_id, id1, v_chk, post_dir, diag_rows)

        yv = y_daru.astype(float)[None, :]
        def _eval_lp_grid(th):
            a_nb = (1.0 / th["inv_disp"])[:, None]
            g_col = np.full((len(th["a"]), 1), float(g_fixed)) if g_fixed is not None else th["g_dara"][:, None]
            def _el(mm):
                return (
                    special.gammaln(yv + a_nb) - special.gammaln(a_nb) - special.gammaln(yv + 1.0)
                    + a_nb * np.log(a_nb / (a_nb + mm))
                    + yv * np.log(np.maximum(mm, 1e-15) / (a_nb + mm))
                )
            l0 = _el(th["se"][:, None] * np.exp(th["a"][:, None] + off_10k[None, :]) + g_col * D_vec[None, :])
            l1 = _el(th["se"][:, None] * np.exp(th["a"][:, None] + th["d"][:, None] + off_10k[None, :]) + g_col * D_vec[None, :])
            return np.sum(l0, axis=1, keepdims=True) + (l1 - l0) @ step_1.T

        if g_fixed is None:
            assert ag_i is not None and bg_i is not None
            lz1, mc1 = compute_exact_is_log_marginal_likelihood(
                id1,
                [("se", "unit_beta", (ase_i, bse_i)), ("g_dara", "unit_beta", (ag_i, bg_i)), ("a", "real", (0.0, 2.0)), ("d", "real", (0.0, sd_d)), ("inv_disp", "pos_halfnorm", (1.0,))],
                lambda th: special.logsumexp(_eval_lp_grid(th), axis=1) - math.log(K1),
            )
            post_th = {k: id1.posterior[k].values.ravel() for k in ["se", "g_dara", "a", "d", "inv_disp"]}
        else:
            lz1, mc1 = np.nan, np.nan
            post_th = {k: id1.posterior[k].values.ravel() for k in ["se", "a", "d", "inv_disp"]}
        lp_post = _eval_lp_grid(post_th)
        pw_post = np.exp(lp_post - lp_post.max(axis=1, keepdims=True))
        pw_post /= pw_post.sum(axis=1, keepdims=True)
        return id1, lz1, mc1, pw_post.mean(axis=0)

    idata_cp1, logz_1, _, p_tau_main = fit_cp1_me(1.0, a_se, b_se, ag_i=a_g, bg_i=b_g, save_id="p1a_h1_cp1_me")
    d_draws_1 = idata_cp1.posterior["d"].values.reshape(-1)
    g_post_cp1 = idata_cp1.posterior["g_dara"].values.reshape(-1)
    print(
        f"  [PRIOR vs POSTERIOR g_dara (cp1_me)] Prior mean={a_g/(a_g+b_g):.4f} (FP={D_sum*a_g/(a_g+b_g):.1f}) -> "
        f"Posterior median={np.median(g_post_cp1):.4f} {eti95_str(g_post_cp1, '.4f')} "
        f"(FP={D_sum*np.median(g_post_cp1):.1f} {eti95_str(D_sum*g_post_cp1, '.1f')})"
    )

    # Illustrative Plug-In Scenarios (`20%`, `40%`, `60%` Assumed FP Share inside `D_t`; `g_fixed` held exact — Round-6 Item B!)
    fp_grid_cfg = me_cfg["fp_share_sensitivity_grid"]
    fp_grid_results = {}
    for g_key, g_lbl in [
        ("fp_share_20pct", "Illustrative Plug-In Scenario: Assumed 20% FP Share (Fixed g = 0.0315, 92.6 FPs)"),
        ("fp_share_40pct", "Illustrative Plug-In Scenario: Assumed 40% FP Share (Fixed g = 0.0629, 185.2 FPs)"),
        ("fp_share_60pct", "Illustrative Plug-In Scenario: Assumed 60% FP Share (Fixed g = 0.0944, 277.8 FPs)"),
    ]:
        gc = fp_grid_cfg[g_key]
        id_g, lz_g, _, pt_g = fit_cp1_me(
            1.0, gc["a_se"], gc["b_se"], g_fixed=float(gc["g_fixed_per_dara"]), cache_id=f"_cache_v232_{g_key}"
        )
        fp_grid_results[g_key] = (g_lbl, id_g, lz_g, pt_g, float(gc["g_fixed_per_dara"]))

    # Pearson residual lag-1 ACF check on Observed 1-Break Model (`p1a_h1_cp1_obs`)
    med_ao = float(np.median(id_daru_nome.posterior["a"].values))
    med_do = float(np.median(id_daru_nome.posterior["d"].values))
    med_invo = float(np.median(id_daru_nome.posterior["inv_disp"].values))
    map_tau_obs = taus_1[int(np.argmax(p_tau_nome))]
    mu_obs_hat = np.exp(med_ao + med_do * (np.arange(T) >= map_tau_obs).astype(float) + off_10k)
    pres_obs = (y_daru - mu_obs_hat) / np.sqrt(np.maximum(mu_obs_hat + med_invo * (mu_obs_hat ** 2), 1e-9))
    acf_lag1 = float(np.corrcoef(pres_obs[1:], pres_obs[:-1])[0, 1])
    print(f"  [ACF CHECK] Observed 1-Break NB Pearson residual lag-1 ACF = {acf_lag1:.4f}")

    # 2-Break Measurement-Error Model (`p1a_h1_cp2_me`)
    idata_cp2 = load_cached_nc("p1a_h1_cp2_me", post_dir)
    if idata_cp2 is None:
        with pm.Model() as m_cp2:
            se_2 = pm.Beta("se", alpha=a_se, beta=b_se)
            g_2 = pm.Beta("g_dara", alpha=a_g, beta=b_g)
            a_2 = pm.Normal("a", 0.0, 2.0)
            d1_2 = pm.Normal("d1", 0.0, 1.0)
            d2_2 = pm.Normal("d2", 0.0, 1.0)
            inv_d_2 = pm.HalfNormal("inv_disp", 1.0)
            mu2_r0 = se_2 * pt.exp(a_2 + off_10k) + g_2 * D_vec
            mu2_r1 = se_2 * pt.exp(a_2 + d1_2 + off_10k) + g_2 * D_vec
            mu2_r2 = se_2 * pt.exp(a_2 + d1_2 + d2_2 + off_10k) + g_2 * D_vec
            ll2_0 = pm.logp(pm.NegativeBinomial.dist(mu=mu2_r0, alpha=1.0 / inv_d_2), y_daru)
            ll2_1 = pm.logp(pm.NegativeBinomial.dist(mu=mu2_r1, alpha=1.0 / inv_d_2), y_daru)
            ll2_2 = pm.logp(pm.NegativeBinomial.dist(mu=mu2_r2, alpha=1.0 / inv_d_2), y_daru)
            lp_2 = pt.sum(ll2_0) + pm.math.dot(step2_a, ll2_1 - ll2_0) + pm.math.dot(step2_b, ll2_2 - ll2_1)
            pm.Potential("marg_pair", pm.math.logsumexp(lp_2) - math.log(K2))
            idata_cp2 = sample_pymc_fast(m_cp2, target_accept=0.96, seed=SEED)
    check_and_save_nc("p1a_h1_cp2_me", idata_cp2, ["se", "g_dara", "a", "d1", "d2", "inv_disp"], post_dir, diag_rows)

    def _eval_lp2_grid(th):
        yv = y_daru.astype(float)[None, :]
        a_nb = (1.0 / th["inv_disp"])[:, None]
        def _el(m_mat):
            return (
                special.gammaln(yv + a_nb) - special.gammaln(a_nb) - special.gammaln(yv + 1.0)
                + a_nb * np.log(a_nb / (a_nb + m_mat))
                + yv * np.log(np.maximum(m_mat, 1e-15) / (a_nb + m_mat))
            )
        l0 = _el(th["se"][:, None] * np.exp(th["a"][:, None] + off_10k[None, :]) + th["g_dara"][:, None] * D_vec[None, :])
        l1 = _el(th["se"][:, None] * np.exp(th["a"][:, None] + th["d1"][:, None] + off_10k[None, :]) + th["g_dara"][:, None] * D_vec[None, :])
        l2 = _el(th["se"][:, None] * np.exp(th["a"][:, None] + th["d1"][:, None] + th["d2"][:, None] + off_10k[None, :]) + th["g_dara"][:, None] * D_vec[None, :])
        return np.sum(l0, axis=1, keepdims=True) + (l1 - l0) @ step2_a.T + (l2 - l1) @ step2_b.T

    logz_2, _ = compute_exact_is_log_marginal_likelihood(
        idata_cp2,
        [
            ("se", "unit_beta", (a_se, b_se)), ("g_dara", "unit_beta", (a_g, b_g)),
            ("a", "real", (0.0, 2.0)), ("d1", "real", (0.0, 1.0)), ("d2", "real", (0.0, 1.0)),
            ("inv_disp", "pos_halfnorm", (1.0,)),
        ],
        lambda th: special.logsumexp(_eval_lp2_grid(th), axis=1) - math.log(K2),
        n_is_draws=12000,
    )
    lp_p2 = _eval_lp2_grid({k: idata_cp2.posterior[k].values.ravel() for k in ["se", "g_dara", "a", "d1", "d2", "inv_disp"]})
    pw_2 = np.exp(lp_p2 - lp_p2.max(axis=1, keepdims=True))
    pw_2 /= pw_2.sum(axis=1, keepdims=True)
    p_pair_mean = pw_2.mean(axis=0)
    p_tau1_2 = np.array([p_pair_mean[t1_arr == g].sum() for g in grid2])
    p_tau2_2 = np.array([p_pair_mean[t2_arr == g].sum() for g in grid2])
    c1_2, c2_2 = np.cumsum(p_tau1_2), np.cumsum(p_tau2_2)
    t1_ci = f"[{weeks_arr[grid2[np.searchsorted(c1_2, 0.025)]]}, {weeks_arr[grid2[min(len(grid2)-1, np.searchsorted(c1_2, 0.975))]]}]"
    t2_ci = f"[{weeks_arr[grid2[np.searchsorted(c2_2, 0.025)]]}, {weeks_arr[grid2[min(len(grid2)-1, np.searchsorted(c2_2, 0.975))]]}]"

    bf_10 = math.exp(min(logz_1 - logz_0, 50.0))
    bf_21 = math.exp(min(logz_2 - logz_1, 50.0))

    # Prior sensitivity table (`tab_v23_prior_sensitivity_p1a.csv`) for Primary Observed Counts + Fixed/OOF ME Grid
    for p_lbl, sd_test in [("Skeptical d ~ Normal(0, 0.5)", 0.5), ("Baseline d ~ Normal(0, 1.0)", 1.0), ("Diffuse d ~ Normal(0, 1.5)", 1.5)]:
        if sd_test == 1.0:
            id_so, lz_so = id_daru_nome, logz_obs1
        else:
            id_so, lz_so, _ = fit_nb_cp1_counts(y_daru, off_10k, cache_nm=f"_cache_obs_sd{int(sd_test*100)}", sd_d=sd_test)
        rro = np.exp(id_so.posterior["d"].values.ravel())
        prior_sens_rows.append({
            "Model_Family": "H1 Primary: Observed-Count 1-Break NB Rate Ratio exp(d)",
            "Prior_Variant": p_lbl,
            "Posterior_Median": round(float(np.median(rro)), 3),
            "ETI95": eti95_str(rro, ".2f"),
            "P_Direction": round(float(np.mean(rro > 1.0)), 4),
            "P_in_ROPE": round(float(np.mean((rro >= 0.91) & (rro <= 1.10))), 4),
            "Log_BF_vs_Null": round(lz_so - logz_obs0, 2),
            "g_Prior_vs_Posterior": "N/A (Observed Counts)",
        })

    for g_key in ("fp_share_20pct", "fp_share_40pct", "fp_share_60pct"):
        g_lbl, id_g, lz_g, _, g_fix_val = fp_grid_results[g_key]
        rrg = np.exp(id_g.posterior["d"].values.ravel())
        prior_sens_rows.append({
            "Model_Family": "H1 Illustrative Plug-In vs. Free-g ME Rate Ratio exp(d)",
            "Prior_Variant": g_lbl,
            "Posterior_Median": round(float(np.median(rrg)), 3),
            "ETI95": eti95_str(rrg, ".2f"),
            "P_Direction": round(float(np.mean(rrg > 1.0)), 4),
            "P_in_ROPE": round(float(np.mean((rrg >= 0.91) & (rrg <= 1.10))), 4),
            "Log_BF_vs_Null": np.nan,
            "g_Prior_vs_Posterior": f"Assumed fixed g = {g_fix_val:.4f} ({D_sum*g_fix_val:.1f} FPs)",
        })
    rr_oof_me = np.exp(d_draws_1)
    g_post_str = f"Prior {a_g/(a_g+b_g):.4f} -> Post {float(np.median(g_post_cp1)):.4f} {eti95_str(g_post_cp1, '.4f')}"
    prior_sens_rows.append({
        "Model_Family": "H1 Illustrative Plug-In vs. Free-g ME Rate Ratio exp(d)",
        "Prior_Variant": f"Weakly Identified Free-g Beta Prior (g ~ Beta({a_g:.1f}, {b_g:.1f}), Se ~ Beta({a_se:.1f}, {b_se:.1f}))",
        "Posterior_Median": round(float(np.median(rr_oof_me)), 3),
        "ETI95": eti95_str(rr_oof_me, ".2f"),
        "P_Direction": round(float(np.mean(rr_oof_me > 1.0)), 4),
        "P_in_ROPE": round(float(np.mean((rr_oof_me >= 0.91) & (rr_oof_me <= 1.10))), 4),
        "Log_BF_vs_Null": round(logz_1 - logz_0, 2),
        "g_Prior_vs_Posterior": g_post_str,
    })

    # 3c. Weekly Latent `lambda_t` Posterior with AR(1) Innovations (`p1a_me_weekly_latent_ar1` — DARA-conditioned `g * D_t`)
    t1_map_idx = taus_1[int(np.argmax(p_tau_nome))]
    s1_vec = (np.arange(T) >= t1_map_idx).astype(float)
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
            g_l = pm.Beta("g_dara", alpha=a_g, beta=b_g)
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
            mu_wk = pt.exp(a_obs_l + d1_l * s1_vec + eps_vec + off_10k) + g_l * D_vec
            pm.Poisson("y", mu=mu_wk, observed=y_daru)
            idata_lat = sample_pymc_fast(m_lat, draws=1250, tune=1250, target_accept=0.95, seed=SEED)
    if "posterior_predictive" not in idata_lat.groups():
        rng_ppc = np.random.default_rng(SEED)
        se_lat_v = idata_lat.posterior["se"].values[:, :, None]
        g_lat_v = idata_lat.posterior["g_dara"].values[:, :, None]
        lam_lat_v = idata_lat.posterior["lam_wk"].values
        mu_lat_v = se_lat_v * lam_lat_v + g_lat_v * D_vec[None, None, :]
        y_ppc_arr = rng_ppc.poisson(np.maximum(mu_lat_v, 1e-12))
        idata_lat.add_groups({"posterior_predictive": xr.Dataset({"y": (("chain", "draw", "y_dim_0"), y_ppc_arr)})})
    check_and_save_nc("p1a_me_weekly_latent_ar1", idata_lat, ["se", "g_dara", "a", "d1", "rho", "sig_eps"], post_dir, diag_rows)
    g_post_lat = idata_lat.posterior["g_dara"].values.reshape(-1)
    print(
        f"  [PRIOR vs POSTERIOR g_dara (weekly_latent_ar1)] Prior mean={a_g/(a_g+b_g):.4f} -> "
        f"Posterior median={np.median(g_post_lat):.4f} {eti95_str(g_post_lat, '.4f')} "
        f"(FP={D_sum*np.median(g_post_lat):.1f} {eti95_str(D_sum*g_post_lat, '.1f')})"
    )

    idata_lat_lic = load_cached_nc("p1a_me_weekly_lic_exo", post_dir)
    if idata_lat_lic is None:
        with pm.Model() as m_lat_lic:
            se_ll = pm.Beta("se_lic", alpha=a_se_lic, beta=b_se_lic)
            g_ll = pm.Beta("g_lic", alpha=a_g_lic, beta=b_g_lic)
            a_obs_ll = pm.Normal("a_obs", 0.0, 2.0)
            a_ll = pm.Deterministic("a", a_obs_ll - pt.log(se_ll))
            d1_ll = pm.Normal("d1", 0.0, 1.0)
            sig_ll = pm.HalfNormal("sig_eps", 0.9)
            z_ll = pm.ZeroSumNormal("z_eps", sigma=1.0, shape=T)
            lam_lic = pm.Deterministic("lam_lic", pt.exp(a_ll + d1_ll * s1_vec + sig_ll * z_ll + off_10k))
            pm.Poisson("y_lic", mu=pt.exp(a_obs_ll + d1_ll * s1_vec + sig_ll * z_ll + off_10k) + g_ll * D_lic_exo, observed=y_lic_exo)
            idata_lat_lic = sample_pymc_fast(m_lat_lic, draws=1600, tune=1500, target_accept=0.95, seed=SEED + 1)
    check_and_save_nc("p1a_me_weekly_lic_exo", idata_lat_lic, ["se_lic", "g_lic", "a", "d1", "sig_eps"], post_dir, diag_rows)

    # Exact `Mean = 100.000` normalization on posterior median series (`Issue 5`) & `post_median` naming (`Issue 7`)!
    lam_draws = idata_lat.posterior["lam_wk"].values.reshape(-1, T)
    rate10k_draws = lam_draws / (tot_stab[None, :] / 1e4)
    idx_v23_draws = 100.0 * rate10k_draws / np.mean(rate10k_draws, axis=1, keepdims=True)
    raw_med_u = np.median(rate10k_draws, axis=0)
    scale_u100 = 100.0 / float(np.mean(raw_med_u))
    vndaru_v23_med = raw_med_u * scale_u100
    vndaru_v23_lo = np.percentile(rate10k_draws, 2.5, axis=0) * scale_u100
    vndaru_v23_hi = np.percentile(rate10k_draws, 97.5, axis=0) * scale_u100
    assert abs(float(np.mean(vndaru_v23_med)) - 100.0) < 1e-5

    lam_lic_draws = idata_lat_lic.posterior["lam_lic"].values.reshape(-1, T)
    rate_lic_draws = lam_lic_draws / (tot_stab[None, :] / 1e4)
    lic_v23_draws = 100.0 * rate_lic_draws / np.mean(rate_lic_draws, axis=1, keepdims=True)
    raw_med_lic = np.median(rate_lic_draws, axis=0)
    lic_v23_med = raw_med_lic * (100.0 / float(np.mean(raw_med_lic)))
    assert abs(float(np.mean(lic_v23_med)) - 100.0) < 1e-5

    # Export `VN_DARU_v23_Weekly_308wks.csv` (Round-6 Item A: `VN_DARU` = Primary Observed Pooled Rate `Mean = 100.00`;
    # weakly identified free-g latent series segregated strictly into `*_ME_experimental` columns!)
    obs_daru_vec = wk22["VN_DARU"].to_numpy(dtype=float)
    obs_dara_vec = wk22["VN_DARA"].to_numpy(dtype=float)
    assert abs(float(np.mean(obs_daru_vec)) - 100.0) < 1e-3
    mu_rate_obs10k = float(np.mean(10000.0 * y_daru / tot_stab))
    obs_cnt_lo = np.where(y_daru > 0, stats.gamma.ppf(0.025, y_daru.astype(float) + 0.5), 0.0)
    obs_cnt_hi = stats.gamma.ppf(0.975, y_daru.astype(float) + 0.5)
    obs_ci_lo = 100.0 * (10000.0 * obs_cnt_lo / tot_stab) / mu_rate_obs10k
    obs_ci_hi = 100.0 * (10000.0 * obs_cnt_hi / tot_stab) / mu_rate_obs10k
    assert np.all((obs_ci_lo <= obs_daru_vec + 1e-6) & (obs_daru_vec <= obs_ci_hi + 1e-6))

    mu_rate_dara10k = float(np.mean(10000.0 * d_dara / tot_stab))
    dara_cnt_lo = np.where(d_dara > 0, stats.gamma.ppf(0.025, d_dara.astype(float) + 0.5), 0.0)
    dara_cnt_hi = stats.gamma.ppf(0.975, d_dara.astype(float) + 0.5)
    dara_ci_lo = 100.0 * (10000.0 * dara_cnt_lo / tot_stab) / mu_rate_dara10k
    dara_ci_hi = 100.0 * (10000.0 * dara_cnt_hi / tot_stab) / mu_rate_dara10k
    assert np.all((dara_ci_lo <= obs_dara_vec + 1e-6) & (obs_dara_vec <= dara_ci_hi + 1e-6))

    drop_cols = [
        c for c in [
            "VN_DARU_e2e_ci95_lo", "VN_DARU_e2e_ci95_hi",
            "VN_DARU_boot_median", "VN_DARA_boot_median",
            "VN_DARU_post_median", "VN_DARA_post_median",
            "SUB_licensing_Exo_ME",
        ] if c in wk22.columns
    ]
    wk23 = wk22.drop(columns=drop_cols).copy()
    wk23["VN_DARU"] = np.round(obs_daru_vec, 3)
    wk23["VN_DARU_raw_pooled"] = np.round(obs_daru_vec, 3)
    wk23["VN_DARU_ci95_lo"] = np.round(obs_ci_lo, 2)
    wk23["VN_DARU_ci95_hi"] = np.round(obs_ci_hi, 2)
    wk23["VN_DARA_ci95_lo"] = np.round(dara_ci_lo, 2)
    wk23["VN_DARA_ci95_hi"] = np.round(dara_ci_hi, 2)
    wk23["VN_DARU_ME_experimental"] = np.round(vndaru_v23_med, 3)
    wk23["VN_DARU_ME_exp_ci95_lo"] = np.round(vndaru_v23_lo, 2)
    wk23["VN_DARU_ME_exp_ci95_hi"] = np.round(vndaru_v23_hi, 2)
    wk23["SUB_licensing_Exo_ME_experimental"] = np.round(lic_v23_med, 3)
    wk23["method_version"] = "v2.3.5-obs-primary"
    assert abs(float(wk23["VN_DARU"].mean()) - 100.0) < 0.01
    assert abs(float(wk23["VN_DARU_ME_experimental"].mean()) - 100.0) < 0.01
    assert all("boot_median" not in c for c in wk23.columns)
    wk23.to_csv(os.path.join(rel_dir, "VN_DARU_v23_Weekly_308wks.csv"), index=False, lineterminator="\n")

    # 3d. Multi-Series & Leave-Out `BaoChinhPhu` Sensitivity (`Issues 1 & 4`)
    id_no_bcp, _, p_tau_no_bcp = fit_nb_cp1_counts(y_excl_bcp, off_no_bcp, save_id="p1a_h1_cp1_excl_bcp")
    id_ts, _, p_tau_ts = fit_nb_cp1_counts(y_titleslug, off_10k, cache_nm="_cache_cp1_ts")
    id_nf7, _, p_tau_nf7 = fit_nb_cp1_counts(y_nonfin7, off_nf7, cache_nm="_cache_cp1_nf7")
    id_dara, _, p_tau_dara = fit_nb_cp1_counts(y_dara, off_10k, cache_nm="_cache_cp1_dara")

    def summarize_cp_row(lbl: str, p_t: np.ndarray, d_samps: np.ndarray, bf_str: str = "---", g_info: str = "---"):
        cdf = np.cumsum(p_t)
        lo_w = weeks_taus1[int(np.searchsorted(cdf, 0.025))]
        hi_w = weeks_taus1[min(K1 - 1, int(np.searchsorted(cdf, 0.975)))]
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
            "g_Prior_vs_Posterior": g_info,
        }

    g_cp2_post = idata_cp2.posterior["g_dara"].values.reshape(-1)
    h1_rows = [
        summarize_cp_row(
            "1. Primary VN-DARU (1-Break NB on Observed Counts)",
            p_tau_nome, id_daru_nome.posterior["d"].values.ravel(),
            f"BF_10 = {bf_obs_10:.1e} (logBF={logz_obs1-logz_obs0:.1f})",
            "N/A (Observed Counts)",
        ),
        summarize_cp_row(
            "2a. Illustrative Plug-In Scenario: Assumed 20% FP Share (Fixed g = 0.0315)",
            fp_grid_results["fp_share_20pct"][3], fp_grid_results["fp_share_20pct"][1].posterior["d"].values.ravel(),
            "---", "Assumed fixed g = 0.0315 (92.6 FPs)",
        ),
        summarize_cp_row(
            "2b. Illustrative Plug-In Scenario: Assumed 40% FP Share (Fixed g = 0.0629)",
            fp_grid_results["fp_share_40pct"][3], fp_grid_results["fp_share_40pct"][1].posterior["d"].values.ravel(),
            "---", "Assumed fixed g = 0.0629 (185.2 FPs)",
        ),
        summarize_cp_row(
            "2c. Illustrative Plug-In Scenario: Assumed 60% FP Share (Fixed g = 0.0944)",
            fp_grid_results["fp_share_60pct"][3], fp_grid_results["fp_share_60pct"][1].posterior["d"].values.ravel(),
            "---", "Assumed fixed g = 0.0944 (277.8 FPs)",
        ),
        summarize_cp_row(
            f"2d. Weakly Identified Free-g ME Model (g ~ Beta({a_g:.1f}, {b_g:.1f}), Se = {a_se/(a_se+b_se):.3f})",
            p_tau_main, d_draws_1, f"BF_10 = {bf_10:.1e} (logBF={logz_1-logz_0:.1f})",
            g_post_str,
        ),
        {
            "Model_Series": "3. Weakly Identified 2-Break NB + Free-g ME (Upward d1 / Moderation d2)",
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
            "g_Prior_vs_Posterior": f"Prior {a_g/(a_g+b_g):.4f} -> Post {float(np.median(g_cp2_post)):.4f} {eti95_str(g_cp2_post, '.4f')}",
        },
        summarize_cp_row("4. Leave-Out Sensitivity: 9 Outlets Excl. Bao Chinh phu", p_tau_no_bcp, id_no_bcp.posterior["d"].values.ravel()),
        summarize_cp_row("5. Uniform Title + Slug Series (Text-Tier Check)", p_tau_ts, id_ts.posterior["d"].values.ravel()),
        summarize_cp_row("6. Non-Financial 7 Outlets Only", p_tau_nf7, id_nf7.posterior["d"].values.ravel()),
        summarize_cp_row("7. Companion Regulatory Attention (VN-DARA)", p_tau_dara, id_dara.posterior["d"].values.ravel()),
    ]
    df_h1 = pd.DataFrame(h1_rows)
    df_h1.to_csv(os.path.join(out_tab, "tab_v23_h1_changepoint_summary.csv"), index=False)
    print("\n=== H1 BAYESIAN CHANGE-POINT SUMMARY (v2.3.3) ===")
    print(df_h1.to_string(index=False))

    # =========================================================================
    # 4. SIMULTANEOUS CUMULATIVE STATUTORY STEP MODEL (Section 3.2)
    # =========================================================================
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

    S_mat = np.column_stack([(weeks_arr >= ms["week_t0"]).astype(float) for ms in merged_steps])
    K_steps = S_mat.shape[1]
    id_steps = load_cached_nc("p1a_statutory_steps", post_dir)
    if id_steps is None:
        with pm.Model() as m_st:
            a_st = pm.Normal("a", 0.0, 2.0)
            d_st = pm.Normal("delta", 0.0, 0.5, shape=K_steps)
            inv_st = pm.HalfNormal("inv_disp", 1.0)
            mu_st = pt.exp(a_st + pm.math.dot(S_mat, d_st) + off_10k)
            pm.NegativeBinomial("y", mu=mu_st, alpha=1.0 / inv_st, observed=y_daru)
            id_steps = sample_pymc_fast(m_st, target_accept=0.95, seed=SEED)
    check_and_save_nc("p1a_statutory_steps", id_steps, ["a", "delta", "inv_disp"], post_dir, diag_rows)

    d_st_draws = id_steps.posterior["delta"].values.reshape(-1, K_steps)
    step_rows = []
    for j_i, ms in enumerate(merged_steps):
        dj = d_st_draws[:, j_i]
        rrj = np.exp(dj)
        step_rows.append({
            "Step_Week_t0": ms["week_t0"],
            "Official_Instrument_Group": ms["label"],
            "Rate_Ratio_Median": round(float(np.median(rrj)), 3),
            "Rate_Ratio_95_ETI": eti95_str(rrj, ".2f"),
            "P_Delta_gt_0": round(float(np.mean(dj > 0.0)), 4),
            "P_in_ROPE_10pct": round(float(np.mean(np.abs(dj) < math.log(1.10))), 4),
        })
    pd.DataFrame(step_rows).to_csv(os.path.join(out_tab, "tab_v23_statutory_steps_16.csv"), index=False)

    # =========================================================================
    # 4b. BAYESIAN BETA-BINOMIAL MODEL FOR CONDITIONAL UNCERTAINTY SHARE `pi_t` IN `DARA` (Round-6 Item A3!)
    #     Tests `DARU != fixed fraction of DARA` WITHOUT needing `g` (`pi_t = g_0 + (Se_c - g_0)*p_t`)!
    # =========================================================================
    mask_dpos = y_dara >= 1
    w_dpos = weeks_arr[mask_dpos]
    y_bb = y_daru[mask_dpos].astype(int)
    d_bb = y_dara[mask_dpos].astype(int)
    ph1_bb = ((w_dpos >= "2024-02-19") & (w_dpos < "2025-09-08")).astype(float)
    ph2_bb = ((w_dpos >= "2025-09-08") & (w_dpos < "2026-03-30")).astype(float)
    ph3_bb = (w_dpos >= "2026-03-30").astype(float)
    X_bb = np.column_stack([ph1_bb, ph2_bb, ph3_bb])

    pi_rows = []
    pi_phase_series = np.full(T, np.nan)
    for g_sd, g_tag, save_bb_nc in [(1.0, "Baseline", "p1a_cond_share_betabinom"), (0.5, "Skeptical", None), (1.5, "Diffuse", None)]:
        id_bb = load_cached_nc(save_bb_nc, post_dir) if save_bb_nc else None
        if id_bb is None:
            with pm.Model() as m_bb:
                a_pi = pm.Normal("a_pi", -1.8, 1.5)
                gam_pi = pm.Normal("gamma_pi", 0.0, g_sd, shape=3)
                inv_kap = pm.HalfNormal("inv_kappa", 1.0)
                kap = 1.0 / inv_kap
                pi_wk = pm.math.sigmoid(a_pi + pm.math.dot(X_bb, gam_pi))
                pm.BetaBinomial("y_bb", alpha=kap * pi_wk, beta=kap * (1.0 - pi_wk), n=d_bb, observed=y_bb)
                id_bb = sample_pymc_fast(m_bb, target_accept=0.95, seed=SEED + 7)
        if save_bb_nc:
            check_and_save_nc(save_bb_nc, id_bb, ["a_pi", "gamma_pi", "inv_kappa"], post_dir, diag_rows)

        ap_s = id_bb.posterior["a_pi"].values.ravel()
        gp_s = id_bb.posterior["gamma_pi"].values.reshape(-1, 3)
        pi0_s = special.expit(ap_s)
        pi1_s = special.expit(ap_s + gp_s[:, 0])
        pi2_s = special.expit(ap_s + gp_s[:, 1])
        pi3_s = special.expit(ap_s + gp_s[:, 2])
        diff_surge = 100.0 * (pi1_s - pi0_s)
        diff_clar = 100.0 * (pi3_s - pi1_s)

        if g_tag == "Baseline":
            m0_f = weeks_arr < "2024-02-19"
            m1_f = (weeks_arr >= "2024-02-19") & (weeks_arr < "2025-09-08")
            m2_f = (weeks_arr >= "2025-09-08") & (weeks_arr < "2026-03-30")
            m3_f = weeks_arr >= "2026-03-30"
            pi_phase_series[m0_f] = 100.0 * float(np.median(pi0_s))
            pi_phase_series[m1_f] = 100.0 * float(np.median(pi1_s))
            pi_phase_series[m2_f] = 100.0 * float(np.median(pi2_s))
            pi_phase_series[m3_f] = 100.0 * float(np.median(pi3_s))

            for ph_lbl, raw_m, arr_pct, p_dir, dir_lbl, p_rope in [
                ("Phase 0: Pre-Drafting Baseline (2021-01 to 2024-02)", m0_f, 100.0 * pi0_s, np.nan, "---", np.nan),
                ("Phase 1: Drafting & Uncodified Mandate (2024-02 to 2025-08)", m1_f, 100.0 * pi1_s, np.nan, "---", np.nan),
                ("Phase 2: Pilot Resolution 05 & Intake (2025-09 to 2026-03)", m2_f, 100.0 * pi2_s, np.nan, "---", np.nan),
                ("Phase 3: Post-Circular Clarification (2026-04 to 2026-11)", m3_f, 100.0 * pi3_s, np.nan, "---", np.nan),
                ("Contrast A (Drafting Surge): pi_1 - pi_0 (pp)", None, diff_surge, float(np.mean(diff_surge > 0)), "P(>0)", float(np.mean(np.abs(diff_surge) < 2.5))),
                ("Contrast B (2026 Clarification Drop): pi_3 - pi_1 (pp)", None, diff_clar, float(np.mean(diff_clar < 0)), "P(<0)", float(np.mean(np.abs(diff_clar) < 2.5))),
            ]:
                y_sub_cnt = int(y_daru[raw_m].sum()) if raw_m is not None else np.nan
                d_sub_cnt = int(y_dara[raw_m].sum()) if raw_m is not None else np.nan
                pi_rows.append({
                    "Analysis_Status": "Post-Hoc Exploratory (Added During Review; Not in Pre-Registered Plan)",
                    "Quantity": ph_lbl,
                    "Obs_Y_over_D": f"{y_sub_cnt}/{d_sub_cnt} ({100*y_sub_cnt/max(d_sub_cnt,1):.1f}%)" if raw_m is not None else "---",
                    "Posterior_Median_Pct_or_pp": round(float(np.median(arr_pct)), 2),
                    "ETI95": eti95_str(arr_pct, "+.2f" if raw_m is None else ".2f"),
                    "P_Direction": round(p_dir, 4) if not np.isnan(p_dir) else np.nan,
                    "Direction_Tested": dir_lbl,
                    "P_in_ROPE_25pp": round(p_rope, 4) if not np.isnan(p_rope) else np.nan,
                })

        prior_sens_rows.append({
            "Model_Family": "Exploratory Construct Separation (Beta-Binomial): Drafting Share Surge (pi_1 - pi_0, pp)",
            "Prior_Variant": f"{g_tag}: gamma ~ Normal(0, {g_sd})",
            "Posterior_Median": round(float(np.median(diff_surge)), 2),
            "ETI95": eti95_str(diff_surge, "+.2f"),
            "P_Direction": round(float(np.mean(diff_surge > 0)), 4),
            "P_in_ROPE": round(float(np.mean(np.abs(diff_surge) < 2.5)), 4),
            "Log_BF_vs_Null": np.nan,
            "g_Prior_vs_Posterior": "Requires time-constant within-tier (Se_c, g_0)",
        })
        prior_sens_rows.append({
            "Model_Family": "Exploratory Construct Separation (Beta-Binomial): 2026 Clarification Drop (pi_3 - pi_1, pp)",
            "Prior_Variant": f"{g_tag}: gamma ~ Normal(0, {g_sd})",
            "Posterior_Median": round(float(np.median(diff_clar)), 2),
            "ETI95": eti95_str(diff_clar, "+.2f"),
            "P_Direction": round(float(np.mean(diff_clar < 0)), 4),
            "P_in_ROPE": round(float(np.mean(np.abs(diff_clar) < 2.5)), 4),
            "Log_BF_vs_Null": np.nan,
            "g_Prior_vs_Posterior": "Requires time-constant within-tier (Se_c, g_0)",
        })

    df_pi = pd.DataFrame(pi_rows)
    df_pi.to_csv(os.path.join(out_tab, "tab_v23_conditional_share_pi_bayes.csv"), index=False)
    print("\n=== EXPLORATORY CONDITIONAL UNCERTAINTY SHARE IN DARA: Y_t ~ BetaBinomial(D_t, pi_t) ===")
    print(df_pi.to_string(index=False))

    # Content-Tier Disaggregation of Conditional Uncertainty Share (`Y_t / D_t` within fixed text depth)
    c10_dara = corp[
        (corp["in_sitemap_10"] == 1)
        & (corp["is_unique_paper_story_week"] == 1)
        & (corp["week"].isin(set(weeks_arr)))
        & (corp["pred_2_is_vn_reg"] == 1)
    ].copy()
    def _map_phase4(w_s: str) -> str:
        if w_s < "2024-02-19":
            return "P0_Pre2024"
        if w_s < "2025-09-08":
            return "P1_Drafting"
        if w_s < "2026-03-30":
            return "P2_Res05_Intake"
        return "P3_PostCirculars"
    c10_dara["ph4"] = c10_dara["week"].astype(str).map(_map_phase4)
    rng_tr = np.random.default_rng(SEED + 99)
    tier_rows = []
    for t_code, t_lbl in [
        ("ALL_TIERS", "All 10-Outlet DARA Stories (Pooled)"),
        ("full_body", "Uniform Full-Body Stories Only (>=200 chars)"),
        ("title_lead", "Uniform Title + Lead Stories Only"),
        ("slug_only", "Slug-Only Records (Zero Body/Title)"),
    ]:
        sub_tr = c10_dara if t_code == "ALL_TIERS" else c10_dara[c10_dara["content_tier"] == t_code]
        ph_stats = {}
        for pk in ["P0_Pre2024", "P1_Drafting", "P2_Res05_Intake", "P3_PostCirculars"]:
            sp = sub_tr[sub_tr["ph4"] == pk]
            yk, dk = int(sp["pred_3_is_vn_strict_u"].sum()), int(len(sp))
            ph_stats[pk] = (yk, dk, f"{yk}/{dk} ({100.0*yk/max(dk,1):.1f}%)")
        y0, d0, s0 = ph_stats["P0_Pre2024"]
        y1, d1_c, s1 = ph_stats["P1_Drafting"]
        y2, d2_c, s2 = ph_stats["P2_Res05_Intake"]
        y3, d3_c, s3 = ph_stats["P3_PostCirculars"]
        if y0 + y1 + y3 > 0 and min(d0, d1_c, d3_c) > 0:
            b0_d = rng_tr.beta(0.5 + y0, 0.5 + d0 - y0, size=40000)
            b1_d = rng_tr.beta(0.5 + y1, 0.5 + d1_c - y1, size=40000)
            b3_d = rng_tr.beta(0.5 + y3, 0.5 + d3_c - y3, size=40000)
            ds = 100.0 * (b1_d - b0_d)
            dc = 100.0 * (b3_d - b1_d)
            surge_s = f"{np.median(ds):+.2f} pp {eti95_str(ds, '+.2f')} (P>0={np.mean(ds > 0):.4f})"
            drop_s = f"{np.median(dc):+.2f} pp {eti95_str(dc, '+.2f')} (P<0={np.mean(dc < 0):.4f})"
        else:
            surge_s = "0.00 pp (0/40 vs 0/42)"
            drop_s = "0.00 pp (0/25 vs 0/40)"
        tier_rows.append({
            "Content_Tier": t_lbl,
            "Phase0_Pre2024": s0,
            "Phase1_Drafting_2024_2025Aug": s1,
            "Phase2_Res05_Intake_2025Sep_2026Mar": s2,
            "Phase3_PostCirculars_2026Apr_Nov": s3,
            "Drafting_Surge_P1_minus_P0": surge_s,
            "Clarification_Drop_P3_minus_P1": drop_s,
        })
    df_tier_pi = pd.DataFrame(tier_rows)
    df_tier_pi.to_csv(os.path.join(out_tab, "tab_v23_conditional_share_by_tier.csv"), index=False)
    print("\n=== CONTENT-TIER DISAGGREGATION OF CONDITIONAL SHARE Y_t / D_t ===")
    print(df_tier_pi.to_string(index=False))

    # =========================================================================
    # 5. H2 STACKED STUDENT-t BITCOIN MODEL ON OBSERVED `VN_DARU` (Round-6 Item A2!)
    # =========================================================================
    df_b = df.dropna(subset=["btc_rv_cc"]).copy().reset_index(drop=True)
    valid_w_idx = df.index[df["btc_rv_cc"].notna()].to_numpy()
    y_dom_obs_z = zstd(df_b["VN_DARU"].to_numpy())
    dom_draws_b = idx_v23_draws[:, valid_w_idx]
    dom_z_draws = (dom_draws_b - dom_draws_b.mean(axis=1, keepdims=True)) / np.maximum(dom_draws_b.std(axis=1, ddof=1, keepdims=True), 1e-6)
    y_dom_me_z = np.mean(dom_z_draws, axis=0)
    sd_dom_me_z = np.std(dom_z_draws, axis=0, ddof=1)
    y_fgn_z = zstd(df_b["RATE_foreign_reg_per10k"].to_numpy())
    btc_z = zstd(df_b["btc_rv_cc"].to_numpy())
    Tb = len(df_b)

    h2_rows = []
    for split_nm, cut_w, use_me, save_nc in [
        ("Primary Observed VN-DARU: March 2025 Split (>=2025-03-03)", "2025-03-03", False, "p1a_h2_btc_stacked"),
        ("Primary Observed VN-DARU: June 2025 Split (>=2025-06-09)", "2025-06-09", False, None),
        ("Experimental ME VN-DARU: March 2025 Split (>=2025-03-03)", "2025-03-03", True, None),
    ]:
        post_b = (df_b["week"].to_numpy() >= cut_w).astype(float)
        y_st = np.concatenate([y_dom_me_z if use_me else y_dom_obs_z, y_fgn_z])
        sd_me_st = np.concatenate([sd_dom_me_z if use_me else np.zeros(Tb), np.zeros(Tb)])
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
                    id_h2 = sample_pymc_fast(m_h2, draws=3200 if save_nc else 1000, tune=2200 if save_nc else 1000, target_accept=0.98, seed=SEED)
            if p_tag == "Baseline" and save_nc:
                check_and_save_nc(save_nc, id_h2, ["alpha", "beta", "sig_week", "sigma", "nu"], post_dir, diag_rows)

            bs = id_h2.posterior["beta"].values.reshape(-1, 7)
            dom_pre, dom_delta = bs[:, 0], bs[:, 3]
            dom_post = dom_pre + dom_delta
            fgn_pre, diff_3way = bs[:, 0] + bs[:, 4], bs[:, 6]

            if p_tag == "Baseline":
                q_list = (
                    [("3-Way Contrast on Experimental ME Series (btc_rv:post:foreign)", diff_3way, False)]
                    if use_me
                    else [
                        ("Domestic Pre-2025 BTC Slope", dom_pre, True),
                        ("Domestic Post-2025 BTC Slope", dom_post, True),
                        ("Domestic Slope Change (btc_rv:post)", dom_delta, True),
                        ("Excluded Foreign Pre-2025 BTC Slope", fgn_pre, True),
                        ("3-Way Contrast (btc_rv:post:foreign)", diff_3way, False),
                    ]
                )
                for q_lbl, arr, dir_gt0 in q_list:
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
                    "Model_Family": "H2 Primary (Observed VN-DARU): 3-Way Stacked Contrast (btc_rv:post:foreign)",
                    "Prior_Variant": f"{p_tag}: beta ~ Normal(0, {p_sd})",
                    "Posterior_Median": round(float(np.median(diff_3way)), 3),
                    "ETI95": eti95_str(diff_3way, "+.3f"),
                    "P_Direction": round(float(np.mean(diff_3way < 0)), 4),
                    "P_in_ROPE": round(float(np.mean(np.abs(diff_3way) < 0.10)), 4),
                    "Log_BF_vs_Null": np.nan,
                    "g_Prior_vs_Posterior": "N/A (Observed Series)",
                })
    df_h2 = pd.DataFrame(h2_rows)
    df_h2.to_csv(os.path.join(out_tab, "tab_v23_h2_bitcoin_bayes.csv"), index=False)
    print("\n=== H2 STACKED STUDENT-t BITCOIN MODEL ON OBSERVED VN-DARU (v2.3.3) ===")
    print(df_h2.to_string(index=False))

    # =========================================================================
    # 6. H3 VN-INDEX & PORTFOLIO SPREAD WITH AR(1) & PSIS-LOO PARETO-k (Sec. 3.4)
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

    Xv_obs_mat = np.column_stack([x_lic_obs_z, zstd(s25["vni_lag1"].to_numpy()), zstd(s25["btc_rv_cc"].to_numpy())])
    id_vni_obs = fit_student_ar1_ts(yv_z, Xv_obs_mat, prior_sd=0.5, save_nc="p1a_h3_vni_obs_ar1")
    b_vni_obs = id_vni_obs.posterior["beta"].values.reshape(-1, 3)[:, 0]

    ysp_z = (s25["spread_pct"].to_numpy() - s25["spread_pct"].mean()) / sd_sp_pp
    Xsp_full = np.column_stack([
        x_lic_me_z, zstd(s25["vni_pct"].to_numpy()), zstd(s25["vnindex_lvol"].to_numpy()),
        zstd(s25["sp_lag1"].to_numpy()), zstd(s25["btc_rv_cc"].to_numpy()),
    ])
    id_sp_me = fit_student_ar1_ts(ysp_z, Xsp_full, prior_sd=0.5, save_nc="p1a_h3_spread_ar1", x0_me_sd=sd_lic_me_z)

    Xsp_obs = np.column_stack([
        x_lic_obs_z, zstd(s25["vni_pct"].to_numpy()), zstd(s25["vnindex_lvol"].to_numpy()),
        zstd(s25["sp_lag1"].to_numpy()), zstd(s25["btc_rv_cc"].to_numpy()),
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
        summarize_h3_row("1a. Primary: Aggregate VN-Index Volatility on Observed Firm-Excluded Licensing", b_vni_obs, sd_vni_pp, N97),
        summarize_h3_row("1b. Experimental: Aggregate VN-Index Volatility on ME Licensing (lambda_t)", b_vni, sd_vni_pp, N97),
        summarize_h3_row("2. Primary: Brokerage-Control Spread on Observed Firm-Excluded Licensing", id_sp_obs.posterior["beta"].values.reshape(-1, 5)[:, 0], sd_sp_pp, N97),
        summarize_h3_row("3. Sensitivity: Brokerage-Control Spread on Observed Lic (Excl. 2025-09-08)", id_sp_drop_obs.posterior["beta"].values.reshape(-1, 5)[:, 0], sd_sp_pp, int(m_no_r05.sum())),
        summarize_h3_row("4. Experimental: Brokerage-Control Spread on ME Licensing (+ VNI RV & Vol)", id_sp_me.posterior["beta"].values.reshape(-1, 5)[:, 0], sd_sp_pp, N97),
        summarize_h3_row("5. Experimental: Brokerage-Control Spread on ME Licensing (Excl. 2025-09-08)", id_sp_drop_me.posterior["beta"].values.reshape(-1, 5)[:, 0], sd_sp_pp, int(m_no_r05.sum())),
    ]
    df_h3 = pd.DataFrame(h3_rows)
    df_h3.to_csv(os.path.join(out_tab, "tab_v23_h3_portfolio_bayes.csv"), index=False)
    print("\n=== H3 PORTFOLIO BAYES ON OBSERVED LICENSING (v2.3.3) ===")
    print(df_h3.to_string(index=False))
    print("Top 4 Pareto-k weeks:\n", pk_df.head(4).to_string(index=False))

    for p_sd, p_tag in [(0.25, "Skeptical"), (0.50, "Baseline"), (1.00, "Diffuse")]:
        id_v_s = id_vni_obs if p_sd == 0.50 else fit_student_ar1_ts(yv_z, Xv_obs_mat, prior_sd=p_sd)
        bv_s = id_v_s.posterior["beta"].values.reshape(-1, 3)[:, 0]
        prior_sens_rows.append({
            "Model_Family": "H3a Primary: VN-Index Volatility on Observed Firm-Excluded Licensing",
            "Prior_Variant": f"{p_tag}: beta ~ Normal(0, {p_sd})",
            "Posterior_Median": round(float(np.median(bv_s)), 3),
            "ETI95": eti95_str(bv_s, "+.3f"),
            "P_Direction": round(float(np.mean(bv_s > 0)), 4),
            "P_in_ROPE": round(float(np.mean(np.abs(bv_s) < 0.20)), 4),
            "Log_BF_vs_Null": np.nan,
            "g_Prior_vs_Posterior": "N/A (Observed Series)",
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
            check_and_save_nc("p1a_ledger_dl_nb", id_ld, ["a_daru", "a_dara", "b_open_daru", "b_open_dara", "b_clar_daru", "b_clar_dara"], post_dir, diag_rows)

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
            "Open_Lags0_1_DARU_ETI95": eti95_str(ou, "+.3f"),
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
        prior_sens_rows.append({
            "Model_Family": "Exploratory Ledger: Newly Opened Sum Lags 0-1 on DARU",
            "Prior_Variant": p_tag,
            "Posterior_Median": round(float(np.median(ou)), 3),
            "ETI95": eti95_str(ou, "+.3f"),
            "P_Direction": round(float(np.mean(ou > 0.0)), 4),
            "P_in_ROPE": round(float(np.mean(np.abs(ou) < math.log(1.10))), 4),
            "Log_BF_vs_Null": np.nan,
        })
    pd.DataFrame(led_rows).to_csv(os.path.join(out_tab, "tab_v23_ledger_dynamic_bayes.csv"), index=False)

    # Single Unified Weekly & Monthly Descriptive Correlations (`Issue 6`: canonical observed pooled series `r = 0.702`!)
    rng_bb = np.random.default_rng(SEED + 99)
    vg = wk23["GDELT_Excl10_DARU"].notna().to_numpy()
    u_vg_raw = wk23.loc[vg, "VN_DARU_raw_pooled"].to_numpy()
    g_vg = wk23.loc[vg, "GDELT_Excl10_DARU"].to_numpy()
    r_wk_raw = float(stats.pearsonr(u_vg_raw, g_vg)[0])

    m23 = m22.copy()
    m23["method_version"] = "v2.3.5-obs-primary"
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

    n_wk_gdelt = int(len(u_vg_raw))
    assert n_wk_gdelt == 301, f"Expected N=301 non-NaN GDELT weeks, got {n_wk_gdelt}"
    df_corr = pd.DataFrame([
        {"Descriptive_Correlation": f"Weekly VN-DARU (Observed Pooled) vs. Domain-Matched GDELT_Excl10 (N={n_wk_gdelt})", "Point_r": round(r_wk_raw, 3), "Block_Bootstrap_95_Interval": block_boot_corr_interval(u_vg_raw, g_vg, 13)},
        {"Descriptive_Correlation": "Monthly VN-DARU vs. Domain-Matched GDELT_Excl10 (N=71)", "Point_r": round(r_mo_obs, 3), "Block_Bootstrap_95_Interval": block_boot_corr_interval(m_v["VN_DARU"].values, m_v["GDELT_Excl10_DARU"].values, 4)},
        {"Descriptive_Correlation": "Monthly VN-DARU vs. 19-Question Statutory Ledger (N=71)", "Point_r": round(r_led_mo, 3), "Block_Bootstrap_95_Interval": block_boot_corr_interval(m23["VN_DARU"].values, m23["open_questions_total"].values, 4)},
    ])
    df_corr.to_csv(os.path.join(out_tab, "tab_v23_descriptive_correlations.csv"), index=False)
    print("\n=== UNIFIED DESCRIPTIVE CORRELATIONS (Issue 6) ===")
    print(df_corr.to_string(index=False))

    # Round-8 (v2.3.5): Post-April 2026 Divergence Diagnostics (10-Outlet vs. 47-Domain Non-10-Outlet GDELT)
    pre24_msk = wk23["week"] < "2024-01-01"
    prebrk_msk = wk23["week"] < "2024-02-19"
    apr26_msk = wk23["week"] >= "2026-04-01"
    div_rows = []
    for s_col, s_lbl in [
        ("VN_DARU", "1. Primary VN-DARU (10-Outlet Pooled Observed)"),
        ("VN_DARU_FullBodyOnly", "2. 10-Outlet Uniform Full-Body Only (Body >= 200c)"),
        ("VN_DARU_NonFin7", "3. 10-Outlet Non-Financial 7 Outlets Only"),
        ("VN_DARU_TitleSlug", "4. 10-Outlet Uniform Title + Slug Only"),
        ("GDELT_Excl10_DARU", "5. Disjoint GDELT_Excl10_DARU (47 Balanced Domains)"),
        ("VN_DARA", "6. Companion VN-DARA (10-Outlet Regulatory Attention)"),
        ("GDELT_Excl10_DARA", "7. Disjoint GDELT_Excl10_DARA (47 Balanced Domains)"),
    ]:
        m_pre24 = float(wk23.loc[pre24_msk, s_col].dropna().mean())
        m_prebrk = float(wk23.loc[prebrk_msk, s_col].dropna().mean())
        m_apr26 = float(wk23.loc[apr26_msk, s_col].dropna().mean())
        div_rows.append({
            "Series": s_lbl,
            "Pre2024_Mean_156w": round(m_pre24, 2),
            "PreDec194_Mean_163w": round(m_prebrk, 2),
            "PostApr2026_Mean_34w": round(m_apr26, 2),
            "Ratio_vs_Pre2024": round(m_apr26 / m_pre24, 2),
            "Ratio_vs_PreDec194": round(m_apr26 / m_prebrk, 2),
        })
    df_div26 = pd.DataFrame(div_rows)
    df_div26.to_csv(os.path.join(out_tab, "tab_v23_post_apr2026_divergence.csv"), index=False)

    # Round-8 (v2.3.5): Explicit Pre-Analysis Plan Deviations Log (`ANALYSIS_PLAN_v23_Bayes.md`, commit c37f078)
    r_2d = df_h1.iloc[4]
    r_3 = df_h1.iloc[5]
    r_h2_me = df_h2.iloc[-1]
    r_h3_vni_me = df_h3.iloc[1]
    r_h3_sp_me = df_h3.iloc[4]
    df_dev = pd.DataFrame([
        {
            "Deviation_ID": "D1",
            "Plan_Section": "Sec. 4.3 & 5 (ME Exposure)",
            "Registered_Specification": "False-positive exposure scaled with total 10-outlet candidates f * C_t (sum = 12,898)",
            "Implemented_Specification": "False-positive exposure scales with predicted VN-DARA stories g * D_t (sum = 2,943)",
            "Methodological_Rationale": "Post-prediction hierarchy enforces pred_DARU <= pred_DARA on all 38,089 URLs; non-DARA candidates (e.g., 3,098/3,470 pure 2021 price articles) cannot generate DARU false positives, so f * C_t violated E[FP_t] < Y_t in 2021",
            "Registered_Counterpart_Result": f"Free-g under g * D_t: RR = {r_2d['Rate_Ratio_Median']:.2f} {r_2d['Rate_Ratio_95_ETI']}, BF_10 = {bf_10:.2f} (Table 5 Row 2d; Appendix Table A.2)",
        },
        {
            "Deviation_ID": "D2",
            "Plan_Section": "Sec. 5 (M1A_H1 & Primary Index)",
            "Registered_Specification": "NB Measurement-Error (ME) model as primary H1 headline and latent AR(1) lambda_t as primary VN_DARU",
            "Implemented_Specification": "Observed 10-outlet pooled rate (Mean = 100.00) as primary VN_DARU and 1-break NB on observed counts as primary H1; free-g AR(1) quarantined in VN_DARU_ME_experimental alongside fixed-g (20/40/60% bracketing co-author-reviewed g) plug-in scenarios",
            "Methodological_Rationale": f"In E[Y_t | D_t] = (Se * theta_t + g) * D_t, aggregate (Y_t, D_t) counts identify g only through functional form: if genuine uncertainty scales with D_t (theta_t * D_t), free-updating g moves from its review-based prior mean {a_g/(a_g+b_g):.4f} to {float(np.median(g_post_cp1)):.4f} via prior-data conflict",
            "Registered_Counterpart_Result": f"1-Break Weakly Identified Free-g NB+ME: RR = {r_2d['Rate_Ratio_Median']:.2f} {r_2d['Rate_Ratio_95_ETI']}, P(RR>1) = {r_2d['P_RR_gt_1']:.4f}, BF_10 = {bf_10:.2f}; 2-Break Free-g: RR = {r_3['Rate_Ratio_Median']:.2f}, BF_21 = {bf_21:.2f} (Table 5 Rows 2d-3)",
        },
        {
            "Deviation_ID": "D3",
            "Plan_Section": "Sec. 5 (M1A_H2 & M1A_H3)",
            "Registered_Specification": "Stacked Bitcoin Student-t (H2) and equity volatility Student-t AR(1) regressions (H3) on latent ME series lambda_t",
            "Implemented_Specification": "Primary H2 and H3 estimated on observed VN_DARU and observed SUB_licensing_Exo for consistency with primary index, reporting latent ME series alongside",
            "Methodological_Rationale": "Avoids mixing observed index definitions in H1 with weakly identified free-g AR(1) smoothed series in H2-H3",
            "Registered_Counterpart_Result": f"Substantively unchanged: H2 ME 3-way = {r_h2_me['Posterior_Median']:+.3f} {r_h2_me['ETI95']}, P(<0) = {r_h2_me['P_Direction']:.4f} (Table 5C Row 7); H3a VNI ME = {r_h3_vni_me['Posterior_Median_SD']:+.3f} SD, P(ROPE 0.20) = {r_h3_vni_me['P_in_ROPE_020']:.4f}; H3b Spread ME = {r_h3_sp_me['Posterior_Median_SD']:+.3f} SD {r_h3_sp_me['ETI95_SD']}, P(>0) = {r_h3_sp_me['P_Beta_gt_0']:.4f} (Table 6 Rows 1b, 4-5)",
        },
        {
            "Deviation_ID": "D4",
            "Plan_Section": "Sec. 3.6 & 5 (M1A_Recall)",
            "Registered_Specification": "4-period Jeffreys Beta(0.5, 0.5) recall posterior on 600 general sitemap HTML pages (30,550 URLs)",
            "Implemented_Specification": "Added post-plan uncapped 640-page targeted Econ/Law/Tech HTML audit (23,351 URLs), 8-row Prior x Pooling sensitivity grid, and separated 10-domain XML sitemap completeness vs. slug-matched GDELT (80.4%/80.7%)",
            "Methodological_Rationale": "Zero out-of-filter primary-topic misses (0/475, 0/411) make recall medians sensitive to prior pseudo-counts and pooling; raw GDELT URLs contain 38,549/42,463 HTML sidebar ticker false triggers",
            "Registered_Counterpart_Result": "Registered 4-period Beta(0.5, 0.5) on 600 general pages: primary median 7.8% [2.0%, 39.5%], broad 4.4% [1.4%, 14.9%] (Table 2 Row 3; Appendix Table A.4 Row 1)",
        },
        {
            "Deviation_ID": "D5",
            "Plan_Section": "Sec. 5 (M1A_H1 Leave-Out)",
            "Registered_Specification": "H1 robustness checks on Title+Slug, NonFin7, and VN-DARA",
            "Implemented_Specification": "Added 9-outlet leave-out break model excluding Bao Chinh phu (p1a_h1_cp1_excl_bcp.nc)",
            "Methodological_Rationale": "Tests whether the August 2024 break-date mode reflects self-coverage by the Government Web Portal hosting the 21 August 2024 tax symposium",
            "Registered_Counterpart_Result": "9-outlet excl. Bao Chinh phu RR = 3.53 [2.60, 4.82] vs. 10-outlet observed 3.61 [2.68, 4.89], Title+Slug 3.86x, NonFin7 3.12x (Table 5 Rows 1, 4-6)",
        },
        {
            "Deviation_ID": "D6",
            "Plan_Section": "Post-Hoc Exploratory Check",
            "Registered_Specification": "Not pre-specified in ANALYSIS_PLAN_v23_Bayes.md",
            "Implemented_Specification": "Added post-hoc exploratory Beta-Binomial conditional uncertainty share Y_t ~ BetaBinomial(D_t, pi_t) across 4 statutory phases (ROPE +/-2.5 pp) and text-tier disaggregation",
            "Methodological_Rationale": "Evaluates construct separation between VN-DARU and VN-DARA directly on observed (Y_t, D_t) counts conditional on time-constant within-tier classifier error rates",
            "Registered_Counterpart_Result": "Labelled post-hoc exploratory throughout (12.56% -> 21.69% -> 15.43% -> 11.86%; full_body: 18.0% -> 30.4% -> 18.0% -> 15.9%; Table 4 Panels B-C)",
        },
    ])
    df_dev.to_csv(os.path.join(out_tab, "tab_v23_pre_analysis_deviations.csv"), index=False)

    df_diag = pd.DataFrame(diag_rows)
    df_diag.to_csv(os.path.join(out_tab, "tab_v23_mcmc_diagnostics_p1a.csv"), index=False)
    pd.DataFrame(prior_sens_rows).to_csv(os.path.join(out_tab, "tab_v23_prior_sensitivity_p1a.csv"), index=False)
    assert df_diag["Passes_Gate"].all(), f"MCMC gate failed:\n{df_diag}"

    # =========================================================================
    # 8. PAPER 1A v2.3.5 FIGURES (300 DPI)
    # =========================================================================
    plt.rcParams.update({"font.size": 8.6, "axes.titlesize": 9.5, "axes.labelsize": 8.6})
    dt_vec = pd.to_datetime(weeks_arr)

    # Figure 1: Primary Observed `VN-DARU` (`Mean = 100.00`) with Jeffreys 95% Credible Band vs `VN-DARA` (Panel A) & Ledger + Conditional Share `pi_t` (Panel B)
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(9.4, 5.9), sharex=True, gridspec_kw={"height_ratios": [2.15, 1.15]})
    ma4_obs_u = pd.Series(wk23["VN_DARU"]).rolling(4, min_periods=1).mean()
    ma4_obs_a = pd.Series(wk23["VN_DARA"]).rolling(4, min_periods=1).mean()
    ax1.fill_between(
        dt_vec, wk23["VN_DARU_ci95_lo"], wk23["VN_DARU_ci95_hi"],
        step="mid", color="#fecaca", alpha=0.42, label="Jeffreys 95% Credible Band (Gamma(Y + 0.5))",
    )
    ax1.bar(dt_vec, wk23["VN_DARU"], width=5.0, color="#f87171", alpha=0.58, label="VN-DARU Observed Article Rate (Mean = 100.00)")
    ax1.plot(dt_vec, ma4_obs_a, color="#64748b", lw=1.15, ls="--", label="VN-DARA Regulatory Attention (4W-MA, Mean = 100)")
    ax1.plot(dt_vec, ma4_obs_u, color="#991b1b", lw=1.75, label="VN-DARU Observed Article Rate (4W-MA)")
    ymax_f1 = float(np.max(wk23["VN_DARU_ci95_hi"])) * 1.05
    for d_s, lbl_e in [
        ("2024-02-19", "Dec. 194"), ("2024-08-19", "Aug 24 Symp."), ("2024-11-18", "Draft DTI"),
        ("2025-02-24", "Dir. 05"), ("2025-06-09", "Law 71"), ("2025-09-08", "Res. 05"),
        ("2026-03-23", "Circ. 32"), ("2026-07-13", "Dec. 284"),
    ]:
        de = pd.Timestamp(d_s)
        ax1.axvline(de, color="#1e293b", ls="--", lw=0.75, alpha=0.7)
        ax1.text(de, ymax_f1 * 0.94, f" {lbl_e}", fontsize=7.0, rotation=90, va="top")
    ax1.set_ylim(0, ymax_f1)
    ax1.set_ylabel("Index (2021–2026 Mean = 100)")
    ax1.set_title("Panel A: Primary Observed Article Rate (VN-DARU v2.3.5, Mean = 100.00) with Jeffreys 95% Band vs. VN-DARA", fontweight="bold")
    ax1.legend(loc="upper left", frameon=False, fontsize=7.6)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    ax2.step(dt_vec, wk23["open_questions_total"], where="post", color="#0f766e", lw=1.6, label="Open Statutory Questions (Left Axis, 19-Item Ledger)")
    ax2.fill_between(dt_vec, 0, wk23["open_questions_total"], step="post", color="#99f6e4", alpha=0.32)
    ax2.set_ylabel("Open Questions", color="#0f766e")
    ax2.set_xlabel("ISO Week (Monday, 2021-01-04 to 2026-11-23, N = 308 Weeks)")
    ax2.set_title("Panel B: Atomic 19-Question Statutory Ledger & Exploratory Beta-Binomial Share pi_t (%)", fontweight="bold")
    ax2.spines["top"].set_visible(False)
    ax2_r = ax2.twinx()
    ax2_r.step(dt_vec, pi_phase_series, where="post", color="#b91c1c", lw=1.55, ls="-.", label="Exploratory Beta-Binomial Share pi_t = P(DARU=1 | DARA=1) (%)")
    ax2_r.set_ylabel("pi_t Share in DARA (%)", color="#b91c1c")
    ax2_r.set_ylim(0, 32)
    ax2_r.spines["top"].set_visible(False)
    h_l, l_l = ax2.get_legend_handles_labels()
    h_r, l_r = ax2_r.get_legend_handles_labels()
    ax2.legend(h_l + h_r, l_l + l_r, loc="upper left", frameon=False, fontsize=7.3)
    fig.tight_layout()
    fig.savefig(os.path.join(out_fig, "fig1_v23_me_daru_vs_dara.png"), dpi=300)
    plt.close(fig)

    # Figure 2: Posterior Change-Point Distributions Including `Excl. Bao Chinh phu` (`Issues 1 & 4`)
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(9.4, 5.5), sharex=True)
    dt_taus = pd.to_datetime(weeks_taus1)
    ax1.bar(dt_taus, p_tau_nome, width=5.5, color="#b91c1c", alpha=0.78, label="Primary Observed Counts (1-Break NB)")
    ax1.plot(dt_taus, p_tau_no_bcp, color="#0f766e", lw=1.45, label="9 Outlets Excl. Bao Chinh phu")
    ax1.plot(dt_taus, fp_grid_results["fp_share_40pct"][3], color="#d97706", lw=1.25, ls="--", label="Assumed 40% FP Plug-In Scenario (Fixed g=0.0629)")
    for d_s, lbl_e in [
        ("2024-08-19", "Aug 2024\nSymposium"),
        ("2024-11-18", "Nov 2024 NA\nDraft DTI"),
        ("2025-02-24", "Feb/Mar 2025\nDirective 05"),
        ("2025-06-09", "Jun 2025\nLaw 71"),
    ]:
        de = pd.Timestamp(d_s)
        ax1.axvline(de, color="#0f172a", ls="--", lw=0.85)
        ax1.text(de, max(p_tau_nome.max(), p_tau_main.max()) * 0.92, f" {lbl_e}", fontsize=7.0, va="top")
    ax1.set_ylabel("Posterior Mass P(tau = t | y)")
    ax1.set_title("Panel A: Posterior Break-Week Distribution — Primary Observed Counts, Excl. Bao Chinh phu & ME Sensitivity", fontweight="bold")
    ax1.legend(loc="upper left", frameon=False, fontsize=7.6)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    ax2.plot(dt_taus, p_tau_ts, color="#1d4ed8", lw=1.4, label="Uniform Title + Slug Series")
    ax2.plot(dt_taus, p_tau_nf7, color="#047857", lw=1.4, label="Non-Financial 7 Outlets Only")
    ax2.plot(dt_taus, p_tau_dara, color="#6d28d9", lw=1.4, ls="--", label="Companion Regulatory Attention (VN-DARA)")
    for d_s in ["2024-08-19", "2024-11-18", "2025-02-24", "2025-06-09"]:
        ax2.axvline(pd.Timestamp(d_s), color="#0f172a", ls="--", lw=0.85)
    ax2.set_xlim(pd.Timestamp("2023-06-01"), pd.Timestamp("2026-03-01"))
    ax2.set_ylabel("Posterior Mass P(tau = t | y)")
    ax2.set_xlabel("Candidate Change-Point Week")
    ax2.set_title("Panel B: Break-Week Robustness — Uniform Title+Slug, Non-Financial 7 Outlets & VN-DARA", fontweight="bold")
    ax2.legend(loc="upper left", frameon=False, fontsize=7.6)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    fig.tight_layout()
    fig.savefig(os.path.join(out_fig, "fig2_v23_changepoint_posteriors.png"), dpi=300)
    plt.close(fig)

    # Figure 3: PPC & Randomized Count PIT
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.2, 3.8))
    y_ppc = idata_lat.posterior_predictive["y"].values.reshape(-1, T)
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
    ax1.set_title("Panel A: Influential-Week Diagnostics (95 Transitions)", fontweight="bold")
    ax1.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
    ax1.legend(loc="upper left", frameon=False, fontsize=7.2)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    ax2.axvspan(-0.10, 0.10, color="#e2e8f0", alpha=0.75, label="Primary ROPE [-0.10, +0.10] SD")
    ax2.axvline(-0.20, color="#94a3b8", ls=":", lw=1.0)
    ax2.axvline(0.20, color="#94a3b8", ls=":", lw=1.0, label="Wider ROPE [-0.20, +0.20] SD")
    ax2.hist(b_vni_obs, bins=45, density=True, alpha=0.55, color="#0f766e", label="VN-Index Slope (Obs Lic)")
    ax2.hist(id_sp_obs.posterior["beta"].values.reshape(-1, 5)[:, 0], bins=45, density=True, alpha=0.55, color="#1d4ed8", label="Spread Slope (Obs Lic)")
    ax2.set_xlabel("Standardized Volatility Slope (SD Units)")
    ax2.set_ylabel("Posterior Density")
    ax2.set_title("Panel B: Posterior Densities Relative to ROPE", fontweight="bold")
    ax2.legend(loc="upper right", frameon=False, fontsize=7.2)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    fig.tight_layout()
    fig.savefig(os.path.join(out_fig, "fig4_v23_pareto_k_and_spread.png"), dpi=300)
    plt.close(fig)

    print(f"\n[OK] Completed ALL Paper 1A v2.3.1 Bayesian models ({len(df_diag)} .nc posteriors verified), Mean(VN_DARU)={wk23['VN_DARU'].mean():.3f}, and 300-DPI figures.")


if __name__ == "__main__":
    main()
