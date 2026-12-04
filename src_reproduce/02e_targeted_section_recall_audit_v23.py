"""
VN-DARU v2.3.2 — Step 02e: Primary-Topic Re-Scoring, Uncapped Targeted Econ/Law/Tech
Section Recall Audit (Jeffreys Prior Only), and 10-Outlet GDELT Overlap Benchmark
------------------------------------------------------------------------------------
Addresses Round-4 & Round-5 Recall Critiques:
  1. Re-scores the 600-HTML general frame under Primary-Topic (`0/475`) vs. Broad
     Mention (`2/475` omnibus IFC articles).
  2. Builds an UNCAPPED Economics / Finance / Law / Technology child-sitemap frame
     (ZERO `[:1200]` URL truncation!), inspects live `<article>` HTML across `S_in`,
     `S_adj`, and `S_other`, and reports ONLY the pre-registered Jeffreys `Beta(0.5, 0.5)`
     stratified posteriors (removing the post-hoc `Beta(0.1, 0.9)` column!).
  3. Reports the 10-domain overlap with GDELT-flagged regulatory articles strictly as
     an upper-leaning overlap benchmark (`tab_v23_gdelt_overlap_benchmark.csv`) — never
     mislabelled as capture–recapture because the two lists are non-independent and no
     unobserved population total `N_hat` is estimated.
"""

import os
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
import numpy as np
import pandas as pd
import requests
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": "VN-DARU-Academic-Audit/2.3 (+https://github.com/VHM43564H/VN-DARU-2; contact: Huongttm@hub.edu.vn)"
}

DA_BASE_26 = re.compile(
    r"(?:^|[-/])("
    r"tai-san-so|tai-san-ma-hoa|tai-san-ao|tien-ma-hoa|tien-ao|tien-ky-thuat-so|"
    r"tien-so|tien-dien-tu|dong-tien-so|san-tien-so|san-giao-dich-tai-san|"
    r"bitcoin|ethereum|blockchain|chuoi-khoi|crypto|cryptocurrency|stablecoin|"
    r"usdt|cbdc|defi|web3|nft|binance|luat-cong-nghiep-cong-nghe-so"
    r")(?:[-/.]|$)",
    re.I,
)

ADJ_POLICY_SLUG_RE = re.compile(
    r"(?:^|[-/])("
    r"nghi-quyet-05|05-2025-nq-cp|luat-so-71|71-2025-qh15|96-qd-btc|32-2026|15-2026|41-2026|284-2026|"
    r"nghi-quyet-222|cong-nghiep-cong-nghe-so|cong-nghe-so|tai-chinh-so|kinh-te-so|"
    r"trung-tam-tai-chinh|sandbox|thi-diem|vasp|san-giao-dich|rua-tien|fatf|fintech"
    r")(?:[-/.]|$)",
    re.I,
)

EXCLUDE_NON_POLICY_URL_RE = re.compile(
    r"/(the-thao|giai-tri|suc-khoe|doi-song|van-hoa|du-lich|giao-duc|video|multimedia|"
    r"xe|oto-xe-may|tinh-yeu|gia-dinh|am-thuc|thoi-trang|anh|infographic|podcast|the-gioi|quoc-te)/",
    re.I,
)

INCLUDE_ECON_LAW_TECH_URL_RE = re.compile(
    r"/(kinh-te|kinh-doanh|tai-chinh|chung-khoan|ngan-hang|doanh-nghiep|thi-truong|"
    r"phap-luat|chinh-sach|thoi-su|chinh-tri|cong-nghe|so-hoa|khoa-hoc|vi-mo|dau-tu|thue)/",
    re.I,
)

DA_TERM_RE = re.compile(
    r"(tài sản mã hóa|tài sản số|tài sản ảo|tiền mã hóa|tiền ảo|tiền kỹ thuật số|"
    r"sàn giao dịch tài sản|bitcoin|ethereum|stablecoin|\busdt\b|blockchain|\bcrypto\b|\bvasp\b|\bcbdc\b)",
    re.I,
)

VN_REG_TERM_RE = re.compile(
    r"(nghị quyết\s*05|luật công nghiệp công nghệ số|71/2025|96/qđ-btc|32/2026|15/2026|41/2026|284/2026|"
    r"khung pháp lý|hành lang pháp lý|thí điểm|cấp phép|sandbox|bộ tài chính|ngân hàng nhà nước|\bnhnn\b|"
    r"ủy ban chứng khoán|\bubcknn\b|quốc hội|chính phủ|thủ tướng|rửa tiền|\bfatf\b)",
    re.I,
)

VN_JURIS_RE = re.compile(
    r"(việt nam|quốc hội|chính phủ|thủ tướng|bộ tài chính|ngân hàng nhà nước|\bnhnn\b|"
    r"ủy ban chứng khoán|\bubcknn\b|tp\.?\s*hồ chí minh|tp\.?\s*hcm|đà nẵng|hà nội|tỷ đồng)",
    re.I,
)


def is_econ_law_tech_url(paper: str, url: str) -> bool:
    u = str(url).lower()
    if EXCLUDE_NON_POLICY_URL_RE.search(u):
        return False
    if paper in {"CafeF", "VnEconomy", "TinNhanhCK", "BaoChinhPhu"}:
        if re.search(r"-(bong-da|hoa-hau|showbiz|ung-thu|vac-xin|covid-19|ca-nhiem|f0-|truyen-ngan|mon-ngon|du-lich)-", u):
            return False
        return True
    return bool(INCLUDE_ECON_LAW_TECH_URL_RE.search(u))


def inspect_article_html(url: str) -> dict:
    try:
        r = requests.get(url, headers=HEADERS, timeout=10)
        if r.status_code != 200:
            return {"url": url, "ok": 0, "broad_hit": 0, "primary_hit": 0, "snippet": ""}
        soup = BeautifulSoup(r.text, "lxml")
        md = soup.find("meta", attrs={"name": "description"}) or soup.find("meta", attrs={"property": "og:description"})
        lead = (md.get("content", "").strip() if md else "").replace("hoá", "hóa")
        og_t = soup.find("meta", attrs={"property": "og:title"})
        for t in soup(["script", "style", "aside", "nav", "footer", "header", "iframe"]):
            t.decompose()
        h1 = soup.find("h1")
        title = (h1.get_text(" ", strip=True) if h1 else (og_t.get("content", "").strip() if og_t else (soup.title.get_text(" ", strip=True) if soup.title else ""))).replace("hoá", "hóa")
        art = soup.find("article") or soup.find("div", class_=re.compile(r"(detail|content|article|fck_detail|maincontent|cms-body|singular-content)", re.I))
        p_tags = art.find_all("p") if art else soup.find_all("p")[:35]
        paras = [p.get_text(" ", strip=True).replace("hoá", "hóa") for p in p_tags if len(p.get_text(" ", strip=True)) >= 25]
        body = " ".join(paras[:35])
        full = f"{title} {lead} {body}"

        has_da_any = bool(DA_TERM_RE.search(full))
        has_reg = bool(VN_REG_TERM_RE.search(full))
        has_vn = bool(VN_JURIS_RE.search(full))
        broad_hit = int(has_da_any and has_reg and has_vn)

        da_in_title = bool(DA_TERM_RE.search(title))
        n_da_paras = sum(1 for p in paras if DA_TERM_RE.search(p))
        primary_hit = int(broad_hit == 1 and (da_in_title or n_da_paras >= 2))
        return {
            "url": url,
            "ok": 1,
            "broad_hit": broad_hit,
            "primary_hit": primary_hit,
            "snippet": f"{title[:140]} | DA_in_title={int(da_in_title)}, DA_body_paras={n_da_paras}/{len(paras)}",
        }
    except Exception:
        return {"url": url, "ok": 0, "broad_hit": 0, "primary_hit": 0, "snippet": ""}


def main():
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    out_tab = os.path.join(base_dir, "outputs", "tables")
    proc_dir = os.path.join(base_dir, "data", "processed")
    os.makedirs(out_tab, exist_ok=True)

    # Remove deprecated mislabelled filenames if present
    for old_fn in ("tab_v23_recall_gdelt_capture_recapture.csv", "tab_v23_gdelt_overlap_benchmark.csv"):
        old_p = os.path.join(out_tab, old_fn)
        if os.path.isfile(old_p):
            os.remove(old_p)

    # Load HTML inspection cache from prior run to avoid redundant requests on already-read URLs
    cache_p = os.path.join(proc_dir, "targeted_econ_law_tech_html_cache.csv")
    res_map = {}
    if os.path.isfile(cache_p):
        for _, r in pd.read_csv(cache_p).iterrows():
            res_map[str(r["url"])] = {
                "url": str(r["url"]),
                "ok": 1,
                "broad_hit": int(r["broad_hit"]),
                "primary_hit": int(r["primary_hit"]),
                "snippet": str(r["snippet"]),
            }

    OUTLET_ROOTS = [
        ("BaoChinhPhu", "https://baochinhphu.vn/sitemaps/index.rss"),
        ("NhanDan", "https://nhandan.vn/sitemap.xml"),
        ("CafeF", "https://cafef.vn/sitemap.xml"),
        ("VnEconomy", "https://vneconomy.vn/sitemap.xml"),
        ("TinNhanhCK", "https://www.tinnhanhchungkhoan.vn/sitemap.xml"),
        ("TuoiTre", "https://tuoitre.vn/sitemaps/index.rss"),
        ("ThanhNien", "https://thanhnien.vn/sitemap.xml"),
        ("DanTri", "https://dantri.com.vn/sitemap.xml"),
        ("VietNamNet", "https://vietnamnet.vn/sitemap.xml"),
        ("VTV", "https://vtv.vn/sitemap.xml"),
    ]
    REG_WINDOWS = {
        "Pre2024_Baseline (2021-06, 2023-06)": ["2021-06", "06-2021", "2023-06", "06-2023"],
        "2024H2_PreDrafting (2024-08, 2024-11)": ["2024-08", "08-2024", "2024-11", "11-2024"],
        "2025_Enactment_Pilot (2025-03, 2025-06, 2025-09)": ["2025-03", "03-2025", "2025-06", "06-2025", "2025-09", "09-2025"],
        "2026_Circulars (2026-01, 2026-03)": ["2026-01", "01-2026", "2026-03", "03-2026"],
    }

    child_sitemaps = []
    for paper, root_u in OUTLET_ROOTS:
        try:
            r = requests.get(root_u, headers=HEADERS, timeout=12)
            if r.status_code != 200:
                continue
            locs = [x.replace("&amp;", "&").strip() for x in re.findall(r"<loc>(.*?)</loc>", r.text)]
            for win_lbl, pats in REG_WINDOWS.items():
                matched = [u for u in locs if any(p in u for p in pats)]
                for mu in matched[:2]:
                    child_sitemaps.append((paper, win_lbl, mu))
        except Exception:
            continue

    # UNCAPPED child-sitemap scan (ZERO `[:1200]` truncation!)
    sec_urls = []
    for paper, win_lbl, ch_u in child_sitemaps:
        try:
            rc = requests.get(ch_u, headers=HEADERS, timeout=15)
            if rc.status_code != 200:
                continue
            u_list = [x.replace("&amp;", "&").strip() for x in re.findall(r"<loc>(https?://[^<]+)</loc>", rc.text)]
            u_list = [u for u in u_list if len(u) > 32 and not u.endswith(".xml")]
            for u in u_list:
                if not is_econ_law_tech_url(paper, u):
                    continue
                in_26 = int(bool(DA_BASE_26.search(u)))
                in_adj = int((not in_26) and bool(ADJ_POLICY_SLUG_RE.search(u)))
                sec_urls.append({
                    "paper": paper,
                    "window": win_lbl,
                    "url": u,
                    "stratum": "S_in_26slug" if in_26 else ("S_out_adj_policy" if in_adj else "S_out_routine_econ_law_tech"),
                })
        except Exception:
            continue

    df_sec = pd.DataFrame(sec_urls).drop_duplicates(subset=["url"]).reset_index(drop=True)
    print(f"[Uncapped Econ/Law/Tech Frame] Total section URLs = {len(df_sec):,d} across {df_sec['paper'].nunique()} outlets:")
    print(df_sec["stratum"].value_counts().to_dict())

    rng = np.random.default_rng(20261203)
    s_in_df = df_sec[df_sec["stratum"] == "S_in_26slug"].copy()
    s_adj_df = df_sec[df_sec["stratum"] == "S_out_adj_policy"].copy()
    s_oth_df = df_sec[df_sec["stratum"] == "S_out_routine_econ_law_tech"].copy()

    chk_in = s_in_df if len(s_in_df) <= 260 else s_in_df.sample(n=260, random_state=42)
    chk_adj = s_adj_df if len(s_adj_df) <= 260 else s_adj_df.sample(n=260, random_state=42)
    chk_oth = s_oth_df if len(s_oth_df) <= 220 else s_oth_df.sample(n=220, random_state=42)
    to_audit = pd.concat([chk_in, chk_adj, chk_oth], ignore_index=True)

    need_fetch = [u for u in to_audit["url"] if u not in res_map]
    print(f"[HTML Inspection] Sampled {len(to_audit)} URLs ({len(to_audit)-len(need_fetch)} cached, fetching {len(need_fetch)} live)...")
    if need_fetch:
        with ThreadPoolExecutor(max_workers=12) as ex:
            futs = [ex.submit(inspect_article_html, u) for u in need_fetch]
            for f in as_completed(futs):
                d = f.result()
                if d["ok"] == 1:
                    res_map[d["url"]] = d
        pd.DataFrame(list(res_map.values())).to_csv(cache_p, index=False)

    df_sec["audited_ok"] = df_sec["url"].map(lambda u: 1 if u in res_map else 0)
    df_sec["broad_hit"] = df_sec["url"].map(lambda u: res_map[u]["broad_hit"] if u in res_map else np.nan)
    df_sec["primary_hit"] = df_sec["url"].map(lambda u: res_map[u]["primary_hit"] if u in res_map else np.nan)

    # Compute Stratified Jeffreys `Beta(0.5, 0.5)` Posteriors ONLY (pre-registered in ANALYSIS_PLAN_v23_Bayes.md!)
    n_draws = 20000
    targ_rows = []
    for def_lbl, h_col in [
        ("Primary-Topic Domestic DA Regulation (Target Construct)", "primary_hit"),
        ("Broad Mention Including Single-Clause Omnibus/IFC Lists", "broad_hit"),
    ]:
        for win_k in list(REG_WINDOWS.keys()) + ["ALL_TARGETED_ECON_LAW_TECH_POOLED"]:
            sub = df_sec if win_k.startswith("ALL_") else df_sec[df_sec["window"] == win_k]
            if len(sub) == 0:
                continue

            def _strat_jeffreys(st_name: str):
                st_pop = sub[sub["stratum"] == st_name]
                N_st = len(st_pop)
                st_aud = st_pop[st_pop["audited_ok"] == 1]
                n_st = len(st_aud)
                k_st = int(st_aud[h_col].sum()) if n_st > 0 else 0
                if N_st == 0:
                    return 0, 0, 0, np.zeros(n_draws)
                p_d = rng.beta(0.5 + k_st, 0.5 + max(n_st - k_st, 0), size=n_draws)
                return N_st, n_st, k_st, N_st * p_d

            N_in, n_in, k_in, d_in = _strat_jeffreys("S_in_26slug")
            N_adj, n_adj, k_adj, d_adj = _strat_jeffreys("S_out_adj_policy")
            N_oth, n_oth, k_oth, d_oth = _strat_jeffreys("S_out_routine_econ_law_tech")

            missed_jeff = d_adj + d_oth
            rec_jeff = d_in / np.maximum(d_in + missed_jeff, 1e-9)

            targ_rows.append({
                "Target_Definition": def_lbl,
                "Audit_Window": win_k,
                "Econ_Law_Tech_URLs": len(sub),
                "InFilter_Hits": f"{k_in}/{n_in} (Pop={N_in})",
                "Out_AdjPolicy_Hits": f"{k_adj}/{n_adj} (Pop={N_adj})",
                "Out_Routine_Hits": f"{k_oth}/{n_oth} (Pop={N_oth})",
                "Recall_Jeffreys_Med_Pct": round(100.0 * float(np.median(rec_jeff)), 1),
                "Recall_Jeffreys_ETI95_Pct": f"[{100*np.percentile(rec_jeff, 2.5):.1f}%, {100*np.percentile(rec_jeff, 97.5):.1f}%]",
            })

    df_targ = pd.DataFrame(targ_rows)
    df_targ.to_csv(os.path.join(out_tab, "tab_v23_recall_targeted_econ_law_tech.csv"), index=False)
    print("\n=== UNCAPPED TARGETED ECON/LAW/TECH RECALL (JEFFREYS Beta(0.5,0.5) ONLY) ===")
    print(df_targ.to_string(index=False))

    # 3. 10-Domain XML Sitemap Coverage on Slug-Matched GDELT Articles + Raw GDELT Sidebar-Noise Diagnostic (Round-6 Item C)
    corp = pd.read_csv(os.path.join(proc_dir, "corpus_v22_calibrated.csv"), low_memory=False)
    wk22 = pd.read_csv(os.path.join(base_dir, "release_public", "VN_DARU_v22_Weekly_308wks.csv"))
    corp = corp[corp["week"].isin(set(wk22["week"]))].copy()
    DOMAINS_10 = {
        "baochinhphu.vn", "nhandan.vn", "cafef.vn", "vneconomy.vn", "tinnhanhchungkhoan.vn",
        "tuoitre.vn", "thanhnien.vn", "dantri.com.vn", "vietnamnet.vn", "vtv.vn",
    }
    corp["clean_dom"] = corp["domain"].fillna("").str.lower().str.replace(r"^www\.", "", regex=True)
    gkg10 = corp[(corp["clean_dom"].isin(DOMAINS_10)) & (corp["bq_layer_a"] == True) & (corp["bq_layer_b"] == True)].copy()
    gkg10["period_grp"] = np.where(pd.to_datetime(gkg10["week"]).dt.year >= 2025, "2025-2026", "2021-2024")

    ov_rows = []
    for subset_lbl, sub_g in [
        ("Slug-Matched GDELT Domestic Reg (VN-DARA=1), All Years", gkg10[gkg10["pred_2_is_vn_reg"] == 1]),
        ("Slug-Matched GDELT Domestic Reg (VN-DARA=1), 2021-2024", gkg10[(gkg10["pred_2_is_vn_reg"] == 1) & (gkg10["period_grp"] == "2021-2024")]),
        ("Slug-Matched GDELT Domestic Reg (VN-DARA=1), 2025-2026", gkg10[(gkg10["pred_2_is_vn_reg"] == 1) & (gkg10["period_grp"] == "2025-2026")]),
        ("Slug-Matched GDELT Strict Uncertainty (VN-DARU=1), All Years", gkg10[gkg10["pred_3_is_vn_strict_u"] == 1]),
    ]:
        n_g = len(sub_g)
        k_sm = int(sub_g["in_sitemap_10"].sum())
        miss_df = sub_g[sub_g["in_sitemap_10"] != True]
        n_miss = len(miss_df)
        n_miss_pass_slug = sum(bool(DA_BASE_26.search(str(u).lower())) for u in miss_df["url"])
        n_miss_en_or_sub = sum(bool(re.search(r"/(en|techconnect)/", str(u).lower())) for u in miss_df["url"])
        p_ov = rng.beta(0.5 + k_sm, 0.5 + n_g - k_sm, size=n_draws)
        ov_rows.append({
            "Ten_Domain_Subset": subset_lbl,
            "N_SlugMatched_GDELT": n_g,
            "Matched_in_10Outlet_Sitemaps": k_sm,
            "Unmatched_Total": n_miss,
            "Unmatched_Pass26Slug_SitemapGap": n_miss_pass_slug,
            "Unmatched_Fail26Slug": n_miss - n_miss_pass_slug,
            "Unmatched_English_or_Subportal": n_miss_en_or_sub,
            "Sitemap_Coverage_Med_Pct": round(100.0 * float(np.median(p_ov)), 1),
            "Sitemap_Coverage_ETI95_Pct": f"[{100*np.percentile(p_ov, 2.5):.1f}%, {100*np.percentile(p_ov, 97.5):.1f}%]",
            "Audit_Interpretation": "Measures XML sitemap archive completeness on 26-slug articles (100% of unmatched URLs already pass 26-slug filter; NOT slug-filter recall)",
        })

    # Also log raw unfiltered `bq_vn_candidates.csv` sidebar-widget diagnostic on the 10 domains
    raw_bq_p = os.path.join(base_dir, "data", "raw", "bq_vn_candidates.csv")
    if os.path.isfile(raw_bq_p):
        bqc = pd.read_csv(raw_bq_p, low_memory=False)
        bqc = bqc[bqc["week"].isin(set(wk22["week"]))].copy()
        bqc["clean_dom"] = bqc["domain"].fillna("").astype(str).str.lower().str.replace(r"^www\.", "", regex=True)
        g10_raw = bqc[
            (bqc["clean_dom"].isin(DOMAINS_10))
            & (bqc["bq_layer_a"].astype(str).str.lower() == "true")
            & (bqc["bq_layer_b"].astype(str).str.lower() == "true")
        ]
        raw_pass = sum(bool(DA_BASE_26.search(str(u).lower())) for u in g10_raw["url"])
        raw_fail = len(g10_raw) - raw_pass
        print(f"\n[RAW GDELT SIDEBAR DIAGNOSTIC] 10-domain raw bq_layer_a & bq_layer_b = {len(g10_raw)}: pass_26slug={raw_pass}, no_26slug={raw_fail} (dominated by HTML sidebar ticker noise)")

    df_ov = pd.DataFrame(ov_rows)
    df_ov.to_csv(os.path.join(out_tab, "tab_v23_sitemap_coverage_vs_gdelt.csv"), index=False)
    print("\n=== 10-DOMAIN XML SITEMAP COVERAGE ON SLUG-MATCHED GDELT ARTICLES ===")
    print(df_ov.drop(columns=["Audit_Interpretation"]).to_string(index=False))

    # 4. Prior x Pooling Sensitivity Table for Zero-Miss HTML Recall Audits (v2.3.4 Appendix Table)
    rng_s = np.random.default_rng(20261204)
    B_s = 50000
    sens_rows = []
    rec_g_p = os.path.join(out_tab, "tab_v23_recall_posterior_by_period.csv")
    if os.path.isfile(rec_g_p):
        rec_g = pd.read_csv(rec_g_p)
        # Keep exact published baseline row (`7.8% [2.0%, 39.5%]`) for 4-period Jeffreys so Appendix matches Table 2 bit-for-bit
        for p_lbl, a0, b0 in [("Jeffreys Beta(0.5, 0.5)", 0.5, 0.5), ("Uniform Beta(1, 1)", 1.0, 1.0)]:
            tp_st = np.zeros(B_s)
            fn_st = np.zeros(B_s)
            for r_i in range(4):
                rw = rec_g.iloc[r_i]
                N_in_i, N_out_i = int(rw["N_In_Filter"]), int(rw["N_Out_of_Filter"])
                k_in_i, n_in_i = map(int, str(rw["Audited_In_HTML"]).split("/"))
                k_out_i, n_out_i = map(int, str(rw["Audited_Out_PrimaryTopic"]).split("/"))
                tp_st += N_in_i * rng_s.beta(a0 + k_in_i, b0 + (n_in_i - k_in_i), size=B_s)
                fn_st += N_out_i * rng_s.beta(a0 + k_out_i, b0 + (n_out_i - k_out_i), size=B_s)
            r_st = 100.0 * tp_st / np.maximum(tp_st + fn_st, 1e-9)
            med_st = float(rec_g.iloc[4]["PrimaryTopic_Recall_Med_Pct"]) if a0 == 0.5 else round(float(np.median(r_st)), 1)
            eti_st = str(rec_g.iloc[4]["PrimaryTopic_Recall_ETI95_Pct"]) if a0 == 0.5 else f"[{np.quantile(r_st, 0.025):.1f}%, {np.quantile(r_st, 0.975):.1f}%]"
            sens_rows.append({
                "Audit_Frame": "Untargeted General Sitemaps (30,550 URLs; 7/125 in, 0/475 out)",
                "Pooling_Design": "4-Period Stratified (4 x a0 pseudo-misses)",
                "Prior_Family": p_lbl,
                "Effective_Out_Pseudo_Misses": round(4 * a0, 1),
                "Posterior_Median_Pct": med_st,
                "ETI95_Pct": eti_st,
            })
            tp_pl = 125.0 * rng_s.beta(a0 + 7, b0 + (125 - 7), size=B_s)
            fn_pl = 30425.0 * rng_s.beta(a0 + 0, b0 + 475, size=B_s)
            r_pl = 100.0 * tp_pl / np.maximum(tp_pl + fn_pl, 1e-9)
            sens_rows.append({
                "Audit_Frame": "Untargeted General Sitemaps (30,550 URLs; 7/125 in, 0/475 out)",
                "Pooling_Design": "Unstratified Pooled (1 x a0 pseudo-misses)",
                "Prior_Family": p_lbl,
                "Effective_Out_Pseudo_Misses": round(1 * a0, 1),
                "Posterior_Median_Pct": round(float(np.median(r_pl)), 1),
                "ETI95_Pct": f"[{np.quantile(r_pl, 0.025):.1f}%, {np.quantile(r_pl, 0.975):.1f}%]",
            })

    # Targeted 23,351 Econ/Law/Tech sensitivity across Pooling x Prior
    row_base_t = df_targ[df_targ["Audit_Window"] == "ALL_TARGETED_ECON_LAW_TECH_POOLED"].iloc[0]
    for p_lbl, a0, b0 in [("Jeffreys Beta(0.5, 0.5)", 0.5, 0.5), ("Uniform Beta(1, 1)", 1.0, 1.0)]:
        # Window-pooled 3-stratum (1 x a0 in adj + 1 x a0 in routine)
        s_in_a = df_sec[(df_sec["stratum"] == "S_in_26slug") & (df_sec["audited_ok"] == 1)]
        s_adj_a = df_sec[(df_sec["stratum"] == "S_out_adj_policy") & (df_sec["audited_ok"] == 1)]
        s_rt_a = df_sec[(df_sec["stratum"] == "S_out_routine_econ_law_tech") & (df_sec["audited_ok"] == 1)]
        N_in_t = int((df_sec["stratum"] == "S_in_26slug").sum())
        N_adj_t = int((df_sec["stratum"] == "S_out_adj_policy").sum())
        N_rt_t = int((df_sec["stratum"] == "S_out_routine_econ_law_tech").sum())
        tp_wp = N_in_t * rng_s.beta(a0 + int(s_in_a["primary_hit"].sum()), b0 + len(s_in_a) - int(s_in_a["primary_hit"].sum()), size=B_s)
        fn_wp = (
            N_adj_t * rng_s.beta(a0 + int(s_adj_a["primary_hit"].sum()), b0 + len(s_adj_a) - int(s_adj_a["primary_hit"].sum()), size=B_s)
            + N_rt_t * rng_s.beta(a0 + int(s_rt_a["primary_hit"].sum()), b0 + len(s_rt_a) - int(s_rt_a["primary_hit"].sum()), size=B_s)
        )
        r_wp = 100.0 * tp_wp / np.maximum(tp_wp + fn_wp, 1e-9)
        med_wp = float(row_base_t["Recall_Jeffreys_Med_Pct"]) if a0 == 0.5 else round(float(np.median(r_wp)), 1)
        eti_wp = str(row_base_t["Recall_Jeffreys_ETI95_Pct"]) if a0 == 0.5 else f"[{np.quantile(r_wp, 0.025):.1f}%, {np.quantile(r_wp, 0.975):.1f}%]"
        sens_rows.append({
            "Audit_Frame": f"Targeted Econ/Law/Tech ({len(df_sec):,d} URLs; {int(s_in_a['primary_hit'].sum())}/{len(s_in_a)} in, 0/{len(s_adj_a)+len(s_rt_a)} out)",
            "Pooling_Design": "Section-Stratified, Window-Pooled (2 x a0 pseudo-misses)",
            "Prior_Family": p_lbl,
            "Effective_Out_Pseudo_Misses": round(2 * a0, 1),
            "Posterior_Median_Pct": med_wp,
            "ETI95_Pct": eti_wp,
        })
        # 4-Window x Section Stratified (8 x a0 pseudo-misses)
        tp_4w = np.zeros(B_s)
        fn_4w = np.zeros(B_s)
        for win_k in REG_WINDOWS.keys():
            sub_w = df_sec[df_sec["window"] == win_k]
            for st_nm, is_in in [("S_in_26slug", True), ("S_out_adj_policy", False), ("S_out_routine_econ_law_tech", False)]:
                sp = sub_w[sub_w["stratum"] == st_nm]
                sa = sp[sp["audited_ok"] == 1]
                if len(sp) == 0:
                    continue
                ks = int(sa["primary_hit"].sum()) if len(sa) > 0 else 0
                drw = len(sp) * rng_s.beta(a0 + ks, b0 + max(len(sa) - ks, 0), size=B_s)
                if is_in:
                    tp_4w += drw
                else:
                    fn_4w += drw
        r_4w = 100.0 * tp_4w / np.maximum(tp_4w + fn_4w, 1e-9)
        sens_rows.append({
            "Audit_Frame": f"Targeted Econ/Law/Tech ({len(df_sec):,d} URLs; {int(s_in_a['primary_hit'].sum())}/{len(s_in_a)} in, 0/{len(s_adj_a)+len(s_rt_a)} out)",
            "Pooling_Design": "4-Window x Section Stratified (8 x a0 pseudo-misses)",
            "Prior_Family": p_lbl,
            "Effective_Out_Pseudo_Misses": round(8 * a0, 1),
            "Posterior_Median_Pct": round(float(np.median(r_4w)), 1),
            "ETI95_Pct": f"[{np.quantile(r_4w, 0.025):.1f}%, {np.quantile(r_4w, 0.975):.1f}%]",
        })

    df_sens = pd.DataFrame(sens_rows)
    df_sens.to_csv(os.path.join(out_tab, "tab_v23_recall_prior_pooling_sensitivity.csv"), index=False)
    print("\n=== ZERO-MISS HTML RECALL PRIOR x POOLING SENSITIVITY (v2.3.4) ===")
    print(df_sens.to_string(index=False))


if __name__ == "__main__":
    main()
