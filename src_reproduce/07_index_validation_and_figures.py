"""
VN-DARU 2.0 — Step 7: Complete Index Validation Suite & 300-DPI Publication Figures
-----------------------------------------------------------------------------------
1. Leave-One-Newspaper-Out Jackknife across all 10 Flagship Newspapers (tests CafeF sensitivity)
2. Stationarity & Distributional Diagnostics (`ADF`, `KPSS`, `AR(1)`, `Skewness`, `Kurtosis`)
3. Authentic Top-15 Peak Event Audit (extracts actual top headlines inside each peak week)
4. Substantive Bayesian Validation (`VN-DARU 2.0` + 4 Sub-Indices vs. `BTC` & Domestic `VNFIN`,
   comparing Pre-Law vs. Post-Law 2025-2026 using HAC Newey-West z, Held-Ott minBF & Wakefield BF)
5. Renders 4 publication-grade 300-DPI figures (`outputs/figures/fig1..fig4.png`).
"""

import datetime as dt
import os
import numpy as np
import pandas as pd
import requests
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy import stats

PAPERS_10 = [
    "BaoChinhPhu", "NhanDan", "CafeF", "VnEconomy", "TinNhanhCK",
    "TuoiTre", "ThanhNien", "DanTri", "VietNamNet", "VTV",
]


def adf_stat(x: np.ndarray, lags: int = 4) -> float:
    """Augmented Dickey-Fuller t-statistic with intercept and `lags` lagged differences."""
    y = np.asarray(x, dtype=float)
    dy = np.diff(y)
    n = len(dy)
    Y = dy[lags:]
    cols = [np.ones(len(Y)), y[lags:-1]]
    for k in range(1, lags + 1):
        cols.append(dy[lags - k: n - k])
    X = np.column_stack(cols)
    beta, _, _, _ = np.linalg.lstsq(X, Y, rcond=None)
    res = Y - X @ beta
    s2 = np.sum(res ** 2) / (len(Y) - X.shape[1])
    se = np.sqrt(np.diag(s2 * np.linalg.inv(X.T @ X)))
    return float(beta[1] / se[1])


def kpss_stat(x: np.ndarray, lags: int = 5) -> float:
    """KPSS level-stationarity statistic with Bartlett kernel truncation `lags`."""
    y = np.asarray(x, dtype=float)
    T = len(y)
    e = y - np.mean(y)
    S = np.cumsum(e)
    eta = np.sum(S ** 2) / (T ** 2)
    s2 = np.sum(e ** 2) / T
    for l in range(1, lags + 1):
        w = 1.0 - l / (lags + 1.0)
        s2 += 2.0 * w * np.sum(e[l:] * e[:-l]) / T
    return float(eta / max(s2, 1e-12))


def ols_hac(y: np.ndarray, X: np.ndarray, maxlags: int = 5):
    n, k = X.shape
    beta, _, _, _ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    XtX_inv = np.linalg.inv(X.T @ X)
    S = (X * resid[:, None]).T @ (X * resid[:, None])
    for lag in range(1, maxlags + 1):
        w = 1.0 - lag / (maxlags + 1.0)
        G = (X[lag:] * resid[lag:, None]).T @ (X[:-lag] * resid[:-lag, None])
        S += w * (G + G.T)
    cov = XtX_inv @ S @ XtX_inv * (n / (n - k))
    se = np.sqrt(np.diag(cov))
    z = beta / se
    r2 = 1.0 - np.sum(resid ** 2) / np.sum((y - y.mean()) ** 2)
    return beta, se, z, r2


def held_ott_min_bf10(z: float) -> float:
    az = abs(float(z))
    if az <= 1.0:
        return 1.0
    return float(1.0 / (az * np.exp(-0.5 * az * az) * np.sqrt(np.e)))


def wakefield_bf10(beta: float, se: float, prior_sd: float) -> float:
    V = se ** 2
    W = prior_sd ** 2
    z = beta / se
    bf01 = np.sqrt(1.0 + W / V) * np.exp(-0.5 * (z ** 2) * (W / (V + W)))
    return float(1.0 / bf01)


def fetch_yahoo_ohlcv(sym: str, p1: int, p2: int, headers: dict) -> pd.DataFrame:
    for host in ["query2.finance.yahoo.com", "query1.finance.yahoo.com"]:
        try:
            u = f"https://{host}/v8/finance/chart/{sym}?period1={p1}&period2={p2}&interval=1d"
            res = requests.get(u, headers=headers, timeout=8).json()["chart"]["result"][0]
            q = res["indicators"]["quote"][0]
            return pd.DataFrame({
                "date": pd.to_datetime(res["timestamp"], unit="s").normalize(),
                "high": q["high"], "low": q["low"], "close": q["close"], "vol": q["volume"],
            }).dropna().drop_duplicates("date").sort_values("date")
        except Exception:
            continue
    return pd.DataFrame()


def fetch_weekly_market():
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
        ),
        "Accept": "application/json",
    }
    p1 = int(dt.datetime(2020, 12, 20).timestamp())
    p2 = int(dt.datetime(2026, 12, 2).timestamp())

    # VNFIN (fallback: FUESSVFL.VN = HOSE VNFIN Lead ETF) & VNINDEX (fallback: E1VFVN30.VN)
    mkt = {}
    fallbacks = {"VNFIN": "FUESSVFL.VN", "VNINDEX": "E1VFVN30.VN"}
    for sym in ["VNFIN", "VNINDEX"]:
        d = None
        for _ in range(2):
            try:
                u = f"https://dchart-api.vndirect.com.vn/dchart/history?resolution=D&symbol={sym}&from={p1}&to={p2}"
                r = requests.get(u, headers=headers, timeout=6)
                if r.status_code == 200 and r.text.strip().startswith("{"):
                    j = r.json()
                    if j.get("t"):
                        d = pd.DataFrame({
                            "date": pd.to_datetime(j["t"], unit="s").normalize(),
                            "high": j["h"], "low": j["l"], "close": j["c"], "vol": j["v"],
                        }).dropna().drop_duplicates("date").sort_values("date")
                        break
            except Exception:
                pass
        if d is None or d.empty:
            d = fetch_yahoo_ohlcv(fallbacks[sym], p1, p2, headers)
        if d is None or d.empty:
            mkt[sym] = pd.DataFrame(columns=["week", "rv_std", "rv_pk", "log_vol"])
            continue

        d["ret"] = np.log(d["close"] / d["close"].shift(1))
        hl = np.log((d["high"] / d["low"]).clip(lower=1.0))
        d["pk_var"] = np.where(hl > 0, (hl ** 2) / (4.0 * np.log(2.0)), d["ret"] ** 2)
        d["week"] = (d["date"] - pd.to_timedelta(d["date"].dt.weekday, unit="D")).dt.strftime("%Y-%m-%d")
        w = d.groupby("week").agg(
            rv_std=("ret", lambda s: float(s.std(ddof=1)) if len(s) >= 2 else np.nan),
            rv_pk=("pk_var", lambda s: float(np.sqrt(s.mean()))),
            log_vol=("vol", lambda s: float(np.log1p(s.sum()))),
        ).reset_index()
        mkt[sym] = w

    db = fetch_yahoo_ohlcv("BTC-USD", p1, p2, headers)
    if not db.empty:
        db["ret"] = np.log(db["close"] / db["close"].shift(1))
        db["week"] = (db["date"] - pd.to_timedelta(db["date"].dt.weekday, unit="D")).dt.strftime("%Y-%m-%d")
        mkt["BTC"] = db.groupby("week").agg(btc_rv=("ret", lambda s: float(s.std(ddof=1)))).reset_index()
    else:
        local_cache = "data/processed/weekly_market_benchmarks_2021_2026.csv"
        old = pd.read_csv(local_cache)[["week", "btc_rv_cc"]].rename(columns={"btc_rv_cc": "btc_rv"})
        mkt["BTC"] = old
    return mkt


def main():
    os.makedirs("outputs/tables", exist_ok=True)
    os.makedirs("outputs/figures", exist_ok=True)

    wk = pd.read_csv("release_public/VN_DARU_2.0_BigData_Weekly_2021_2026.csv")
    p10 = pd.read_csv("release_public/VN_DARU_2.0_10Papers_Panel_2021_2026.csv")
    clf = pd.read_csv("data/processed/bigdata_classified_2021_2026.csv", low_memory=False)

    # --- 1. Leave-One-Newspaper-Out Jackknife (10 Flagship Newspapers) ---
    norm_cols = {}
    for p in PAPERS_10:
        tot = p10[f"tot_{p}"]
        cnt = p10[f"n_reg_{p}"]
        sh = np.where(tot >= 20, 10000.0 * cnt / tot, np.nan)
        s = pd.Series(sh)
        norm_cols[p] = s / float(s.std(ddof=1))
    norm_df = pd.DataFrame(norm_cols)
    full_bbd = wk["VN_DARU_BBD"].values

    jk_rows = []
    jk_series = {}
    for drop_p in PAPERS_10:
        keep = [p for p in PAPERS_10 if p != drop_p]
        avg_k = norm_df[keep].mean(axis=1)
        idx_k = (100.0 * avg_k / float(avg_k.mean())).values
        jk_series[drop_p] = idx_k
        pr = stats.pearsonr(full_bbd, idx_k)[0]
        sr = stats.spearmanr(full_bbd, idx_k)[0]
        mad = float(np.mean(np.abs(full_bbd - idx_k)))
        jk_rows.append({
            "Dropped_Newspaper": drop_p,
            "Pearson_r_with_Full": round(pr, 4),
            "Spearman_rho_with_Full": round(sr, 4),
            "Mean_Abs_Diff": round(mad, 2),
            "Max_Peak_Week": wk.loc[int(np.argmax(idx_k)), "week"],
        })
    jk_df = pd.DataFrame(jk_rows).sort_values("Pearson_r_with_Full")
    jk_df.to_csv("outputs/tables/tab_jackknife_10papers.csv", index=False, encoding="utf-8-sig")
    print("=== 1. LEAVE-ONE-NEWSPAPER-OUT JACKKNIFE (10 PAPERS, N=309 WEEKS) ===")
    print(jk_df.to_string(index=False))

    # --- 2. Stationarity & Distributional Diagnostics ---
    diag_rows = []
    for col in [
        "VN_DARU_BBD", "VN_DARU_BBD_ucry", "VN_DARU_Nationwide", "VN_DARU_PolicyPure",
        "VN_DAAI_attention", "SUB_licensing_sandbox", "SUB_aml_fatf", "SUB_tax_accounting", "SUB_property_payment",
    ]:
        s = wk[col].dropna().values
        ar1 = float(np.corrcoef(s[1:], s[:-1])[0, 1])
        diag_rows.append({
            "Series": col,
            "Mean": round(float(np.mean(s)), 2),
            "SD": round(float(np.std(s, ddof=1)), 2),
            "Min": round(float(np.min(s)), 2),
            "Max": round(float(np.max(s)), 2),
            "Skewness": round(float(stats.skew(s)), 2),
            "Kurtosis": round(float(stats.kurtosis(s)), 2),
            "AR1": round(ar1, 3),
            "ADF_lag4": round(adf_stat(s, 4), 3),
            "KPSS_lag5": round(kpss_stat(s, 5), 3),
        })
    diag_df = pd.DataFrame(diag_rows)
    diag_df.to_csv("outputs/tables/tab_timeseries_diagnostics.csv", index=False, encoding="utf-8-sig")
    print("\n=== 2. TIME-SERIES & DISTRIBUTIONAL DIAGNOSTICS (N=309 WEEKS) ===")
    print(diag_df.to_string(index=False))

    # --- 3. Authentic Top-15 Peak Event Audit ---
    vn_reg_live = clf[(clf["is_reg"] == True) & (clf["jurisdiction"].isin(["DOMESTIC", "MIXED"])) & (clf["title"].fillna("").str.len() > 15)].copy()
    top15_wks = wk.sort_values("VN_DARU_BBD", ascending=False).head(15)
    ev_rows = []
    for _, r in top15_wks.iterrows():
        w = r["week"]
        arts = vn_reg_live[vn_reg_live["week"] == w].sort_values("in_sitemap_10", ascending=False)
        top_titles = " | ".join(arts["title"].drop_duplicates().head(2).tolist())[:200]
        ev_rows.append({
            "week": w,
            "VN_DARU_BBD": round(r["VN_DARU_BBD"], 2),
            "VN_DARU_Nationwide": round(r["VN_DARU_Nationwide"], 2),
            "sm10_vn_reg": int(r["sm10_vn_relevant"]),
            "creating_vs_resolving": f"{int(r['sm10_creating'])} / {int(r['sm10_resolving'])}",
            "dominant_headlines": top_titles,
        })
    ev_df = pd.DataFrame(ev_rows)
    ev_df.to_csv("outputs/tables/tab_top15_events_verified.csv", index=False, encoding="utf-8-sig")
    print("\n=== 3. AUTHENTIC TOP-15 PEAK EVENT AUDIT (PRIMARY HEADLINES) ===")
    print(ev_df[["week", "VN_DARU_BBD", "sm10_vn_reg", "creating_vs_resolving", "dominant_headlines"]].to_string(index=False))

    # --- 4. Bayesian Regime Shift & Market Validation (BTC vs Domestic VNFIN) ---
    mkt = fetch_weekly_market()
    mw = wk.copy()
    mw["post_law71"] = (mw["week"] >= "2025-06-09").astype(float)
    mw_btc = mw.merge(mkt["BTC"], on="week", how="inner").dropna(subset=["btc_rv"]).reset_index(drop=True)
    has_vnfin = not mkt["VNFIN"].empty
    if has_vnfin:
        mw_vn = mw_btc.merge(mkt["VNFIN"].rename(columns={"rv_pk": "vnfin_rv", "log_vol": "vnfin_lvol"}), on="week", how="inner").dropna(subset=["vnfin_rv"]).reset_index(drop=True)
    else:
        mw_vn = pd.DataFrame()

    def zstd(v):
        v = np.asarray(v, dtype=float)
        return (v - v.mean()) / v.std(ddof=1)

    bayes_rows = []
    # (A) Structural regime shift Post Law 71 on full 309-week Big Data sample
    for ser in ["VN_DARU_BBD_ucry", "VN_DARU_Nationwide", "SUB_licensing_sandbox", "SUB_tax_accounting", "SUB_aml_fatf", "SUB_property_payment"]:
        y = zstd(mw[ser].values)
        X = np.column_stack([np.ones(len(mw)), mw["post_law71"].values])
        b, se, z, r2 = ols_hac(y, X, maxlags=5)
        bayes_rows.append({
            "Test_Block": "A. Post-Law71 Level Shift (>=Jun2025, N=309)",
            "Variable": ser,
            "Std_Beta": round(float(b[1]), 3),
            "HAC_SE": round(float(se[1]), 3),
            "HAC_z": round(float(z[1]), 2),
            "minBF_Bound_BF10_le": round(held_ott_min_bf10(z[1]), 1),
            "Wakefield_Point_BF10": round(wakefield_bf10(b[1], se[1], prior_sd=0.5), 1),
            "R2_pct": round(100.0 * r2, 1),
        })

    # (B) Market Co-movement: BTC RV vs VN_DARU 2.0 (Full, Pre-Law, Post-Law)
    for sub_lbl, sdf in [("Full Sample", mw_btc), ("Pre-Law (<Jun25)", mw_btc[mw_btc["post_law71"] == 0]), ("Post-Law (>=Jun25)", mw_btc[mw_btc["post_law71"] == 1])]:
        y = zstd(sdf["VN_DARU_BBD_ucry"].values)
        X = np.column_stack([np.ones(len(sdf)), zstd(sdf["btc_rv"].values)])
        b, se, z, r2 = ols_hac(y, X, maxlags=5)
        bayes_rows.append({
            "Test_Block": f"B. BTC_RV -> VN_DARU_BBD ({sub_lbl}, N={len(sdf)})",
            "Variable": "btc_rv",
            "Std_Beta": round(float(b[1]), 3),
            "HAC_SE": round(float(se[1]), 3),
            "HAC_z": round(float(z[1]), 2),
            "minBF_Bound_BF10_le": round(held_ott_min_bf10(z[1]), 1),
            "Wakefield_Point_BF10": round(wakefield_bf10(b[1], se[1], prior_sd=0.5), 2),
            "R2_pct": round(100.0 * r2, 1),
        })

    # (C) Domestic Financial Sector (VNFIN Volatility) in Pilot Era if online
    if not mw_vn.empty:
        pilot = mw_vn[mw_vn["week"] >= "2025-01-06"].copy().reset_index(drop=True)
        for ser in ["VN_DARU_BBD_ucry", "SUB_licensing_sandbox", "SUB_tax_accounting", "SUB_property_payment", "SUB_aml_fatf"]:
            y_vol = zstd(pilot["vnfin_rv"].values)
            X = np.column_stack([np.ones(len(pilot)), zstd(pilot[ser].values), zstd(pilot["btc_rv"].values)])
            b, se, z, r2 = ols_hac(y_vol, X, maxlags=4)
            bayes_rows.append({
                "Test_Block": f"C. Pilot Era (2025-2026, N={len(pilot)}) -> VNFIN Volatility",
                "Variable": ser,
                "Std_Beta": round(float(b[1]), 3),
                "HAC_SE": round(float(se[1]), 3),
                "HAC_z": round(float(z[1]), 2),
                "minBF_Bound_BF10_le": round(held_ott_min_bf10(z[1]), 1),
                "Wakefield_Point_BF10": round(wakefield_bf10(b[1], se[1], prior_sd=0.5), 2),
                "R2_pct": round(100.0 * r2, 1),
            })

    bayes_df = pd.DataFrame(bayes_rows)
    bayes_df.to_csv("outputs/tables/tab_bayesian_validation.csv", index=False, encoding="utf-8-sig")
    print("\n=== 4. BAYESIAN REGIME SHIFT & MARKET VALIDATION ===")
    print(bayes_df.to_string(index=False))

    # --- 5. Render 4 Publication-Grade 300-DPI Figures ---
    dates = pd.to_datetime(wk["week"])
    plt.rcParams.update({"font.size": 9.5, "axes.spines.top": False, "axes.spines.right": False})

    # Figure 1: VN_DARU_BBD & VN_DARU_Nationwide with Legal Milestones
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(11.2, 6.8), sharex=True, gridspec_kw={"height_ratios": [1.2, 1.0]})
    ax1.plot(dates, wk["VN_DARU_BBD"], color="#0f4c81", lw=1.35, label="VN-DARU 2.0 (BBD 10-Newspaper Index, Mean = 100)")
    ax1.axhline(100, color="gray", ls="--", lw=0.8)
    ax1.set_ylim(-15, 690)
    milestones = [
        ("2021-03-01", "MoF Warning\n(Mar 2021)", 535),
        ("2025-03-03", "PM Directive\n(Mar 2025)", 615),
        ("2025-06-09", "Law 71\n(Jun 2025)", 435),
        ("2025-09-08", "Res 05 Pilot\n(Sep 2025)", 615),
        ("2026-01-19", "Licensing\n(Jan 2026)", 465),
    ]
    for m_dt, m_lbl, y_pos in milestones:
        md = pd.to_datetime(m_dt)
        ax1.axvline(md, color="#b22222", ls=":", lw=1.0, alpha=0.8)
        ax2.axvline(md, color="#b22222", ls=":", lw=1.0, alpha=0.8)
        ax1.text(md, y_pos, m_lbl, fontsize=7.5, color="#8b0000", ha="center",
                 bbox=dict(boxstyle="round,pad=0.18", fc="white", ec="#e0e0e0", lw=0.5, alpha=0.92))
    ax1.set_ylabel("BBD Index (Mean = 100)")
    ax1.set_title("Panel A: VN-DARU 2.0 Flagship 10-Newspaper Index (3.58M Articles, Zero Outage)", fontweight="bold", loc="left")
    ax1.legend(loc="upper center", bbox_to_anchor=(0.45, 0.99), frameon=False)

    ax2.plot(dates, wk["VN_DARU_BBD_ucry"], color="#0f4c81", lw=1.2, label="10-Paper BBD (UCRY scale)")
    ax2.plot(dates, wk["VN_DARU_Nationwide"], color="#d95f02", lw=1.1, alpha=0.85, label="Nationwide 165-Domain GDELT+Sitemap (14.26M Articles)")
    ax2.set_ylabel("Standardized (100 ± SD)")
    ax2.set_title(f"Panel B: Convergent Validity Across Independent Big Data Infrastructures", fontweight="bold", loc="left")
    ax2.legend(loc="upper left", frameon=False)
    fig.tight_layout()
    fig.savefig("outputs/figures/fig1_vndaru_v2_bigdata.png", dpi=300)
    plt.close(fig)

    # Figure 2: 4 Institutional Sub-Indices
    fig, axes = plt.subplots(2, 2, figsize=(11.5, 6.2), sharex=True)
    sub_specs = [
        ("SUB_licensing_sandbox", "1. Licensing, Sandbox & Framework Law", "#1b6ca8"),
        ("SUB_aml_fatf", "2. AML/FATF, Fraud & Enforcement", "#c0392b"),
        ("SUB_tax_accounting", "3. Taxation & Accounting Standards", "#27ae60"),
        ("SUB_property_payment", "4. Civil Property vs. Payment Ban / Monetary", "#8e44ad"),
    ]
    for ax, (col, ttl, clr) in zip(axes.flat, sub_specs):
        ax.plot(dates, wk[col], color=clr, lw=1.15)
        ax.axhline(100, color="gray", ls="--", lw=0.7)
        ax.axvline(pd.to_datetime("2025-06-09"), color="#333333", ls=":", lw=0.9)
        ax.set_title(ttl, fontweight="bold", fontsize=9.5, loc="left")
        ax.set_ylabel("Index (Mean=100)")
    fig.suptitle("VN-DARU 2.0 — Four Institutional Sub-Indices (2021–2026)", fontweight="bold", y=1.01)
    fig.tight_layout()
    fig.savefig("outputs/figures/fig2_four_subindices.png", dpi=300, bbox_inches="tight")
    plt.close(fig)

    # Figure 3: Leave-One-Newspaper-Out Jackknife Spaghetti Plot
    fig, ax = plt.subplots(figsize=(10.5, 4.2))
    for p, ser_k in jk_series.items():
        if p != "CafeF":
            ax.plot(dates, ser_k, color="#b0bec5", lw=0.8, alpha=0.65)
    ax.plot(dates, jk_series["CafeF"], color="#e67e22", lw=1.2, label="Leave-out CafeF (9 remaining papers)")
    ax.plot(dates, full_bbd, color="#0f4c81", lw=1.35, label="Full 10-Newspaper VN-DARU 2.0")
    ax.set_title("Leave-One-Newspaper-Out Jackknife Sensitivity (All 10 Flagship Dropouts vs. Full Index)", fontweight="bold", loc="left")
    ax.set_ylabel("BBD Index")
    ax.legend(loc="upper left", frameon=False)
    fig.tight_layout()
    fig.savefig("outputs/figures/fig3_jackknife_10papers.png", dpi=300)
    plt.close(fig)

    # Figure 4: Structural Shift from Imported Foreign News to Domestic Policy & Resolution
    wk["year"] = wk["week"].str[:4]
    yr = wk.groupby("year").agg(
        dom=("nat_vn_relevant", "sum"),
        fgn=("nat_foreign_leak", "sum"),
        cr=("sm10_creating", "sum"),
        rs=("sm10_resolving", "sum"),
    )
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.8, 4.2))
    x = np.arange(len(yr))
    ax1.bar(x, yr["dom"], color="#0f4c81", label="Vietnam-Relevant (Domestic + Mixed)")
    ax1.bar(x, yr["fgn"], bottom=yr["dom"], color="#bdc3c7", label="Foreign Regulatory Leakage (Excluded)")
    ax1.set_xticks(x)
    ax1.set_xticklabels(yr.index)
    ax1.set_title("A. Nationwide Regulatory Discourse vs. Foreign Leakage", fontweight="bold", fontsize=9.5)
    ax1.set_ylabel("Verified Articles / Year")
    ax1.legend(frameon=False, fontsize=8.5)

    ax2.bar(x - 0.18, yr["cr"], width=0.36, color="#c0392b", label="Uncertainty-Creating")
    ax2.bar(x + 0.18, yr["rs"], width=0.36, color="#27ae60", label="Uncertainty-Resolving")
    ax2.set_xticks(x)
    ax2.set_xticklabels(yr.index)
    ax2.set_title("B. Uncertainty-Creating vs. Resolving Coverage (10 Flagships)", fontweight="bold", fontsize=9.5)
    ax2.set_ylabel("Articles / Year")
    ax2.legend(frameon=False, fontsize=8.5)
    fig.tight_layout()
    fig.savefig("outputs/figures/fig4_leakage_and_direction.png", dpi=300)
    plt.close(fig)
    print("\nSaved 4 publication figures (300 DPI) -> outputs/figures/")


if __name__ == "__main__":
    main()
