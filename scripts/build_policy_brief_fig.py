"""
VN-DARU Policy Brief (Issue No. 01 — v2.1 Edition) — 300-DPI Executive Graphic Generator
----------------------------------------------------------------------------------------
Generates `briefs/Issue01_2026H2/fig_brief01_exec.png` directly from `VN_DARU_Weekly_Index.csv` (v2.1).
"""

import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import numpy as np
import pandas as pd


def main():
    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    wk_path = os.path.join(repo_root, "docs", "downloads", "VN_DARU_Weekly_Index.csv")
    out_dir = os.path.join(repo_root, "briefs", "Issue01_2026H2")
    os.makedirs(out_dir, exist_ok=True)

    df = pd.read_csv(wk_path)
    df["dt"] = pd.to_datetime(df["week"])
    sub = df[df["dt"] >= "2024-01-01"].copy().reset_index(drop=True)
    sub["ma4_u"] = sub["VN_DARU"].rolling(4, min_periods=1).mean()
    sub["ma4_a"] = sub["VN_DARA"].rolling(4, min_periods=1).mean()

    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 8.2,
        "axes.spines.top": False,
        "axes.spines.right": False,
    })

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.4, 3.3), gridspec_kw={"width_ratios": [1.35, 1.0]})

    # Panel A: Strict VN-DARU (with 95% Bootstrap Bands) vs VN-DARA (2024-2026)
    ax1.fill_between(sub["dt"], sub["VN_DARU_ci95_lo"], sub["VN_DARU_ci95_hi"], color="#93c5fd", alpha=0.38, label="95% Bootstrap CI")
    ax1.plot(sub["dt"], sub["ma4_u"], color="#0f172a", lw=1.9, label="Strict VN-DARU (4W-MA)")
    ax1.plot(sub["dt"], sub["ma4_a"], color="#d97706", lw=1.35, ls="--", label="VN-DARA Attention (4W-MA)")
    ax1.axhline(100.0, color="#dc2626", ls=":", lw=0.95)

    for d_str, lbl, col in [
        ("2025-03-03", "Dir. 05/CT-TTg", "#0369a1"),
        ("2025-06-09", "Law 71", "#15803d"),
        ("2025-09-08", "Res. 05", "#b91c1c"),
        ("2026-01-19", "Dec. 96", "#7c2d12"),
    ]:
        d_ts = pd.Timestamp(d_str)
        ax1.axvline(d_ts, color=col, ls="--", lw=0.85, alpha=0.75)
        ax1.text(d_ts, 880, lbl, fontsize=6.9, fontweight="bold", color=col, rotation=90, ha="right", va="top")

    ax1.set_ylim(0, 960)
    ax1.set_xlim(pd.Timestamp("2024-01-01"), pd.Timestamp("2026-12-01"))
    ax1.xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1, 7]))
    ax1.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
    ax1.set_ylabel("Index (2021–2026 Mean = 100)")
    ax1.set_title("A. Strict VN-DARU vs. VN-DARA (2024–2026, N = 308 Wks)", fontweight="bold", loc="left", fontsize=8.7)
    ax1.legend(loc="upper left", frameon=True, facecolor="white", edgecolor="none", fontsize=7.0)

    # Panel B: Quarterly Exogenous Licensing, AML & Official Open Statutory Questions (2025Q1 - 2026Q4)
    df["yq"] = df["dt"].dt.year.astype(str) + "Q" + df["dt"].dt.quarter.astype(str)
    q_df = df[df["yq"] >= "2025Q1"].groupby("yq", as_index=False)[
        ["SUB_licensing_Exo", "SUB_aml_fatf", "VN_DARU"]
    ].mean()
    x = np.arange(len(q_df))
    w = 0.25
    ax2.bar(x - w, q_df["VN_DARU"], width=w, color="#0f172a", alpha=0.9, label="Headline VN-DARU")
    ax2.bar(x, q_df["SUB_licensing_Exo"], width=w, color="#1d4ed8", alpha=0.88, label="Exogenous Licensing")
    ax2.bar(x + w, q_df["SUB_aml_fatf"], width=w, color="#7c3aed", alpha=0.85, label="AML/FATF")
    ax2.axhline(100.0, color="#dc2626", ls=":", lw=0.95)
    ax2.set_xticks(x)
    ax2.set_xticklabels(q_df["yq"].tolist(), fontsize=7.7)
    ax2.set_ylabel("Quarterly Mean (2021–2026 Mean = 100)")
    ax2.set_title("B. Quarterly Policy Uncertainty Drivers (2025Q1–2026Q4*)", fontweight="bold", loc="left", fontsize=8.7)
    ax2.legend(loc="upper right", frameon=True, facecolor="white", edgecolor="none", fontsize=7.0)

    fig.tight_layout(pad=0.8)
    out_png = os.path.join(out_dir, "fig_brief01_exec.png")
    fig.savefig(out_png, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"[OK] Saved {out_png} (300 DPI)")


if __name__ == "__main__":
    main()
