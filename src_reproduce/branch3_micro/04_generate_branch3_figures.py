"""
VN-DARU Branch 3 (Micro / Corporate Finance) — Step 4: 300-DPI Publication Figures
----------------------------------------------------------------------------------
Generates 4 publication-grade 300-DPI figures for the Branch 3 Q1 Corporate Finance paper:
  - fig1_firm_dae_landscape.png         : Top-18 Firms by Digital-Asset Exposure (Pre-2025 vs 2025-2026)
  - fig2_quarterly_did_volatility.png   : Parallel Pre-Trends & 2025-2026 Pilot Divergence (85 Firms)
  - fig3_twoway_fe_forest.png           : Two-Way FE (`Firm FE + Week FE`, N=23,903) Forest & Bayes Factors
  - fig4_corporate_balance_sheet.png    : Charter-Capital Race to 10,000 Bn VND & Bank AML Buffer
"""

import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def main():
    base_dir = r"C:\Users\ZBOOK G6\Downloads\gemini.md\VN-DARU-Branch3-Micro"
    fig_dir = os.path.join(base_dir, "outputs", "figures")
    os.makedirs(fig_dir, exist_ok=True)

    dae = pd.read_csv(os.path.join(base_dir, "data", "processed", "firm_digital_asset_exposure_85.csv"))
    fw = pd.read_csv(os.path.join(base_dir, "data", "processed", "panel_firm_week_2021_2026.csv"))
    qp = pd.read_csv(os.path.join(base_dir, "data", "processed", "panel_firm_quarter_2021_2026.csv"))
    tab2 = pd.read_csv(os.path.join(base_dir, "outputs", "tables", "tab2_panelA_firm_week_fe.csv"))

    plt.rcParams.update({"font.size": 9.3, "axes.spines.top": False, "axes.spines.right": False})

    # --- Figure 1: Top-18 Listed Vietnamese Firms by Digital-Asset Exposure ---
    top = dae.sort_values("raw_dae_full", ascending=False).head(18).iloc[::-1].reset_index(drop=True)
    pre_part = top["corpus_da_pre2025"].values
    post_part = (top["raw_dae_full"] - top["corpus_da_pre2025"]).clip(lower=0).values
    y = np.arange(len(top))
    lbls = [f"{r['ticker']} ({r['sector_group'][:4]})" for _, r in top.iterrows()]

    fig, ax = plt.subplots(figsize=(10.2, 5.8))
    ax.barh(y, pre_part, color="#5c768d", height=0.68, label="Pre-Legislation Gray Area (2021–2024)")
    ax.barh(y, post_part, left=pre_part, color="#d95f02", height=0.68, label="Pilot & Licensing Era Surge (2025–2026 + Disclosures)")
    for i, (_, r) in enumerate(top.iterrows()):
        tot = int(r["raw_dae_full"])
        elig_tag = " [Res05 Eligible]" if r["res05_eligible"] == 1 else ""
        ax.text(tot + 1.5, y[i], f"{tot}{elig_tag}", va="center", fontsize=8.0, color="#222222")
    ax.set_yticks(y)
    ax.set_yticklabels(lbls, fontsize=8.8)
    ax.set_xlim(0, max(top["raw_dae_full"]) * 1.26)
    ax.set_xlabel("Verified Digital-Asset & Pilot-Ecosystem Co-Occurrence Score (Raw Mentions + Weighted Disclosures)")
    ax.set_title("Firm-Level Digital Asset Exposure (Firm_DAE) Across Leading Listed Vietnamese Corporations", fontweight="bold", loc="left", pad=24)
    ax.legend(loc="lower left", bbox_to_anchor=(0.0, 1.01), ncol=2, frameon=False, fontsize=8.8)
    fig.tight_layout()
    fig.savefig(os.path.join(fig_dir, "fig1_firm_dae_landscape.png"), dpi=300)
    plt.close(fig)

    # --- Figure 2: Dynamic Quarterly Trajectory (Parallel Pre-Trends & 2025-2026 Divergence) ---
    fw["yq"] = fw["year"].astype(str) + "Q" + fw["quarter"].astype(str)
    fw["group3"] = np.where(
        (fw["sector_group"] == "BROKERAGE") & (fw["res05_eligible"] == 1),
        "Eligible Pilot Brokerages (N=8)",
        np.where(
            (fw["sector_group"] == "BANK") & (fw["res05_eligible"] == 1),
            "Eligible Tier-1 Banks (N=18)",
            "Non-Pilot Controls & Ineligible Firms (N=59)",
        ),
    )
    q_traj = fw.groupby(["yq", "group3"])["rv_pct"].mean().unstack("group3")
    # Compute demeaned quarterly excess volatility relative to 2021-2024 baseline per group
    pre_mask = [idx[:4] in ("2021", "2022", "2023", "2024") for idx in q_traj.index]
    q_rel = q_traj - q_traj.loc[pre_mask].mean(axis=0)
    spread_series = q_rel["Eligible Pilot Brokerages (N=8)"] - q_rel["Non-Pilot Controls & Ineligible Firms (N=59)"]

    x = np.arange(len(q_rel))
    q_labels = list(q_rel.index)
    cut_idx = q_labels.index("2025Q1") if "2025Q1" in q_labels else 16

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10.8, 6.2), sharex=True, gridspec_kw={"height_ratios": [1.25, 1.0]})
    ax1.plot(x, q_rel["Eligible Pilot Brokerages (N=8)"], "-o", color="#c0392b", lw=1.8, ms=4.5, label="Resolution-05 Eligible Brokerages (N = 8)")
    ax1.plot(x, q_rel["Eligible Tier-1 Banks (N=18)"], "-s", color="#0f4c81", lw=1.5, ms=4.0, label="Resolution-05 Eligible Banks (N = 18)")
    ax1.plot(x, q_rel["Non-Pilot Controls & Ineligible Firms (N=59)"], "--^", color="#7f8c8d", lw=1.3, ms=3.8, label="Non-Pilot Controls & Ineligible Firms (N = 59)")
    ax1.axhline(0, color="#444444", ls=":", lw=0.8)
    ax1.axvline(cut_idx - 0.5, color="#8b0000", ls="--", lw=1.1)
    ax1.text(cut_idx - 0.3, ax1.get_ylim()[1] * 0.80, "2025–2026 Statutory\n& Pilot Transition", fontsize=8.3, color="#8b0000", fontweight="bold")
    ax1.set_ylabel("Δ Weekly Realized Vol. (% vs Pre-2025)")
    ax1.set_title("Panel A: Group-Demeaned Stock Realized Volatility Trajectories (2021Q1–2026Q4)", fontweight="bold", loc="left")
    ax1.legend(loc="upper left", frameon=False, fontsize=8.5)

    bar_colors = ["#95a5a6" if i < cut_idx else "#c0392b" for i in range(len(x))]
    ax2.bar(x, spread_series.values, color=bar_colors, width=0.66, alpha=0.88)
    ax2.axhline(0, color="#333333", lw=0.8)
    ax2.axvline(cut_idx - 0.5, color="#8b0000", ls="--", lw=1.1)
    ax2.set_ylabel("Excess Vol. Spread (% pts)")
    ax2.set_title("Panel B: Difference-in-Differences Volatility Spread (Eligible Brokerages minus Controls)", fontweight="bold", loc="left")
    ax2.set_xticks(x[::2])
    ax2.set_xticklabels(q_labels[::2], rotation=30, fontsize=8.4)
    fig.tight_layout()
    fig.savefig(os.path.join(fig_dir, "fig2_quarterly_did_volatility.png"), dpi=300)
    plt.close(fig)

    # --- Figure 3: Two-Way Fixed Effects (`Firm FE + Week FE`) Forest Plot ---
    plot_specs = [
        ("Full Panel: Aggregate DARU × Res05 Eligible", 0),
        ("Full Panel: Licensing Sub-Index × Res05 Eligible", 1),
        ("Full Panel: Uncertainty-Creating × Res05 Eligible", 13),
        ("Full Panel: Framework-Resolving × Res05 Eligible", 14),
        ("Pilot Era (2025–26): Licensing × Eligible Brokerages", 8),
        ("Pilot Era (2025–26): Licensing × Eligible Banks", 9),
        ("Pilot Era (2025–26): Licensing × Eligible Tech", 10),
    ]
    p_rows = [tab2.iloc[idx] for _, idx in plot_specs]
    p_lbls = [lbl for lbl, _ in plot_specs]
    betas = np.array([r["Std_Beta"] for r in p_rows])
    ses = np.array([r["Cluster_SE"] for r in p_rows])
    bfs = np.array([r["Wakefield_BF10"] for r in p_rows])
    yp = np.arange(len(p_lbls))

    fig, ax = plt.subplots(figsize=(10.4, 4.9))
    ax.axvline(0.0, color="#555555", ls="--", lw=1.0)
    for i in range(len(yp)):
        clr = "#8b0000" if bfs[i] >= 10.0 else ("#0f4c81" if bfs[i] >= 3.0 else "#7f8c8d")
        ax.errorbar(betas[i], yp[i], xerr=1.96 * ses[i], fmt="o", color=clr, ecolor=clr, elinewidth=1.8, capsize=3.5, ms=6.2)
        ax.text(
            betas[i] + 1.96 * ses[i] + 0.0025, yp[i],
            f"β={betas[i]:+.3f} (t={p_rows[i]['Cluster_t']:+.2f}, BF₁₀={bfs[i]:.1f})",
            va="center", fontsize=8.3, fontweight="bold" if bfs[i] >= 10.0 else "normal", color=clr,
        )
    ax.set_yticks(yp)
    ax.set_yticklabels(p_lbls, fontsize=8.9)
    ax.invert_yaxis()
    ax.set_xlim(-0.022, 0.142)
    ax.set_xlabel("Two-Way FE Standardized Coefficient β (± 1.96 Firm-Clustered SE; Absorbing Firm FE & Week FE)")
    ax.set_title("Micro-Level Equity Volatility Transmission (23,903 Firm-Weeks, 85 Listed Firms)", fontweight="bold", loc="left")
    fig.tight_layout()
    fig.savefig(os.path.join(fig_dir, "fig3_twoway_fe_forest.png"), dpi=300)
    plt.close(fig)

    # --- Figure 4: Corporate Balance-Sheet Channels (Charter Capital Scaling & Bank AML Buffer) ---
    q24 = qp[(qp["year"] == 2024) & (qp["quarter"] == 4)].set_index("ticker")
    q26 = qp[(qp["year"] == 2026) & (qp["quarter"] == 3)].set_index("ticker")
    common_tk = q24.index.intersection(q26.index)
    cap_chg = pd.DataFrame({
        "sector": q24.loc[common_tk, "sector_group"],
        "elig": q24.loc[common_tk, "res05_eligible"],
        "cc_growth_pct": 100.0 * (q26.loc[common_tk, "charter_capital"] / q24.loc[common_tk, "charter_capital"] - 1.0),
        "it_growth_pct": 100.0 * (
            (q26.loc[common_tk, "gross_it_software"] + 1e9) / (q24.loc[common_tk, "gross_it_software"] + 1e9) - 1.0
        ),
    })
    cap_chg["tier"] = np.where(
        (cap_chg["sector"] == "BROKERAGE") & (cap_chg["elig"] == 1), "Eligible\nBrokerages",
        np.where(
            (cap_chg["sector"] == "BANK") & (cap_chg["elig"] == 1), "Eligible\nBanks",
            np.where(cap_chg["sector"].isin(["BROKERAGE", "BANK"]), "Ineligible\nFinancials", "Non-Financial\nControls"),
        ),
    )
    tier_order = ["Eligible\nBrokerages", "Eligible\nBanks", "Ineligible\nFinancials", "Non-Financial\nControls"]
    cc_means = [cap_chg[cap_chg["tier"] == t]["cc_growth_pct"].median() for t in tier_order]

    # Panel B: Bank LLR sensitivity by Pre-2025 Digital/AML Readiness
    banks_only = qp[qp["sector_group"] == "BANK"].copy()
    med_dae = banks_only.groupby("ticker")["Firm_DAE_Pre2025"].first().median()
    banks_only["tech_tier"] = np.where(banks_only["Firm_DAE_Pre2025"] > med_dae, "High Digital/e-KYC Readiness Banks", "Low Digital Readiness Banks")
    b_yr = banks_only.groupby(["year", "tech_tier"])["bank_llr_pct"].mean().unstack("tech_tier")

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.8, 4.4))
    bars = ax1.bar(np.arange(4), cc_means, color=["#c0392b", "#0f4c81", "#7f8c8d", "#bdc3c7"], width=0.58)
    for b, val in zip(bars, cc_means):
        ax1.text(b.get_x() + b.get_width() / 2.0, val + 0.8, f"+{val:.1f}%", ha="center", fontsize=8.6, fontweight="bold")
    ax1.set_xticks(np.arange(4))
    ax1.set_xticklabels(tier_order, fontsize=8.6)
    ax1.set_ylim(0, max(cc_means) * 1.25)
    ax1.set_ylabel("Median Cumulative Charter-Capital Growth (%)")
    ax1.set_title("A. Charter-Capital Scaling (2024Q4 → 2026Q3)\nRace Toward Res. 05 Capital Thresholds", fontweight="bold", loc="left", fontsize=9.5)

    yrs_b = b_yr.index.values
    ax2.plot(yrs_b, b_yr["High Digital/e-KYC Readiness Banks"], "-o", color="#0f4c81", lw=1.8, label="High Pre-2025 Digital Readiness")
    ax2.plot(yrs_b, b_yr["Low Digital Readiness Banks"], "--s", color="#c0392b", lw=1.6, label="Low Pre-2025 Digital Readiness")
    ax2.set_xlabel("Year")
    ax2.set_ylabel("Loan Loss Reserve / Gross Loans (%)")
    ax2.set_title("B. Commercial Bank Credit-Provisioning Buffer\n(AML × Pre-2025 DAE: t = −2.82, BF₁₀ = 11.4)", fontweight="bold", loc="left", fontsize=9.5)
    ax2.legend(loc="upper right", frameon=False, fontsize=8.3)
    fig.tight_layout()
    fig.savefig(os.path.join(fig_dir, "fig4_corporate_balance_sheet.png"), dpi=300)
    plt.close(fig)

    print("Saved 4 publication figures (300 DPI) -> VN-DARU-Branch3-Micro/outputs/figures/")


if __name__ == "__main__":
    main()
