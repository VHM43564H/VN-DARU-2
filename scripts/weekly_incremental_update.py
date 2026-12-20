"""
VN-DARU v2.3.5+ — Fail-Closed Automated Monday Incremental Crawler (Every Monday 08:00 ICT)
-------------------------------------------------------------------------------------------
P0.3 & P0.4 Data-Protection Guarantees:
  1. Stages all crawled XML/HTML counts and candidate scores in a temporary directory first.
     Never mutates `docs/downloads/` until ALL 10 national outlets and ALL cross-table
     invariants pass.
  2. Records prose-free per-outlet, per-week diagnostics (`docs/data/crawl_coverage_audit.json`
     and `$GITHUB_STEP_SUMMARY`): HTTP status, expected/fetched child sitemaps, ICT date
     coverage (across month/year boundaries), raw URLs, candidate URLs, deduplicated drops,
     article fetch errors, `full_body / title_lead / slug_only` tier shares, `lastmod != pub_date`
     counts, and denominator replacement flags/reasons. Zero newspaper prose is stored publicly.
  3. Bounded HTTP retries (`max_retries=3`), HTML-returned-instead-of-XML detection, empty or
     malformed XML detection, and strict separation between a broken/missing feed (`feed_error`
     or unexplained volume collapse -> aborts job & preserves last known good public data!)
     vs. a healthy active feed with 0 matching digital-asset articles (`ok_zero_candidates`).
  4. Enforces consecutive ISO Mondays, zero duplicate weeks, zero ongoing incomplete weeks,
     key-based `(week, outlet)` alignment across Manifest, 10-Papers Panel, and Weekly Index,
     `0 <= n_daru_stories <= n_dara_stories`, immutable preservation of the first 308 frozen
     `v2.3.5` rows, and blank (`NaN`) centered/experimental columns on live extension rows.
  5. Idempotent re-runs & late-arrival proposals: re-running a completed period never appends
     duplicates or overwrites approved data; `--check-late-arrivals` writes a pending diff
     JSON proposal for human review if late sitemap entries appear.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import pickle
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from bs4 import BeautifulSoup
import numpy as np
import pandas as pd
import requests
from scipy.sparse import csr_matrix, hstack

from content_guards import (
    LIVE_METHOD_VERSION,
    LIVE_METHOD_VERSION_SCOPED,
    SCOPE_GUARD_FROM_WEEK,
    is_foreign_only,
)
from vndaru_stats import (
    extract_validated_weekly_table,
    resolve_approved_legal_review,
    resolve_effective_ledger,
)

ICT_TZ = dt.timezone(dt.timedelta(hours=7))

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    )
}

PAPERS_10 = [
    "BaoChinhPhu",
    "NhanDan",
    "CafeF",
    "VnEconomy",
    "TinNhanhCK",
    "TuoiTre",
    "ThanhNien",
    "DanTri",
    "VietNamNet",
    "VTV",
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

RE_BODY_CONTAINER = re.compile(
    r"(detail[-_]?content|article[-_]?body|cms[-_]?body|fck_detail|maincontent|"
    r"singular[-_]?content|content[-_]?detail|entry[-_]?content|post[-_]?content|"
    r"detail__content|article__body|detail-cmain|vnn-content-detail)",
    re.I,
)


def iso_monday(d: dt.date) -> str:
    return (d - dt.timedelta(days=d.weekday())).strftime("%Y-%m-%d")


def parse_timestamp_to_ict_date(raw_ts: str) -> dt.date | None:
    """
    Converts an ISO-8601 date or timestamp string into a Vietnam ICT (`UTC+7`) calendar date,
    handling month/year boundaries accurately (e.g. `2026-12-31T20:30:00Z` -> `2027-01-01` ICT).
    """
    s = str(raw_ts or "").strip()
    if not s:
        return None
    m_full = re.match(r"^(20[2-3]\d-\d{2}-\d{2})[T\s](\d{2}:\d{2}(?::\d{2})?(?:\.\d+)?)(Z|[+-]\d{2}:?\d{2})?$", s)
    if m_full:
        dt_part, tm_part, tz_part = m_full.group(1), m_full.group(2), m_full.group(3)
        if len(tm_part) == 5:
            tm_part += ":00"
        if tz_part == "Z":
            tz_norm = "+00:00"
        elif tz_part and len(tz_part) == 5 and ":" not in tz_part:
            tz_norm = tz_part[:3] + ":" + tz_part[3:]
        elif tz_part:
            tz_norm = tz_part
        else:
            tz_norm = "+07:00"
        try:
            parsed = dt.datetime.fromisoformat(f"{dt_part}T{tm_part}{tz_norm}")
            return parsed.astimezone(ICT_TZ).date()
        except ValueError:
            pass
    m_date = re.search(r"(20[2-3]\d-\d{2}-\d{2})", s)
    if m_date:
        try:
            return dt.date.fromisoformat(m_date.group(1))
        except ValueError:
            return None
    return None


def extract_url_date(url: str) -> dt.date | None:
    for rx in (RE_URL_DATE_8, RE_URL_DATE_SLASH):
        m = rx.search(url)
        if m:
            try:
                return dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            except ValueError:
                pass
    return None


def validate_xml_payload(text: str, status_code: int) -> tuple[bool, str]:
    """
    Validates that an HTTP sitemap response is genuinely well-formed XML/RSS rather than
    an HTML error/CAPTCHA page, redirect stub, or empty payload.
    """
    if status_code != 200:
        return False, f"http_{status_code}"
    stripped = (text or "").lstrip()
    if not stripped:
        return False, "empty_body"
    head_low = stripped[:400].lower()
    if head_low.startswith("<!doctype html") or ("<html" in head_low and "<urlset" not in head_low and "<sitemapindex" not in head_low and "<rss" not in head_low):
        return False, "html_instead_of_xml"
    if not any(tag in stripped[:2500].lower() for tag in ("<sitemapindex", "<urlset", "<rss", "<loc>")):
        return False, "invalid_xml_structure"
    if "<loc>" not in stripped:
        return False, "empty_sitemap_zero_locs"
    return True, "ok"


def http_get_with_retry(
    url: str,
    timeout: int = 12,
    max_retries: int = 3,
    backoff_base: float = 1.0,
    session: Any = None,
) -> tuple[int, str, str | None]:
    """Bounded HTTP GET retry returning `(status_code, body_text, error_reason)`."""
    getter = session.get if session is not None else requests.get
    last_err = None
    for attempt in range(max_retries):
        try:
            resp = getter(url, headers=HEADERS, timeout=timeout)
            if resp.status_code in (429, 500, 502, 503, 504) and attempt < max_retries - 1:
                time.sleep(backoff_base * (2 ** attempt))
                continue
            return resp.status_code, resp.text, None
        except Exception as exc:
            last_err = f"{type(exc).__name__}: {exc}"
            if attempt < max_retries - 1:
                time.sleep(backoff_base * (2 ** attempt))
    return 0, "", last_err or "request_failed"


def extract_structural_features_list(texts: list[str]) -> np.ndarray:
    feats = []
    for s in texts:
        tl = str(s).lower()
        n_dom = len(RE_DOMESTIC.findall(tl))
        n_fgn = len(RE_FOREIGN.findall(tl))
        n_reg = len(RE_REG.findall(tl))
        n_unc = len(RE_EXPLICIT_UNCERTAINTY.findall(tl))
        n_cri = len(RE_CRIME_BLOTTER.findall(tl))
        feats.append(
            [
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
            ]
        )
    return np.asarray(feats, dtype=float) if feats else np.zeros((0, 13), dtype=float)


def within_outlet_dedup(papers: list[str], titles: list[str], urls: list[str]) -> np.ndarray:
    n = len(urls)
    keep = np.ones(n, dtype=bool)
    by_p: dict[str, list[set[str]]] = {}
    for i, (p, t, u) in enumerate(zip(papers, titles, urls)):
        sl = re.sub(r"[^a-z0-9]+", " ", str(u).lower())
        base = (t if len(str(t).strip()) >= 12 else sl).lower()
        toks = set(
            re.findall(
                r"[a-z0-9àáảãạăắằẳẵặâấầẩẫậèéẻẽẹêếềểễệìíỉĩịòóỏõọôốồổỗộơớờởỡợùúủũụưứừửữựỳýỷỹỵđ]{2,}",
                base,
            )
        )
        accepted = by_p.setdefault(p, [])
        if len(toks) >= 3 and any(len(toks & sp) / max(len(toks | sp), 1) >= 0.62 for sp in accepted):
            keep[i] = False
        elif len(toks) >= 3:
            accepted.append(toks)
    return keep


def fetch_article_and_true_pubdate(url: str, session: Any = None) -> tuple[str, str, str, dt.date | None, bool]:
    """
    Fetches article title, lead, main body, and true ICT publication date.
    Returns `(title, lead, body, pub_date_ict, fetch_ok)`. Prose is used strictly in memory
    for classification and is NEVER written to public files or logs!
    """
    st_code, html_text, err = http_get_with_retry(url, timeout=12, max_retries=2, backoff_base=0.6, session=session)
    if st_code != 200 or not html_text or err:
        return "", "", "", extract_url_date(url), False
    try:
        soup = BeautifulSoup(html_text, "lxml")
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
                    cand_dt = parse_timestamp_to_ict_date(str(mt["content"]))
                    if cand_dt:
                        pub_dt = cand_dt
                        break
        if pub_dt is None:
            m_ld = re.search(r'"datePublished"\s*:\s*"([^"]+)"', html_text)
            if m_ld:
                pub_dt = parse_timestamp_to_ict_date(m_ld.group(1))
        if pub_dt is None:
            tm_tag = soup.find("time", attrs={"datetime": True})
            if tm_tag:
                pub_dt = parse_timestamp_to_ict_date(str(tm_tag.get("datetime")))

        lead = ""
        md = soup.find("meta", attrs={"name": re.compile(r"^description$", re.I)}) or soup.find(
            "meta", attrs={"property": "og:description"}
        )
        if md and md.get("content"):
            lead = str(md["content"]).strip()[:500]

        for tag in soup(["script", "style", "noscript", "aside", "nav", "footer", "header", "iframe"]):
            tag.decompose()
        h1 = soup.find("h1")
        title = h1.get_text(" ", strip=True) if h1 else (soup.title.get_text(" ", strip=True) if soup.title else "")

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
        return title[:400], lead[:500], body[:4000], pub_dt, True
    except Exception:
        return "", "", "", extract_url_date(url), False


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
                f"{y}-{m:02d}",
                f"{y}-{m}-",
                f"{m:02d}-{y}",
                f"articles-{y}-sitemap.xml?m={m}&",
                f"news-{y}-{m}.xml",
                f"news-{y}-{m:02d}.xml",
            ]
            if any(p in u for p in pats):
                matched.append(u)
                break
    return list(dict.fromkeys(matched))[:80]


def parse_sitemap_url_blocks(xml_text: str) -> list[tuple[str, dt.date | None, str, dt.date | None]]:
    """
    Extracts `(url, best_pub_date_ict, date_source, lastmod_date_ict)` preferring URL path &
    `<news:publication_date>` over `<lastmod>`, and tracking `lastmod != pub_date`.
    """
    out = []
    for blk in re.findall(r"<url>(.*?)</url>", xml_text, re.S):
        m_loc = re.search(r"<loc>(.*?)</loc>", blk)
        if not m_loc:
            continue
        loc = m_loc.group(1).replace("&amp;", "&").strip()
        m_lm = re.search(r"<lastmod>\s*([^<\s]+)", blk)
        d_lm = parse_timestamp_to_ict_date(m_lm.group(1)) if m_lm else None

        d_url = extract_url_date(loc)
        if d_url:
            out.append((loc, d_url, "url_path", d_lm))
            continue
        m_news = re.search(r"<news:publication_date>\s*([^<\s]+)", blk)
        if m_news:
            d_news = parse_timestamp_to_ict_date(m_news.group(1))
            if d_news:
                out.append((loc, d_news, "news_publication_date", d_lm))
                continue
        if d_lm:
            out.append((loc, d_lm, "lastmod", d_lm))
            continue
        out.append((loc, None, "missing", None))
    return out


def calibrate_historical_denom_thresholds(p10_df: pd.DataFrame) -> dict[str, dict[str, float]]:
    """
    Tests technical denominator anomaly ratios against the 308-week historical panel
    before applying warning/blocking gates.
    """
    stats_out: dict[str, dict[str, float]] = {}
    base = p10_df.iloc[: min(308, len(p10_df))]
    for p in PAPERS_10:
        s = base[f"tot_raw_{p}"].astype(float)
        med_roll = s.rolling(13, min_periods=5).median().shift(1).bfill()
        ratios = (s / med_roll.clip(lower=1.0)).dropna()
        stats_out[p] = {
            "hist_median": round(float(s.median()), 1),
            "min_ratio_vs_13w_med": round(float(ratios.min()), 3),
            "p01_ratio": round(float(ratios.quantile(0.01)), 3),
            "p05_ratio": round(float(ratios.quantile(0.05)), 3),
            "p95_ratio": round(float(ratios.quantile(0.95)), 3),
            "p99_ratio": round(float(ratios.quantile(0.99)), 3),
        }
    return stats_out


def evaluate_outlet_week_health(
    outlet: str,
    raw_tot: int,
    med13_1s: float,
    root_ok: bool,
    root_reason: str,
    expected_children: int,
    ok_children: int,
) -> tuple[bool, str, bool, str]:
    """
    Distinguishes a broken/incomplete feed (`healthy=False` -> blocks commit!) from a healthy
    active feed (including genuine zero matching articles) and decides denominator stabilization.
    Returns `(is_healthy_to_publish, status_code, replace_denom_with_median, reason)`.
    """
    if not root_ok:
        return False, f"root_sitemap_error:{root_reason}", False, f"Root sitemap failed ({root_reason})"
    if expected_children == 0 or ok_children == 0:
        return False, "no_child_sitemaps_for_period", False, "Zero readable child sitemaps matched target month(s)"
    if ok_children < expected_children:
        return (
            False,
            f"partial_child_sitemaps:{ok_children}/{expected_children}",
            False,
            f"Only {ok_children}/{expected_children} child sitemaps succeeded; refusing partial count",
        )
    if raw_tot <= 0:
        return False, "zero_raw_sitemap_urls", False, "Zero total URLs recorded for completed week (feed outage or parser drift)"

    ratio = raw_tot / max(med13_1s, 1.0)
    # Severe unexplained collapse (< 20% of trailing 13-week median): fail closed rather than substituting median with 0 numerators!
    if ratio < 0.20:
        return (
            False,
            f"severe_volume_collapse:{raw_tot}_vs_med_{med13_1s:.0f}",
            False,
            f"Raw URL count {raw_tot} is <20% of 13-week median {med13_1s:.1f}; blocking auto-publish for inspection",
        )
    if ratio < 0.45 or ratio > 2.00:
        return (
            True,
            "ok_denom_stabilized",
            True,
            f"Raw URL count {raw_tot} ({ratio:.2f}x 13w median {med13_1s:.1f}) outside [0.45x, 2.00x]; stabilized to 13w median",
        )
    return True, "ok", False, "within_normal_band"


def score_and_aggregate_week_v22(
    week_str: str,
    cand_df: pd.DataFrame,
    raw_tot_by_paper: dict[str, int],
    hist_p10_tail13: pd.DataFrame,
    prod_bundle: dict,
    scaling_cfg: dict,
    open_q_val: int,
    denom_flags_override: dict[str, bool] | None = None,
    seed: int = 20261202,
    out_manifest_rows: list[dict] | None = None,
    out_scope_excluded: list[dict[str, str]] | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Exact v2.2 scoring, post-prediction hierarchy `DARU <= DARA \\ CrimeOnly`, and one-sided scaling."""
    stab_denoms: dict[str, float] = {}
    anom_cnt = 0
    for p in PAPERS_10:
        col_r = f"tot_raw_{p}"
        hist_vals = hist_p10_tail13[col_r].tail(13).astype(float).values if col_r in hist_p10_tail13.columns else []
        med13_1s = float(np.median(hist_vals)) if len(hist_vals) >= 5 else float(scaling_cfg["outlets_10"][p]["median_weekly_denom"])
        tp = float(raw_tot_by_paper.get(p, 0))
        if denom_flags_override is not None and p in denom_flags_override:
            is_anom = denom_flags_override[p]
        else:
            is_anom = (tp < 0.45 * med13_1s) or (tp > 2.00 * med13_1s)
        if is_anom:
            anom_cnt += 1
        stab_denoms[p] = med13_1s if is_anom else tp

    tot_stab = float(sum(stab_denoms.values()))
    if not (4000.0 <= tot_stab <= 30000.0):
        raise ValueError(f"Sanity gate failed on {week_str}: tot_10papers_onesided={tot_stab:.1f} outside [4000, 30000]")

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

        p2 = preds["1_is_reg"] * preds["2_is_vn_reg"]
        # Articles about another country's rules are out of scope by definition. They stay in the manifest with
        # their raw probabilities and count as foreign coverage. Applied to live weeks only.
        if week_str >= SCOPE_GUARD_FROM_WEEK:
            for i_s in np.flatnonzero(p2):
                r_s = cand_df.iloc[int(i_s)]
                ttl, led_s, bdy = (str(r_s.get(k) or "") for k in ("title", "lead", "body"))
                if (led_s.strip() or bdy.strip()) and is_foreign_only(str(r_s.get("url", "")), ttl, led_s, bdy):
                    p2[i_s] = 0
                    if out_scope_excluded is not None:
                        out_scope_excluded.append({"week": week_str, "url": str(r_s.get("url", ""))})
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
                out_manifest_rows.append(
                    {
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
                    }
                )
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

    stab_denoms_sum = round(tot_stab, 1)

    def scale_100(cnt: float, mu_key: str) -> float:
        # Use `stab_denoms_sum` so stored denominator and stored score satisfy `|score - 1e6*n/denom/mu| < 0.001`
        r10k = 10000.0 * cnt / stab_denoms_sum
        return round(100.0 * r10k / max(float(scaling_cfg[mu_key]), 1e-6), 3)

    vn_daru_onesided = scale_100(n_daru, "mu_rate_daru_per10k")
    vn_dara = scale_100(n_dara, "mu_rate_dara_per10k")
    vn_daru_prob = scale_100(n_prob_u, "mu_rate_daru_per10k")
    vn_daai = scale_100(n_daai, "mu_rate_daai_per10k")
    sub_lic = scale_100(n_lic, "mu_rate_lic_per10k")
    sub_lic_exo = scale_100(n_lic_exo, "mu_rate_lic_exo_per10k")
    sub_lic_u_exo = scale_100(n_lic_u_exo, "mu_rate_lic_u_exo_per10k")
    sub_aml = scale_100(n_aml, "mu_rate_aml_per10k")
    sub_tax = scale_100(n_tax, "mu_rate_tax_per10k")
    sub_prop = scale_100(n_prop, "mu_rate_prop_per10k")

    if n_c > 0:
        nf_mask = (~cand_df["sitemap_paper"].isin(FIN_PAPERS_3).values).astype(float)
        n_daru_nf7 = float(np.sum(preds["3_is_vn_strict_u"] * u_keep * nf_mask))
    else:
        n_daru_nf7 = 0.0
    tot_nf7 = sum(round(stab_denoms[p], 1) for p in PAPERS_10 if p not in FIN_PAPERS_3)
    vn_daru_nf7 = round(
        100.0 * (10000.0 * n_daru_nf7 / max(tot_nf7, 1.0)) / max(float(scaling_cfg["mu_rate_daru_per10k"]), 1e-6), 3
    )

    if not (0 <= int(round(n_daru)) <= int(round(n_dara))):
        raise ValueError(f"Count inequality violated on {week_str}: n_daru={n_daru} vs n_dara={n_dara}")
    if vn_daru_onesided < 0.0 or vn_dara < 0.0:
        raise ValueError("Negative index value")

    p10_row: dict[str, Any] = {"week": week_str}
    cap_norms = []
    for p in PAPERS_10:
        p_m = (cand_df["sitemap_paper"].values == p).astype(float) if n_c > 0 else np.zeros(0)
        c_r = int(round(float(np.sum(preds["2_is_vn_reg"] * u_keep * p_m)))) if n_c > 0 else 0
        c_u = int(round(float(np.sum(preds["3_is_vn_strict_u"] * u_keep * p_m)))) if n_c > 0 else 0
        if not (0 <= c_u <= c_r):
            raise ValueError(f"Outlet hierarchy violation on {week_str} {p}: daru={c_u} > dara={c_r}")
        p10_row[f"tot_raw_{p}"] = int(raw_tot_by_paper.get(p, 0))
        p10_row[f"denom_stab_{p}"] = np.nan
        p10_row[f"denom_onesided_{p}"] = round(stab_denoms[p], 1)
        p10_row[f"dara_{p}"] = c_r
        p10_row[f"daru_{p}"] = c_u
        sd_cap = float(scaling_cfg["outlets_10"][p]["bbd_cap3_sd_per10k"])
        cap_norms.append((10000.0 * c_u / max(round(stab_denoms[p], 1), 1.0)) / max(sd_cap, 1e-6))
    bbd_cap3 = round(100.0 * float(np.mean(cap_norms)) / max(float(scaling_cfg["bbd_cap3_mu"]), 1e-6), 3)
    p10_row["VN_DARA"] = vn_dara
    p10_row["VN_DARU"] = np.nan
    p10_row["method_version"] = LIVE_METHOD_VERSION_SCOPED if week_str >= SCOPE_GUARD_FROM_WEEK else LIVE_METHOD_VERSION
    p10_row["is_provisional"] = 1

    wk_row: dict[str, Any] = {
        "week": week_str,
        "tot_10papers_stab": np.nan,
        "tot_10papers_onesided": stab_denoms_sum,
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
        "method_version": LIVE_METHOD_VERSION_SCOPED if week_str >= SCOPE_GUARD_FROM_WEEK else LIVE_METHOD_VERSION,
        "is_provisional": 1,
    }
    for p in PAPERS_10:
        wk_row[f"tot_{p}"] = int(raw_tot_by_paper.get(p, 0))
        wk_row[f"denom_stab_{p}"] = np.nan
        wk_row[f"denom_onesided_{p}"] = round(stab_denoms[p], 1)
    return wk_row, p10_row


def verify_staged_three_way_consistency(
    wk_df: pd.DataFrame,
    p10_df: pd.DataFrame,
    man_df: pd.DataFrame,
    frozen_csv_path: Path,
    mu_per10k: float,
) -> None:
    """
    Reconciles staged Weekly Index, 10-Papers Panel, Public Article Manifest, and frozen v2.3.5
    baseline BEFORE copying any staged file over `docs/downloads/`.
    """
    # 1. Frozen 308-week baseline immutability
    frozen_sha = hashlib.sha256(frozen_csv_path.read_bytes()).hexdigest()
    if frozen_sha != "965a992bd63db0b654f8cb98d93dfcaad504c33908e7586a8f10561e7bb6bafd":
        raise ValueError("Frozen VN_DARU_v23_Weekly_308wks.csv SHA-256 changed!")
    frz_df = pd.read_csv(frozen_csv_path)
    if len(wk_df) < 308 or len(p10_df) != len(wk_df):
        raise ValueError(f"Row count mismatch: wk={len(wk_df)}, p10={len(p10_df)}")
    for col_f in ("week", "VN_DARU", "VN_DARA", "n_daru_stories", "n_dara_stories", "is_provisional"):
        for idx_f in range(308):
            a_v, b_v = frz_df.loc[idx_f, col_f], wk_df.loc[idx_f, col_f]
            if col_f == "week":
                if str(a_v) != str(b_v):
                    raise ValueError(f"Frozen baseline week changed at row {idx_f + 1}")
            elif abs(float(a_v) - float(b_v)) > 1e-9:
                raise ValueError(f"Frozen baseline {col_f} changed at row {idx_f + 1}: {a_v} != {b_v}")

    # 2. Validate weekly continuity, column separation & scaling
    extract_validated_weekly_table(wk_df, mu_per10k=mu_per10k, n_frozen=308)

    # 3. Key-based `(week, outlet)` join across Weekly Index, 10-Papers Panel, and Manifest
    if list(wk_df["week"].astype(str)) != list(p10_df["week"].astype(str)):
        raise ValueError("Weekly Index and 10-Papers Panel 'week' keys do not align")

    in_sm = man_df["in_sitemap_10"].astype(str).str.lower().isin(["true", "1"])
    uniq_m = man_df["is_unique_paper_story_week"].astype(float) == 1.0
    sub_m = man_df[in_sm & uniq_m]

    dara_grp = sub_m.groupby(["week", "sitemap_paper"])["pred_2_is_vn_reg"].sum().to_dict()
    daru_grp = sub_m.groupby(["week", "sitemap_paper"])["pred_3_is_vn_strict_u"].sum().to_dict()

    p10_idx = p10_df.set_index("week")
    for idx_w, r_w in wk_df.iterrows():
        t = str(r_w["week"])
        r_p = p10_idx.loc[t]
        sum_a, sum_u = 0, 0
        for p in PAPERS_10:
            pa = int(round(float(r_p[f"dara_{p}"])))
            pu = int(round(float(r_p[f"daru_{p}"])))
            ma = int(round(float(dara_grp.get((t, p), 0))))
            mu_c = int(round(float(daru_grp.get((t, p), 0))))
            if pa != ma or pu != mu_c:
                raise ValueError(f"Manifest vs Panel mismatch on ({t}, {p}): manifest=({ma},{mu_c}) != panel=({pa},{pu})")
            if not (0 <= pu <= pa):
                raise ValueError(f"Count inequality violated on ({t}, {p}): daru={pu} > dara={pa}")
            if idx_w >= 308 and int(round(float(r_p[f"tot_raw_{p}"]))) <= 0:
                raise ValueError(f"Non-positive raw sitemap count on live week ({t}, {p})")
            sum_a += pa
            sum_u += pu
        wa = int(round(float(r_w["n_dara_stories"])))
        wu = int(round(float(r_w["n_daru_stories"])))
        if sum_a != wa or sum_u != wu or not (0 <= wu <= wa):
            raise ValueError(f"Panel sum vs Weekly mismatch on {t}: sum=({sum_a},{sum_u}) != weekly=({wa},{wu})")


def append_github_step_summary(md_text: str) -> None:
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as f_s:
            f_s.write(md_text + "\n")


def resolve_confirmed_open_questions_count(repo_root: str, week_end_iso: str) -> tuple[int, str]:
    """
    Inherits `open_questions_total` strictly from the latest confirmed legal review snapshot
    at or before `week_end_iso`, returning `(open_count, confirmed_review_date)`.
    Raises ValueError if no confirmed review snapshot exists.
    """
    rev = resolve_approved_legal_review(repo_root, as_of_date=week_end_iso)
    if not rev["verified"] or not rev["csv_path"] or not rev["reviewed_date"]:
        raise ValueError(
            f"Cannot finalize weekly update for period ending {week_end_iso}: no confirmed legal review snapshot available"
        )
    week_start = (dt.date.fromisoformat(week_end_iso) - dt.timedelta(days=6)).isoformat()
    led, _, _ = resolve_effective_ledger(repo_root, rev, week_start, week_end_iso)
    return int(led["open_questions"]), str(rev["reviewed_date"])


def run_incremental_crawl(
    repo_root: str,
    now_ict_date: dt.date | None = None,
    session: Any = None,
    crawl_only: bool = False,
    check_late_arrivals_week: str = "",
) -> dict[str, Any]:
    """
    Executes fail-closed staged sitemap crawl for completed ISO weeks (never the ongoing week).
    """
    root = Path(repo_root)
    dl_dir = root / "docs" / "downloads"
    data_dir = root / "docs" / "data"
    wk_path = dl_dir / "VN_DARU_Weekly_Index.csv"
    p10_path = dl_dir / "VN_DARU_10Papers_Panel.csv"
    man_live_path = dl_dir / "VN_DARU_Article_Manifest_Public.csv"
    frozen_path = dl_dir / "VN_DARU_v23_Weekly_308wks.csv"
    mdl_path = root / "models" / "v22_multitask_models.pkl"
    cfg_path = root / "models" / "v22_scaling_constants.json"

    wk = pd.read_csv(wk_path)
    p10 = pd.read_csv(p10_path)
    with open(mdl_path, "rb") as f_m:
        prod_bundle = pickle.load(f_m)
    scaling_cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    mu_u = float(scaling_cfg["mu_rate_daru_per10k"])

    now_d = now_ict_date or dt.datetime.now(ICT_TZ).date()
    current_week_monday = now_d - dt.timedelta(days=now_d.weekday())
    latest_complete_monday = current_week_monday - dt.timedelta(days=7)

    last_week_str = str(wk["week"].iloc[-1])
    last_week_dt = dt.date.fromisoformat(last_week_str)

    # Optional late-arriving article check on an already-published provisional week (never mutates CSVs!)
    is_late_check = bool(check_late_arrivals_week)
    if is_late_check:
        lw_dt = dt.date.fromisoformat(check_late_arrivals_week)
        if lw_dt > last_week_dt or lw_dt < dt.date(2026, 11, 30):
            raise ValueError(f"--check-late-arrivals week {check_late_arrivals_week} must be an existing post-v2.3.5 week")
        target_weeks = [check_late_arrivals_week]
    else:
        if latest_complete_monday <= last_week_dt:
            msg = f"[VN-DARU Crawl] Already up to date through completed ISO week {last_week_str} (ongoing week {current_week_monday.isoformat()} excluded)."
            print(msg)
            if not crawl_only:
                subprocess.check_call([sys.executable, str(root / "scripts" / "build_portal_bundle.py")])
            return {"status": "up_to_date", "latest_week": last_week_str, "appended_weeks": []}

        target_weeks = []
        cur = last_week_dt + dt.timedelta(days=7)
        while cur <= latest_complete_monday:
            target_weeks.append(cur.strftime("%Y-%m-%d"))
            cur += dt.timedelta(days=7)

    ym_needed: set[tuple[int, int]] = set()
    for w_s in target_weeks:
        d0 = dt.date.fromisoformat(w_s)
        d1 = d0 + dt.timedelta(days=6)
        ym_needed.add((d0.year, d0.month))
        ym_needed.add((d1.year, d1.month))
        # Include adjacent month boundary +/- 2 days for ICT rollover sitemaps
        d_prev = d0 - dt.timedelta(days=2)
        d_next = d1 + dt.timedelta(days=2)
        ym_needed.add((d_prev.year, d_prev.month))
        ym_needed.add((d_next.year, d_next.month))

    with tempfile.TemporaryDirectory(prefix="vndaru_crawl_stage_") as tmp_stage_str:
        tmp_stage = Path(tmp_stage_str)
        tot_counts: dict[str, dict[str, int]] = {w: {p: 0 for p in PAPERS_10} for w in target_weeks}
        outlet_root_health: dict[str, dict[str, Any]] = {}
        outlet_week_dates: dict[tuple[str, str], list[str]] = defaultdict(list)
        lastmod_diff_counts: dict[tuple[str, str], int] = Counter()
        cand_queue: list[tuple[str, str, dt.date, str]] = []

        win_min_dt = dt.date.fromisoformat(target_weeks[0]) - dt.timedelta(days=7)
        win_max_dt = dt.date.fromisoformat(target_weeks[-1]) + dt.timedelta(days=13)

        for paper, sm_url in NEWSPAPER_SITEMAPS:
            st_code, xml_body, err = http_get_with_retry(sm_url, timeout=12, max_retries=3, session=session)
            root_ok, root_reason = validate_xml_payload(xml_body, st_code) if not err else (False, err)
            children = extract_child_sitemaps_for_year_month(xml_body, ym_needed, paper=paper) if root_ok else []
            ok_children = 0
            child_errors: list[str] = []
            seen_u: set[str] = set()

            for ch_url in children:
                cst, cbody, cerr = http_get_with_retry(ch_url, timeout=15, max_retries=3, session=session)
                cok, creason = validate_xml_payload(cbody, cst) if not cerr else (False, cerr)
                if not cok:
                    child_errors.append(f"{ch_url} -> {creason}")
                    continue
                ok_children += 1
                for u, d_xml, d_src, d_lm in parse_sitemap_url_blocks(cbody):
                    if u in seen_u or not d_xml:
                        continue
                    seen_u.add(u)
                    w_xml = iso_monday(d_xml)
                    if w_xml in tot_counts:
                        tot_counts[w_xml][paper] += 1
                        outlet_week_dates[(w_xml, paper)].append(d_xml.isoformat())
                        if d_lm and d_lm != d_xml:
                            lastmod_diff_counts[(w_xml, paper)] += 1
                    if RE_DA_SLUG.search(u) and (win_min_dt <= d_xml <= win_max_dt):
                        cand_queue.append((paper, u, d_xml, d_src))

            outlet_root_health[paper] = {
                "http_status": st_code,
                "root_ok": root_ok,
                "root_reason": root_reason,
                "expected_child_sitemaps": len(children),
                "fetched_child_sitemaps": ok_children,
                "child_sitemap_errors": child_errors[:10],
            }

        article_fetch_errors: dict[tuple[str, str], int] = Counter()

        def _fetch_one(item: tuple[str, str, dt.date, str]) -> dict[str, Any] | None:
            paper, u, d_xml, d_src = item
            ttl, ld, bd, true_dt, fetch_ok = fetch_article_and_true_pubdate(u, session=session)
            final_dt = true_dt or d_xml
            w_true = iso_monday(final_dt)
            if w_true in tot_counts:
                return {
                    "pub_date": final_dt.isoformat(),
                    "week": w_true,
                    "sitemap_paper": paper,
                    "url": u,
                    "title": ttl,
                    "lead": ld,
                    "body": bd,
                    "fetch_ok": fetch_ok,
                    "date_source": "article_html_or_url" if true_dt else d_src,
                }
            return None

        raw_cands: list[dict[str, Any]] = []
        if cand_queue:
            with ThreadPoolExecutor(max_workers=8) as pool:
                for res in pool.map(_fetch_one, cand_queue):
                    if res is not None:
                        if not res["fetch_ok"]:
                            article_fetch_errors[(res["week"], res["sitemap_paper"])] += 1
                        raw_cands.append(res)

        cand_all_df = (
            pd.DataFrame(raw_cands)
            if raw_cands
            else pd.DataFrame(columns=["pub_date", "week", "sitemap_paper", "url", "title", "lead", "body", "fetch_ok"])
        )

        # Evaluate 10-outlet feed health for EVERY target week BEFORE accepting any week!
        audit_weeks_report: list[dict[str, Any]] = []
        failed_sources: list[str] = []
        running_p10 = p10.copy()
        new_wk_rows: list[dict[str, Any]] = []
        new_p10_rows: list[dict[str, Any]] = []
        new_man_rows: list[dict[str, Any]] = []

        for w_s in target_weeks:
            w_end_s = (dt.date.fromisoformat(w_s) + dt.timedelta(days=6)).isoformat()
            sub_c = cand_all_df[cand_all_df["week"] == w_s].copy().reset_index(drop=True)
            denom_flags_w: dict[str, bool] = {}
            per_outlet_audit: list[dict[str, Any]] = []

            for p in PAPERS_10:
                col_r = f"tot_raw_{p}"
                hist_vals = running_p10[col_r].tail(13).astype(float).values
                med13_1s = float(np.median(hist_vals)) if len(hist_vals) >= 5 else float(scaling_cfg["outlets_10"][p]["median_weekly_denom"])
                rh = outlet_root_health[p]
                raw_tot_p = tot_counts[w_s][p]
                healthy, st_lbl, rep_flag, reason_s = evaluate_outlet_week_health(
                    outlet=p,
                    raw_tot=raw_tot_p,
                    med13_1s=med13_1s,
                    root_ok=rh["root_ok"],
                    root_reason=rh["root_reason"],
                    expected_children=rh["expected_child_sitemaps"],
                    ok_children=rh["fetched_child_sitemaps"],
                )
                denom_flags_w[p] = rep_flag
                if not healthy:
                    failed_sources.append(f"{w_s} / {p}: {st_lbl} ({reason_s})")

                p_cands = sub_c[sub_c["sitemap_paper"] == p]
                n_cand_p = len(p_cands)
                if n_cand_p > 0:
                    dedup_keep = within_outlet_dedup(
                        p_cands["sitemap_paper"].tolist(),
                        p_cands["title"].fillna("").tolist(),
                        p_cands["url"].fillna("").tolist(),
                    )
                    n_dup_drop = int(np.sum(~dedup_keep))
                    tiers = [
                        "full_body"
                        if len(str(b).strip()) >= 200
                        else ("title_lead" if (len(str(t).strip()) + len(str(l).strip())) > 0 else "slug_only")
                        for t, l, b in zip(p_cands["title"].fillna(""), p_cands["lead"].fillna(""), p_cands["body"].fillna(""))
                    ]
                    tc = Counter(tiers)
                else:
                    n_dup_drop = 0
                    tc = Counter()

                dts = outlet_week_dates.get((w_s, p), [])
                per_outlet_audit.append(
                    {
                        "outlet": p,
                        "http_status": rh["http_status"],
                        "expected_child_sitemaps": rh["expected_child_sitemaps"],
                        "fetched_child_sitemaps": rh["fetched_child_sitemaps"],
                        "min_date_ict": min(dts) if dts else None,
                        "max_date_ict": max(dts) if dts else None,
                        "raw_url_count": raw_tot_p,
                        "trailing_13w_median": round(med13_1s, 1),
                        "candidate_url_count": n_cand_p,
                        "duplicate_story_dropped": n_dup_drop,
                        "article_fetch_errors": int(article_fetch_errors.get((w_s, p), 0)),
                        "lastmod_ne_pubdate_count": int(lastmod_diff_counts.get((w_s, p), 0)),
                        "tier_counts": {
                            "full_body": tc.get("full_body", 0),
                            "title_lead": tc.get("title_lead", 0),
                            "slug_only": tc.get("slug_only", 0),
                        },
                        "tier_shares": {
                            k: round(tc.get(k, 0) / n_cand_p, 4) if n_cand_p > 0 else 0.0
                            for k in ("full_body", "title_lead", "slug_only")
                        },
                        "denom_replaced_by_median": rep_flag,
                        "denom_reason": reason_s,
                        "outlet_status": "ok_zero_candidates" if (healthy and n_cand_p == 0) else st_lbl,
                        "healthy": healthy,
                    }
                )

            audit_weeks_report.append({"week_start": w_s, "week_end": w_end_s, "outlets": per_outlet_audit})

            if failed_sources:
                continue

            open_q_cnt, confirmed_rev_dt = resolve_confirmed_open_questions_count(str(root), w_end_s)
            wk_man_rows: list[dict[str, Any]] = []
            wk_scope_excl: list[dict[str, str]] = []
            wk_r, p10_r = score_and_aggregate_week_v22(
                w_s,
                sub_c,
                tot_counts[w_s],
                running_p10.tail(13),
                prod_bundle,
                scaling_cfg,
                open_q_cnt,
                denom_flags_override=denom_flags_w,
                out_manifest_rows=wk_man_rows,
                out_scope_excluded=wk_scope_excl,
            )
            audit_weeks_report[-1]["scope_guard_excluded"] = wk_scope_excl
            audit_weeks_report[-1]["legal_review_inherited_date"] = confirmed_rev_dt
            audit_weeks_report[-1]["n_dara_stories"] = wk_r["n_dara_stories"]
            audit_weeks_report[-1]["n_daru_stories"] = wk_r["n_daru_stories"]
            audit_weeks_report[-1]["vn_daru_onesided"] = wk_r["VN_DARU_Realtime_OneSided"]

            base_r = {c: np.nan for c in wk.columns}
            base_r.update(wk_r)
            new_wk_rows.append(base_r)
            new_p10_rows.append(p10_r)
            new_man_rows.extend(wk_man_rows)
            running_p10 = pd.concat([running_p10, pd.DataFrame([p10_r])], ignore_index=True)

        crawl_audit_payload = {
            "crawled_at_ict": dt.datetime.now(ICT_TZ).strftime("%Y-%m-%d %H:%M:%S ICT"),
            "target_weeks": target_weeks,
            "all_sources_healthy": len(failed_sources) == 0,
            "failed_sources": failed_sources,
            "weeks": audit_weeks_report,
        }

        if failed_sources:
            fail_md = (
                "## ❌ VN-DARU Crawl Gate Blocked — Public Data Preserved Unchanged\n\n"
                "One or more national newspaper feeds failed health/completeness checks. "
                "Existing public files in `docs/` were **not** modified:\n\n"
                + "\n".join(f"- `{fs}`" for fs in failed_sources)
            )
            append_github_step_summary(fail_md)
            staging_err_p = tmp_stage / "failed_crawl_audit.json"
            staging_err_p.write_text(json.dumps(crawl_audit_payload, indent=2, ensure_ascii=False), encoding="utf-8")
            raise RuntimeError(f"Crawl blocked due to {len(failed_sources)} unhealthy outlet feed(s): {failed_sources}")

        # Late-arriving data check mode: write separate pending diff proposal instead of overwriting published rows!
        if is_late_check:
            old_row = wk[wk["week"] == check_late_arrivals_week].iloc[0]
            cand_row = new_wk_rows[0]
            diff_dara = int(cand_row["n_dara_stories"]) - int(old_row["n_dara_stories"])
            diff_daru = int(cand_row["n_daru_stories"]) - int(old_row["n_daru_stories"])
            rev_dir = root / "content" / "pending_data_revisions"
            rev_dir.mkdir(parents=True, exist_ok=True)
            prop_path = rev_dir / f"late_arrival_diff_{check_late_arrivals_week}.json"
            proposal = {
                "checked_at_ict": crawl_audit_payload["crawled_at_ict"],
                "week": check_late_arrivals_week,
                "status": "pending_author_review" if (diff_dara != 0 or diff_daru != 0) else "no_change",
                "published_n_dara": int(old_row["n_dara_stories"]),
                "recrawled_n_dara": int(cand_row["n_dara_stories"]),
                "diff_n_dara": diff_dara,
                "published_n_daru": int(old_row["n_daru_stories"]),
                "recrawled_n_daru": int(cand_row["n_daru_stories"]),
                "diff_n_daru": diff_daru,
                "published_score": float(old_row["VN_DARU_Realtime_OneSided"]),
                "recrawled_score": float(cand_row["VN_DARU_Realtime_OneSided"]),
            }
            prop_path.write_text(json.dumps(proposal, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
            return proposal

        # Stage merged CSVs in tmp_stage and run full 3-way reconciliation BEFORE touching docs/downloads/!
        existing_weeks_set = set(wk["week"].astype(str))
        overlap = [r["week"] for r in new_wk_rows if r["week"] in existing_weeks_set]
        if overlap:
            raise ValueError(f"Duplicate week append blocked: {overlap}")

        wk_updated = pd.concat([wk, pd.DataFrame(new_wk_rows)], ignore_index=True)
        p10_updated = pd.concat([p10, pd.DataFrame(new_p10_rows)], ignore_index=True)
        wk_updated["is_provisional"] = wk_updated["is_provisional"].fillna(1).astype(int)
        if len(wk_updated) > 308:
            wk_updated.loc[308:, "is_provisional"] = 1
        p10_updated["is_provisional"] = wk_updated["is_provisional"].values

        man_old = pd.read_csv(man_live_path, low_memory=False)
        if new_man_rows:
            man_new = pd.DataFrame(new_man_rows)
            man_cols = [c for c in man_old.columns if c in man_new.columns]
            # Deduplicate strictly against prior URLs while keeping within-batch rows aligned with scored week
            man_new_clean = man_new[~man_new["url"].astype(str).isin(set(man_old["url"].astype(str)))][man_cols]
            man_updated = pd.concat([man_old, man_new_clean], ignore_index=True)
        else:
            man_updated = man_old.copy()

        # Verify 100% three-way consistency on staged DataFrames before writing a single byte to docs/downloads/
        verify_staged_three_way_consistency(wk_updated, p10_updated, man_updated, frozen_path, mu_u)

        staged_wk = tmp_stage / "VN_DARU_Weekly_Index.csv"
        staged_p10 = tmp_stage / "VN_DARU_10Papers_Panel.csv"
        staged_man = tmp_stage / "VN_DARU_Article_Manifest_Public.csv"
        wk_updated.to_csv(staged_wk, index=False, lineterminator="\n")
        p10_updated.to_csv(staged_p10, index=False, lineterminator="\n")
        man_updated.to_csv(staged_man, index=False, lineterminator="\n")

        # Atomically promote verified staged CSVs into docs/downloads/
        shutil.copy2(staged_wk, wk_path)
        shutil.copy2(staged_p10, p10_path)
        shutil.copy2(staged_man, man_live_path)

        data_dir.mkdir(parents=True, exist_ok=True)
        (data_dir / "crawl_coverage_audit.json").write_text(
            json.dumps(crawl_audit_payload, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
            newline="\n",
        )

        with open(root / "CHANGELOG.md", "a", encoding="utf-8", newline="\n") as f_cl:
            f_cl.write(
                f"\n## [Automated Monday Observed Append v2.3.5] — {now_d.isoformat()}\n"
                f"- Appended `{len(new_wk_rows)}` completed ISO week(s) (`{target_weeks[0]}` to `{target_weeks[-1]}`) into one-sided observed columns only (`VN_DARU` centered historical and `VN_DARU_ME_experimental` left `NaN`).\n"
                f"- Latest `VN_DARU_Realtime_OneSided` = `{new_wk_rows[-1]['VN_DARU_Realtime_OneSided']:.2f}` ({len(new_man_rows)} prose-free candidate URLs added to live manifest).\n"
            )

        ok_md = (
            f"## ✅ VN-DARU Crawl Verified (`{target_weeks[0]}` → `{target_weeks[-1]}`)\n\n"
            f"- **10/10** national newspaper sitemaps healthy and cross-reconciled.\n"
            f"- Appended `{len(new_wk_rows)}` week(s); latest `VN_DARU_Realtime_OneSided = {new_wk_rows[-1]['VN_DARU_Realtime_OneSided']:.2f}` "
            f"(`n_daru = {new_wk_rows[-1]['n_daru_stories']}`, `n_dara = {new_wk_rows[-1]['n_dara_stories']}`).\n"
        )
        append_github_step_summary(ok_md)

    if not crawl_only:
        subprocess.check_call([sys.executable, str(root / "scripts" / "build_portal_bundle.py")])

    return {
        "status": "appended",
        "appended_weeks": target_weeks,
        "latest_week": target_weeks[-1],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Fail-closed VN-DARU Monday incremental crawler.")
    parser.add_argument("--dry-run", action="store_true", help="Probe 10-outlet XML sitemap reachability without modifying CSVs")
    parser.add_argument("--crawl-only", action="store_true", help="Run staged crawl & CSV update only (let workflow run build once)")
    parser.add_argument("--calibrate-thresholds", action="store_true", help="Print historical 308-week denominator ratio quantiles and exit")
    parser.add_argument("--check-late-arrivals", type=str, default="", help="Re-check a published post-v2.3.5 week and write a pending diff JSON")
    parser.add_argument("--backtest-week", type=str, default="", help="Historical 1-week backtest against an explicit corpus CSV")
    parser.add_argument("--upstream-corpus", type=str, default="", help="Explicit corpus CSV path for --backtest-week (never implicit parent access)")
    args = parser.parse_args()

    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    p10_path = os.path.join(repo_root, "docs", "downloads", "VN_DARU_10Papers_Panel.csv")

    if args.calibrate_thresholds:
        p10_df = pd.read_csv(p10_path)
        cal = calibrate_historical_denom_thresholds(p10_df)
        print(json.dumps(cal, indent=2, ensure_ascii=False))
        return

    if args.backtest_week:
        if not args.upstream_corpus or not os.path.isfile(args.upstream_corpus):
            raise SystemExit("--backtest-week requires an explicit --upstream-corpus <path> (parent-directory access is isolated).")
        wk = pd.read_csv(os.path.join(repo_root, "docs", "downloads", "VN_DARU_Weekly_Index.csv"))
        p10 = pd.read_csv(p10_path)
        prod_bundle = pickle.load(open(os.path.join(repo_root, "models", "v22_multitask_models.pkl"), "rb"))
        scaling_cfg = json.load(open(os.path.join(repo_root, "models", "v22_scaling_constants.json"), "r", encoding="utf-8"))
        bt_wk = args.backtest_week.strip()
        corp = pd.read_csv(args.upstream_corpus, low_memory=False)
        cand_bt = corp[(corp["in_sitemap_10"] == True) & (corp["week"] == bt_wk)].copy().reset_index(drop=True)
        idx_i = wk.index[wk["week"] == bt_wk].tolist()[0]
        hist_tail = p10.iloc[max(0, idx_i - 13) : idx_i].copy()
        raw_tots = {p: int(p10.loc[idx_i, f"tot_raw_{p}"]) for p in PAPERS_10}
        bt_row, _ = score_and_aggregate_week_v22(
            bt_wk, cand_bt, raw_tots, hist_tail, prod_bundle, scaling_cfg, int(wk.loc[idx_i, "open_questions_total"])
        )
        full_val = float(wk.loc[idx_i, "VN_DARU_Realtime_OneSided"])
        bt_val = float(bt_row["VN_DARU_Realtime_OneSided"])
        rel_err_pct = 100.0 * abs(bt_val - full_val) / max(full_val, 1.0)
        print(f"[BACKTEST] Week={bt_wk} | Stored={full_val:.3f} | Recomputed={bt_val:.3f} | RelDiff={rel_err_pct:.4f}%")
        if rel_err_pct >= 1.0:
            sys.exit(1)
        return

    if args.dry_run:
        ok_cnt = 0
        for name, sm_url in NEWSPAPER_SITEMAPS:
            st, txt, err = http_get_with_retry(sm_url, timeout=8, max_retries=2)
            xml_ok, reason = validate_xml_payload(txt, st) if not err else (False, err)
            n_locs = len(re.findall(r"<loc>", txt)) if xml_ok else 0
            if xml_ok and n_locs > 0:
                ok_cnt += 1
            print(f"  -> Sitemap Probe [{name:12s}]: HTTP {st} | status={reason} ({n_locs} locs)")
        print(f"[DRY-RUN COMPLETE] {ok_cnt}/10 national outlet sitemaps valid XML.")
        if ok_cnt != 10:
            sys.exit(1)
        return

    run_incremental_crawl(
        repo_root=repo_root,
        crawl_only=args.crawl_only,
        check_late_arrivals_week=args.check_late_arrivals.strip(),
    )


if __name__ == "__main__":
    main()
