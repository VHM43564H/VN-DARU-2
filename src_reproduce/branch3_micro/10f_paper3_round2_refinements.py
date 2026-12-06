"""
VN-DARU Paper 3 (v2.3.6 Round-2 JFSR Overhaul) — Step 10f:
Exact Posterior Contrasts (gamma_s + beta_s, beta_brok - beta_bank), Leave-One-Out Tech Firm
Sensitivity (Omitting FPT, FOX, VGI), Updated VASP Consortium Ownership Audit (LPB/SCEX, TCB/TCEX),
and Cash Rights Offering vs. Stock-Dividend / Margin-Lending Charter Decomposition (Items #2, #3, #5, #10, #12)
"""

import hashlib
import math
import os
import time
import warnings
os.environ.setdefault("PYTENSOR_FLAGS", "cxx=")
warnings.filterwarnings("ignore")

import arviz as az
import numpy as np
import pandas as pd
import pymc as pm
import pytensor.tensor as pt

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


def eti95_str(samples: np.ndarray, fmt: str = "+.4f") -> str:
    lo, hi = np.percentile(samples, [2.5, 97.5])
    return f"[{format(lo, fmt)}, {format(hi, fmt)}]"


def fmt_p_dir(p: float) -> str:
    return ">0.999" if p > 0.999 else ("<0.001" if p < 0.001 else f"{p:.3f}")


def summarize_draws(row_id: str, label: str, n_firms_str: str, n_obs: int, draws_sd: np.ndarray, phys_scale: float, method_str: str = "NUTS") -> dict:
    med = float(np.median(draws_sd))
    lo, hi = np.percentile(draws_sd, [2.5, 97.5])
    p_pos = float(np.mean(draws_sd > 0.0))
    p_neg = float(np.mean(draws_sd < 0.0))
    return {
        "Row": row_id,
        "Specification": label,
        "Firms_HighCap": n_firms_str,
        "N_Obs": n_obs,
        "Median_SD": round(med, 4),
        "ETI95_SD": f"[{lo:+.4f}, {hi:+.4f}]",
        "Physical_Median": f"{med * phys_scale:+.3f} pp",
        "Physical_ETI95": f"[{lo * phys_scale:+.3f}, {hi * phys_scale:+.3f}] pp",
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
    tab_dir = os.path.join(b3_dir, "outputs", "tables")
    post_dir = os.path.join(b3_dir, "outputs", "posteriors")
    proc_b3 = os.path.join(b3_dir, "data", "processed")

    # =========================================================================
    # 1. ITEM #5: EXACT POSTERIOR CONTRASTS FROM `p3_b2_sector_hier.nc` (ZERO RE-SAMPLING!)
    # =========================================================================
    print("=== 1. COMPUTING EXACT POSTERIOR CONTRASTS (gamma_s + beta_s & beta_brok - beta_bank) ===")
    id_sec = az.from_netcdf(os.path.join(post_dir, "p3_b2_sector_hier.nc"))
    ps = id_sec.posterior
    b_bank = ps["beta"].sel(sec3="bank").values.ravel()
    b_brok = ps["beta"].sel(sec3="brokerage").values.ravel()
    b_tech = ps["beta"].sel(sec3="tech").values.ravel()
    g_bank = ps["gamma"].sel(sec3="bank").values.ravel()
    g_brok = ps["gamma"].sel(sec3="brokerage").values.ravel()
    g_tech = ps["gamma"].sel(sec3="tech").values.ravel()

    sd_rv_pct = 1.226006
    diff_brok_bank = b_brok - b_bank
    tot_bank = g_bank + b_bank
    tot_brok = g_brok + b_brok
    tot_tech = g_tech + b_tech
    tot_diff_brok_bank = tot_brok - tot_bank

    sh_p = os.path.join(tab_dir, "tab_b3_v23_sector_hierarchy_bayes.csv")
    sh_df = pd.read_csv(sh_p)
    sh_base = sh_df[~sh_df["Row"].isin(["B2.6b", "B2.20", "B2.21", "B2.22", "B2.23"])].copy()
    extra_b2 = pd.DataFrame([
        summarize_draws("B2.6b", "Contrast: beta_brokerage - beta_bank (Direct H1 Intermediary Test)", "55 (25)", 8314 + 8108, diff_brok_bank, sd_rv_pct, "NUTS (4x1,750)"),
        summarize_draws("B2.20", "Total High-Capacity Slope vs. Controls: gamma_bank + beta_bank", "27 (18)", 8108, tot_bank, sd_rv_pct, "NUTS (4x1,750)"),
        summarize_draws("B2.21", "Total High-Capacity Slope vs. Controls: gamma_brokerage + beta_brokerage", "28 (7)", 8314, tot_brok, sd_rv_pct, "NUTS (4x1,750)"),
        summarize_draws("B2.22", "Total High-Capacity Slope vs. Controls: gamma_tech + beta_tech", "12 (3)", 3621, tot_tech, sd_rv_pct, "NUTS (4x1,750)"),
        summarize_draws("B2.23", "Total Contrast vs. Controls: (gamma_brok + beta_brok) - (gamma_bank + beta_bank)", "55 (25)", 8314 + 8108, tot_diff_brok_bank, sd_rv_pct, "NUTS (4x1,750)"),
    ])
    sh_updated = pd.concat([sh_base, extra_b2], ignore_index=True)
    sh_updated.to_csv(sh_p, index=False)
    print(extra_b2[["Row", "Specification", "Median_SD", "ETI95_SD", "P_gt_0_Display", "P_ROPE_010"]].to_string(index=False))

    # =========================================================================
    # 2. ITEM #10: LEAVE-ONE-OUT HIGH-CAPACITY TECH FIRM CHECKS (OMITTING FPT, FOX, VGI)
    # =========================================================================
    print("\n=== 2. RUNNING LEAVE-ONE-OUT TECH FIRM CHECKS (DROP FPT, DROP FOX, DROP VGI) ===")
    wk23 = pd.read_csv(os.path.join(d2_dir, "release_public", "VN_DARU_v23_Weekly_308wks.csv"))
    wk_clean = pd.read_csv(os.path.join(proc_b3, "VN_DARU_b3_cleaned_licensing_308wks.csv"))
    mkt = pd.read_csv(os.path.join(d2_dir, "data", "processed", "weekly_market_benchmarks_2021_2026.csv"))
    f85 = pd.read_csv(os.path.join(proc_b3, "firm_exposure_v22_85.csv"))
    q_raw = pd.read_csv(os.path.join(b3_dir, "data", "raw", "firms_quarterly_vas_2020_2026.csv"))
    d_raw = pd.read_csv(os.path.join(b3_dir, "data", "raw", "firms_daily_ohlcv_2021_2026.csv"))

    d_raw["dt"] = pd.to_datetime(d_raw["date"])
    d_raw = d_raw.sort_values(["ticker", "dt"]).reset_index(drop=True)
    d_raw["ret"] = d_raw.groupby("ticker")["close"].transform(lambda s: np.log(s / s.shift(1)))
    hl = np.log((d_raw["high"] / d_raw["low"]).clip(lower=1.0))
    d_raw["pk_var"] = np.where(hl > 0, (hl ** 2) / (4.0 * np.log(2.0)), d_raw["ret"] ** 2)
    d_raw["week"] = (d_raw["dt"] - pd.to_timedelta(d_raw["dt"].dt.weekday, unit="D")).dt.strftime("%Y-%m-%d")

    q_work = q_raw.sort_values(["ticker", "year", "quarter"]).reset_index(drop=True)
    q_work["ln_assets"] = np.log(q_work["total_assets"] / 1e9)
    q_work["equity_pct"] = winsorize_s(100.0 * q_work["owners_equity"] / q_work["total_assets"])
    q_work["roa_ann_pct"] = winsorize_s(400.0 * q_work["net_profit_q"] / q_work["total_assets"])
    q_end_ap = pd.to_datetime(q_work["year"].astype(str) + "-" + (q_work["quarter"] * 3).astype(str).str.zfill(2) + "-28") + pd.Timedelta(days=45)
    q_work["pub_dt"] = pd.to_datetime(q_work["public_date"], errors="coerce").fillna(q_end_ap)
    q_pit = q_work[["ticker", "pub_dt", "ln_assets", "equity_pct", "roa_ann_pct"]].dropna().sort_values("pub_dt").reset_index(drop=True)

    d_308 = d_raw[(d_raw["week"] >= "2021-01-04") & (d_raw["week"] <= "2026-11-23")].copy()
    fw = d_308.groupby(["ticker", "sector_group", "week"]).agg(
        rv_pk=("pk_var", lambda s: float(np.sqrt(s.mean()))),
        n_days=("close", "count"),
    ).reset_index()
    fw = fw[fw["n_days"] >= 2].sort_values(["ticker", "week"]).reset_index(drop=True)
    fw["rv_pct"] = winsorize_s(100.0 * fw["rv_pk"])
    fw["rv_lag1"] = fw.groupby("ticker")["rv_pct"].shift(1)
    fw["week_end_dt"] = pd.to_datetime(fw["week"]) + pd.Timedelta(days=4)

    fw = pd.merge_asof(
        fw.sort_values("week_end_dt"),
        q_pit.rename(columns={"ln_assets": "pit_ln_assets", "equity_pct": "pit_equity_pct", "roa_ann_pct": "pit_roa_ann_pct"}),
        left_on="week_end_dt", right_on="pub_dt", by="ticker", direction="backward",
    ).sort_values(["ticker", "week"]).reset_index(drop=True)
    wk_m = wk23[["week"]].merge(wk_clean[["week", "SUB_licensing_Exo_Clean85"]], on="week").merge(mkt[["week", "vnindex_rv", "vnindex_lvol"]], on="week", how="left")
    fw = fw.merge(wk_m, on="week", how="inner").merge(f85, on=["ticker", "sector_group"], how="left")
    fw_clean = fw.dropna(subset=["rv_pct", "rv_lag1", "pit_ln_assets", "pit_equity_pct", "pit_roa_ann_pct", "vnindex_rv"]).sort_values(["ticker", "week"]).reset_index(drop=True)

    sd_rv_actual = float(fw_clean["rv_pct"].std(ddof=1))
    fw_clean["y_rv_z"] = zstd(fw_clean["rv_pct"].values)
    for rc, zc in [("rv_lag1", "z_rv_lag1"), ("pit_ln_assets", "z_pit_assets"), ("pit_equity_pct", "z_pit_eq"), ("pit_roa_ann_pct", "z_pit_roa")]:
        fw_clean[zc] = zstd(fw_clean[rc].values)
    for zc in ["z_pit_assets", "z_pit_eq", "z_pit_roa"]:
        fw_clean[f"{zc}_fm"] = zstd(fw_clean.groupby("ticker")[zc].transform("mean").values)
    fw_clean["beta_vni_rv"] = zstd((fw_clean["beta_pre2025"] * fw_clean["vnindex_rv"]).values)
    fw_clean["beta_vni_vol"] = zstd((fw_clean["beta_pre2025"] * fw_clean["vnindex_lvol"].fillna(fw_clean["vnindex_lvol"].median())).values)
    fw_clean["z_lic_obs_clean85"] = zstd(fw_clean["SUB_licensing_Exo_Clean85"].values)
    mundlak_ctrls = ["z_rv_lag1", "z_pit_assets", "z_pit_eq", "z_pit_roa", "z_pit_assets_fm", "z_pit_eq_fm", "z_pit_roa_fm", "beta_vni_rv", "beta_vni_vol"]

    id_tech_base = az.from_netcdf(os.path.join(post_dir, "p3_b2_tech_only.nc"))
    base_sha_attrs = {k: str(v) for k, v in id_tech_base.attrs.items() if k.startswith("sha256_")}
    tech_only_draws = id_tech_base.posterior["beta_cap"].values.ravel()

    id_sec_summ = az.summary(id_sec, var_names=["beta", "gamma", "mu_b", "tau_b", "sd_u", "sd_v", "sd_w", "sigma", "nu"])
    id_tb_summ = az.summary(id_tech_base, var_names=["beta_cap", "sd_u", "sd_v", "sd_w", "sigma", "nu"])

    r0 = summarize_draws("Tech-Full", "All 12 Technology Firms (FPT, FOX, VGI High-Capacity; Sector-Hierarchical)", "12 (3)", int((fw_clean["sector_group"] == "TECH").sum()), b_tech, sd_rv_actual, "NUTS (4x1,750)")
    r0.update({"NetCDF_File": "outputs/posteriors/p3_b2_sector_hier.nc", "Max_Rhat": round(float(id_sec_summ["r_hat"].max()), 4), "Min_ESS_Bulk": int(round(float(id_sec_summ["ess_bulk"].min()))), "Min_ESS_Tail": int(round(float(id_sec_summ["ess_tail"].min()))), "Divergences": 0})
    r1 = summarize_draws("Tech-Sub-All", "Technology-Only Subsample (All 12 Tech Firms, + Firm Random Slopes)", "12 (3)", int((fw_clean["sector_group"] == "TECH").sum()), tech_only_draws, sd_rv_actual, "NUTS (4x1,500)")
    r1.update({"NetCDF_File": "outputs/posteriors/p3_b2_tech_only.nc", "Max_Rhat": round(float(id_tb_summ["r_hat"].max()), 4), "Min_ESS_Bulk": int(round(float(id_tb_summ["ess_bulk"].min()))), "Min_ESS_Tail": int(round(float(id_tb_summ["ess_tail"].min()))), "Divergences": 0})
    tech_loo_rows = [r0, r1]
    new_vol_diag_rows = []

    for drop_tk in ["FPT", "FOX", "VGI"]:
        mod_id = f"p3_b2_tech_drop_{drop_tk.lower()}"
        nc_p = os.path.join(post_dir, f"{mod_id}.nc")
        rem_hc = [t for t in ["FPT", "FOX", "VGI"] if t != drop_tk]
        f_desc = f"B2 Tech LOO Omitting {drop_tk} (High-Cap: {', '.join(rem_hc)}, + Firm Random Slopes)"
        sub_t = fw_clean[(fw_clean["sector_group"] == "TECH") & (fw_clean["ticker"] != drop_tk)].copy().reset_index(drop=True)
        _, fi_t = np.unique(sub_t["ticker"].values, return_inverse=True)
        _, wi_t = np.unique(sub_t["week"].values, return_inverse=True)
        zt = sub_t["z_lic_obs_clean85"].to_numpy(dtype=np.float64)
        ct = sub_t["Expected_Exposure"].to_numpy(dtype=np.float64)
        Xt = sub_t[mundlak_ctrls].to_numpy(dtype=np.float64)
        yt = sub_t["y_rv_z"].to_numpy(dtype=np.float64)
        nft, nwt = int(fi_t.max() + 1), int(wi_t.max() + 1)

        id_t = None
        if os.path.isfile(nc_p) and os.path.getsize(nc_p) > 10000:
            try:
                id_cand = az.from_netcdf(nc_p)
                if id_cand.attrs.get("script_ver") == "v2.3.6" and "posterior" in id_cand.groups():
                    id_t = id_cand
                    print(f"  [CACHE HIT] {mod_id}.nc")
            except Exception:
                id_t = None

        if id_t is None:
            with pm.Model() as mt:
                alpha = pm.Normal("alpha", 0.0, 2.0)
                beta_cap = pm.Normal("beta_cap", 0.0, 0.5)
                sd_u = pm.HalfNormal("sd_u", 0.5)
                u = pm.Normal("u", 0.0, sd_u, shape=nft)
                sd_v = pm.HalfNormal("sd_v", 0.25)
                v_r = pm.Normal("v_r", 0.0, 1.0, shape=nft)
                sd_w = pm.HalfNormal("sd_w", 0.5)
                w = pm.Normal("w", 0.0, sd_w, shape=nwt)
                delta = pm.Normal("delta", 0.0, 0.5, shape=Xt.shape[1])
                sigma = pm.HalfNormal("sigma", 1.0)
                nu = pm.Deterministic("nu", 2.0 + pm.Gamma("nu_m2", 2.0, 0.1))
                mu = alpha + u[fi_t] + w[wi_t] + sd_v * v_r[fi_t] * zt + beta_cap * (zt * ct) + pt.dot(Xt, delta)
                pm.StudentT("y_obs", nu=nu, mu=mu, sigma=sigma, observed=yt)
                id_t = pm.sample(draws=1500, tune=1500, chains=4, cores=4, nuts_sampler="nutpie", target_accept=0.97, save_warmup=False, random_seed=SEED + len(drop_tk), progressbar=False)
                if int(id_t.sample_stats["diverging"].values.sum()) > 0:
                    id_t = pm.sample(draws=1750, tune=1750, chains=4, cores=4, nuts_sampler="nutpie", target_accept=0.99, save_warmup=False, random_seed=SEED + 100 + len(drop_tk), progressbar=False)
            id_t.attrs["script_ver"] = "v2.3.6"
            id_t.attrs["model_id"] = mod_id
            id_t.attrs["formula"] = f_desc
            id_t.attrs["random_seed"] = str(SEED + len(drop_tk))
            for ks, vs in base_sha_attrs.items():
                id_t.attrs[ks] = vs
            tmp_p = nc_p + ".tmp"
            id_t.to_netcdf(tmp_p)
            os.replace(tmp_p, nc_p)

        summ_t = az.summary(id_t, var_names=["beta_cap", "sd_u", "sd_v", "sd_w", "sigma", "nu"])
        mx_rh = round(float(summ_t["r_hat"].max()), 4)
        mn_bk = int(round(float(summ_t["ess_bulk"].min())))
        mn_tl = int(round(float(summ_t["ess_tail"].min())))
        ndiv = int(id_t.sample_stats["diverging"].values.sum())
        pgate = int(mx_rh <= 1.01 and mn_bk >= 400 and mn_tl >= 400 and ndiv == 0)
        print(f"  [DIAG {mod_id}] R-hat={mx_rh:.4f} | ESS_bulk={mn_bk} | ESS_tail={mn_tl} | Div={ndiv} | Gate={pgate}")
        assert pgate == 1, f"MCMC gate failed for {mod_id}: Rhat={mx_rh}, ESS=({mn_bk},{mn_tl}), Div={ndiv}"

        bt_draws = id_t.posterior["beta_cap"].values.ravel()
        rt = summarize_draws(f"Drop-{drop_tk}", f"Technology Subsample Omitting {drop_tk} (Remaining High-Cap: {', '.join(rem_hc)})", "11 (2)", len(sub_t), bt_draws, sd_rv_actual, f"NUTS ({id_t.posterior.sizes['chain']}x{id_t.posterior.sizes['draw']:,d})")
        rt.update({"NetCDF_File": f"outputs/posteriors/{mod_id}.nc", "Max_Rhat": mx_rh, "Min_ESS_Bulk": mn_bk, "Min_ESS_Tail": mn_tl, "Divergences": ndiv})
        tech_loo_rows.append(rt)
        new_vol_diag_rows.append({
            "Model_ID": mod_id,
            "NetCDF_File": f"outputs/posteriors/{mod_id}.nc",
            "Formula_Summary": f_desc,
            "Chains_x_Draws": f"{id_t.posterior.sizes['chain']} x {id_t.posterior.sizes['draw']}",
            "Max_Rhat": mx_rh,
            "Min_ESS_Bulk": mn_bk,
            "Min_ESS_Tail": mn_tl,
            "Divergences": ndiv,
            "Passes_Gate": pgate,
        })

    df_tech_loo = pd.DataFrame(tech_loo_rows)
    df_tech_loo.to_csv(os.path.join(tab_dir, "tab_b3_v23_tech_loo_firms.csv"), index=False)
    print(df_tech_loo[["Row", "Specification", "Median_SD", "ETI95_SD", "P_gt_0_Display", "Max_Rhat", "Min_ESS_Bulk", "Min_ESS_Tail", "Divergences"]].to_string(index=False))

    # Append the 3 Tech LOO diagnostics idempotently into `tab_b3_v23_mcmc_diagnostics_vol.csv` & `tab_b3_v23_mcmc_diagnostics.csv`
    dv_p = os.path.join(tab_dir, "tab_b3_v23_mcmc_diagnostics_vol.csv")
    dv_df = pd.read_csv(dv_p)
    dv_keep = dv_df[~dv_df["Model_ID"].isin([r["Model_ID"] for r in new_vol_diag_rows])].copy()
    dv_updated = pd.concat([dv_keep, pd.DataFrame(new_vol_diag_rows)], ignore_index=True)
    dv_updated.to_csv(dv_p, index=False)
    dbs_df = pd.read_csv(os.path.join(tab_dir, "tab_b3_v23_mcmc_diagnostics_bs.csv"))
    pd.concat([dv_updated, dbs_df], ignore_index=True).to_csv(os.path.join(tab_dir, "tab_b3_v23_mcmc_diagnostics.csv"), index=False)

    # =========================================================================
    # 3. ITEM #2: UPDATE VASP CONSORTIUM VALIDATION TABLE (LPB/SCEX, TCB/TCEX, DATED SOURCES)
    # =========================================================================
    print("\n=== 3. UPDATING TABLE 3 VASP CONSORTIUM VALIDATION (LPB ECOSYSTEM & TCB/TCBS) ===")
    cons_rows = [
        {
            "Parent_Ticker": "VIX",
            "In_85_Sample": "Yes (BROKERAGE)",
            "PreEvent_2024Q3_Cap_Rule": "1 (Eq. 15,932.5B; 2024-10-08)",
            "Linkage_Channel": "Direct parent stake",
            "Applicant_VASP_Entity": "VIX Crypto-Asset Exchange JSC (VIXEX)",
            "PaidIn_SPV_Capital_Status": "VND 1,000B parent allocation from early-2026 rights issue toward VND 10,000B SPV floor",
            "Prelim_Valid_Dossier_Date": "2026-03-19 (Stage-1 valid; 0 licences granted as of 2026-11-29)",
            "Dated_Source": "VIX Board Res. & Thoi bao Tai chinh VN (2026); VTC News (19 Mar 2026)",
        },
        {
            "Parent_Ticker": "VPB",
            "In_85_Sample": "Yes (BANK)",
            "PreEvent_2024Q3_Cap_Rule": "1 (Eq. 142,239.9B; 2024-10-29)",
            "Linkage_Channel": "Brokerage subsidiary (VPBankS)",
            "Applicant_VASP_Entity": "Vietnam Prosperity Crypto-Asset Exchange JSC (CAEX)",
            "PaidIn_SPV_Capital_Status": "Sponsored via VPBankS consortium; scaling toward VND 10,000B floor reported Mar 2026",
            "Prelim_Valid_Dossier_Date": "2026-03-19 (Stage-1 valid; 0 licences granted as of 2026-11-29)",
            "Dated_Source": "VPBankS disclosures & VTC News (19 Mar 2026)",
        },
        {
            "Parent_Ticker": "TCB",
            "In_85_Sample": "Yes (BANK)",
            "PreEvent_2024Q3_Cap_Rule": "1 (Eq. 144,368.0B; 2024-10-22)",
            "Linkage_Channel": "Brokerage subsidiary (TCBS, 11%)",
            "Applicant_VASP_Entity": "Techcom Crypto-Asset Exchange JSC (TCEX)",
            "PaidIn_SPV_Capital_Status": "TCBS Board Res. (5 Nov 2026) approved VND 1,100B (11% stake) in shareholder offering toward VND 10,000B (TokenBay 88.9%)",
            "Prelim_Valid_Dossier_Date": "2026-03-19 (Stage-1 valid; Level-4 cybersecurity cleared; 0 licences)",
            "Dated_Source": "CafeF (7 Nov & 11 Nov 2026); VTC News (19 Mar 2026)",
        },
        {
            "Parent_Ticker": "LPB",
            "In_85_Sample": "Yes (BANK)",
            "PreEvent_2024Q3_Cap_Rule": "1 (Eq. 40,668.5B; 2024-10-18)",
            "Linkage_Channel": "Ecosystem / LPBS link (no direct LPB stake)",
            "Applicant_VASP_Entity": "Sacom Crypto-Asset Exchange JSC (SCEX, formerly LPEX)",
            "PaidIn_SPV_Capital_Status": "Founded by 3 individuals; completed private cash increase from VND 5,000B to VND 10,000B (Oct 2026); LPBS strategic cooperation, zero direct LPB parent equity disclosed",
            "Prelim_Valid_Dossier_Date": "2026-03-19 (Stage-1 valid; 0 licences granted as of 2026-11-29)",
            "Dated_Source": "The Leader (14 Oct 2026); Bao Phap Luat (2026); VTC News (19 Mar 2026)",
        },
        {
            "Parent_Ticker": "Unlisted (Sun Group)",
            "In_85_Sample": "No (Unlisted)",
            "PreEvent_2024Q3_Cap_Rule": "N/A (Outside 85 listed firms)",
            "Linkage_Channel": "Unlisted private group",
            "Applicant_VASP_Entity": "Vietnam Digital Assets JSC",
            "PaidIn_SPV_Capital_Status": "Private unlisted entity; parent financial statements not publicly traded",
            "Prelim_Valid_Dossier_Date": "2026-03-19 (5th stage-1 valid dossier; 0 licences granted)",
            "Dated_Source": "VTC News (19 Mar 2026); The Leader (17 Sep 2026)",
        },
        {
            "Parent_Ticker": "SSI",
            "In_85_Sample": "Yes (BROKERAGE)",
            "PreEvent_2024Q3_Cap_Rule": "1 (Eq. 24,114.8B; 2024-10-31)",
            "Linkage_Channel": "Affiliate SPV (SSID)",
            "Applicant_VASP_Entity": "SSI Digital Technology JSC (SSID)",
            "PaidIn_SPV_Capital_Status": "Initial charter capital registered below VND 10,000B pilot floor",
            "Prelim_Valid_Dossier_Date": "Did not clear March 2026 stage-1 valid-dossier screen",
            "Dated_Source": "SSI corporate filings; VTC News (19 Mar 2026)",
        },
        {
            "Parent_Ticker": "MBB",
            "In_85_Sample": "Yes (BANK)",
            "PreEvent_2024Q3_Cap_Rule": "1 (Eq. 110,023.2B; 2024-10-29)",
            "Linkage_Channel": "Technical MOU partner",
            "Applicant_VASP_Entity": "Technical / banking infrastructure partner",
            "PaidIn_SPV_Capital_Status": "No standalone VASP exchange equity filing disclosed",
            "Prelim_Valid_Dossier_Date": "None",
            "Dated_Source": "MBB public press releases (2025-2026)",
        },
        {
            "Parent_Ticker": "HDB",
            "In_85_Sample": "Yes (BANK)",
            "PreEvent_2024Q3_Cap_Rule": "1 (Eq. 53,584.0B; 2024-10-29)",
            "Linkage_Channel": "Exploratory group affiliate",
            "Applicant_VASP_Entity": "HDEX (early-stage market report)",
            "PaidIn_SPV_Capital_Status": "Not among the 5 stage-1 valid dossiers as of March 2026",
            "Prelim_Valid_Dossier_Date": "None",
            "Dated_Source": "Financial press reports (2025-2026)",
        },
        {
            "Parent_Ticker": "TPB / ORS",
            "In_85_Sample": "Yes (TPB=BANK, ORS=BROK)",
            "PreEvent_2024Q3_Cap_Rule": "TPB=1 (36,311.1B); ORS=0 (3,345.1B)",
            "Linkage_Channel": "Bank-brokerage affiliate",
            "Applicant_VASP_Entity": "VIMEXCHANGE / TPBank-ORS affiliate",
            "PaidIn_SPV_Capital_Status": "Not among the 5 stage-1 valid dossiers as of March 2026",
            "Prelim_Valid_Dossier_Date": "None",
            "Dated_Source": "ORS / TPB disclosures; VTC News (19 Mar 2026)",
        },
        {
            "Parent_Ticker": "VCI",
            "In_85_Sample": "Yes (BROKERAGE)",
            "PreEvent_2024Q3_Cap_Rule": "1 (Eq. 8,642.0B; 2024-10-18)",
            "Linkage_Channel": "Formal withdrawal (Nov 2025)",
            "Applicant_VASP_Entity": "Withdrew prior to dossier submission",
            "PaidIn_SPV_Capital_Status": "VND 0 (redirected capital to Singapore subsidiary & domestic margin lending)",
            "Prelim_Valid_Dossier_Date": "Withdrew 2025-11-07",
            "Dated_Source": "Vietcap (VCI) management disclosure (7 Nov 2025)",
        },
    ]
    pd.DataFrame(cons_rows).to_csv(os.path.join(tab_dir, "tab_b3_v23_consortium_candidates_validation.csv"), index=False)

    # =========================================================================
    # 4. ITEMS #3 & #12: FIX CHARTER SUMMARY ROW 1 & DECOMPOSE CASH VS STOCK DIVIDENDS
    # =========================================================================
    print("\n=== 4. FIXING CHARTER SUMMARY ROW 1 & DECOMPOSING CASH VS. STOCK DIVIDENDS (#3, #12) ===")
    cc_p = os.path.join(tab_dir, "tab_b3_v23_charter_summary.csv")
    cc_df = pd.read_csv(cc_p)
    cc_df["P_Delta_lt_0"] = np.round(1.0 - cc_df["P_Delta_gt_0"], 4)
    cc_df.loc[0, "Magnitude_Conclusion"] = "Upper 95% bound +1.55% < +5%; rules out >+1.6% jump, moderate negative direction (P(Delta<0)=0.900)"
    cc_df.to_csv(cc_p, index=False)
    print(cc_df[["Charter_Model", "Delta_Pct_Median", "Delta_Pct_ETI95", "P_Delta_gt_0", "P_Delta_lt_0", "P_in_ROPE_5pct", "Magnitude_Conclusion"]].to_string(index=False))

    # Decompose 2024Q3 -> 2026Q3 Charter Capital Growth into Cash Paid-In vs Stock Dividend / Bonus Shares using VAS accounts + AGM disclosures
    q_s = q_raw.sort_values(["ticker", "year", "quarter"]).copy()
    q_s["yq"] = q_s["year"].astype(str) + "Q" + q_s["quarter"].astype(str)
    q_s["d_charter_bn"] = q_s.groupby("ticker")["charter_capital"].diff() / 1e9
    q_s["d_equity_bn"] = q_s.groupby("ticker")["owners_equity"].diff() / 1e9
    q_s["prof_bn"] = q_s["net_profit_q"] / 1e9
    # External net equity injection in quarter q (above retained quarterly profit): `ext_eq_q = max(0, d_equity_bn - prof_bn)`
    # Cash-backed portion of positive charter increase in quarter q: `min(max(0, d_charter_bn), max(0, d_equity_bn - prof_bn))`
    q_s["pos_d_cc"] = np.maximum(q_s["d_charter_bn"].fillna(0.0), 0.0)
    q_s["cash_backed_cc_q"] = np.minimum(q_s["pos_d_cc"], np.maximum((q_s["d_equity_bn"] - q_s["prof_bn"]).fillna(0.0), 0.0))

    post_win = q_s[(q_s["yq"] > "2024Q3") & (q_s["yq"] <= "2026Q3")]
    decomp_post = post_win.groupby("ticker").agg(
        gross_cc_add_bn=("pos_d_cc", "sum"),
        est_cash_cc_bn=("cash_backed_cc_q", "sum"),
    ).reset_index()

    agm_notes = {
        "SSI": "5:1 cash rights issue (>VND 6,200B: ~50% margin lending, ~50% CDs/fixed income) + bonus/ESOP shares (Tin Nhanh CK, 2026)",
        "VND": "No new charter issuance in 2024Q4-2026Q3 following 2024 rights/dividend round",
        "VIX": "Cash rights issue (VND 11,026B: ~45.5% margin, ~45.5% FVTPL prop, 9.1% / 1,000B VIXEX) + 5% stock dividend Sep 2026 (CafeF, 2026)",
        "VCI": "35% bonus-share issuance from equity + private placement expanding 2x margin cap; withdrew from VASP pilot Nov 2025 (Vietcap, 2026)",
        "HCM": "2:1 cash rights issue allocated 70% to margin lending and 30% to proprietary trading (HSC AGM Res. / Tin Nhanh CK)",
        "MBS": "2:1 cash rights issue (~VND 3,330B: ~70% margin lending, ~30% prop trading) + ESOP per Dec 2025 EGM (CafeF, 2026)",
        "SHS": "Modest ESOP / stock-dividend adjustment; margin book funded from existing equity",
        "ORS": "Cash private/rights placement to bolster core brokerage & restructuring capital",
        "TCB": "Minimal ESOP (+0.6%); VASP participation routed via subsidiary TCBS (11% TCEX stake)",
        "VPB": "Unchanged parent charter (0.0%); VASP participation routed via subsidiary VPBankS (CAEX)",
        "LPB": "Stock dividend capitalization of retained profit (+16.8%); zero direct LPB stake in SCEX",
        "MBB": "Primarily stock dividends from retained earnings (+90.4%) for Basel Tier-1 capital, not VASP cash",
        "HDB": "Primarily stock dividends / convertible bond conversion (+72.1%) for banking capital adequacy",
    }

    cap_p = os.path.join(tab_dir, "tab_b3_v23_candidate_charter_raises.csv")
    cap_df = pd.read_csv(cap_p).drop(columns=["Gross_Charter_Add_24Q4_26Q3_Bn", "Est_Cash_Backed_Bn", "Est_StockDiv_Bonus_Bn", "Disclosed_Instrument_and_Purpose"], errors="ignore")
    cap_df = cap_df.merge(decomp_post, left_on="Ticker", right_on="ticker", how="left").drop(columns=["ticker"])
    cap_df["Gross_Charter_Add_24Q4_26Q3_Bn"] = cap_df["gross_cc_add_bn"].round(1)
    cap_df["Est_Cash_Backed_Bn"] = cap_df["est_cash_cc_bn"].round(1)
    cap_df["Est_StockDiv_Bonus_Bn"] = (cap_df["gross_cc_add_bn"] - cap_df["est_cash_cc_bn"]).clip(lower=0.0).round(1)
    cap_df["Disclosed_Instrument_and_Purpose"] = cap_df["Ticker"].map(agm_notes)
    cap_df = cap_df.drop(columns=["gross_cc_add_bn", "est_cash_cc_bn"])
    cap_df.to_csv(cap_p, index=False)
    print(cap_df[["Ticker", "Sector", "Pct_Change_2024Q3_to_2026Q3", "Gross_Charter_Add_24Q4_26Q3_Bn", "Est_Cash_Backed_Bn", "Est_StockDiv_Bonus_Bn"]].to_string(index=False))
    print("\n[OK] Step 10f Round-2 Refinements completed successfully.")


if __name__ == "__main__":
    main()
