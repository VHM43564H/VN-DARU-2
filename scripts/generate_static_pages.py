# -*- coding: utf-8 -*-
"""
VN-DARU Static Permalink, Author Brand, Sitemap & Atom Feed Generator (P2.7 & P2.8)
-----------------------------------------------------------------------------------
Generates clean, zero-JS-readable static HTML pages and discovery feeds strictly
under `site_origin + base_path` (`https://vhm43564h.github.io/VN-DARU-2/`):
  - `docs/ban-tin/<week_start>/index.html`: static HTML per-period bulletin with
    dedicated `1200x630` OG card, 13-week bar chart & companion table, 10-newspaper
    counts, open legal questions as of confirmed review date, signed `Ghi chú thứ Hai`
    (only when approved & signed), and UTM/copy-link sharing controls.
  - `docs/ban-tin/index.html` & `docs/ban-tin/<year>/index.html`: chronological archives.
  - `docs/tac-gia/huynh-tan-toi/index.html` & `docs/tac-gia/index.html`: verified
    academic author profile pages with ORCID, datasets, Policy Brief 01, dynamic list
    of signed Monday Notes, institutional non-representation disclaimer, and `Person`
    JSON-LD.
  - `docs/phuong-phap/index.html`, `docs/kiem-chung/index.html`, `docs/du-lieu/index.html`,
    `docs/nghien-cuu-mo-rong/index.html`: standalone reference pages.
  - `docs/sitemap.xml` & `docs/feed.xml`: canonical approved URLs only, zero drafts.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import html
import json
from pathlib import Path
from typing import Any

import pandas as pd

from notes_engine import load_notes_catalog
from vndaru_stats import fmt_date_vi, fmt_int_vi, fmt_num_vi, fmt_week_range_vi


ERRATA_WEEKS = {"2026-11-23", "2026-11-30", "2026-12-07"}


def _esc(val: Any) -> str:
    return html.escape(str(val if val is not None else ""), quote=True)


def _shared_subpage_css() -> str:
    return """
*{box-sizing:border-box}
html{scroll-behavior:smooth;scroll-padding-top:24px}
body{margin:0;color:#122f48;background:#faf9f5;font:16.5px/1.6 'Segoe UI',-apple-system,BlinkMacSystemFont,Roboto,Arial,sans-serif;-webkit-font-smoothing:antialiased}
a{color:#006859;text-underline-offset:3px}
a:hover{color:#a04120}
a:focus-visible,button:focus-visible,select:focus-visible{outline:3px solid #dd8a49;outline-offset:2px}
.wrap{width:min(1080px,92%);margin:0 auto}
header.sub-top{color:#fff;background:#102e49;border-bottom:3px solid #0b7062}
.top-row{display:flex;align-items:center;justify-content:space-between;gap:16px;padding:13px 0;flex-wrap:wrap}
.brand-lnk{color:#fff;text-decoration:none;font:bold 23px Georgia,'Times New Roman',serif;letter-spacing:.6px}
.brand-lnk em{color:#6edac4;font:600 12.5px 'Segoe UI',sans-serif;margin-left:10px;letter-spacing:.5px;font-style:normal}
.sub-nav{display:flex;align-items:center;gap:16px;flex-wrap:wrap;font-size:13.8px}
.sub-nav a{color:#e2e8f0;text-decoration:none;font-weight:600}
.sub-nav a:hover{color:#7eebce}
.breadcrumb{font-size:13.5px;color:#455e69;padding:16px 0 0}
.breadcrumb a{color:#006859;text-decoration:none}
.breadcrumb a:hover{text-decoration:underline}
.intro{padding:18px 0 20px;border-bottom:1px solid #ccd5d6}
h1,h2,h3{font-family:'Times New Roman',Georgia,serif;font-weight:normal;line-height:1.22;color:#102e49;margin:0}
h1{font-size:clamp(27px,3.2vw,41px);letter-spacing:-.4px;margin-top:6px}
h2{font-size:clamp(21px,2.3vw,29px);margin:0 0 12px}
h3{font-size:19px;margin:0 0 8px}
.eyebrow{color:#006957;text-transform:uppercase;font-weight:700;letter-spacing:1.1px;font-size:12px}
.lead{color:#374f5d;margin:10px 0 8px;max-width:78ch}
.meta-line{font-size:14.2px;color:#455e69;display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin-top:8px}
.badge{display:inline-block;padding:2px 9px;border-radius:999px;font-size:12px;font-weight:700;background:#e1f0ec;color:#005f53;border:1px solid #b5d5cc}
.badge-warn{background:#fef3c7;color:#92400e;border-color:#fcd34d}
.stats-band{border-top:3px solid #0b7062;border-bottom:1px solid #c9d7d3;background:#e9f3ef;display:grid;grid-template-columns:1fr 1.1fr;padding:22px 26px;gap:28px;align-items:center;margin:20px 0}
.big-score{font:normal 60px/1.08 Georgia,serif;color:#005f53;letter-spacing:-1.5px;font-variant-numeric:tabular-nums}
.big-score small{font:600 15px 'Segoe UI',sans-serif;letter-spacing:0;color:#374f5d}
.chart-col{border-left:1px solid #c4d7d1;padding-left:26px}
.bars{display:flex;gap:1.8%;height:126px;border-bottom:1px solid #728a8a;background:repeating-linear-gradient(to top,transparent 0 18px,#d6e6e1 18px 19px);margin-top:8px}
.bar{flex:1;display:flex;flex-direction:column;justify-content:flex-end;align-items:center;font-size:12px;font-variant-numeric:tabular-nums}
.bar i{background:#14766b;width:78%;display:block}
.bar i.peak{background:#b65026}
.bar b{background:#e9f3ef;line-height:17px;padding:0 2px}
.bar-legend{display:flex;justify-content:space-between;font-size:12.5px;color:#455e69;margin-top:5px;font-variant-numeric:tabular-nums}
.card{background:#fff;border:1px solid #d5dede;border-radius:8px;padding:20px 22px;margin:20px 0}
.card-auto{border-left:4px solid #0b7062}
.card-signed{border-left:4px solid #102e49;background:#fcfcfa}
.card-erratum{border-left:4px solid #b65026;background:#fff8f3}
.grid-2{display:grid;grid-template-columns:1fr 1fr;gap:20px}
.table-scroll{overflow-x:auto;margin-top:10px}
table{width:100%;border-collapse:collapse;font-size:14px;font-variant-numeric:tabular-nums;background:#fff}
th,td{padding:8px 10px;border-bottom:1px solid #dfe7e7;text-align:left;vertical-align:top}
th{background:#eff5f3;color:#102e49;font-weight:700;white-space:nowrap}
.num{text-align:right}
.share-box{background:#eff5f3;border:1px solid #c4d7d1;border-radius:8px;padding:14px 18px;margin:18px 0;display:flex;flex-wrap:wrap;gap:10px;align-items:center;justify-content:space-between}
.btn{display:inline-flex;align-items:center;gap:6px;padding:7px 13px;border-radius:6px;font:600 13.5px 'Segoe UI',sans-serif;cursor:pointer;text-decoration:none;border:1px solid #006859;background:#006859;color:#fff}
.btn:hover{background:#005246;color:#fff}
.btn-sec{background:#fff;color:#102e49;border-color:#9bb3b0}
.btn-sec:hover{background:#e9f3ef;color:#102e49}
select.utm-sel{padding:6px 10px;border-radius:6px;border:1px solid #9bb3b0;font:13.5px 'Segoe UI',sans-serif;background:#fff;color:#102e49}
pre.cite{background:#102e49;color:#f1f5f9;padding:13px 15px;border-radius:7px;overflow-x:auto;white-space:pre-wrap;font-size:13px;line-height:1.5}
.disclaimer{font-size:13.5px;color:#455e69;background:#f2f5f4;border-left:3px solid #728a8a;padding:10px 14px;margin:18px 0}
footer.sub-foot{border-top:1px solid #ccd5d6;padding:22px 0 32px;margin-top:32px;font-size:14px;color:#455e69}
footer.sub-foot nav{display:flex;flex-wrap:wrap;gap:14px;margin-bottom:10px}
@media(max-width:760px){
  body{font-size:15.5px}
  .brand-lnk em{display:none}
  .stats-band,.grid-2{grid-template-columns:1fr}
  .stats-band{padding:16px}
  .big-score{font-size:48px}
  .chart-col{border-left:0;border-top:1px solid #c4d7d1;padding:16px 0 0}
}
""".strip()


def _render_shell(
    *,
    title: str,
    description: str,
    canonical_url: str,
    og_image_url: str,
    base_path: str,
    gsc_token: str,
    json_ld_obj: dict[str, Any] | list[dict[str, Any]] | None,
    breadcrumb_html: str,
    body_html: str,
    extra_js: str = "",
) -> str:
    gsc_meta = (
        f'<meta name="google-site-verification" content="{_esc(gsc_token)}" />\n  '
        if gsc_token
        else ""
    )
    ld_block = (
        f'<script type="application/ld+json">\n{json.dumps(json_ld_obj, ensure_ascii=False, indent=2)}\n  </script>'
        if json_ld_obj
        else ""
    )
    return f"""<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  {gsc_meta}<title>{_esc(title)}</title>
  <meta name="description" content="{_esc(description)}" />
  <link rel="canonical" href="{_esc(canonical_url)}" />
  <meta property="og:type" content="website" />
  <meta property="og:site_name" content="VN-DARU Dữ liệu mở" />
  <meta property="og:locale" content="vi_VN" />
  <meta property="og:title" content="{_esc(title)}" />
  <meta property="og:description" content="{_esc(description)}" />
  <meta property="og:url" content="{_esc(canonical_url)}" />
  <meta property="og:image" content="{_esc(og_image_url)}" />
  <meta property="og:image:width" content="1200" />
  <meta property="og:image:height" content="630" />
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:title" content="{_esc(title)}" />
  <meta name="twitter:description" content="{_esc(description)}" />
  <meta name="twitter:image" content="{_esc(og_image_url)}" />
  <style>{_shared_subpage_css()}</style>
  {ld_block}
</head>
<body>
  <header class="sub-top">
    <div class="wrap top-row">
      <a class="brand-lnk" href="{base_path}">VN-DARU<em>DỮ LIỆU MỞ</em></a>
      <nav class="sub-nav" aria-label="Điều hướng chuyên mục">
        <a href="{base_path}">Trang chủ</a>
        <a href="{base_path}ban-tin/">Bản tin tuần</a>
        <a href="{base_path}tac-gia/huynh-tan-toi/">Huỳnh Tấn Tới</a>
        <a href="{base_path}phuong-phap/">Phương pháp</a>
        <a href="{base_path}kiem-chung/">Kiểm chứng</a>
        <a href="{base_path}du-lieu/">Dữ liệu &amp; DOI</a>
        <a href="{base_path}feed.xml">Atom/RSS</a>
      </nav>
    </div>
  </header>
  <main class="wrap">
    <div class="breadcrumb">{breadcrumb_html}</div>
    {body_html}
    <footer class="sub-foot">
      <nav aria-label="Liên kết nhanh chân trang">
        <a href="{base_path}">Trang chủ VN-DARU</a>
        <a href="{base_path}ban-tin/">Kho bản tin theo kỳ</a>
        <a href="{base_path}tac-gia/">Nhóm tác giả</a>
        <a href="{base_path}tac-gia/huynh-tan-toi/">Hồ sơ Huỳnh Tấn Tới</a>
        <a href="{base_path}phuong-phap/">Phương pháp &amp; giới hạn</a>
        <a href="{base_path}kiem-chung/">Kiểm chứng số liệu</a>
        <a href="{base_path}du-lieu/">Danh mục CSV &amp; DOI v2.3.5</a>
        <a href="{base_path}nghien-cuu-mo-rong/">Nghiên cứu mở rộng</a>
        <a href="{base_path}sitemap.xml">Sitemap</a>
        <a href="{base_path}feed.xml">Feed XML</a>
      </nav>
      <p>Nguồn dữ liệu: <strong>Huỳnh Tấn Tới</strong> và <strong>Trần Thị Mỹ Hướng</strong> (Tác giả liên hệ), bộ dữ liệu mở VN-DARU &amp; VN-DARA, bản nghiên cứu cố định <a href="https://doi.org/10.5281/zenodo.24855725">v2.3.5 (DOI: 10.5281/zenodo.24855725)</a>, giấy phép <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>.</p>
      <p>Miễn trừ trách nhiệm: Quan điểm học thuật trên trang thuộc về cá nhân các tác giả, không đại diện cho Agribank hay Trường Đại học Ngân hàng TP. Hồ Chí Minh. Nội dung không phải tư vấn đầu tư hay tư vấn pháp lý.</p>
    </footer>
  </main>
  {extra_js}
</body>
</html>
"""


def _share_widget_js() -> str:
    return """<script>
function buildPeriodShareUrl(baseUrl) {
  var sel = document.getElementById('utmChannelSelect');
  var ch = sel ? sel.value : '';
  if (!ch) return baseUrl;
  var sep = baseUrl.indexOf('?') >= 0 ? '&' : '?';
  return baseUrl + sep + 'utm_source=' + encodeURIComponent(ch) + '&utm_medium=academic_share&utm_campaign=vndaru_weekly';
}
function copyPeriodLink(baseUrl, btn) {
  var u = buildPeriodShareUrl(baseUrl);
  navigator.clipboard.writeText(u).then(function() {
    var old = btn.textContent;
    btn.textContent = '✓ Đã sao chép liên kết';
    setTimeout(function(){ btn.textContent = old; }, 1700);
  });
}
function copyPeriodDraft(draftBase, baseUrl, btn) {
  var u = buildPeriodShareUrl(baseUrl);
  navigator.clipboard.writeText(draftBase + '\\n' + u).then(function() {
    var old = btn.textContent;
    btn.textContent = '✓ Đã sao chép nội dung nháp';
    setTimeout(function(){ btn.textContent = old; }, 1700);
  });
}
</script>"""


def build_all_static_pages(repo_root: Path) -> dict[str, Any]:
    docs_dir = repo_root / "docs"
    data_dir = docs_dir / "data"
    dl_dir = docs_dir / "downloads"

    site_cfg = json.loads((repo_root / "models" / "site_config.json").read_text(encoding="utf-8"))
    site_origin = str(site_cfg.get("site_origin", "https://vhm43564h.github.io")).rstrip("/")
    base_path = "/" + str(site_cfg.get("base_path", "/VN-DARU-2/")).strip("/") + "/"
    site_base = site_origin + base_path
    gsc_token = str(site_cfg.get("google_site_verification") or "").strip()
    portal_version = str(site_cfg.get("portal_version", "2.5.0-web"))

    authors_doc = json.loads((repo_root / "content" / "authors.json").read_text(encoding="utf-8"))
    authors_map = authors_doc["authors"]
    toi = authors_map["huynh-tan-toi"]
    huong = authors_map["tran-thi-my-huong"]
    inst_disclaimer_vi = authors_doc["institutional_disclaimer_vi"]

    portal_bundle = json.loads((data_dir / "vndaru_portal_data.json").read_text(encoding="utf-8"))
    pm = portal_bundle["meta"]
    notes_cat = load_notes_catalog(repo_root)
    approved_notes = notes_cat["approved_notes"]
    notes_by_week_vi = {n["week_start"]: n for n in approved_notes if n["language"] == "vi"}

    snap_files = sorted((data_dir / "period_snapshots").glob("*.json"))
    snapshots = [json.loads(sp.read_text(encoding="utf-8")) for sp in snap_files]
    snapshots.sort(key=lambda s: s["week_start"], reverse=True)

    sitemap_entries: list[tuple[str, str]] = []
    latest_period_end = pm["period_end_sunday"]
    sitemap_entries.append((site_base, latest_period_end))

    # 1. Generate per-period bulletin pages: /VN-DARU-2/ban-tin/<week_start>/
    periods_by_year: dict[str, list[dict[str, Any]]] = {}
    for snap in snapshots:
        wk_start = snap["week_start"]
        wk_end = snap["week_end"]
        yr = wk_start[:4]
        periods_by_year.setdefault(yr, []).append(snap)

        m = snap["metrics"]
        nar_vi = snap["narrative"]["vi"]
        close_mon = snap.get("closing_monday_cycle") or (dt.date.fromisoformat(wk_end) + dt.timedelta(days=1)).isoformat()
        wk_range_vi = fmt_week_range_vi(wk_start, wk_end, include_year=True)
        lr = snap.get("legal_review") or {}
        lr_vi = fmt_date_vi(lr.get("reviewed_date")) if lr.get("verified") and lr.get("reviewed_date") else "chưa xác minh"
        note_vi = notes_by_week_vi.get(wk_start)

        page_rel = f"ban-tin/{wk_start}/"
        canon_u = site_base + page_rel
        og_u = f"{site_base}assets/og/ban-tin-{wk_start}.png"

        title_s = f"Bản tin dữ liệu VN-DARU kỳ {fmt_date_vi(close_mon)} (tuần {wk_range_vi}) | Huỳnh Tấn Tới & Trần Thị Mỹ Hướng"
        desc_s = (
            f"Kỳ {fmt_date_vi(close_mon)} (tuần {wk_range_vi}): VN-DARU bình quân 13 tuần đạt {fmt_num_vi(m['ma13_daru'])} điểm "
            f"(chỉ số tỷ suất gộp 13 tuần {fmt_num_vi(m['pooled13_daru'])}, khoảng Jeffreys 95% [{fmt_num_vi(m['ci13_lo'])}; {fmt_num_vi(m['ci13_hi'])}]); "
            f"{m['open_questions']}/{m['total_questions']} câu hỏi pháp lý còn mở (rà soát {lr_vi})."
        )

        bars = snap.get("bars_13w", [])
        max_b = max([int(b["n_daru"]) for b in bars] + [1])
        bars_html = "".join(
            f'<div class="bar" title="{fmt_week_range_vi(b["week_start"], b["week_end"], include_year=False)} · {b["n_daru"]} bài nêu bất định / {b["n_dara"]} bài chính sách">'
            f'<b>{b["n_daru"]}</b>'
            f'<i class="{"peak" if (int(b["n_daru"]) == max_b and int(b["n_daru"]) > 0) else ""}" style="height:{max(3, round(92 * int(b["n_daru"]) / max_b))}px"></i></div>'
            for b in bars
        )
        bars_tbl_rows = "".join(
            f"<tr><td>{fmt_week_range_vi(b['week_start'], b['week_end'])}</td>"
            f"<td class=\"num\">{b['n_dara']}</td><td class=\"num\"><strong>{b['n_daru']}</strong></td>"
            f"<td class=\"num\">{fmt_num_vi(b['vn_daru'])}</td>"
            f"<td>{'Tạm tính' if b['is_provisional'] else 'Cố định v2.3.5'}</td></tr>"
            for b in reversed(bars)
        )

        outlets_rows = "".join(
            f"<tr><td><strong>{_esc(o['name_vi'])}</strong> (<code>{_esc(o['code'])}</code>)</td>"
            f"<td class=\"num\">{fmt_int_vi(o['tot_raw'])}</td>"
            f"<td class=\"num\">{o['dara']}</td>"
            f"<td class=\"num\"><strong>{o['daru']}</strong></td></tr>"
            for o in snap.get("outlets", [])
        )

        if note_vi:
            signed_block = f"""
    <section class="card card-signed" data-signed-note="true" id="ghi-chu-thu-hai">
      <div class="eyebrow">Ghi chú thứ Hai có chữ ký tác giả • Ký duyệt ngày {_esc(fmt_date_vi(note_vi['published_on']))}</div>
      <h2>{_esc(note_vi['title'])}</h2>
      {note_vi['body_html']}
      <div class="meta-line" style="margin-top:14px;padding-top:10px;border-top:1px solid #dfe7e7;">
        <strong>Tác giả chịu trách nhiệm nhận định:</strong>
        <a href="{base_path}{_esc(note_vi['author']['profile_path'])}">{_esc(note_vi['author']['name_vi'])}</a>
        (<a href="{_esc(note_vi['author']['orcid_url'])}" target="_blank" rel="noopener">ORCID: {_esc(note_vi['author']['orcid'])}</a>)
        • Rà soát pháp lý tham chiếu: <code>{_esc(fmt_date_vi(note_vi['ledger_as_of']) if note_vi['ledger_as_of'] else lr_vi)}</code>
      </div>
    </section>"""
            ld_page: dict[str, Any] | None = {
                "@context": "https://schema.org",
                "@type": "Article",
                "headline": note_vi["title"],
                "datePublished": note_vi["published_on"],
                "inLanguage": "vi",
                "mainEntityOfPage": canon_u,
                "image": og_u,
                "author": {
                    "@type": "Person",
                    "name": note_vi["author"]["name_vi"],
                    "identifier": note_vi["author"]["orcid_url"],
                    "url": site_base + note_vi["author"]["profile_path"],
                },
                "isBasedOn": "https://doi.org/10.5281/zenodo.24855725",
            }
        else:
            signed_block = f"""
    <section class="card" id="ghi-chu-thu-hai">
      <div class="eyebrow">Ghi chú thứ Hai (Nhận định có chữ ký tác giả)</div>
      <p style="margin:8px 0 0;color:#374f5d;">Kỳ dữ liệu <strong>{_esc(wk_range_vi)}</strong> hiện chưa có bài nhận định ký tên riêng của tác giả. Theo nguyên tắc quản trị học thuật của dự án, bản tin số bên dưới được xuất bản tự động từ dữ liệu đã kiểm định và <strong>không gắn chữ ký tác giả vào lời bình tự động</strong>. Xem hồ sơ và danh mục ghi chú của <a href="{base_path}tac-gia/huynh-tan-toi/">Huỳnh Tấn Tới</a>.</p>
    </section>"""
            ld_page = None

        erratum_banner = ""
        if wk_start in ERRATA_WEEKS:
            erratum_banner = f"""
    <div class="card card-erratum">
      <strong>Thông báo đính chính lưu trữ (20/12/2026):</strong> Bản lưu trữ Markdown gốc của kỳ này đã được gắn thông báo đính chính hai chiều về danh sách mã câu hỏi pháp lý mở (<code>Q12</code> thay cho mã lỗi <code>Q16</code>) và tách chỉ số gộp 13 tuần. Xem <a href="{base_path}reports/archive/errata/ERRATUM_2026-12-20_Archive_Ledger_and_Interval.md">biên bản đính chính đầy đủ</a>.
    </div>"""

        draft_share_txt = (
            f"[VN-DARU Kỳ {fmt_date_vi(close_mon)} · Tuần {wk_range_vi}] "
            f"VN-DARU bình quân 13 tuần: {fmt_num_vi(m['ma13_daru'])} điểm (gốc 308 tuần = 100); "
            f"tuần cuối ghi nhận {m['n_dara_stories']} bài viết về chính sách, {m['n_daru_stories']} bài gắn nhãn nêu bất định. "
            f"{m['open_questions']}/{m['total_questions']} câu hỏi pháp lý cần theo dõi còn mở (rà soát {lr_vi})."
        )
        draft_js_arg = json.dumps(draft_share_txt, ensure_ascii=False).replace('"', "&quot;")

        open_ids_str = ", ".join(m.get("open_question_ids", []))
        prov_lbl = "Có dữ liệu tạm tính (một phía)" if snap.get("is_provisional_week") else "Bản nghiên cứu cố định v2.3.5"

        body = f"""
    <section class="intro">
      <div class="eyebrow">Bản tin dữ liệu theo kỳ • Kỳ chốt thứ Hai {_esc(fmt_date_vi(close_mon))}</div>
      <h1>Tuần dữ liệu {_esc(wk_range_vi)}: VN-DARU bình quân 13 tuần đạt {_esc(fmt_num_vi(m['ma13_daru']))} điểm</h1>
      <p class="lead">{_esc(nar_vi['lead_brief'])}</p>
      <div class="meta-line">
        <span>Đồng tác giả dữ liệu: <a href="{base_path}tac-gia/huynh-tan-toi/"><strong>Huỳnh Tấn Tới</strong></a> và <a href="{base_path}tac-gia/#tran-thi-my-huong"><strong>Trần Thị Mỹ Hướng</strong></a> (Tác giả liên hệ)</span>
        <span>•</span>
        <span class="badge">{_esc(prov_lbl)}</span>
        <span>•</span>
        <span>Ngày rà soát pháp lý: <strong>{_esc(lr_vi)}</strong></span>
        <span>•</span>
        <span>Bản dựng: <code>{_esc(snap.get('generated_at_ict', ''))}</code></span>
      </div>
    </section>

    {erratum_banner}

    <div class="share-box" aria-label="Sao chép liên kết ổn định và nội dung chia sẻ">
      <div>
        <strong>Đường dẫn ổn định kỳ này:</strong> <code>{_esc(canon_u)}</code>
      </div>
      <div style="display:flex;flex-wrap:wrap;gap:8px;align-items:center;">
        <label for="utmChannelSelect" style="font-size:13px;color:#374f5d;">Kênh chia sẻ (UTM tùy chọn):</label>
        <select id="utmChannelSelect" class="utm-sel">
          <option value="">Không gắn UTM</option>
          <option value="linkedin">LinkedIn</option>
          <option value="facebook">Facebook</option>
          <option value="zalo">Zalo</option>
          <option value="email">Email học thuật</option>
        </select>
        <button type="button" class="btn" onclick="copyPeriodLink('{_esc(canon_u)}', this)">🔗 Sao chép liên kết</button>
        <button type="button" class="btn btn-sec" onclick="copyPeriodDraft(&quot;{draft_js_arg}&quot;, '{_esc(canon_u)}', this)">📝 Sao chép nội dung nháp</button>
      </div>
    </div>

    <section class="stats-band" aria-label="Tóm tắt chỉ số 13 tuần và biểu đồ số bài">
      <div>
        <div class="eyebrow">VN-DARU / Trung bình 13 tuần ({_esc(fmt_week_range_vi(snap['window_13w_start'], snap['window_13w_end']))})</div>
        <div class="big-score">{_esc(fmt_num_vi(m['ma13_daru']))} <small>điểm (gốc = 100)</small></div>
        <p style="margin:8px 0 4px;"><strong>Chỉ số tỷ suất gộp 13 tuần:</strong> {_esc(fmt_num_vi(m['pooled13_daru']))} điểm (khoảng hậu nghiệm Jeffreys 95%: <code>[{_esc(fmt_num_vi(m['ci13_lo']))}; {_esc(fmt_num_vi(m['ci13_hi']))}]</code>; <code>n = {m['n_daru_13w']}</code> bài nêu bất định / <code>{m['n_dara_13w']}</code> bài chính sách).</p>
        <p style="margin:4px 0;font-size:14.5px;color:#374f5d;"><strong>Tuần {_esc(wk_range_vi)}:</strong> <code>{m['n_dara_stories']}</code> bài viết về chính sách • <code>{m['n_daru_stories']}</code> bài được gắn nhãn nêu bất định • Điểm tuần: <code>{_esc(fmt_num_vi(m['vn_daru']))}</code>.</p>
      </div>
      <div class="chart-col">
        <strong>Số bài được gắn nhãn nêu bất định mỗi tuần (13 tuần)</strong>
        <div class="bars" role="img" aria-label="Biểu đồ cột số bài được gắn nhãn nêu bất định mỗi tuần trong 13 tuần kết thúc {_esc(fmt_date_vi(wk_end))}">{bars_html}</div>
        <div class="bar-legend">
          <span>{_esc(fmt_date_vi(snap['window_13w_start']))}</span>
          <span>13 tuần · {m['n_daru_13w']} bài</span>
          <span>{_esc(fmt_date_vi(wk_end))}</span>
        </div>
      </div>
    </section>

    {signed_block}

    <section class="card card-auto" id="ban-tin-tu-dong">
      <div class="eyebrow">Bản tin dữ liệu tự động (Không gắn chữ ký tác giả)</div>
      <h2>Tổng hợp định lượng từ tệp dữ liệu đã kiểm định</h2>
      <p>{_esc(nar_vi['p1_exec'])}</p>
      <p>{_esc(nar_vi['p2_sub_and_ledger'])}</p>
      <p>{_esc(nar_vi['p3_regime_context'])}</p>
      <p style="font-size:14.5px;color:#455e69;">{_esc(nar_vi['p4_method_guard'])}</p>
      <p style="margin-top:12px;">
        <a class="btn btn-sec" href="{base_path}#range-verifier">✓ Đối chiếu trên công cụ kiểm chứng</a>
        <a class="btn btn-sec" href="{base_path}#statutory-ledger">Xem {m['total_questions']} câu hỏi pháp lý ({m['open_questions']} mở: {_esc(open_ids_str)})</a>
        <a class="btn btn-sec" href="{base_path}du-lieu/">↓ Tải tệp CSV &amp; DOI v2.3.5</a>
      </p>
    </section>

    <div class="grid-2">
      <section class="card">
        <h3>Bảng số liệu 13 tuần tương ứng biểu đồ</h3>
        <div class="table-scroll">
          <table>
            <thead><tr><th>Tuần ISO</th><th class="num">Bài chính sách</th><th class="num">Bài bất định</th><th class="num">VN-DARU</th><th>Trạng thái</th></tr></thead>
            <tbody>{bars_tbl_rows}</tbody>
          </table>
        </div>
      </section>
      <section class="card">
        <h3>Phân rã 10 báo trong nước (tuần {_esc(wk_range_vi)})</h3>
        <div class="table-scroll">
          <table>
            <thead><tr><th>Đầu báo</th><th class="num">URL Sitemap</th><th class="num">Chính sách</th><th class="num">Bất định</th></tr></thead>
            <tbody>{outlets_rows}</tbody>
          </table>
        </div>
      </section>
    </div>
"""
        out_html_p = docs_dir / "ban-tin" / wk_start / "index.html"
        out_html_p.parent.mkdir(parents=True, exist_ok=True)
        out_html_p.write_text(
            _render_shell(
                title=title_s,
                description=desc_s,
                canonical_url=canon_u,
                og_image_url=og_u,
                base_path=base_path,
                gsc_token=gsc_token,
                json_ld_obj=ld_page,
                breadcrumb_html=f'<a href="{base_path}">VN-DARU</a> / <a href="{base_path}ban-tin/">Bản tin dữ liệu</a> / Kỳ {_esc(fmt_date_vi(close_mon))}',
                body_html=body,
                extra_js=_share_widget_js(),
            ),
            encoding="utf-8",
            newline="\n",
        )
        lastmod_d = note_vi["published_on"] if (note_vi and note_vi.get("published_on")) else close_mon
        sitemap_entries.append((canon_u, lastmod_d))

    # 2. Bulletin Archive (/ban-tin/ & /ban-tin/<year>/)
    def _render_archive_rows(snaps_list: list[dict[str, Any]]) -> str:
        rows_h = []
        for s in snaps_list:
            ws, we = s["week_start"], s["week_end"]
            cm = s.get("closing_monday_cycle") or (dt.date.fromisoformat(we) + dt.timedelta(days=1)).isoformat()
            mm = s["metrics"]
            has_n = ws in notes_by_week_vi
            rows_h.append(
                f"<tr>"
                f"<td><a href=\"{base_path}ban-tin/{ws}/\"><strong>Kỳ {fmt_date_vi(cm)}</strong></a><br/><small>Tuần {fmt_week_range_vi(ws, we)}</small></td>"
                f"<td class=\"num\"><strong>{fmt_num_vi(mm['ma13_daru'])}</strong></td>"
                f"<td class=\"num\">{fmt_num_vi(mm['pooled13_daru'])} <small>[{fmt_num_vi(mm['ci13_lo'])}; {fmt_num_vi(mm['ci13_hi'])}]</small></td>"
                f"<td class=\"num\">{mm['n_daru_stories']} / {mm['n_dara_stories']}</td>"
                f"<td class=\"num\">{mm['open_questions']} / {mm['total_questions']}</td>"
                f"<td>{'Có ghi chú ký tên' if has_n else 'Bản tin số tự động'}</td>"
                f"</tr>"
            )
        return "".join(rows_h)

    year_links_html = " ".join(
        f'<a class="btn btn-sec" href="{base_path}ban-tin/{yr}/">Lưu trữ năm {yr} ({len(arr)} kỳ)</a>'
        for yr, arr in sorted(periods_by_year.items(), reverse=True)
    )
    arch_body = f"""
    <section class="intro">
      <div class="eyebrow">Kho lưu trữ đường dẫn ổn định • Cập nhật sáng thứ Hai</div>
      <h1>Kho bản tin dữ liệu tuần VN-DARU</h1>
      <p class="lead">Mỗi kỳ công bố có đường dẫn tĩnh riêng để trích dẫn, đối chiếu lại phiên bản dữ liệu tại thời điểm xuất bản và tách bạch rõ giữa <strong>bản tin dữ liệu tự động</strong> với <strong>Ghi chú thứ Hai có chữ ký tác giả</strong>.</p>
      <div class="meta-line">
        {year_links_html}
        <a class="btn btn-sec" href="{base_path}reports/VN_DARU_Weekly_Report_Latest.pdf">↓ Bản PDF kỳ gần nhất (VI)</a>
        <a class="btn btn-sec" href="{base_path}reports/VN_DARU_Weekly_Report_Latest_EN.pdf">↓ Latest PDF (EN)</a>
        <a class="btn btn-sec" href="{base_path}feed.xml">Theo dõi qua Atom/RSS</a>
      </div>
    </section>
    <section class="card">
      <h2>Danh sách các kỳ đã phát hành</h2>
      <div class="table-scroll">
        <table>
          <thead><tr><th>Kỳ bản tin</th><th class="num">TB 13 tuần</th><th class="num">Gộp 13 tuần [Jeffreys 95%]</th><th class="num">Bài tuần (DARU/DARA)</th><th class="num">Câu hỏi mở</th><th>Loại nội dung</th></tr></thead>
          <tbody>{_render_archive_rows(snapshots)}</tbody>
        </table>
      </div>
      <p style="margin-top:12px;font-size:14px;color:#455e69;">Biên bản đính chính lưu trữ (20/12/2026): <a href="{base_path}reports/archive/errata/ERRATUM_2026-12-20_Archive_Ledger_and_Interval.md">ERRATUM_2026-12-20_Archive_Ledger_and_Interval.md</a>.</p>
    </section>
"""
    (docs_dir / "ban-tin" / "index.html").write_text(
        _render_shell(
            title="Kho lưu trữ bản tin dữ liệu tuần VN-DARU | Huỳnh Tấn Tới & Trần Thị Mỹ Hướng",
            description="Danh mục đường dẫn tĩnh từng kỳ của bản tin dữ liệu mở VN-DARU về bất định pháp lý tài sản số tại Việt Nam.",
            canonical_url=f"{site_base}ban-tin/",
            og_image_url=f"{site_base}assets/og-preview.png",
            base_path=base_path,
            gsc_token=gsc_token,
            json_ld_obj=None,
            breadcrumb_html=f'<a href="{base_path}">VN-DARU</a> / Kho bản tin dữ liệu',
            body_html=arch_body,
        ),
        encoding="utf-8",
        newline="\n",
    )
    sitemap_entries.append((f"{site_base}ban-tin/", latest_period_end))

    for yr, arr in periods_by_year.items():
        yr_canon = f"{site_base}ban-tin/{yr}/"
        yr_p = docs_dir / "ban-tin" / yr / "index.html"
        yr_p.parent.mkdir(parents=True, exist_ok=True)
        yr_body = f"""
    <section class="intro">
      <div class="eyebrow">Lưu trữ theo năm • {yr}</div>
      <h1>Bản tin dữ liệu tuần VN-DARU — Năm {yr}</h1>
      <p class="lead">Tổng hợp {len(arr)} kỳ bản tin dữ liệu đã khóa sổ trong năm {yr}.</p>
    </section>
    <section class="card">
      <div class="table-scroll">
        <table>
          <thead><tr><th>Kỳ bản tin</th><th class="num">TB 13 tuần</th><th class="num">Gộp 13 tuần [Jeffreys 95%]</th><th class="num">Bài tuần (DARU/DARA)</th><th class="num">Câu hỏi mở</th><th>Loại nội dung</th></tr></thead>
          <tbody>{_render_archive_rows(arr)}</tbody>
        </table>
      </div>
    </section>
"""
        yr_p.write_text(
            _render_shell(
                title=f"Lưu trữ bản tin VN-DARU năm {yr} | Dữ liệu mở tài sản số Việt Nam",
                description=f"Kho lưu trữ các kỳ bản tin dữ liệu tuần VN-DARU trong năm {yr}.",
                canonical_url=yr_canon,
                og_image_url=f"{site_base}assets/og-preview.png",
                base_path=base_path,
                gsc_token=gsc_token,
                json_ld_obj=None,
                breadcrumb_html=f'<a href="{base_path}">VN-DARU</a> / <a href="{base_path}ban-tin/">Bản tin dữ liệu</a> / Năm {yr}',
                body_html=yr_body,
            ),
            encoding="utf-8",
            newline="\n",
        )
        sitemap_entries.append((yr_canon, arr[0]["week_end"]))

    # 3. Dedicated Personal Brand Page: /VN-DARU-2/tac-gia/huynh-tan-toi/ and /VN-DARU-2/tac-gia/
    toi_notes = [n for n in approved_notes if n["author"]["id"] == "huynh-tan-toi" and n["language"] == "vi"]
    if toi_notes:
        toi_notes_html = (
            "<ul>"
            + "".join(
                f'<li><a href="{base_path}ban-tin/{_esc(n["week_start"])}/#ghi-chu-thu-hai"><strong>{_esc(n["title"])}</strong></a> '
                f'— Ký ngày {_esc(fmt_date_vi(n["published_on"]))} (kỳ tuần {_esc(fmt_week_range_vi(n["week_start"], n["week_end"]))})</li>'
                for n in toi_notes
            )
            + "</ul>"
        )
    else:
        toi_notes_html = (
            "<p style=\"color:#455e69;\">Chưa có Ghi chú thứ Hai nào được ký xuất bản. "
            "Các nhận định ngắn 100–200 chữ chỉ xuất hiện tại đây sau khi tác giả trực tiếp rà soát nguồn văn bản pháp lý, "
            "ghi ngày ký duyệt và hợp nhất qua GitHub Pull Request.</p>"
        )

    toi_canon = f"{site_base}tac-gia/huynh-tan-toi/"
    toi_ld = {
        "@context": "https://schema.org",
        "@type": "ProfilePage",
        "url": toi_canon,
        "mainEntity": {
            "@type": "Person",
            "name": toi["name_vi"],
            "alternateName": [toi["name_en"], toi["citation_name"]],
            "identifier": toi["orcid_url"],
            "sameAs": [toi["orcid_url"]],
            "email": f"mailto:{toi['email']}",
            "affiliation": {
                "@type": "Organization",
                "name": toi["affiliation_en"],
            },
            "url": toi_canon,
        },
    }
    toi_body = f"""
    <section class="intro">
      <div class="eyebrow">Hồ sơ tác giả học thuật &amp; Dữ liệu mở</div>
      <h1>{_esc(toi['name_vi'])} <small style="font-size:18px;color:#455e69;">({_esc(toi['name_en'])})</small></h1>
      <p class="lead">{_esc(toi['research_focus_vi'])}</p>
      <div class="meta-line">
        <span><strong>Đơn vị công tác:</strong> {_esc(toi['affiliation_vi'])}</span>
        <span>•</span>
        <span><strong>ORCID đã xác thực:</strong> <a href="{_esc(toi['orcid_url'])}" target="_blank" rel="noopener">{_esc(toi['orcid'])}</a></span>
        <span>•</span>
        <span><strong>Liên hệ học thuật:</strong> <a href="mailto:{_esc(toi['email'])}">{_esc(toi['email'])}</a></span>
      </div>
    </section>

    <div class="disclaimer">
      <strong>Miễn trừ đại diện tổ chức:</strong> {_esc(inst_disclaimer_vi)}
    </div>

    <div class="grid-2">
      <section class="card">
        <h2>Bộ dữ liệu nghiên cứu &amp; Ấn phẩm mở</h2>
        <ul>
          <li><strong>VN-DARU &amp; VN-DARA (Bản nghiên cứu cố định v2.3.5 · 308 tuần ISO, 2021–2026):</strong> Đồng tác giả cùng <a href="{base_path}tac-gia/#tran-thi-my-huong">Trần Thị Mỹ Hướng</a> (Tác giả liên hệ). Lưu trữ bất biến trên Zenodo: <a href="https://doi.org/10.5281/zenodo.24855725" target="_blank" rel="noopener">DOI: 10.5281/zenodo.24855725</a> (Concept DOI: <a href="https://doi.org/10.5281/zenodo.24855724" target="_blank" rel="noopener">10.5281/zenodo.24855724</a>).</li>
          <li><strong>Bảng 19 câu hỏi pháp lý cần theo dõi về tài sản số tại Việt Nam:</strong> Mã hóa thủ công độc lập truyền thông qua 16 văn bản quy phạm pháp luật (rà soát gần nhất: <code>{_esc(fmt_date_vi(pm.get('legal_ledger_vn_reviewed_date')))}</code>). <a href="{base_path}#statutory-ledger">Mở bảng theo dõi ↗</a></li>
          <li><strong>Tài liệu tóm tắt chính sách (Policy Brief Issue 01 · 2026H2):</strong> <a href="{base_path}downloads/VN_DARU_Policy_Brief_Issue01_2026H2.pdf">Bản tiếng Việt (PDF)</a> • <a href="{base_path}downloads/VN_DARU_Policy_Brief_Issue01_2026H2_EN.pdf">English Version (PDF)</a>.</li>
        </ul>
      </section>

      <section class="card">
        <h2>Chuẩn trích dẫn tên tác giả &amp; Hướng dẫn liên hệ</h2>
        <p>Khi trích dẫn học thuật theo chuẩn quốc tế (APA 7th, BibTeX, Chicago, RIS), tên tác giả được ghi theo bản công bố trên Zenodo là <strong><code>Huynh, T. T.</code></strong> (<code>Huynh, Tan Toi</code>):</p>
        <pre class="cite">Huynh, T. T., &amp; Tran, T. M. H. (2026). VN-DARU and VN-DARA: Weekly and Monthly Indices of Digital-Asset Regulatory Uncertainty and Regulatory Attention in Vietnam, 2021–2026 (Version 2.3.5) [Data set]. Zenodo. https://doi.org/10.5281/zenodo.24855725</pre>
        <p style="font-size:14.2px;color:#374f5d;margin-top:10px;">
          <strong>Hướng dẫn liên hệ:</strong> Trao đổi về mã nguồn, đối chiếu dữ liệu mở và ghi chú pháp lý có thể gửi tới <a href="mailto:{_esc(toi['email'])}">{_esc(toi['email'])}</a>; trao đổi chính thức về bản thảo học thuật với tác giả liên hệ gửi tới <a href="mailto:{_esc(huong['email'])}">{_esc(huong['email'])}</a> (Trần Thị Mỹ Hướng).
        </p>
      </section>
    </div>

    <section class="card card-signed" id="ghi-chu-da-ky">
      <div class="eyebrow">Nhật ký biên tập cá nhân</div>
      <h2>Danh sách Ghi chú thứ Hai đã ký bởi Huỳnh Tấn Tới</h2>
      {toi_notes_html}
    </section>
"""
    toi_p = docs_dir / "tac-gia" / "huynh-tan-toi" / "index.html"
    toi_p.parent.mkdir(parents=True, exist_ok=True)
    toi_p.write_text(
        _render_shell(
            title="Huỳnh Tấn Tới (Huynh Tan Toi) — Đồng tác giả VN-DARU | Hồ sơ học thuật & ORCID",
            description="Hồ sơ học thuật của Huỳnh Tấn Tới (ORCID 0009-0008-2542-6645), đồng tác giả bộ dữ liệu mở VN-DARU & VN-DARA đo lường bất định pháp lý về tài sản số tại Việt Nam.",
            canonical_url=toi_canon,
            og_image_url=f"{site_base}assets/og-preview.png",
            base_path=base_path,
            gsc_token=gsc_token,
            json_ld_obj=toi_ld,
            breadcrumb_html=f'<a href="{base_path}">VN-DARU</a> / <a href="{base_path}tac-gia/">Nhóm tác giả</a> / Huỳnh Tấn Tới',
            body_html=toi_body,
        ),
        encoding="utf-8",
        newline="\n",
    )
    sitemap_entries.append((toi_canon, "2026-12-20"))

    # Co-authors index page: /VN-DARU-2/tac-gia/
    authors_canon = f"{site_base}tac-gia/"
    authors_ld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "Person",
                "name": toi["name_vi"],
                "alternateName": toi["name_en"],
                "identifier": toi["orcid_url"],
                "url": toi_canon,
            },
            {
                "@type": "Person",
                "name": huong["name_vi"],
                "alternateName": huong["name_en"],
                "identifier": huong["orcid_url"],
                "url": f"{authors_canon}#tran-thi-my-huong",
            },
        ],
    }
    authors_body = f"""
    <section class="intro">
      <div class="eyebrow">Nhóm tác giả bộ dữ liệu mở VN-DARU &amp; VN-DARA</div>
      <h1>Đồng tác giả nghiên cứu &amp; Phân định trách nhiệm nội dung</h1>
      <p class="lead">Bộ dữ liệu mở VN-DARU &amp; VN-DARA (DOI: <a href="https://doi.org/10.5281/zenodo.24855725">10.5281/zenodo.24855725</a>) do hai đồng tác giả xây dựng, kiểm định chéo mẫu <code>N = 150</code> bài báo và rà soát thủ công bảng 19 câu hỏi pháp lý.</p>
    </section>
    <div class="disclaimer"><strong>Miễn trừ đại diện tổ chức:</strong> {_esc(inst_disclaimer_vi)}</div>
    <div class="grid-2">
      <section class="card" id="huynh-tan-toi">
        <div class="eyebrow">{_esc(toi['role_vi'])}</div>
        <h2><a href="{base_path}tac-gia/huynh-tan-toi/">{_esc(toi['name_vi'])}</a></h2>
        <p>{_esc(toi['affiliation_vi'])}</p>
        <p>ORCID: <a href="{_esc(toi['orcid_url'])}" target="_blank" rel="noopener">{_esc(toi['orcid'])}</a><br/>Email: <a href="mailto:{_esc(toi['email'])}">{_esc(toi['email'])}</a></p>
        <p>{_esc(toi['research_focus_vi'])}</p>
        <p><a class="btn" href="{base_path}tac-gia/huynh-tan-toi/">Xem hồ sơ học thuật &amp; Ghi chú đã ký →</a></p>
      </section>
      <section class="card" id="tran-thi-my-huong">
        <div class="eyebrow">{_esc(huong['role_vi'])}</div>
        <h2>{_esc(huong['name_vi'])}</h2>
        <p>{_esc(huong['affiliation_vi'])}</p>
        <p>ORCID: <a href="{_esc(huong['orcid_url'])}" target="_blank" rel="noopener">{_esc(huong['orcid'])}</a><br/>Email (Tác giả liên hệ): <a href="mailto:{_esc(huong['email'])}">{_esc(huong['email'])}</a></p>
        <p>{_esc(huong['research_focus_vi'])}</p>
      </section>
    </div>
"""
    (docs_dir / "tac-gia" / "index.html").write_text(
        _render_shell(
            title="Nhóm tác giả VN-DARU: Huỳnh Tấn Tới & Trần Thị Mỹ Hướng",
            description="Thông tin xác thực ORCID, đơn vị công tác và hướng dẫn liên hệ của hai đồng tác giả bộ dữ liệu mở VN-DARU: Huỳnh Tấn Tới và Trần Thị Mỹ Hướng.",
            canonical_url=authors_canon,
            og_image_url=f"{site_base}assets/og-preview.png",
            base_path=base_path,
            gsc_token=gsc_token,
            json_ld_obj=authors_ld,
            breadcrumb_html=f'<a href="{base_path}">VN-DARU</a> / Nhóm tác giả',
            body_html=authors_body,
        ),
        encoding="utf-8",
        newline="\n",
    )
    sitemap_entries.append((authors_canon, "2026-12-20"))

    # 4. Standalone Methodology Page: /VN-DARU-2/phuong-phap/
    meth_canon = f"{site_base}phuong-phap/"
    meth_body = f"""
    <section class="intro">
      <div class="eyebrow">Phương pháp luận, Giới hạn đo lường &amp; Quản trị phiên bản</div>
      <h1>Phương pháp xây dựng chỉ số VN-DARU và giới hạn diễn giải</h1>
      <p class="lead">Tài liệu tóm tắt quy trình đo lường từ 10 báo trong nước, phân biệt tiên nghiệm và hậu nghiệm Jeffreys, sai số bộ phân loại và chính sách tách biệt bản nghiên cứu cố định với dữ liệu tạm tính hàng tuần.</p>
      <div class="meta-line">
        <span class="badge">Phiên bản website: {_esc(portal_version)}</span>
        <span class="badge">Phiên bản dữ liệu cố định: v2.3.5 (308 tuần)</span>
        <span class="badge">Ngày rà soát pháp lý: {_esc(fmt_date_vi(pm.get('legal_ledger_vn_reviewed_date')))}</span>
      </div>
    </section>
    <div class="grid-2">
      <section class="card">
        <h2>1. Hai đại lượng 13 tuần &amp; Hậu nghiệm Jeffreys</h2>
        <p><strong>Bình quân điểm tuần 13 tuần</strong> (<code>ma13_daru</code>) là trung bình cộng không trọng số của 13 điểm tuần liên tiếp (tổng điểm tuần chia 13).</p>
        <p><strong>Chỉ số tỷ suất gộp 13 tuần</strong> (<code>pooled13_daru</code>) gộp tổng số bài được gắn nhãn nêu bất định chia cho tổng mẫu số đã ổn định của 13 tuần rồi quy chuẩn theo hằng số gốc <code>mu_rate_daru_per10k = 0,13019795</code> (mức trung bình 308 tuần gốc = <code>100,00</code>).</p>
        <p><strong>Khoảng hậu nghiệm Jeffreys 95%</strong> đi kèm chỉ số gộp: xuất phát từ <em>tiên nghiệm không thông tin Jeffreys</em> <code>Gamma(0,5; 0)</code> trên cường độ Poisson, suy ra <em>phân phối hậu nghiệm</em> <code>Gamma(Y + 0,5; scale = 1)</code> trên số đếm quan sát <code>Y</code>. Khi <code>Y = 0</code>, cận dưới được đặt bằng <code>0,00</code> theo quy ước biên và cận trên lấy phân vị <code>97,5%</code> của <code>Gamma(0,5; 1)</code>.</p>
      </section>
      <section class="card">
        <h2>2. Sai số phân loại &amp; Độ thưa tuần lẻ</h2>
        <p>Bộ phân loại vận hành hàng tuần là mô hình hồi quy logistic đa nhiệm hiệu chuẩn xác suất chạy cục bộ (không gọi LLM đám mây). Trên mẫu đối chứng phân tầng hai pha <code>N = 150</code> bài có gợi ý AI và được hai đồng tác giả trực tiếp chấm, phân xử: ước lượng precision đạt <code>0,555</code> và độ nhạy (recall) đạt <code>0,213</code> (khoảng bất định rộng <code>[0,09; 0,43]</code>). Không suy rộng con số này thành độ chính xác tuyệt đối của toàn bộ báo chí ngoài khung từ khóa.</p>
        <p>Chuỗi tuần có <code>152/308</code> tuần gốc bằng <code>0</code>; do đó người đọc nên ưu tiên bình quân 13 tuần, tháng hoặc quý thay vì suy diễn từ biến động tuần lẻ.</p>
      </section>
    </div>
    <section class="card">
      <h2>3. Tách biệt hai lớp dữ liệu &amp; Quy trình kiểm định tự động</h2>
      <p><strong>Lớp 1 — Bản nghiên cứu cố định <code>v2.3.5</code> (308 tuần, 04/01/2021 – 29/11/2026):</strong> Lưu trữ bất biến trên Zenodo (<a href="https://doi.org/10.5281/zenodo.24855725">10.5281/zenodo.24855725</a>), dùng mẫu số trung vị hai phía <code>±6</code> tuần (<code>VN_DARU</code>, <code>tot_10papers_stab</code>).</p>
      <p><strong>Lớp 2 — Dữ liệu tạm tính nối tiếp sáng thứ Hai:</strong> Chỉ chốt khi tuần ISO hoàn tất đủ 7 ngày và cả 10 nguồn sitemap vượt qua cổng kiểm định độ phủ, ghi riêng vào cột một phía <code>VN_DARU_Realtime_OneSided</code> và <code>tot_10papers_onesided</code> (để trống các cột hai phía của bản cố định).</p>
      <p><a class="btn" href="{base_path}#methodology">Xem chi tiết trên Trang chủ</a> <a class="btn btn-sec" href="{base_path}downloads/DATA_DICTIONARY.md">Từ điển biến số (Markdown)</a></p>
    </section>
"""
    meth_p = docs_dir / "phuong-phap" / "index.html"
    meth_p.parent.mkdir(parents=True, exist_ok=True)
    meth_p.write_text(
        _render_shell(
            title="Phương pháp xây dựng & Giới hạn đo lường chỉ số VN-DARU | Dữ liệu mở",
            description="Định nghĩa toán học, phân phối hậu nghiệm Jeffreys Gamma(Y + 0,5; 1), sai số bộ phân loại N=150 và chính sách quản lý phiên bản của chỉ số VN-DARU.",
            canonical_url=meth_canon,
            og_image_url=f"{site_base}assets/og-preview.png",
            base_path=base_path,
            gsc_token=gsc_token,
            json_ld_obj=None,
            breadcrumb_html=f'<a href="{base_path}">VN-DARU</a> / Phương pháp &amp; giới hạn',
            body_html=meth_body,
        ),
        encoding="utf-8",
        newline="\n",
    )
    sitemap_entries.append((meth_canon, "2026-12-20"))

    # 5. Standalone Verification Page: /VN-DARU-2/kiem-chung/
    ver_canon = f"{site_base}kiem-chung/"
    ver_body = f"""
    <section class="intro" id="range-verifier">
      <div class="eyebrow">Kiểm chứng độc lập &amp; Đối chiếu chéo</div>
      <h1>Bảng kiểm chứng chuẩn và công cụ truy xuất theo khoảng thời gian</h1>
      <p class="lead">Đối chiếu trực tiếp số liệu kỳ hiện tại (<code>{_esc(pm['period_end_monday'])}</code> → <code>{_esc(pm['period_end_sunday'])}</code>, tổng <code>{pm['n_weeks']}</code> tuần ISO) giữa tệp CSV nguồn, bản tin tự động và bảng câu hỏi pháp lý.</p>
    </section>
    <section class="card">
      <h2>Bảng đối chiếu các mốc chuẩn (tự động trích xuất từ CSV nguồn)</h2>
      <div class="table-scroll">
        <table>
          <thead><tr><th>Chỉ tiêu kiểm chứng</th><th>Giá trị hiện hành</th><th>Nguồn tệp đối chiếu</th></tr></thead>
          <tbody>
            <tr><td>Phạm vi chuỗi cập nhật</td><td><strong>{pm['n_weeks']} tuần ISO</strong> (308 tuần cố định v2.3.5 + {pm['n_appended_realtime_weeks']} tuần tạm tính; kết thúc {_esc(fmt_date_vi(pm['period_end_sunday']))})</td><td><code>VN_DARU_Weekly_Index.csv</code></td></tr>
            <tr><td>Tuần hoàn tất gần nhất ({_esc(fmt_week_range_vi(pm['period_end_monday'], pm['period_end_sunday']))})</td><td><code>{pm['latest_n_dara']}</code> bài viết về chính sách (VN-DARA <code>{_esc(fmt_num_vi(pm['latest_dara']))}</code>) • <code>{pm['latest_n_daru']}</code> bài nêu bất định (VN-DARU <code>{_esc(fmt_num_vi(pm['latest_bbd']))}</code>)</td><td><code>VN_DARU_10Papers_Panel.csv</code></td></tr>
            <tr><td>Bình quân điểm tuần 13 tuần ({_esc(fmt_week_range_vi(pm['period_13w_start_monday'], pm['period_end_sunday']))})</td><td><strong>{_esc(fmt_num_vi(pm['latest_13w_mean']))} điểm</strong> (tổng điểm 13 tuần chia 13; <code>{pm['latest_13w_n_daru']}</code> bài DARU / <code>{pm['latest_13w_n_dara']}</code> bài DARA)</td><td><code>VN_DARU_Weekly_Index.csv</code></td></tr>
            <tr><td>Chỉ số tỷ suất gộp 13 tuần &amp; Khoảng Jeffreys 95%</td><td><strong>{_esc(fmt_num_vi(pm['latest_13w_pooled']))} điểm</strong> • Khoảng hậu nghiệm 95%: <code>[{_esc(fmt_num_vi(pm['latest_13w_ci_lo']))}; {_esc(fmt_num_vi(pm['latest_13w_ci_hi']))}]</code></td><td><code>scripts/vndaru_stats.py</code></td></tr>
            <tr><td>Đỉnh lịch sử chuỗi quan sát</td><td><strong>{_esc(fmt_num_vi(pm['peak_bbd']))} điểm</strong> vào tuần <code>{_esc(pm['peak_week'])}</code> ({_esc(pm['peak_event_vi'] or 'không gắn sự kiện cố định')}; <code>n = {pm['peak_n_daru']}</code> bài)</td><td><code>VN_DARU_v23_Weekly_308wks.csv</code></td></tr>
            <tr><td>{pm['total_questions_now']} câu hỏi pháp lý cần theo dõi (rà soát {_esc(fmt_date_vi(pm['legal_ledger_vn_reviewed_date']))})</td><td><strong>{pm['open_questions_now']} câu còn mở</strong> (<code>{_esc(', '.join(pm['open_question_ids_now']))}</code>) • {pm['resolved_questions_now']} câu đã có quy định</td><td><code>tab_licensing_open_questions_ledger.csv</code></td></tr>
          </tbody>
        </table>
      </div>
      <p style="margin-top:14px;">
        <a class="btn" href="{base_path}#range-verifier">Mở công cụ chọn ngày / tuần tương tác trên Trang chủ →</a>
        <a class="btn btn-sec" href="{base_path}downloads/VN_DARU_Metadata.json">Xem VN_DARU_Metadata.json (SHA-256)</a>
      </p>
    </section>
"""
    ver_p = docs_dir / "kiem-chung" / "index.html"
    ver_p.parent.mkdir(parents=True, exist_ok=True)
    ver_p.write_text(
        _render_shell(
            title="Kiểm chứng số liệu VN-DARU & Đối chiếu mã băm SHA-256",
            description="Bảng đối chiếu độc lập số liệu chỉ số VN-DARU, khoảng hậu nghiệm Jeffreys 95%, bảng 10 báo và danh sách câu hỏi pháp lý còn mở.",
            canonical_url=ver_canon,
            og_image_url=f"{site_base}assets/og-preview.png",
            base_path=base_path,
            gsc_token=gsc_token,
            json_ld_obj=None,
            breadcrumb_html=f'<a href="{base_path}">VN-DARU</a> / Kiểm chứng số liệu',
            body_html=ver_body,
        ),
        encoding="utf-8",
        newline="\n",
    )
    sitemap_entries.append((ver_canon, latest_period_end))

    # 6. Standalone Data Catalog Page: /VN-DARU-2/du-lieu/ (Dataset schema strictly scoped to 308-week v2.3.5!)
    dl_canon = f"{site_base}du-lieu/"
    meta_full = json.loads((dl_dir / "VN_DARU_Metadata.json").read_text(encoding="utf-8"))
    key_files = [
        ("VN_DARU_v23_Weekly_308wks.csv", "Bản nghiên cứu cố định v2.3.5 (308 tuần, 04/01/2021 – 29/11/2026 — khớp DOI Zenodo)"),
        ("VN_DARU_Weekly_Index.csv", f"Chuỗi tuần cập nhật ({pm['n_weeks']} tuần: 308 tuần gốc + {pm['n_appended_realtime_weeks']} tuần tạm tính một phía)"),
        ("VN_DARU_v23_Monthly_2021_2026.csv", "Chuỗi chỉ số tháng cố định v2.3.5 (71 tháng, 01/2021 – 11/2026)"),
        ("VN_DARU_10Papers_Panel.csv", f"Bảng số đếm cấp đầu báo (10 báo trong nước × {pm['n_weeks']} tuần)"),
        ("VN_DARU_Article_Manifest_Public.csv", "Danh mục URL ứng viên & xác suất phân loại (không chứa tiêu đề/nội dung báo chí)"),
        ("VN_DARU_v23_Statutory_Ledger_19_Frozen.csv", "Bản cố định 19 câu hỏi pháp lý gắn với phát hành v2.3.5 (29/11/2026)"),
        ("tab_licensing_open_questions_ledger.csv", f"Bảng theo dõi {pm['total_questions_now']} câu hỏi pháp lý đang hiệu lực (rà soát {fmt_date_vi(pm['legal_ledger_vn_reviewed_date'])})"),
        ("DATA_DICTIONARY.md", "Từ điển biến số tiếng Việt (Markdown)"),
        ("DATA_DICTIONARY_EN.md", "English Data Dictionary (Markdown)"),
        ("VN_DARU_Citation.bib", "Tệp trích dẫn BibTeX"),
        ("VN_DARU_Citation.ris", "Tệp trích dẫn RIS"),
        ("CITATION.cff", "Citation File Format (CFF 1.2.0)"),
    ]
    f_map = {x["file"]: x for x in meta_full.get("files", [])}
    dl_rows_html = "".join(
        f"<tr><td><a href=\"{base_path}downloads/{_esc(fn)}\"><code>{_esc(fn)}</code></a></td>"
        f"<td>{_esc(desc)}</td>"
        f"<td class=\"num\">{fmt_int_vi(f_map[fn]['bytes']) if fn in f_map else '—'} B</td>"
        f"<td><code style=\"font-size:11.5px;word-break:break-all;\">{_esc(f_map[fn]['sha256']) if fn in f_map else '—'}</code></td></tr>"
        for fn, desc in key_files
        if fn in f_map
    )
    dataset_ld = {
        "@context": "https://schema.org",
        "@type": "Dataset",
        "name": "VN-DARU and VN-DARA: Weekly and Monthly Indices of Digital-Asset Regulatory Uncertainty and Regulatory Attention in Vietnam, 2021-2026 (Frozen Release v2.3.5, 308 ISO Weeks)",
        "description": "Frozen 308-week and 71-month news-based indices of domestic coverage of digital-asset regulatory uncertainty (VN-DARU) and regulatory attention (VN-DARA) in Vietnam (2021-01-04 to 2026-11-29), built from ten national newspapers, with a 19-question statutory ledger.",
        "version": "2.3.5",
        "identifier": "https://doi.org/10.5281/zenodo.24855725",
        "sameAs": "https://zenodo.org/records/24855725",
        "isPartOf": "https://doi.org/10.5281/zenodo.24855724",
        "url": dl_canon,
        "license": "https://creativecommons.org/licenses/by/4.0/",
        "temporalCoverage": "2021-01-04/2026-11-29",
        "spatialCoverage": "Vietnam",
        "creator": [
            {"@type": "Person", "name": "Huynh Tan Toi", "identifier": toi["orcid_url"]},
            {"@type": "Person", "name": "Tran Thi My Huong", "identifier": huong["orcid_url"]},
        ],
        "distribution": [
            {
                "@type": "DataDownload",
                "name": "Frozen 308-Week Weekly Index CSV (v2.3.5)",
                "encodingFormat": "text/csv",
                "contentUrl": f"{site_base}downloads/VN_DARU_v23_Weekly_308wks.csv",
            },
            {
                "@type": "DataDownload",
                "name": "Frozen 19-Question Statutory Ledger CSV (v2.3.5)",
                "encodingFormat": "text/csv",
                "contentUrl": f"{site_base}downloads/VN_DARU_v23_Statutory_Ledger_19_Frozen.csv",
            },
        ],
    }
    dl_body = f"""
    <section class="intro">
      <div class="eyebrow">Danh mục dữ liệu mở CC BY 4.0 • Kiểm tra SHA-256 tự động</div>
      <h1>Tải dữ liệu mở VN-DARU, DOI Zenodo v2.3.5 và cách trích dẫn</h1>
      <p class="lead">Tách biệt rõ các tệp thuộc <strong>bản nghiên cứu cố định v2.3.5</strong> (308 tuần, khớp DOI <code>10.5281/zenodo.24855725</code>) với các tệp <strong>dữ liệu tạm tính cập nhật sáng thứ Hai</strong>.</p>
    </section>
    <section class="card">
      <h2>Danh mục tệp chính và mã băm SHA-256</h2>
      <div class="table-scroll">
        <table>
          <thead><tr><th>Tệp dữ liệu</th><th>Mô tả phạm vi</th><th class="num">Dung lượng</th><th>Mã băm SHA-256</th></tr></thead>
          <tbody>{dl_rows_html}</tbody>
        </table>
      </div>
    </section>
    <section class="card">
      <h2>Chuẩn trích dẫn học thuật (APA 7th)</h2>
      <pre class="cite">Huynh, T. T., &amp; Tran, T. M. H. (2026). VN-DARU and VN-DARA: Weekly and Monthly Indices of Digital-Asset Regulatory Uncertainty and Regulatory Attention in Vietnam, 2021–2026 (Version 2.3.5) [Data set]. Zenodo. https://doi.org/10.5281/zenodo.24855725 (Concept DOI: https://doi.org/10.5281/zenodo.24855724)</pre>
    </section>
"""
    dl_p = docs_dir / "du-lieu" / "index.html"
    dl_p.parent.mkdir(parents=True, exist_ok=True)
    dl_p.write_text(
        _render_shell(
            title="Danh mục dữ liệu mở VN-DARU (CSV, SHA-256 & DOI Zenodo v2.3.5)",
            description="Tải trực tiếp bộ dữ liệu mở VN-DARU & VN-DARA (bản nghiên cứu cố định v2.3.5 308 tuần và bản cập nhật hàng tuần), từ điển biến số và trích dẫn BibTeX/RIS.",
            canonical_url=dl_canon,
            og_image_url=f"{site_base}assets/og-preview.png",
            base_path=base_path,
            gsc_token=gsc_token,
            json_ld_obj=dataset_ld,
            breadcrumb_html=f'<a href="{base_path}">VN-DARU</a> / Danh mục dữ liệu &amp; DOI',
            body_html=dl_body,
        ),
        encoding="utf-8",
        newline="\n",
    )
    sitemap_entries.append((dl_canon, latest_period_end))

    # 7. Extended Research Page: /VN-DARU-2/nghien-cuu-mo-rong/
    ext_canon = f"{site_base}nghien-cuu-mo-rong/"
    asean_rows_h = "".join(
        f"<tr><td><strong>{_esc(r['jurisdiction_name'])}</strong><br/><small>{_esc(r['primary_regulator'])}</small></td>"
        f"<td>{_esc(r['min_capital_rule'])}</td>"
        f"<td>{_esc(r['client_custody_segregation'])}</td>"
        f"<td>{_esc(r['tax_and_travel_rule'])}</td>"
        f"<td><small>{_esc(r['last_checked_date'])}</small></td></tr>"
        for r in portal_bundle.get("asean_capital_7", [])
    )
    ext_body = f"""
    <section class="intro">
      <div class="eyebrow">Nghiên cứu mở rộng &amp; Bảng đối chiếu phụ trợ</div>
      <h1>Đối chiếu vốn điều lệ 85 doanh nghiệp niêm yết &amp; Bảng pháp lý so sánh ASEAN – EU MiCA</h1>
      <p class="lead">Hai hợp phần nghiên cứu phụ trợ đi kèm dự án VN-DARU: (1) phép minh họa giả định quy mô vốn điều lệ quý 3/2024 của 85 doanh nghiệp niêm yết và (2) bảng đối chiếu quy định pháp lý thí điểm tại 6 quốc gia ASEAN và EU MiCA.</p>
    </section>
    <div class="disclaimer">
      <strong>Lưu ý phạm vi &amp; bản quyền:</strong> Số liệu tóm tắt BCTC quý 3/2024 thuộc nguồn công bố công khai qua bên thứ ba (không cấp lại giấy phép CC BY 4.0); nội dung chỉ phục vụ đối chiếu học thuật, không phải tư vấn đầu tư hay khuyến nghị cổ phiếu.
    </div>
    <section class="card">
      <h2>1. Minh họa giả định quy mô vốn điều lệ 85 doanh nghiệp niêm yết (2024Q3)</h2>
      <p>Trong 67 doanh nghiệp thuộc ba ngành ngân hàng (27), chứng khoán (28) và công nghệ (12), có <strong>24/67 đơn vị (35,8%)</strong> có vốn điều lệ công ty mẹ từ 10.000 tỷ đồng trở lên và có lãi 4 quý gần nhất (trong đó có 3/28 công ty chứng khoán). Lưu ý Điều 8 Nghị quyết 05/2025/NQ-CP yêu cầu thành lập pháp nhân vận hành sàn riêng đáp ứng cơ cấu cổ đông tổ chức.</p>
      <p><a class="btn" href="{base_path}#firm-simulator">Mở bộ mô phỏng tương tác 85 doanh nghiệp →</a> <a class="btn btn-sec" href="{base_path}downloads/tab_b3_v22_firm_consortium_dossiers_85.csv">↓ Tải CSV 85 DN</a></p>
    </section>
    <section class="card">
      <h2>2. Bảng đối chiếu quy định pháp lý thí điểm ASEAN &amp; EU MiCA (7 khu vực)</h2>
      <div class="table-scroll">
        <table>
          <thead><tr><th>Khu vực &amp; Cơ quan</th><th>Vốn tối thiểu</th><th>Tách biệt tài sản lưu ký</th><th>Thuế &amp; Travel Rule</th><th>Kiểm tra</th></tr></thead>
          <tbody>{asean_rows_h}</tbody>
        </table>
      </div>
      <p style="margin-top:12px;"><a class="btn btn-sec" href="{base_path}#asean-mica">Mở bảng tương tác đầy đủ trên Trang chủ →</a></p>
    </section>
"""
    ext_p = docs_dir / "nghien-cuu-mo-rong" / "index.html"
    ext_p.parent.mkdir(parents=True, exist_ok=True)
    ext_p.write_text(
        _render_shell(
            title="Nghiên cứu mở rộng VN-DARU: 85 Doanh nghiệp niêm yết & Đối chiếu pháp lý ASEAN – MiCA",
            description="Phép đối chiếu giả định vốn điều lệ quý 3/2024 của 85 doanh nghiệp niêm yết và bảng so sánh quy định vốn, lưu ký, thuế tài sản mã hóa tại 6 nước ASEAN và EU MiCA.",
            canonical_url=ext_canon,
            og_image_url=f"{site_base}assets/og-preview.png",
            base_path=base_path,
            gsc_token=gsc_token,
            json_ld_obj=None,
            breadcrumb_html=f'<a href="{base_path}">VN-DARU</a> / Nghiên cứu mở rộng',
            body_html=ext_body,
        ),
        encoding="utf-8",
        newline="\n",
    )
    sitemap_entries.append((ext_canon, "2026-12-11"))

    # 8. Write canonical docs/sitemap.xml (approved canonical URLs only, zero drafts, zero query params)
    seen_locs: set[str] = set()
    sm_lines = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for loc_u, lmod in sitemap_entries:
        if loc_u in seen_locs:
            continue
        seen_locs.add(loc_u)
        sm_lines.append(f"  <url><loc>{_esc(loc_u)}</loc><lastmod>{_esc(lmod)}</lastmod></url>")
    sm_lines.append("</urlset>\n")
    (docs_dir / "sitemap.xml").write_text("\n".join(sm_lines), encoding="utf-8", newline="\n")

    # 9. Write Atom 1.0 docs/feed.xml (approved period bulletins + signed notes only)
    feed_updated = f"{latest_period_end}T08:00:00+07:00"
    entry_blocks: list[str] = []
    for snap in snapshots[:20]:
        ws, we = snap["week_start"], snap["week_end"]
        cm = snap.get("closing_monday_cycle") or (dt.date.fromisoformat(we) + dt.timedelta(days=1)).isoformat()
        mm = snap["metrics"]
        eu = f"{site_base}ban-tin/{ws}/"
        note_v = notes_by_week_vi.get(ws)
        e_title = (
            f"VN-DARU Kỳ {fmt_date_vi(cm)} + Ghi chú: {note_v['title']}"
            if note_v
            else f"Bản tin dữ liệu VN-DARU kỳ {fmt_date_vi(cm)} (tuần {fmt_week_range_vi(ws, we)}): bình quân 13 tuần {fmt_num_vi(mm['ma13_daru'])} điểm"
        )
        e_sum = snap["narrative"]["vi"]["lead_brief"]
        if note_v:
            e_sum = f"[Ghi chú đã ký — {note_v['author']['name_vi']}]: {note_v['excerpt']} | {e_sum}"
        upd_iso = f"{(note_v['published_on'] if (note_v and note_v.get('published_on')) else cm)}T08:00:00+07:00"
        entry_blocks.append(
            f"""  <entry>
    <id>{_esc(eu)}</id>
    <title>{_esc(e_title)}</title>
    <link href="{_esc(eu)}" rel="alternate" />
    <updated>{_esc(upd_iso)}</updated>
    <author><name>{_esc(note_v['author']['name_vi'] if note_v else 'Hệ thống dữ liệu mở VN-DARU (Huỳnh Tấn Tới & Trần Thị Mỹ Hướng)')}</name></author>
    <summary>{_esc(e_sum)}</summary>
  </entry>"""
        )

    feed_xml = f"""<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom" xml:lang="vi">
  <id>{_esc(site_base)}</id>
  <title>VN-DARU — Chỉ số bất định pháp lý về tài sản số tại Việt Nam</title>
  <subtitle>Bản tin dữ liệu tuần tự động và Ghi chú thứ Hai có chữ ký tác giả (Huỳnh Tấn Tới &amp; Trần Thị Mỹ Hướng)</subtitle>
  <link href="{_esc(site_base)}feed.xml" rel="self" type="application/atom+xml" />
  <link href="{_esc(site_base)}" rel="alternate" type="text/html" />
  <updated>{_esc(feed_updated)}</updated>
  <rights>CC BY 4.0 — Huỳnh Tấn Tới &amp; Trần Thị Mỹ Hướng (DOI: 10.5281/zenodo.24855725)</rights>
{chr(10).join(entry_blocks)}
</feed>
"""
    (docs_dir / "feed.xml").write_text(feed_xml, encoding="utf-8", newline="\n")

    return {
        "n_period_pages": len(snapshots),
        "n_sitemap_urls": len(seen_locs),
    }


def main() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    res = build_all_static_pages(repo_root)
    print(f"[OK] Built static subpages ({res['n_period_pages']} period permalinks), author pages, feed.xml & sitemap.xml ({res['n_sitemap_urls']} canonical URLs).")


if __name__ == "__main__":
    main()
