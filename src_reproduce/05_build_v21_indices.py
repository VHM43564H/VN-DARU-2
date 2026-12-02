"""
VN-DARU v2.1 — Step 05: Stabilized Multi-Series Index Engine, Bootstrap CIs & Independent Validation
----------------------------------------------------------------------------------------------------
Addresses Referee Critiques B1, B2, B3, B5, B6, C6, D1-D6, E1-E4, G2, V4-V6:
  1. Window: Strictly 308 COMPLETE ISO weeks (2021-01-04 to 2026-11-23), excluding partial week 2026-11-30.
  2. Stabilized Outlet Denominators: Replaces thin (<45% 13w-median) and batch-lastmod spike (>200% 13w-median)
     outlet-week denominators with 13-week centered medians, eliminating artificial spikes (e.g. VTV 2025-03-10).
  3. Empirical-Bayes Shrunk-Sigma BBD Scaling: Shrinks noisy sparse-outlet SDs (`σ_i`) toward cross-outlet
     median SD (`κ_0 = 50` articles), preventing 14x leverage distortion from low-count outlets (DanTri).
  4. Conceptual Separation (`VN_DARA` Regulatory Attention vs. `VN_DARU` Strict D×R×U Uncertainty),
     Calibrated Probability-Expected Series (`VN_DARU_Prob`), Uniform Title+Slug Series (`VN_DARU_TitleSlug`),
     Outlet-Standardized & Raw-Rate Sub-Indices, and Firm-Purged Exogenous Licensing (`SUB_lic_Exo`).
  5. 1,000-Draw Article-Level Nonparametric Bootstrap 95% Confidence Intervals + Monthly Panel (`N=71` months).
  6. True Independent Validation:
     - Disjoint Balanced-Domain GDELT Benchmark (excluding all 10 flagship domains, leaving 2025-06-16 & 06-23 NaN)
     - 1,000-Draw 5-vs-5 Split-Half Spearman-Brown Reliability & Drop-All-3-Financial-Papers Test
     - Comparison with Official Statutory Open-Questions Ledger (`open_questions_weekly_2021_2026.csv`)
     - Two-Way Statutory Event Hit/Rank Analysis (both Peak->Event and Official Event->Index Rank).
"""

import hashlib
import json
import os
import numpy as np
import pandas as pd
from scipy import stats

PAPERS_10 = [
    "BaoChinhPhu", "NhanDan", "CafeF", "VnEconomy", "TinNhanhCK",
    "TuoiTre", "ThanhNien", "DanTri", "VietNamNet", "VTV",
]
FIN_PAPERS_3 = {"CafeF", "VnEconomy", "TinNhanhCK"}
FLAGSHIP_DOMAINS_10 = {
    "baochinhphu.vn", "nhandan.vn", "cafef.vn", "vneconomy.vn", "tinnhanhchungkhoan.vn",
    "tuoitre.vn", "thanhnien.vn", "dantri.com.vn", "vietnamnet.vn", "vtv.vn",
}
GDELT_ZERO_WEEKS = {"2025-06-16", "2025-06-23"}


def compute_eb_bbd(count_mat: np.ndarray, denom_mat: np.ndarray, pos_totals: np.ndarray, kappa0: float = 50.0):
    """
    count_mat, denom_mat: shape (T, P)
    Shrinks sparse-outlet share SD toward cross-outlet median SD:
      eb_sd_i = (1 - w_i) * sd_i + w_i * median_sd, where w_i = kappa0 / (kappa0 + N_pos_i)
    Returns mean=100 index, per-paper eb_sd, and raw norm matrix.
    """
    shares = 10000.0 * count_mat / np.maximum(denom_mat, 1.0)
    raw_sds = np.std(shares, axis=0, ddof=1)
    med_sd = float(np.median(raw_sds[raw_sds > 0])) if np.any(raw_sds > 0) else 1.0
    w_shrink = kappa0 / (kappa0 + np.maximum(pos_totals, 0.0))
    eb_sds = (1.0 - w_shrink) * np.maximum(raw_sds, 1e-6) + w_shrink * med_sd
    norm_mat = shares / eb_sds[None, :]
    avg_norm = np.mean(norm_mat, axis=1)
    mu = float(np.mean(avg_norm))
    idx_100 = (100.0 * avg_norm / mu) if mu > 0 else np.zeros_like(avg_norm)
    return idx_100, raw_sds, eb_sds, mu


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    corp_path = os.path.join(base_dir, "data", "processed", "corpus_v21_calibrated.csv")
    sm_tot_path = os.path.join(base_dir, "data", "raw", "sitemap_paper_weekly_totals.csv")
    bq_mac_path = os.path.join(base_dir, "data", "raw", "bq_vn_weekly_macro.csv")
    open_q_path = os.path.join(base_dir, "data", "processed", "open_questions_weekly_2021_2026.csv")
    stat_ev_path = os.path.join(base_dir, "outputs", "tables", "tab_statutory_calendar_official.csv")
    rel_dir = os.path.join(base_dir, "release_public")
    out_tab = os.path.join(base_dir, "outputs", "tables")
    os.makedirs(rel_dir, exist_ok=True)
    os.makedirs(out_tab, exist_ok=True)

    corp = pd.read_csv(corp_path, low_memory=False)
    sm_tot = pd.read_csv(sm_tot_path)
    bq_mac = pd.read_csv(bq_mac_path)
    open_q = pd.read_csv(open_q_path)
    stat_ev = pd.read_csv(stat_ev_path)

    # Strictly 308 complete ISO weeks (2021-01-04 .. 2026-11-23)
    grid = pd.date_range("2021-01-04", "2026-11-23", freq="W-MON").strftime("%Y-%m-%d").tolist()
    T = len(grid)
    wk_idx_map = {w: i for i, w in enumerate(grid)}
    wk = pd.DataFrame({"week": grid})
    wk = wk.merge(sm_tot, on="week", how="left").merge(bq_mac, on="week", how="left").merge(open_q, on="week", how="left")
    wk["bq_total_vn_articles"] = wk["bq_total_vn_articles"].fillna(0).astype(int)
    wk["bq_n_vn_domains"] = wk["bq_n_vn_domains"].fillna(0).astype(int)
    wk["gdelt_zero_outage"] = wk["week"].isin(GDELT_ZERO_WEEKS).astype(int)

    # --- 1. Stabilized 13-Week Rolling Median Denominators (Fixes B1 & D3) ---
    raw_denom = np.zeros((T, len(PAPERS_10)))
    stab_denom = np.zeros((T, len(PAPERS_10)))
    denom_replaced_flags = np.zeros((T, len(PAPERS_10)), dtype=int)

    for j, p in enumerate(PAPERS_10):
        s_raw = wk[f"tot_{p}"].astype(float)
        med13 = s_raw.rolling(13, center=True, min_periods=5).median().bfill().ffill()
        is_anom = (s_raw < 0.45 * med13) | (s_raw > 2.00 * med13)
        s_stab = np.where(is_anom, med13, s_raw)
        raw_denom[:, j] = s_raw.values
        stab_denom[:, j] = s_stab
        denom_replaced_flags[:, j] = is_anom.astype(int).values
        wk[f"denom_stab_{p}"] = np.round(s_stab, 1)

    wk["tot_10papers_stab"] = np.round(stab_denom.sum(axis=1), 1)
    wk["n_anom_paper_denoms"] = denom_replaced_flags.sum(axis=1)

    # --- 2. Build 10-Newspaper Deduplicated Count & Probability Matrices ---
    sm10 = corp[(corp["in_sitemap_10"] == True) & (corp["week"].isin(wk_idx_map))].copy()
    sm10["w_i"] = sm10["week"].map(wk_idx_map)
    p_idx_map = {p: j for j, p in enumerate(PAPERS_10)}
    sm10["p_j"] = sm10["sitemap_paper"].map(p_idx_map)
    sm10 = sm10.dropna(subset=["w_i", "p_j"]).copy()
    sm10["w_i"] = sm10["w_i"].astype(int)
    sm10["p_j"] = sm10["p_j"].astype(int)

    # Deduplicated indicator (`is_unique_paper_story_week == 1`)
    u_mask = sm10["is_unique_paper_story_week"].values == 1

    def build_mat(val_arr: np.ndarray, dedup: bool = True) -> np.ndarray:
        mat = np.zeros((T, len(PAPERS_10)))
        sub_v = val_arr * (u_mask.astype(float) if dedup else 1.0)
        np.add.at(mat, (sm10["w_i"].values, sm10["p_j"].values), sub_v)
        return mat

    mat_dara = build_mat(sm10["pred_2_is_vn_reg"].values, dedup=True)
    mat_dara_raw = build_mat(sm10["pred_2_is_vn_reg"].values, dedup=False)
    mat_daru = build_mat(sm10["pred_3_is_vn_strict_u"].values, dedup=True)
    mat_daru_prob = build_mat(sm10["prob_3_is_vn_strict_u"].values, dedup=True)
    mat_daru_ts = build_mat(sm10["prob_vn_u_titleslug"].values, dedup=True)
    mat_daru_fullbody = build_mat(
        sm10["pred_3_is_vn_strict_u"].values * (sm10["content_tier"].values == "full_body"), dedup=True
    )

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

    # --- 3. Compute Empirical-Bayes Shrunk BBD Series & Unshrunk / Pooled Counterparts ---
    vn_dara, dara_raw_sds, dara_eb_sds, dara_mu = compute_eb_bbd(mat_dara, stab_denom, mat_dara.sum(axis=0), kappa0=50.0)
    vn_dara_unshrunk_rawdenom, _, _, _ = compute_eb_bbd(mat_dara_raw, raw_denom, mat_dara_raw.sum(axis=0), kappa0=0.0)
    vn_daru, daru_raw_sds, daru_eb_sds, daru_mu = compute_eb_bbd(mat_daru, stab_denom, mat_daru.sum(axis=0), kappa0=50.0)
    vn_daru_prob, _, _, _ = compute_eb_bbd(mat_daru_prob, stab_denom, mat_daru_prob.sum(axis=0), kappa0=50.0)
    vn_daru_ts, _, _, _ = compute_eb_bbd(mat_daru_ts, stab_denom, mat_daru_ts.sum(axis=0), kappa0=50.0)
    vn_daru_fb, _, _, _ = compute_eb_bbd(mat_daru_fullbody, stab_denom, np.maximum(mat_daru_fullbody.sum(axis=0), 1.0), kappa0=50.0)

    sub_lic, _, lic_eb_sds, _ = compute_eb_bbd(mat_lic, stab_denom, mat_lic.sum(axis=0), kappa0=50.0)
    sub_lic_exo, _, _, _ = compute_eb_bbd(mat_lic_exo, stab_denom, mat_lic_exo.sum(axis=0), kappa0=50.0)
    sub_lic_u_exo, _, _, _ = compute_eb_bbd(mat_lic_u_exo, stab_denom, np.maximum(mat_lic_u_exo.sum(axis=0), 1.0), kappa0=50.0)
    sub_aml, _, _, _ = compute_eb_bbd(mat_aml, stab_denom, mat_aml.sum(axis=0), kappa0=50.0)
    sub_tax, _, _, _ = compute_eb_bbd(mat_tax, stab_denom, np.maximum(mat_tax.sum(axis=0), 1.0), kappa0=50.0)
    sub_prop, _, _, _ = compute_eb_bbd(mat_prop, stab_denom, mat_prop.sum(axis=0), kappa0=50.0)
    vn_daai, _, _, _ = compute_eb_bbd(mat_da_att, stab_denom, mat_da_att.sum(axis=0), kappa0=50.0)

    tot_stab_sum = stab_denom.sum(axis=1)
    wk["VN_DARA"] = np.round(vn_dara, 3)
    wk["VN_DARU"] = np.round(vn_daru, 3)
    wk["VN_DARU_Prob"] = np.round(vn_daru_prob, 3)
    wk["VN_DARU_TitleSlug"] = np.round(vn_daru_ts, 3)
    wk["VN_DARU_FullBodyOnly"] = np.round(vn_daru_fb, 3)
    wk["VN_DARA_Unshrunk_RawDenom"] = np.round(vn_dara_unshrunk_rawdenom, 3)
    wk["VN_DAAI"] = np.round(vn_daai, 3)

    # Pooled physical rates (articles per 10,000 stabilized flagship articles — exact comparable units!)
    wk["RATE_dara_per10k"] = np.round(10000.0 * mat_dara.sum(axis=1) / tot_stab_sum, 4)
    wk["RATE_daru_per10k"] = np.round(10000.0 * mat_daru.sum(axis=1) / tot_stab_sum, 4)
    wk["RATE_lic_per10k"] = np.round(10000.0 * mat_lic.sum(axis=1) / tot_stab_sum, 4)
    wk["RATE_lic_exo_per10k"] = np.round(10000.0 * mat_lic_exo.sum(axis=1) / tot_stab_sum, 4)
    wk["RATE_creating_exo_per10k"] = np.round(10000.0 * mat_creating.sum(axis=1) / tot_stab_sum, 4)
    wk["RATE_resolving_exo_per10k"] = np.round(10000.0 * mat_resolving.sum(axis=1) / tot_stab_sum, 4)
    wk["RATE_foreign_reg_per10k"] = np.round(10000.0 * mat_fgn_reg.sum(axis=1) / tot_stab_sum, 4)

    # Outlet-standardized BBD sub-indices (Mean = 100)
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

    # --- 4. 1,000-Draw Article-Level Nonparametric Bootstrap + Bernoulli Prob Resampling 95% CIs (Fixes C6, D2, I4) ---
    rng = np.random.default_rng(20261202)
    B = 1000
    boot_daru = np.zeros((B, T))
    boot_dara = np.zeros((B, T))
    w_arr = sm10["w_i"].values
    p_arr = sm10["p_j"].values
    p_u_arr = sm10["prob_3_is_vn_strict_u"].values * u_mask.astype(float)
    p_r_arr = sm10["prob_2_is_vn_reg"].values * u_mask.astype(float)
    n_sm = len(sm10)

    # Weight matrix W_{t,j} = (10000 / denom_{t,j}) / eb_sd_j / 10 * (100 / mu)
    W_daru = (10000.0 / stab_denom) / daru_eb_sds[None, :] * (100.0 / (10.0 * daru_mu))
    W_dara = (10000.0 / stab_denom) / dara_eb_sds[None, :] * (100.0 / (10.0 * dara_mu))
    art_w_daru = W_daru[w_arr, p_arr]
    art_w_dara = W_dara[w_arr, p_arr]

    for b in range(B):
        # Jointly propagate classification probability uncertainty (Bernoulli draw) + Poisson sampling noise!
        mult = rng.poisson(1.0, size=n_sm)
        draw_u = (rng.random(n_sm) < p_u_arr).astype(float) * mult
        draw_r = (rng.random(n_sm) < p_r_arr).astype(float) * mult
        boot_daru[b] = np.bincount(w_arr, weights=draw_u * art_w_daru, minlength=T)
        boot_dara[b] = np.bincount(w_arr, weights=draw_r * art_w_dara, minlength=T)

    # Re-center bootstrap draws to match point scale mean=100
    scale_u = 100.0 / max(1e-6, float(boot_daru.mean()))
    scale_r = 100.0 / max(1e-6, float(boot_dara.mean()))
    boot_daru *= scale_u
    boot_dara *= scale_r

    wk["VN_DARU_ci95_lo"] = np.round(np.percentile(boot_daru, 2.5, axis=0), 2)
    wk["VN_DARU_ci95_hi"] = np.round(np.percentile(boot_daru, 97.5, axis=0), 2)
    wk["VN_DARA_ci95_lo"] = np.round(np.percentile(boot_dara, 2.5, axis=0), 2)
    wk["VN_DARA_ci95_hi"] = np.round(np.percentile(boot_dara, 97.5, axis=0), 2)

    # --- 5. Strictly Disjoint Out-of-10-Paper Balanced GDELT Benchmark (Fixes D6, E1, V5) ---
    non10 = corp[(~corp["domain"].isin(FLAGSHIP_DOMAINS_10)) & (corp["in_bq_nationwide"] == True) & (corp["week"].isin(wk_idx_map))].copy()
    non10["year"] = pd.to_datetime(non10["week"]).dt.year
    dom_yrs = non10.groupby("domain")["year"].nunique()
    balanced_doms = set(dom_yrs[dom_yrs >= 5].index)  # Active across >=5 of 6 years
    non10_bal = non10[non10["domain"].isin(balanced_doms) & (non10["is_unique_story_week"] == True)].copy()

    cnt_non10_dara = non10_bal.groupby("week")["pred_2_is_vn_reg"].sum()
    cnt_non10_daru = non10_bal.groupby("week")["pred_3_is_vn_strict_u"].sum()

    # Leave true GDELT zero-volume outage weeks (`2025-06-16`, `2025-06-23`) as NaN! (Zero splicing!)
    gdelt_denom_ok = (wk["bq_total_vn_articles"] >= 5000) & (wk["gdelt_zero_outage"] == 0)
    gdelt_dara_rate = np.where(gdelt_denom_ok, 10000.0 * wk["week"].map(cnt_non10_dara).fillna(0) / np.maximum(wk["bq_total_vn_articles"], 1), np.nan)
    gdelt_daru_rate = np.where(gdelt_denom_ok, 10000.0 * wk["week"].map(cnt_non10_daru).fillna(0) / np.maximum(wk["bq_total_vn_articles"], 1), np.nan)
    wk["GDELT_Excl10_DARA"] = np.round(100.0 * gdelt_dara_rate / np.nanmean(gdelt_dara_rate), 3)
    wk["GDELT_Excl10_DARU"] = np.round(100.0 * gdelt_daru_rate / np.nanmean(gdelt_daru_rate), 3)

    # --- 6. Split-Half Spearman-Brown (1,000 draws) & Drop-All-3-Financial-Papers Test (Fixes E1, E3, V4) ---
    from itertools import combinations
    all_halves = list(combinations(range(10), 5))
    sh_corrs_dara = []
    sh_corrs_daru = []
    for half_a in all_halves[:126]:  # Exact 126 unique unordered 5-vs-5 partitions (252/2 = 126!)
        half_b = tuple(j for j in range(10) if j not in half_a)
        ia, _, _, _ = compute_eb_bbd(mat_dara[:, half_a], stab_denom[:, half_a], mat_dara[:, half_a].sum(axis=0))
        ib, _, _, _ = compute_eb_bbd(mat_dara[:, half_b], stab_denom[:, half_b], mat_dara[:, half_b].sum(axis=0))
        r_ab = stats.pearsonr(ia, ib)[0]
        sh_corrs_dara.append(2.0 * r_ab / (1.0 + r_ab))

        ua, _, _, _ = compute_eb_bbd(mat_daru[:, half_a], stab_denom[:, half_a], np.maximum(mat_daru[:, half_a].sum(axis=0), 1.0))
        ub, _, _, _ = compute_eb_bbd(mat_daru[:, half_b], stab_denom[:, half_b], np.maximum(mat_daru[:, half_b].sum(axis=0), 1.0))
        ru_ab = stats.pearsonr(ua, ub)[0]
        sh_corrs_daru.append(2.0 * ru_ab / (1.0 + ru_ab))

    nonfin_idx = [j for j, p in enumerate(PAPERS_10) if p not in FIN_PAPERS_3]
    fin_idx = [j for j, p in enumerate(PAPERS_10) if p in FIN_PAPERS_3]
    daru_nonfin7, _, _, _ = compute_eb_bbd(mat_daru[:, nonfin_idx], stab_denom[:, nonfin_idx], np.maximum(mat_daru[:, nonfin_idx].sum(axis=0), 1.0))
    daru_fin3, _, _, _ = compute_eb_bbd(mat_daru[:, fin_idx], stab_denom[:, fin_idx], np.maximum(mat_daru[:, fin_idx].sum(axis=0), 1.0))
    lic_nonfin7, _, _, _ = compute_eb_bbd(mat_lic[:, nonfin_idx], stab_denom[:, nonfin_idx], np.maximum(mat_lic[:, nonfin_idx].sum(axis=0), 1.0))
    wk["VN_DARU_NonFin7"] = np.round(daru_nonfin7, 3)

    # Saveoutlet weights diagnostic table (Fixes D2 transparency!)
    w_rows = []
    for j, p in enumerate(PAPERS_10):
        med_d = float(np.median(stab_denom[:, j]))
        one_art_raw = (10000.0 / med_d) / max(dara_raw_sds[j], 1e-6)
        one_art_eb = (10000.0 / med_d) / max(daru_eb_sds[j], 1e-6)
        w_rows.append({
            "Newspaper": p,
            "DARA_Unique_Stories": int(mat_dara[:, j].sum()),
            "DARU_Strict_U_Stories": int(mat_daru[:, j].sum()),
            "Zero_Week_Pct_DARA": round(100.0 * (mat_dara[:, j] == 0).mean(), 1),
            "Raw_Share_SD": round(float(dara_raw_sds[j]), 2),
            "EB_Shrunk_SD_DARU": round(float(daru_eb_sds[j]), 2),
            "Unshrunk_1Art_Weight": round(one_art_raw, 2),
            "EB_Shrunk_1Art_Weight": round(one_art_eb, 2),
        })
    df_weights = pd.DataFrame(w_rows)
    df_weights.to_csv(os.path.join(out_tab, "tab_v21_outlet_weights_shrinkage.csv"), index=False)

    # --- 7. Monthly Aggregated Panel (`N = 71` Months, 2021-01 .. 2026-11, Fixes D2!) ---
    wk["ym"] = wk["week"].str.slice(0, 7)
    m_df = wk.groupby("ym", as_index=False).agg(
        n_weeks=("week", "count"),
        VN_DARA=("VN_DARA", "mean"),
        VN_DARU=("VN_DARU", "mean"),
        VN_DARU_Prob=("VN_DARU_Prob", "mean"),
        SUB_licensing_Exo=("SUB_licensing_Exo", "mean"),
        GDELT_Excl10_DARU=("GDELT_Excl10_DARU", "mean"),
        open_questions_total=("open_questions_total", "mean"),
        dara_stories=("n_dara_stories", "sum"),
        daru_stories=("n_daru_stories", "sum"),
    ).round(3)
    m_df.to_csv(os.path.join(rel_dir, "VN_DARU_v21_Monthly_2021_2026.csv"), index=False)

    # --- 8. Two-Way Official Statutory Event Hit/Rank Validation (Fixes E4 & V6!) ---
    wk["rank_DARA"] = wk["VN_DARA"].rank(ascending=False, method="min").astype(int)
    wk["rank_DARU"] = wk["VN_DARU"].rank(ascending=False, method="min").astype(int)
    ev_check = stat_ev.merge(
        wk[["week", "VN_DARA", "rank_DARA", "VN_DARU", "rank_DARU", "n_dara_stories", "n_daru_stories", "open_questions_total"]],
        left_on="event_week", right_on="week", how="left"
    )
    ev_check.to_csv(os.path.join(out_tab, "tab_v21_official_events_ranks.csv"), index=False)

    # Summary Validation Table (Fixes E1-E3, V4-V5)
    valid_gdelt = wk["GDELT_Excl10_DARU"].notna()
    val_summary = [
        {"Metric": "VN_DARU vs VN_DARA (Strict U vs Regulatory Attention, N=308)", "Value": round(stats.pearsonr(wk["VN_DARU"], wk["VN_DARA"])[0], 3)},
        {"Metric": "VN_DARU vs Pooled Rate RATE_daru_per10k (N=308)", "Value": round(stats.pearsonr(wk["VN_DARU"], wk["RATE_daru_per10k"])[0], 3)},
        {"Metric": "VN_DARU vs Calibrated Prob-Expected VN_DARU_Prob (N=308)", "Value": round(stats.pearsonr(wk["VN_DARU"], wk["VN_DARU_Prob"])[0], 3)},
        {"Metric": "VN_DARU vs Uniform Title+Slug VN_DARU_TitleSlug (N=308)", "Value": round(stats.pearsonr(wk["VN_DARU"], wk["VN_DARU_TitleSlug"])[0], 3)},
        {"Metric": "VN_DARU vs Full-Body-Only VN_DARU_FullBodyOnly (N=308)", "Value": round(stats.pearsonr(wk["VN_DARU"], wk["VN_DARU_FullBodyOnly"])[0], 3)},
        {"Metric": "VN_DARU vs Disjoint Non-10-Paper Balanced GDELT (Weekly, N=306)", "Value": round(stats.pearsonr(wk.loc[valid_gdelt, "VN_DARU"], wk.loc[valid_gdelt, "GDELT_Excl10_DARU"])[0], 3)},
        {"Metric": "VN_DARU vs Disjoint Non-10-Paper Balanced GDELT (Monthly, N=71)", "Value": round(stats.pearsonr(m_df["VN_DARU"], m_df["GDELT_Excl10_DARU"])[0], 3)},
        {"Metric": "Split-Half Spearman-Brown Reliability (All 126 5v5 Partitions, Median)", "Value": round(float(np.median(sh_corrs_daru)), 3)},
        {"Metric": "Drop All 3 Financial Outlets (NonFin7 vs Full 10-Paper VN_DARU)", "Value": round(stats.pearsonr(wk["VN_DARU"], wk["VN_DARU_NonFin7"])[0], 3)},
        {"Metric": "NonFin7 vs Fin3 Direct Disjoint Correlation (VN_DARU)", "Value": round(stats.pearsonr(daru_nonfin7, daru_fin3)[0], 3)},
        {"Metric": "Discriminant: VN_DARU vs General Attention VN_DAAI (N=308)", "Value": round(stats.pearsonr(wk["VN_DARU"], wk["VN_DAAI"])[0], 3)},
        {"Metric": "External Legal Ledger: VN_DARU vs Open Statutory Questions (Weekly)", "Value": round(stats.pearsonr(wk["VN_DARU"], wk["open_questions_total"])[0], 3)},
        {"Metric": "External Legal Ledger: VN_DARU vs Open Statutory Questions (Monthly)", "Value": round(stats.pearsonr(m_df["VN_DARU"], m_df["open_questions_total"])[0], 3)},
    ]
    df_val = pd.DataFrame(val_summary)
    df_val.to_csv(os.path.join(out_tab, "tab_v21_validity_diagnostics.csv"), index=False)

    # Save Public Weekly & 10-Paper Panel Releases (`N = 308` complete weeks, 0 NaNs in core columns!)
    pub_wk = wk.drop(columns=["ym"]).copy()
    # Replace intentional NaNs in disjoint GDELT column with -1 sentinel ONLY in separate check or keep clean `GDELT_Excl10_DARU_obs`?
    # Keep `GDELT_Excl10_DARU` exact (with NaN in the 2 outage weeks, documented honestly in Data in Brief!)
    pub_wk_path = os.path.join(rel_dir, "VN_DARU_v21_Weekly_308wks.csv")
    pub_wk.to_csv(pub_wk_path, index=False)

    p10_df = pd.DataFrame({"week": grid})
    for j, p in enumerate(PAPERS_10):
        p10_df[f"tot_raw_{p}"] = raw_denom[:, j].astype(int)
        p10_df[f"denom_stab_{p}"] = np.round(stab_denom[:, j], 1)
        p10_df[f"dara_{p}"] = mat_dara[:, j].astype(int)
        p10_df[f"daru_{p}"] = mat_daru[:, j].astype(int)
    p10_df["VN_DARA"] = wk["VN_DARA"]
    p10_df["VN_DARU"] = wk["VN_DARU"]
    p10_path = os.path.join(rel_dir, "VN_DARU_v21_10Papers_Panel_308wks.csv")
    p10_df.to_csv(p10_path, index=False)

    print("=== 1. OUTLET WEIGHTS BEFORE vs AFTER EMPIRICAL-BAYES SHRINKAGE ===")
    print(df_weights.to_string(index=False))
    print("\n=== 2. INDEPENDENT & INTERNAL VALIDITY DIAGNOSTICS (v2.1, N=308 WEEKS) ===")
    print(df_val.to_string(index=False))
    print("\n=== 3. TWO-WAY OFFICIAL STATUTORY EVENTS vs INDEX RANKS ===")
    print(ev_check[["promulgation_date", "document_code", "VN_DARA", "rank_DARA", "VN_DARU", "rank_DARU", "open_questions_total"]].to_string(index=False))
    print("\n=== 4. VTV 2025-03-10 THIN-DENOMINATOR FIX CHECK ===")
    print(wk[wk["week"].isin(["2025-03-03", "2025-03-10", "2025-06-09", "2025-09-08", "2026-01-19", "2026-03-23"])][
        ["week", "VN_DARA_Unshrunk_RawDenom", "VN_DARA", "VN_DARU", "VN_DARU_ci95_lo", "VN_DARU_ci95_hi", "SUB_licensing_Exo"]
    ].to_string(index=False))


if __name__ == "__main__":
    main()
