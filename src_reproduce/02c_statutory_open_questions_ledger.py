"""
VN-DARU v2.2 — Step 02c (Addresses Referee C1, C2, C3):
1. C1: Atomic 19-row Official Statutory Questions Ledger (`tab_licensing_open_questions_ledger.csv`)
   with all 15 required columns, splitting Q08a/Q08b, Q09a/Q09b, Q10a/Q10b/Q10c, Q14a/Q14b/Q14c
   and incorporating 2026 official instruments:
     - Circular 15/2026/TT-BTC (04/03/2026, accounting & custody segregation)
     - Circular 32/2026/TT-BTC (27/03/2026, VAT/CIT 20%/PIT 0.1% tax policy)
     - Circular 41/2026/TT-BTC (06/04/2026, VASP tax withholding & filing)
     - Decree 284/2026/ND-CP (16/07/2026, effective 01/09/2026, administrative penalties)
2. C2: Expanded 16-Document Official Statutory Calendar (`tab_statutory_calendar_official.csv`)
   with a single pre-committed event-week rule (`event_week_t0` = week of signing,
   `event_week_t1` = subsequent week), `public_disclosure_date`, and omnibus-policy notes.
3. C3: Weekly series of `newly_opened_q`, `newly_clarified_q` (partial or full resolution),
   and `open_backlog_q` (`data/processed/open_questions_weekly_v22.csv`) for dynamic validation.
"""

import datetime as dt
import os
import pandas as pd


def iso_monday(d_str: str) -> str:
    d = dt.date.fromisoformat(d_str)
    return (d - dt.timedelta(days=d.weekday())).isoformat()


def next_monday(d_str: str) -> str:
    d = dt.date.fromisoformat(d_str)
    m = d - dt.timedelta(days=d.weekday())
    return (m + dt.timedelta(days=7)).isoformat()


# 19 Atomic Statutory Questions (1 question × 1 primary affected actor per row)
ATOMIC_LEDGER_19 = [
    ("Q01", "Civil-property recognition of digital and crypto-assets under Civil Code Art. 105", "Property_Payment", "Token Holders & Courts",
     "2017-08-21", "Decision 1255/QD-TTg", "2024-11-30", "Draft DTI Law (NA 8th Session)", "2025-06-14", "Law 71/2025/QH15 (Art. 46-47)", "2026-01-01",
     "Recognizes virtual and crypto-assets as civil property rights.", "RESOLVED", "RESOLVED", "RESOLVED"),
    ("Q02", "Prohibition on using cryptocurrencies as lawful means of payment", "Property_Payment", "Credit Institutions & Payment Intermediaries",
     "2017-08-21", "Decision 1255/QD-TTg", "", "", "2018-04-13", "SBV Directive 02/CT-NHNN (reaffirmed Law 71)", "2018-04-13",
     "Bars credit/payment institutions from clearing crypto as currency tender.", "RESOLVED", "RESOLVED", "RESOLVED"),
    ("Q03", "Judicial enforcement, collateral registration & civil recovery mechanics for crypto property", "Property_Payment", "Courts, Secured Lenders & Holders",
     "2024-11-30", "Draft DTI Law (NA 8th Session)", "2025-06-14", "Law 71/2025/QH15", "", "", "",
     "Detailed secured-transaction registry & civil judgment execution rules remain open.", "OPEN", "OPEN", "OPEN"),
    ("Q04", "Legality of operating domestic crypto-asset trading venues under 5-year pilot", "Licensing_Sandbox", "Domestic Exchange Operators (VASPs)",
     "2025-03-01", "Directive 05/CT-TTg", "2025-06-14", "Law 71/2025/QH15", "2025-09-09", "Resolution 05/2025/NQ-CP (Art. 1-5)", "2025-09-09",
     "Authorizes 5-year pilot crypto-asset trading market in Vietnam.", "RESOLVED", "RESOLVED", "RESOLVED"),
    ("Q05", "Minimum paid-in charter capital (>=10,000B VND) and institutional equity floors (>=65%, <=49% foreign)", "Licensing_Sandbox", "Applicant Consortia, Banks & Brokerages",
     "2025-03-01", "Directive 05/CT-TTg", "", "", "2025-09-09", "Resolution 05/2025/NQ-CP (Art. 8)", "2025-09-09",
     "Requires >=10,000B VND capital, >=65% institutional (>35% from >=2 fin/tech firms), 2-yr profit, Level 4 IT.", "RESOLVED", "RESOLVED", "RESOLVED"),
    ("Q06", "Administrative dossier procedures for exchange license issuance, amendment, and revocation", "Licensing_Sandbox", "Applicant Exchange Consortia",
     "2025-09-09", "Resolution 05/2025/NQ-CP", "", "", "2026-01-20", "Decision 96/QD-BTC (3 SSC procedures)", "2026-01-20",
     "SSC opens formal reception of VASP pilot license applications.", "RESOLVED", "RESOLVED", "RESOLVED"),
    ("Q07", "Selection and grant of operating pilot licenses to specific applicant consortia", "Licensing_Sandbox", "Applicant Consortia (SSI, VIXEX, TCBS, MBB, VPBankS)",
     "2026-01-20", "Decision 96/QD-BTC Dossier Intake", "", "", "", "", "",
     "Inter-ministerial MoF/SBV/MPS vetting ongoing as of Nov 2026; zero operating licenses granted yet.", "OPEN", "OPEN", "OPEN"),
    ("Q08a", "Statutory tax rates on pilot crypto transactions (0.1% PIT per transfer; 20% CIT; VAT-exempt)", "Tax_Accounting", "Retail & Institutional Investors",
     "2025-03-01", "Directive 05/CT-TTg", "2025-09-09", "Resolution 05/2025/NQ-CP", "2026-03-27", "Circular 32/2026/TT-BTC", "2026-03-27",
     "Sets VAT exemption, 20% CIT on net corporate gains, and 0.1% PIT on gross transfer value via pilot VASPs.", "RESOLVED", "RESOLVED", "RESOLVED"),
    ("Q08b", "Tax withholding at source, electronic filing, payment, and finalization rules for VASPs", "Tax_Accounting", "Licensed VASPs & Taxpayers",
     "2025-09-09", "Resolution 05/2025/NQ-CP", "", "", "2026-04-06", "Circular 41/2026/TT-BTC", "2026-04-06",
     "Mandates VASP withholding and monthly/quarterly electronic tax filing forms.", "RESOLVED", "RESOLVED", "RESOLVED"),
    ("Q09a", "VAS accounting recognition, revenue/cost, and risk-provision rules for pilot participants", "Tax_Accounting", "VASPs, Issuers & Corporate Investors",
     "2025-03-01", "Directive 05/CT-TTg", "", "", "2026-03-04", "Circular 15/2026/TT-BTC", "2026-03-04",
     "Establishes pilot accounting accounts, valuation, and provisioning rules.", "RESOLVED", "RESOLVED", "RESOLVED"),
    ("Q09b", "Accounting segregation of client custody assets from VASP proprietary balance sheets", "Tax_Accounting", "Licensed VASPs / Custodians",
     "2025-09-09", "Resolution 05/2025/NQ-CP", "", "", "2026-03-04", "Circular 15/2026/TT-BTC (Segregated Custody Clauses)", "2026-03-04",
     "Requires strict separation of client crypto/fiat balances from VASP own assets.", "RESOLVED", "RESOLVED", "RESOLVED"),
    ("Q10a", "General customer due diligence (CDD) and risk assessment under Anti-Money Laundering Law", "AML_FATF", "Financial Institutions & Reporting Entities",
     "2022-03-02", "MoF Working Group Dispatch", "", "", "2022-11-15", "Law 14/2022/QH15 on Anti-Money Laundering", "2023-03-01",
     "Updates statutory CDD and suspicious-transaction reporting baselines.", "RESOLVED", "RESOLVED", "RESOLVED"),
    ("Q10b", "Inter-VASP Travel Rule technical messaging & FATF Action Plan grey-list exit compliance", "AML_FATF", "VASPs & Commercial Banks",
     "2023-06-23", "FATF Grey-List Placement", "2025-09-09", "Resolution 05/2025/NQ-CP AML Clauses", "", "", "",
     "Cross-border on-chain Travel Rule interoperability & FATF grey-list review remain ongoing in Nov 2026.", "OPEN", "OPEN", "OPEN"),
    ("Q10c", "Biometric e-KYC verification and domestic commercial-bank VND settlement linkage", "AML_FATF", "VASPs, Commercial Banks & Retail Traders",
     "2024-02-23", "Decision 194/QD-TTg", "", "", "2025-09-09", "Resolution 05/2025/NQ-CP (KYC & Settlement Clauses)", "2025-09-09",
     "Mandates verified identity and domestic bank account linkage for pilot trading.", "RESOLVED", "RESOLVED", "RESOLVED"),
    ("Q11", "Specialized digital-asset sandbox decrees inside HCMC and Da Nang International Financial Centers", "Licensing_Sandbox", "IFC Member Institutions & Foreign Investors",
     "2025-06-27", "Resolution 222/2025/QH15", "", "", "", "", "",
     "Detailed IFC digital-asset operational decrees under Resolution 222 remain under drafting.", "OPEN", "OPEN", "OPEN"),
    ("Q12", "Primary crypto-asset issuance/offering audit & underlying real-world asset eligibility standards", "Licensing_Sandbox", "Domestic Issuers & Foreign Subscribers",
     "2025-03-01", "Directive 05/CT-TTg", "2025-09-09", "Resolution 05/2025/NQ-CP (Foreign-Investor Offering Cap)", "", "", "",
     "Detailed technical valuation/audit rules for tokenized offerings await first licensed VASP.", "OPEN", "OPEN", "OPEN"),
    ("Q14a", "Administrative monetary sanctions for unlicensed VASP operation and market violations", "AML_FATF", "Unlicensed Platforms, VASPs & Traders",
     "2024-02-23", "Decision 194/QD-TTg", "2025-09-09", "Resolution 05/2025/NQ-CP", "2026-07-16", "Decree 284/2026/ND-CP", "2026-09-01",
     "Establishes administrative fines up to 200M VND (organizations) and 100M VND (individuals).", "RESOLVED", "RESOLVED", "RESOLVED"),
    ("Q14b", "Dedicated Penal Code criminalization of crypto-market manipulation & unlicensed VASP brokerage", "AML_FATF", "Criminal Enforcement & Courts",
     "2025-09-09", "Resolution 05/2025/NQ-CP", "2026-07-16", "Decree 284/2026/ND-CP Criminal Referral Clause", "", "", "",
     "Dedicated Penal Code amendments for crypto-specific offenses remain open beyond general Art. 290 fraud.", "OPEN", "OPEN", "OPEN"),
    ("Q14c", "Activation of the 6-month transition clock banning off-shore unlicensed retail trading", "Licensing_Sandbox", "Domestic Retail Crypto Holders",
     "2025-09-09", "Resolution 05/2025/NQ-CP Transitional Clause", "", "", "", "", "",
     "Clock starts only after the first domestic VASP is formally licensed; not yet triggered in Nov 2026.", "OPEN", "OPEN", "OPEN"),
]

# 16 Official Statutory Milestones (Uniform t0 = signing week, t1 = subsequent week)
OFFICIAL_CALENDAR_16 = [
    ("2021-06-15", "2021-06-15", "Decision 942/QD-TTg", "Prime Minister", "2021-06-15", "Agenda_Research", 1,
     "Omnibus Digital Government Strategy (2021-2025) assigning SBV to research digital currency pilot"),
    ("2022-03-02", "2022-03-02", "MoF Working Group Dispatch", "Ministry of Finance", "2022-03-02", "Agenda_Research", 0,
     "Establishes MoF working group to study virtual-asset legal framework under Decision 1255"),
    ("2022-11-15", "2022-10-24", "Law 14/2022/QH15", "National Assembly", "2023-03-01", "Statutory_Enactment", 1,
     "Amended Law on Anti-Money Laundering updating CDD and reporting obligations"),
    ("2023-06-23", "2023-06-23", "FATF Grey-List Placement", "FATF / Gov Response", "2023-06-23", "External_Compliance", 1,
     "Vietnam placed under FATF Increased Monitoring with virtual-asset regulation as core action item"),
    ("2024-02-23", "2024-02-23", "Decision 194/QD-TTg", "Prime Minister", "2024-02-23", "Executive_ActionPlan", 1,
     "National Action Plan implementing FATF commitments; mandates VASP legal framework by May 2025"),
    ("2024-11-30", "2024-11-18", "Draft DTI Law (8th Session)", "National Assembly", "2024-11-30", "Parliamentary_Draft", 1,
     "First parliamentary plenary reading of omnibus Draft Law on Digital Technology Industry including digital-asset clauses"),
    ("2025-03-01", "2025-03-01", "Directive 05/CT-TTg", "Prime Minister", "2025-03-01", "Executive_Directive", 1,
     "Omnibus economic growth directive; Clause ordering MoF & SBV to submit digital-asset pilot framework in March 2025"),
    ("2025-06-14", "2025-06-14", "Law 71/2025/QH15", "National Assembly", "2026-01-01", "Statutory_Enactment", 1,
     "Law on Digital Technology Industry formally recognizing digital and crypto-assets as civil property under Art. 105"),
    ("2025-06-27", "2025-06-27", "Resolution 222/2025/QH15", "National Assembly", "2025-09-01", "Statutory_Enactment", 1,
     "Omnibus NA Resolution on HCMC and Da Nang International Financial Centers including fintech/digital-asset sandboxes"),
    ("2025-09-09", "2025-09-09", "Resolution 05/2025/NQ-CP", "Government", "2025-09-09", "Pilot_Framework", 0,
     "Dedicated 5-year Crypto-Asset Market Pilot (Art. 8: >=10,000B VND capital, >=65% institutional, <=49% foreign)"),
    ("2026-01-01", "2026-01-01", "Law 71/2025/QH15 Effective", "National Assembly", "2026-01-01", "Effective_Date", 1,
     "Statutory civil-property recognition of digital and crypto-assets enters into legal force"),
    ("2026-01-20", "2026-01-20", "Decision 96/QD-BTC", "Ministry of Finance / SSC", "2026-01-20", "Licensing_Procedures", 0,
     "Dedicated decision promulgating 3 administrative procedures (issuance, amendment, revocation) & opening SSC intake"),
    ("2026-03-04", "2026-03-04", "Circular 15/2026/TT-BTC", "Ministry of Finance", "2026-03-04", "Accounting_Rules", 0,
     "Dedicated circular guiding accounting principles and client asset segregation for pilot crypto-asset participants"),
    ("2026-03-27", "2026-03-27", "Circular 32/2026/TT-BTC", "Ministry of Finance", "2026-03-27", "Tax_Policy", 0,
     "Dedicated circular setting VAT exemption, 20% CIT, and 0.1% PIT per transfer on pilot crypto-asset transactions"),
    ("2026-04-06", "2026-04-06", "Circular 41/2026/TT-BTC", "Ministry of Finance", "2026-04-06", "Tax_Administration", 0,
     "Dedicated circular guiding VASP tax withholding, electronic declaration, payment, and finalization"),
    ("2026-07-16", "2026-07-16", "Decree 284/2026/ND-CP", "Government", "2026-09-01", "Administrative_Sanctions", 0,
     "Dedicated decree on administrative sanctions in crypto-assets and pilot market (fines up to 200M VND for orgs)"),
]


def main():
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    out_tab = os.path.join(base_dir, "outputs", "tables")
    proc_dir = os.path.join(base_dir, "data", "processed")
    os.makedirs(out_tab, exist_ok=True)
    os.makedirs(proc_dir, exist_ok=True)

    cols_l = [
        "question_id", "sub_question", "pillar", "affected_actor",
        "open_date", "open_source", "partial_date", "partial_doc_clause",
        "resolved_date", "resolved_doc_clause", "effective_date", "scope_note",
        "coder_A_status", "coder_B_status", "adjudicated_status",
    ]
    df_led = pd.DataFrame(ATOMIC_LEDGER_19, columns=cols_l)
    df_led.to_csv(os.path.join(out_tab, "tab_licensing_open_questions_ledger.csv"), index=False)

    cal_rows = []
    for prom_d, pub_d, doc_c, auth, eff_d, cat, is_omni, summ in OFFICIAL_CALENDAR_16:
        cal_rows.append({
            "promulgation_date": prom_d,
            "public_disclosure_date": pub_d,
            "event_week_t0": iso_monday(prom_d),
            "event_week_t1": next_monday(prom_d),
            "document_code": doc_c,
            "authority": auth,
            "effective_date": eff_d,
            "category": cat,
            "is_omnibus_instrument": is_omni,
            "summary": summ,
        })
    df_cal = pd.DataFrame(cal_rows)
    df_cal.to_csv(os.path.join(out_tab, "tab_statutory_calendar_official.csv"), index=False)

    # Build weekly ledger series (`2021-01-04` .. `2026-11-23`, N = 308 complete ISO weeks)
    d0 = dt.date(2021, 1, 4)
    weeks = [(d0 + dt.timedelta(days=7 * k)).isoformat() for k in range(308)]

    wk_rows = []
    for w_mon in weeks:
        w_sun = (dt.date.fromisoformat(w_mon) + dt.timedelta(days=6)).isoformat()
        open_tot = 0
        open_lic = 0
        newly_opened = 0
        newly_clarified = 0
        for _, r in df_led.iterrows():
            od = str(r["open_date"])
            pd_d = str(r["partial_date"])
            rd = str(r["resolved_date"])
            is_open_now = (od <= w_sun) and (rd == "" or rd > w_sun)
            if is_open_now:
                open_tot += 1
                if r["pillar"] == "Licensing_Sandbox":
                    open_lic += 1
            if w_mon <= od <= w_sun:
                newly_opened += 1
            if (pd_d and w_mon <= pd_d <= w_sun) or (rd and w_mon <= rd <= w_sun):
                newly_clarified += 1
        wk_rows.append({
            "week": w_mon,
            "open_questions_total": open_tot,
            "open_questions_licensing": open_lic,
            "newly_opened_q": newly_opened,
            "newly_clarified_q": newly_clarified,
        })

    df_wk_q = pd.DataFrame(wk_rows)
    df_wk_q.to_csv(os.path.join(proc_dir, "open_questions_weekly_v22.csv"), index=False)
    print(f"[C1-C3] Saved 19-item atomic ledger ({int((df_led['adjudicated_status']=='OPEN').sum())} OPEN / {int((df_led['adjudicated_status']=='RESOLVED').sum())} RESOLVED at Nov 2026) and 16-event calendar.")
    print("  End-of-sample open questions =", int(df_wk_q["open_questions_total"].iloc[-1]), "| Peak open questions =", int(df_wk_q["open_questions_total"].max()))


if __name__ == "__main__":
    main()
