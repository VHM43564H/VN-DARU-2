"""
VN-DARU Policy Brief (Issue No. 01 — v2.2 Edition) — 300-DPI Executive Graphic Generator
----------------------------------------------------------------------------------------
Generates `briefs/Issue01_2026H2/fig_brief01_exec.png` directly from `VN_DARU_Weekly_Index.csv` (v2.2).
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
        "font.size": 8.1,
        "axes.spines.top": False,
        "axes.spines.right": False,
    })

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.4, 3.25), gridspec_kw={"width_ratios": [1.38, 1.0]})

    ymax = max(float(sub["VN_DARU_ci95_hi"].max()), float(sub["ma4_u"].max())) * 1.08
    ax1.fill_between(sub["dt"], sub["VN_DARU_ci95_lo"], sub["VN_DARU_ci95_hi"], color="#fca5a5", alpha=0.36, label="95% Bootstrap CI")
    ax1.plot(sub["dt"], sub["ma4_u"], color="#991b1b", lw=1.85, label="VN-DARU v2.2 (Strict U, 4W-MA)")
    ax1.plot(sub["dt"], sub["ma4_a"], color="#1d4ed8", lw=1.3, ls="--", label="VN-DARA Attention (4W-MA)")
    ax1.axhline(100.0, color="#475569", ls=":", lw=0.9)

    for d_str, lbl, col in [
        ("2025-03-03", "Dir. 05", "#0369a1"),
        ("2025-06-09", "Law 71", "#15803d"),
        ("2025-09-08", "Res. 05", "#b91c1c"),
        ("2026-01-19", "Dec. 96", "#7c2d12"),
        ("2026-03-23", "Circ. 32", "#0f766e"),
        ("2026-07-13", "Dec. 284", "#6d28d9"),
    ]:
        d_ts = pd.Timestamp(d_str)
        ax1.axvline(d_ts, color=col, ls="--", lw=0.8, alpha=0.75)
        ax1.text(d_ts, ymax * 0.94, lbl, fontsize=6.7, fontweight="bold", color=col, rotation=90, ha="right", va="top")

    ax1.set_ylim(0, ymax)
    ax1.set_xlim(pd.Timestamp("2024-01-01"), pd.Timestamp("2026-12-01"))
    ax1.xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1, 7]))
    ax1.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
    ax1.set_ylabel("Index (2021–2026 Mean = 100)")
    ax1.set_title("A. Strict VN-DARU v2.2 vs. VN-DARA (2024–2026, Pooled Rate Mean=100)", fontweight="bold", loc="left", fontsize=8.5)
    ax1.legend(loc="upper left", frameon=True, facecolor="white", edgecolor="none", fontsize=6.9)

    df["yq"] = df["dt"].dt.year.astype(str) + "Q" + df["dt"].dt.quarter.astype(str)
    q_df = df[df["yq"] >= "2025Q1"].groupby("yq", as_index=False)[
        ["VN_DARU", "VN_DARA", "SUB_licensing_Exo"]
    ].mean()
    x = np.arange(len(q_df))
    w = 0.26
    ax2.bar(x - w, q_df["VN_DARU"], width=w, color="#991b1b", alpha=0.9, label="VN-DARU (Strict U)")
    ax2.bar(x, q_df["VN_DARA"], width=w, color="#1d4ed8", alpha=0.85, label="VN-DARA (Attention)")
    ax2.bar(x + w, q_df["SUB_licensing_Exo"], width=w, color="#0f766e", alpha=0.85, label="Lic. (Excl. Sample Firms)")
    ax2.axhline(100.0, color="#475569", ls=":", lw=0.9)
    ax2.set_xticks(x)
    ax2.set_xticklabels(q_df["yq"].tolist(), fontsize=7.6)
    ax2.set_ylabel("Quarterly Mean (2021–2026 Mean = 100)")
    ax2.set_title("B. Quarterly Uncertainty vs. Attention (2025Q1–2026Q4*)", fontweight="bold", loc="left", fontsize=8.5)
    ax2.legend(loc="upper right", frameon=True, facecolor="white", edgecolor="none", fontsize=6.9)

    fig.tight_layout(pad=0.8)
    out_png = os.path.join(out_dir, "fig_brief01_exec.png")
    fig.savefig(out_png, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"[OK] Saved {out_png} (300 DPI)")


if __name__ == "__main__":
    main()
