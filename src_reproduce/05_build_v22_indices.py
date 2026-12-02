"""
VN-DARU v2.2 — Step 05: Pooled-Rate Headline Index, Shrinkage/Denominator Audits,
Domain-Matched GDELT Benchmark, True Calendar-Month Panel & 200-Draw End-to-End Bootstrap
-----------------------------------------------------------------------------------------
Addresses Referee Critiques A1-A8, C2-C3, F5:
  - A1: Exact 308-week data flow table (3,573,983 sitemap items -> 13,324 + 24,765 candidates -> DARA/DARU).
  - A2: Both centered 13w rolling median (historical) and one-sided `shift(1)` 13w rolling median
        (real-time operational), plus 4-way denominator sensitivity (`tab_v22_denominator_sensitivity.csv`)
        and list of replaced cells within +/-2 weeks of the 16 statutory milestones.
  - A4: Primary headline `VN_DARU` & `VN_DARA` = Pooled physical rate per 10,000 stabilized 10-outlet
        articles normalized to Mean = 100 (zero sparse-outlet leverage inflation!). Retains Capped-Weight BBD
        (`w_i <= 3 * median(w)`) and Variance Shrinkage Toward Cross-Outlet Median SD (`kappa_0 in {0,25,50,100,200}`)
        as robustness (`tab_v22_shrinkage_sensitivity.csv`).
  - A5: Domain-matched `GDELT_Excl10_DARU` from `bq_domain_week_v22.csv`, using the EXACT SAME balanced
        non-10-outlet domain set `D_bal` for both numerator and denominator (`tab_v22_gdelt_domain_matched.csv`).
  - A6: True calendar-month panel (`N = 71` months) aggregated directly from article `pub_date`.
  - A7: 1,000-draw article-level bootstrap median + 95% CIs (`ci95_lo <= boot_median <= ci95_hi`) PLUS
        200-iteration Full End-to-End Story-Cluster Classifier Refit Bootstrap propagating annotation/ML
        uncertainty into H1 `sup-Wald` and H3 portfolio-spread `beta` (`tab_v22_end_to_end_bootstrap_200.csv`).
  - A8: Monthly `DARU / DARA` share with 95% CIs and top divergence weeks (`tab_v22_daru_dara_divergence.csv`).
  - C2 & C3: Uniform `t0` (signing week) and `t1` (subsequent week) ranks across all 16 official instruments
        and dynamic distributed-lag regressions on `newly_opened_q` and `newly_clarified_q`.
"""

import datetime as dt
import hashlib
import json
import math
import os
import re
from itertools import combinations
import numpy as np
import pandas as pd
from scipy import stats
from scipy.sparse import csr_matrix, hstack
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

PAPERS_10 = [
    "BaoChinhPhu", "NhanDan", "CafeF", "VnEconomy", "TinNhanhCK",
    "TuoiTre", "ThanhNien", "DanTri", "VietNamNet", "VTV",
]
FIN_PAPERS_3 = {"CafeF", "VnEconomy", "TinNhanhCK"}
FLAGSHIP_DOMAINS_10 = {
    "baochinhphu.vn", "nhandan.vn", "cafef.vn", "vneconomy.vn", "tinnhanhchungkhoan.vn",
    "tuoitre.vn", "thanhnien.vn", "dantri.com.vn", "vietnamnet.vn", "vtv.vn",
}
GDELT_OUTAGE_WEEKS = {"2025-06-16", "2025-06-23"}


def nw_auto_lag(n: int) -> int:
    return max(1, int(math.floor(4.0 * ((n / 100.0) ** (2.0 / 9.0)))))


def ols_hac(y: np.ndarray, X: np.ndarray, maxlags: int | None = None):
    n, k = X.shape
    if maxlags is None:
        maxlags = nw_auto_lag(n)
    beta, _, _, _ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    XtX_inv = np.linalg.inv(X.T @ X)
    Xu = X * resid[:, None]
    S = Xu.T @ Xu
    for lag in range(1, maxlags + 1):
        w = 1.0 - lag / (maxlags + 1.0)
        G = Xu[lag:].T @ Xu[:-lag]
        S += w * (G + G.T)
    cov = XtX_inv @ S @ XtX_inv * (n / max(1, n - k))
    se = np.sqrt(np.maximum(np.diag(cov), 1e-16))
    z = beta / se
    pvals = 2.0 * (1.0 - stats.norm.cdf(np.abs(z)))
    return beta, se, z, pvals


def zstd(v) -> np.ndarray:
    a = np.asarray(v, dtype=float)
    s = np.std(a, ddof=1)
    return (a - np.mean(a)) / (s if s > 0 else 1.0)


def eval_h1_h3_metrics(idx_daru: np.ndarray, idx_lic_exo: np.ndarray, mkt_df: pd.DataFrame) -> tuple[float, float, float]:
    """Computes H1 Andrews unknown-break sup-Wald F on idx_daru and H3 2025-26 spread beta on idx_lic_exo."""
    T = len(idx_daru)
    trim = int(round(0.15 * T))
    yz = zstd(idx_daru)
    max_f = 0.0
    for cut in range(trim, T - trim):
        d_post = (np.arange(T) >= cut).astype(float)
        _, _, z, _ = ols_hac(yz, np.column_stack([np.ones(T), d_post]))
        max_f = max(max_f, float(z[1] ** 2))

    tmp = mkt_df.copy()
    tmp["lic_x"] = idx_lic_exo
    tmp["sp"] = tmp["broker_rv"] - tmp["ctrl_rv"]
    tmp["sp_lag1"] = tmp["sp"].shift(1)
    s25 = tmp[(tmp["week"] >= "2025-01-06")].dropna(subset=["sp", "sp_lag1", "btc_rv_cc", "lic_x"]).copy()
    ysp = zstd(s25["sp"].values)
    Xsp = np.column_stack([
        np.ones(len(s25)),
        zstd(s25["lic_x"].values),
        zstd(s25["sp_lag1"].values),
        zstd(s25["btc_rv_cc"].values),
    ])
    bsp, sesp, _, _ = ols_hac(ysp, Xsp)
    return round(max_f, 2), round(float(bsp[1]), 3), round(float(sesp[1]), 3)


def pooled_rate_index(count_mat: np.ndarray, denom_mat: np.ndarray, valid_mask: np.ndarray | None = None):
    """Primary v2.2 index: pooled rate per 10,000 stabilized articles normalized to Mean = 100."""
    if valid_mask is not None:
        num = np.sum(count_mat * valid_mask, axis=1)
        den = np.sum(denom_mat * valid_mask, axis=1)
    else:
        num = np.sum(count_mat, axis=1)
        den = np.sum(denom_mat, axis=1)
    rate_10k = 10000.0 * num / np.maximum(den, 1.0)
    mu = float(np.mean(rate_10k))
    idx_100 = (100.0 * rate_10k / mu) if mu > 0 else np.zeros_like(rate_10k)
    return idx_100, rate_10k, mu


def variance_shrunk_bbd(count_mat: np.ndarray, denom_mat: np.ndarray, pos_totals: np.ndarray, kappa0: float = 50.0, cap_mult: float | None = None):
    """BBD outlet-standardized index with variance shrinkage toward cross-outlet median SD (`kappa0`) or weight cap (`cap_mult`)."""
    shares = 10000.0 * count_mat / np.maximum(denom_mat, 1.0)
    raw_sds = np.std(shares, axis=0, ddof=1)
    pos_sds = raw_sds[raw_sds > 1e-6]
    med_sd = float(np.median(pos_sds)) if len(pos_sds) > 0 else 1.0

    if cap_mult is not None:
        raw_inv_sd = 1.0 / np.maximum(raw_sds, 1e-6)
        med_inv = float(np.median(raw_inv_sd))
        eff_inv_sd = np.minimum(raw_inv_sd, cap_mult * med_inv)
        eff_sds = 1.0 / np.maximum(eff_inv_sd, 1e-6)
    else:
        w_sh = kappa0 / (kappa0 + np.maximum(pos_totals, 0.0)) if kappa0 > 0 else np.zeros_like(raw_sds)
        eff_sds = (1.0 - w_sh) * np.maximum(raw_sds, 1e-6) + w_sh * med_sd

    norm_mat = shares / eff_sds[None, :]
    avg_norm = np.mean(norm_mat, axis=1)
    mu = float(np.mean(avg_norm))
    idx_100 = (100.0 * avg_norm / mu) if mu > 0 else np.zeros_like(avg_norm)
    return idx_100, raw_sds, eff_sds, mu


def main():
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    proc_dir = os.path.join(base_dir, "data", "processed")
    raw_dir = os.path.join(base_dir, "data", "raw")
    out_tab = os.path.join(base_dir, "outputs", "tables")
    rel_dir = os.path.join(base_dir, "release_public")
    os.makedirs(out_tab, exist_ok=True)
    os.makedirs(rel_dir, exist_ok=True)

    corp = pd.read_csv(os.path.join(proc_dir, "corpus_v22_calibrated.csv"), low_memory=False)
    sm_tot = pd.read_csv(os.path.join(raw_dir, "sitemap_paper_weekly_totals.csv"))
    bq_mac = pd.read_csv(raw_dir + "/bq_vn_weekly_macro.csv")
    bq_dom = pd.read_csv(os.path.join(raw_dir, "bq_domain_week_v22.csv"))
    open_q = pd.read_csv(os.path.join(proc_dir, "open_questions_weekly_v22.csv"))
    stat_ev = pd.read_csv(os.path.join(out_tab, "tab_statutory_calendar_official.csv"))
    mkt_bench = pd.read_csv(os.path.join(proc_dir, "weekly_market_benchmarks_2021_2026.csv"))

    # Strictly 308 complete ISO weeks (2021-01-04 .. 2026-11-23)
    grid = pd.date_range("2021-01-04", "2026-11-23", freq="W-MON").strftime("%Y-%m-%d").tolist()
    T = len(grid)
    assert T == 308
    wk_idx_map = {w: i for i, w in enumerate(grid)}

    wk = pd.DataFrame({"week": grid})
    wk = wk.merge(sm_tot, on="week", how="left").merge(bq_mac, on="week", how="left").merge(open_q, on="week", how="left")
    mkt_308 = pd.DataFrame({"week": grid}).merge(mkt_bench, on="week", how="left")

    # =========================================================================
    # A1: Exact 308-Week Data Flow Verification
    # =========================================================================
    tot_sitemap_308 = int(wk[[f"tot_{p}" for p in PAPERS_10]].sum().sum())
    sm10 = corp[(corp["in_sitemap_10"] == True) & (corp["week"].isin(wk_idx_map))].copy()
    non10_all = corp[(corp["in_sitemap_10"] == False) & (corp["week"].isin(wk_idx_map))].copy()

    sm10["w_i"] = sm10["week"].map(wk_idx_map).astype(int)
    p_idx_map = {p: j for j, p in enumerate(PAPERS_10)}
    sm10["p_j"] = sm10["sitemap_paper"].map(p_idx_map).astype(int)
    u_mask = (sm10["is_unique_paper_story_week"].values == 1)

    def build_mat(val_arr: np.ndarray, dedup: bool = True) -> np.ndarray:
        mat = np.zeros((T, len(PAPERS_10)))
        sub_v = val_arr * (u_mask.astype(float) if dedup else 1.0)
        np.add.at(mat, (sm10["w_i"].values, sm10["p_j"].values), sub_v)
        return mat

    mat_dara = build_mat(sm10["pred_2_is_vn_reg"].values, dedup=True)
    mat_daru = build_mat(sm10["pred_3_is_vn_strict_u"].values, dedup=True)
    mat_daru_prob = build_mat(sm10["prob_3_is_vn_strict_u"].values, dedup=True)
    mat_daru_ts = build_mat(sm10["prob_vn_u_titleslug"].values, dedup=True)
    mat_daru_fb = build_mat(sm10["pred_3_is_vn_strict_u"].values * (sm10["content_tier"].values == "full_body"), dedup=True)

    mat_lic = build_mat(sm10["pred_4a_sub_lic"].values, dedup=True)
    mat_lic_exo = build_mat(sm10["pred_4a_sub_lic"].values * (1 - sm10["mentions_sample_firm"].values), dedup=True)
    mat_lic_u_exo = build_mat(
        sm10["pred_4a_sub_lic"].values * sm10["pred_3_is_vn_strict_u"].values * (1 - sm10["mentions_sample_firm"].values),
        dedup=True,
    )
    mat_aml = build_mat(sm10["pred_4b_sub_aml"].values, dedup=True)
    mat_tax = build_mat(sm10["pred_4c_sub_tax"].values, dedup=True)
    mat_prop = build_mat(sm10["pred_4d_sub_prop"].values, dedup=True)
    mat_creating = build_mat(sm10["pred_5a_creating"].values * (1 - sm10["mentions_sample_firm"].values), dedup=True)
    mat_resolving = build_mat(sm10["pred_5b_resolving"].values * (1 - sm10["mentions_sample_firm"].values), dedup=True)
    mat_da_att = build_mat(np.ones(len(sm10)), dedup=True)
    mat_fgn_reg = build_mat(sm10["is_foreign_reg"].values, dedup=True)

    df_flow = pd.DataFrame([
        {"Stage": "1. Sitemap article URLs across selected panel of 10 national outlets (308 complete weeks)", "Count": tot_sitemap_308},
        {"Stage": "2. Candidate digital-asset URLs passing slug filter (10 national outlets, 308 weeks)", "Count": int(len(sm10))},
        {"Stage": "3. Supplemental non-10-outlet candidate URLs from GDELT v2 GKG (308 weeks)", "Count": int(len(non10_all))},
        {"Stage": "4. Total candidate corpus scored by calibrated multi-task classifier (308 weeks)", "Count": int(len(corp))},
        {"Stage": "5. Deduplicated outlet-week domestic regulatory attention stories (VN-DARA, 10 outlets)", "Count": int(mat_dara.sum())},
        {"Stage": "6. Deduplicated outlet-week strict domestic policy uncertainty stories (VN-DARU, 10 outlets)", "Count": int(mat_daru.sum())},
    ])
    df_flow.to_csv(os.path.join(out_tab, "tab_v22_data_flow_308wks.csv"), index=False)
    print("=== A1: EXACT 308-WEEK DATA FLOW TABLE ===")
    print(df_flow.to_string(index=False))

    # =========================================================================
    # A2: Historical Centered vs Real-Time One-Sided 13w Median Denominators
    # =========================================================================
    raw_denom = np.zeros((T, len(PAPERS_10)))
    stab_center = np.zeros((T, len(PAPERS_10)))
    stab_onesided = np.zeros((T, len(PAPERS_10)))
    anom_center = np.zeros((T, len(PAPERS_10)), dtype=int)
    anom_onesided = np.zeros((T, len(PAPERS_10)), dtype=int)

    for j, p in enumerate(PAPERS_10):
        s_raw = wk[f"tot_{p}"].astype(float)
        med_c = s_raw.rolling(13, center=True, min_periods=5).median().bfill().ffill()
        med_1s = s_raw.rolling(13, min_periods=5).median().shift(1).bfill().ffill()
        ic = (s_raw < 0.45 * med_c) | (s_raw > 2.00 * med_c)
        i1 = (s_raw < 0.45 * med_1s) | (s_raw > 2.00 * med_1s)
        raw_denom[:, j] = s_raw.values
        stab_center[:, j] = np.where(ic, med_c, s_raw)
        stab_onesided[:, j] = np.where(i1, med_1s, s_raw)
        anom_center[:, j] = ic.astype(int).values
        anom_onesided[:, j] = i1.astype(int).values
        wk[f"denom_stab_{p}"] = np.round(stab_center[:, j], 1)
        wk[f"denom_onesided_{p}"] = np.round(stab_onesided[:, j], 1)

    wk["tot_10papers_stab"] = np.round(stab_center.sum(axis=1), 1)
    wk["tot_10papers_onesided"] = np.round(stab_onesided.sum(axis=1), 1)
    wk["n_anom_paper_denoms"] = anom_center.sum(axis=1)

    # List replaced cells within +/- 2 weeks of any of the 16 official statutory events (A2)
    ev_wks = [dt.date.fromisoformat(w) for w in stat_ev["event_week_t0"].dropna().unique()]
    near_ev_rows = []
    for t_i, w_s in enumerate(grid):
        w_dt = dt.date.fromisoformat(w_s)
        matched_evs = [
            f"{r['document_code']} ({r['promulgation_date']})"
            for _, r in stat_ev.iterrows()
            if abs((w_dt - dt.date.fromisoformat(r["event_week_t0"])).days) <= 14
        ]
        if not matched_evs:
            continue
        for j, p in enumerate(PAPERS_10):
            if anom_center[t_i, j] == 1:
                near_ev_rows.append({
                    "week": w_s,
                    "outlet": p,
                    "raw_sitemap_count": int(raw_denom[t_i, j]),
                    "replaced_centered_13w_median": round(float(stab_center[t_i, j]), 1),
                    "replaced_onesided_13w_median": round(float(stab_onesided[t_i, j]), 1),
                    "dara_stories_in_cell": int(mat_dara[t_i, j]),
                    "daru_stories_in_cell": int(mat_daru[t_i, j]),
                    "nearby_statutory_events_pm2w": "; ".join(matched_evs),
                })
    df_near_ev = pd.DataFrame(near_ev_rows)
    df_near_ev.to_csv(os.path.join(out_tab, "tab_v22_replaced_cells_near_events.csv"), index=False)

    # =========================================================================
    # A4: Primary Pooled-Rate Headline Series (`Mean = 100`) & Shrinkage Sensitivity
    # =========================================================================
    vn_daru, rate_daru, mu_rate_daru = pooled_rate_index(mat_daru, stab_center)
    vn_dara, rate_dara, mu_rate_dara = pooled_rate_index(mat_dara, stab_center)
    vn_daru_onesided, _, _ = pooled_rate_index(mat_daru, stab_onesided)
    vn_daru_rawdenom, _, _ = pooled_rate_index(mat_daru, raw_denom)
    vn_daru_drop44, _, _ = pooled_rate_index(mat_daru, stab_center, valid_mask=(1 - anom_center))

    vn_daru_prob, _, _ = pooled_rate_index(mat_daru_prob, stab_center)
    vn_daru_ts, _, _ = pooled_rate_index(mat_daru_ts, stab_center)
    vn_daru_fb, _, _ = pooled_rate_index(mat_daru_fb, stab_center)
    vn_daai, _, _ = pooled_rate_index(mat_da_att, stab_center)

    sub_lic, rate_lic, mu_lic = pooled_rate_index(mat_lic, stab_center)
    sub_lic_exo, rate_lic_exo, mu_lic_exo = pooled_rate_index(mat_lic_exo, stab_center)
    sub_lic_u_exo, rate_lic_u_exo, mu_lic_u_exo = pooled_rate_index(mat_lic_u_exo, stab_center)
    sub_aml, rate_aml, mu_aml = pooled_rate_index(mat_aml, stab_center)
    sub_tax, rate_tax, mu_tax = pooled_rate_index(mat_tax, stab_center)
    sub_prop, rate_prop, mu_prop = pooled_rate_index(mat_prop, stab_center)

    lic_exo_onesided, _, _ = pooled_rate_index(mat_lic_exo, stab_onesided)
    lic_exo_rawdenom, _, _ = pooled_rate_index(mat_lic_exo, raw_denom)
    lic_exo_drop44, _, _ = pooled_rate_index(mat_lic_exo, stab_center, valid_mask=(1 - anom_center))

    # BBD Capped & Variance-Shrinkage Robustness Series (A4)
    bbd_cap3, raw_sds_u, cap3_sds_u, cap3_mu = variance_shrunk_bbd(mat_daru, stab_center, mat_daru.sum(axis=0), cap_mult=3.0)
    bbd_k50, _, k50_sds_u, k50_mu = variance_shrunk_bbd(mat_daru, stab_center, mat_daru.sum(axis=0), kappa0=50.0)

    # Denominator Sensitivity Table (A2)
    top10_base = set(pd.Series(vn_daru, index=grid).nlargest(10).index)
    denom_sens_rows = []
    for lbl, s_u, s_lic in [
        ("1. Baseline Stabilized Denominator (Centered 13w Median, 44 cells replaced)", vn_daru, sub_lic_exo),
        ("2. Real-Time One-Sided 13w Median (`shift(1)`, operational live rule)", vn_daru_onesided, lic_exo_onesided),
        ("3. Raw Unadjusted Sitemap Denominator (0 cells replaced)", vn_daru_rawdenom, lic_exo_rawdenom),
        ("4. Drop All 44 Flagged Outlet-Week Cells (Exclude from num & denom)", vn_daru_drop44, lic_exo_drop44),
    ]:
        t10 = set(pd.Series(s_u, index=grid).nlargest(10).index)
        sup_f, b_h3, se_h3 = eval_h1_h3_metrics(s_u, s_lic, mkt_308)
        denom_sens_rows.append({
            "Denominator_Specification": lbl,
            "Pearson_r_with_Baseline": round(float(stats.pearsonr(vn_daru, s_u)[0]), 4),
            "Top10_Weeks_Overlap": f"{len(top10_base & t10)}/10",
            "H1_supWald_F": sup_f,
            "H3_Spread_Beta": b_h3,
            "H3_HAC_SE": se_h3,
        })
    df_denom_sens = pd.DataFrame(denom_sens_rows)
    df_denom_sens.to_csv(os.path.join(out_tab, "tab_v22_denominator_sensitivity.csv"), index=False)

    # Aggregation & Variance-Shrinkage Sensitivity Table (A4)
    nonfin_idx = [j for j, p in enumerate(PAPERS_10) if p not in FIN_PAPERS_3]
    fin_idx = [j for j, p in enumerate(PAPERS_10) if p in FIN_PAPERS_3]
    vn_daru_nonfin7, _, _ = pooled_rate_index(mat_daru[:, nonfin_idx], stab_center[:, nonfin_idx])
    vn_daru_fin3, _, _ = pooled_rate_index(mat_daru[:, fin_idx], stab_center[:, fin_idx])
    lic_exo_nonfin7, _, _ = pooled_rate_index(mat_lic_exo[:, nonfin_idx], stab_center[:, nonfin_idx])

    med_denoms = np.median(stab_center, axis=0)
    shrink_rows = []
    # Row 1: Primary Pooled Rate
    f_p, b_p, se_p = eval_h1_h3_metrics(vn_daru, sub_lic_exo, mkt_308)
    shrink_rows.append({
        "Aggregation_Scheme": "1. Primary v2.2 Headline: Pooled Rate per 10k Articles (Mean=100)",
        "Pearson_r_with_Primary": 1.000,
        "BaoChinhPhu_1Art_Impact": round(float(100.0 / (np.mean(stab_center.sum(axis=1)) * mu_rate_daru / 10000.0)), 2),
        "DanTri_1Art_Impact": round(float(100.0 / (np.mean(stab_center.sum(axis=1)) * mu_rate_daru / 10000.0)), 2),
        "Max_to_Min_1Art_Ratio": 1.00,
        "H1_supWald_F": f_p,
        "H3_Spread_Beta": b_p,
        "H3_HAC_SE": se_p,
    })

    # Row 2: Capped BBD (`w_i <= 3 * median`)
    lic_cap3, _, _, _ = variance_shrunk_bbd(mat_lic_exo, stab_center, np.maximum(mat_lic_exo.sum(axis=0), 1.0), cap_mult=3.0)
    f_c, b_c, se_c = eval_h1_h3_metrics(bbd_cap3, lic_cap3, mkt_308)
    imp_cap3 = (10000.0 / med_denoms) / cap3_sds_u * (100.0 / (10.0 * cap3_mu))
    shrink_rows.append({
        "Aggregation_Scheme": "2. Capped-Weight BBD (`1/sd_i <= 3 * median(1/sd)`)",
        "Pearson_r_with_Primary": round(float(stats.pearsonr(vn_daru, bbd_cap3)[0]), 3),
        "BaoChinhPhu_1Art_Impact": round(float(imp_cap3[0]), 2),
        "DanTri_1Art_Impact": round(float(imp_cap3[7]), 2),
        "Max_to_Min_1Art_Ratio": round(float(imp_cap3.max() / max(imp_cap3.min(), 1e-6)), 2),
        "H1_supWald_F": f_c,
        "H3_Spread_Beta": b_c,
        "H3_HAC_SE": se_c,
    })

    # Rows 3-7: Variance shrinkage kappa_0 in {0, 25, 50, 100, 200}
    for k0 in [0.0, 25.0, 50.0, 100.0, 200.0]:
        s_k, _, eff_s, mu_k = variance_shrunk_bbd(mat_daru, stab_center, np.maximum(mat_daru.sum(axis=0), 1.0), kappa0=k0)
        l_k, _, _, _ = variance_shrunk_bbd(mat_lic_exo, stab_center, np.maximum(mat_lic_exo.sum(axis=0), 1.0), kappa0=k0)
        fk, bk, sek = eval_h1_h3_metrics(s_k, l_k, mkt_308)
        imp_k = (10000.0 / med_denoms) / eff_s * (100.0 / (10.0 * mu_k))
        shrink_rows.append({
            "Aggregation_Scheme": f"Variance Shrinkage Toward Cross-Outlet Median SD (kappa_0 = {int(k0)})",
            "Pearson_r_with_Primary": round(float(stats.pearsonr(vn_daru, s_k)[0]), 3),
            "BaoChinhPhu_1Art_Impact": round(float(imp_k[0]), 2),
            "DanTri_1Art_Impact": round(float(imp_k[7]), 2),
            "Max_to_Min_1Art_Ratio": round(float(imp_k.max() / max(imp_k.min(), 1e-6)), 2),
            "H1_supWald_F": fk,
            "H3_Spread_Beta": bk,
            "H3_HAC_SE": sek,
        })

    # Row 8: Drop all 3 financial newspapers (7 general/official outlets pooled rate)
    fn7, bn7, sen7 = eval_h1_h3_metrics(vn_daru_nonfin7, lic_exo_nonfin7, mkt_308)
    shrink_rows.append({
        "Aggregation_Scheme": "8. Non-Financial 7 Outlets Only (Drop CafeF, VnEconomy, TinNhanhCK)",
        "Pearson_r_with_Primary": round(float(stats.pearsonr(vn_daru, vn_daru_nonfin7)[0]), 3),
        "BaoChinhPhu_1Art_Impact": np.nan,
        "DanTri_1Art_Impact": np.nan,
        "Max_to_Min_1Art_Ratio": 1.00,
        "H1_supWald_F": fn7,
        "H3_Spread_Beta": bn7,
        "H3_HAC_SE": sen7,
    })
    df_shrink = pd.DataFrame(shrink_rows)
    df_shrink.to_csv(os.path.join(out_tab, "tab_v22_shrinkage_sensitivity.csv"), index=False)
    print("\n=== A4: POOLED-RATE HEADLINE vs BBD CAP & VARIANCE-SHRINKAGE SENSITIVITY ===")
    print(df_shrink.to_string(index=False))

    # Outlet diagnostic table
    out_w_rows = []
    tot_mean_wk = float(np.mean(stab_center.sum(axis=1)))
    pooled_1art_pts = 100.0 / max(tot_mean_wk * mu_rate_daru / 10000.0, 1e-6)
    imp_unsh = (10000.0 / med_denoms) / np.maximum(raw_sds_u, 1e-6)
    for j, p in enumerate(PAPERS_10):
        out_w_rows.append({
            "Outlet": p,
            "Median_Weekly_Articles": round(float(med_denoms[j]), 1),
            "Total_308wk_Articles_Stab": int(round(stab_center[:, j].sum())),
            "DARA_Unique_Stories": int(mat_dara[:, j].sum()),
            "DARU_Unique_Stories": int(mat_daru[:, j].sum()),
            "Zero_Week_Pct_DARU": round(100.0 * float((mat_daru[:, j] == 0).mean()), 1),
            "Pooled_Primary_1Art_Pts": round(pooled_1art_pts, 2),
            "CappedBBD_1Art_Pts": round(float(imp_cap3[j]), 2),
            "ShrunkBBD_k50_1Art_Pts": round(float((10000.0 / med_denoms[j]) / k50_sds_u[j] * (100.0 / (10.0 * k50_mu))), 2),
        })
    pd.DataFrame(out_w_rows).to_csv(os.path.join(out_tab, "tab_v22_outlet_weights.csv"), index=False)

    # Populate Weekly DataFrame (`VN_DARU` v2.2)
    wk["VN_DARU"] = np.round(vn_daru, 3)
    wk["VN_DARA"] = np.round(vn_dara, 3)
    wk["VN_DARU_Realtime_OneSided"] = np.round(vn_daru_onesided, 3)
    wk["VN_DARU_BBD_Cap3x"] = np.round(bbd_cap3, 3)
    wk["VN_DARU_BBD_Shrunk50"] = np.round(bbd_k50, 3)
    wk["VN_DARU_Prob"] = np.round(vn_daru_prob, 3)
    wk["VN_DARU_TitleSlug"] = np.round(vn_daru_ts, 3)
    wk["VN_DARU_FullBodyOnly"] = np.round(vn_daru_fb, 3)
    wk["VN_DARU_NonFin7"] = np.round(vn_daru_nonfin7, 3)
    wk["VN_DAAI"] = np.round(vn_daai, 3)

    wk["RATE_dara_per10k"] = np.round(rate_dara, 4)
    wk["RATE_daru_per10k"] = np.round(rate_daru, 4)
    wk["RATE_lic_per10k"] = np.round(rate_lic, 4)
    wk["RATE_lic_exo_per10k"] = np.round(rate_lic_exo, 4)
    wk["RATE_lic_u_exo_per10k"] = np.round(rate_lic_u_exo, 4)
    wk["RATE_creating_exo_per10k"] = np.round(10000.0 * mat_creating.sum(axis=1) / stab_center.sum(axis=1), 4)
    wk["RATE_resolving_exo_per10k"] = np.round(10000.0 * mat_resolving.sum(axis=1) / stab_center.sum(axis=1), 4)
    wk["RATE_foreign_reg_per10k"] = np.round(10000.0 * mat_fgn_reg.sum(axis=1) / stab_center.sum(axis=1), 4)

    wk["SUB_licensing"] = np.round(sub_lic, 3)
    wk["SUB_licensing_Exo"] = np.round(sub_lic_exo, 3)
    wk["SUB_licensing_U_Exo"] = np.round(sub_lic_u_exo, 3)
    wk["SUB_aml_fatf"] = np.round(sub_aml, 3)
    wk["SUB_tax_accounting"] = np.round(sub_tax, 3)
    wk["SUB_property_payment"] = np.round(sub_prop, 3)

    wk["n_dara_stories"] = mat_dara.sum(axis=1).astype(int)
    wk["n_daru_stories"] = mat_daru.sum(axis=1).astype(int)
    wk["n_lic_stories"] = mat_lic.sum(axis=1).astype(int)
    wk["n_lic_exo_stories"] = mat_lic_exo.sum(axis=1).astype(int)
    wk["n_foreign_stories"] = mat_fgn_reg.sum(axis=1).astype(int)

    # =========================================================================
    # A7 (Part 1): 1,000-Draw Article-Level Bootstrap Median & 95% CIs
    # =========================================================================
    rng = np.random.default_rng(20261202)
    B_ci = 1000
    boot_u = np.zeros((B_ci, T))
    boot_r = np.zeros((B_ci, T))
    w_arr = sm10["w_i"].values
    n_sm = len(sm10)
    p_u_arr = sm10["prob_3_is_vn_strict_u"].values * u_mask.astype(float)
    p_r_arr = sm10["prob_2_is_vn_reg"].values * u_mask.astype(float)
    tot_stab_vec = stab_center.sum(axis=1)

    for b in range(B_ci):
        # Resample candidate articles with Poisson(1) weights + propagate calibrated probability uncertainty
        mult = rng.poisson(1.0, size=n_sm)
        du = (rng.random(n_sm) < p_u_arr).astype(float) * mult
        dr = (rng.random(n_sm) < p_r_arr).astype(float) * mult
        ru = 10000.0 * np.bincount(w_arr, weights=du, minlength=T) / tot_stab_vec
        rr = 10000.0 * np.bincount(w_arr, weights=dr, minlength=T) / tot_stab_vec
        boot_u[b] = 100.0 * ru / max(float(ru.mean()), 1e-6)
        boot_r[b] = 100.0 * rr / max(float(rr.mean()), 1e-6)

    wk["VN_DARU_boot_median"] = np.round(np.median(boot_u, axis=0), 2)
    wk["VN_DARU_ci95_lo"] = np.round(np.percentile(boot_u, 2.5, axis=0), 2)
    wk["VN_DARU_ci95_hi"] = np.round(np.percentile(boot_u, 97.5, axis=0), 2)
    wk["VN_DARA_boot_median"] = np.round(np.median(boot_r, axis=0), 2)
    wk["VN_DARA_ci95_lo"] = np.round(np.percentile(boot_r, 2.5, axis=0), 2)
    wk["VN_DARA_ci95_hi"] = np.round(np.percentile(boot_r, 97.5, axis=0), 2)

    assert np.all(wk["VN_DARU_ci95_lo"] <= wk["VN_DARU_boot_median"])
    assert np.all(wk["VN_DARU_boot_median"] <= wk["VN_DARU_ci95_hi"])

    # =========================================================================
    # A7 (Part 2): 200-Iteration Full End-to-End Story-Cluster Classifier Refit Bootstrap!
    # =========================================================================
    pool400 = pd.read_csv(os.path.join(proc_dir, "pool_400_internal.csv"), low_memory=False)
    adj400 = pd.read_csv(os.path.join(proc_dir, "adjudicated_400_labels.csv"))
    import importlib.util
    spec_ml = importlib.util.spec_from_file_location("ml22", os.path.join(base_dir, "src", "04_06_calibrated_multitask_ml_v22.py"))
    ml22 = importlib.util.module_from_spec(spec_ml)
    spec_ml.loader.exec_module(ml22)

    t400 = pool400["title"].fillna("") + " . " + pool400["lead"].fillna("") + " . " + pool400["body"].fillna("").astype(str).str.slice(0, 2200)
    tsm10 = (
        sm10["title"].fillna("") + " . " + sm10["lead"].fillna("") + " . "
        + sm10["body"].fillna("").astype(str).str.slice(0, 2200) + " . " + sm10["slug_words"].fillna("")
    ).reset_index(drop=True)
    S400 = ml22.extract_structural_features(t400)
    Ssm10 = ml22.extract_structural_features(tsm10)

    from scipy.sparse import diags
    from sklearn.feature_extraction.text import CountVectorizer
    from sklearn.preprocessing import normalize as l2_normalize

    # Tokenize raw n-gram counts once; apply sublinear TF `1 + log(tf)` once; recompute exact bootstrap min_df, top-2200 vocab, and IDF strictly inside every resample b_idx!
    cv_w = CountVectorizer(ngram_range=(1, 2), min_df=2, max_features=3500)
    cv_c = CountVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=3, max_features=3500)
    Cw_400_raw = cv_w.fit_transform(t400).tocsr()
    Cw_10_sub = cv_w.transform(tsm10).tocsr().astype(float)
    Cc_400_raw = cv_c.fit_transform(t400).tocsr()
    Cc_10_sub = cv_c.transform(tsm10).tocsr().astype(float)

    Cw_400_sub = Cw_400_raw.astype(float, copy=True)
    Cc_400_sub = Cc_400_raw.astype(float, copy=True)
    for M_sp in (Cw_400_sub, Cw_10_sub, Cc_400_sub, Cc_10_sub):
        M_sp.data = 1.0 + np.log(M_sp.data)
    Cw_10_sq = Cw_10_sub.copy()
    Cw_10_sq.data = Cw_10_sq.data ** 2
    Cc_10_sq = Cc_10_sub.copy()
    Cc_10_sq.data = Cc_10_sq.data ** 2

    def bootstrap_tfidf_train(C_raw_csr, C_sub_csr, b_idx_arr: np.ndarray, min_df_b: int, max_f: int = 2200):
        C_tr_raw = C_raw_csr[b_idx_arr, :]
        df_b = np.asarray((C_tr_raw > 0).sum(axis=0)).ravel()
        tf_b = np.asarray(C_tr_raw.sum(axis=0)).ravel()
        valid = np.where(df_b >= min_df_b)[0]
        if len(valid) > max_f:
            top_local = np.argsort(-tf_b[valid])[:max_f]
            keep_cols = np.sort(valid[top_local])
        else:
            keep_cols = valid
        d_full = np.zeros(C_raw_csr.shape[1], dtype=float)
        d_full[keep_cols] = np.log((1.0 + len(b_idx_arr)) / (1.0 + df_b[keep_cols])) + 1.0
        sub_tr = C_sub_csr[b_idx_arr, :] @ diags(d_full)
        return l2_normalize(sub_tr, norm="l2", copy=False), d_full

    clusters = pool400["fp"].fillna(pool400["sample_id"].astype(str)).astype(str).values
    uniq_cl = np.unique(clusters)
    cl_to_rows = {c: np.where(clusters == c)[0] for c in uniq_cl}
    firm_excl = (1 - sm10["mentions_sample_firm"].values) * u_mask.astype(float)
    u_float = u_mask.astype(float)

    B_e2e = 200
    e2e_supf = []
    e2e_law71 = []
    e2e_h3_beta = []
    e2e_daru_draws = np.zeros((B_e2e, T))

    idx_law71 = wk_idx_map["2025-06-09"]
    d_law71 = (np.arange(T) >= idx_law71).astype(float)
    S10_scaled = Ssm10 * 1.8

    for b in range(B_e2e):
        # Resample story clusters of the 400 reference set with replacement
        drawn_cls = rng.choice(uniq_cl, size=len(uniq_cl), replace=True)
        b_idx = np.concatenate([cl_to_rows[c] for c in drawn_cls])
        Sb = S400[b_idx]

        Xw_b, dw = bootstrap_tfidf_train(Cw_400_raw, Cw_400_sub, b_idx, min_df_b=2, max_f=2200)
        Xc_b, dc = bootstrap_tfidf_train(Cc_400_raw, Cc_400_sub, b_idx, min_df_b=3, max_f=2200)
        Xb = hstack([Xw_b, Xc_b, csr_matrix(Sb * 1.8)]).tocsr()

        inv_nw = 1.0 / np.maximum(np.sqrt(Cw_10_sq @ (dw ** 2)), 1e-12)
        inv_nc = 1.0 / np.maximum(np.sqrt(Cc_10_sq @ (dc ** 2)), 1e-12)
        n_w = len(dw)
        n_c = len(dc)

        preds_b = {}
        for ck in ["1_is_reg", "2_is_vn_reg", "3_is_vn_strict_u", "4a_sub_lic", "6_crime_only"]:
            yb = adj400[ck].values[b_idx]
            if 0 < yb.sum() < len(yb):
                mb = LogisticRegression(C=1.0, class_weight="balanced", solver="liblinear", max_iter=300).fit(Xb, yb)
                coef = mb.coef_.ravel()
                lw = (Cw_10_sub @ (dw * coef[:n_w])) * inv_nw
                lc = (Cc_10_sub @ (dc * coef[n_w:n_w + n_c])) * inv_nc
                ls = S10_scaled @ coef[n_w + n_c:]
                logits = lw + lc + ls + mb.intercept_[0]
                preds_b[ck] = (logits >= 0.0).astype(int)
            else:
                preds_b[ck] = np.zeros(len(tsm10), dtype=int)

        # Enforce exact B2 hierarchy on refitted predictions
        p2_b = preds_b["1_is_reg"] * preds_b["2_is_vn_reg"]
        p6_b = p2_b * preds_b["6_crime_only"]
        p3_b = p2_b * (1 - p6_b) * preds_b["3_is_vn_strict_u"]
        plic_b = p2_b * preds_b["4a_sub_lic"]

        cnt_u_b = np.bincount(w_arr, weights=p3_b * u_float, minlength=T)
        cnt_lic_b = np.bincount(w_arr, weights=plic_b * firm_excl, minlength=T)
        ru_b = 10000.0 * cnt_u_b / tot_stab_vec
        rl_b = 10000.0 * cnt_lic_b / tot_stab_vec
        idx_u_b = 100.0 * ru_b / max(float(ru_b.mean()), 1e-6)
        idx_l_b = 100.0 * rl_b / max(float(rl_b.mean()), 1e-6)
        e2e_daru_draws[b] = idx_u_b

        sf_b, bh3_b, _ = eval_h1_h3_metrics(idx_u_b, idx_l_b, mkt_308)
        bl71, _, _, _ = ols_hac(zstd(idx_u_b), np.column_stack([np.ones(T), d_law71]))
        e2e_supf.append(sf_b)
        e2e_law71.append(float(bl71[1]))
        e2e_h3_beta.append(bh3_b)

    wk["VN_DARU_e2e_ci95_lo"] = np.round(np.percentile(e2e_daru_draws, 2.5, axis=0), 2)
    wk["VN_DARU_e2e_ci95_hi"] = np.round(np.percentile(e2e_daru_draws, 97.5, axis=0), 2)

    df_e2e = pd.DataFrame([
        {
            "Parameter": "H1: Andrews Unknown-Break sup-Wald F (VN-DARU)",
            "Point_Estimate": f_p,
            "E2E_Bootstrap_Median": round(float(np.median(e2e_supf)), 2),
            "E2E_Bootstrap_SD": round(float(np.std(e2e_supf, ddof=1)), 2),
            "E2E_CI95_Low": round(float(np.percentile(e2e_supf, 2.5)), 2),
            "E2E_CI95_High": round(float(np.percentile(e2e_supf, 97.5)), 2),
        },
        {
            "Parameter": "H1: Pre-Specified Law 71/2025/QH15 Level Shift (SD)",
            "Point_Estimate": round(float(ols_hac(zstd(vn_daru), np.column_stack([np.ones(T), d_law71]))[0][1]), 3),
            "E2E_Bootstrap_Median": round(float(np.median(e2e_law71)), 3),
            "E2E_Bootstrap_SD": round(float(np.std(e2e_law71, ddof=1)), 3),
            "E2E_CI95_Low": round(float(np.percentile(e2e_law71, 2.5)), 3),
            "E2E_CI95_High": round(float(np.percentile(e2e_law71, 97.5)), 3),
        },
        {
            "Parameter": "H3: 2025-26 Brokerage-Control Spread Beta on Exo-Licensing",
            "Point_Estimate": b_p,
            "E2E_Bootstrap_Median": round(float(np.median(e2e_h3_beta)), 3),
            "E2E_Bootstrap_SD": round(float(np.std(e2e_h3_beta, ddof=1)), 3),
            "E2E_CI95_Low": round(float(np.percentile(e2e_h3_beta, 2.5)), 3),
            "E2E_CI95_High": round(float(np.percentile(e2e_h3_beta, 97.5)), 3),
        },
    ])
    df_e2e.to_csv(os.path.join(out_tab, "tab_v22_end_to_end_bootstrap_200.csv"), index=False)
    print("\n=== A7: 200-ITERATION FULL END-TO-END STORY-CLUSTER CLASSIFIER REFIT BOOTSTRAP ===")
    print(df_e2e.to_string(index=False))

    # =========================================================================
    # A5: Strictly Domain-Matched `GDELT_Excl10` Benchmark (`bq_domain_week_v22.csv`)
    # =========================================================================
    dom_col = "domain_norm" if "domain_norm" in bq_dom.columns else "domain"
    bq_dom["domain_clean"] = bq_dom[dom_col].astype(str).str.lower().str.strip().str.replace(r"^(www\.|m\.|amp\.)", "", regex=True)
    bq_non10 = bq_dom[(~bq_dom["domain_clean"].isin(FLAGSHIP_DOMAINS_10)) & (bq_dom["week"].isin(wk_idx_map))].copy()
    bq_non10["year"] = bq_non10["week"].str.slice(0, 4).astype(int)

    # Balanced domains active >=40 weeks/yr in 2021-2025 AND >=36 weeks in 11-month 2026 (80% of 45 non-outage 2026 weeks)
    # Also compute exact >=40 weeks in all 6 years sensitivity!
    dom_yr_wks = bq_non10.groupby(["domain_clean", "year"])["week"].nunique().unstack(fill_value=0)
    cond_bal_primary = (
        (dom_yr_wks.get(2021, 0) >= 40) & (dom_yr_wks.get(2022, 0) >= 40)
        & (dom_yr_wks.get(2023, 0) >= 40) & (dom_yr_wks.get(2024, 0) >= 40)
        & (dom_yr_wks.get(2025, 0) >= 40) & (dom_yr_wks.get(2026, 0) >= 36)
    )
    cond_bal_strict40 = (dom_yr_wks[[2021, 2022, 2023, 2024, 2025, 2026]].min(axis=1) >= 40)
    bal_doms = set(dom_yr_wks[cond_bal_primary].index)
    bal_doms_40 = set(dom_yr_wks[cond_bal_strict40].index)

    # Normalize corpus domain identically (`www./m./amp.` stripped)
    corp_non10 = non10_all.copy()
    corp_non10["domain_clean"] = corp_non10["domain"].astype(str).str.lower().str.replace(r"^(www\.|m\.|amp\.)", "", regex=True)

    def build_matched_gdelt_series(dom_set: set[str]):
        den_s = bq_non10[bq_non10["domain_clean"].isin(dom_set)].groupby("week")["n_articles"].sum()
        sub_c = corp_non10[(corp_non10["domain_clean"].isin(dom_set)) & (corp_non10["is_unique_story_week"] == True)]
        num_u = sub_c.groupby("week")["pred_3_is_vn_strict_u"].sum()
        num_r = sub_c.groupby("week")["pred_2_is_vn_reg"].sum()
        den_vec = wk["week"].map(den_s).fillna(0).values.astype(float)
        med_den = float(np.median(den_vec[den_vec > 0])) if np.any(den_vec > 0) else 1.0
        ok = (den_vec >= 0.25 * med_den) & (~wk["week"].isin(GDELT_OUTAGE_WEEKS).values)
        ru = np.where(ok, 10000.0 * wk["week"].map(num_u).fillna(0).values / np.maximum(den_vec, 1.0), np.nan)
        rr = np.where(ok, 10000.0 * wk["week"].map(num_r).fillna(0).values / np.maximum(den_vec, 1.0), np.nan)
        iu = 100.0 * ru / np.nanmean(ru)
        ir = 100.0 * rr / np.nanmean(rr)
        return iu, ir, den_vec

    gd_u, gd_r, gd_den = build_matched_gdelt_series(bal_doms)
    gd_u40, _, gd_den40 = build_matched_gdelt_series(bal_doms_40)

    wk["GDELT_Excl10_DARU"] = np.round(gd_u, 3)
    wk["GDELT_Excl10_DARA"] = np.round(gd_r, 3)
    wk["GDELT_Excl10_Denom"] = gd_den.astype(int)
    wk["method_version"] = "v2.2"
    wk["is_provisional"] = (np.arange(T) >= T - 4).astype(int)

    # =========================================================================
    # A6: True Calendar-Month Aggregation Directly From `pub_date` (`N = 71` Months)
    # =========================================================================
    # Prorate stabilized weekly denominators across exact calendar days falling in each YYYY-MM
    ym_grid = pd.period_range("2021-01", "2026-11", freq="M").strftime("%Y-%m").tolist()
    ym_denom = {ym: np.zeros(len(PAPERS_10)) for ym in ym_grid}
    for t_i, w_s in enumerate(grid):
        d0 = dt.date.fromisoformat(w_s)
        for offset in range(7):
            d_cur = d0 + dt.timedelta(days=offset)
            ym_k = d_cur.strftime("%Y-%m")
            if ym_k in ym_denom:
                ym_denom[ym_k] += stab_center[t_i] / 7.0

    sm10_u = sm10[u_mask].copy()
    sm10_u["ym_pub"] = pd.to_datetime(sm10_u["pub_date"], errors="coerce").dt.strftime("%Y-%m")
    # Fallback to week's month only if pub_date missing
    sm10_u["ym_pub"] = sm10_u["ym_pub"].fillna(sm10_u["week"].str.slice(0, 7))
    sm10_u = sm10_u[sm10_u["ym_pub"].isin(ym_denom)].copy()

    m_rows = []
    for ym in ym_grid:
        sub_m = sm10_u[sm10_u["ym_pub"] == ym]
        den_m = float(ym_denom[ym].sum())
        nu = float(sub_m["pred_3_is_vn_strict_u"].sum())
        nr = float(sub_m["pred_2_is_vn_reg"].sum())
        np_u = float(sub_m["prob_3_is_vn_strict_u"].sum())
        nlic_exo = float((sub_m["pred_4a_sub_lic"] * (1 - sub_m["mentions_sample_firm"])).sum())
        wk_in_m = wk[wk["week"].str.slice(0, 7) == ym]
        m_rows.append({
            "ym": ym,
            "denom_10papers_stab": round(den_m, 1),
            "dara_stories": int(nr),
            "daru_stories": int(nu),
            "u_share_of_dara": round(nu / nr, 4) if nr > 0 else 0.0,
            "rate_dara_10k": 10000.0 * nr / max(den_m, 1.0),
            "rate_daru_10k": 10000.0 * nu / max(den_m, 1.0),
            "rate_prob_10k": 10000.0 * np_u / max(den_m, 1.0),
            "rate_lic_exo_10k": 10000.0 * nlic_exo / max(den_m, 1.0),
            "GDELT_Excl10_DARU": round(float(wk_in_m["GDELT_Excl10_DARU"].mean()), 3),
            "open_questions_total": round(float(wk_in_m["open_questions_total"].mean()), 3),
        })
    m_df = pd.DataFrame(m_rows)
    for rc, ic in [
        ("rate_dara_10k", "VN_DARA"),
        ("rate_daru_10k", "VN_DARU"),
        ("rate_prob_10k", "VN_DARU_Prob"),
        ("rate_lic_exo_10k", "SUB_licensing_Exo"),
    ]:
        mu_m = float(m_df[rc].mean())
        m_df[ic] = np.round(100.0 * m_df[rc] / max(mu_m, 1e-6), 3)
    m_df = m_df.drop(columns=["rate_dara_10k", "rate_daru_10k", "rate_prob_10k", "rate_lic_exo_10k"])
    m_df.to_csv(os.path.join(rel_dir, "VN_DARU_v22_Monthly_2021_2026.csv"), index=False)

    # Save GDELT Domain-Matched Table (A5)
    vg = wk["GDELT_Excl10_DARU"].notna()
    vg40 = pd.Series(gd_u40).notna()
    pre_m = vg & (wk["week"] < "2025-01-06")
    post_m = vg & (wk["week"] >= "2025-01-06")
    gdelt_tab = pd.DataFrame([
        {
            "Benchmark_Panel": f"Balanced Non-10-Outlet Domains (>=40w/yr 2021-25 & >=36w 2026, |D|={len(bal_doms)})",
            "Total_Denom_Articles": int(gd_den.sum()),
            "Weekly_Pearson_r": round(float(stats.pearsonr(wk.loc[vg, "VN_DARU"], wk.loc[vg, "GDELT_Excl10_DARU"])[0]), 3),
            "Weekly_Spearman_rho": round(float(stats.spearmanr(wk.loc[vg, "VN_DARU"], wk.loc[vg, "GDELT_Excl10_DARU"])[0]), 3),
            "Monthly_Pearson_r": round(float(stats.pearsonr(m_df.dropna(subset=["GDELT_Excl10_DARU"])["VN_DARU"], m_df.dropna(subset=["GDELT_Excl10_DARU"])["GDELT_Excl10_DARU"])[0]), 3),
            "Pre2025_Weekly_r": round(float(stats.pearsonr(wk.loc[pre_m, "VN_DARU"], wk.loc[pre_m, "GDELT_Excl10_DARU"])[0]), 3),
            "Post2025_Weekly_r": round(float(stats.pearsonr(wk.loc[post_m, "VN_DARU"], wk.loc[post_m, "GDELT_Excl10_DARU"])[0]), 3),
        },
        {
            "Benchmark_Panel": f"Strict >=40w/yr in All 6 Years incl. 11-mo 2026 (|D|={len(bal_doms_40)})",
            "Total_Denom_Articles": int(gd_den40.sum()),
            "Weekly_Pearson_r": round(float(stats.pearsonr(wk.loc[vg40, "VN_DARU"], gd_u40[vg40])[0]), 3),
            "Weekly_Spearman_rho": round(float(stats.spearmanr(wk.loc[vg40, "VN_DARU"], gd_u40[vg40])[0]), 3),
            "Monthly_Pearson_r": np.nan,
            "Pre2025_Weekly_r": round(float(stats.pearsonr(wk.loc[vg40 & (wk["week"] < "2025-01-06"), "VN_DARU"], gd_u40[vg40 & (wk["week"] < "2025-01-06")])[0]), 3),
            "Post2025_Weekly_r": round(float(stats.pearsonr(wk.loc[vg40 & (wk["week"] >= "2025-01-06"), "VN_DARU"], gd_u40[vg40 & (wk["week"] >= "2025-01-06")])[0]), 3),
        },
    ])
    gdelt_tab.to_csv(os.path.join(out_tab, "tab_v22_gdelt_domain_matched.csv"), index=False)
    print("\n=== A5: STRICTLY DOMAIN-MATCHED GDELT_Excl10 VALIDATION ===")
    print(gdelt_tab.to_string(index=False))

    # =========================================================================
    # A8: Monthly `DARU / DARA` Ratio (with 95% CIs) & Divergence Weeks Table
    # =========================================================================
    m_ushare_rows = []
    for ym in ym_grid:
        sub_m = sm10_u[sm10_u["ym_pub"] == ym]
        nr = int(sub_m["pred_2_is_vn_reg"].sum())
        nu = int(sub_m["pred_3_is_vn_strict_u"].sum())
        if nr >= 5:
            # Wilson / beta-binomial 95% CI on proportion nu/nr
            lo_p = stats.beta.ppf(0.025, nu + 0.5, nr - nu + 0.5)
            hi_p = stats.beta.ppf(0.975, nu + 0.5, nr - nu + 0.5)
        else:
            lo_p, hi_p = np.nan, np.nan
        m_ushare_rows.append({
            "ym": ym,
            "dara_stories": nr,
            "daru_stories": nu,
            "u_to_dara_ratio": round(nu / nr, 3) if nr > 0 else np.nan,
            "ci95_lo": round(float(lo_p), 3) if pd.notna(lo_p) else np.nan,
            "ci95_hi": round(float(hi_p), 3) if pd.notna(hi_p) else np.nan,
        })
    pd.DataFrame(m_ushare_rows).to_csv(os.path.join(out_tab, "tab_v22_monthly_u_share_of_dara.csv"), index=False)

    wk["rank_DARA"] = wk["VN_DARA"].rank(ascending=False, method="min").astype(int)
    wk["rank_DARU"] = wk["VN_DARU"].rank(ascending=False, method="min").astype(int)
    wk["rank_diff_DARU_minus_DARA"] = wk["rank_DARU"] - wk["rank_DARA"]

    # High-attention weeks (`rank_DARA <= 40`) where `DARU` diverges sharply downward (`rank_diff >= 35`) vs upward
    div_high_att = wk[wk["rank_DARA"] <= 45].sort_values("rank_diff_DARU_minus_DARA", ascending=False).head(12)[
        ["week", "VN_DARA", "rank_DARA", "VN_DARU", "rank_DARU", "rank_diff_DARU_minus_DARA", "n_dara_stories", "n_daru_stories"]
    ]
    div_high_att.to_csv(os.path.join(out_tab, "tab_v22_daru_dara_divergence.csv"), index=False)

    # =========================================================================
    # C2 & C3: Uniform 16-Instrument `t0` & `t1` Ranks + Dynamic Ledger Regressions
    # =========================================================================
    t0_cols = wk[["week", "VN_DARA", "rank_DARA", "VN_DARU", "rank_DARU", "n_dara_stories", "n_daru_stories"]].rename(
        columns={
            "week": "event_week_t0", "VN_DARA": "DARA_t0", "rank_DARA": "rank_DARA_t0",
            "VN_DARU": "DARU_t0", "rank_DARU": "rank_DARU_t0", "n_dara_stories": "n_dara_t0", "n_daru_stories": "n_daru_t0",
        }
    )
    t1_cols = wk[["week", "VN_DARA", "rank_DARA", "VN_DARU", "rank_DARU", "open_questions_total"]].rename(
        columns={
            "week": "event_week_t1", "VN_DARA": "DARA_t1", "rank_DARA": "rank_DARA_t1",
            "VN_DARU": "DARU_t1", "rank_DARU": "rank_DARU_t1",
        }
    )
    ev16 = stat_ev.merge(t0_cols, on="event_week_t0", how="left").merge(t1_cols, on="event_week_t1", how="left")
    ev16["best_rank_DARU_t0_t1"] = ev16[["rank_DARU_t0", "rank_DARU_t1"]].min(axis=1)
    ev16["best_rank_DARA_t0_t1"] = ev16[["rank_DARA_t0", "rank_DARA_t1"]].min(axis=1)
    ev16.to_csv(os.path.join(out_tab, "tab_v22_official_16events_ranks.csv"), index=False)

    # Dynamic Distributed-Lag Validation on Statutory Open-Questions Ledger (C3)
    ld = wk[["week", "VN_DARU", "VN_DARA", "open_questions_total", "newly_opened_q", "newly_clarified_q"]].copy()
    ld["post25"] = (ld["week"] >= "2025-02-24").astype(float)
    ld["d_DARU"] = ld["VN_DARU"].diff()
    ld["d_DARA"] = ld["VN_DARA"].diff()
    ld["d_open_q"] = ld["open_questions_total"].diff()
    for lag in (0, 1, 2):
        ld[f"open_l{lag}"] = ld["newly_opened_q"].shift(lag)
        ld[f"clar_l{lag}"] = ld["newly_clarified_q"].shift(lag)
    ld_clean = ld.dropna().reset_index(drop=True)

    # Regress z(VN_DARU) and z(VN_DARA) on [1, post25, open_l0, open_l1, open_l2, clar_l0, clar_l1, clar_l2]
    X_dl = np.column_stack([
        np.ones(len(ld_clean)),
        ld_clean["post25"].values,
        ld_clean["open_l0"].values, ld_clean["open_l1"].values, ld_clean["open_l2"].values,
        ld_clean["clar_l0"].values, ld_clean["clar_l1"].values, ld_clean["clar_l2"].values,
    ])
    bu_dl, seu_dl, zu_dl, pvu_dl = ols_hac(zstd(ld_clean["VN_DARU"].values), X_dl)
    br_dl, ser_dl, zr_dl, pvr_dl = ols_hac(zstd(ld_clean["VN_DARA"].values), X_dl)
    # Also regress U-minus-DARA z-spread (`z(VN_DARU) - z(VN_DARA)`) to test differential clarification decay!
    b_diff, se_diff, z_diff, pv_diff = ols_hac(zstd(ld_clean["VN_DARU"].values) - zstd(ld_clean["VN_DARA"].values), X_dl)

    names_dl = [
        "Intercept", "Post_Feb2025_Regime_Indicator",
        "Newly_Opened_Questions (t)", "Newly_Opened_Questions (t-1)", "Newly_Opened_Questions (t-2)",
        "Newly_Clarified_Questions (t)", "Newly_Clarified_Questions (t-1)", "Newly_Clarified_Questions (t-2)",
    ]
    dl_rows = []
    for i_nm in range(1, len(names_dl)):
        dl_rows.append({
            "Regressor": names_dl[i_nm],
            "DARU_Beta": round(float(bu_dl[i_nm]), 3),
            "DARU_HAC_SE": round(float(seu_dl[i_nm]), 3),
            "DARU_p": round(float(pvu_dl[i_nm]), 4),
            "DARA_Beta": round(float(br_dl[i_nm]), 3),
            "DARA_HAC_SE": round(float(ser_dl[i_nm]), 3),
            "DARA_p": round(float(pvr_dl[i_nm]), 4),
            "Diff_DARU_minus_DARA_Beta": round(float(b_diff[i_nm]), 3),
            "Diff_p": round(float(pv_diff[i_nm]), 4),
        })
    df_dl = pd.DataFrame(dl_rows)
    df_dl.to_csv(os.path.join(out_tab, "tab_v22_ledger_dynamic_validation.csv"), index=False)

    # Split-half Spearman-Brown across all 126 unordered 5-vs-5 outlet partitions
    all_halves = list(combinations(range(10), 5))[:126]
    sh_daru, sh_dara = [], []
    for ha in all_halves:
        hb = tuple(j for j in range(10) if j not in ha)
        ua, _, _ = pooled_rate_index(mat_daru[:, ha], stab_center[:, ha])
        ub, _, _ = pooled_rate_index(mat_daru[:, hb], stab_center[:, hb])
        ru = stats.pearsonr(ua, ub)[0]
        sh_daru.append(2.0 * ru / (1.0 + ru))
        ra, _, _ = pooled_rate_index(mat_dara[:, ha], stab_center[:, ha])
        rb, _, _ = pooled_rate_index(mat_dara[:, hb], stab_center[:, hb])
        rr = stats.pearsonr(ra, rb)[0]
        sh_dara.append(2.0 * rr / (1.0 + rr))

    # Master Validity Summary (`tab_v22_validity_diagnostics.csv`)
    val_rows = [
        {"Metric": "VN_DARU vs VN_DARA (Strict U vs Regulatory Attention, Weekly N=308)", "Value": round(float(stats.pearsonr(wk["VN_DARU"], wk["VN_DARA"])[0]), 3)},
        {"Metric": "VN_DARU vs Real-Time One-Sided 13w Median Series (N=308)", "Value": round(float(stats.pearsonr(wk["VN_DARU"], wk["VN_DARU_Realtime_OneSided"])[0]), 3)},
        {"Metric": "VN_DARU (Pooled Rate) vs Capped-Weight BBD (`<=3x median`, N=308)", "Value": round(float(stats.pearsonr(wk["VN_DARU"], wk["VN_DARU_BBD_Cap3x"])[0]), 3)},
        {"Metric": "VN_DARU (Pooled Rate) vs Shrunk BBD (`kappa_0=50`, N=308)", "Value": round(float(stats.pearsonr(wk["VN_DARU"], wk["VN_DARU_BBD_Shrunk50"])[0]), 3)},
        {"Metric": "VN_DARU vs Platt-Calibrated Probability-Expected Series (N=308)", "Value": round(float(stats.pearsonr(wk["VN_DARU"], wk["VN_DARU_Prob"])[0]), 3)},
        {"Metric": "VN_DARU vs Uniform Title+Slug Series (N=308)", "Value": round(float(stats.pearsonr(wk["VN_DARU"], wk["VN_DARU_TitleSlug"])[0]), 3)},
        {"Metric": "VN_DARU vs Full-Body-Only Series (N=308)", "Value": round(float(stats.pearsonr(wk["VN_DARU"], wk["VN_DARU_FullBodyOnly"])[0]), 3)},
        {"Metric": "VN_DARU vs Domain-Matched Disjoint GDELT_Excl10 (Weekly, N=306)", "Value": round(float(stats.pearsonr(wk.loc[vg, "VN_DARU"], wk.loc[vg, "GDELT_Excl10_DARU"])[0]), 3)},
        {"Metric": "VN_DARU vs Domain-Matched Disjoint GDELT_Excl10 (Monthly, N=71)", "Value": round(float(stats.pearsonr(m_df.dropna(subset=["GDELT_Excl10_DARU"])["VN_DARU"], m_df.dropna(subset=["GDELT_Excl10_DARU"])["GDELT_Excl10_DARU"])[0]), 3)},
        {"Metric": "Split-Half Spearman-Brown Reliability (All 126 5v5 Partitions, Median)", "Value": round(float(np.median(sh_daru)), 3)},
        {"Metric": "Drop All 3 Financial Outlets (NonFin7 vs Full 10-Outlet VN_DARU)", "Value": round(float(stats.pearsonr(wk["VN_DARU"], wk["VN_DARU_NonFin7"])[0]), 3)},
        {"Metric": "NonFin7 vs Fin3 Direct Disjoint Correlation (VN_DARU)", "Value": round(float(stats.pearsonr(vn_daru_nonfin7, vn_daru_fin3)[0]), 3)},
        {"Metric": "External Legal Ledger: Levels r(VN_DARU, Open Questions, Weekly)", "Value": round(float(stats.pearsonr(wk["VN_DARU"], wk["open_questions_total"])[0]), 3)},
        {"Metric": "External Legal Ledger: First-Diff r(Delta VN_DARU, Newly Opened Q)", "Value": round(float(stats.pearsonr(ld_clean["d_DARU"], ld_clean["newly_opened_q"])[0]), 3)},
    ]
    df_val = pd.DataFrame(val_rows)
    df_val.to_csv(os.path.join(out_tab, "tab_v22_validity_diagnostics.csv"), index=False)
    print("\n=== MASTER v2.2 VALIDITY DIAGNOSTICS ===")
    print(df_val.to_string(index=False))

    # Save Public v2.2 Releases + Frozen Scaling Constants for F5 Live Monday Updater!
    wk.to_csv(os.path.join(rel_dir, "VN_DARU_v22_Weekly_308wks.csv"), index=False)

    p10_df = pd.DataFrame({"week": grid})
    for j, p in enumerate(PAPERS_10):
        p10_df[f"tot_raw_{p}"] = raw_denom[:, j].astype(int)
        p10_df[f"denom_stab_{p}"] = np.round(stab_center[:, j], 1)
        p10_df[f"denom_onesided_{p}"] = np.round(stab_onesided[:, j], 1)
        p10_df[f"dara_{p}"] = mat_dara[:, j].astype(int)
        p10_df[f"daru_{p}"] = mat_daru[:, j].astype(int)
    p10_df["VN_DARA"] = wk["VN_DARA"]
    p10_df["VN_DARU"] = wk["VN_DARU"]
    p10_df["method_version"] = "v2.2"
    p10_df["is_provisional"] = wk["is_provisional"]
    p10_df.to_csv(os.path.join(rel_dir, "VN_DARU_v22_10Papers_Panel_308wks.csv"), index=False)

    scaling_v22 = {
        "method_version": "v2.2",
        "frozen_window": "2021-01-04 to 2026-11-23 (308 complete ISO weeks)",
        "mu_rate_daru_per10k": mu_rate_daru,
        "mu_rate_dara_per10k": mu_rate_dara,
        "mu_rate_lic_per10k": mu_lic,
        "mu_rate_lic_exo_per10k": mu_lic_exo,
        "mu_rate_lic_u_exo_per10k": mu_lic_u_exo,
        "mu_rate_aml_per10k": mu_aml,
        "mu_rate_tax_per10k": mu_tax,
        "mu_rate_prop_per10k": mu_prop,
        "mu_rate_daai_per10k": float(np.mean(10000.0 * mat_da_att.sum(axis=1) / tot_stab_vec)),
        "bbd_cap3_mu": cap3_mu,
        "outlets_10": {
            p: {
                "median_weekly_denom": round(float(med_denoms[j]), 2),
                "bbd_cap3_sd_per10k": round(float(cap3_sds_u[j]), 4),
            }
            for j, p in enumerate(PAPERS_10)
        },
    }
    with open(os.path.join(proc_dir, "v22_scaling_constants.json"), "w", encoding="utf-8") as f:
        json.dump(scaling_v22, f, indent=2)
    print("\n[OK] Saved VN_DARU_v22_Weekly_308wks.csv, Monthly, 10Papers_Panel, and v22_scaling_constants.json.")


if __name__ == "__main__":
    main()
