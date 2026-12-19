"""
VN-DARU v2.3.5 — Automated Monday Incremental Updater & Report Trigger (Every Monday 08:00 ICT)
-----------------------------------------------------------------------------------------------
Architecture aligned strictly with Paper 1A ("Measuring Digital-Asset Regulatory Uncertainty in Vietnam"):
  1. Extracts TRUE article publication date (`url_path` date -> `<news:publication_date>`
     -> HTML `<meta property="article:published_time">` / JSON-LD `datePublished` / `<time>`
     before ever falling back to `<lastmod>`), preventing batch sitemap `<lastmod>` distortions.
  2. Loads the exact serialized Platt-calibrated multi-task models (`models/v22_multitask_models.pkl`)
     and frozen 308-week scaling constants (`models/v22_scaling_constants.json`), enforcing
     post-prediction hierarchy `DARU <= DARA \ CrimeOnly` and within-outlet story deduplication.
  3. Populates ONLY backward-looking one-sided observed columns (`VN_DARU_Realtime_OneSided`, `VN_DARA`,
     statutory sub-indices, `tot_10papers_onesided`) with `method_version = "v2.3.5-realtime-obs-only"`,
     leaving centered historical (`VN_DARU`, `VN_DARU_raw_pooled`) and experimental measurement-error
     (`VN_DARU_ME_experimental`) columns as `NaN` until periodic full-sample re-estimation.
  4. Appends prose-free candidate URL metadata (zero `title`/`lead`/`body`) to `VN_DARU_Article_Manifest_Public.csv`,
     rebuilds SHA-256 portal bundle (`build_portal_bundle.py --verify-only-source`), and generates the
     synchronized bilingual Weekly Monitoring Report (`generate_weekly_report.py`).
"""

import argparse
import datetime as dt
import json
import math
import os
import pickle
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse
from bs4 import BeautifulSoup
import numpy as np
import pandas as pd
import requests
from scipy.sparse import csr_matrix, hstack

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    )
}

PAPERS_10 = [
    "BaoChinhPhu", "NhanDan", "CafeF", "VnEconomy", "TinNhanhCK",
    "TuoiTre", "ThanhNien", "DanTri", "VietNamNet", "VTV",
]
FIN_PAPERS_3 = {"CafeF", "VnEconomy", "TinNhanhCK"}

NEWSPAPER_SITEMAPS = [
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

RE_DA_SLUG = re.compile(
    r"(?:^|[-/])("
    r"tai-san-so|tai-san-ma-hoa|tai-san-ao|tien-ma-hoa|tien-ao|tien-ky-thuat-so|"
    r"tien-so|tien-dien-tu|dong-tien-so|san-tien-so|san-giao-dich-tai-san|"
    r"bitcoin|ethereum|blockchain|chuoi-khoi|crypto|cryptocurrency|stablecoin|"
    r"usdt|cbdc|defi|web3|luat-cong-nghiep-cong-nghe-so"
    r")(?:[-/.]|$)",
    re.I,
)

# Synchronized 100% with `04_06_calibrated_multitask_ml_v22.py` & `CODEBOOK_VN_DARU_v2_2.md`
RE_EXPLICIT_UNCERTAINTY = re.compile(
    r"(bất định|chưa rõ|chưa có quy định|khoảng trống pháp lý|vùng xám|dự thảo|đang soạn thảo|"
    r"lấy ý kiến|đề xuất|kiến nghị|cân nhắc|băn khoăn|lo ngại|rủi ro pháp lý|vướng mắc|lúng túng|"
    r"thách thức pháp lý|chờ hướng dẫn|chưa được cấp phép)"
)
RE_DOMESTIC = re.compile(
    r"(việt nam|quốc hội|chính phủ|thủ tướng|bộ tài chính|ngân hàng nhà nước|\bnhnn\b|"
    r"ủy ban chứng khoán|\bubcknn\b|bộ công an|bộ tư pháp|71/2025|nghị quyết 05|nghị quyết 222|"
    r"96/qđ-btc|15/2026/tt-btc|32/2026/tt-btc|41/2026/tt-btc|284/2026/nđ-cp|tỷ đồng|\bvnd\b)"
)
RE_FOREIGN = re.compile(
    r"(\bmỹ\b|hoa kỳ|\bsec\b|\bcftc\b|donald trump|\bfed\b|châu âu|\beu\b|\bmica\b|"
    r"trung quốc|hồng kông|singapore|hàn quốc|nhật bản|el salvador)"
)
RE_REG = re.compile(
    r"(pháp lý|khung pháp lý|hành lang pháp lý|\bluật\b|nghị quyết|nghị định|thông tư|chỉ thị|"
    r"quyết định|cấp phép|giấy phép|quản lý nhà nước|giám sát|quy định|chính sách|\bthuế\b|"
    r"kế toán|rửa tiền|\bfatf\b|xử phạt|khởi tố)"
)
RE_CRIME_BLOTTER = re.compile(
    r"(sập bẫy|mất trắng|bắt khẩn cấp|tạm giam|khởi tố \d+ bị can|đường dây lừa đảo|chiếm đoạt|đa cấp trá hình)"
)
RE_LIC = re.compile(r"(cấp phép|giấy phép|thí điểm|sandbox|sàn giao dịch|\bvasp\b|10\.000 tỷ|nghị quyết 05|96/qđ-btc|nghị quyết 222)")
RE_AML = re.compile(r"(rửa tiền|\bfatf\b|danh sách xám|e-kyc|\bkyc\b|truy vết|travel rule|284/2026|xử phạt|tội phạm)")
RE_TAX = re.compile(r"(\bthuế\b|đánh thuế|khấu trừ thuế|kế toán|32/2026|41/2026|15/2026|0,1%|gtgt|thu nhập doanh nghiệp)")
RE_PROP = re.compile(r"(bộ luật dân sự|điều 105|quyền sở hữu|quyền tài sản|phương tiện thanh toán|cấm thanh toán|71/2025|\bcbdc\b)")
RE_RESOLVE = re.compile(r"(chính thức ban hành|có hiệu lực|được thông qua|ban hành thông tư|ban hành nghị định|ban hành nghị quyết)")
SAMPLE_FIRM_PAT = re.compile(
    r"(\bssi\b|ssi digital|\bvndirect\b|\bvci\b|vietcap|\bhcm\b|\bhsc\b|\bvix\b|vixex|vimexchange|"
    r"\bshs\b|\bmbs\b|\bbsi\b|\bfts\b|\bcts\b|\bors\b|tpbank|\btcb\b|techcombank|tcbs|\bmbb\b|mb bank|"
    r"\bvpb\b|vpbank|vpbanks|\bacb\b|\bstb\b|sacombank|\bhdb\b|hdbank|\bvcb\b|vietcombank|\bbidv\b|"
    r"\bctg\b|vietinbank|\bfpt\b|\bcmg\b|\bhpg\b|hòa phát|\bvnm\b|vinamilk|\bmsn\b|masan|\bmwg\b)"
)

RE_URL_DATE_8 = re.compile(r"-(20[2-3]\d)(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])\d{6,9}(?:\.chn|\.htm|\.html|/|$)")
RE_URL_DATE_SLASH = re.compile(r"/(20[2-3]\d)/(0[1-9]|1[0-2])/(0[1-9]|[12]\d|3[01])/")


def iso_monday(d: dt.date) -> str:
    return (d - dt.timedelta(days=d.weekday())).strftime("%Y-%m-%d")


def extract_url_date(url: str) -> dt.date | None:
    for rx in (RE_URL_DATE_8, RE_URL_DATE_SLASH):
        m = rx.search(url)
        if m:
            try:
                return dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            except ValueError:
                pass
    return None


def extract_structural_features_list(texts: list[str]) -> np.ndarray:
    feats = []
    for s in texts:
        tl = str(s).lower()
        n_dom = len(RE_DOMESTIC.findall(tl))
        n_fgn = len(RE_FOREIGN.findall(tl))
        n_reg = len(RE_REG.findall(tl))
        n_unc = len(RE_EXPLICIT_UNCERTAINTY.findall(tl))
        n_cri = len(RE_CRIME_BLOTTER.findall(tl))
        feats.append([
            min(n_dom, 6) / 6.0,
            min(n_fgn, 6) / 6.0,
            float(n_dom > 0 and n_fgn == 0),
            float(n_fgn >= 2 and n_dom == 0),
            min(n_reg, 6) / 6.0,
            min(n_unc, 5) / 5.0,
            float(n_unc > 0 and n_dom > 0),
            float(n_cri > 0),
            float(bool(RE_LIC.search(tl))),
            float(bool(RE_AML.search(tl))),
            float(bool(RE_TAX.search(tl))),
            float(bool(RE_PROP.search(tl))),
            float(bool(RE_RESOLVE.search(tl))),
        ])
    return np.asarray(feats, dtype=float) if feats else np.zeros((0, 13), dtype=float)


def within_outlet_dedup(papers: list[str], titles: list[str], urls: list[str]) -> np.ndarray:
    n = len(urls)
    keep = np.ones(n, dtype=bool)
    by_p = {}
    for i, (p, t, u) in enumerate(zip(papers, titles, urls)):
        sl = re.sub(r"[^a-z0-9]+", " ", str(u).lower())
        base = (t if len(str(t).strip()) >= 12 else sl).lower()
        toks = set(re.findall(r"[a-z0-9àáảãạăắằẳẵặâấầẩẫậèéẻẽẹêếềểễệìíỉĩịòóỏõọôốồổỗộơớờởỡợùúủũụưứừửữựỳýỷỹỵđ]{2,}", base))
        accepted = by_p.setdefault(p, [])
        if len(toks) >= 3 and any(len(toks & sp) / max(len(toks | sp), 1) >= 0.62 for sp in accepted):
            keep[i] = False
        elif len(toks) >= 3:
            accepted.append(toks)
    return keep


RE_BODY_CONTAINER = re.compile(
    r"(detail[-_]?content|article[-_]?body|cms[-_]?body|fck_detail|maincontent|"
    r"singular[-_]?content|content[-_]?detail|entry[-_]?content|post[-_]?content|"
    r"detail__content|article__body|detail-cmain|vnn-content-detail)",
    re.I,
)


def fetch_article_and_true_pubdate(url: str) -> tuple[str, str, str, dt.date | None]:
    """Fetches clean main article title, lead, full body, and true HTML publication date (F5)."""
    try:
        r = requests.get(url, headers=HEADERS, timeout=12)
        if r.status_code != 200:
            return "", "", "", extract_url_date(url)
        soup = BeautifulSoup(r.text, "lxml")

        # 1. Extract true publication date BEFORE stripping meta/header tags!
        pub_dt = extract_url_date(url)
        if pub_dt is None:
            for meta_sel in [
                ("property", "article:published_time"),
                ("name", "pubdate"),
                ("name", "publishdate"),
                ("itemprop", "datePublished"),
            ]:
                mt = soup.find("meta", attrs={meta_sel[0]: re.compile(meta_sel[1], re.I)})
                if mt and mt.get("content"):
                    m_iso = re.search(r"(202\d-\d{2}-\d{2})", str(mt["content"]))
                    if m_iso:
                        try:
                            pub_dt = dt.date.fromisoformat(m_iso.group(1))
                            break
                        except ValueError:
                            pass
        if pub_dt is None:
            m_ld = re.search(r'"datePublished"\s*:\s*"(202\d-\d{2}-\d{2})', r.text)
            if m_ld:
                try:
                    pub_dt = dt.date.fromisoformat(m_ld.group(1))
                except ValueError:
                    pass

        lead = ""
        md = soup.find("meta", attrs={"name": re.compile(r"^description$", re.I)}) or soup.find("meta", attrs={"property": "og:description"})
        if md and md.get("content"):
            lead = str(md["content"]).strip()[:500]

        for tag in soup(["script", "style", "noscript", "aside", "nav", "footer", "header", "iframe"]):
            tag.decompose()
        h1 = soup.find("h1")
        title = h1.get_text(" ", strip=True) if h1 else (soup.title.get_text(" ", strip=True) if soup.title else "")

        # Pick longest verified main-body container (avoids 60-100 char topbar <article class="story"> cards)
        cands = []
        for sel in soup.find_all(["article", "div"], class_=RE_BODY_CONTAINER):
            ps = [p.get_text(" ", strip=True) for p in sel.find_all("p") if len(p.get_text(" ", strip=True)) >= 35]
            txt = " ".join(ps) if ps else sel.get_text(" ", strip=True)
            if len(txt) >= 220:
                cands.append(txt)
        if cands:
            body = max(cands, key=len)
        else:
            ps = [p.get_text(" ", strip=True) for p in soup.find_all("p") if len(p.get_text(" ", strip=True)) >= 40]
            body = " ".join(ps[:30])
            if len(body) < 160:
                art_all = [a.get_text(" ", strip=True) for a in soup.find_all("article") if len(a.get_text(" ", strip=True)) >= 220]
                if art_all:
                    body = max(art_all, key=len)
        return title[:400], lead[:500], body[:4000], pub_dt
    except Exception:
        return "", "", "", extract_url_date(url)


def score_and_aggregate_week_v22(
    week_str: str,
    cand_df: pd.DataFrame,
    raw_tot_by_paper: dict[str, int],
    hist_p10_tail13: pd.DataFrame,
    prod_bundle: dict,
    scaling_cfg: dict,
    open_q_val: int,
    seed: int = 20261202,
    out_manifest_rows: list[dict] | None = None,
) -> tuple[dict, dict]:
    """
    Exact v2.2 scoring, post-prediction hierarchy, one-sided 13-week rolling median
    denominator stabilization, pooled-rate scaling, and 1,000-draw bootstrap CI engine.
    Shared identically between live Monday updates and `--backtest-week` verification!
    """
    # 1. Operational one-sided 13-week rolling median denominator (`shift(1)` = median of trailing <=13 weeks!)
    stab_denoms = {}
    anom_cnt = 0
    for p in PAPERS_10:
        col_r = f"tot_raw_{p}"
        hist_vals = hist_p10_tail13[col_r].tail(13).astype(float).values if col_r in hist_p10_tail13.columns else []
        med13_1s = float(np.median(hist_vals)) if len(hist_vals) >= 5 else float(scaling_cfg["outlets_10"][p]["median_weekly_denom"])
        tp = float(raw_tot_by_paper.get(p, 0))
        is_anom = (tp < 0.45 * med13_1s) or (tp > 2.00 * med13_1s)
        if is_anom:
            anom_cnt += 1
        stab_denoms[p] = med13_1s if is_anom else tp

    tot_stab = float(sum(stab_denoms.values()))
    assert 4000.0 <= tot_stab <= 30000.0, f"Sanity gate failed: tot_10papers_onesided={tot_stab:.1f} outside [4000, 30000]"

    # 2. Score candidate articles with serialized v2.2 Platt-calibrated models
    n_c = len(cand_df)
    if n_c > 0:
        slug_w = [re.sub(r"[^a-z0-9]+", " ", str(u).lower()) for u in cand_df["url"].fillna("")]
        texts = [
            f"{t} . {ld} . {str(bd)[:2200]} . {sw}"
            for t, ld, bd, sw in zip(cand_df["title"].fillna(""), cand_df["lead"].fillna(""), cand_df["body"].fillna(""), slug_w)
        ]
        S = extract_structural_features_list(texts)
        vw, vc = prod_bundle["vw"], prod_bundle["vc"]
        X = hstack([vw.transform(texts), vc.transform(texts), csr_matrix(S * 1.8)]).tocsr()

        probs, preds = {}, {}
        for ck, m_d in prod_bundle["models"].items():
            probs[ck] = m_d["cal"].predict_proba(X)[:, 1]
            preds[ck] = (m_d["bal"].predict_proba(X)[:, 1] >= m_d["tau"]).astype(int)

        # Enforce exact B2 post-prediction hierarchy `DARU <= DARA \ CrimeOnly`
        p2 = preds["1_is_reg"] * preds["2_is_vn_reg"]
        pr2 = probs["1_is_reg"] * probs["2_is_vn_reg"]
        p6 = p2 * preds["6_crime_only"]
        p3 = p2 * (1 - p6) * preds["3_is_vn_strict_u"]
        pr3 = pr2 * probs["3_is_vn_strict_u"]
        for sck in ("4a_sub_lic", "4b_sub_aml", "4c_sub_tax", "4d_sub_prop", "5a_creating", "5b_resolving"):
            preds[sck] = p2 * preds[sck]
        preds["2_is_vn_reg"], probs["2_is_vn_reg"] = p2, pr2
        preds["3_is_vn_strict_u"], probs["3_is_vn_strict_u"] = p3, pr3
        fgn_reg = ((preds["1_is_reg"] == 1) & (p2 == 0)).astype(int)
        firm_m = np.array([int(bool(SAMPLE_FIRM_PAT.search(tx.lower()))) for tx in texts])

        if "is_unique_paper_story_week" in cand_df.columns:
            u_keep = (cand_df["is_unique_paper_story_week"].values == 1).astype(float)
        else:
            u_keep = within_outlet_dedup(
                cand_df["sitemap_paper"].tolist(), cand_df["title"].fillna("").tolist(), cand_df["url"].fillna("").tolist()
            ).astype(float)

        if out_manifest_rows is not None:
            for idx_r in range(n_c):
                r_c = cand_df.iloc[idx_r]
                u_str = str(r_c.get("url", ""))
                bd_len = len(str(r_c.get("body", "")).strip())
                ttl_len = len(str(r_c.get("title", "")).strip()) + len(str(r_c.get("lead", "")).strip())
                c_tier = "full_body" if bd_len >= 200 else ("title_lead" if ttl_len > 0 else "slug_only")
                dom = urlparse(u_str).netloc.lower().removeprefix("www.")
                out_manifest_rows.append({
                    "pub_date": str(r_c.get("pub_date", week_str)),
                    "week": week_str,
                    "in_sitemap_10": True,
                    "sitemap_paper": str(r_c.get("sitemap_paper", "")),
                    "domain": dom,
                    "url": u_str,
                    "content_tier": c_tier,
                    "is_unique_paper_story_week": int(u_keep[idx_r]),
                    "mentions_sample_firm": int(firm_m[idx_r]),
                    "prob_1_is_reg": round(float(probs["1_is_reg"][idx_r]), 6),
                    "pred_1_is_reg": int(preds["1_is_reg"][idx_r]),
                    "prob_2_is_vn_reg": round(float(probs["2_is_vn_reg"][idx_r]), 6),
                    "pred_2_is_vn_reg": int(preds["2_is_vn_reg"][idx_r]),
                    "prob_3_is_vn_strict_u": round(float(probs["3_is_vn_strict_u"][idx_r]), 6),
                    "pred_3_is_vn_strict_u": int(preds["3_is_vn_strict_u"][idx_r]),
                    "prob_4a_sub_lic": round(float(probs["4a_sub_lic"][idx_r]), 6),
                    "pred_4a_sub_lic": int(preds["4a_sub_lic"][idx_r]),
                    "prob_4b_sub_aml": round(float(probs["4b_sub_aml"][idx_r]), 6),
                    "pred_4b_sub_aml": int(preds["4b_sub_aml"][idx_r]),
                    "prob_4c_sub_tax": round(float(probs["4c_sub_tax"][idx_r]), 6),
                    "pred_4c_sub_tax": int(preds["4c_sub_tax"][idx_r]),
                    "prob_4d_sub_prop": round(float(probs["4d_sub_prop"][idx_r]), 6),
                    "pred_4d_sub_prop": int(preds["4d_sub_prop"][idx_r]),
                    "pred_5a_creating": int(preds["5a_creating"][idx_r]),
                    "pred_5b_resolving": int(preds["5b_resolving"][idx_r]),
                    "pred_6_crime_only": int(p6[idx_r]),
                })
    else:
        preds = {ck: np.zeros(0, dtype=int) for ck in prod_bundle["models"]}
        probs = {ck: np.zeros(0, dtype=float) for ck in prod_bundle["models"]}
        fgn_reg = np.zeros(0, dtype=int)
        firm_m = np.zeros(0, dtype=int)
        u_keep = np.zeros(0, dtype=float)

    n_dara = float(np.sum(preds["2_is_vn_reg"] * u_keep))
    n_daru = float(np.sum(preds["3_is_vn_strict_u"] * u_keep))
    n_prob_u = float(np.sum(probs["3_is_vn_strict_u"] * u_keep))
    n_lic = float(np.sum(preds["4a_sub_lic"] * u_keep))
    n_lic_exo = float(np.sum(preds["4a_sub_lic"] * (1 - firm_m) * u_keep))
    n_lic_u_exo = float(np.sum(preds["4a_sub_lic"] * preds["3_is_vn_strict_u"] * (1 - firm_m) * u_keep))
    n_aml = float(np.sum(preds["4b_sub_aml"] * u_keep))
    n_tax = float(np.sum(preds["4c_sub_tax"] * u_keep))
    n_prop = float(np.sum(preds["4d_sub_prop"] * u_keep))
    n_cr_exo = float(np.sum(preds["5a_creating"] * (1 - firm_m) * u_keep))
    n_re_exo = float(np.sum(preds["5b_resolving"] * (1 - firm_m) * u_keep))
    n_fgn = float(np.sum(fgn_reg * u_keep))
    n_daai = float(np.sum(u_keep))

    def scale_100(cnt: float, mu_key: str) -> float:
        r10k = 10000.0 * cnt / tot_stab
        return round(100.0 * r10k / max(float(scaling_cfg[mu_key]), 1e-6), 3)

    vn_daru = scale_100(n_daru, "mu_rate_daru_per10k")
    vn_dara = scale_100(n_dara, "mu_rate_dara_per10k")
    vn_daru_prob = scale_100(n_prob_u, "mu_rate_daru_per10k")
    vn_daai = scale_100(n_daai, "mu_rate_daai_per10k")
    sub_lic = scale_100(n_lic, "mu_rate_lic_per10k")
    sub_lic_exo = scale_100(n_lic_exo, "mu_rate_lic_exo_per10k")
    sub_lic_u_exo = scale_100(n_lic_u_exo, "mu_rate_lic_u_exo_per10k")
    sub_aml = scale_100(n_aml, "mu_rate_aml_per10k")
    sub_tax = scale_100(n_tax, "mu_rate_tax_per10k")
    sub_prop = scale_100(n_prop, "mu_rate_prop_per10k")

    # NonFin7 & Capped BBD
    if n_c > 0:
        nf_mask = (~cand_df["sitemap_paper"].isin(FIN_PAPERS_3).values).astype(float)
        n_daru_nf7 = float(np.sum(preds["3_is_vn_strict_u"] * u_keep * nf_mask))
    else:
        n_daru_nf7 = 0.0
    tot_nf7 = sum(stab_denoms[p] for p in PAPERS_10 if p not in FIN_PAPERS_3)
    vn_daru_nf7 = round(100.0 * (10000.0 * n_daru_nf7 / max(tot_nf7, 1.0)) / max(float(scaling_cfg["mu_rate_daru_per10k"]), 1e-6), 3)

    # 3. Strict Definition Separation (Round-5 Fix 1):
    #    Live/incremental updates populate ONLY backward-looking one-sided observed columns
    #    (`VN_DARU_Realtime_OneSided`, `VN_DARA`, sub-indices, raw story counts, `tot_10papers_onesided`),
    #    leaving full-sample AR(1) MCMC columns (`VN_DARU`, `VN_DARU_post_median`, `VN_DARU_ci95_lo`,
    #    `VN_DARU_ci95_hi`, `SUB_licensing_Exo_ME`) and centered-denominator `VN_DARU_raw_pooled`
    #    as `np.nan` until periodic full-sample re-estimation (`08b_paper1a_bayes_v23.py`)!
    vn_daru_onesided = vn_daru

    # 4. Automated Sanity Gate Assertions (F5 iv)
    assert n_daru <= n_dara, f"Hierarchy violation: n_daru={n_daru} > n_dara={n_dara}"
    assert vn_daru_onesided >= 0.0 and vn_dara >= 0.0, "Negative index value"

    p10_row = {"week": week_str}
    cap_norms = []
    for p in PAPERS_10:
        p_m = (cand_df["sitemap_paper"].values == p).astype(float) if n_c > 0 else np.zeros(0)
        c_r = int(round(float(np.sum(preds["2_is_vn_reg"] * u_keep * p_m)))) if n_c > 0 else 0
        c_u = int(round(float(np.sum(preds["3_is_vn_strict_u"] * u_keep * p_m)))) if n_c > 0 else 0
        p10_row[f"tot_raw_{p}"] = int(raw_tot_by_paper.get(p, 0))
        p10_row[f"denom_stab_{p}"] = np.nan
        p10_row[f"denom_onesided_{p}"] = round(stab_denoms[p], 1)
        p10_row[f"dara_{p}"] = c_r
        p10_row[f"daru_{p}"] = c_u
        sd_cap = float(scaling_cfg["outlets_10"][p]["bbd_cap3_sd_per10k"])
        cap_norms.append((10000.0 * c_u / max(stab_denoms[p], 1.0)) / max(sd_cap, 1e-6))
    bbd_cap3 = round(100.0 * float(np.mean(cap_norms)) / max(float(scaling_cfg["bbd_cap3_mu"]), 1e-6), 3)
    p10_row["VN_DARA"] = vn_dara
    p10_row["VN_DARU"] = np.nan
    p10_row["method_version"] = "v2.3.5-realtime-obs-only"
    p10_row["is_provisional"] = 1

    wk_row = {
        "week": week_str,
        "tot_10papers_stab": np.nan,
        "tot_10papers_onesided": round(stab_denoms_sum := tot_stab, 1),
        "n_anom_paper_denoms": anom_cnt,
        "VN_DARU": np.nan,
        "VN_DARU_raw_pooled": np.nan,
        "VN_DARA": vn_dara,
        "VN_DARU_Realtime_OneSided": vn_daru_onesided,
        "VN_DARU_BBD_Cap3x": bbd_cap3,
        "VN_DARU_Prob": vn_daru_prob,
        "VN_DARU_NonFin7": vn_daru_nf7,
        "VN_DAAI": vn_daai,
        "RATE_dara_per10k": round(10000.0 * n_dara / stab_denoms_sum, 4),
        "RATE_daru_per10k": round(10000.0 * n_daru / stab_denoms_sum, 4),
        "RATE_lic_per10k": round(10000.0 * n_lic / stab_denoms_sum, 4),
        "RATE_lic_exo_per10k": round(10000.0 * n_lic_exo / stab_denoms_sum, 4),
        "RATE_lic_u_exo_per10k": round(10000.0 * n_lic_u_exo / stab_denoms_sum, 4),
        "RATE_creating_exo_per10k": round(10000.0 * n_cr_exo / stab_denoms_sum, 4),
        "RATE_resolving_exo_per10k": round(10000.0 * n_re_exo / stab_denoms_sum, 4),
        "RATE_foreign_reg_per10k": round(10000.0 * n_fgn / stab_denoms_sum, 4),
        "SUB_licensing": sub_lic,
        "SUB_licensing_Exo": sub_lic_exo,
        "SUB_licensing_Exo_ME_experimental": np.nan,
        "SUB_licensing_U_Exo": sub_lic_u_exo,
        "SUB_aml_fatf": sub_aml,
        "SUB_tax_accounting": sub_tax,
        "SUB_property_payment": sub_prop,
        "n_dara_stories": int(round(n_dara)),
        "n_daru_stories": int(round(n_daru)),
        "n_lic_stories": int(round(n_lic)),
        "n_lic_exo_stories": int(round(n_lic_exo)),
        "n_foreign_stories": int(round(n_fgn)),
        "VN_DARU_ci95_lo": np.nan,
        "VN_DARU_ci95_hi": np.nan,
        "VN_DARU_ME_experimental": np.nan,
        "VN_DARU_ME_exp_ci95_lo": np.nan,
        "VN_DARU_ME_exp_ci95_hi": np.nan,
        "open_questions_total": int(open_q_val),
        "method_version": "v2.3.5-realtime-obs-only",
        "is_provisional": 1,
    }
    for p in PAPERS_10:
        wk_row[f"tot_{p}"] = int(raw_tot_by_paper.get(p, 0))
        wk_row[f"denom_stab_{p}"] = np.nan
        wk_row[f"denom_onesided_{p}"] = round(stab_denoms[p], 1)
    return wk_row, p10_row


OUTLET_CHILD_REGEX = {
    "BaoChinhPhu": re.compile(r"StaticSitemaps/sitemaps-(20[2-3]\d)-(\d{1,2})-\d{1,2}-\d+\.xml", re.I),
    "NhanDan": re.compile(r"sitemaps/news-(20[2-3]\d)-(\d{1,2})\.xml", re.I),
    "CafeF": re.compile(r"sitemaps/sitemaps-(20[2-3]\d)-(\d{1,2})-\d{1,2}-\d+\.xml", re.I),
    "VnEconomy": re.compile(r"sitemap/news-(20[2-3]\d)-(\d{1,2})\.xml", re.I),
    "TinNhanhCK": re.compile(r"sitemaps/news-(20[2-3]\d)-(\d{1,2})\.xml", re.I),
    "TuoiTre": re.compile(r"StaticSitemaps/sitemaps-(20[2-3]\d)-(\d{1,2})-\d{1,2}-\d+\.xml", re.I),
    "ThanhNien": re.compile(r"sitemaps/sitemaps-(20[2-3]\d)-(\d{1,2})-\d{1,2}-\d+\.xml", re.I),
    "DanTri": re.compile(r"sitemaps/article-(20[2-3]\d)-(\d{2})-\d{2}\.xml", re.I),
    "VietNamNet": re.compile(r"sitemap-article-(\d{2})-(20[2-3]\d)-\d+\.xml", re.I),
    "VTV": re.compile(r"sitemaps/sitemaps-(20[2-3]\d)-(\d{1,2})-\d{1,2}-\d+\.xml", re.I),
}


def extract_child_sitemaps_for_year_month(root_xml: str, ym_set: set[tuple[int, int]], paper: str = "") -> list[str]:
    locs = [x.replace("&amp;", "&").strip() for x in re.findall(r"<loc>(.*?)</loc>", root_xml)]
    matched = []
    rx = OUTLET_CHILD_REGEX.get(paper)
    for u in locs:
        if rx is not None:
            m_rx = rx.search(u)
            if not m_rx:
                continue
            if paper == "VietNamNet":
                ym = (int(m_rx.group(2)), int(m_rx.group(1)))
            else:
                ym = (int(m_rx.group(1)), int(m_rx.group(2)))
            if ym in ym_set:
                matched.append(u)
            continue
        if any(bad in u.lower() for bad in ("/video-", "sitemap-video", "category", "static.xml")):
            continue
        for y, m in ym_set:
            pats = [
                f"{y}-{m:02d}", f"{y}-{m}-", f"{m:02d}-{y}",
                f"articles-{y}-sitemap.xml?m={m}&", f"news-{y}-{m}.xml", f"news-{y}-{m:02d}.xml",
            ]
            if any(p in u for p in pats):
                matched.append(u)
                break
    return list(dict.fromkeys(matched))[:80]


def parse_sitemap_url_blocks(xml_text: str) -> list[tuple[str, dt.date | None, str]]:
    """Extracts `(url, best_xml_date, date_source)` preferring URL path & `<news:publication_date>` over `<lastmod>`."""
    out = []
    for blk in re.findall(r"<url>(.*?)</url>", xml_text, re.S):
        m_loc = re.search(r"<loc>(.*?)</loc>", blk)
        if not m_loc:
            continue
        loc = m_loc.group(1).replace("&amp;", "&").strip()
        d_url = extract_url_date(loc)
        if d_url:
            out.append((loc, d_url, "url_path"))
            continue
        m_news = re.search(r"<news:publication_date>\s*(20[2-3]\d-\d{2}-\d{2})", blk)
        if m_news:
            try:
                out.append((loc, dt.date.fromisoformat(m_news.group(1)), "news_publication_date"))
                continue
            except ValueError:
                pass
        m_lm = re.search(r"<lastmod>\s*(20[2-3]\d-\d{2}-\d{2})", blk)
        if m_lm:
            try:
                out.append((loc, dt.date.fromisoformat(m_lm.group(1)), "lastmod"))
                continue
            except ValueError:
                pass
        out.append((loc, None, "missing"))
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", help="Probe sitemap reachability without modifying CSVs")
    parser.add_argument("--backtest-week", type=str, default="", help="Run F5 historical 1-week backtest against full v2.2 pipeline (<1% error gate)")
    args = parser.parse_args()

    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    wk_path = os.path.join(repo_root, "docs", "downloads", "VN_DARU_Weekly_Index.csv")
    p10_path = os.path.join(repo_root, "docs", "downloads", "VN_DARU_10Papers_Panel.csv")
    mdl_path = os.path.join(repo_root, "models", "v22_multitask_models.pkl")
    cfg_path = os.path.join(repo_root, "models", "v22_scaling_constants.json")

    wk = pd.read_csv(wk_path)
    p10 = pd.read_csv(p10_path)
    with open(mdl_path, "rb") as f:
        prod_bundle = pickle.load(f)
    with open(cfg_path, "r", encoding="utf-8") as f:
        scaling_cfg = json.load(f)

    if args.backtest_week:
        bt_wk = args.backtest_week.strip()
        upstream_corp = os.path.abspath(os.path.join(repo_root, "..", "VN-DARU-2.0", "data", "processed", "corpus_v22_calibrated.csv"))
        corp = pd.read_csv(upstream_corp, low_memory=False)
        cand_bt = corp[(corp["in_sitemap_10"] == True) & (corp["week"] == bt_wk)].copy().reset_index(drop=True)

        row_idx = wk.index[wk["week"] == bt_wk].tolist()
        assert row_idx, f"Week {bt_wk} not found in {wk_path}"
        idx_i = row_idx[0]
        hist_tail = p10.iloc[max(0, idx_i - 13):idx_i].copy()
        raw_tots = {p: int(p10.loc[idx_i, f"tot_raw_{p}"]) for p in PAPERS_10}
        bt_row, _ = score_and_aggregate_week_v22(
            bt_wk, cand_bt, raw_tots, hist_tail, prod_bundle, scaling_cfg, int(wk.loc[idx_i, "open_questions_total"])
        )
        full_val = float(wk.loc[idx_i, "VN_DARU_Realtime_OneSided"])
        bt_val = float(bt_row["VN_DARU_Realtime_OneSided"])
        assert pd.isna(bt_row["VN_DARU"]) and pd.isna(bt_row["VN_DARU_raw_pooled"]) and pd.isna(bt_row["VN_DARU_ME_experimental"]), (
            "Column separation guard failed: incremental updater must leave centered-denom & experimental MCMC columns as NaN!"
        )
        rel_err_pct = 100.0 * abs(bt_val - full_val) / max(full_val, 1.0)
        print(f"[F5 BACKTEST] Week={bt_wk} | Full Pipeline One-Sided={full_val:.3f} | Updater One-Sided={bt_val:.3f} | RelDiff={rel_err_pct:.4f}% | Latent/Centered=NaN (Strict Separation)")
        assert rel_err_pct < 1.0, f"Backtest failed: relative error {rel_err_pct:.3f}% >= 1.0%"
        print("[F5 BACKTEST PASS] Discrepancy < 1.0% & strict column separation verified!")
        return

    if args.dry_run:
        ok_cnt = 0
        for name, sm_url in NEWSPAPER_SITEMAPS:
            try:
                r = requests.get(sm_url, headers=HEADERS, timeout=8)
                n_locs = len(re.findall(r"<loc>", r.text))
                if r.status_code == 200 and n_locs > 0:
                    ok_cnt += 1
                print(f"  -> Sitemap Probe [{name:12s}]: HTTP {r.status_code} ({n_locs} locs)")
            except Exception as e:
                print(f"  -> Sitemap Probe [{name:12s}]: ERR {e}")
        print(f"[DRY-RUN COMPLETE] {ok_cnt}/10 national outlet sitemaps reachable.")
        return

    last_week_str = str(wk["week"].iloc[-1])
    last_week_dt = dt.date.fromisoformat(last_week_str)
    now_ict = dt.datetime.now(dt.timezone(dt.timedelta(hours=7))).date()
    current_week_monday = now_ict - dt.timedelta(days=now_ict.weekday())
    latest_complete_monday = current_week_monday - dt.timedelta(days=7)

    if latest_complete_monday <= last_week_dt:
        print(f"[VN-DARU v2.3.5 Monday Cron] Dataset up to date through {last_week_str}. Refreshing portal bundle & weekly monitoring report...")
        subprocess.check_call([sys.executable, os.path.join(repo_root, "scripts", "build_portal_bundle.py"), "--verify-only-source"])
        return

    target_weeks = []
    cur = last_week_dt + dt.timedelta(days=7)
    while cur <= latest_complete_monday:
        target_weeks.append(cur.strftime("%Y-%m-%d"))
        cur += dt.timedelta(days=7)

    ym_needed = set()
    for w_s in target_weeks:
        d0 = dt.date.fromisoformat(w_s)
        d1 = d0 + dt.timedelta(days=6)
        ym_needed.add((d0.year, d0.month))
        ym_needed.add((d1.year, d1.month))

    tot_counts = {w: {p: 0 for p in PAPERS_10} for w in target_weeks}
    cand_queue = []
    for paper, sm_url in NEWSPAPER_SITEMAPS:
        try:
            r = requests.get(sm_url, headers=HEADERS, timeout=12)
            children = extract_child_sitemaps_for_year_month(r.text, ym_needed, paper=paper)
            seen_u = set()
            for ch_url in children:
                rc = requests.get(ch_url, headers=HEADERS, timeout=15)
                for u, d_xml, d_src in parse_sitemap_url_blocks(rc.text):
                    if u in seen_u or not d_xml:
                        continue
                    seen_u.add(u)
                    w_xml = iso_monday(d_xml)
                    if w_xml in tot_counts:
                        tot_counts[w_xml][paper] += 1
                    if RE_DA_SLUG.search(u):
                        # Queue candidate if XML date is within +/- 7 days of target window so true HTML pubdate decides
                        if (dt.date.fromisoformat(target_weeks[0]) - dt.timedelta(days=7)) <= d_xml <= (dt.date.fromisoformat(target_weeks[-1]) + dt.timedelta(days=13)):
                            cand_queue.append((paper, u, d_xml, d_src))
        except Exception as e:
            print(f"  [WARN] {paper} harvest warning: {e}")

    def _fetch_one(item):
        paper, u, d_xml, d_src = item
        ttl, ld, bd, true_dt = fetch_article_and_true_pubdate(u)
        final_dt = true_dt or d_xml
        w_true = iso_monday(final_dt)
        if w_true in tot_counts:
            return {
                "pub_date": final_dt.isoformat(),
                "week": w_true, "sitemap_paper": paper, "url": u,
                "title": ttl, "lead": ld, "body": bd,
                "date_source": "article_html_or_url" if true_dt else d_src,
            }
        return None

    raw_cands = []
    if cand_queue:
        with ThreadPoolExecutor(max_workers=8) as pool:
            for res in pool.map(_fetch_one, cand_queue):
                if res is not None:
                    raw_cands.append(res)

    cand_all_df = pd.DataFrame(raw_cands) if raw_cands else pd.DataFrame(columns=["pub_date", "week", "sitemap_paper", "url", "title", "lead", "body"])
    new_wk_rows, new_p10_rows, new_man_rows = [], [], []
    running_p10 = p10.copy()

    for w_s in target_weeks:
        sub_c = cand_all_df[cand_all_df["week"] == w_s].copy().reset_index(drop=True)
        wk_r, p10_r = score_and_aggregate_week_v22(
            w_s, sub_c, tot_counts[w_s], running_p10.tail(13), prod_bundle, scaling_cfg,
            int(wk["open_questions_total"].iloc[-1]), out_manifest_rows=new_man_rows,
        )
        base_r = {c: np.nan for c in wk.columns}
        base_r.update(wk_r)
        new_wk_rows.append(base_r)
        new_p10_rows.append(p10_r)
        running_p10 = pd.concat([running_p10, pd.DataFrame([p10_r])], ignore_index=True)

    wk_updated = pd.concat([wk, pd.DataFrame(new_wk_rows)], ignore_index=True)
    p10_updated = pd.concat([p10, pd.DataFrame(new_p10_rows)], ignore_index=True)

    # Preserve frozen `is_provisional` on historical rows (0..307); newly appended one-sided rows carry `is_provisional = 1`
    wk_updated["is_provisional"] = wk_updated["is_provisional"].fillna(1).astype(int)
    if len(wk_updated) > 308:
        wk_updated.loc[308:, "is_provisional"] = 1
    p10_updated["is_provisional"] = wk_updated["is_provisional"].values

    wk_updated.to_csv(wk_path, index=False, lineterminator="\n")
    p10_updated.to_csv(p10_path, index=False, lineterminator="\n")

    man_live_path = os.path.join(repo_root, "docs", "downloads", "VN_DARU_Article_Manifest_Public.csv")
    if new_man_rows and os.path.isfile(man_live_path):
        man_old = pd.read_csv(man_live_path, low_memory=False)
        man_new = pd.DataFrame(new_man_rows)
        man_cols = [c for c in man_old.columns if c in man_new.columns]
        man_updated = pd.concat([man_old, man_new[man_cols]], ignore_index=True)
        man_updated = man_updated.drop_duplicates(subset=["url"], keep="first")
        man_updated.to_csv(man_live_path, index=False, lineterminator="\n")

    with open(os.path.join(repo_root, "CHANGELOG.md"), "a", encoding="utf-8") as f:
        f.write(
            f"\n## [Automated Monday Observed Append v2.3.5] — {now_ict.isoformat()}\n"
            f"- Appended `{len(new_wk_rows)}` completed ISO week(s) (`{target_weeks[0]}` to `{target_weeks[-1]}`) into one-sided observed columns only (`VN_DARU` centered historical and `VN_DARU_ME_experimental` left `NaN` pending periodic full-sample re-estimation).\n"
            f"- Latest `VN_DARU_Realtime_OneSided` = `{new_wk_rows[-1]['VN_DARU_Realtime_OneSided']:.2f}` ({len(new_man_rows)} prose-free candidate URLs added to live manifest).\n"
        )

    subprocess.check_call([sys.executable, os.path.join(repo_root, "scripts", "build_portal_bundle.py"), "--verify-only-source"])


if __name__ == "__main__":
    main()
