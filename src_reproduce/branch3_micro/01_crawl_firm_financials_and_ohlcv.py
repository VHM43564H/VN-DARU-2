"""
VN-DARU Branch 3 (Micro / Corporate Finance) — Step 1: Institutional Firm Crawler
---------------------------------------------------------------------------------
Crawls 85 listed Vietnamese corporations across HOSE, HNX, and UPCoM (2020-2026):
  - 27 Commercial Banks
  - 28 Securities Brokerages
  - 12 ICT / Fintech / Technology Firms
  - 18 Matched Non-Financial Large-Cap Controls
Data harvested per firm:
  1. Company Profile & Strategy (Vietcap IQ-Insight + Simplize API)
  2. Quarterly Audited/Reviewed VAS Financial Statements (2020Q1-2026Q3):
     Balance Sheet, Income Statement, Cash Flow, and Financial Footnotes (with exact `publicDate`)
  3. Daily Stock Exchange OHLCV (DNSE Official Stock Feed, 2020-12-21 to 2026-12-01)
"""

import concurrent.futures as cf
import datetime as dt
import json
import os
import time
import numpy as np
import pandas as pd
import requests

UNIVERSE = {
    "BANK": [
        "VCB", "BID", "CTG", "TCB", "MBB", "VPB", "ACB", "STB", "HDB", "TPB",
        "VIB", "SHB", "LPB", "MSB", "OCB", "EIB", "SSB", "NAB", "BAB", "NVB",
        "ABB", "BVB", "KLB", "PGB", "SGB", "VAB", "VBB",
    ],
    "BROKERAGE": [
        "SSI", "VND", "VCI", "HCM", "VIX", "SHS", "MBS", "BSI", "FTS", "CTS",
        "AGR", "ORS", "VDS", "TVS", "BVS", "APS", "WSS", "VIG", "DSC", "TCI",
        "APG", "BMS", "CSI", "EVS", "SBS", "AAS", "VFS", "ABW",
    ],
    "TECH": [
        "FPT", "CMG", "ELC", "ITD", "SAM", "VGI", "CTR", "FOX", "SGT", "ICT",
        "ONE", "TTN",
    ],
    "CONTROL": [
        "VNM", "HPG", "GAS", "MSN", "MWG", "SAB", "PNJ", "DGC", "GMD", "REE",
        "VHC", "DPM", "DCM", "BMP", "PVD", "PVS", "KDH", "NLG",
    ],
}

VCI_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/126.0.0.0 Safari/537.36",
    "Accept": "application/json",
    "Origin": "https://trading.vietcap.com.vn",
    "Referer": "https://trading.vietcap.com.vn/",
}

GEN_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/126.0.0.0 Safari/537.36",
    "Accept": "application/json",
}

P1 = int(dt.datetime(2020, 12, 14).timestamp())
P2 = int(dt.datetime(2026, 12, 2).timestamp())


def get_json_retry(url: str, headers: dict, retries: int = 3, timeout: int = 12):
    for attempt in range(retries):
        try:
            r = requests.get(url, headers=headers, timeout=timeout)
            if r.status_code == 200:
                return r.json()
            if r.status_code == 404:
                return None
        except Exception:
            pass
        time.sleep(0.35 * (attempt + 1))
    return None


def safe_float(d: dict, key: str, default: float = 0.0) -> float:
    v = d.get(key)
    if v is None:
        return default
    try:
        return float(v)
    except Exception:
        return default


def crawl_single_firm(args: tuple[str, str]):
    sector, ticker = args
    # 1. Profile (Vietcap + Simplize)
    vci_prof_raw = get_json_retry(
        f"https://iq.vietcap.com.vn/api/iq-insight-service/v1/company/{ticker}", VCI_HEADERS
    )
    vci_prof = (vci_prof_raw or {}).get("data") or {}

    sim_raw = get_json_retry(f"https://api.simplize.vn/api/company/summary/{ticker}", GEN_HEADERS)
    sim = (sim_raw or {}).get("data") or {}

    prof_row = {
        "ticker": ticker,
        "sector_group": sector,
        "exchange": sim.get("stockExchange") or vci_prof.get("exchange") or "UNKNOWN",
        "name_vi": sim.get("nameVi") or vci_prof.get("viOrganName") or ticker,
        "name_en": vci_prof.get("enOrganName") or sim.get("nameEn") or ticker,
        "market_cap_vnd": safe_float(vci_prof, "marketCap", safe_float(sim, "marketCap", np.nan)),
        "beta_5y": safe_float(sim, "beta5y", np.nan),
        "strategy_text": " | ".join(
            str(sim.get(k) or "")
            for k in ["mainService", "businessLine", "businessStrategy", "businessOverall", "detailInfo"]
        )[:4000],
    }

    # 2. Quarterly Financial Statements (BS, IS, CF, NOTE) from Vietcap
    sec_data = {}
    for sec in ["BALANCE_SHEET", "INCOME_STATEMENT", "CASH_FLOW", "NOTE"]:
        res = get_json_retry(
            f"https://iq.vietcap.com.vn/api/iq-insight-service/v1/company/{ticker}/financial-statement?section={sec}",
            VCI_HEADERS,
        )
        q_list = ((res or {}).get("data") or {}).get("quarters") or []
        q_map = {}
        for item in q_list:
            yr = item.get("yearReport")
            qt = item.get("lengthReport")
            if yr and qt in (1, 2, 3, 4) and int(yr) >= 2020:
                q_map[(int(yr), int(qt))] = item
        sec_data[sec] = q_map

    all_yq = sorted(set(sec_data["BALANCE_SHEET"].keys()) | set(sec_data["INCOME_STATEMENT"].keys()))
    q_rows = []
    for yr, qt in all_yq:
        bs = sec_data["BALANCE_SHEET"].get((yr, qt), {})
        inc = sec_data["INCOME_STATEMENT"].get((yr, qt), {})
        cf_d = sec_data["CASH_FLOW"].get((yr, qt), {})
        nt = sec_data["NOTE"].get((yr, qt), {})

        tot_assets = safe_float(bs, "bsa53", np.nan)
        if np.isnan(tot_assets) or tot_assets <= 0:
            continue

        equity = safe_float(bs, "bsa78", np.nan)
        charter_cap = safe_float(bs, "bsa80", np.nan)
        intangibles = max(safe_float(bs, "bsa36", 0.0), 0.0)
        gross_it_software = max(safe_float(bs, "bsa37", intangibles), 0.0)
        cf_cash = safe_float(cf_d, "cfa38", np.nan)
        bs_cash = safe_float(bs, "bsa2", 0.0)
        liquid_cash = cf_cash if (not np.isnan(cf_cash) and cf_cash > 0) else max(bs_cash, 0.0)

        capex_q = max(-safe_float(cf_d, "cfa19", 0.0), 0.0)
        net_profit_q = safe_float(inc, "isa20", np.nan)
        opex_admin_q = abs(safe_float(inc, "isb39", 0.0)) if sector == "BANK" else abs(safe_float(inc, "isa10", 0.0))

        # Sector-specific accounting lines
        gross_loans = safe_float(bs, "bsb104", np.nan) if sector == "BANK" else np.nan
        llr_stock = abs(safe_float(bs, "bsb105", 0.0)) if sector == "BANK" else np.nan
        credit_prov_q = abs(safe_float(inc, "isb41", 0.0)) if sector == "BANK" else np.nan
        nii_q = safe_float(inc, "isb27", np.nan) if sector == "BANK" else np.nan

        brok_rev_q = safe_float(inc, "iss42", np.nan) if sector == "BROKERAGE" else np.nan
        brok_margin_loans = max(safe_float(bs, "bss215", 0.0), 0.0) if sector == "BROKERAGE" else np.nan
        tot_rev_q = safe_float(inc, "isa1", np.nan) if sector != "BANK" else (
            safe_float(inc, "isb27", 0.0) + safe_float(nt, "nob100", 0.0)
        )
        client_cash = max(safe_float(bs, "nos395", safe_float(nt, "nos395", 0.0)), 0.0) if sector == "BROKERAGE" else np.nan

        pub_dt = str(bs.get("publicDate") or inc.get("publicDate") or "")[:10]
        q_rows.append({
            "ticker": ticker,
            "sector_group": sector,
            "year": yr,
            "quarter": qt,
            "yq": f"{yr}Q{qt}",
            "public_date": pub_dt,
            "total_assets": tot_assets,
            "owners_equity": equity,
            "charter_capital": charter_cap,
            "intangible_assets": intangibles,
            "gross_it_software": gross_it_software,
            "liquid_cash": liquid_cash,
            "capex_q": capex_q,
            "net_profit_q": net_profit_q,
            "opex_admin_q": opex_admin_q,
            "tot_rev_q": tot_rev_q,
            "gross_loans": gross_loans,
            "llr_stock": llr_stock,
            "credit_prov_q": credit_prov_q,
            "nii_q": nii_q,
            "brok_rev_q": brok_rev_q,
            "brok_margin_loans": brok_margin_loans,
            "client_settlement_cash": client_cash,
        })

    # 3. Daily Stock Exchange OHLCV from DNSE (skip HTTP if already cached)
    if os.environ.get("SKIP_OHLCV") == "1":
        return prof_row, q_rows, []
    ohlc_raw = get_json_retry(
        f"https://services.entrade.com.vn/chart-api/v2/ohlcs/stock?from={P1}&to={P2}&symbol={ticker}&resolution=1D",
        GEN_HEADERS,
    )
    d_rows = []
    if ohlc_raw and ohlc_raw.get("t"):
        t_arr = ohlc_raw["t"]
        o_arr, h_arr, l_arr, c_arr, v_arr = ohlc_raw["o"], ohlc_raw["h"], ohlc_raw["l"], ohlc_raw["c"], ohlc_raw["v"]
        for i in range(len(t_arr)):
            if c_arr[i] is not None and c_arr[i] > 0:
                d_rows.append({
                    "ticker": ticker,
                    "sector_group": sector,
                    "date": dt.datetime.utcfromtimestamp(t_arr[i] + 7 * 3600).strftime("%Y-%m-%d"),
                    "open": float(o_arr[i]),
                    "high": float(h_arr[i]),
                    "low": float(l_arr[i]),
                    "close": float(c_arr[i]),
                    "volume": float(v_arr[i] or 0.0),
                })

    return prof_row, q_rows, d_rows


def main():
    base_dir = r"C:\Users\ZBOOK G6\Downloads\gemini.md\VN-DARU-Branch3-Micro"
    os.makedirs(os.path.join(base_dir, "data", "raw"), exist_ok=True)

    tasks = [(sec, tk) for sec, tks in UNIVERSE.items() for tk in tks]
    print(f"[Branch 3 Crawler] Launching institutional crawl across {len(tasks)} listed Vietnamese firms...")

    profs, all_q, all_d = [], [], []
    with cf.ThreadPoolExecutor(max_workers=20) as ex:
        futs = {ex.submit(crawl_single_firm, t): t for t in tasks}
        done = 0
        for fut in cf.as_completed(futs):
            sec, tk = futs[fut]
            done += 1
            try:
                p_row, q_rows, d_rows = fut.result()
                profs.append(p_row)
                all_q.extend(q_rows)
                all_d.extend(d_rows)
                if done % 15 == 0 or done == len(tasks):
                    print(f"  [{done:2d}/{len(tasks)}] {tk:4s} ({sec:9s}): {len(q_rows):2d} quarters | {len(d_rows):4d} trading days")
            except Exception as e:
                print(f"  [WARN] {tk} failed: {e}")

    prof_df = pd.DataFrame(profs).sort_values(["sector_group", "ticker"]).reset_index(drop=True)
    q_df = pd.DataFrame(all_q).sort_values(["ticker", "year", "quarter"]).reset_index(drop=True)
    d_df = (
        pd.DataFrame(all_d).drop_duplicates(["ticker", "date"]).sort_values(["ticker", "date"]).reset_index(drop=True)
        if len(all_d) > 0 else pd.DataFrame()
    )

    prof_df.to_csv(os.path.join(base_dir, "data", "raw", "firms_profile_85.csv"), index=False, encoding="utf-8-sig")
    q_df.to_csv(os.path.join(base_dir, "data", "raw", "firms_quarterly_vas_2020_2026.csv"), index=False, encoding="utf-8-sig")
    if len(d_df) > 0:
        d_df.to_csv(os.path.join(base_dir, "data", "raw", "firms_daily_ohlcv_2021_2026.csv"), index=False, encoding="utf-8-sig")
    else:
        d_df = pd.read_csv(os.path.join(base_dir, "data", "raw", "firms_daily_ohlcv_2021_2026.csv"))

    print("\n=======================================================================")
    print("BRANCH 3 STEP 1 CRAWL COMPLETE")
    print("=======================================================================")
    print(f"Firms crawled              : {len(prof_df)} ({prof_df['sector_group'].value_counts().to_dict()})")
    print(f"Quarterly VAS observations : {len(q_df):,d} across {q_df['ticker'].nunique()} firms ({q_df['yq'].min()} .. {q_df['yq'].max()})")
    print(f"Daily OHLCV observations   : {len(d_df):,d} across {d_df['ticker'].nunique()} firms ({d_df['date'].min()} .. {d_df['date'].max()})")


if __name__ == "__main__":
    main()
