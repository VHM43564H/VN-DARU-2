"""
VN-DARU Paper 3 (v2.3.1) — Step 09:
Cross-Border Prudential Counterfactual Pass-Rate Analysis (VN vs. ASEAN & EU MiCA)
and Automated CSV-to-LaTeX Numerical Integrity Audit.

Computes how many of the 85 listed Vietnamese firms (27 banks, 28 brokerages,
12 ICT/tech firms, 18 non-financial controls) clear statutory exchange entry
capital thresholds across EU MiCA, Singapore, Philippines, Thailand, Malaysia,
and Indonesia versus Vietnam's Article 8 Resolution 05/2025/NQ-CP 10,000B VND
(~USD 400M) floor and consortium co-anchor threshold (`Expected_Exposure`),
using strictly pre-event `2024Q3` VAS balance sheets.
"""

import os
import re
import pandas as pd


# Statutory Exchange Paid-In Capital Floors Converted at 25,000 VND/USD Baseline
REGIME_FLOORS_BN_VND = [
    ("EU_MiCA_Class3_EUR150k", "EU MiCA Class 3 (EUR 150k)", 0.162, 4.05),
    ("SG_PSA_MPI_SGD250k", "Singapore PSA MPI (SGD 250k)", 0.186, 4.65),
    ("PH_BSP_Custody_PHP50M", "Philippines BSP Custodial VASP (PHP 50M)", 0.860, 21.50),
    ("TH_SEC_Custody_THB100M", "Thailand SEC Custodial DAX (THB 100M)", 2.900, 72.50),
    ("MY_SC_DAX_MYR15M", "Malaysia SC RMO-DAX (MYR 15M, May 2026)", 3.400, 85.00),
    ("ID_OJK_PAKD_IDR100B", "Indonesia OJK PAKD (IDR 100B)", 6.300, 157.50),
    ("VN_Res05_JV_CoAnchor_1750B", "Vietnam Res. 05 Co-Anchor Tranche (>=1,750B Charter & Profitable)", 70.000, 1750.00),
    ("VN_Res05_Expected_Exposure", "Vietnam Pre-Event Expected_Exposure (15T Bank / 5T Brok-Tech Eq.)", 200.000, None),
    ("VN_Res05_Standalone_10000B", "Vietnam Res. 05 Standalone Floor (10,000B VND Charter & Profitable)", 400.000, 10000.00),
]


def main():
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    tab_dir = os.path.join(base_dir, "outputs", "tables")
    tex_path = os.path.join(
        base_dir, "manuscripts", "Paper3_Micro_CorporateFinance_Q1",
        "VN_DARU_Branch3_CorporateFinance_Q1.tex"
    )

    df_firms = pd.read_csv(os.path.join(tab_dir, "tab_b3_v22_firm_consortium_dossiers_85.csv"))
    fin_tech_mask = df_firms["sector_group"].isin(["BANK", "BROKERAGE", "TECH"])
    prof_mask = df_firms["trailing_profit_2024q3_bn"] > 0

    rows = []
    for code, label, usd_m, vnd_bn in REGIME_FLOORS_BN_VND:
        if vnd_bn is None:
            qual = df_firms["Expected_Exposure"] == 1
        elif "VN_Res05" in code:
            # Resolution 05 Art. 8 also requires profitable institutional founders
            qual = (df_firms["charter_2024q3_bn"] >= vnd_bn) & prof_mask & fin_tech_mask
        else:
            # Foreign standalone capital floor tested on paid-in charter & positive equity among 67 fin/tech intermediaries
            qual = (df_firms["charter_2024q3_bn"] >= vnd_bn) & (df_firms["eq_2024q3_bn"] >= vnd_bn)

        n_bank = int(qual[df_firms["sector_group"] == "BANK"].sum())
        n_brok = int(qual[df_firms["sector_group"] == "BROKERAGE"].sum())
        n_tech = int(qual[df_firms["sector_group"] == "TECH"].sum())
        n_fintech = n_bank + n_brok + n_tech

        rows.append({
            "Regime_Code": code,
            "Jurisdiction_Threshold": label,
            "Floor_USD_Millions": usd_m,
            "Floor_VND_Billions": vnd_bn if vnd_bn is not None else "15,000B/5,000B Eq",
            "Banks_Pass_of_27": f"{n_bank}/27 ({100*n_bank/27:.1f}%)",
            "Brokerages_Pass_of_28": f"{n_brok}/28 ({100*n_brok/28:.1f}%)",
            "Tech_Pass_of_12": f"{n_tech}/12 ({100*n_tech/12:.1f}%)",
            "Eligible_Intermediaries_of_67": f"{n_fintech}/67 ({100*n_fintech/67:.1f}%)",
            "n_bank": n_bank,
            "n_brok": n_brok,
            "n_tech": n_tech,
            "n_fintech_67": n_fintech,
        })

    df_out = pd.DataFrame(rows)
    out_csv = os.path.join(tab_dir, "tab_b3_v23_crossborder_capacity_thresholds.csv")
    df_out.to_csv(out_csv, index=False)

    print("=== Cross-Border Capital Counterfactual Pass Rates (2024Q3 Pre-Event VAS Balance Sheets) ===")
    for _, r in df_out.iterrows():
        print(
            f"  {r['Jurisdiction_Threshold']:<66} | "
            f"Banks: {r['Banks_Pass_of_27']:<13} | "
            f"Brok: {r['Brokerages_Pass_of_28']:<13} | "
            f"Tech: {r['Tech_Pass_of_12']:<12} | "
            f"Fin+Tech: {r['Eligible_Intermediaries_of_67']}"
        )

    # Numerical cross-audit between CSV posterior tables and LaTeX manuscript
    mv_df = pd.read_csv(os.path.join(tab_dir, "tab_b3_v23_main_volatility_table.csv")).set_index("Row")
    har_df = pd.read_csv(os.path.join(tab_dir, "tab_b3_v23_daily_har_hier_bayes.csv"))
    cash_df = pd.read_csv(os.path.join(tab_dir, "tab_b3_v23_c1_cash_hierarchy_bayes.csv"))
    df_ch = pd.read_csv(os.path.join(tab_dir, "tab_b3_v23_charter_summary.csv"))
    df_inv = pd.read_csv(os.path.join(tab_dir, "tab_b3_v23_investment_flows_bayes.csv"))
    df_mc = pd.read_csv(os.path.join(tab_dir, "tab_b3_v23_mcmc_diagnostics.csv"))

    with open(tex_path, "r", encoding="utf-8") as f:
        tex_str = f.read()

    r1_m = f"{mv_df.loc['1', 'Median_SD']:+.4f}"
    br_m = f"{mv_df.loc['4', 'Median_SD']:+.4f}"
    bk_m = f"{mv_df.loc['3', 'Median_SD']:+.4f}"
    har_r = f"{har_df.iloc[3]['P_ROPE_010']:.3f}"
    cs_m = f"{cash_df.iloc[0]['Physical_pp_Median']:+.2f}"
    cc_m = f"{df_ch.iloc[1]['Delta_Pct_Median']:+.2f}\\%"
    in_m = str(df_inv.iloc[1]["Physical_Median"]).replace(" % YoY", "")

    checks = [
        (f"Main Vol Row 1 Observed Clean85 Median ({r1_m})", r1_m in tex_str),
        (f"Sector Brokerage Median ({br_m})", br_m in tex_str),
        (f"Sector Bank Median ({bk_m})", bk_m in tex_str),
        (f"Daily Event Post-Placebo ROPE ({har_r})", har_r in tex_str),
        (f"Cash Pooled Median ({cs_m})", cs_m in tex_str),
        (f"Charter Contrast Not Determined ({cc_m})", cc_m in tex_str),
        (f"Intangibles YoY Median ({in_m}%)", f"{in_m}\\%" in tex_str),
        (f"MCMC Zero Divergences Across All {len(df_mc)} Sampled Models", int(df_mc["Divergences"].max()) == 0 and bool(df_mc["Passes_Gate"].all())),
    ]
    print("\n=== Paper 3 CSV-to-LaTeX Numerical Audit ===")
    n_fail = 0
    for name, ok in checks:
        status = "PASS" if ok else "FAIL"
        if not ok:
            n_fail += 1
        print(f"  [{status}] {name}")

    if n_fail > 0:
        raise RuntimeError(f"Audit failed on {n_fail} check(s)!")
    print(f"  -> All {len(checks)} core numerical provenance checks PASSED (0 discrepancies).")


if __name__ == "__main__":
    main()
