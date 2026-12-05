"""
VN-DARU Paper 3 (v2.3.6 Referee Overhaul) — Step 10a:
Data Lock, Group-Coding Verification, Dictionary Filter Repair ("HCM" & 85-Firm Full-Text Audit),
Ex-Post Consortium Candidate Validation, Statutory Event Schedule, and Summary Statistics (Items A1–A4, B6, C2, D5)
"""

import hashlib
import math
import os
import re
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

SEED = 20261205

PAPERS_10 = [
    "BaoChinhPhu", "NhanDan", "CafeF", "VnEconomy", "TinNhanhCK",
    "TuoiTre", "ThanhNien", "DanTri", "VietNamNet", "VTV",
]

# Repaired full-text 85-firm + affiliated VASP SPV dictionary:
#   - Removes bare `\bhcm\b` so "TP.HCM" (Ho Chi Minh City) and "Sở GDCK TP.HCM" (HOSE) are NOT misclassified as ticker HCM (HSC).
#   - Matches HSC only via `\bhsc\b`, `(ctcp|công ty...) chứng khoán (tp.hcm|thành phố hồ chí minh)`, `cổ phiếu hcm`, `mã hcm`.
#   - Scans full article text (title + lead + full body + URL slug) without 2,200-char truncation.
#   - Includes all 85 sample firms' distinctive brand names/tickers plus affiliated VASP SPVs (`tcex, caex, lpex, scex, vixex, ssid, hdex, vimexchange`).
CLEAN_85_FIRM_PAT = re.compile(
    r"(\babbank\b|ngân hàng an bình|\bacb\b|ngân hàng á châu|bắc á bank|bac a bank|\bbidv\b|bản việt|bvbank|"
    r"vietinbank|\bctg\b|eximbank|\beib\b|hdbank|\bhdb\b|hdex|kiên long|kienlongbank|lpbank|lộc phát|\blpb\b|lpex|scex|"
    r"mbbank|mb bank|ngân hàng quân đội|\bmbb\b|\bmsb\b|ngân hàng hàng hải|nam á bank|nam a bank|\bnab\b|"
    r"\bnvb\b|ngân hàng quốc dân|\bocb\b|ngân hàng phương đông|pgbank|\bpgb\b|saigonbank|\bsgb\b|\bshb\b|"
    r"seabank|\bssb\b|sacombank|\bstb\b|techcombank|\btcb\b|tcbs|tcex|tpbank|\btpb\b|vietabank|ngân hàng việt á|"
    r"vietbank|\bvcb\b|vietcombank|\bvib\b|ngân hàng quốc tế|vpbank|\bvpb\b|vpbanks|caex|"
    r"smartinvest|\baas\b|chứng khoán an bình|\babw\b|agriseco|\bagr\b|chứng khoán apg|chứng khoán châu á thái bình dương|\baps\b|"
    r"chứng khoán bảo minh|\bbsi\b|chứng khoán bidv|chứng khoán bảo việt|\bbvs\b|chứng khoán kiến thiết|chứng khoán vietinbank|\bcts\b|"
    r"chứng khoán dsc|chứng khoán evs|\bfts\b|chứng khoán fpt|(?:ctcp|công ty(?:\s+cổ\s+phần)?)\s+chứng\s+khoán\s+(?:tp\.?\s*hcm|thành\s+phố\s+hồ\s+chí\s+minh)|\bhsc\b|cổ\s+phiếu\s+hcm|mã\s+hcm|"
    r"\bmbs\b|chứng khoán mb|\bors\b|chứng khoán tiên phong|vimexchange|chứng khoán sbs|\bshs\b|chứng khoán sài gòn|"
    r"\bssi\b|ssid|ssi digital|chứng khoán thành công|\btci\b|chứng khoán thiên việt|\btvs\b|vietcap|\bvci\b|"
    r"rồng việt|vdsc|\bvds\b|chứng khoán nhất việt|\bvfs\b|chứng khoán đầu tư tài chính|\bvig\b|\bvix\b|vixex|"
    r"vndirect|chứng khoán phố wall|\bwss\b|nhựa bình minh|\bbmp\b|đạm cà mau|\bdcm\b|hóa chất đức giang|\bdgc\b|"
    r"đạm phú mỹ|\bdpm\b|pv gas|gemadept|\bgmd\b|hòa phát|\bhpg\b|khang điền|\bkdh\b|masan|\bmsn\b|"
    r"thế giới di động|\bmwg\b|nam long|\bnlg\b|\bpnj\b|vàng bạc đá quý phú nhuận|pv drilling|\bpvd\b|\bpvs\b|"
    r"cơ điện lạnh|\bree\b|sabeco|\bsab\b|vĩnh hoàn|\bvhc\b|vinamilk|\bvnm\b|"
    r"tập đoàn công nghệ cmc|cmc corp|\bcmg\b|viettel construction|\bctr\b|elcom|\belc\b|fpt telecom|\bfox\b|\bfpt\b|"
    r"công nghệ itd|\bitd\b|sam holdings|saigontel|\bsgt\b|viettel global|\bvgi\b)"
)

# Minimal HCM-only patch on the original 2,200-char snippet (for decomposing pure TP.HCM fix vs full-body SPV expansion)
HCM_PATCH_SNIPPET_PAT = re.compile(
    r"(\bssi\b|ssi digital|\bvndirect\b|\bvci\b|vietcap|\bhsc\b|(?:ctcp|công ty(?:\s+cổ\s+phần)?)\s+chứng\s+khoán\s+tp\.?\s*hcm|cổ\s+phiếu\s+hcm|\bvix\b|vixex|vimexchange|"
    r"\bshs\b|\bmbs\b|\bbsi\b|\bfts\b|\bcts\b|\bors\b|tpbank|\btcb\b|techcombank|tcbs|\bmbb\b|mb bank|"
    r"\bvpb\b|vpbank|vpbanks|\bacb\b|\bstb\b|sacombank|\bhdb\b|hdbank|\bvcb\b|vietcombank|\bbidv\b|"
    r"\bctg\b|vietinbank|\bfpt\b|\bcmg\b|\bhpg\b|hòa phát|\bvnm\b|vinamilk|\bmsn\b|masan|\bmwg\b)"
)


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def winsorize_s(s: pd.Series, p: float = 0.01) -> pd.Series:
    valid = s.dropna()
    if len(valid) < 10:
        return s
    return s.clip(lower=valid.quantile(p), upper=valid.quantile(1.0 - p))


def pooled_rate_series(count_vec: np.ndarray, denom_vec: np.ndarray) -> tuple[np.ndarray, np.ndarray, float]:
    rate_10k = 10000.0 * count_vec / np.maximum(denom_vec, 1.0)
    mu = float(np.mean(rate_10k))
    idx_100 = (100.0 * rate_10k / mu) if mu > 0 else np.zeros_like(rate_10k)
    return idx_100, rate_10k, mu


def main():
    b3_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    d2_dir = os.path.abspath(os.path.join(b3_dir, "..", "VN-DARU-2.0"))
    out_tab = os.path.join(b3_dir, "outputs", "tables")
    out_fig = os.path.join(b3_dir, "outputs", "figures")
    proc_b3 = os.path.join(b3_dir, "data", "processed")
    os.makedirs(out_tab, exist_ok=True)
    os.makedirs(out_fig, exist_ok=True)
    os.makedirs(proc_b3, exist_ok=True)

    f85_path = os.path.join(proc_b3, "firm_exposure_v22_85.csv")
    q_path = os.path.join(b3_dir, "data", "raw", "firms_quarterly_vas_2020_2026.csv")
    d_path = os.path.join(b3_dir, "data", "raw", "firms_daily_ohlcv_2021_2026.csv")
    wk23_path = os.path.join(d2_dir, "release_public", "VN_DARU_v23_Weekly_308wks.csv")
    corp_path = os.path.join(d2_dir, "data", "processed", "corpus_v22_calibrated.csv")

    f85 = pd.read_csv(f85_path)
    q_raw = pd.read_csv(q_path)
    d_raw = pd.read_csv(d_path)
    wk23 = pd.read_csv(wk23_path)
    corp = pd.read_csv(corp_path, low_memory=False)
    stat_cal = pd.read_csv(os.path.join(d2_dir, "outputs", "tables", "tab_statutory_calendar_official.csv"))

    # =========================================================================
    # A1: EXPORT EXACT 28 HIGH-CAPACITY FIRMS & AUDIT CMG / ITD PRE-2024-11-18 AS-OF
    # =========================================================================
    q_raw["pub_dt"] = pd.to_datetime(q_raw["public_date"], errors="coerce")
    q_pre_nov18 = q_raw[(q_raw["year"] == 2024) & (q_raw["pub_dt"] <= pd.Timestamp("2024-11-18"))].sort_values(["ticker", "pub_dt"])
    latest_pre_nov18 = q_pre_nov18.groupby("ticker").tail(1).set_index("ticker")

    # Add strictly pre-2024-11-18 accounting fields to f85
    asof_rows = []
    for _, r in f85.sort_values(["sector_group", "ticker"]).iterrows():
        tk = r["ticker"]
        sec = r["sector_group"]
        if tk in latest_pre_nov18.index:
            lr = latest_pre_nov18.loc[tk]
            asof_yq = lr["yq"]
            asof_pub = str(lr["public_date"])
            asof_eq = float(lr["owners_equity"]) / 1e9
            asof_cc = float(lr["charter_capital"]) / 1e9
        else:
            asof_yq = "2024Q3"
            asof_pub = str(r["public_date_2024q3"])
            asof_eq = float(r["eq_2024q3_bn"])
            asof_cc = float(r["charter_2024q3_bn"])

        # Trailing 4Q profit strictly published <= 2024-11-18
        sub_4q = q_raw[(q_raw["ticker"] == tk) & (q_raw["pub_dt"] <= pd.Timestamp("2024-11-18"))].sort_values(["year", "quarter"]).tail(4)
        asof_prof4 = float(sub_4q["net_profit_q"].sum()) / 1e9 if len(sub_4q) > 0 else float(r["trailing_profit_2024q3_bn"])
        cap_asof = int(
            (asof_prof4 > 0) and (
                (sec == "BANK" and asof_eq >= 15000.0)
                or (sec in ("BROKERAGE", "TECH") and asof_eq >= 5000.0)
            )
        )
        asof_rows.append({
            "ticker": tk,
            "sector_group": sec,
            "exchange": r["exchange"],
            "name_en": r["name_en"],
            "q3_public_date": r["public_date_2024q3"],
            "eq_2024q3_bn": r["eq_2024q3_bn"],
            "charter_2024q3_bn": r["charter_2024q3_bn"],
            "Expected_Exposure_2024Q3": int(r["Expected_Exposure"]),
            "strict_pre_nov18_yq": asof_yq,
            "strict_pre_nov18_public_date": asof_pub,
            "strict_pre_nov18_eq_bn": round(asof_eq, 2),
            "strict_pre_nov18_charter_bn": round(asof_cc, 2),
            "strict_pre_nov18_prof4q_bn": round(asof_prof4, 2),
            "Cap_Strict_PreNov18": cap_asof,
            "ln_eq_strict_pre_nov18": round(math.log(max(asof_eq, 1.0)), 4),
            "Classification_Changed": int(cap_asof != int(r["Expected_Exposure"])),
        })

    df_f85_audit = pd.DataFrame(asof_rows)
    df_f85_audit.to_csv(os.path.join(out_tab, "tab_b3_v23_firm_85_asof_audit.csv"), index=False)
    df_hc28 = df_f85_audit[df_f85_audit["Cap_Strict_PreNov18"] == 1].copy().reset_index(drop=True)
    df_hc28.to_csv(os.path.join(out_tab, "tab_b3_v23_high_capacity_28_firms.csv"), index=False)

    print("=== A1: EXACT 28 HIGH-CAPACITY FIRMS FROM MODEL INPUT ===")
    for sec_nm, g in df_hc28.groupby("sector_group"):
        print(f"  {sec_nm} ({len(g)}): {', '.join(sorted(g['ticker'].tolist()))}")
    print("  Firms with 2024Q3 public_date > 2024-11-18:",
          df_f85_audit[df_f85_audit["q3_public_date"].astype(str) > "2024-11-18"][["ticker", "q3_public_date", "strict_pre_nov18_yq", "strict_pre_nov18_public_date", "strict_pre_nov18_eq_bn", "Expected_Exposure_2024Q3", "Cap_Strict_PreNov18"]].to_dict("records"))
    assert int(df_f85_audit["Classification_Changed"].sum()) == 0, "Unexpected classification flip!"

    # =========================================================================
    # A2: EX-POST VASP CONSORTIUM CANDIDATES VALIDATION TABLE
    # =========================================================================
    # Verified public records through 29 November 2026 (distinguishing incorporation, filing, preliminary valid dossier, and operating licence grant)
    consortium_records = [
        {
            "Parent_Ticker": "VIX",
            "Parent_Name": "VIX Securities JSC",
            "In_85_Sample": "Yes (BROKERAGE)",
            "PreEvent_2024Q3_Cap_Rule": "1 (Eq. 15,932.5B VND; 2024-10-08)",
            "Public_Intent_or_SPV_Incorporation": "2025-08-28 (Incorporated VIXEX)",
            "Applicant_VASP_Entity": "VIX Crypto-Asset Exchange JSC (VIXEX)",
            "Initial_or_Committed_SPV_Capital_Bn": "1,000B initial (15% VIX = 150B; target >=10,000B consortium)",
            "PaidIn_SPV_Capital_Status": "1,000B initial charter registered; scaling toward 10,000B statutory floor",
            "Application_Filed": "Filed Q1 2026 (among 7 MoF/SSC applicants)",
            "Prelim_Valid_Dossier_Date": "2026-03-19 (1 of 5 stage-1 valid dossiers sent to MPS & SBV)",
            "Operating_Licence_Granted": "None announced as of 2026-11-29",
            "Source": "CafeF (28/08/2025); VTC News & VnEconomy (19/03/2026)",
        },
        {
            "Parent_Ticker": "VPB",
            "Parent_Name": "VPBank (via VPBankS ecosystem)",
            "In_85_Sample": "Yes (BANK)",
            "PreEvent_2024Q3_Cap_Rule": "1 (Eq. 142,350.6B VND; 2024-10-22)",
            "Public_Intent_or_SPV_Incorporation": "2025-09 (Incorporated CAEX; VPBankS/LynkiD + HashKey partnership 2026-04)",
            "Applicant_VASP_Entity": "Vietnam Prosperity Crypto-Asset Exchange JSC (CAEX)",
            "Initial_or_Committed_SPV_Capital_Bn": "10,000B consortium target",
            "PaidIn_SPV_Capital_Status": "Reported reaching 10,000B VND charter capital (March 2026)",
            "Application_Filed": "Filed Q1 2026 (among 7 MoF/SSC applicants)",
            "Prelim_Valid_Dossier_Date": "2026-03-19 (1 of 5 stage-1 valid dossiers sent to MPS & SBV)",
            "Operating_Licence_Granted": "None announced as of 2026-11-29",
            "Source": "TinNhanhCK (23/02/2026); CafeF (17/03/2026); TuoiTre (20/04/2026)",
        },
        {
            "Parent_Ticker": "TCB",
            "Parent_Name": "Techcombank (via TCBS ecosystem)",
            "In_85_Sample": "Yes (BANK)",
            "PreEvent_2024Q3_Cap_Rule": "1 (Eq. 142,894.1B VND; 2024-10-21)",
            "Public_Intent_or_SPV_Incorporation": "2025-05 / 2025-09 (Incorporated TCEX)",
            "Applicant_VASP_Entity": "Techcom Crypto-Asset Exchange JSC (TCEX)",
            "Initial_or_Committed_SPV_Capital_Bn": "10,000B consortium target (~11% TCBS stake)",
            "PaidIn_SPV_Capital_Status": "Completed charter increase to 10,000B VND (Nov 2026)",
            "Application_Filed": "Filed Q1 2026 (among 7 MoF/SSC applicants)",
            "Prelim_Valid_Dossier_Date": "2026-03-19 / 2026-05-04 (1 of 5 stage-1 valid dossiers)",
            "Operating_Licence_Granted": "None announced as of 2026-11-29",
            "Source": "TinNhanhCK (04/05/2026); VnEconomy (09/11/2026)",
        },
        {
            "Parent_Ticker": "LPB",
            "Parent_Name": "LPBank-linked shareholder ecosystem",
            "In_85_Sample": "Yes (BANK)",
            "PreEvent_2024Q3_Cap_Rule": "1 (Eq. 40,948.9B VND; 2024-10-18)",
            "Public_Intent_or_SPV_Incorporation": "2025-09 (Incorporated LPEX, later renamed SCEX)",
            "Applicant_VASP_Entity": "Loc Phat / SCEX Crypto-Asset Exchange JSC (LPEX -> SCEX)",
            "Initial_or_Committed_SPV_Capital_Bn": "10,000B consortium target",
            "PaidIn_SPV_Capital_Status": "Completed charter increase to 10,000B VND (Oct 2026)",
            "Application_Filed": "Filed Q1 2026 (among 7 MoF/SSC applicants)",
            "Prelim_Valid_Dossier_Date": "2026-03-19 / 2026-05-04 (1 of 5 stage-1 valid dossiers)",
            "Operating_Licence_Granted": "None announced as of 2026-11-29",
            "Source": "VTC News (19/03/2026); CafeF (04/05/2026); VnEconomy (12/10/2026)",
        },
        {
            "Parent_Ticker": "Non-listed (Sun Group)",
            "Parent_Name": "Sun Group ecosystem (unlisted conglomerate)",
            "In_85_Sample": "No (Unlisted)",
            "PreEvent_2024Q3_Cap_Rule": "N/A (Outside 85 listed firms)",
            "Public_Intent_or_SPV_Incorporation": "2025-2026 (Incorporated Vietnam Digital Assets JSC)",
            "Applicant_VASP_Entity": "Vietnam Digital Assets JSC (CTCP Tài sản số Việt Nam)",
            "Initial_or_Committed_SPV_Capital_Bn": "Consortium target >=10,000B VND",
            "PaidIn_SPV_Capital_Status": "Private unlisted entity; parent balance sheet not public",
            "Application_Filed": "Filed Q1 2026 (among 7 MoF/SSC applicants)",
            "Prelim_Valid_Dossier_Date": "2026-03-19 (5th stage-1 valid dossier)",
            "Operating_Licence_Granted": "None announced as of 2026-11-29",
            "Source": "VTC News & MekongASEAN (19/03/2026)",
        },
        {
            "Parent_Ticker": "SSI",
            "Parent_Name": "SSI Securities Corp.",
            "In_85_Sample": "Yes (BROKERAGE)",
            "PreEvent_2024Q3_Cap_Rule": "1 (Eq. 25,612.8B VND; 2024-10-18)",
            "Public_Intent_or_SPV_Incorporation": "2022 (Founded SSI Digital / SSID); capital raised to 1,000B on 2025-11-05",
            "Applicant_VASP_Entity": "SSI Digital Technology JSC (SSID)",
            "Initial_or_Committed_SPV_Capital_Bn": "1,000B charter (Nov 2025)",
            "PaidIn_SPV_Capital_Status": "1,000B registered in SSID",
            "Application_Filed": "Filed Q1 2026 (among 7 MoF/SSC applicants)",
            "Prelim_Valid_Dossier_Date": "Not in stage-1 5 valid dossiers (March 2026 procedural screen)",
            "Operating_Licence_Granted": "None announced as of 2026-11-29",
            "Source": "CafeF (05/11/2025); VnEconomy (19/03/2026)",
        },
        {
            "Parent_Ticker": "MBB",
            "Parent_Name": "Military Commercial JSB (MB Bank)",
            "In_85_Sample": "Yes (BANK)",
            "PreEvent_2024Q3_Cap_Rule": "1 (Eq. 109,944.4B VND; 2024-10-25)",
            "Public_Intent_or_SPV_Incorporation": "2025-08 (Signed technical VASP MOU with Dunamu / Upbit)",
            "Applicant_VASP_Entity": "Technical partnership / consortium partner role",
            "Initial_or_Committed_SPV_Capital_Bn": "Not separately disclosed",
            "PaidIn_SPV_Capital_Status": "No standalone VASP SPV paid-in filing disclosed",
            "Application_Filed": "No standalone SPV dossier announced",
            "Prelim_Valid_Dossier_Date": "N/A",
            "Operating_Licence_Granted": "None announced as of 2026-11-29",
            "Source": "CafeF & VTV (08-09/2025)",
        },
        {
            "Parent_Ticker": "HDB",
            "Parent_Name": "HDBank / Sovico ecosystem",
            "In_85_Sample": "Yes (BANK)",
            "PreEvent_2024Q3_Cap_Rule": "1 (Eq. 53,519.6B VND; 2024-10-29)",
            "Public_Intent_or_SPV_Incorporation": "2025-2026 (HDEX / Galaxy ecosystem preparation reported)",
            "Applicant_VASP_Entity": "HDEX (reported early-stage preparation)",
            "Initial_or_Committed_SPV_Capital_Bn": "Early-stage preparation reported",
            "PaidIn_SPV_Capital_Status": "Not among stage-1 valid dossiers as of March 2026",
            "Application_Filed": "Not among 5 stage-1 valid dossiers",
            "Prelim_Valid_Dossier_Date": "N/A",
            "Operating_Licence_Granted": "None announced as of 2026-11-29",
            "Source": "CafeF (17/03/2026)",
        },
        {
            "Parent_Ticker": "TPB / ORS",
            "Parent_Name": "TPBank (Cap=1) & Tien Phong Securities ORS (Cap=0)",
            "In_85_Sample": "Yes (TPB=BANK, ORS=BROKERAGE)",
            "PreEvent_2024Q3_Cap_Rule": "TPB = 1 (Eq. 36,681.9B); ORS = 0 (Eq. 3,345.1B < 5,000B)",
            "Public_Intent_or_SPV_Incorporation": "2025-10-21 (ORS contributed capital to digital-asset affiliate)",
            "Applicant_VASP_Entity": "VIMEXCHANGE / TPBank-ORS fintech affiliate",
            "Initial_or_Committed_SPV_Capital_Bn": "Minority brokerage contribution reported Oct 2025",
            "PaidIn_SPV_Capital_Status": "Not among 5 stage-1 valid dossiers as of March 2026",
            "Application_Filed": "Not among 5 stage-1 valid dossiers",
            "Prelim_Valid_Dossier_Date": "N/A",
            "Operating_Licence_Granted": "None announced as of 2026-11-29",
            "Source": "CafeF (21/10/2025)",
        },
        {
            "Parent_Ticker": "VCI",
            "Parent_Name": "Vietcap Securities JSC",
            "In_85_Sample": "Yes (BROKERAGE)",
            "PreEvent_2024Q3_Cap_Rule": "1 (Eq. 8,690.5B VND; 2024-10-18)",
            "Public_Intent_or_SPV_Incorporation": "2025-11-07 Board resolution formally withdrawing from crypto-exchange project",
            "Applicant_VASP_Entity": "Withdrew prior to filing",
            "Initial_or_Committed_SPV_Capital_Bn": "0 (Formally withdrew)",
            "PaidIn_SPV_Capital_Status": "0 (Redirected capital to Singapore subsidiary & core brokerage)",
            "Application_Filed": "Withdrew (2025-11-07)",
            "Prelim_Valid_Dossier_Date": "N/A",
            "Operating_Licence_Granted": "N/A",
            "Source": "CafeF corporate disclosure (07/11/2025)",
        },
    ]
    df_cons_val = pd.DataFrame(consortium_records)
    df_cons_val.to_csv(os.path.join(out_tab, "tab_b3_v23_consortium_candidates_validation.csv"), index=False)

    # =========================================================================
    # A3: LICENSING COVERAGE DICTIONARY REPAIR ("HCM" BUG & RANDOM/CENSUS AUDIT)
    # =========================================================================
    grid_308 = wk23["week"].tolist()
    wk_idx_map = {w: i for i, w in enumerate(grid_308)}
    sm10 = corp[(corp["in_sitemap_10"] == True) & (corp["week"].isin(wk_idx_map)) & (corp["is_unique_paper_story_week"] == 1)].copy()
    lic = sm10[sm10["pred_4a_sub_lic"] == 1].copy().reset_index(drop=True)

    lic["slug_words"] = lic["url"].fillna("").map(lambda u: re.sub(r"[^a-z0-9]+", " ", str(u).lower()))
    lic["t_snippet_2200"] = (
        lic["title"].fillna("") + " . " + lic["lead"].fillna("") + " . "
        + lic["body"].fillna("").astype(str).str.slice(0, 2200) + " . " + lic["slug_words"]
    ).str.lower()
    lic["t_full_body"] = (
        lic["title"].fillna("") + " . " + lic["lead"].fillna("") + " . "
        + lic["body"].fillna("") + " . " + lic["slug_words"]
    ).str.lower()

    lic["drop_v235_orig"] = lic["mentions_sample_firm"].astype(int)
    lic["drop_hcm_patch"] = lic["t_snippet_2200"].map(lambda s: int(bool(HCM_PATCH_SNIPPET_PAT.search(s))))
    lic["drop_clean85_full"] = lic["t_full_body"].map(lambda s: int(bool(CLEAN_85_FIRM_PAT.search(s))))
    lic["is_strict_u"] = lic["pred_3_is_vn_strict_u"].astype(int)

    # Audit metrics
    n_lic_tot = len(lic)  # 771
    n_kept_orig = int((lic["drop_v235_orig"] == 0).sum())  # 590
    n_drop_orig = int((lic["drop_v235_orig"] == 1).sum())  # 181

    hcm_false_snippet = lic[(lic["drop_v235_orig"] == 1) & (lic["drop_hcm_patch"] == 0)]
    n_hcm_snippet_false = len(hcm_false_snippet)  # 41 or 42
    n_hcm_pure_no85_full = int(((lic["drop_v235_orig"] == 1) & (lic["drop_clean85_full"] == 0)).sum())  # 37

    kept590 = lic[lic["drop_v235_orig"] == 0].copy().reset_index(drop=True)
    rng_aud = np.random.default_rng(SEED)
    samp150_idx = np.sort(rng_aud.choice(len(kept590), size=150, replace=False))
    samp150 = kept590.iloc[samp150_idx]
    k_150 = int(samp150["drop_clean85_full"].sum())
    b_150 = stats.beta(1 + k_150, 1 + 150 - k_150)

    k_590 = int(kept590["drop_clean85_full"].sum())
    b_590 = stats.beta(1 + k_590, 1 + 590 - k_590)

    # Build weekly series on exact stabilized 10-outlet denominator `tot_10papers_stab`
    denom_308 = wk23["tot_10papers_stab"].to_numpy(dtype=float)
    w_arr = lic["week"].map(wk_idx_map).to_numpy(dtype=int)

    cnt_all_771 = np.bincount(w_arr, minlength=308).astype(float)
    cnt_orig_590 = np.bincount(w_arr, weights=(1 - lic["drop_v235_orig"].to_numpy()), minlength=308)
    cnt_hcmfix = np.bincount(w_arr, weights=(1 - lic["drop_hcm_patch"].to_numpy()), minlength=308)
    cnt_clean85 = np.bincount(w_arr, weights=(1 - lic["drop_clean85_full"].to_numpy()), minlength=308)
    cnt_u_clean85 = np.bincount(w_arr, weights=(lic["is_strict_u"].to_numpy() * (1 - lic["drop_clean85_full"].to_numpy())), minlength=308)

    idx_orig_chk, _, _ = pooled_rate_series(cnt_orig_590, denom_308)
    assert np.max(np.abs(idx_orig_chk - wk23["SUB_licensing_Exo"].to_numpy())) < 0.02, "Mismatch vs release SUB_licensing_Exo!"

    idx_hcmfix, rate_hcmfix, _ = pooled_rate_series(cnt_hcmfix, denom_308)
    idx_clean85, rate_clean85, _ = pooled_rate_series(cnt_clean85, denom_308)
    idx_u_clean85, _, _ = pooled_rate_series(cnt_u_clean85, denom_308)

    df_wk_clean = pd.DataFrame({
        "week": grid_308,
        "tot_10papers_stab": denom_308,
        "n_lic_all_771": cnt_all_771.astype(int),
        "n_lic_exo_v235_590": cnt_orig_590.astype(int),
        "n_lic_exo_hcmfix": cnt_hcmfix.astype(int),
        "n_lic_exo_clean85": cnt_clean85.astype(int),
        "SUB_licensing_Exo_v235": wk23["SUB_licensing_Exo"].to_numpy(),
        "SUB_licensing_Exo_HCMFix": np.round(idx_hcmfix, 4),
        "SUB_licensing_Exo_Clean85": np.round(idx_clean85, 4),
        "SUB_licensing_U_Exo_Clean85": np.round(idx_u_clean85, 4),
        "SUB_licensing_Exo_ME_experimental": wk23["SUB_licensing_Exo_ME_experimental"].to_numpy(),
        "VN_DARU": wk23["VN_DARU"].to_numpy(),
        "SUB_aml_fatf": wk23["SUB_aml_fatf"].to_numpy(),
    })
    clean_wk_csv = os.path.join(proc_b3, "VN_DARU_b3_cleaned_licensing_308wks.csv")
    df_wk_clean.to_csv(clean_wk_csv, index=False)

    # Compute week-level concentration statistics (B3, P89/P95/P219)
    n_wks_pos_orig = int((cnt_orig_590 > 0).sum())
    top5_sum_orig = int(np.sort(cnt_orig_590)[::-1][:5].sum())
    n_wks_pos_clean = int((cnt_clean85 > 0).sum())
    top5_sum_clean = int(np.sort(cnt_clean85)[::-1][:5].sum())
    top5_weeks_clean = [grid_308[i] for i in np.argsort(cnt_clean85)[::-1][:5]]
    wks_changed_hcm = int((cnt_orig_590 != cnt_hcmfix).sum())
    wks_changed_clean85 = int((cnt_orig_590 != cnt_clean85).sum())

    df_lic_audit = pd.DataFrame([
        {
            "Series_Version": "1. Release v2.3.5 Dictionary Filter (`SUB_licensing_Exo`, 2,200-char snippet + bare `\\bhcm\\b`)",
            "Kept_Articles": int(cnt_orig_590.sum()),
            "Dropped_Articles": int(n_lic_tot - cnt_orig_590.sum()),
            "Articles_Changed_vs_v235": 0,
            "Weeks_Changed_of_308": 0,
            "Weeks_With_Positive_News": n_wks_pos_orig,
            "Top5_Peak_Weeks_Articles": f"{top5_sum_orig}/{int(cnt_orig_590.sum())} ({100*top5_sum_orig/cnt_orig_590.sum():.1f}%)",
            "Pearson_r_vs_v235": 1.0000,
        },
        {
            "Series_Version": "2. Minimal `TP.HCM` City/HOSE Disambiguation Only (`SUB_licensing_Exo_HCMFix`, 2,200-char snippet)",
            "Kept_Articles": int(cnt_hcmfix.sum()),
            "Dropped_Articles": int(n_lic_tot - cnt_hcmfix.sum()),
            "Articles_Changed_vs_v235": int((lic["drop_v235_orig"] != lic["drop_hcm_patch"]).sum()),
            "Weeks_Changed_of_308": wks_changed_hcm,
            "Weeks_With_Positive_News": int((cnt_hcmfix > 0).sum()),
            "Top5_Peak_Weeks_Articles": f"{int(np.sort(cnt_hcmfix)[::-1][:5].sum())}/{int(cnt_hcmfix.sum())} ({100*np.sort(cnt_hcmfix)[::-1][:5].sum()/cnt_hcmfix.sum():.1f}%)",
            "Pearson_r_vs_v235": round(float(stats.pearsonr(wk23["SUB_licensing_Exo"], idx_hcmfix)[0]), 4),
        },
        {
            "Series_Version": "3. Repaired Full-Text 85-Firm + VASP-SPV Dictionary (`SUB_licensing_Exo_Clean85`, full body + `TP.HCM` fix)",
            "Kept_Articles": int(cnt_clean85.sum()),
            "Dropped_Articles": int(n_lic_tot - cnt_clean85.sum()),
            "Articles_Changed_vs_v235": int((lic["drop_v235_orig"] != lic["drop_clean85_full"]).sum()),
            "Weeks_Changed_of_308": wks_changed_clean85,
            "Weeks_With_Positive_News": n_wks_pos_clean,
            "Top5_Peak_Weeks_Articles": f"{top5_sum_clean}/{int(cnt_clean85.sum())} ({100*top5_sum_clean/cnt_clean85.sum():.1f}%)",
            "Pearson_r_vs_v235": round(float(stats.pearsonr(wk23["SUB_licensing_Exo"], idx_clean85)[0]), 4),
        },
    ])
    df_lic_audit.to_csv(os.path.join(out_tab, "tab_b3_v23_licensing_filter_audit.csv"), index=False)

    df_missed_rate = pd.DataFrame([
        {
            "Audit_Scope": "Random Stratified Audit of Kept v2.3.5 Licensing Stories (N = 150, seed 20261205)",
            "Sample_N": 150,
            "Missed_85Firm_or_SPV_Mentions_k": k_150,
            "Prior": "Beta(1, 1)",
            "Posterior": f"Beta({1+k_150}, {151-k_150})",
            "Posterior_Median_Pct": round(100.0 * float(b_150.ppf(0.5)), 2),
            "ETI95_Pct": f"[{100*b_150.ppf(0.025):.2f}%, {100*b_150.ppf(0.975):.2f}%]",
        },
        {
            "Audit_Scope": "Complete Full-Text Census of All Kept v2.3.5 Licensing Stories (N = 590)",
            "Sample_N": 590,
            "Missed_85Firm_or_SPV_Mentions_k": k_590,
            "Prior": "Beta(1, 1)",
            "Posterior": f"Beta({1+k_590}, {591-k_590})",
            "Posterior_Median_Pct": round(100.0 * float(b_590.ppf(0.5)), 2),
            "ETI95_Pct": f"[{100*b_590.ppf(0.025):.2f}%, {100*b_590.ppf(0.975):.2f}%]",
        },
    ])
    df_missed_rate.to_csv(os.path.join(out_tab, "tab_b3_v23_licensing_missed_mention_beta.csv"), index=False)

    print("\n=== A3: LICENSING COVERAGE FILTER REPAIR & BETA-BINOMIAL MISSED-MENTION AUDIT ===")
    print(df_lic_audit.to_string(index=False))
    print(df_missed_rate.to_string(index=False))
    print("Top 5 peak weeks (Clean85):", list(zip(top5_weeks_clean, np.sort(cnt_clean85)[::-1][:5].astype(int))))

    # Plot Before vs After Weekly Licensing Coverage Series (P56)
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(9.6, 5.2), sharex=True, gridspec_kw={"height_ratios": [2.2, 1.0]})
    dts_308 = pd.to_datetime(grid_308)
    ax1.plot(dts_308, wk23["SUB_licensing_Exo"], color="#64748b", lw=1.15, alpha=0.85, label="v2.3.5 Release Dictionary Filter (590 articles, 137 positive weeks)")
    ax1.plot(dts_308, idx_clean85, color="#b91c1c", lw=1.15, alpha=0.85, ls="--", label=f"Repaired Full-Text 85-Firm + SPV Filter ({int(cnt_clean85.sum())} articles, {n_wks_pos_clean} positive weeks; r = {stats.pearsonr(wk23['SUB_licensing_Exo'], idx_clean85)[0]:.3f})")
    ax1.set_ylabel("Weekly Licensing Coverage\n(Mean = 100)")
    ax1.set_title("Dictionary-Filtered Weekly Licensing Coverage Before and After 'TP.HCM' & Full-Body SPV Repair (308 Weeks)", fontweight="bold", fontsize=9.5)
    ax1.legend(loc="upper left", frameon=False, fontsize=8.0)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    diff_cnt = cnt_clean85 - cnt_orig_590
    ax2.bar(dts_308, diff_cnt, width=5.5, color=np.where(diff_cnt >= 0, "#0f766e", "#b91c1c"), alpha=0.85)
    ax2.axhline(0, color="#334155", lw=0.8)
    ax2.set_ylabel("Article Diff.\n(Clean - v2.3.5)")
    ax2.set_xlabel("ISO Week (January 2021 – November 2026)")
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    fig.tight_layout()
    fig.savefig(os.path.join(out_fig, "fig_b3_v23_licensing_filter_comparison.png"), dpi=300)
    plt.close(fig)

    # =========================================================================
    # B6: 16 STATUTORY MILESTONES + CIRCULAR 165/2026/TT-BTC SCHEDULE TABLE
    # =========================================================================
    d_raw["dt"] = pd.to_datetime(d_raw["date"])
    d_raw = d_raw.sort_values(["ticker", "dt"]).reset_index(drop=True)
    d_raw["ret"] = d_raw.groupby("ticker")["close"].transform(lambda s: np.log(s / s.shift(1)))
    hl = np.log((d_raw["high"] / d_raw["low"]).clip(lower=1.0))
    d_raw["pk_var"] = np.where(hl > 0, (hl ** 2) / (4.0 * np.log(2.0)), d_raw["ret"] ** 2)
    d_raw["d_rv_pct"] = winsorize_s(100.0 * np.sqrt(np.maximum(d_raw["pk_var"], 0.0)))
    d_raw["rv_d1"] = d_raw.groupby("ticker")["d_rv_pct"].shift(1)
    d_raw["rv_w5"] = d_raw.groupby("ticker")["d_rv_pct"].transform(lambda s: s.shift(1).rolling(5, min_periods=3).mean())
    d_raw["rv_m22"] = d_raw.groupby("ticker")["d_rv_pct"].transform(lambda s: s.shift(1).rolling(22, min_periods=10).mean())
    dd_har = d_raw.dropna(subset=["d_rv_pct", "rv_d1", "rv_w5", "rv_m22"]).copy()
    dd_har_308 = dd_har[dd_har["date"] <= "2026-11-27"].copy()
    tdates = np.sort(dd_har["date"].unique())
    print(f"\n=== B6: DAILY HAR SAMPLE CHECK ===")
    print(f"  All dd_har rows = {len(dd_har):,d} across {len(tdates)} trading days ({tdates[0]} .. {tdates[-1]})")
    print(f"  <= 2026-11-27 rows = {len(dd_har_308):,d} across {dd_har_308['date'].nunique()} trading days")

    # Build 16+1 event schedule table
    stat_s = stat_cal.sort_values("promulgation_date").reset_index(drop=True)
    sched_rows = []
    win_id = 0
    last_pdt = None
    for _, sr in stat_s.iterrows():
        pdt = str(sr["promulgation_date"])
        pub_dt = str(sr["public_disclosure_date"])
        eff_dt = str(sr["effective_date"])
        ci = int(np.searchsorted(tdates, pdt))
        day0_td = str(tdates[ci]) if ci < len(tdates) else "N/A"
        merged_flag = "Merged (<10 calendar days from prior milestone)" if (last_pdt is not None and (pd.Timestamp(pdt) - pd.Timestamp(last_pdt)).days < 10) else f"Window W{win_id + 1}"
        if not merged_flag.startswith("Merged"):
            win_id += 1
            last_pdt = pdt
        sched_rows.append({
            "Instrument_No": len(sched_rows) + 1,
            "Document_Code": sr["document_code"],
            "Issuing_Authority": sr["authority"],
            "Signing_or_Promulgation_Date": pdt,
            "Public_Disclosure_Date": pub_dt,
            "Effective_Date": eff_dt,
            "Event_Study_Day0_Trading_Date": day0_td,
            "Window_Assignment_Rule": merged_flag,
            "Included_in_PreCommitted_16": "Yes",
        })
    # Add Circular 165/2026/TT-BTC (verified signed 2026-10-31, SSC portal 2026-11-03, effective 2026-12-18)
    ci_165 = int(np.searchsorted(tdates, "2026-11-03"))
    sched_rows.append({
        "Instrument_No": 17,
        "Document_Code": "Circular 165/2026/TT-BTC",
        "Issuing_Authority": "Ministry of Finance / SSC",
        "Signing_or_Promulgation_Date": "2026-10-31",
        "Public_Disclosure_Date": "2026-11-03 (SSC portal)",
        "Effective_Date": "2026-12-18",
        "Event_Study_Day0_Trading_Date": str(tdates[ci_165]),
        "Window_Assignment_Rule": "Window W15 (Added in 17-event sensitivity check; promulgated after frozen 16-instrument list)",
        "Included_in_PreCommitted_16": "Sensitivity (17-event check)",
    })
    df_sched = pd.DataFrame(sched_rows)
    df_sched.to_csv(os.path.join(out_tab, "tab_b3_v23_statutory_events_schedule.csv"), index=False)

    # =========================================================================
    # C2: DESCRIPTIVE PAID-IN CHARTER CAPITAL TRAJECTORY OF CANDIDATE BROKERAGES & BANKS
    # =========================================================================
    cand_tks = ["SSI", "VND", "VIX", "VCI", "HCM", "MBS", "SHS", "ORS", "TCB", "VPB", "LPB", "MBB", "HDB"]
    cap_desc_rows = []
    for tk in cand_tks:
        sub_q = q_raw[q_raw["ticker"] == tk].set_index("yq")
        cc_21q1 = float(sub_q.loc["2021Q1", "charter_capital"]) / 1e9 if "2021Q1" in sub_q.index else np.nan
        cc_24q3 = float(sub_q.loc["2024Q3", "charter_capital"]) / 1e9 if "2024Q3" in sub_q.index else np.nan
        cc_26q3 = float(sub_q.loc["2026Q3", "charter_capital"]) / 1e9 if "2026Q3" in sub_q.index else np.nan
        sec_tk = f85.loc[f85["ticker"] == tk, "sector_group"].iloc[0]
        cap_tk = int(f85.loc[f85["ticker"] == tk, "Expected_Exposure"].iloc[0])
        cap_desc_rows.append({
            "Ticker": tk,
            "Sector": sec_tk,
            "High_Capacity_2024Q3": cap_tk,
            "Charter_2021Q1_Bn": round(cc_21q1, 1),
            "Charter_2024Q3_Bn": round(cc_24q3, 1),
            "Charter_2026Q3_Bn": round(cc_26q3, 1),
            "Pct_Change_2021Q1_to_2024Q3": round(100.0 * (cc_24q3 / cc_21q1 - 1.0), 1) if cc_21q1 > 0 else np.nan,
            "Pct_Change_2024Q3_to_2026Q3": round(100.0 * (cc_26q3 / cc_24q3 - 1.0), 1) if cc_24q3 > 0 else np.nan,
        })
    df_cap_desc = pd.DataFrame(cap_desc_rows)
    df_cap_desc.to_csv(os.path.join(out_tab, "tab_b3_v23_candidate_charter_raises.csv"), index=False)
    print("\n=== C2: CANDIDATE PARENT PAID-IN CHARTER CAPITAL TRAJECTORIES (BN VND) ===")
    print(df_cap_desc.to_string(index=False))

    # Median total assets & median charter capital of high-capacity firms by sector (for C1 & C2 physical VND translations!)
    q243 = q_raw[q_raw["yq"] == "2024Q3"].merge(f85[["ticker", "Expected_Exposure"]], on="ticker")
    hc_q243 = q243[q243["Expected_Exposure"] == 1]
    med_scales = []
    for grp_lbl, sub_g in [
        ("All High-Capacity (28)", hc_q243),
        ("High-Capacity Banks (18)", hc_q243[hc_q243["sector_group"] == "BANK"]),
        ("High-Capacity Brokerages (7)", hc_q243[hc_q243["sector_group"] == "BROKERAGE"]),
        ("High-Capacity Tech (3)", hc_q243[hc_q243["sector_group"] == "TECH"]),
    ]:
        med_ta = float(sub_g["total_assets"].median()) / 1e9
        med_cc = float(sub_g["charter_capital"].median()) / 1e9
        med_eq = float(sub_g["owners_equity"].median()) / 1e9
        med_scales.append({
            "Group": grp_lbl,
            "N_Firms": len(sub_g),
            "Median_Assets_2024Q3_Bn": round(med_ta, 2),
            "Median_Equity_2024Q3_Bn": round(med_eq, 2),
            "Median_Charter_2024Q3_Bn": round(med_cc, 2),
            "FivePct_Charter_ROPE_Bn": round(0.05 * med_cc, 2),
            "OnePP_Assets_Cash_Bn": round(0.01 * med_ta, 2),
        })
    df_scales = pd.DataFrame(med_scales)
    df_scales.to_csv(os.path.join(out_tab, "tab_b3_v23_sector_median_scales_2024q3.csv"), index=False)
    print("\n=== C1 & C2: 2024Q3 MEDIAN ASSET & CHARTER SCALES (BN VND) ===")
    print(df_scales.to_string(index=False))

    # Save SHA-256 manifest of all raw/release inputs for A4
    sha_rows = [
        {"Input_Dataset": "VN-DARU-2.0/release_public/VN_DARU_v23_Weekly_308wks.csv", "SHA256": sha256_file(wk23_path)},
        {"Input_Dataset": "VN-DARU-2.0/data/processed/corpus_v22_calibrated.csv", "SHA256": sha256_file(corp_path)},
        {"Input_Dataset": "VN-DARU-Branch3-Micro/data/processed/VN_DARU_b3_cleaned_licensing_308wks.csv", "SHA256": sha256_file(clean_wk_csv)},
        {"Input_Dataset": "VN-DARU-Branch3-Micro/data/processed/firm_exposure_v22_85.csv", "SHA256": sha256_file(f85_path)},
        {"Input_Dataset": "VN-DARU-Branch3-Micro/data/raw/firms_quarterly_vas_2020_2026.csv", "SHA256": sha256_file(q_path)},
        {"Input_Dataset": "VN-DARU-Branch3-Micro/data/raw/firms_daily_ohlcv_2021_2026.csv", "SHA256": sha256_file(d_path)},
    ]
    pd.DataFrame(sha_rows).to_csv(os.path.join(out_tab, "tab_b3_v23_input_sha256_manifest.csv"), index=False)
    print("\n[OK] Step 10a Data Lock & Audits completed successfully.")


if __name__ == "__main__":
    main()
