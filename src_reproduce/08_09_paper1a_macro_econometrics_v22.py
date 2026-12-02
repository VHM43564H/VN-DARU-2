"""
VN-DARU v2.2 — Step 08+09 (Paper 1A): Macro Econometrics, Block-Bootstrap Structural Breaks,
Stacked 3-Way Bitcoin Decoupling, Portfolio-Spread Sensitivity & Multi-Bound TOST Equivalence
---------------------------------------------------------------------------------------------
Addresses Referee Critiques D1-D6, E7 (Strict Separation from Paper 3):
  - D1 (H1): Andrews (1993) unknown-break `sup-Wald` with Circular Block Bootstrap p-values
        (`B = 499`, block lengths `L in {8, 13, 26}` weeks); Bai-Perron (`m = 0..4` by BIC)
        with Bai (1997) 90% confidence intervals on break dates; omits naive p-values and BFs
        on data-selected breaks (`>=2025-02-24`), testing inference strictly on pre-specified
        statutory dates (`Directive 05`, `Law 71`, `Resolution 05`).
  - D2 (H2): Stacked regression `[z(VN_DARU); z(Foreign_Reg)]` (`N = 616` series-weeks) with
        week-clustered + Bartlett HAC covariance testing the 3-way interaction `Foreign x BTC x Post`.
  - D3 & D4: Keeps ONLY aggregate/portfolio-level volatility applications in Paper 1A (moving
        all 85-firm micro panels & 48-model firm specification curves exclusively to Paper 3);
        places full 97-week portfolio-spread sensitivity table in main text; names firm-excluded
        series accurately (`Licensing news excluding articles naming sample firms`).
  - D5: `VN-Index` TOST equivalence across three bounds (`+/-0.10, +/-0.15, +/-0.20 SD`)
        translated into exact physical weekly volatility percentage points!
  - D6: Places `Approx_JZS_BF10` ("JZS-type Bayes factor approximated from the HAC t-statistic")
        in a secondary column after frequentist estimates, SEs, 95% CIs, and p-values.
"""

import math
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import numpy as np
import pandas as pd
from scipy import integrate, stats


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
    tss = np.sum((y - y.mean()) ** 2)
    r2 = 1.0 - np.sum(resid ** 2) / max(tss, 1e-16)
    return beta, se, z, pvals, r2, cov, maxlags


def approx_jzs_bf10(t_stat: float, n_eff: float, df: float, r_scale: float = 0.70710678) -> str:
    """JZS-type Bayes factor approximated from the test statistic (Rouder et al. 2009, r = 0.707)."""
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


def zstd(v) -> np.ndarray:
    a = np.asarray(v, dtype=float)
    s = np.std(a, ddof=1)
    return (a - np.mean(a)) / (s if s > 0 else 1.0)


def sup_wald_scan(yz: np.ndarray, trim: int) -> tuple[float, int, np.ndarray]:
    T = len(yz)
    f_vals = np.zeros(T)
    for idx in range(trim, T - trim):
        d_post = (np.arange(T) >= idx).astype(float)
        _, _, z, _, _, _, _ = ols_hac(yz, np.column_stack([np.ones(T), d_post]))
        f_vals[idx] = float(z[1] ** 2)
    best_idx = int(np.argmax(f_vals))
    return float(f_vals[best_idx]), best_idx, f_vals


def circular_block_bootstrap_supwald(yz: np.ndarray, trim: int, block_lengths=(8, 13, 26), B: int = 499, seed: int = 20261202) -> dict:
    """Computes empirical Circular Block Bootstrap p-values for Andrews sup-Wald under H0 (no break)."""
    rng = np.random.default_rng(seed)
    T = len(yz)
    e0 = yz - np.mean(yz)
    obs_supf, _, _ = sup_wald_scan(yz, trim)
    out = {}
    for L in block_lengths:
        e_circ = np.concatenate([e0, e0[:L]])
        n_blocks = int(math.ceil(T / L))
        exceed = 0
        sup_draws = np.zeros(B)
        for b in range(B):
            starts = rng.integers(0, T, size=n_blocks)
            yb = np.concatenate([e_circ[s:s + L] for s in starts])[:T]
            sfb, _, _ = sup_wald_scan(yb, trim)
            sup_draws[b] = sfb
            if sfb >= obs_supf:
                exceed += 1
        out[L] = {
            "p_boot": round((1.0 + exceed) / (B + 1.0), 4),
            "cv95_boot": round(float(np.percentile(sup_draws, 95.0)), 2),
            "cv99_boot": round(float(np.percentile(sup_draws, 99.0)), 2),
        }
    return out


def bai_perron_with_ci90(y: np.ndarray, weeks: list[str], max_breaks: int = 4, min_seg: int = 46):
    """Bai-Perron (1998, 2003) global DP multiple break selection + Bai (1997) 90% break-date CIs."""
    T = len(y)
    csum = np.concatenate([[0.0], np.cumsum(y)])
    csum2 = np.concatenate([[0.0], np.cumsum(y * y)])

    def seg_ssr(i: int, j: int) -> float:
        ln = j - i
        s1 = csum[j] - csum[i]
        s2 = csum2[j] - csum2[i]
        return max(0.0, float(s2 - (s1 * s1) / ln))

    ssr_mat = np.full((T + 1, T + 1), np.inf)
    for i in range(T):
        for j in range(i + min_seg, T + 1):
            ssr_mat[i, j] = seg_ssr(i, j)

    results = []
    ssr0 = ssr_mat[0, T]
    results.append({"m_breaks": 0, "break_indices": [], "SSR": ssr0, "BIC": T * math.log(ssr0 / T) + math.log(T)})

    dp = {0: {t: (ssr_mat[0, t], []) for t in range(min_seg, T + 1)}}
    for m in range(1, max_breaks + 1):
        dp[m] = {}
        for t in range((m + 1) * min_seg, T + 1):
            best_v, best_b = np.inf, None
            for prev_t in range(m * min_seg, t - min_seg + 1):
                if prev_t in dp[m - 1]:
                    cand = dp[m - 1][prev_t][0] + ssr_mat[prev_t, t]
                    if cand < best_v:
                        best_v, best_b = cand, dp[m - 1][prev_t][1] + [prev_t]
            if best_b is not None:
                dp[m][t] = (best_v, best_b)
        if T in dp[m]:
            sm, bm = dp[m][T]
            bic_m = T * math.log(max(sm, 1e-12) / T) + (2 * m + 1) * math.log(T)
            results.append({"m_breaks": m, "break_indices": bm, "SSR": sm, "BIC": bic_m})

    # Compute Bai (1997) 90% CI around each break (`c_0.90 = 7.69` for symmetric two-sided Picard density)
    for r in results:
        bks = r["break_indices"]
        if not bks:
            r["break_weeks_ci90"] = "None"
            continue
        pts = [0] + bks + [T]
        u_res = np.zeros(T)
        means = []
        for s_i in range(len(pts) - 1):
            a, b = pts[s_i], pts[s_i + 1]
            mu_s = float(np.mean(y[a:b]))
            means.append(mu_s)
            u_res[a:b] = y[a:b] - mu_s
        # HAC long-run variance of residuals
        L_bw = nw_auto_lag(T)
        lrv = float(np.mean(u_res ** 2))
        for lag in range(1, L_bw + 1):
            w = 1.0 - lag / (L_bw + 1.0)
            lrv += 2.0 * w * float(np.sum(u_res[lag:] * u_res[:-lag]) / T)
        lrv = max(lrv, 1e-6)

        ci_strs = []
        for k_i, bk in enumerate(bks):
            delta = abs(means[k_i + 1] - means[k_i])
            # Bai (1997) 90% half-width in weeks: ceil(7.69 * lrv / delta^2)
            hw = int(math.ceil(7.69 * lrv / max(delta ** 2, 1e-4)))
            lo_i = max(0, bk - hw)
            hi_i = min(T - 1, bk + hw)
            ci_strs.append(f"{weeks[bk]} [{weeks[lo_i]}, {weeks[hi_i]}]")
        r["break_weeks_ci90"] = "; ".join(ci_strs)
    return results


def stacked_cluster_hac(df_stack: pd.DataFrame, y_col: str, x_cols: list[str], time_col: str):
    """Stacked OLS with Bartlett HAC across weeks (which simultaneously clusters by week across the 2 series!)."""
    times = np.sort(df_stack[time_col].unique())
    t_map = {t: i for i, t in enumerate(times)}
    t_idx = df_stack[time_col].map(t_map).values
    T = len(times)
    y = df_stack[y_col].values.astype(float)
    X = df_stack[x_cols].values.astype(float)
    n, k = X.shape

    beta, _, _, _ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    XtX_inv = np.linalg.inv(X.T @ X)

    # Sum scores within each week t (`g_t = sum_{s in {DARU, FGN}} X_{s,t} u_{s,t}`), then apply Bartlett HAC across T weeks!
    G = np.zeros((T, k))
    np.add.at(G, t_idx, X * resid[:, None])
    maxlags = nw_auto_lag(T)
    S = G.T @ G
    for lag in range(1, maxlags + 1):
        w = 1.0 - lag / (maxlags + 1.0)
        Gam = G[lag:].T @ G[:-lag]
        S += w * (Gam + Gam.T)
    dof = (T / max(T - 1, 1)) * ((n - 1) / max(n - k, 1))
    cov = dof * (XtX_inv @ S @ XtX_inv)
    se = np.sqrt(np.maximum(np.diag(cov), 1e-16))
    z = beta / se
    pvals = 2.0 * (1.0 - stats.norm.cdf(np.abs(z)))
    return beta, se, z, pvals, cov, T


def main():
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    wk_path = os.path.join(base_dir, "release_public", "VN_DARU_v22_Weekly_308wks.csv")
    m_path = os.path.join(base_dir, "release_public", "VN_DARU_v22_Monthly_2021_2026.csv")
    mkt_path = os.path.join(base_dir, "data", "processed", "weekly_market_benchmarks_2021_2026.csv")
    out_tab = os.path.join(base_dir, "outputs", "tables")
    out_fig = os.path.join(base_dir, "outputs", "figures")
    os.makedirs(out_tab, exist_ok=True)
    os.makedirs(out_fig, exist_ok=True)

    wk = pd.read_csv(wk_path)
    m_df = pd.read_csv(m_path)
    mkt = pd.read_csv(mkt_path)
    df = wk.merge(mkt, on="week", how="left")
    df["dt"] = pd.to_datetime(df["week"])
    T = len(df)
    assert T == 308

    # =========================================================================
    # D1 (H1): Unknown-Break sup-Wald + Circular Block Bootstrap + Bai-Perron 90% CIs
    # =========================================================================
    trim = int(round(0.15 * T))
    bb_rows = []
    scan_all = []
    for ser_col in ["VN_DARU", "VN_DARA"]:
        yz = zstd(df[ser_col].values)
        sup_f, b_idx, f_vec = sup_wald_scan(yz, trim)
        bb = circular_block_bootstrap_supwald(yz, trim, block_lengths=(8, 13, 26), B=499)
        for c_i in range(trim, T - trim):
            scan_all.append({"Series": ser_col, "cand_week": df["week"].iloc[c_i], "Wald_F": round(float(f_vec[c_i]), 2)})
        bb_rows.append({
            "Series": ser_col,
            "Estimated_Break_Week": df["week"].iloc[b_idx],
            "sup_Wald_F": round(sup_f, 2),
            "Andrews_5pct_CV": 8.85,
            " Andrews_1pct_CV": 12.35,
            "BlockBoot_p_L8w": bb[8]["p_boot"],
            "BlockBoot_p_L13w": bb[13]["p_boot"],
            "BlockBoot_p_L26w": bb[26]["p_boot"],
            "BlockBoot_95pct_CV_L13w": bb[13]["cv95_boot"],
        })
    df_bb = pd.DataFrame(bb_rows)
    df_bb.to_csv(os.path.join(out_tab, "tab_v22_h1_supwald_blockboot.csv"), index=False)
    pd.DataFrame(scan_all).to_csv(os.path.join(out_tab, "tab_v22_supwald_scan_216.csv"), index=False)
    print("=== D1 (PART A): ANDREWS SUP-WALD + CIRCULAR BLOCK BOOTSTRAP (L = 8, 13, 26 WEEKS) ===")
    print(df_bb.to_string(index=False))

    bp_rows = []
    for ser_col in ["VN_DARU", "VN_DARA"]:
        res_bp = bai_perron_with_ci90(zstd(df[ser_col].values), df["week"].tolist(), max_breaks=4, min_seg=46)
        min_bic = min(x["BIC"] for x in res_bp)
        for x in res_bp:
            bp_rows.append({
                "Series": ser_col,
                "m_Breaks": x["m_breaks"],
                "Estimated_Breaks_with_90pct_CI": x["break_weeks_ci90"],
                "SSR": round(x["SSR"], 2),
                "BIC": round(x["BIC"], 2),
                "BIC_Optimal": int(abs(x["BIC"] - min_bic) < 1e-9),
            })
    df_bp = pd.DataFrame(bp_rows)
    df_bp.to_csv(os.path.join(out_tab, "tab_v22_bai_perron_breaks.csv"), index=False)
    print("\n=== D1 (PART B): BAI-PERRON MULTIPLE STRUCTURAL BREAKS WITH 90% CONFIDENCE INTERVALS ===")
    print(df_bp.to_string(index=False))

    # Pre-Specified Statutory Breaks vs Descriptive Data-Selected Regime (Fixes Post-Selection Inference in D1!)
    h1_rows = []
    t_trend = (np.arange(T) - T / 2.0) / 100.0
    for ser_col in ["VN_DARU", "VN_DARA"]:
        yz = zstd(df[ser_col].values)
        est_bk_wk = df_bb.loc[df_bb["Series"] == ser_col, "Estimated_Break_Week"].iloc[0]
        specs_h1 = [
            (f"Descriptive Data-Selected Break (>={est_bk_wk}, Level)", est_bk_wk, False, False, True),
            ("Pre-Specified: PM Directive 05/CT-TTg (>=2025-03-03, Level)", "2025-03-03", False, False, False),
            ("Pre-Specified: PM Directive 05/CT-TTg (>=2025-03-03, + Trend + AR1)", "2025-03-03", True, True, False),
            ("Pre-Specified: Law 71/2025/QH15 Passage (>=2025-06-09, Level)", "2025-06-09", False, False, False),
            ("Pre-Specified: Law 71/2025/QH15 Passage (>=2025-06-09, + Trend + AR1)", "2025-06-09", True, True, False),
            ("Pre-Specified: Resolution 05/2025/NQ-CP (>=2025-09-08, + Trend + AR1)", "2025-09-08", True, True, False),
        ]
        for lbl, cut_wk, add_tr, add_ar, is_data_selected in specs_h1:
            d_post = (df["week"] >= cut_wk).astype(float).values
            if add_ar:
                yu = yz[1:]
                cols = [np.ones(T - 1), d_post[1:]] + ([t_trend[1:]] if add_tr else []) + [yz[:-1]]
            else:
                yu = yz
                cols = [np.ones(T), d_post] + ([t_trend] if add_tr else [])
            Xu = np.column_stack(cols)
            b, se, z, pv, r2, _, _ = ols_hac(yu, Xu)
            # D1 rule: NEVER report naive p-value or BF on a data-selected break!
            h1_rows.append({
                "Series": ser_col,
                "Specification": lbl,
                "Delta_SD": round(float(b[1]), 3),
                "HAC_SE": round(float(se[1]), 3),
                "CI95": f"[{b[1]-1.96*se[1]:+.3f}, {b[1]+1.96*se[1]:+.3f}]",
                "HAC_z": "--- (data-selected)" if is_data_selected else f"{z[1]:.2f}",
                "p_value": "--- (see sup-Wald)" if is_data_selected else f"{pv[1]:.4f}",
                "Approx_JZS_BF10": "---" if is_data_selected else approx_jzs_bf10(z[1], len(yu), len(yu) - Xu.shape[1]),
                "R2_pct": round(100.0 * r2, 1),
            })
    df_h1 = pd.DataFrame(h1_rows)
    df_h1.to_csv(os.path.join(out_tab, "tab_v22_h1_regime_models.csv"), index=False)
    print("\n=== D1 (PART C): H1 PRE-SPECIFIED STATUTORY REGIME TESTS (NO POST-SELECTION P-VALUES) ===")
    print(df_h1.to_string(index=False))

    # =========================================================================
    # D2 (H2): Stacked 3-Way Regression Testing `Foreign x BTC x Post` (`N = 616`)
    # =========================================================================
    df_btc = df.dropna(subset=["btc_rv_cc"]).copy().reset_index(drop=True)
    btc_z = zstd(df_btc["btc_rv_cc"].values)

    h2_rows = []
    for split_lbl, cut_wk in [("Post-Directive05 (>=2025-03-03)", "2025-03-03"), ("Post-Law71 (>=2025-06-09)", "2025-06-09")]:
        d_post = (df_btc["week"] >= cut_wk).astype(float).values
        # Individual series models
        for y_col, y_nm in [
            ("VN_DARU", "1. Domestic Strict Uncertainty (VN-DARU)"),
            ("VN_DARA", "2. Domestic Regulatory Attention (VN-DARA)"),
            ("RATE_foreign_reg_per10k", "3. Excluded Foreign Crypto Reg News"),
        ]:
            yz = zstd(df_btc[y_col].values)
            X = np.column_stack([np.ones(len(df_btc)), btc_z, d_post, btc_z * d_post])
            b, se, z, pv, _, cov, _ = ols_hac(yz, X)
            ps = b[1] + b[3]
            pse = math.sqrt(max(1e-16, cov[1, 1] + cov[3, 3] + 2.0 * cov[1, 3]))
            h2_rows.append({
                "Regime_Split": split_lbl,
                "Series_or_Test": y_nm,
                "Pre_BTC_Beta": round(float(b[1]), 3),
                "Pre_SE": round(float(se[1]), 3),
                "Post_BTC_Beta": round(float(ps), 3),
                "Post_SE": round(float(pse), 3),
                "Slope_Change_or_3Way_Diff": round(float(b[3]), 3),
                "SE": round(float(se[3]), 3),
                "CI95": f"[{b[3]-1.96*se[3]:+.3f}, {b[3]+1.96*se[3]:+.3f}]",
                "z_stat": round(float(z[3]), 2),
                "p_value": round(float(pv[3]), 4),
                "Approx_JZS_BF10": approx_jzs_bf10(z[3], len(df_btc), len(df_btc) - 4),
            })

        # Stacked 3-Way Regression (`[z(VN_DARU); z(Foreign)]`, N = 616, clustered/HAC by week!)
        part_dom = pd.DataFrame({
            "week": df_btc["week"], "y": zstd(df_btc["VN_DARU"].values),
            "btc": btc_z, "post": d_post, "fgn": 0.0,
        })
        part_fgn = pd.DataFrame({
            "week": df_btc["week"], "y": zstd(df_btc["RATE_foreign_reg_per10k"].values),
            "btc": btc_z, "post": d_post, "fgn": 1.0,
        })
        st = pd.concat([part_dom, part_fgn], ignore_index=True)
        st["c0"] = 1.0
        st["btc_x_post"] = st["btc"] * st["post"]
        st["btc_x_fgn"] = st["btc"] * st["fgn"]
        st["post_x_fgn"] = st["post"] * st["fgn"]
        st["btc_x_post_x_fgn"] = st["btc"] * st["post"] * st["fgn"]
        x_st = ["c0", "btc", "post", "fgn", "btc_x_post", "btc_x_fgn", "post_x_fgn", "btc_x_post_x_fgn"]
        bs, ses, zs, pvs, _, T_st = stacked_cluster_hac(st, "y", x_st, "week")
        # Index 5 is Pre difference (Foreign - Domestic), Index 7 is 3-way interaction (Foreign x BTC x Post)!
        h2_rows.append({
            "Regime_Split": split_lbl,
            "Series_or_Test": "4. Stacked 3-Way Diff: (Foreign - VN-DARU) x BTC_RV x Post (N=616)",
            "Pre_BTC_Beta": round(float(bs[5]), 3),
            "Pre_SE": round(float(ses[5]), 3),
            "Post_BTC_Beta": round(float(bs[5] + bs[7]), 3),
            "Post_SE": np.nan,
            "Slope_Change_or_3Way_Diff": round(float(bs[7]), 3),
            "SE": round(float(ses[7]), 3),
            "CI95": f"[{bs[7]-1.96*ses[7]:+.3f}, {bs[7]+1.96*ses[7]:+.3f}]",
            "z_stat": round(float(zs[7]), 2),
            "p_value": round(float(pvs[7]), 4),
            "Approx_JZS_BF10": approx_jzs_bf10(zs[7], T_st, T_st - 8),
        })
    df_h2 = pd.DataFrame(h2_rows)
    df_h2.to_csv(os.path.join(out_tab, "tab_v22_h2_stacked_3way.csv"), index=False)
    print("\n=== D2: STACKED 3-WAY BITCOIN INTERACTION & FOREIGN-NEWS CONTRAST ===")
    print(df_h2.to_string(index=False))

    # =========================================================================
    # D3, D4, D5, D6: Macro/Portfolio Volatility Application (97-Week Spread + Multi-Bound TOST)
    # =========================================================================
    df_m = df.dropna(subset=["broker_rv", "ctrl_rv", "btc_rv_cc", "vnindex_rv", "vnindex_lvol"]).copy().reset_index(drop=True)
    df_m["spread_rv_pct"] = 100.0 * (df_m["broker_rv"] - df_m["ctrl_rv"])
    df_m["vni_rv_pct"] = 100.0 * df_m["vnindex_rv"]
    df_m["spread_lag1"] = df_m["spread_rv_pct"].shift(1)
    df_m["vni_lag1"] = df_m["vni_rv_pct"].shift(1)
    df_m = df_m.dropna(subset=["spread_lag1", "vni_lag1"]).copy().reset_index(drop=True)

    s25 = df_m[df_m["week"] >= "2025-01-06"].copy().reset_index(drop=True)
    sd_sp_pct = float(s25["spread_rv_pct"].std(ddof=1))
    sd_vni_pct = float(s25["vni_rv_pct"].std(ddof=1))

    s25["y_sp"] = (s25["spread_rv_pct"] - s25["spread_rv_pct"].mean()) / sd_sp_pct
    s25["lag_sp_z"] = zstd(s25["spread_lag1"].values)
    s25["btc_z"] = zstd(s25["btc_rv_cc"].values)
    s25["vni_rv_z"] = zstd(s25["vni_rv_pct"].values)
    s25["vni_vol_z"] = zstd(s25["vnindex_lvol"].values)
    s25["x_lic_all"] = zstd(s25["SUB_licensing"].values)
    s25["x_lic_excl_firms"] = zstd(s25["SUB_licensing_Exo"].values)
    s25["x_lic_u_excl_firms"] = zstd(s25["SUB_licensing_U_Exo"].values)
    s25["x_daru"] = zstd(s25["VN_DARU"].values)

    top3_wks = set(s25.sort_values("SUB_licensing_Exo", ascending=False)["week"].head(3))
    top5_wks = set(s25.sort_values("SUB_licensing_Exo", ascending=False)["week"].head(5))

    sp_specs = [
        ("1. All Licensing News (Unfiltered)", s25, "x_lic_all", ["lag_sp_z", "btc_z"]),
        ("2. Licensing News Excluding Articles Naming Sample Firms", s25, "x_lic_excl_firms", ["lag_sp_z", "btc_z"]),
        ("3. Strict-U Licensing News Excluding Sample-Firm Articles", s25, "x_lic_u_excl_firms", ["lag_sp_z", "btc_z"]),
        ("4. Headline Strict Policy Uncertainty (VN-DARU)", s25, "x_daru", ["lag_sp_z", "btc_z"]),
        ("5. Firm-Excluded Licensing + VN-Index RV & Log Volume Controls", s25, "x_lic_excl_firms", ["lag_sp_z", "btc_z", "vni_rv_z", "vni_vol_z"]),
        ("6. Drop Res 05 Promulgation Week (2025-09-08)", s25[s25["week"] != "2025-09-08"], "x_lic_excl_firms", ["lag_sp_z", "btc_z"]),
        ("7. Drop Top 3 Licensing Weeks", s25[~s25["week"].isin(top3_wks)], "x_lic_excl_firms", ["lag_sp_z", "btc_z"]),
        ("8. Drop Top 5 Licensing Weeks", s25[~s25["week"].isin(top5_wks)], "x_lic_excl_firms", ["lag_sp_z", "btc_z"]),
        ("9. Post-Law 71 Window (>=2025-06-09)", s25[s25["week"] >= "2025-06-09"], "x_lic_excl_firms", ["lag_sp_z", "btc_z"]),
        ("10. Post-Res 05 Window (>=2025-09-15)", s25[s25["week"] >= "2025-09-15"], "x_lic_excl_firms", ["lag_sp_z", "btc_z"]),
    ]
    sp_rows = []
    for lbl, sub_d, xc, ctrls in sp_specs:
        yv = sub_d["y_sp"].values
        Xv = np.column_stack([np.ones(len(sub_d)), sub_d[xc].values] + [sub_d[c].values for c in ctrls])
        b, se, z, pv, r2, _, _ = ols_hac(yv, Xv)
        sp_rows.append({
            "Specification": lbl,
            "N_Weeks": len(sub_d),
            "Std_Beta": round(float(b[1]), 3),
            "Effect_pp_Weekly_Vol": round(float(b[1] * sd_sp_pct), 3),
            "HAC_SE": round(float(se[1]), 3),
            "CI95": f"[{b[1]-1.96*se[1]:+.3f}, {b[1]+1.96*se[1]:+.3f}]",
            "HAC_z": round(float(z[1]), 2),
            "p_value": round(float(pv[1]), 4),
            "R2_pct": round(100.0 * r2, 1),
            "Approx_JZS_BF10": approx_jzs_bf10(z[1], len(sub_d), len(sub_d) - Xv.shape[1]),
        })
    df_sp = pd.DataFrame(sp_rows)
    df_sp.to_csv(os.path.join(out_tab, "tab_v22_h3_portfolio_spread_97wks.csv"), index=False)
    print("\n=== D3 & D4: MAIN-TEXT 97-WEEK PORTFOLIO-SPREAD SENSITIVITY TABLE ===")
    print(df_sp.to_string(index=False))

    # D5: Multi-Bound TOST Equivalence on Aggregate `VN-Index` Weekly Volatility (`+/-0.10, +/-0.15, +/-0.20 SD` + physical pp!)
    yv_vni = zstd(s25["vni_rv_pct"].values)
    Xv_vni = np.column_stack([np.ones(len(s25)), s25["x_lic_excl_firms"].values, zstd(s25["vni_lag1"].values), s25["btc_z"].values])
    bv, sev, zv, pvv, _, _, _ = ols_hac(yv_vni, Xv_vni)

    tost_rows = []
    for bd in [0.10, 0.15, 0.20]:
        p_lo = 1.0 - stats.norm.cdf((bv[1] - (-bd)) / sev[1])
        p_hi = stats.norm.cdf((bv[1] - bd) / sev[1])
        p_tost = max(p_lo, p_hi)
        tost_rows.append({
            "Equivalence_Bound_SD": f"+/- {bd:.2f} SD",
            "Equivalence_Bound_Weekly_Vol_pp": f"+/- {bd * sd_vni_pct:.3f} pp",
            "VNIndex_Std_Beta": round(float(bv[1]), 3),
            "VNIndex_Effect_pp": round(float(bv[1] * sd_vni_pct), 4),
            "HAC_SE": round(float(sev[1]), 3),
            "CI90_TwoOneSided_SD": f"[{bv[1]-1.645*sev[1]:+.3f}, {bv[1]+1.645*sev[1]:+.3f}]",
            "CI95_SD": f"[{bv[1]-1.96*sev[1]:+.3f}, {bv[1]+1.96*sev[1]:+.3f}]",
            "TOST_p_value": round(float(p_tost), 4),
            "Rejects_Outside_Bound_5pct": int(p_tost < 0.05),
            "Approx_JZS_BF10": approx_jzs_bf10(zv[1], len(s25), len(s25) - 4),
        })
    df_tost = pd.DataFrame(tost_rows)
    df_tost.to_csv(os.path.join(out_tab, "tab_v22_vni_tost_equivalence.csv"), index=False)
    print("\n=== D5: VN-INDEX MULTI-BOUND TOST EQUIVALENCE IN SD & PHYSICAL VOLATILITY PERCENTAGE POINTS ===")
    print(df_tost.to_string(index=False))

    # Direct Wald Test of Clarifying vs Creating News (per 10k articles)
    X_asym = np.column_stack([
        np.ones(len(s25)),
        s25["RATE_creating_exo_per10k"].values,
        s25["RATE_resolving_exo_per10k"].values,
        s25["lag_sp_z"].values,
        s25["btc_z"].values,
    ])
    ba, sea, za, pva, _, cova, _ = ols_hac(s25["y_sp"].values, X_asym)
    diff_cr = float(ba[2] - ba[1])
    diff_se = math.sqrt(max(1e-16, cova[2, 2] + cova[1, 1] - 2.0 * cova[1, 2]))
    diff_z = diff_cr / diff_se
    diff_p = 2.0 * (1.0 - stats.norm.cdf(abs(diff_z)))
    pd.DataFrame([{
        "Beta_Creating_per10k": round(float(ba[1]), 3),
        "SE_Creating": round(float(sea[1]), 3),
        "p_Creating": round(float(pva[1]), 4),
        "Beta_Clarifying_per10k": round(float(ba[2]), 3),
        "SE_Clarifying": round(float(sea[2]), 3),
        "p_Clarifying": round(float(pva[2]), 4),
        "Wald_Diff_Clarifying_minus_Creating": round(diff_cr, 3),
        "Diff_SE": round(diff_se, 3),
        "Diff_z": round(diff_z, 2),
        "Diff_p": round(diff_p, 4),
    }]).to_csv(os.path.join(out_tab, "tab_v22_asymmetric_wald.csv"), index=False)

    # =========================================================================
    # Publication-Grade Figures for Paper 1A (v2.2)
    # =========================================================================
    plt.rcParams.update({"font.size": 8.8, "axes.titlesize": 9.8, "axes.labelsize": 8.8})

    # Figure 1: VN-DARU v2.2 (Pooled Rate + Bootstrap 95% CI) vs VN-DARA & Statutory Open Questions
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(9.2, 5.8), sharex=True, gridspec_kw={"height_ratios": [2.2, 1.1]})
    ax1.fill_between(df["dt"], df["VN_DARU_ci95_lo"], df["VN_DARU_ci95_hi"], color="#fca5a5", alpha=0.45, label="VN-DARU 95% Bootstrap CI")
    ax1.plot(df["dt"], df["VN_DARA"], color="#94a3b8", lw=1.0, alpha=0.85, label="VN-DARA (Domestic Regulatory Attention, Mean=100)")
    ax1.plot(df["dt"], df["VN_DARU"], color="#b91c1c", lw=1.45, label="VN-DARU v2.2 (Strict Policy Uncertainty, Pooled Rate Mean=100)")
    for dt_s, lbl_ev in [
        ("2025-03-03", "Dir. 05"), ("2025-06-09", "Law 71"), ("2025-09-08", "Res. 05"),
        ("2026-01-19", "Dec. 96"), ("2026-03-23", "Circ. 32"), ("2026-07-13", "Dec. 284"),
    ]:
        d_ev = pd.to_datetime(dt_s)
        ax1.axvline(d_ev, color="#1e293b", ls="--", lw=0.8, alpha=0.7)
        ax1.text(d_ev, ax1.get_ylim()[1] * 0.90 if ax1.get_ylim()[1] > 0 else 750, f" {lbl_ev}", fontsize=7.5, rotation=90, va="top")
    ax1.set_ylabel("Index (2021–2026 Mean = 100)")
    ax1.set_title("Panel A: Weekly Vietnamese Digital-Asset Regulatory Uncertainty (VN-DARU v2.2) vs. Attention (VN-DARA)", fontweight="bold")
    ax1.legend(loc="upper left", frameon=False, fontsize=7.8)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    ax2.step(df["dt"], df["open_questions_total"], where="post", color="#0f766e", lw=1.6, label="Unresolved Statutory Licensing Questions (19-Item Legal Ledger)")
    ax2.fill_between(df["dt"], 0, df["open_questions_total"], step="post", color="#99f6e4", alpha=0.35)
    ax2.set_ylabel("Open Questions")
    ax2.set_xlabel("ISO Week (Monday, 2021-01-04 to 2026-11-23, N = 308 Complete Weeks)")
    ax2.set_title("Panel B: External Statutory Open-Questions Ledger Across 16 Official Legal Instruments", fontweight="bold")
    ax2.legend(loc="upper left", frameon=False, fontsize=7.8)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    fig.tight_layout()
    fig.savefig(os.path.join(out_fig, "fig1_v22_daru_vs_dara_timeline.png"), dpi=300)
    plt.close(fig)

    # Figure 2: Andrews sup-Wald Scan + Domain-Matched GDELT_Excl10 Validation
    df_sc = pd.DataFrame(scan_all)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.4, 3.9))
    for sc_nm, col in [("VN_DARU", "#b91c1c"), ("VN_DARA", "#1d4ed8")]:
        sub_sc = df_sc[df_sc["Series"] == sc_nm]
        ax1.plot(pd.to_datetime(sub_sc["cand_week"]), sub_sc["Wald_F"], lw=1.5, color=col, label=sc_nm)
    ax1.axhline(8.85, color="#475569", ls="--", lw=1.0, label="Andrews 5% Asymptotic CV (8.85)")
    ax1.axhline(df_bb.loc[0, "BlockBoot_95pct_CV_L13w"], color="#0f766e", ls=":", lw=1.2, label=f"Block-Bootstrap 95% CV ({df_bb.loc[0, 'BlockBoot_95pct_CV_L13w']:.1f})")
    ax1.set_title("Panel A: Andrews Unknown-Break sup-Wald Scan", fontweight="bold")
    ax1.set_ylabel("HAC Wald F-Statistic")
    ax1.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax1.legend(loc="upper left", frameon=False, fontsize=7.4)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    m_v = m_df.dropna(subset=["GDELT_Excl10_DARU"])
    ax2.plot(pd.to_datetime(m_v["ym"] + "-01"), m_v["VN_DARU"], color="#b91c1c", lw=1.6, label="10-Outlet VN-DARU v2.2 (Monthly)")
    ax2.plot(pd.to_datetime(m_v["ym"] + "-01"), m_v["GDELT_Excl10_DARU"], color="#0f766e", lw=1.4, ls="--", label="Domain-Matched GDELT_Excl10")
    r_m = stats.pearsonr(m_v["VN_DARU"], m_v["GDELT_Excl10_DARU"])[0]
    ax2.set_title(f"Panel B: Disjoint Domain-Matched Benchmark (r = {r_m:.3f})", fontweight="bold")
    ax2.set_ylabel("Monthly Index (Mean = 100)")
    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax2.legend(loc="upper left", frameon=False, fontsize=7.4)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    fig.tight_layout()
    fig.savefig(os.path.join(out_fig, "fig2_v22_supwald_and_validation.png"), dpi=300)
    plt.close(fig)

    # Figure 3: Monthly DARU/DARA Share (A8 Divergence) & Portfolio-Spread Sensitivity Forest Plot
    ms_df = pd.read_csv(os.path.join(out_tab, "tab_v22_monthly_u_share_of_dara.csv"))
    ms_df["dt"] = pd.to_datetime(ms_df["ym"] + "-01")
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.6, 4.1))
    valid_ms = ms_df[ms_df["dara_stories"] >= 5]
    ax1.plot(valid_ms["dt"], 100.0 * valid_ms["u_to_dara_ratio"], color="#b91c1c", marker="o", markersize=3.2, lw=1.3, label="Strict U Share of DARA (%)")
    ax1.fill_between(valid_ms["dt"], 100.0 * valid_ms["ci95_lo"], 100.0 * valid_ms["ci95_hi"], color="#fca5a5", alpha=0.35, label="95% Binomial CI")
    ax1.axvline(pd.to_datetime("2026-03-01"), color="#1e293b", ls="--", lw=0.9)
    ax1.text(pd.to_datetime("2026-03-01"), 88, " Circ. 15 & 32\n Clarification", fontsize=7.3, va="top")
    ax1.set_ylim(0, 100)
    ax1.set_ylabel("Strict Uncertainty Share of DARA (%)")
    ax1.set_title("Panel A: Monthly DARU / DARA Ratio (Months >= 5 Stories)", fontweight="bold")
    ax1.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax1.legend(loc="lower left", frameon=False, fontsize=7.5)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    y_pos = np.arange(len(df_sp))[::-1]
    ax2.axvline(0.0, color="#64748b", ls="--", lw=1.0)
    ax2.errorbar(
        df_sp["Std_Beta"].values, y_pos, xerr=1.96 * df_sp["HAC_SE"].values,
        fmt="o", color="#1d4ed8", ecolor="#93c5fd", elinewidth=1.8, capsize=3, markersize=4.5,
    )
    short_lbls = [s.split(". ", 1)[1][:36] for s in df_sp["Specification"]]
    ax2.set_yticks(y_pos)
    ax2.set_yticklabels(short_lbls, fontsize=7.3)
    ax2.set_xlabel("Standardized Effect on Brokerage–Control Volatility Spread (95% HAC CI)")
    ax2.set_title("Panel B: 97-Week Portfolio-Spread Sensitivity", fontweight="bold")
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    fig.tight_layout()
    fig.savefig(os.path.join(out_fig, "fig3_v22_divergence_and_spread_forest.png"), dpi=300)
    plt.close(fig)

    print("\n[OK] Completed all Paper 1A v2.2 macro econometric tables & figures.")


if __name__ == "__main__":
    main()
