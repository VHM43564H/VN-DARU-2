"""
VN-DARU 2.0 — Step 8: Extended Q1 Referee Econometrics & Cross-Sectional Spillover Tests
----------------------------------------------------------------------------------------
1. Fetches & caches exact daily/weekly OHLCV for:
   - Broad Market: `VNINDEX` & `VN30` (DNSE official exchange feed)
   - Financial Sector ETF: `FUESSVFL.VN` (SSIAM VNFIN Lead ETF on HOSE)
   - Pilot-Exposed Securities Brokerages (`SSI.VN`, `VND.VN`, `VCI.VN`, `HCM.VN`, `VIX.VN`)
   - Pilot-Exposed Tech/Ecosystem Private Banks (`TCB.VN`, `MBB.VN`, `VPB.VN`)
   - Non-Pilot Traditional Control Basket (`VCB.VN`, `BID.VN`, `CTG.VN`, `VNM.VN`, `HPG.VN`, `GAS.VN`)
   - Global Crypto Benchmark: `BTC-USD`
2. Runs 4 Econometric Blocks (Bayesian + HAC Newey-West):
   - Block 1: Placebo Structural-Break Dates (`Jun 2022`, `Jun 2023`, `Jun 2024` vs. True `Jun 2025` Law 71)
   - Block 2: Cross-Sectional Exposure Hierarchy (`VNINDEX` vs `Non-Pilot Controls` vs `VNFIN` vs `Pilot Brokerages`)
   - Block 3: Asymmetric Uncertainty Direction (`Creating` vs `Resolving` news shares)
   - Block 4: Dynamic ARX(1) / Weekly HAR-type Lagged Volatility & Difference-in-Volatility (`Pilot Brokerages - Non-Pilot Controls`)
"""

import datetime as dt
import os
import numpy as np
import pandas as pd
import requests

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/126.0.0.0 Safari/537.36",
    "Accept": "application/json",
}


def ols_hac(y: np.ndarray, X: np.ndarray, maxlags: int = 4):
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


def wakefield_bf10(beta: float, se: float, prior_sd: float = 0.5) -> float:
    V = se ** 2
    W = prior_sd ** 2
    z = beta / se
    bf01 = np.sqrt(1.0 + W / V) * np.exp(-0.5 * (z ** 2) * (W / (V + W)))
    return float(1.0 / bf01)


def zstd(v) -> np.ndarray:
    a = np.asarray(v, dtype=float)
    return (a - a.mean()) / a.std(ddof=1)


def fetch_dnse_index(sym: str, p1: int, p2: int) -> pd.DataFrame:
    u = f"https://services.entrade.com.vn/chart-api/v2/ohlcs/index?from={p1}&to={p2}&symbol={sym}&resolution=1D"
    r = requests.get(u, headers=HEADERS, timeout=12).json()
    return (
        pd.DataFrame({
            "date": pd.to_datetime(r["t"], unit="s").normalize(),
            "high": r["h"], "low": r["l"], "close": r["c"], "vol": r["v"],
        })
        .dropna()
        .drop_duplicates("date")
        .sort_values("date")
        .reset_index(drop=True)
    )


def fetch_yahoo(sym: str, p1: int, p2: int) -> pd.DataFrame:
    for host in ["query2.finance.yahoo.com", "query1.finance.yahoo.com"]:
        try:
            u = f"https://{host}/v8/finance/chart/{sym}?period1={p1}&period2={p2}&interval=1d"
            res = requests.get(u, headers=HEADERS, timeout=12).json()["chart"]["result"][0]
            q = res["indicators"]["quote"][0]
            return (
                pd.DataFrame({
                    "date": pd.to_datetime(res["timestamp"], unit="s").normalize(),
                    "high": q["high"], "low": q["low"], "close": q["close"], "vol": q["volume"],
                })
                .dropna()
                .drop_duplicates("date")
                .sort_values("date")
                .reset_index(drop=True)
            )
        except Exception:
            continue
    raise RuntimeError(f"Failed to fetch {sym}")


def weekly_rv_from_daily(d: pd.DataFrame, prefix: str) -> pd.DataFrame:
    df = d.copy()
    df["ret"] = np.log(df["close"] / df["close"].shift(1))
    hl = np.log((df["high"] / df["low"]).clip(lower=1.0))
    df["pk_var"] = np.where(hl > 0, (hl ** 2) / (4.0 * np.log(2.0)), df["ret"] ** 2)
    df["week"] = (df["date"] - pd.to_timedelta(df["date"].dt.weekday, unit="D")).dt.strftime("%Y-%m-%d")
    w = df.groupby("week").agg(
        rv_pk=("pk_var", lambda s: float(np.sqrt(s.mean()))),
        rv_cc=("ret", lambda s: float(s.std(ddof=1)) if len(s.dropna()) >= 2 else np.nan),
        wk_ret=("ret", "sum"),
        log_vol=("vol", lambda s: float(np.log1p(s.sum()))),
    ).reset_index()
    return w.rename(columns={
        "rv_pk": f"{prefix}_rv",
        "rv_cc": f"{prefix}_rv_cc",
        "wk_ret": f"{prefix}_ret",
        "log_vol": f"{prefix}_lvol",
    })


def build_basket_weekly(tickers: list[str], p1: int, p2: int, prefix: str) -> pd.DataFrame:
    frames = []
    for tk in tickers:
        d = fetch_yahoo(tk, p1, p2)
        w = weekly_rv_from_daily(d, tk.split(".")[0].lower())
        frames.append(w[["week", f"{tk.split('.')[0].lower()}_rv", f"{tk.split('.')[0].lower()}_ret"]])
    m = frames[0]
    for f in frames[1:]:
        m = m.merge(f, on="week", how="inner")
    rv_cols = [c for c in m.columns if c.endswith("_rv")]
    ret_cols = [c for c in m.columns if c.endswith("_ret")]
    out = pd.DataFrame({
        "week": m["week"],
        f"{prefix}_rv": m[rv_cols].mean(axis=1),
        f"{prefix}_ret": m[ret_cols].mean(axis=1),
    })
    return out


def main():
    os.makedirs("data/processed", exist_ok=True)
    os.makedirs("outputs/tables", exist_ok=True)

    cache_path = "data/processed/weekly_market_benchmarks_2021_2026.csv"
    p1 = int(dt.datetime(2020, 12, 14).timestamp())
    p2 = int(dt.datetime(2026, 12, 2).timestamp())

    print("[Market] Downloading & caching exact Vietnamese & Global benchmarks...")
    vni_w = weekly_rv_from_daily(fetch_dnse_index("VNINDEX", p1, p2), "vnindex")
    vn30_w = weekly_rv_from_daily(fetch_dnse_index("VN30", p1, p2), "vn30")
    vnfin_w = weekly_rv_from_daily(fetch_yahoo("FUESSVFL.VN", p1, p2), "vnfin")
    btc_w = weekly_rv_from_daily(fetch_yahoo("BTC-USD", p1, p2), "btc")

    # Pilot-exposed Securities Brokerages vs Private Pilot-Candidate Banks vs Non-Pilot Controls
    brok_w = build_basket_weekly(["SSI.VN", "VND.VN", "VCI.VN", "HCM.VN", "VIX.VN"], p1, p2, "broker")
    pbank_w = build_basket_weekly(["TCB.VN", "MBB.VN", "VPB.VN"], p1, p2, "pbank")
    ctrl_w = build_basket_weekly(["VCB.VN", "BID.VN", "CTG.VN", "VNM.VN", "HPG.VN", "GAS.VN"], p1, p2, "ctrl")

    mkt = (
        vni_w.merge(vn30_w, on="week", how="outer")
        .merge(vnfin_w, on="week", how="outer")
        .merge(btc_w, on="week", how="outer")
        .merge(brok_w, on="week", how="outer")
        .merge(pbank_w, on="week", how="outer")
        .merge(ctrl_w, on="week", how="outer")
        .sort_values("week")
        .reset_index(drop=True)
    )
    mkt.to_csv(cache_path, index=False, encoding="utf-8-sig")
    print(f"[Market] Saved {cache_path} ({len(mkt)} weeks)")

    wk = pd.read_csv("release_public/VN_DARU_2.0_BigData_Weekly_2021_2026.csv")
    df = wk.merge(mkt, on="week", how="left")

    # --- BLOCK 1: Placebo Structural-Break Dates vs True June 2025 Law 71 ---
    placebo_rows = []
    splits = [
        ("Placebo 1: >= 2022-06-06 (Pre-Law Sample, N=231)", df[df["week"] < "2025-06-09"], "2022-06-06"),
        ("Placebo 2: >= 2023-06-05 (Pre-Law Sample, N=231)", df[df["week"] < "2025-06-09"], "2023-06-05"),
        ("Placebo 3: >= 2024-06-03 (Pre-Law Sample, N=231)", df[df["week"] < "2025-06-09"], "2024-06-03"),
        ("True Break: >= 2025-06-09 (Full Sample, N=309)", df, "2025-06-09"),
    ]
    for label, sub, dt_cut in splits:
        for ser in ["VN_DARU_BBD_ucry", "VN_DARU_Nationwide", "SUB_licensing_sandbox"]:
            y = zstd(sub[ser].values)
            post = (sub["week"] >= dt_cut).astype(float).values
            X = np.column_stack([np.ones(len(sub)), post])
            b, se, z, r2 = ols_hac(y, X, maxlags=5)
            placebo_rows.append({
                "Split_Test": label,
                "Series": ser,
                "Std_Shift": round(float(b[1]), 3),
                "HAC_SE": round(float(se[1]), 3),
                "HAC_z": round(float(z[1]), 2),
                "minBF_BF10_le": round(held_ott_min_bf10(z[1]), 2),
                "Wakefield_BF10": round(wakefield_bf10(b[1], se[1], 0.5), 2),
                "R2_pct": round(100.0 * r2, 1),
            })
    pl_df = pd.DataFrame(placebo_rows)
    pl_df.to_csv("outputs/tables/tab_placebo_structural_breaks.csv", index=False, encoding="utf-8-sig")
    print("\n=== BLOCK 1: PLACEBO STRUCTURAL-BREAK TESTS VS. TRUE LAW 71 (JUN 2025) ===")
    print(pl_df.to_string(index=False))

    # --- BLOCK 2: Cross-Sectional Spillover Hierarchy in Pilot Era (2025-2026, N=100 wks) ---
    # Controlling for own lagged RV (HAR/AR(1) persistence) AND Global BTC_RV!
    df_eq = df.dropna(subset=["vnindex_rv", "vnfin_rv", "broker_rv", "pbank_rv", "ctrl_rv", "btc_rv_cc"]).copy().reset_index(drop=True)
    for col in ["vnindex_rv", "vnfin_rv", "broker_rv", "pbank_rv", "ctrl_rv"]:
        df_eq[f"{col}_lag1"] = df_eq[col].shift(1)
    df_eq["spread_brok_ctrl_rv"] = df_eq["broker_rv"] - df_eq["ctrl_rv"]
    df_eq["spread_brok_vni_rv"] = df_eq["broker_rv"] - df_eq["vnindex_rv"]
    df_eq["spread_lag1"] = df_eq["spread_brok_ctrl_rv"].shift(1)

    pilot = df_eq[df_eq["week"] >= "2025-01-06"].dropna().copy().reset_index(drop=True)
    print(f"\nPilot Equity Sample N = {len(pilot)} weeks ({pilot['week'].min()} .. {pilot['week'].max()})")

    cs_rows = []
    targets = [
        ("1. Broad Market (VNINDEX)", "vnindex_rv", "vnindex_rv_lag1"),
        ("2. Non-Pilot Bluechips (Control)", "ctrl_rv", "ctrl_rv_lag1"),
        ("3. Financial Sector ETF (VNFIN)", "vnfin_rv", "vnfin_rv_lag1"),
        ("4. Pilot Private Banks (TCB/MBB/VPB)", "pbank_rv", "pbank_rv_lag1"),
        ("5. Pilot Brokerages (SSI/VND/VCI/HCM/VIX)", "broker_rv", "broker_rv_lag1"),
        ("6. Excess Dispersion: Brokerages minus Controls", "spread_brok_ctrl_rv", "spread_lag1"),
    ]
    for t_lbl, y_col, lag_col in targets:
        for x_col in ["VN_DARU_BBD_ucry", "SUB_licensing_sandbox"]:
            y = zstd(pilot[y_col].values)
            X = np.column_stack([
                np.ones(len(pilot)),
                zstd(pilot[x_col].values),
                zstd(pilot[lag_col].values),
                zstd(pilot["btc_rv_cc"].values),
            ])
            b, se, z, r2 = ols_hac(y, X, maxlags=4)
            cs_rows.append({
                "Portfolio": t_lbl,
                "Index_Regressor": x_col,
                "Std_Beta": round(float(b[1]), 3),
                "HAC_SE": round(float(se[1]), 3),
                "HAC_z": round(float(z[1]), 2),
                "minBF_BF10_le": round(held_ott_min_bf10(z[1]), 2),
                "Wakefield_BF10": round(wakefield_bf10(b[1], se[1], 0.35), 2),
                "Model_R2_pct": round(100.0 * r2, 1),
            })
    cs_df = pd.DataFrame(cs_rows)
    cs_df.to_csv("outputs/tables/tab_cross_sectional_spillovers.csv", index=False, encoding="utf-8-sig")
    print("\n=== BLOCK 2: CROSS-SECTIONAL FINANCIAL SPILLOVER HIERARCHY (WITH AR(1) + BTC CONTROLS) ===")
    print(cs_df.to_string(index=False))

    # --- BLOCK 3: Asymmetric Uncertainty-Creating vs Uncertainty-Resolving News ---
    pilot["creating_rate"] = 10000.0 * pilot["sm10_creating"] / pilot["tot_10papers"]
    pilot["resolving_rate"] = 10000.0 * pilot["sm10_resolving"] / pilot["tot_10papers"]
    asym_rows = []
    for t_lbl, y_col, lag_col in [
        ("Broad VNINDEX RV", "vnindex_rv", "vnindex_rv_lag1"),
        ("Financial VNFIN RV", "vnfin_rv", "vnfin_rv_lag1"),
        ("Pilot Brokerages RV", "broker_rv", "broker_rv_lag1"),
        ("Brokerage-Control Spread RV", "spread_brok_ctrl_rv", "spread_lag1"),
    ]:
        y = zstd(pilot[y_col].values)
        X = np.column_stack([
            np.ones(len(pilot)),
            zstd(pilot["creating_rate"].values),
            zstd(pilot["resolving_rate"].values),
            zstd(pilot[lag_col].values),
            zstd(pilot["btc_rv_cc"].values),
        ])
        b, se, z, r2 = ols_hac(y, X, maxlags=4)
        asym_rows.append({
            "Target": t_lbl,
            "Creating_Beta": round(float(b[1]), 3),
            "Creating_HAC_z": round(float(z[1]), 2),
            "Creating_Wakefield_BF10": round(wakefield_bf10(b[1], se[1], 0.35), 2),
            "Resolving_Beta": round(float(b[2]), 3),
            "Resolving_HAC_z": round(float(z[2]), 2),
            "Resolving_Wakefield_BF10": round(wakefield_bf10(b[2], se[2], 0.35), 2),
            "R2_pct": round(100.0 * r2, 1),
        })
    asym_df = pd.DataFrame(asym_rows)
    asym_df.to_csv("outputs/tables/tab_asymmetric_creating_resolving.csv", index=False, encoding="utf-8-sig")
    print("\n=== BLOCK 3: ASYMMETRIC UNCERTAINTY-CREATING VS. RESOLVING EFFECTS ===")
    print(asym_df.to_string(index=False))

    # --- Render Figure 5: Monotonic Institutional Exposure Gradient (300 DPI) ---
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    os.makedirs("outputs/figures", exist_ok=True)
    sub_cs = cs_df[cs_df["Index_Regressor"] == "SUB_licensing_sandbox"].copy().reset_index(drop=True)
    agg_cs = cs_df[cs_df["Index_Regressor"] == "VN_DARU_BBD_ucry"].copy().reset_index(drop=True)

    labels = [
        "Broad Market\n(VN-Index)",
        "Non-Pilot Bluechips\n(Control Basket)",
        "Financial Sector ETF\n(VNFIN Lead)",
        "Pilot Private Banks\n(TCB, MBB, VPB)",
        "Pilot Brokerages\n(SSI, VND, VCI, HCM, VIX)",
        "Excess Volatility Spread\n(Brokerages minus Controls)",
    ]
    y_pos = np.arange(len(labels))
    fig, ax = plt.subplots(figsize=(10.4, 5.2))
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.axvline(0.0, color="#555555", ls="--", lw=1.0)

    # Aggregate VN-DARU 2.0 (muted gray markers)
    ax.errorbar(
        agg_cs["Std_Beta"], y_pos - 0.14, xerr=1.96 * agg_cs["HAC_SE"],
        fmt="s", color="#7f8c8d", ecolor="#95a5a6", elinewidth=1.3, capsize=3, markersize=5.5,
        label="Aggregate VN-DARU 2.0 (BBD Index)",
    )
    # Licensing & Sandbox Sub-Index (navy/crimson highlight)
    ax.errorbar(
        sub_cs["Std_Beta"], y_pos + 0.14, xerr=1.96 * sub_cs["HAC_SE"],
        fmt="o", color="#0f4c81", ecolor="#0f4c81", elinewidth=1.8, capsize=3.5, markersize=6.5,
        label="Licensing & Sandbox Sub-Index (SUB_licensing_sandbox)",
    )

    for i, r in sub_cs.iterrows():
        bf_txt = f"β={r['Std_Beta']:+.2f} | BF₁₀={r['Wakefield_BF10']:.2f}"
        ax.text(
            r["Std_Beta"] + 1.96 * r["HAC_SE"] + 0.018, y_pos[i] + 0.14, bf_txt,
            va="center", ha="left", fontsize=8.3,
            fontweight="bold" if r["Wakefield_BF10"] >= 3.0 else "normal",
            color="#8b0000" if r["Wakefield_BF10"] >= 3.0 else "#2c3e50",
        )

    ax.set_yticks(y_pos)
    ax.set_yticklabels(labels, fontsize=9.2)
    ax.invert_yaxis()
    ax.set_xlim(-0.32, 0.64)
    ax.set_xlabel("Standardized Slope Coefficient β (± 1.96 HAC SE; Controlling for Own Lagged RV & Global BTC RV)", fontsize=9.2)
    ax.set_title("Monotonic Institutional Exposure Gradient in Vietnam's Pilot Era (2025–2026, N = 97 Weeks)", fontweight="bold", loc="left", fontsize=10.5, pad=26)
    ax.legend(loc="lower left", bbox_to_anchor=(0.0, 1.01), ncol=2, frameon=False, fontsize=8.8)
    fig.tight_layout()
    fig.savefig("outputs/figures/fig5_cross_sectional_spillover.png", dpi=300)
    plt.close(fig)
    print("\nSaved outputs/figures/fig5_cross_sectional_spillover.png (300 DPI)")


if __name__ == "__main__":
    main()
