"""
VN-DARU — Automated Weekly Incremental Updater (Runs Every Monday 08:00 ICT)
----------------------------------------------------------------------------
Executed automatically by `.github/workflows/weekly_update.yml` every Monday:
  1. Determines any completed ISO Monday-Sunday week(s) strictly newer than the last
     row in `docs/downloads/VN_DARU_Weekly_Index.csv` (never ingests an incomplete week).
  2. Polls current XML sitemaps across all 10 flagship Vietnamese national newspapers:
     BaoChinhPhu, NhanDan, CafeF, VnEconomy, TinNhanhCK, TuoiTre, ThanhNien, DanTri,
     VietNamNet, VTV.
  3. Records exact weekly publication denominators `tot_{Paper}`, extracts clean `<article>`
     full text for digital-asset URLs (stripping sidebar price widgets), classifies domestic
     regulatory uncertainty & 4 statutory sub-topics, and scales with the frozen 2021-2026
     Baker-Bloom-Davis constants in `models/bbd_scaling_and_lexicon.json`.
  4. Appends completed weeks, updates `CHANGELOG.md`, and invokes `build_portal_bundle.py`.
"""

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import sys
from bs4 import BeautifulSoup
import numpy as np
import pandas as pd
import requests

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    )
}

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
    r"(tai-san-so|tai-san-ma-hoa|tai-san-ao|tien-ma-hoa|tien-ao|tien-ky-thuat-so|"
    r"tien-so|dong-tien-so|bitcoin|ethereum|blockchain|chuoi-khoi|crypto|stablecoin|"
    r"usdt|cbdc|san-tien-so|san-giao-dich-tai-san|luat-cong-nghiep-cong-nghe-so)",
    re.I,
)

RE_CRYPTO_STRONG = re.compile(
    r"(tài sản mã hóa|tài sản ảo|tiền mã hóa|tiền ảo|tiền kỹ thuật số|tiền số|"
    r"sàn tiền số|sàn giao dịch tài sản|bitcoin|ethereum|stablecoin|\busdt\b|blockchain|"
    r"\bcrypto\b|cryptocurrency|\bweb3\b|\bdefi\b|\bvasp\b|\bcbdc\b|"
    r"tai san ma hoa|tai san ao|tien ma hoa|tien ao|tien ky thuat so|dong tien so)",
    re.I,
)
RE_TSS_CTX = re.compile(
    r"(luật công nghiệp công nghệ số|nghị quyết 05|nghị quyết 222|luật 71|khung pháp lý|"
    r"hành lang pháp lý|thí điểm|sandbox|cấp phép|sàn giao dịch|bộ tài chính|"
    r"ngân hàng nhà nước|\bnhnn\b|ủy ban chứng khoán|\bfatf\b|rửa tiền|thuế)",
    re.I,
)
RE_REG = re.compile(
    r"(pháp lý|khung pháp lý|hành lang pháp lý|\bluật\b|dự luật|dự thảo|nghị quyết|nghị định|thông tư|"
    r"chỉ thị|quyết định|cấp phép|giấy phép|thí điểm|sandbox|quản lý nhà nước|giám sát|quy định|"
    r"chính sách|\bthuế\b|đánh thuế|kế toán|rửa tiền|\bfatf\b|\bcấm\b|xử phạt|khởi tố|"
    r"quốc hội|chính phủ|bộ tài chính|ngân hàng nhà nước|\bnhnn\b|ủy ban chứng khoán)",
    re.I,
)
RE_DOM = re.compile(
    r"(việt nam|quốc hội|chính phủ|thủ tướng|bộ tài chính|ngân hàng nhà nước|\bnhnn\b|"
    r"ủy ban chứng khoán|\bubcknn\b|bộ công an|tỷ đồng|71/2025|nghị quyết 05|nghị quyết 222|"
    r"96/qđ-btc|tp\.?\s*hcm|đà nẵng|hà nội|\bvnd\b|trong nước|nội địa)",
    re.I,
)
RE_FGN = re.compile(
    r"(\bmỹ\b|hoa kỳ|\bsec\b|\bcftc\b|donald trump|\bfed\b|châu âu|\beu\b|\bmica\b|"
    r"trung quốc|hồng kông|singapore|hàn quốc|nhật bản|el salvador)",
    re.I,
)
RE_CRIME_ONLY = re.compile(
    r"(sập bẫy|mất trắng|bắt khẩn cấp|tạm giam|khởi tố \d+ bị can|đường dây lừa đảo|chiếm đoạt|đa cấp trá hình)",
    re.I,
)
RE_POLICY_CORE = re.compile(
    r"(luật|nghị quyết|nghị định|thông tư|khung pháp lý|thí điểm|sandbox|cấp phép|\bthuế\b|quốc hội|chính phủ|bộ tài chính|\bnhnn\b)",
    re.I,
)
RE_CREATING = re.compile(
    r"(dự thảo|đề xuất|kiến nghị|lo ngại|chưa rõ|vùng xám|cảnh báo|rủi ro|siết chặt|\bcấm\b|lừa đảo|khởi tố|bất định)",
    re.I,
)
RE_RESOLVING = re.compile(
    r"(chính thức thông qua|được thông qua|có hiệu lực|chính thức công nhận|ban hành nghị quyết|ban hành quyết định|nhận hồ sơ cấp phép|chính thức thí điểm)",
    re.I,
)
RE_TOPICS = {
    "property_payment": re.compile(r"(bộ luật dân sự|công nhận tài sản số|quyền sở hữu|phương tiện thanh toán|cấm thanh toán|ngân hàng nhà nước|\bnhnn\b|\bcbdc\b|stablecoin)", re.I),
    "licensing_sandbox": re.compile(r"(thí điểm|sandbox|cấp phép|giấy phép|sàn giao dịch|\bvasp\b|vốn điều lệ|10\.000 tỷ|nghị quyết 222|nghị quyết 05|96/qđ-btc|khung pháp lý)", re.I),
    "tax_accounting": re.compile(r"(\bthuế\b|đánh thuế|thu thuế|kê khai|kế toán|chuẩn mực kế toán|thu nhập cá nhân|\bgtgt\b|\bvat\b|0,1%|0\.1%)", re.I),
    "aml_fatf": re.compile(r"(rửa tiền|\bfatf\b|danh sách xám|định danh|\bkyc\b|e-kyc|truy vết|bộ công an|an ninh mạng|lừa đảo|chiếm đoạt|tội phạm)", re.I),
}


def iso_monday(d: dt.date) -> str:
    return (d - dt.timedelta(days=d.weekday())).strftime("%Y-%m-%d")


def fetch_clean_article(url: str) -> tuple[str, str]:
    try:
        r = requests.get(url, headers=HEADERS, timeout=10)
        if r.status_code != 200:
            return "", ""
        soup = BeautifulSoup(r.text, "lxml")
        for tag in soup(["script", "style", "aside", "nav", "footer", "header", "iframe"]):
            tag.decompose()
        h1 = soup.find("h1")
        title = h1.get_text(" ", strip=True) if h1 else (soup.title.get_text(" ", strip=True) if soup.title else "")
        art = soup.find("article") or soup.find("div", class_=re.compile(r"(detail|content|article|fck_detail|maincontent)", re.I))
        body = art.get_text(" ", strip=True) if art else " ".join(p.get_text(" ", strip=True) for p in soup.find_all("p")[:25])
        return title[:400], body[:6000]
    except Exception:
        return "", ""


def classify_article(url: str, title: str, body: str) -> dict:
    txt = f"{title} {body} {url}".lower().replace("hoá", "hóa")
    has_da = bool(RE_CRYPTO_STRONG.search(txt)) or ("tài sản số" in txt and bool(RE_TSS_CTX.search(txt)))
    if not has_da:
        return {"is_da": False, "is_vn_reg": False, "is_reg_all": False, "is_foreign": False, "is_crime_only": False, "dir": "NONE", "topics": {}}
    is_reg = bool(RE_REG.search(txt))
    if not is_reg:
        return {"is_da": True, "is_vn_reg": False, "is_reg_all": False, "is_foreign": False, "is_crime_only": False, "dir": "NONE", "topics": {}}
    dom = len(RE_DOM.findall(txt))
    fgn = len(RE_FGN.findall(txt))
    is_vn = dom >= 1 and not (fgn >= 3 and dom == 0)
    is_fgn = (not is_vn) and (fgn >= 1)
    crime_only = bool(RE_CRIME_ONLY.search(txt)) and not bool(RE_POLICY_CORE.search(txt))
    n_cr = len(RE_CREATING.findall(txt))
    n_re = len(RE_RESOLVING.findall(txt))
    direction = "RESOLVING" if (n_re > 0 and n_re >= n_cr) else ("CREATING" if n_cr > 0 else "NEUTRAL")
    topics = {k: bool(rx.search(txt)) for k, rx in RE_TOPICS.items()}
    return {
        "is_da": True,
        "is_reg_all": True,
        "is_vn_reg": is_vn,
        "is_foreign": is_fgn,
        "is_crime_only": crime_only,
        "dir": direction,
        "topics": topics,
    }


def extract_child_sitemaps_for_year_month(root_xml: str, ym_set: set[tuple[int, int]]) -> list[str]:
    locs = [x.replace("&amp;", "&").strip() for x in re.findall(r"<loc>(.*?)</loc>", root_xml)]
    matched = []
    for u in locs:
        for y, m in ym_set:
            pats = [
                f"{y}-{m:02d}", f"{y}-{m}-", f"{m:02d}-{y}",
                f"articles-{y}-sitemap.xml?m={m}&", f"news-{y}-{m}.xml", f"news-{y}-{m:02d}.xml",
            ]
            if any(p in u for p in pats):
                matched.append(u)
                break
    return list(dict.fromkeys(matched))[:25]


def parse_url_blocks(xml_text: str) -> list[tuple[str, dt.date | None]]:
    out = []
    for blk in re.findall(r"<url>(.*?)</url>", xml_text, re.S):
        m_loc = re.search(r"<loc>(.*?)</loc>", blk)
        if not m_loc:
            continue
        loc = m_loc.group(1).replace("&amp;", "&").strip()
        m_dt = re.search(r"<lastmod>\s*(202\d-\d{2}-\d{2})", blk)
        d_val = None
        if m_dt:
            try:
                d_val = dt.date.fromisoformat(m_dt.group(1))
            except ValueError:
                d_val = None
        out.append((loc, d_val))
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", help="Check target weeks & live newspaper sitemap reachability without modifying CSVs")
    args = parser.parse_args()

    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    wk_path = os.path.join(repo_root, "docs", "downloads", "VN_DARU_Weekly_Index.csv")
    p10_path = os.path.join(repo_root, "docs", "downloads", "VN_DARU_10Papers_Panel.csv")
    cfg_path = os.path.join(repo_root, "models", "bbd_scaling_and_lexicon.json")

    wk = pd.read_csv(wk_path)
    p10 = pd.read_csv(p10_path)
    with open(cfg_path, "r", encoding="utf-8") as f:
        cfg = json.load(f)

    last_week_str = str(wk["week"].iloc[-1])
    last_week_dt = dt.date.fromisoformat(last_week_str)

    # Today in Vietnam Standard Time (UTC+7)
    now_ict = dt.datetime.now(dt.timezone(dt.timedelta(hours=7))).date()
    current_week_monday = now_ict - dt.timedelta(days=now_ict.weekday())
    latest_complete_monday = current_week_monday - dt.timedelta(days=7)

    print(f"[VN-DARU Cron] Latest published week in CSV : {last_week_str}")
    print(f"[VN-DARU Cron] Current ICT date             : {now_ict} (current ISO week: {current_week_monday})")
    print(f"[VN-DARU Cron] Latest COMPLETE ISO week     : {latest_complete_monday}")

    if args.dry_run:
        ok_cnt = 0
        for name, sm_url in NEWSPAPER_SITEMAPS:
            try:
                r = requests.get(sm_url, headers=HEADERS, timeout=8)
                n_locs = len(re.findall(r"<loc>", r.text))
                status = f"HTTP {r.status_code} ({n_locs} child sitemaps)"
                if r.status_code == 200 and n_locs > 0:
                    ok_cnt += 1
            except Exception as e:
                status = f"ERR: {e}"
            print(f"  -> Sitemap Probe [{name:12s}]: {status}")
        print(f"[DRY-RUN COMPLETE] {ok_cnt}/10 flagship newspaper sitemap indices reachable.")
        return

    if latest_complete_monday <= last_week_dt:
        print("[VN-DARU Cron] Dataset is already up to date through the latest completed ISO week. Nothing to append.")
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

    print(f"[VN-DARU Cron] Harvesting {len(target_weeks)} new complete ISO week(s): {target_weeks}")
    tot_counts = {w: {p: 0 for p, _ in NEWSPAPER_SITEMAPS} for w in target_weeks}
    cands = {w: [] for w in target_weeks}

    for paper, sm_url in NEWSPAPER_SITEMAPS:
        try:
            r = requests.get(sm_url, headers=HEADERS, timeout=12)
            children = extract_child_sitemaps_for_year_month(r.text, ym_needed)
            seen_urls = set()
            for ch_url in children:
                rc = requests.get(ch_url, headers=HEADERS, timeout=15)
                for u, d_val in parse_url_blocks(rc.text):
                    if not d_val or u in seen_urls:
                        continue
                    w_iso = iso_monday(d_val)
                    if w_iso in tot_counts:
                        seen_urls.add(u)
                        tot_counts[w_iso][paper] += 1
                        if RE_DA_SLUG.search(u):
                            cands[w_iso].append((paper, u))
        except Exception as e:
            print(f"  [WARN] {paper} harvest warning: {e}")

    new_wk_rows = []
    new_p10_rows = []
    bbd_mean = cfg["bbd_normalization_mean_raw"]
    bbd_sd = cfg["bbd_normalization_sd_raw"]

    for w_s in target_weeks:
        reg_by_paper = {p: 0 for p, _ in NEWSPAPER_SITEMAPS}
        da_att = reg_all = vn_rel = pol_pure = fgn_leak = n_cr = n_re = 0
        sub_cnts = {k: 0 for k in RE_TOPICS}

        for paper, u in cands[w_s]:
            title, body = fetch_clean_article(u)
            res = classify_article(u, title, body)
            if res["is_da"]:
                da_att += 1
            if res["is_reg_all"]:
                reg_all += 1
            if res["is_foreign"]:
                fgn_leak += 1
            if res["is_vn_reg"]:
                vn_rel += 1
                reg_by_paper[paper] += 1
                if not res["is_crime_only"]:
                    pol_pure += 1
                if res["dir"] == "CREATING":
                    n_cr += 1
                elif res["dir"] == "RESOLVING":
                    n_re += 1
                for k_top, flag in res["topics"].items():
                    if flag:
                        sub_cnts[k_top] += 1

        norm_vals = []
        tot_10 = 0
        p10_row = {"week": w_s}
        for p, _ in NEWSPAPER_SITEMAPS:
            tp = tot_counts[w_s][p]
            np_cnt = reg_by_paper[p]
            tot_10 += tp
            p10_row[f"tot_{p}"] = tp
            p10_row[f"n_reg_{p}"] = np_cnt
            sd_p = cfg["papers_10_scaling"][p]["share_sd_per_10k"]
            if tp >= 20 and sd_p > 0:
                norm_vals.append((10000.0 * np_cnt / tp) / sd_p)
        p10_row["VN_DARU_BBD"] = round(100.0 * float(np.mean(norm_vals)) / bbd_mean, 4) if norm_vals else 0.0
        new_p10_rows.append(p10_row)

        avg_z = float(np.mean(norm_vals)) if norm_vals else 0.0
        bbd_val = round(100.0 * avg_z / bbd_mean, 4)
        bbd_ucry = round(((avg_z - bbd_mean) / bbd_sd) + 100.0, 4)

        def scale_sub(cnt: int, sub_key: str) -> float:
            rate = (10000.0 * cnt / tot_10) if tot_10 > 0 else 0.0
            st = cfg["subindex_rate_scaling"][sub_key]
            return round(((rate - st["mean_per_10k"]) / st["sd_per_10k"]) + 100.0, 4)

        leak_pct = round(100.0 * fgn_leak / reg_all, 2) if reg_all > 0 else 0.0
        new_wk_rows.append({
            "week": w_s,
            "gdelt_outage_week": 0,
            "tot_10papers": tot_10,
            "bq_total_vn_articles": 0,
            "bq_n_vn_domains": 10,
            "VN_DARU_BBD": bbd_val,
            "VN_DARU_BBD_ucry": bbd_ucry,
            "VN_DARU_PolicyPure": scale_sub(pol_pure, "VN_DARU_PolicyPure"),
            "VN_DARU_Nationwide": bbd_ucry,
            "VN_DAAI_attention": scale_sub(da_att, "VN_DAAI_attention"),
            "SUB_licensing_sandbox": scale_sub(sub_cnts["licensing_sandbox"], "SUB_licensing_sandbox"),
            "SUB_aml_fatf": scale_sub(sub_cnts["aml_fatf"], "SUB_aml_fatf"),
            "SUB_tax_accounting": scale_sub(sub_cnts["tax_accounting"], "SUB_tax_accounting"),
            "SUB_property_payment": scale_sub(sub_cnts["property_payment"], "SUB_property_payment"),
            "sm10_da_attention": da_att,
            "sm10_reg_all": reg_all,
            "sm10_vn_relevant": vn_rel,
            "sm10_vn_policy_pure": pol_pure,
            "sm10_foreign_leak": fgn_leak,
            "sm10_creating": n_cr,
            "sm10_resolving": n_re,
            "sm10_sub_licensing_sandbox": sub_cnts["licensing_sandbox"],
            "sm10_sub_aml_fatf": sub_cnts["aml_fatf"],
            "sm10_sub_tax_accounting": sub_cnts["tax_accounting"],
            "sm10_sub_property_payment": sub_cnts["property_payment"],
            "nat_reg_all": reg_all,
            "nat_vn_relevant": vn_rel,
            "nat_foreign_leak": fgn_leak,
            "nat_leakage_pct": leak_pct,
        })

    wk_updated = pd.concat([wk, pd.DataFrame(new_wk_rows)], ignore_index=True)
    p10_updated = pd.concat([p10, pd.DataFrame(new_p10_rows)], ignore_index=True)
    wk_updated.to_csv(wk_path, index=False)
    p10_updated.to_csv(p10_path, index=False)

    # Append automated log entry to CHANGELOG.md
    cl_path = os.path.join(repo_root, "CHANGELOG.md")
    with open(cl_path, "a", encoding="utf-8") as f:
        f.write(
            f"\n## [Automated Weekly Update] — {now_ict.isoformat()}\n"
            f"- Appended `{len(new_wk_rows)}` completed ISO week(s) (`{target_weeks[0]}` to `{target_weeks[-1]}`).\n"
            f"- Latest `VN_DARU_BBD` = `{new_wk_rows[-1]['VN_DARU_BBD']:.2f}` (`tot_10papers = {new_wk_rows[-1]['tot_10papers']:,}`).\n"
        )

    subprocess.check_call([sys.executable, os.path.join(repo_root, "scripts", "build_portal_bundle.py"), "--verify-only-source"])


if __name__ == "__main__":
    main()
