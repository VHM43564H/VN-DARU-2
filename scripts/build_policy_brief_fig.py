"""
VN-DARU Policy Brief (Issue No. 01 — H2 2026) — 300-DPI Executive Graphic Generator
-----------------------------------------------------------------------------------
Generates `briefs/Issue01_2026H2/fig_brief01_exec.png` directly from `VN_DARU_Weekly_Index.csv`.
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
    sub["ma4"] = sub["VN_DARU_BBD"].rolling(4, min_periods=1).mean()

    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 8.4,
        "axes.spines.top": False,
        "axes.spines.right": False,
    })

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.4, 3.35), gridspec_kw={"width_ratios": [1.32, 1.0]})

    # Panel A: Weekly VN-DARU Trajectory (2024-2026) with H2 2026 Operational Zone
    ax1.axvspan(pd.Timestamp("2026-07-01"), pd.Timestamp("2026-12-05"), color="#e0f2fe", alpha=0.55, label="H2 2026 Review Window")
    ax1.fill_between(sub["dt"], 0, sub["VN_DARU_BBD"], color="#93c5fd", alpha=0.28)
    ax1.plot(sub["dt"], sub["VN_DARU_BBD"], color="#64748b", lw=0.85, alpha=0.65, label="Weekly VN-DARU (Mean=100)")
    ax1.plot(sub["dt"], sub["ma4"], color="#0f172a", lw=1.95, label="4-Week Moving Average")
    ax1.axhline(100.0, color="#dc2626", ls=":", lw=1.0, label="2021–2026 Baseline (100)")

    events = [
        ("2025-03-03", "PM Dir.\n(542.4)", 546, "#0369a1"),
        ("2025-06-09", "Law 71\n& Res 222", 315, "#15803d"),
        ("2025-09-08", "Res 05 Pilot\n(572.0)", 576, "#b91c1c"),
        ("2026-01-19", "Dec 96\nLicensing", 445, "#7c2d12"),
        ("2026-07-13", "AML Wave\n(392.8)", 405, "#6d28d9"),
        ("2026-10-12", "Tax Consult\n(168.1)", 215, "#b45309"),
    ]
    for d_str, lbl, y_pos, col in events:
        d_ts = pd.Timestamp(d_str)
        ax1.axvline(d_ts, color=col, ls="--", lw=0.85, alpha=0.75)
        ax1.text(d_ts, y_pos, lbl, fontsize=6.8, fontweight="bold", color=col,
                 ha="center", va="bottom", bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.86))

    ax1.set_ylim(0, 745)
    ax1.set_xlim(pd.Timestamp("2024-01-01"), pd.Timestamp("2026-12-05"))
    ax1.xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1, 7]))
    ax1.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
    ax1.set_ylabel("VN-DARU Index (2021–2026 Mean = 100)")
    ax1.set_title("A. VN-DARU Trajectory Across Statutory Transition (2024–2026)", fontweight="bold", loc="left", fontsize=8.8)
    ax1.legend(loc="upper left", frameon=True, facecolor="white", edgecolor="none", framealpha=0.92, fontsize=7.0, ncol=2)

    # Panel B: Quarterly Statutory Sub-Index Excess Z-Score Decomposition (2025Q1 - 2026Q4)
    df["yq"] = df["dt"].dt.year.astype(str) + "Q" + df["dt"].dt.quarter.astype(str)
    q_df = df[df["yq"] >= "2025Q1"].groupby("yq", as_index=False)[
        ["SUB_licensing_sandbox", "SUB_tax_accounting", "SUB_aml_fatf", "SUB_property_payment"]
    ].mean()
    x = np.arange(len(q_df))
    w = 0.19
    series_cfg = [
        ("SUB_licensing_sandbox", "Licensing & Sandbox", "#1d4ed8", -1.5 * w),
        ("SUB_tax_accounting", "Tax & Accounting", "#d97706", -0.5 * w),
        ("SUB_aml_fatf", "AML/FATF & KYC", "#7c3aed", 0.5 * w),
        ("SUB_property_payment", "Property & Payment", "#0d9488", 1.5 * w),
    ]
    for col, lbl, c, offset in series_cfg:
        vals = q_df[col].values - 100.0
        ax2.bar(x + offset, vals, width=w, color=c, alpha=0.90, label=lbl)

    ax2.axhline(0.0, color="#334155", lw=0.9)
    ax2.set_xticks(x)
    ax2.set_xticklabels(q_df["yq"].tolist(), fontsize=7.8)
    ax2.set_ylabel("Quarterly Deviation from Mean (SD Units)")
    ax2.set_title("B. Statutory Pillar Drivers by Quarter (2025Q1–2026Q4)", fontweight="bold", loc="left", fontsize=8.8)
    ax2.legend(loc="upper right", frameon=True, facecolor="white", edgecolor="none", framealpha=0.9, fontsize=7.0)

    fig.tight_layout(pad=0.9)
    out_png = os.path.join(out_dir, "fig_brief01_exec.png")
    fig.savefig(out_png, dpi=300)
    plt.close(fig)
    print(f"[OK] Saved {out_png} (300 DPI)")


if __name__ == "__main__":
    main()
