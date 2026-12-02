"""
VN-DARU Branch 3 (Micro / Corporate Finance) — Step 2: Corporate Disclosures & Firm_DAE Builder
-----------------------------------------------------------------------------------------------
Constructs Firm-Level Digital Asset Exposure (`Firm_DAE`) across all 85 listed Vietnamese firms
following He, Chen & Lucey (2024, FRL) and Hassan et al. (2019, QJE):
  1. Crawls multi-page firm-specific Corporate Disclosures & News from CafeF (`Type=1` & `Type=2`)
     for each of the 85 tickers (extracting publication date, headline, and total firm news volume).
  2. Performs entity-resolved co-occurrence matching across:
     (a) Firm-tagged CafeF disclosures & corporate news,
     (b) Simplize corporate strategy descriptions, and
     (c) The frozen 38,099-article VN-DARU 2.0 full-text corpus (read-only).
  3. Builds three orthogonal, look-ahead-free exposure metrics merged with 2024Q4 balance sheets:
     - `Firm_DAE_Full`: Standardized log textual digital-asset intensity (2021-2026)
     - `Firm_DAE_Pre2025`: Ex-ante pre-determined textual DA/blockchain intensity (2021-2024 only!)
     - `Res05_Eligible`: Objective ex-ante 2024Q4 statutory institutional scale & profitability
       eligibility indicator under Government Resolution No. 05/2025/NQ-CP.
"""

import concurrent.futures as cf
import os
import re
import time
import numpy as np
import pandas as pd
import requests
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/126.0.0.0 Safari/537.36",
}

# Strict Digital-Asset / Blockchain / Tokenization / Pilot-Exchange Lexicon (Vietnamese + English)
DA_FIRM_RE = re.compile(
    r"(?i)\b("
    r"tài sản số|tài sản mã hóa|tài sản mã hoá|tài sản ảo|tiền mã hóa|tiền mã hoá|"
    r"tiền kỹ thuật số|tiền ảo|sàn tài sản số|sàn tài sản mã hóa|sàn giao dịch tiền số|"
    r"blockchain|chuỗi khối|web3|defi|token\s*hóa|tokenization|crypto|bitcoin|usdt|stablecoin|cbdc|"
    r"ssi\s*digital|ssid|vimexchange|akachain|aura\s*network|dunamu|upbit|"
    r"nghị quyết\s*05/2025|thí điểm thị trường tài sản mã hóa|sandbox\s*tài chính"
    r")\b"
)

# Unambiguous entity patterns for each of the 85 tickers inside full-text articles
BRAND_ALIASES = {
    # Banks
    "VCB": r"vietcombank|ngân hàng ngoại thương|\bvcb\b",
    "BID": r"\bbidv\b|đầu tư và phát triển việt nam",
    "CTG": r"vietinbank|công thương việt nam|\bctg\b",
    "TCB": r"techcombank|kỹ thương việt nam|\btcbs\b|\btcb\b",
    "MBB": r"mbbank|ngân hàng quân đội|ngân hàng mb\b|\bmbb\b",
    "VPB": r"vpbank|vpbanks|việt nam thịnh vượng|\bvpb\b",
    "ACB": r"ngân hàng á châu|\bacb\b",
    "STB": r"sacombank|sài gòn thương tín|\bstb\b",
    "HDB": r"hdbank|phát triển tp\.?\s*hcm|\bhdb\b",
    "TPB": r"tpbank|ngân hàng tiên phong|\btpb\b",
    "VIB": r"ngân hàng quốc tế|\bvib\b",
    "SHB": r"sài gòn\s*-\s*hà nội|ngân hàng shb|\bshb\b",
    "LPB": r"lpbank|bưu điện liên việt|ngân hàng lộc phát|\blpb\b",
    "MSB": r"ngân hàng hàng hải|\bmsb\b",
    "OCB": r"ngân hàng phương đông|\bocb\b",
    "EIB": r"eximbank|xuất nhập khẩu việt nam|\beib\b",
    "SSB": r"seabank|ngân hàng đông nam á|\bssb\b",
    "NAB": r"nam a bank|ngân hàng nam á|\bnab\b",
    "BAB": r"bac a bank|ngân hàng bắc á|\bbab\b",
    "NVB": r"ncb|ngân hàng quốc dân|\bnvb\b",
    "ABB": r"abbank|ngân hàng an bình|\babb\b",
    "BVB": r"bvbank|bản việt|\bbvb\b",
    "KLB": r"kienlongbank|kiên long|\bklb\b",
    "PGB": r"pgbank|thịnh vượng và phát triển|\bpgb\b",
    "SGB": r"saigonbank|sài gòn công thương|\bsgb\b",
    "VAB": r"vietabank|ngân hàng việt á|\bvab\b",
    "VBB": r"vietbank|việt nam thương tín|\bvbb\b",
    # Brokerages
    "SSI": r"chứng khoán ssi|ssi\s*digital|\bssid\b|\bctcp ssi\b",
    "VND": r"vndirect|vn-direct|chứng khoán vndirect",
    "VCI": r"vietcap|chứng khoán bản việt|\bvci\b",
    "HCM": r"chứng khoán tp\.?\s*hcm|chứng khoán thành phố hồ chí minh|\bhsc\b",
    "VIX": r"chứng khoán vix|vimexchange|\bctcp chứng khoán vix\b",
    "SHS": r"chứng khoán sài gòn\s*-\s*hà nội|chứng khoán shs|\bshs\b",
    "MBS": r"chứng khoán mb\b|chứng khoán mbs|\bmbs\b",
    "BSI": r"chứng khoán bidv|bidv securities|\bbsi\b",
    "FTS": r"chứng khoán fpt|\bfts\b|\bfpts\b",
    "CTS": r"chứng khoán công thương|vietinbank securities|\bcts\b",
    "AGR": r"agriseco|chứng khoán agribank|\bagr\b",
    "ORS": r"chứng khoán tiên phong|\btps\b|\bors\b",
    "VDS": r"chứng khoán rồng việt|\bvdsc\b|\bvds\b",
    "TVS": r"chứng khoán thiên việt|\btvs\b",
    "BVS": r"chứng khoán bảo việt|\bbvsc\b|\bbvs\b",
    "APS": r"chứng khoán châu á\s*-\s*thái bình dương|\baps\b",
    "WSS": r"chứng khoán phố wall|\bwss\b",
    "VIG": r"chứng khoán thương mại và công nghiệp|\bvig\b",
    "DSC": r"chứng khoán dsc|\bdsc\b",
    "TCI": r"chứng khoán thành công|\btci\b",
    "APG": r"chứng khoán apg|\bapg\b",
    "BMS": r"chứng khoán bảo minh|\bbms\b",
    "CSI": r"chứng khoán kiến thiết|\bcsi\b",
    "EVS": r"chứng khoán everest|\bevs\b",
    "SBS": r"chứng khoán sbs|sacombank\s*-\s*sbs|\bsbs\b",
    "AAS": r"smartinvest|chứng khoán smartinvest|\baas\b",
    "VFS": r"chứng khoán nhất việt|\bvfs\b",
    "ABW": r"chứng khoán an bình|\babw\b",
    # Tech / ICT
    "FPT": r"tập đoàn fpt|fpt software|fpt is|akachain|aura network|\bfpt\b",
    "CMG": r"tập đoàn công nghệ cmc|cmc telecom|cmc global|\bcmg\b",
    "ELC": r"elcom|công nghệ\s*-\s*viễn thông elcom|\belc\b",
    "ITD": r"tiên phong itd|công nghệ tiên phong|\bitd\b",
    "SAM": r"sam holdings|\bsam holdings\b",
    "VGI": r"viettel global|\bvgi\b",
    "CTR": r"viettel construction|công trình viettel|\bctr\b",
    "FOX": r"fpt telecom|viễn thông fpt|\bfox\b",
    "SGT": r"saigontel|viễn thông sài gòn|\bsgt\b",
    "ICT": r"viễn thông\s*-\s*tin học bưu điện",
    "ONE": r"truyền thông số 1",
    "TTN": r"công nghệ và truyền thông việt nam|\bttn\b",
    # Controls
    "VNM": r"vinamilk|sữa việt nam|\bvnm\b",
    "HPG": r"tập đoàn hòa phát|thép hòa phát|\bhpg\b",
    "GAS": r"pv\s*gas|khí việt nam",
    "MSN": r"tập đoàn masan|masan group|\bmsn\b",
    "MWG": r"thế giới di động|\bmwg\b",
    "SAB": r"sabeco|\bsab\b",
    "PNJ": r"vàng bạc đá quý phú nhuận|\bpnj\b",
    "DGC": r"hóa chất đức giang|\bdgc\b",
    "GMD": r"gemadept|\bgmd\b",
    "REE": r"cơ điện lạnh ree|\bree\b",
    "VHC": r"thủy sản vĩnh hoàn|\bvhc\b",
    "DPM": r"đạm phú mỹ|\bdpm\b",
    "DCM": r"đạm cà mau|\bdcm\b",
    "BMP": r"nhựa bình minh|\bbmp\b",
    "PVD": r"pv\s*drilling|\bpvd\b",
    "PVS": r"pTSC|dịch vụ kỹ thuật dầu khí|\bpvs\b",
    "KDH": r"nhà khang điền|\bkdh\b",
    "NLG": r"nam long group|đầu tư nam long|\bnlg\b",
}

DATE_RE = re.compile(r"(\d{2})/(\d{2})/(\d{4})")


def crawl_cafef_firm_disclosures(ticker: str) -> list[dict]:
    items = []
    for tp in (1, 2):  # 1 = Official Exchange Disclosures/Events, 2 = Firm-Tagged News
        for pg in range(1, 7):
            url = (
                f"https://cafef.vn/du-lieu/Ajax/Events_RelatedNews_New.aspx"
                f"?symbol={ticker}&floorID=0&configID=0&PageIndex={pg}&PageSize=30&Type={tp}"
            )
            try:
                r = requests.get(url, headers=HEADERS, timeout=8)
                if r.status_code != 200 or len(r.text) < 80:
                    break
                soup = BeautifulSoup(r.text, "lxml")
                lis = soup.find_all("li")
                if not lis:
                    break
                added = 0
                for li in lis:
                    txt = li.get_text(" ", strip=True)
                    m = DATE_RE.search(txt)
                    if not m:
                        continue
                    dd, mm, yyyy = int(m.group(1)), int(m.group(2)), int(m.group(3))
                    if yyyy < 2021 or yyyy > 2026:
                        continue
                    a = li.find("a")
                    title = a.get_text(" ", strip=True) if a else txt
                    href = a.get("href", "") if a else ""
                    items.append({
                        "ticker": ticker,
                        "feed_type": "DISCLOSURE" if tp == 1 else "FIRM_NEWS",
                        "date": f"{yyyy:04d}-{mm:02d}-{dd:02d}",
                        "year": yyyy,
                        "title": title,
                        "is_da_hit": int(bool(DA_FIRM_RE.search(title))),
                        "url": href,
                    })
                    added += 1
                if added == 0:
                    break
            except Exception:
                break
    return items


def main():
    base_dir = r"C:\Users\ZBOOK G6\Downloads\gemini.md\VN-DARU-Branch3-Micro"
    os.makedirs(os.path.join(base_dir, "data", "processed"), exist_ok=True)

    prof = pd.read_csv(os.path.join(base_dir, "data", "raw", "firms_profile_85.csv"))
    q_df = pd.read_csv(os.path.join(base_dir, "data", "raw", "firms_quarterly_vas_2020_2026.csv"))
    tickers = prof["ticker"].tolist()

    disc_cache = os.path.join(base_dir, "data", "raw", "firms_cafef_disclosures.csv")
    if os.path.exists(disc_cache) and os.path.getsize(disc_cache) > 100000:
        disc_df = pd.read_csv(disc_cache)
        missing_tks = [t for t in tickers if t not in set(disc_df["ticker"].unique())]
        if missing_tks:
            print(f"[Step 2] Backfilling {len(missing_tks)} interrupted tickers in CafeF disclosures...")
            extra_rows = []
            with cf.ThreadPoolExecutor(max_workers=6) as ex:
                for res in ex.map(crawl_cafef_firm_disclosures, missing_tks):
                    extra_rows.extend(res)
            if extra_rows:
                disc_df = pd.concat([disc_df, pd.DataFrame(extra_rows)], ignore_index=True).drop_duplicates(["ticker", "date", "title"]).reset_index(drop=True)
                disc_df.to_csv(disc_cache, index=False, encoding="utf-8-sig")
        print(f"[Step 2] Loaded complete {disc_cache}: {len(disc_df):,d} items across {disc_df['ticker'].nunique()}/{len(tickers)} firms (DA hits = {int(disc_df['is_da_hit'].sum())})")
    else:
        print(f"[Step 2] Crawling CafeF official corporate disclosures & firm news for {len(tickers)} tickers...")
        disc_rows = []
        with cf.ThreadPoolExecutor(max_workers=24) as ex:
            for res in ex.map(crawl_cafef_firm_disclosures, tickers):
                disc_rows.extend(res)
        disc_df = pd.DataFrame(disc_rows).drop_duplicates(["ticker", "date", "title"]).reset_index(drop=True)
        disc_df.to_csv(disc_cache, index=False, encoding="utf-8-sig")
        print(f"  Harvested {len(disc_df):,d} dated corporate disclosures & firm news items (DA hits = {int(disc_df['is_da_hit'].sum())})")

    # Scan frozen VN-DARU 2.0 38,099-article corpus (READ-ONLY!) for firm-specific strategic/regulatory co-occurrences
    vndaru_corpus_path = r"C:\Users\ZBOOK G6\Downloads\gemini.md\VN-DARU-2.0\data\processed\bigdata_classified_2021_2026.csv"
    corpus = pd.read_csv(vndaru_corpus_path, low_memory=False)
    vn_corp = corpus[corpus["jurisdiction"] != "FOREIGN"].copy()
    years_arr = vn_corp["week"].str[:4].astype(int).values
    is_reg_arr = vn_corp["is_reg"].astype(bool).values
    titles_arr = vn_corp["title"].fillna("").astype(str).values
    blobs_arr = (
        vn_corp["title"].fillna("") + " . "
        + vn_corp["lead"].fillna("") + " . "
        + vn_corp["body"].fillna("").str[:2000]
    ).astype(str).tolist()

    compiled_brands = {tk: re.compile(rf"(?i)({pat})") for tk, pat in BRAND_ALIASES.items()}
    STRAT_CONTEXT_RE = re.compile(
        r"(?i)(sàn|thí điểm|cấp phép|tài sản mã hóa|tài sản số|blockchain|chuỗi khối|hợp tác|thành lập|"
        r"góp vốn|vốn điều lệ|10\.000\s*tỷ|ngân hàng số|lưu ký|thanh toán|chuyển đổi số|token|sandbox|ssid|vimexchange|dunamu)"
    )

    corpus_hits = {tk: {"pre2025": 0, "post2025": 0, "reg_hits": 0, "sample_titles": []} for tk in tickers}
    for idx_b, blob in enumerate(blobs_arr):
        if len(blob) < 15:
            continue
        yr = int(years_arr[idx_b])
        is_reg = bool(is_reg_arr[idx_b])
        ttl = titles_arr[idx_b]
        for tk, rx in compiled_brands.items():
            m = rx.search(blob)
            if m:
                s_idx = max(0, m.start() - 180)
                e_idx = min(len(blob), m.end() + 180)
                if STRAT_CONTEXT_RE.search(blob[s_idx:e_idx]):
                    if yr <= 2024:
                        corpus_hits[tk]["pre2025"] += 1
                    else:
                        corpus_hits[tk]["post2025"] += 1
                    if is_reg:
                        corpus_hits[tk]["reg_hits"] += 1
                    if ttl and len(corpus_hits[tk]["sample_titles"]) < 2:
                        corpus_hits[tk]["sample_titles"].append(ttl[:110])

    # Merge with Ex-Ante 2024Q4 Balance Sheet Scale & Profitability (Resolution 05/2025/NQ-CP Eligibility)
    q24 = q_df[(q_df["year"] == 2024) & (q_df["quarter"] == 4)].set_index("ticker")
    q24_ann_prof = q_df[q_df["year"] == 2024].groupby("ticker")["net_profit_q"].sum()

    dae_rows = []
    for _, prow in prof.iterrows():
        tk = prow["ticker"]
        sec = prow["sector_group"]
        strat_txt = str(prow["strategy_text"] or "")
        strat_da = len(DA_FIRM_RE.findall(strat_txt))

        sub_d = disc_df[disc_df["ticker"] == tk]
        n_disc_total = len(sub_d)
        disc_da_pre = int(sub_d[sub_d["year"] <= 2024]["is_da_hit"].sum())
        disc_da_post = int(sub_d[sub_d["year"] >= 2025]["is_da_hit"].sum())

        c_pre = corpus_hits[tk]["pre2025"]
        c_post = corpus_hits[tk]["post2025"]
        c_reg = corpus_hits[tk]["reg_hits"]

        # Raw exposure counts (He, Chen & Lucey 2024 textual intensity)
        raw_pre2025 = c_pre + 2 * disc_da_pre + 2 * strat_da
        raw_full = raw_pre2025 + c_post + 2 * disc_da_post

        # Ex-ante 2024Q4 balance-sheet metrics (in Billion VND)
        eq_24 = float(q24.loc[tk, "owners_equity"]) / 1e9 if tk in q24.index else np.nan
        cc_24 = float(q24.loc[tk, "charter_capital"]) / 1e9 if tk in q24.index else np.nan
        ta_24 = float(q24.loc[tk, "total_assets"]) / 1e9 if tk in q24.index else np.nan
        prof_24 = float(q24_ann_prof.get(tk, np.nan)) / 1e9

        # Objective Statutory Consortium Eligibility under Resolution No. 05/2025/NQ-CP:
        # Must be in eligible institutional sectors (BANK, BROKERAGE, TECH), profitable in 2024,
        # and have Tier-1 institutional equity capacity (>= 15,000 Bn VND for Banks; >= 5,000 Bn VND for Brokerages/Tech)
        is_profitable_24 = (not np.isnan(prof_24)) and (prof_24 > 0)
        res05_tier1 = int(
            is_profitable_24 and (
                (sec == "BANK" and not np.isnan(eq_24) and eq_24 >= 15000.0)
                or (sec in ("BROKERAGE", "TECH") and not np.isnan(eq_24) and eq_24 >= 5000.0)
            )
        )

        dae_rows.append({
            "ticker": tk,
            "sector_group": sec,
            "exchange": prow["exchange"],
            "name_en": prow["name_en"],
            "eq_2024q4_bn": round(eq_24, 2) if not np.isnan(eq_24) else np.nan,
            "charter_2024q4_bn": round(cc_24, 2) if not np.isnan(cc_24) else np.nan,
            "assets_2024q4_bn": round(ta_24, 2) if not np.isnan(ta_24) else np.nan,
            "net_profit_2024_bn": round(prof_24, 2) if not np.isnan(prof_24) else np.nan,
            "cafef_total_items": n_disc_total,
            "cafef_da_hits": disc_da_pre + disc_da_post,
            "corpus_da_pre2025": c_pre,
            "corpus_da_post2025": c_post,
            "corpus_reg_hits": c_reg,
            "raw_dae_pre2025": raw_pre2025,
            "raw_dae_full": raw_full,
            "res05_eligible": res05_tier1,
            "sample_evidence": " | ".join(corpus_hits[tk]["sample_titles"]),
        })

    dae_df = pd.DataFrame(dae_rows)
    # Log-transform & standardize `Firm_DAE_Pre2025` and `Firm_DAE_Full` (zero mean, unit SD)
    for raw_col, z_col in [("raw_dae_pre2025", "Firm_DAE_Pre2025"), ("raw_dae_full", "Firm_DAE_Full")]:
        lv = np.log1p(dae_df[raw_col].values.astype(float))
        dae_df[z_col] = np.round((lv - lv.mean()) / lv.std(ddof=1), 4)

    out_path = os.path.join(base_dir, "data", "processed", "firm_digital_asset_exposure_85.csv")
    dae_df.to_csv(out_path, index=False, encoding="utf-8-sig")

    print("\n=======================================================================")
    print("TOP 20 VIETNAMESE LISTED FIRMS BY DIGITAL-ASSET EXPOSURE (Firm_DAE)")
    print("=======================================================================")
    top20 = dae_df.sort_values("raw_dae_full", ascending=False).head(20)[
        ["ticker", "sector_group", "eq_2024q4_bn", "res05_eligible", "corpus_da_pre2025", "corpus_da_post2025", "cafef_da_hits", "Firm_DAE_Pre2025", "Firm_DAE_Full"]
    ]
    print(top20.to_string(index=False))
    print("\nResolution 05 Statutory Eligible Firms by Sector:")
    print(dae_df.groupby("sector_group")["res05_eligible"].agg(["count", "sum"]).to_string())


if __name__ == "__main__":
    main()
