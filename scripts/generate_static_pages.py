# -*- coding: utf-8 -*-
"""
VN-DARU Static Permalink, Author Brand, Sitemap & Atom Feed Generator
---------------------------------------------------------------------
Generates zero-JS-readable static HTML pages and discovery feeds strictly under
`site_origin + base_path` (`https://vhm43564h.github.io/VN-DARU-2/`):
  - `docs/ban-tin/<week_start>/index.html`: 1-minute weekly bulletin permalink
  - `docs/ban-tin/index.html` & `docs/ban-tin/<year>/index.html`: weekly archives
  - `docs/tac-gia/index.html` & `docs/tac-gia/huynh-tan-toi/index.html`: author profiles
  - `docs/phuong-phap/index.html`: methodology, two 13-week quantities, classifier limits, downloads guide
  - `docs/kiem-chung/index.html`: independent verification benchmarks
  - `docs/du-lieu/index.html`: open data catalog, collapsible SHA-256 verification, APA citation
  - `docs/nghien-cuu-mo-rong/index.html`: 85 listed firms & ASEAN–EU MiCA statutory comparison
  - `docs/sitemap.xml` & `docs/feed.xml`: canonical approved URLs only, zero drafts
"""

from __future__ import annotations

import datetime as dt
import html
import json
from pathlib import Path
from typing import Any

from content_guards import load_legal_watch
from editorial_vi import (
    fmt_date_natural_vi,
    fmt_span_from_to_vi,
    fmt_week_natural_vi,
    load_editorial_vi,
)
from notes_engine import load_notes_catalog
from vndaru_stats import fmt_int_vi, fmt_num_vi


ERRATA_WEEKS = {"2026-11-23", "2026-11-30", "2026-12-07"}
LEGAL_ERRATUM_REL_HREF = "reports/archive/errata/ERRATUM_2026-12-20_Legal_Ledger_Q14b.md"
ERRATUM_DATE_VI = "20/12/2026"
ERRATUM_REL_HREF = "reports/archive/errata/ERRATUM_2026-12-20_Archive_Ledger_and_Interval.md"


def _esc(val: Any) -> str:
    return html.escape(str(val if val is not None else ""), quote=True)


def _shared_subpage_css() -> str:
    return """
*{box-sizing:border-box}
html{scroll-behavior:smooth;scroll-padding-top:24px}
body{margin:0;color:#122f48;background:#faf9f5;font:16.5px/1.62 'Segoe UI',-apple-system,BlinkMacSystemFont,Roboto,Arial,sans-serif;-webkit-font-smoothing:antialiased}
a{color:#006859;text-underline-offset:3px}
a:hover{color:#a04120}
a:focus-visible,button:focus-visible,select:focus-visible,textarea:focus-visible,summary:focus-visible{outline:3px solid #dd8a49;outline-offset:2px}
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
h1,h2,h3{font-family:'Times New Roman',Georgia,serif;font-weight:normal;line-height:1.25;color:#102e49;margin:0}
h1{font-size:clamp(27px,3.2vw,40px);letter-spacing:-.3px;margin-top:6px}
h2{font-size:clamp(21px,2.2vw,27px);margin:0 0 12px}
h3{font-size:19px;margin:0 0 8px}
.eyebrow{color:#006957;font-weight:700;letter-spacing:.4px;font-size:13px}
.lead{color:#233d4d;margin:12px 0 8px;max-width:78ch}
.meta-line{font-size:14.2px;color:#455e69;display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin-top:10px}
.badge{display:inline-block;padding:2px 10px;border-radius:999px;font-size:12.2px;font-weight:700;background:#e1f0ec;color:#005f53;border:1px solid #b5d5cc}
.badge-warn{background:#fef3c7;color:#92400e;border-color:#fcd34d}
.stats-band{border-top:3px solid #0b7062;border-bottom:1px solid #c9d7d3;background:#e9f3ef;display:grid;grid-template-columns:1fr 1.1fr;padding:22px 26px;gap:28px;align-items:center;margin:20px 0}
.big-score{font:normal 56px/1.08 Georgia,serif;color:#005f53;letter-spacing:-1.2px;font-variant-numeric:tabular-nums}
.big-score small{font:600 16px 'Segoe UI',sans-serif;letter-spacing:0;color:#374f5d}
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
.illus-box{background:#f3f8f6;border:1px solid #c4d7d1;border-left:4px solid #006859;border-radius:7px;padding:15px 18px;margin:14px 0}
.illus-box p{margin:8px 0}
.grid-2{display:grid;grid-template-columns:1fr 1fr;gap:20px}
.table-scroll{overflow-x:auto;margin-top:10px}
table{width:100%;border-collapse:collapse;font-size:14px;font-variant-numeric:tabular-nums;background:#fff}
th,td{padding:8px 10px;border-bottom:1px solid #dfe7e7;text-align:left;vertical-align:top}
th{background:#eff5f3;color:#102e49;font-weight:700;white-space:nowrap}
.num{text-align:right}
.share-box{background:#eff5f3;border:1px solid #c4d7d1;border-radius:8px;padding:14px 18px;margin:18px 0;display:flex;flex-wrap:wrap;gap:10px;align-items:center;justify-content:space-between}
.copy-fallback{width:100%;margin-top:10px;padding-top:10px;border-top:1px dashed #9bb3b0}
.copy-fallback p{margin:0 0 6px;font-size:13.5px;color:#92400e;font-weight:600}
.copy-fallback textarea{width:100%;min-height:66px;padding:8px 10px;border-radius:6px;border:1px solid #9bb3b0;font:13.2px/1.45 'Segoe UI',sans-serif;background:#fff;color:#102e49}
.btn{display:inline-flex;align-items:center;justify-content:center;gap:6px;min-height:44px;padding:8px 15px;border-radius:6px;font:600 14px 'Segoe UI',sans-serif;cursor:pointer;text-decoration:none;border:1px solid #006859;background:#006859;color:#fff}
.btn:hover{background:#005246;color:#fff}
.btn-sec{background:#fff;color:#102e49;border-color:#9bb3b0}
.btn-sec:hover{background:#e9f3ef;color:#102e49}
select.utm-sel{min-height:44px;padding:6px 10px;border-radius:6px;border:1px solid #9bb3b0;font:13.5px 'Segoe UI',sans-serif;background:#fff;color:#102e49}
pre.cite{background:#102e49;color:#f1f5f9;padding:13px 15px;border-radius:7px;overflow-x:auto;white-space:pre-wrap;font-size:13px;line-height:1.5}
details.fold{margin-top:12px;border:1px solid #d5dede;border-radius:7px;padding:10px 14px;background:#f8fbfa}
details.fold summary{cursor:pointer;font-weight:600;color:#006859;font-size:14.5px;min-height:36px;display:flex;align-items:center}
.delta-line{font-size:16.5px;font-weight:700;color:#102e49;margin:8px 0 4px}
.reason-short{font-size:15px;color:#233d4d;margin:4px 0 10px}
.change-pair{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin:12px 0}
.change-pair-box{background:#fff;border:1px solid #c4d7d1;border-radius:7px;padding:12px 14px;font-size:14.5px}
.change-pair-role{font-size:12.2px;font-weight:700;text-transform:uppercase;letter-spacing:.04em;color:#455e69;margin-bottom:4px}
.next-q-card{background:#fff8e7;border:1px solid #e5dec6;border-left:4px solid #8a6116}
.next-q-card .eyebrow{color:#76520a}
.followup-box{background:#f2f8f6;border:1px solid #c4d7d1;border-left:4px solid #006859;border-radius:7px;padding:13px 16px;margin:0 0 16px}
.period-nav{display:flex;flex-wrap:wrap;gap:10px;align-items:center;justify-content:space-between;background:#f3f7f6;border:1px solid #c9d7d3;border-radius:8px;padding:14px 18px;margin:20px 0}
.follow-card{background:#f4f9f7;border:1px solid #bfd4ce}
.follow-card summary.btn{list-style:none}
.follow-card summary.btn::-webkit-details-marker{display:none}
.follow-panel{margin-top:14px;padding-top:14px;border-top:1px solid #c9d7d3}
.feed-url-code{display:inline-block;padding:5px 9px;background:#fff;border:1px solid #bfd4ce;border-radius:5px;font-size:13px;word-break:break-all}
.copy-fallback input[type=text]{width:100%;min-height:42px;padding:8px 10px;border-radius:6px;border:1px solid #9bb3b0;font:13.5px 'Segoe UI',sans-serif;background:#fff;color:#102e49}
.sig-filter-bar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:8px 0 10px}
.sig-filter-btn{min-height:40px;padding:6px 12px;border-radius:6px;border:1px solid #9bb3b0;background:#fff;color:#102e49;font:600 13.2px 'Segoe UI',sans-serif;cursor:pointer}
.sig-filter-btn[aria-pressed="true"]{background:#006859;border-color:#006859;color:#fff}
.latest-note-link{margin:12px 0;font-size:14.2px;color:#374f5d}
footer.sub-foot{border-top:1px solid #ccd5d6;padding:22px 0 32px;margin-top:32px;font-size:14px;color:#455e69}
footer.sub-foot nav{display:flex;flex-wrap:wrap;gap:14px;margin-bottom:10px}
@media(max-width:760px){
  html,body{overflow-x:hidden;max-width:100%}
  body{font-size:15.5px}
  .brand-lnk em{display:none}
  .stats-band,.grid-2,.change-pair{grid-template-columns:1fr}
  .stats-band{padding:16px}
  .big-score{font-size:44px}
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
    footer_disclaimer_vi: str,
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
    feed_url = (
        canonical_url.split(base_path, 1)[0] + base_path + "feed.xml"
        if base_path in canonical_url
        else f"{base_path}feed.xml"
    )
    raw_shell = f"""<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  {gsc_meta}<title>{_esc(title)}</title>
  <meta name="description" content="{_esc(description)}" />
  <link rel="canonical" href="{_esc(canonical_url)}" />
  <link rel="alternate" type="application/atom+xml" title="VN-DARU — Bản tin theo tuần (Atom)" href="{_esc(feed_url)}" />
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
        <a href="{base_path}kiem-chung/">Tra cứu</a>
        <a href="{base_path}du-lieu/">Tải dữ liệu</a>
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
        <a href="{base_path}ban-tin/">Bản tin theo tuần</a>
        <a href="{base_path}tac-gia/">Nhóm tác giả</a>
        <a href="{base_path}tac-gia/huynh-tan-toi/">Huỳnh Tấn Tới</a>
        <a href="{base_path}phuong-phap/">Phương pháp</a>
        <a href="{base_path}kiem-chung/">Đối chiếu số liệu</a>
        <a href="{base_path}du-lieu/">Tải dữ liệu và trích dẫn</a>
        <a href="{base_path}nghien-cuu-mo-rong/">Nghiên cứu mở rộng</a>
        <a href="{base_path}sitemap.xml">Sitemap</a>
        <a href="{base_path}feed.xml">Feed XML</a>
      </nav>
      <p>Nguồn dữ liệu: <strong>Huỳnh Tấn Tới</strong> và <strong>Trần Thị Mỹ Hướng</strong> (Tác giả liên hệ). Nhóm tác giả công bố bộ chỉ số chính và bảng câu hỏi pháp lý theo giấy phép <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a> (bản cố định <a href="https://doi.org/10.5281/zenodo.24855725">v2.3.5 · DOI: 10.5281/zenodo.24855725</a>). Khi sử dụng lại, vui lòng ghi nguồn.</p>
      <p>{_esc(footer_disclaimer_vi)}</p>
    </footer>
  </main>
  {extra_js}
</body>
</html>
"""
    return "\n".join(ln.rstrip() for ln in raw_shell.splitlines()) + "\n"


def _share_widget_js(*, analytics_enabled: bool = False, period_week: str = "") -> str:
    analytics_js = "true" if analytics_enabled else "false"
    wk_js = json.dumps(str(period_week or ""), ensure_ascii=False)
    return f"""<script>
var VNDARU_SUBPAGE_ANALYTICS = {analytics_js};
var VNDARU_SUBPAGE_WEEK = {wk_js};
function trackSubpageEvent(eventName, locationName) {{
  if (!VNDARU_SUBPAGE_ANALYTICS) return;
  if (typeof window.vndaruCustomAnalyticsSink === 'function') {{
    try {{
      window.vndaruCustomAnalyticsSink(String(eventName), {{ week: VNDARU_SUBPAGE_WEEK, location: String(locationName || 'bulletin_page') }});
    }} catch (_) {{}}
  }}
}}
function buildPeriodShareUrl(baseUrl) {{
  var sel = document.getElementById('utmChannelSelect');
  var ch = sel ? sel.value : '';
  if (!ch) return baseUrl;
  var sep = baseUrl.indexOf('?') >= 0 ? '&' : '?';
  return baseUrl + sep + 'utm_source=' + encodeURIComponent(ch) + '&utm_medium=academic_share&utm_campaign=vndaru_weekly';
}}
function showSubpageCopyFallback(textVal) {{
  var wrap = document.getElementById('shareCopyFallback');
  var inp = document.getElementById('shareCopyFallbackInput');
  if (wrap && inp) {{
    wrap.style.display = 'block';
    inp.value = textVal;
    inp.focus();
    inp.select();
  }}
}}
function writeSubpageClipboard(textVal, btn, okMsg) {{
  var wrap = document.getElementById('shareCopyFallback');
  if (wrap) wrap.style.display = 'none';
  if (!navigator.clipboard || !navigator.clipboard.writeText) {{
    showSubpageCopyFallback(textVal);
    return;
  }}
  navigator.clipboard.writeText(textVal).then(function() {{
    var old = btn.textContent;
    btn.textContent = okMsg;
    setTimeout(function(){{ btn.textContent = old; }}, 1900);
  }}).catch(function() {{
    showSubpageCopyFallback(textVal);
  }});
}}
function copyPeriodLink(baseUrl, btn) {{
  writeSubpageClipboard(buildPeriodShareUrl(baseUrl), btn, 'Đã sao chép liên kết.');
}}
function copyPeriodDraft(draftPrefix, baseUrl, btn) {{
  var u = buildPeriodShareUrl(baseUrl);
  writeSubpageClipboard(draftPrefix + ' ' + u, btn, 'Đã sao chép kết quả.');
}}
function copySubpageFeedUrl(feedUrl, btn) {{
  var fb = document.getElementById('subpageFeedFallback');
  var inp = document.getElementById('subpageFeedFallbackInput');
  if (fb) fb.style.display = 'none';
  function showFb() {{
    if (fb && inp) {{
      fb.style.display = 'block';
      inp.value = feedUrl;
      inp.focus();
      inp.select();
    }}
  }}
  if (!navigator.clipboard || typeof navigator.clipboard.writeText !== 'function') {{
    showFb();
    return;
  }}
  navigator.clipboard.writeText(feedUrl).then(function() {{
    trackSubpageEvent('copy_weekly_feed', 'bulletin_follow_box');
    var old = btn.textContent;
    btn.textContent = 'Đã sao chép địa chỉ RSS/Atom.';
    setTimeout(function(){{ btn.textContent = old; }}, 2000);
  }}).catch(function() {{
    showFb();
  }});
}}
function filterSubpageSignals(mode, btn) {{
  var wrap = document.getElementById('bai-bao-doi-chieu');
  if (!wrap) return;
  wrap.querySelectorAll('.sig-filter-btn').forEach(function(b) {{
    b.setAttribute('aria-pressed', b === btn ? 'true' : 'false');
  }});
  wrap.querySelectorAll('tbody tr[data-dara]').forEach(function(tr) {{
    if (mode === 'dara') {{
      tr.hidden = tr.getAttribute('data-dara') !== '1';
    }} else {{
      tr.hidden = false;
    }}
  }});
}}
document.addEventListener('DOMContentLoaded', function() {{
  var chgDet = document.getElementById('changeDetails');
  if (chgDet) {{
    chgDet.addEventListener('toggle', function() {{
      if (chgDet.open) trackSubpageEvent('open_change_explanation', 'bulletin_change_details');
    }});
  }}
  var lastQ = document.querySelector('#lastQuestionAnswer a');
  if (lastQ) {{
    lastQ.addEventListener('click', function() {{
      trackSubpageEvent('open_previous_answer', 'bulletin_followup');
    }});
  }}
  document.querySelectorAll('a[data-track-next-period="1"]').forEach(function(a) {{
    a.addEventListener('click', function() {{
      trackSubpageEvent('open_next_period', a.getAttribute('data-track-loc') || 'period_nav');
    }});
  }});
}});
</script>"""


def _render_follow_weekly_card(
    *,
    site_base: str,
    base_path: str,
    is_latest: bool,
    next_scheduled_monday: str | None = None,
) -> str:
    feed_u = f"{site_base}feed.xml"
    ics_block = ""
    if is_latest and next_scheduled_monday:
        next_mon_vi = fmt_date_natural_vi(next_scheduled_monday)
        ics_block = f"""
          <p style="margin:12px 0 0;font-size:13.8px;color:#374f5d;">
            <a class="btn btn-sec" href="{base_path}data/vn-daru-monday-reminder.ics" download="vn-daru-thu-hai.ics">Thêm lịch nhắc (.ics)</a>
            <span style="display:block;margin-top:6px;">Lịch nhắc đọc một lần lúc 09:00 sáng thứ Hai, <strong>{_esc(next_mon_vi)}</strong> (giờ Việt Nam). Đây là lịch nhắc đọc, không cam kết giờ dữ liệu sẵn sàng và không yêu cầu tài khoản.</span>
          </p>"""
    return f"""
    <section class="card follow-card" id="followWeekly" aria-label="Theo dõi bản tin thứ Hai">
      <details class="follow-details">
        <summary class="btn">Theo dõi bản tin thứ Hai</summary>
        <div class="follow-panel">
          <p style="margin:0 0 10px;">Bản tin mới dự kiến cập nhật vào sáng thứ Hai hằng tuần trên trang tĩnh GitHub Pages (không thu thập email hay cài công cụ theo dõi):</p>
          <div style="display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin-bottom:10px;">
            <a class="btn btn-sec" href="{base_path}ban-tin/">Xem các kỳ đã đăng</a>
            <button type="button" class="btn" onclick="copySubpageFeedUrl('{_esc(feed_u)}', this)">Sao chép địa chỉ nhận tin qua RSS/Atom</button>
          </div>
          <p style="margin:0;font-size:14px;color:#233d4d;">Dán liên kết này vào ứng dụng đọc tin để nhận bản mới: <code class="feed-url-code">{_esc(feed_u)}</code></p>
          <div id="subpageFeedFallback" class="copy-fallback" style="display:none;">
            <p>Trình duyệt chặn sao chép tự động. Hãy chọn và sao chép địa chỉ bên dưới:</p>
            <input id="subpageFeedFallbackInput" type="text" readonly value="{_esc(feed_u)}" aria-label="Địa chỉ RSS/Atom để sao chép thủ công" />
          </div>{ics_block}
        </div>
      </details>
      <noscript>
        <p style="margin:10px 0 0;font-size:14px;">Xem <a href="{base_path}ban-tin/">các kỳ đã đăng</a> hoặc dán địa chỉ Atom/RSS <code>{_esc(feed_u)}</code> vào ứng dụng đọc tin.</p>
      </noscript>
    </section>"""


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

    sc_cfg = json.loads((repo_root / "models" / "v22_scaling_constants.json").read_text(encoding="utf-8"))
    mu_rate_cfg = float(sc_cfg["mu_rate_daru_per10k"])
    mu_rate_vi_8dec = f"{mu_rate_cfg:.8f}".replace(".", ",")

    editorial_doc = load_editorial_vi(repo_root)
    authors_doc = json.loads((repo_root / "content" / "authors.json").read_text(encoding="utf-8"))
    authors_map = authors_doc["authors"]
    toi = authors_map["huynh-tan-toi"]
    huong = authors_map["tran-thi-my-huong"]
    inst_disclaimer_vi = authors_doc["institutional_disclaimer_vi"]
    group_lead_vi = authors_doc.get(
        "group_lead_vi",
        "Huỳnh Tấn Tới và Trần Thị Mỹ Hướng cùng xây dựng bộ dữ liệu VN-DARU và VN-DARA. Hai tác giả đã đọc và đối chiếu kết quả phân loại trên mẫu 150 bài báo với sự hỗ trợ của AI. Họ cũng rà soát 16 văn bản để theo dõi 19 câu hỏi pháp lý về tài sản số.",
    )
    contact_guide_vi = authors_doc.get(
        "contact_guide_vi",
        "Góp ý về dữ liệu, mã nguồn hoặc ghi chú pháp lý, vui lòng viết cho Huỳnh Tấn Tới. Về bản thảo nghiên cứu, vui lòng liên hệ Trần Thị Mỹ Hướng.",
    )

    portal_bundle = json.loads((data_dir / "vndaru_portal_data.json").read_text(encoding="utf-8"))
    pm = portal_bundle["meta"]
    legal_watch_doc = load_legal_watch(repo_root)
    notes_cat = load_notes_catalog(repo_root)
    approved_notes = notes_cat["approved_notes"]
    notes_by_week_vi = {n["week_start"]: n for n in approved_notes if n["language"] == "vi"}

    snap_files = sorted((data_dir / "period_snapshots").glob("*.json"))
    snapshots = [json.loads(sp.read_text(encoding="utf-8")) for sp in snap_files]
    snapshots.sort(key=lambda s: s["week_start"], reverse=True)

    sitemap_entries: list[tuple[str, str]] = []
    latest_period_end = pm["period_end_sunday"]
    sitemap_entries.append((site_base, latest_period_end))

    # 1. Per-period bulletin pages: /VN-DARU-2/ban-tin/<week_start>/
    toi_all_vi_notes = [n for n in approved_notes if n["author"]["id"] == "huynh-tan-toi" and n["language"] == "vi"]
    periods_by_year: dict[str, list[dict[str, Any]]] = {}
    for idx_snap, snap in enumerate(snapshots):
        is_latest_snap = idx_snap == 0
        newer_snap = snapshots[idx_snap - 1] if idx_snap > 0 else None
        older_snap = snapshots[idx_snap + 1] if (idx_snap + 1) < len(snapshots) else None
        latest_snap = snapshots[0]

        wk_start = snap["week_start"]
        wk_end = snap["week_end"]
        yr = wk_start[:4]
        periods_by_year.setdefault(yr, []).append(snap)

        m = snap["metrics"]
        nar_vi = snap["narrative"]["vi"]
        close_mon = snap.get("closing_monday_cycle") or (dt.date.fromisoformat(wk_end) + dt.timedelta(days=1)).isoformat()
        wk_range_vi = fmt_week_natural_vi(wk_start, wk_end, include_year=True)
        w13_span_vi = fmt_span_from_to_vi(snap["window_13w_start"], snap["window_13w_end"], include_from_word=True)
        lr = snap.get("legal_review") or {}
        lr_vi = fmt_date_natural_vi(lr.get("reviewed_date")) if lr.get("verified") and lr.get("reviewed_date") else "chưa xác minh"
        note_vi = notes_by_week_vi.get(wk_start)

        page_rel = f"ban-tin/{wk_start}/"
        canon_u = site_base + page_rel
        og_u = f"{site_base}assets/og/ban-tin-{wk_start}.png"

        title_s = nar_vi.get("share_title") or f"VN-DARU tuần {wk_range_vi} | Bản tin theo tuần"
        desc_s = nar_vi.get("meta_description") or nar_vi.get("week_story_para") or nar_vi.get("lead_brief", "")

        bars = snap.get("bars_13w", [])
        max_b = max([int(b["n_daru"]) for b in bars] + [1])
        bars_html = "".join(
            f'<div class="bar" title="Tuần {fmt_week_natural_vi(b["week_start"], b["week_end"], include_year=True)} · VN-DARU {fmt_num_vi(b["vn_daru"])} điểm · {b["n_daru"]} bài nêu điểm chưa rõ trong {b["n_dara"]} bài về chính sách.">'
            f'<b>{b["n_daru"]}</b>'
            f'<i class="{"peak" if (int(b["n_daru"]) == max_b and int(b["n_daru"]) > 0) else ""}" style="height:{max(3, round(92 * int(b["n_daru"]) / max_b))}px"></i></div>'
            for b in bars
        )
        bars_tbl_rows = "".join(
            f"<tr><td>{fmt_week_natural_vi(b['week_start'], b['week_end'])}</td>"
            f"<td class=\"num\">{b['n_dara']}</td><td class=\"num\"><strong>{b['n_daru']}</strong></td>"
            f"<td class=\"num\">{fmt_num_vi(b['vn_daru'])}</td>"
            f"<td>{'Tạm tính' if b['is_provisional'] else 'Cố định v2.3.5'}</td></tr>"
            for b in reversed(bars)
        )

        outlets_rows = "".join(
            f"<tr><td><strong>{_esc(o['name_vi'])}</strong></td>"
            f"<td class=\"num\">{fmt_int_vi(o['tot_raw'])}</td>"
            f"<td class=\"num\">{o['dara']}</td>"
            f"<td class=\"num\"><strong>{o['daru']}</strong></td></tr>"
            for o in snap.get("outlets", [])
        )

        topic_rows = nar_vi.get("topic_rows") or []
        topic_rows_html = "".join(
            f"<tr><td><strong>{_esc(tr['label_vi'])}</strong><br/><small style='color:#455e69;'>{_esc(tr['note_vi'])}</small></td>"
            f"<td class=\"num\"><strong>{fmt_num_vi(tr['week_score'])}</strong></td>"
            f"<td class=\"num\">{fmt_num_vi(tr['ma13_score'])}</td></tr>"
            for tr in topic_rows
        )
        topic_var_defs = " · ".join(f"<code>{_esc(tr['code'])}</code>: {_esc(tr['label_vi'])}" for tr in topic_rows)

        all_sigs_sp = snap.get("week_signals", [])
        tot_reg_sp = int((snap.get("week_signals_meta") or {}).get("total_week_reg_candidates", len(all_sigs_sp)))
        sigs = all_sigs_sp[:16]
        is_partial_sp = len(sigs) < tot_reg_sp
        shown_dara_sp = sum(1 for s in sigs if int(s.get("is_vn_reg", 0)) == 1)
        has_non_dara_sp = any(int(s.get("is_vn_reg", 0)) != 1 for s in sigs)
        sig_sec_heading_sp = (
            f"Một số bài để đối chiếu (hiển thị {len(sigs)} / {tot_reg_sp} bài)"
            if is_partial_sp
            else "Bài báo để đối chiếu"
        )
        if sigs:
            sig_rows_sp = "".join(
                f"<tr data-dara=\"{1 if int(s.get('is_vn_reg', 0)) == 1 else 0}\"><td><strong>{_esc(s['outlet_vi'])}</strong></td>"
                f"<td style=\"white-space:nowrap;\">{_esc(fmt_date_natural_vi(s['pub_date']))}</td>"
                f"<td style=\"text-align:center;font-weight:700;\">{_esc(s.get('in_dara_vi', 'Có' if s.get('is_vn_reg') == 1 else 'Không'))}</td>"
                f"<td style=\"text-align:center;font-weight:700;\">{_esc(s.get('in_daru_vi', 'Có' if s.get('is_daru') == 1 else 'Không'))}</td>"
                f"<td>{_esc(s.get('index_status_vi', s['category_vi']))}<br/>"
                f"<small style=\"color:#455e69;\">{_esc(s.get('topic_hint_vi', s['headline_vi']))} · "
                f"<a href=\"{_esc(s['url'])}\" target=\"_blank\" rel=\"noopener\">Mở bài báo ↗</a></small></td></tr>"
                for s in sigs
            )
            filter_bar_sp = ""
            count_explain_sp = ""
            if has_non_dara_sp and shown_dara_sp > 0:
                count_explain_sp = (
                    f" Bảng dưới đây xếp <strong>{shown_dara_sp} bài thuộc nhóm chính sách (VN-DARA)</strong> lên đầu; "
                    f"{len(sigs) - shown_dara_sp} dòng còn lại là bài có từ khóa liên quan nhưng mô hình xếp ngoài nhóm chính sách trong nước."
                )
                filter_bar_sp = (
                    f"<div class=\"sig-filter-bar\" role=\"group\" aria-label=\"Lọc bảng bài báo đối chiếu\">"
                    f"<button type=\"button\" class=\"sig-filter-btn\" aria-pressed=\"true\" onclick=\"filterSubpageSignals('all', this)\">Tất cả ({len(sigs)} dòng)</button>"
                    f"<button type=\"button\" class=\"sig-filter-btn\" aria-pressed=\"false\" onclick=\"filterSubpageSignals('dara', this)\">Riêng nhóm chính sách VN-DARA ({shown_dara_sp} bài)</button>"
                    f"</div>"
                )
            sigs_html = (
                f"<p style='margin:0 0 8px;font-size:13.8px;color:#455e69;'>Hai cột chỉ số phản ánh đúng nhãn của mô hình; phần gợi ý chủ đề lấy tự động từ đường dẫn, không phải tiêu đề gốc của bài báo.{count_explain_sp}</p>"
                f"{filter_bar_sp}"
                f"<div class=\"table-scroll\"><table><thead><tr><th>Báo</th><th>Ngày đăng</th><th style=\"text-align:center;\">VN-DARA</th><th style=\"text-align:center;\">VN-DARU</th><th>Kết quả phân loại và đường dẫn</th></tr></thead><tbody>{sig_rows_sp}</tbody></table></div>"
            )
        else:
            sigs_html = "<p style='margin:0;color:#455e69;'>Tuần này không có bài báo nào trong danh sách đối chiếu.</p>"

        if note_vi:
            note_sources = note_vi.get("sources") or note_vi.get("statutory_Refs") or note_vi.get("references") or []
            src_links_html = ""
            if isinstance(note_sources, list) and note_sources:
                rendered_srcs = []
                for idx_src, raw_s in enumerate(note_sources, 1):
                    s_str = str(raw_s).strip()
                    href_s = s_str if s_str.startswith(("http://", "https://", "/")) else (base_path + s_str.lstrip("/"))
                    ext_a = ' target="_blank" rel="noopener"' if href_s.startswith(("http://", "https://")) else ""
                    rendered_srcs.append(f'<a href="{_esc(href_s)}"{ext_a}>Nguồn #{idx_src}</a>')
                src_links_html = " · Nguồn dẫn: " + ", ".join(rendered_srcs)
            signed_block = f"""
    <section class="card card-signed" data-signed-note="true" id="ghi-chu-thu-hai">
      <div class="eyebrow">Ghi chú thứ Hai · {_esc(note_vi['author']['name_vi'])} · Ngày {_esc(fmt_date_natural_vi(note_vi['published_on']))}</div>
      <h2>{_esc(note_vi['title'])}</h2>
      {note_vi['body_html']}
      <div class="meta-line" style="margin-top:14px;padding-top:10px;border-top:1px solid #dfe7e7;">
        <strong>Tác giả:</strong>
        <a href="{base_path}{_esc(note_vi['author']['profile_path'])}">{_esc(note_vi['author']['name_vi'])}</a>
        (<a href="{_esc(note_vi['author']['orcid_url'])}" target="_blank" rel="noopener">ORCID · {_esc(note_vi['author']['orcid'])}</a>)
        · Rà soát văn bản tham chiếu: <strong>{_esc(fmt_date_natural_vi(note_vi['ledger_as_of']) if note_vi['ledger_as_of'] else lr_vi)}</strong>{src_links_html}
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
            older_toi_notes = [n for n in toi_all_vi_notes if n["week_start"] < wk_start]
            if older_toi_notes:
                prev_n = older_toi_notes[0]
                signed_block = (
                    f'<p class="latest-note-link">'
                    f'<a href="{base_path}ban-tin/{_esc(prev_n["week_start"])}/#ghi-chu-thu-hai">'
                    f'Đọc ghi chú gần nhất của Huỳnh Tấn Tới</a> '
                    f'(ngày {_esc(fmt_date_natural_vi(prev_n["published_on"]))}, tuần {_esc(fmt_week_natural_vi(prev_n["week_start"], prev_n["week_end"]))}).'
                    f'</p>'
                )
            else:
                signed_block = ""
            ld_page = None

        erratum_banner = ""
        if wk_start in ERRATA_WEEKS:
            erratum_banner = f"""
    <div class="card card-erratum">
      <strong>Đính chính bản lưu trữ:</strong> Bản lưu trữ Markdown cũ của kỳ này đã có đính chính về mã câu hỏi pháp lý còn mở (<code>Q12</code> thay cho <code>Q16</code>) và cách tách điểm gộp 13 tuần. <a href="{base_path}{ERRATUM_REL_HREF}">Xem đính chính ngày {ERRATUM_DATE_VI}</a>.
    </div>"""
        # Bulletins published before the watch started keep their text and carry a dated correction instead.
        missed = [
            (af["question_id"], ins)
            for ins in legal_watch_doc.get("instruments", [])
            for af in ins.get("affects", [])
            if af["effect"] == "answers_question"
            and str(ins["issued_date"]) <= wk_end
            and wk_start < str(legal_watch_doc["applies_from_week"])
            and af["question_id"] in (m.get("open_question_ids") or [])
        ]
        if missed:
            items = "; ".join(f"<code>{_esc(q)}</code>: {_esc(i['title_vi'])}, ban hành ngày {_esc(fmt_date_natural_vi(i['issued_date']))}" for q, i in missed)
            erratum_banner += f"""
    <div class="card card-erratum">
      <strong>Đính chính về câu hỏi pháp lý:</strong> Bản tin này còn tính là chưa có quy định một câu hỏi đã có văn bản trả lời ({items}). <a href="{base_path}{LEGAL_ERRATUM_REL_HREF}">Xem đính chính ngày {ERRATUM_DATE_VI}</a>.
    </div>"""

        draft_prefix = nar_vi.get("share_draft_prefix") or (
            f"Tuần {fmt_week_natural_vi(wk_start, wk_end, include_year=False)}, mô hình ghi nhận {m['n_dara_stories']} bài về chính sách tài sản số. Xem bản tin tại"
        )
        draft_js_arg = json.dumps(draft_prefix, ensure_ascii=False).replace('"', "&quot;")

        ex_qid = nar_vi.get("legal_example_qid") or ""
        legal_href = f"{base_path}?q={_esc(ex_qid)}#statutory-ledger" if ex_qid else f"{base_path}#statutory-ledger"
        legal_example_html = f"<p>{_esc(nar_vi['legal_example_para'])}</p>" if nar_vi.get("legal_example_para") else ""

        eyebrow_sp = nar_vi.get("eyebrow_line") or (
            f"Bản tin tự động · Tuần {wk_range_vi} · " + ("Số liệu tạm tính" if snap.get("is_provisional_week") else "Bản nghiên cứu cố định")
        )

        # 13-week change block & expandable 2-row/2-column math breakdown
        delta_line_sp_html = ""
        short_reason_sp_html = ""
        change_details_sp_html = ""
        if nar_vi.get("change_available") and nar_vi.get("change_math"):
            cm_sp = nar_vi["change_math"]
            r_out_sp, r_in_sp = cm_sp["rows"][0], cm_sp["rows"][1]
            delta_line_sp_html = f'<p class="delta-line" id="periodDelta13w">{_esc(nar_vi["change_line"])}</p>'
            short_reason_sp_html = f'<p class="reason-short" id="periodReason13w">{_esc(nar_vi["change_short_reason"])}</p>'
            extra_sp_notes = " ".join(x for x in (cm_sp.get("rounding_note", ""), cm_sp.get("revision_note", "")) if x).strip()
            extra_sp_html = f'<p style="margin:8px 0 0;font-size:13.5px;color:#455e69;">{_esc(extra_sp_notes)}</p>' if extra_sp_notes else ""
            change_details_sp_html = f"""
        <details class="fold" id="changeDetails">
          <summary>{_esc(nar_vi['change_title'])} · {_esc(cm_sp['toggle_label'])}</summary>
          <p style="margin:10px 0 8px;">{_esc(nar_vi['change_reason'])}</p>
          <p style="margin:0 0 10px;"><strong>{_esc(nar_vi['change_meaning_heading'])}</strong> {_esc(nar_vi['change_meaning'])}</p>
          <p style="margin:0 0 8px;font-size:14.2px;color:#233d4d;">{_esc(cm_sp['intro'])}</p>
          <div class="change-pair">
            <div class="change-pair-box">
              <div class="change-pair-role">{_esc(r_out_sp['role'])}</div>
              <strong>Tuần {_esc(r_out_sp['week_label'])}</strong><br/>
              Điểm tuần: <strong>{_esc(r_out_sp['score_fmt'])}</strong> · Bài nêu vướng mắc: <strong>{r_out_sp['daru']}</strong>
            </div>
            <div class="change-pair-box">
              <div class="change-pair-role">{_esc(r_in_sp['role'])}</div>
              <strong>Tuần {_esc(r_in_sp['week_label'])}</strong><br/>
              Điểm tuần: <strong>{_esc(r_in_sp['score_fmt'])}</strong> · Bài nêu vướng mắc: <strong>{r_in_sp['daru']}</strong>
            </div>
          </div>
          <p style="margin:6px 0 0;font-weight:700;">{_esc(cm_sp['formula'])}</p>
          {extra_sp_html}
        </details>"""

        # Previous-week question answer (`#lastQuestionAnswer`)
        followup_sp_html = ""
        if nar_vi.get("followup"):
            fu_sp = nar_vi["followup"]
            prev_wk_u = f"{base_path}ban-tin/{_esc(fu_sp['previous_week_start'])}/#nextWeekQuestion"
            followup_sp_html = f"""
      <div class="followup-box" id="lastQuestionAnswer">
        <div class="eyebrow">{_esc(fu_sp['eyebrow'])} · {_esc(fu_sp['heading'])}</div>
        <p style="margin:6px 0 0;">{_esc(fu_sp['answer_text'])} <a href="{prev_wk_u}"><strong>{_esc(fu_sp['link_label'])} →</strong></a></p>
      </div>"""

        # Dynamic cross-check CTA: "Đối chiếu [N] bài về chính sách" when n_dara > 0, else "Xem số liệu 10 báo"
        n_dara_sp = int(m.get("n_dara_stories", 0))
        if n_dara_sp > 0:
            second_cta_href = "#bai-bao-doi-chieu"
            second_cta_lbl = nar_vi.get("articles_cta_label") or f"Đối chiếu {n_dara_sp} bài về chính sách"
        else:
            second_cta_href = "#so-bai-tung-bao"
            second_cta_lbl = "Xem số liệu 10 báo"

        # Next-week question (`#nextWeekQuestion`): never present a past Monday date as an upcoming schedule!
        next_q_sp_html = ""
        if nar_vi.get("next_question"):
            nq_sp = nar_vi["next_question"]
            q_body_sp = f'<p style="margin:8px 0 10px;">{_esc(nq_sp["question_text"])}</p>' if nq_sp.get("question_text") else ""
            if is_latest_snap:
                sched_or_next_html = f'<p style="margin:8px 0 0;font-size:14px;color:#455e69;">{_esc(nq_sp["schedule_line"])}</p>'
            elif newer_snap is not None:
                newer_rng = fmt_week_natural_vi(newer_snap["week_start"], newer_snap["week_end"], include_year=True)
                sched_or_next_html = (
                    f'<p style="margin:8px 0 0;font-size:14px;">Kỳ tiếp theo đã được công bố: '
                    f'<a href="{base_path}ban-tin/{_esc(newer_snap["week_start"])}/" data-track-next-period="1" data-track-loc="next_question_box"><strong>Đọc kỳ tuần {_esc(newer_rng)} →</strong></a></p>'
                )
            else:
                sched_or_next_html = ""
            next_q_sp_html = f"""
    <section class="card next-q-card" id="nextWeekQuestion">
      <div class="eyebrow">{_esc(nq_sp['eyebrow'])}</div>
      <h2>{_esc(nq_sp['heading'])}</h2>
      {q_body_sp}
      <details class="fold" style="background:#fffdf6;border-color:#e5dec6;">
        <summary>{_esc(nq_sp['try_zero_toggle'])}</summary>
        <p style="margin:8px 0 0;font-size:14.2px;">{_esc(nq_sp['try_zero_body'])}</p>
      </details>
      {sched_or_next_html}
    </section>"""

        # Adjacent period navigation bar
        nav_left_html = ""
        if older_snap is not None:
            old_rng = fmt_week_natural_vi(older_snap["week_start"], older_snap["week_end"], include_year=True)
            nav_left_html = f'<a class="btn btn-sec" href="{base_path}ban-tin/{_esc(older_snap["week_start"])}/">← Kỳ trước ({_esc(old_rng)})</a>'
        else:
            nav_left_html = f'<a class="btn btn-sec" href="{base_path}ban-tin/">← Danh sách các kỳ đã đăng</a>'

        if is_latest_snap:
            next_mon_sp = snap.get("next_scheduled_monday") or pm.get("next_scheduled_monday")
            nav_right_html = (
                f'<span style="font-size:14px;color:#374f5d;">Kỳ kế tiếp dự kiến cập nhật sáng thứ Hai, '
                f'<strong>{_esc(fmt_date_natural_vi(next_mon_sp))}</strong> (giờ Việt Nam).</span>'
            )
        else:
            right_btns = []
            if newer_snap is not None:
                new_rng = fmt_week_natural_vi(newer_snap["week_start"], newer_snap["week_end"], include_year=True)
                right_btns.append(f'<a class="btn" href="{base_path}ban-tin/{_esc(newer_snap["week_start"])}/" data-track-next-period="1" data-track-loc="period_nav">Đọc kỳ tiếp theo ({_esc(new_rng)}) →</a>')
            if latest_snap["week_start"] != wk_start:
                right_btns.append(f'<a class="btn btn-sec" href="{base_path}ban-tin/{_esc(latest_snap["week_start"])}/">Về bản tin mới nhất</a>')
            nav_right_html = f'<div style="display:flex;flex-wrap:wrap;gap:8px;">{"".join(right_btns)}</div>'

        period_nav_html = f"""
    <nav class="period-nav" aria-label="Điều hướng giữa các kỳ bản tin">
      <div>{nav_left_html}</div>
      <div>{nav_right_html}</div>
    </nav>"""

        follow_sp_html = _render_follow_weekly_card(
            site_base=site_base,
            base_path=base_path,
            is_latest=is_latest_snap,
            next_scheduled_monday=snap.get("next_scheduled_monday") if is_latest_snap else None,
        )

        prov_tag_sp = " · Có số liệu tạm tính" if snap.get("is_provisional_week") or int(pm.get("latest_13w_provisional_weeks", 0)) > 0 else ""

        body = f"""
    <section class="intro">
      <div class="eyebrow">{_esc(eyebrow_sp)}</div>
      <h1>{_esc(nar_vi.get('headline', 'Báo chí viết gì về chính sách tài sản số tuần này?'))}</h1>
      <div class="meta-line">
        <span>Nguồn dữ liệu: <a href="{base_path}tac-gia/huynh-tan-toi/"><strong>Huỳnh Tấn Tới</strong></a> và <a href="{base_path}tac-gia/#tran-thi-my-huong"><strong>Trần Thị Mỹ Hướng</strong></a> · Đồng tác giả bộ dữ liệu</span>
        <span>·</span>
        <span>Kỳ công bố: {_esc(fmt_date_natural_vi(close_mon))}</span>
      </div>
    </section>

    {erratum_banner}

    <section class="stats-band" aria-label="Điểm 13 tuần và biểu đồ số bài">
      <div>
        <div class="eyebrow">VN-DARU trung bình 13 tuần</div>
        <div class="big-score">{_esc(fmt_num_vi(m['ma13_daru']))} <small>điểm</small></div>
        <p style="margin:4px 0 6px;font-size:14.5px;color:#374f5d;">{_esc(w13_span_vi[:1].upper() + w13_span_vi[1:])}{_esc(prov_tag_sp)}</p>
        {delta_line_sp_html}
        {short_reason_sp_html}
        {change_details_sp_html}
        <details class="fold">
          <summary>Vì sao có hai cách tính?</summary>
          <p style="margin:8px 0 4px;"><strong>Điểm gộp cả kỳ:</strong> {_esc(fmt_num_vi(m['pooled13_daru']))} điểm (khoảng hậu nghiệm 95% của điểm gộp: từ <strong>{_esc(fmt_num_vi(m['ci13_lo']))}</strong> đến <strong>{_esc(fmt_num_vi(m['ci13_hi']))}</strong> điểm; {m['n_daru_13w']} bài nêu điểm chưa rõ trong {m['n_dara_13w']} bài về chính sách).</p>
          <p style="margin:4px 0 0;font-size:14px;color:#374f5d;">Mốc 100 là mức trung bình của 308 tuần gốc. Điểm riêng tuần {_esc(wk_range_vi)}: <strong>{_esc(fmt_num_vi(m['vn_daru']))} điểm</strong>.</p>
        </details>
      </div>
      <div class="chart-col">
        <strong>Trong 13 tuần qua, mỗi tuần có bao nhiêu bài nêu điểm chưa rõ?</strong>
        <div class="bars" role="img" aria-label="Biểu đồ số bài nêu điểm chưa rõ mỗi tuần trong 13 tuần kết thúc ngày {_esc(fmt_date_natural_vi(wk_end))}">{bars_html}</div>
        <div class="bar-legend">
          <span>{_esc(fmt_date_natural_vi(snap['window_13w_start']))}</span>
          <span>13 tuần · {m['n_daru_13w']} bài</span>
          <span>{_esc(fmt_date_natural_vi(wk_end))}</span>
        </div>
        <details class="fold">
          <summary>Xem số liệu từng tuần</summary>
          <div class="table-scroll">
            <table>
              <thead><tr><th>Tuần</th><th class="num">Bài về chính sách</th><th class="num">Trong đó, bài nêu điểm chưa rõ</th><th class="num">VN-DARU</th><th>Phiên bản</th></tr></thead>
              <tbody>{bars_tbl_rows}</tbody>
            </table>
          </div>
        </details>
      </div>
    </section>

    <section class="card card-auto" id="ban-tin-tu-dong" aria-label="Tóm tắt bản tin tuần trong một phút">
      <p style="margin:0 0 12px;font-size:14px;color:#455e69;">{_esc(snap.get('automation_disclosure_vi') or 'Bản tin này được tổng hợp tự động từ dữ liệu của kỳ. Đây không phải nhận định riêng của tác giả.')}</p>
      {followup_sp_html}
      <p style="margin-top:0;">{_esc(nar_vi.get('week_story_para', ''))}</p>
      <p>{_esc(nar_vi.get('four_week_para', ''))}</p>
      <h2 style="margin-top:18px;">{_esc(nar_vi.get('legal_why_heading', 'Câu hỏi pháp lý cần làm rõ'))}</h2>
      <p>{_esc(nar_vi.get('legal_why_para', ''))}</p>
      {legal_example_html}
      <p style="margin:14px 0 0;display:flex;flex-wrap:wrap;gap:10px;">
        <a class="btn" href="{second_cta_href}">{_esc(second_cta_lbl)}</a>
        <a class="btn btn-sec" href="{legal_href}">{_esc(nar_vi.get('legal_cta_label', 'Xem bảng câu hỏi pháp lý'))}</a>
      </p>
    </section>

    {signed_block}

    <section class="card" id="bai-bao-doi-chieu">
      <h2>{_esc(sig_sec_heading_sp)}</h2>
      {sigs_html}
    </section>

    <section class="card" id="bon-nhom-chu-de">
      <h2>Bốn nhóm chủ đề</h2>
      <div class="table-scroll">
        <table>
          <thead><tr><th>Nhóm chủ đề</th><th class="num">Điểm tuần</th><th class="num">Trung bình 13 tuần</th></tr></thead>
          <tbody>{topic_rows_html}</tbody>
        </table>
      </div>
      <details class="fold">
        <summary>Xem định nghĩa tên biến</summary>
        <p style="margin:8px 0 0;font-size:13.8px;color:#374f5d;">{topic_var_defs}. Xem thêm tại <a href="{base_path}downloads/DATA_DICTIONARY.md">từ điển cột dữ liệu</a>.</p>
      </details>
    </section>

    <div class="grid-2">
      <section class="card">
        <h2>Tin quốc tế</h2>
        <p style="margin:0;">{_esc(nar_vi.get('foreign_news_note', ''))}</p>
      </section>
      <section class="card">
        <h2>Câu hỏi pháp lý</h2>
        <p style="margin:0;">{_esc(nar_vi.get('legal_status_note', ''))}</p>
        {f'<p style="margin:10px 0 0;">{_esc(nar_vi["legal_watch_line"])}</p>' if nar_vi.get("legal_watch_line") else ""}
      </section>
    </div>

    <section class="card">
      <h2>Số liệu có thể sai ở đâu?</h2>
      <p style="margin:0 0 12px;">{_esc(nar_vi.get('p4_method_guard', ''))}</p>
      <a class="btn btn-sec" href="{base_path}phuong-phap/">Xem phương pháp và giới hạn</a>
    </section>

    <section class="card" id="so-bai-tung-bao">
      <h2>Số bài của từng báo (tuần {_esc(wk_range_vi)})</h2>
      <div class="table-scroll">
        <table>
          <thead><tr><th>Báo</th><th class="num">Số đường dẫn trong sơ đồ trang</th><th class="num">Bài về chính sách</th><th class="num">Bài nêu điểm chưa rõ</th></tr></thead>
          <tbody>{outlets_rows}</tbody>
        </table>
      </div>
    </section>

    {next_q_sp_html}
    {period_nav_html}
    {follow_sp_html}

    <div class="share-box" aria-label="Chia sẻ bản tin tuần này">
      <div>
        <strong>Chia sẻ bản tin tuần này:</strong> <code>{_esc(canon_u)}</code>
      </div>
      <div style="display:flex;flex-wrap:wrap;gap:8px;align-items:center;">
        <label for="utmChannelSelect" style="font-size:13px;color:#374f5d;">Gắn nguồn chia sẻ (không bắt buộc):</label>
        <select id="utmChannelSelect" class="utm-sel">
          <option value="">Liên kết gốc</option>
          <option value="linkedin">LinkedIn</option>
          <option value="facebook">Facebook</option>
          <option value="zalo">Zalo</option>
          <option value="email">Email</option>
        </select>
        <button type="button" class="btn" onclick="copyPeriodLink('{_esc(canon_u)}', this)">Sao chép liên kết</button>
        <button type="button" class="btn btn-sec" onclick="copyPeriodDraft({draft_js_arg}, '{_esc(canon_u)}', this)">Sao chép lời chia sẻ</button>
      </div>
      <div id="shareCopyFallback" class="copy-fallback" style="display:none;">
        <p>Chưa sao chép được. Bạn có thể chọn và sao chép nội dung bên dưới.</p>
        <textarea id="shareCopyFallbackInput" readonly aria-label="Nội dung để sao chép thủ công"></textarea>
      </div>
    </div>

    <details class="fold">
      <summary>Lịch sử tạo bản tin</summary>
      <p style="margin:8px 0 0;font-size:13.6px;color:#455e69;">Kỳ theo lịch: {_esc(fmt_date_natural_vi(close_mon))} · Thời điểm dựng tệp: <code>{_esc(snap.get('generated_at_ict', ''))}</code> (<code>{_esc(snap.get('run_origin', ''))}</code>).</p>
    </details>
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
                breadcrumb_html=f'<a href="{base_path}">VN-DARU</a> / <a href="{base_path}ban-tin/">Bản tin theo tuần</a> / Tuần {_esc(wk_range_vi)}',
                body_html=body,
                footer_disclaimer_vi=inst_disclaimer_vi,
                extra_js=_share_widget_js(
                    analytics_enabled=bool((site_cfg.get("analytics") or {}).get("enabled", False)),
                    period_week=wk_start,
                ),
            ),
            encoding="utf-8",
            newline="\n",
        )
        lastmod_d = max(
            dt.date.fromisoformat(str(close_mon)),
            dt.date.fromisoformat(str(note_vi["published_on"])) if (note_vi and note_vi.get("published_on")) else dt.date.fromisoformat(str(close_mon)),
        ).isoformat()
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
                f"<td><a href=\"{base_path}ban-tin/{ws}/\"><strong>Tuần {fmt_week_natural_vi(ws, we)}</strong></a><br/><small>Kỳ {fmt_date_natural_vi(cm)}</small></td>"
                f"<td class=\"num\"><strong>{fmt_num_vi(mm['ma13_daru'])}</strong></td>"
                f"<td class=\"num\">{fmt_num_vi(mm['pooled13_daru'])} <small>({fmt_num_vi(mm['ci13_lo'])}–{fmt_num_vi(mm['ci13_hi'])})</small></td>"
                f"<td class=\"num\">{mm['n_daru_stories']} / {mm['n_dara_stories']}</td>"
                f"<td class=\"num\">{mm['open_questions']} / {mm['total_questions']}</td>"
                f"<td>{'Có ghi chú tác giả' if has_n else 'Bản tin tự động'}</td>"
                f"</tr>"
            )
        return "".join(rows_h)

    year_links_html = " ".join(
        f'<a class="btn btn-sec" href="{base_path}ban-tin/{yr}/">Năm {yr} ({len(arr)} tuần)</a>'
        for yr, arr in sorted(periods_by_year.items(), reverse=True)
    )
    arch_body = f"""
    <section class="intro">
      <div class="eyebrow">Cập nhật vào sáng thứ Hai</div>
      <h1>Bản tin theo tuần</h1>
      <p class="lead">Chọn một tuần để xem số liệu và bài báo của kỳ đó. Khi trích dẫn, hãy dùng liên kết của chính bản tin.</p>
      <div class="meta-line">
        {year_links_html}
        <a class="btn btn-sec" href="{base_path}reports/VN_DARU_Weekly_Report_Latest.pdf">Tải bản PDF (2 trang)</a>
        <a class="btn btn-sec" href="{base_path}reports/VN_DARU_Weekly_Report_Latest_EN.pdf">English PDF</a>
        <a class="btn btn-sec" href="{base_path}feed.xml">Atom/RSS</a>
      </div>
    </section>
    <section class="card">
      <h2>Các tuần đã công bố</h2>
      <div class="table-scroll">
        <table>
          <thead><tr><th>Tuần</th><th class="num">Trung bình 13 tuần</th><th class="num">Điểm gộp 13 tuần (khoảng 95%)</th><th class="num">Bài nêu điểm chưa rõ / chính sách</th><th class="num">Câu hỏi cần làm rõ</th><th>Ghi chú</th></tr></thead>
          <tbody>{_render_archive_rows(snapshots)}</tbody>
        </table>
      </div>
      <p style="margin-top:12px;font-size:14px;color:#455e69;"><a href="{base_path}{ERRATUM_REL_HREF}">Xem đính chính ngày {ERRATUM_DATE_VI}</a> đối với các bản lưu trữ Markdown trước đó.</p>
    </section>
    {_render_follow_weekly_card(site_base=site_base, base_path=base_path, is_latest=True, next_scheduled_monday=pm.get("next_scheduled_monday"))}
"""
    (docs_dir / "ban-tin" / "index.html").write_text(
        _render_shell(
            title="Bản tin theo tuần — VN-DARU | Huỳnh Tấn Tới và Trần Thị Mỹ Hướng",
            description="Chọn một tuần để xem số liệu và bài báo của kỳ đó. Khi trích dẫn, hãy dùng liên kết của chính bản tin.",
            canonical_url=f"{site_base}ban-tin/",
            og_image_url=f"{site_base}assets/og-preview.png",
            base_path=base_path,
            gsc_token=gsc_token,
            json_ld_obj=None,
            breadcrumb_html=f'<a href="{base_path}">VN-DARU</a> / Bản tin theo tuần',
            body_html=arch_body,
            footer_disclaimer_vi=inst_disclaimer_vi,
            extra_js=_share_widget_js(),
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
      <div class="eyebrow">Bản tin theo tuần · Năm {yr}</div>
      <h1>Bản tin theo tuần — Năm {yr}</h1>
      <p class="lead">Chọn một tuần trong năm {yr} để xem số liệu và bài báo của kỳ đó. Khi trích dẫn, hãy dùng liên kết của chính bản tin.</p>
    </section>
    <section class="card">
      <div class="table-scroll">
        <table>
          <thead><tr><th>Tuần</th><th class="num">Trung bình 13 tuần</th><th class="num">Điểm gộp 13 tuần (khoảng 95%)</th><th class="num">Bài nêu điểm chưa rõ / chính sách</th><th class="num">Câu hỏi cần làm rõ</th><th>Ghi chú</th></tr></thead>
          <tbody>{_render_archive_rows(arr)}</tbody>
        </table>
      </div>
      <p style="margin-top:12px;font-size:14px;color:#455e69;"><a href="{base_path}{ERRATUM_REL_HREF}">Xem đính chính ngày {ERRATUM_DATE_VI}</a>.</p>
    </section>
"""
        yr_p.write_text(
            _render_shell(
                title=f"Bản tin theo tuần năm {yr} — VN-DARU",
                description=f"Danh sách bản tin theo tuần của VN-DARU trong năm {yr}.",
                canonical_url=yr_canon,
                og_image_url=f"{site_base}assets/og-preview.png",
                base_path=base_path,
                gsc_token=gsc_token,
                json_ld_obj=None,
                breadcrumb_html=f'<a href="{base_path}">VN-DARU</a> / <a href="{base_path}ban-tin/">Bản tin theo tuần</a> / Năm {yr}',
                body_html=yr_body,
                footer_disclaimer_vi=inst_disclaimer_vi,
            ),
            encoding="utf-8",
            newline="\n",
        )
        sitemap_entries.append((yr_canon, arr[0]["week_end"]))

    # 3. Personal Author Page (/tac-gia/huynh-tan-toi/) & Co-Authors Page (/tac-gia/)
    toi_notes = [n for n in approved_notes if n["author"]["id"] == "huynh-tan-toi" and n["language"] == "vi"]
    if toi_notes:
        notes_items_li = []
        for n in toi_notes:
            refs = n.get("sources") or n.get("statutory_Refs") or n.get("references") or []
            ref_txt = ""
            if isinstance(refs, list) and refs:
                ref_links = []
                for idx_r, r_raw in enumerate(refs, 1):
                    rs = str(r_raw).strip()
                    rh = rs if rs.startswith(("http://", "https://", "/")) else (base_path + rs.lstrip("/"))
                    ext_r = ' target="_blank" rel="noopener"' if rh.startswith(("http://", "https://")) else ""
                    ref_links.append(f'<a href="{_esc(rh)}"{ext_r}>Nguồn #{idx_r}</a>')
                ref_txt = f" · Nguồn dẫn: {', '.join(ref_links)}"
            notes_items_li.append(
                f'<li><a href="{base_path}ban-tin/{_esc(n["week_start"])}/#ghi-chu-thu-hai"><strong>{_esc(n["title"])}</strong></a> '
                f'— Ngày {_esc(fmt_date_natural_vi(n["published_on"]))} · Tác giả: {_esc(n["author"]["name_vi"])} '
                f'(tuần {_esc(fmt_week_natural_vi(n["week_start"], n["week_end"]))}){ref_txt}</li>'
            )
        toi_notes_section_html = f"""
    <section class="card card-signed" id="ghi-chu-da-ky">
      <h2>Ghi chú thứ Hai của Huỳnh Tấn Tới</h2>
      <ul>{''.join(notes_items_li)}</ul>
    </section>"""
    else:
        # Section 4 line 123: "Trên trang cá nhân, nếu chưa có bài nào thì ẩn danh sách trống."
        toi_notes_section_html = ""

    toi_bio_vi = toi.get(
        "bio_vi",
        "Huỳnh Tấn Tới nghiên cứu pháp luật về tài chính, ngân hàng và tài sản số. Anh cùng Trần Thị Mỹ Hướng xây dựng VN-DARU để theo dõi những vướng mắc mà báo chí đề cập và đối chiếu chúng với văn bản pháp luật.",
    )
    huong_bio_vi = huong.get(
        "bio_vi",
        "Trần Thị Mỹ Hướng nghiên cứu pháp luật kinh tế, quản trị các định chế tài chính và việc thực hiện thí điểm thị trường tài sản mã hóa. Chị là tác giả liên hệ của nghiên cứu.",
    )
    rev_nat_s = fmt_date_natural_vi(pm.get("legal_ledger_vn_reviewed_date")) if pm.get("legal_ledger_vn_verified") else "chưa xác minh"
    lw = pm.get("legal_watch") or {}
    if lw:
        rev_nat_s = f"{rev_nat_s}, cập nhật ngày {lw['checked_on_vi']}"
    lp = pm["label_provenance_150"]
    scope_line = (pm.get("scope_check_13w") or {}).get("line_vi", "")
    scope_line_html = f"<p>{_esc(scope_line)}</p>" if scope_line else ""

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
      <div class="eyebrow">{_esc(toi['role_vi'])}</div>
      <h1>{_esc(toi['name_vi'])}</h1>
      <p class="lead">{_esc(toi_bio_vi)}</p>
      <div class="meta-line">
        <span>{_esc(toi['affiliation_vi'])}</span>
        <span>·</span>
        <span><a href="{_esc(toi['orcid_url'])}" target="_blank" rel="noopener">ORCID · {_esc(toi['orcid'])}</a></span>
        <span>·</span>
        <span><a href="mailto:{_esc(toi['email'])}">{_esc(toi['email'])}</a></span>
      </div>
    </section>

    <div class="grid-2">
      <section class="card">
        <h2>Dữ liệu và bài viết</h2>
        <ul>
          <li><strong>Bộ dữ liệu VN-DARU và VN-DARA (bản v2.3.5 · 308 tuần, 2021–2026):</strong> Đồng tác giả cùng <a href="{base_path}tac-gia/#tran-thi-my-huong">Trần Thị Mỹ Hướng</a> (Tác giả liên hệ). <a href="https://doi.org/10.5281/zenodo.24855725" target="_blank" rel="noopener">Xem bản đã công bố trên Zenodo</a> (DOI: <code>10.5281/zenodo.24855725</code> · Concept DOI: <a href="https://doi.org/10.5281/zenodo.24855724" target="_blank" rel="noopener">10.5281/zenodo.24855724</a>).</li>
          <li><strong>Bảng 19 câu hỏi pháp lý về tài sản số tại Việt Nam:</strong> Hai tác giả đối chiếu từng câu hỏi với 16 văn bản pháp luật. Bảng này có lịch cập nhật riêng (lần rà soát gần nhất: ngày <strong>{_esc(rev_nat_s)}</strong>). <a href="{base_path}#statutory-ledger">Xem bảng 19 câu hỏi ↗</a></li>
          <li><strong>Tóm tắt chính sách số 01 (2026H2):</strong> <a href="{base_path}downloads/VN_DARU_Policy_Brief_Issue01_2026H2.pdf">Đọc bản tiếng Việt (PDF)</a> · <a href="{base_path}downloads/VN_DARU_Policy_Brief_Issue01_2026H2_EN.pdf">English Version (PDF)</a> (<a href="{base_path}{ERRATUM_REL_HREF}#policy-brief-issue01-en">Đính chính trang 2: Q16 → Q12</a>).</li>
        </ul>
      </section>

      <section class="card">
        <h2>Trích dẫn và liên hệ</h2>
        <p>Khi trích dẫn theo chuẩn quốc tế (APA 7th, BibTeX, Chicago, RIS), tên tác giả trên bản công bố Zenodo được ghi là <strong><code>Huynh, T. T.</code></strong>:</p>
        <pre class="cite">Huynh, T. T., &amp; Tran, T. M. H. (2026). VN-DARU and VN-DARA: Weekly and Monthly Indices of Digital-Asset Regulatory Uncertainty and Regulatory Attention in Vietnam, 2021–2026 (Version 2.3.5) [Data set]. Zenodo. https://doi.org/10.5281/zenodo.24855725</pre>
        <p style="font-size:14.4px;color:#374f5d;margin-top:10px;">
          {_esc(contact_guide_vi)}<br/>
          Email: <a href="mailto:{_esc(toi['email'])}">{_esc(toi['email'])}</a> (Huỳnh Tấn Tới) · <a href="mailto:{_esc(huong['email'])}">{_esc(huong['email'])}</a> (Trần Thị Mỹ Hướng).
        </p>
      </section>
    </div>
    {toi_notes_section_html}
"""
    toi_p = docs_dir / "tac-gia" / "huynh-tan-toi" / "index.html"
    toi_p.parent.mkdir(parents=True, exist_ok=True)
    toi_p.write_text(
        _render_shell(
            title="Huỳnh Tấn Tới — Đồng tác giả bộ dữ liệu VN-DARU | ORCID 0009-0008-2542-6645",
            description=toi_bio_vi,
            canonical_url=toi_canon,
            og_image_url=f"{site_base}assets/og-preview.png",
            base_path=base_path,
            gsc_token=gsc_token,
            json_ld_obj=toi_ld,
            breadcrumb_html=f'<a href="{base_path}">VN-DARU</a> / <a href="{base_path}tac-gia/">Nhóm tác giả</a> / Huỳnh Tấn Tới',
            body_html=toi_body,
            footer_disclaimer_vi=inst_disclaimer_vi,
        ),
        encoding="utf-8",
        newline="\n",
    )
    sitemap_entries.append((toi_canon, "2026-12-20"))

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
      <div class="eyebrow">VN-DARU &amp; VN-DARA</div>
      <h1>Nhóm tác giả</h1>
      <p class="lead">{_esc(group_lead_vi)}</p>
    </section>
    <div class="grid-2">
      <section class="card" id="huynh-tan-toi">
        <div class="eyebrow">{_esc(toi['role_vi'])}</div>
        <h2><a href="{base_path}tac-gia/huynh-tan-toi/">{_esc(toi['name_vi'])}</a></h2>
        <p>{_esc(toi_bio_vi)}</p>
        <p>{_esc(toi['affiliation_vi'])} · <a href="{_esc(toi['orcid_url'])}" target="_blank" rel="noopener">ORCID · {_esc(toi['orcid'])}</a><br/>Email: <a href="mailto:{_esc(toi['email'])}">{_esc(toi['email'])}</a></p>
        <p><a class="btn" href="{base_path}tac-gia/huynh-tan-toi/">Mở trang Huỳnh Tấn Tới →</a></p>
      </section>
      <section class="card" id="tran-thi-my-huong">
        <div class="eyebrow">{_esc(huong['role_vi'])}</div>
        <h2>{_esc(huong['name_vi'])}</h2>
        <p>{_esc(huong_bio_vi)}</p>
        <p>{_esc(huong['affiliation_vi'])} · <a href="{_esc(huong['orcid_url'])}" target="_blank" rel="noopener">ORCID · {_esc(huong['orcid'])}</a><br/>Email (Tác giả liên hệ): <a href="mailto:{_esc(huong['email'])}">{_esc(huong['email'])}</a></p>
      </section>
    </div>
    <section class="card">
      <h2>Liên hệ</h2>
      <p style="margin:0;">{_esc(contact_guide_vi)}</p>
    </section>
"""
    (docs_dir / "tac-gia" / "index.html").write_text(
        _render_shell(
            title="Nhóm tác giả — Huỳnh Tấn Tới và Trần Thị Mỹ Hướng | VN-DARU",
            description=group_lead_vi,
            canonical_url=authors_canon,
            og_image_url=f"{site_base}assets/og-preview.png",
            base_path=base_path,
            gsc_token=gsc_token,
            json_ld_obj=authors_ld,
            breadcrumb_html=f'<a href="{base_path}">VN-DARU</a> / Nhóm tác giả',
            body_html=authors_body,
            footer_disclaimer_vi=inst_disclaimer_vi,
        ),
        encoding="utf-8",
        newline="\n",
    )
    sitemap_entries.append((authors_canon, "2026-12-20"))

    # 4. Standalone Methodology Page (/phuong-phap/) — Section 5 & Section 7 line 201
    meth_canon = f"{site_base}phuong-phap/"
    meth_body = f"""
    <section class="intro">
      <div class="eyebrow">Phương pháp và giới hạn</div>
      <h1>Phương pháp tính chỉ số và giới hạn sử dụng</h1>
      <p class="lead">Tài liệu này giải thích vì sao cùng một giai đoạn 13 tuần có hai cách tổng hợp khác nhau, mô hình phân loại có thể nhầm ở đâu và bạn nên tải tệp dữ liệu nào cho mục đích của mình.</p>
      <div class="meta-line">
        <span class="badge">Website: {_esc(portal_version)}</span>
        <span class="badge">Bản nghiên cứu cố định: v2.3.5 (308 tuần)</span>
        <span class="badge">Lần rà soát văn bản gần nhất: {_esc(rev_nat_s)}</span>
      </div>
    </section>

    <section class="card" id="hai-con-so-13-tuan">
      <h2>Vì sao có hai con số cho cùng 13 tuần?</h2>
      <div class="illus-box">
        <div class="eyebrow">Ví dụ minh họa kỳ 14/9–13/12/2026</div>
        <p><strong>41,01 điểm là trung bình của 13 tuần.</strong> Cộng điểm của từng tuần rồi chia cho 13. Tuần ít tin và tuần nhiều tin đều có trọng số như nhau.</p>
        <p><strong>40,36 điểm là kết quả khi gộp 13 tuần.</strong> Nhóm tác giả cộng số bài nêu điểm chưa rõ của cả kỳ, chia cho tổng lượng tin đã điều chỉnh của 10 báo trong cùng kỳ, rồi quy về mức gốc 100. Tuần có tổng lượng tin đã điều chỉnh lớn hơn sẽ có trọng số lớn hơn.</p>
        <p><strong>Khoảng từ 19,97 đến 73,66 điểm</strong> là khoảng hậu nghiệm 95% của chỉ số gộp. Theo mô hình và các giả định đang dùng, xác suất giá trị cần ước lượng nằm trong khoảng này là 95%. Khoảng này chỉ phản ánh phần bất định do số bài quan sát được, chưa bao gồm mọi sai số khi phân loại.</p>
      </div>
      <p>Trong kỳ minh họa 14/9–13/12/2026, <strong>9 trong 138 bài về chính sách có nêu điểm chưa rõ</strong> là tỷ lệ tính riêng trong nhóm bài chính sách. Mẫu số dùng để tính điểm VN-DARU là tổng lượng tin đã điều chỉnh của 10 báo, nên không lấy <code>9 / 138</code> để tính ra <code>40,36</code>. Để xem số liệu của các kỳ khác, hãy mở trang <a href="{base_path}kiem-chung/">Đối chiếu số liệu</a>.</p>

      <details class="fold">
        <summary>Xem cách tính</summary>
        <p style="margin:10px 0 8px;"><strong>1. Tỷ suất trên 10.000 bài và quy về mốc 100:</strong> Ở tuần <code>t</code>, gọi <code>Y_t</code> là số bài đã khử trùng lặp trên 10 báo được phân loại là có nêu điểm chưa rõ, và <code>D_t</code> là tổng lượng tin đã điều chỉnh của 10 báo. Tỷ suất trên 10.000 bài là <code>r_t = 10.000 × Y_t / D_t</code>. Trên 308 tuần gốc (4/1/2021 – 29/11/2026), mức trung bình chuẩn hóa đọc trực tiếp từ <code>models/v22_scaling_constants.json</code> là <code>mu_rate_daru_per10k = {_esc(mu_rate_vi_8dec)}</code> bài trên 10.000 bài. Điểm tuần được tính bằng <code>VN-DARU_t = 100 × r_t / mu_rate_daru_per10k = 10^6 × Y_t / (D_t × mu_rate_daru_per10k)</code>.</p>
        <p style="margin:8px 0;"><strong>2. Cách tính trung vị điều chỉnh lượng tin (<code>D_t</code>):</strong> Với các tuần thuộc bản nghiên cứu cố định có đủ dữ liệu hai phía, mỗi báo dùng trung vị trượt 13 tuần đối xứng (<code>±6</code> tuần quanh tuần <code>t</code>) rồi cộng 10 báo thành <code>tot_10papers_stab</code>. Với các tuần mới cập nhật sáng thứ Hai (và 4 tuần cuối còn tạm tính của bản v2.3.5), mẫu số chỉ dùng dữ liệu đã có đến cuối tuần đó (trung vị 13 tuần một phía <code>tot_10papers_onesided</code>) và đánh dấu <code>is_provisional = 1</code>.</p>
        <p style="margin:8px 0 0;"><strong>3. Phân phối hậu nghiệm Jeffreys và quy ước khi số bài bằng 0:</strong> Trên mô hình đếm Poisson với tiên nghiệm không thông tin Jeffreys <code>Gamma(0,5; 0)</code> cho cường độ, phân phối hậu nghiệm của tổng số bài <code>Y</code> trong một tuần hoặc một kỳ gộp là <code>Gamma(Y + 0,5; scale = 1)</code>, sau đó nhân với hệ số quy đổi <code>10^6 / (D × mu_rate_daru_per10k)</code>. Khi <code>Y = 0</code>, cận dưới của khoảng 95% được quy ước đặt bằng <code>0,00</code> và cận trên lấy phân vị <code>97,5%</code> của <code>Gamma(0,5; 1)</code>.</p>
      </details>
    </section>

    <section class="card" id="mo-hinh-nham-o-dau">
      <h2>Mô hình có thể nhầm ở đâu?</h2>
      <p>Hai tác giả đã rà soát mẫu 150 bài với sự hỗ trợ của AI. Kết quả đối chiếu cho thấy mô hình gặp hai loại sai số.</p>
      <p>Trong số bài mô hình xếp vào nhóm nêu điểm chưa rõ, khoảng <strong>55,5%</strong> được tác giả xác nhận đúng. Trong số bài tác giả xác định có nêu điểm chưa rõ, mô hình tìm được khoảng <strong>21,3%</strong> (khoảng hậu nghiệm 95% từ <strong>9,3% đến 42,7%</strong>).</p>
      {scope_line_html}
      <p>Vì vậy, một tuần có điểm 0 vẫn có thể có bài mà mô hình bỏ sót. Kết quả trên mẫu kiểm tra chưa cho biết chính xác mô hình bỏ sót bao nhiêu bài trong từng tuần.</p>

      <details class="fold" open>
        <summary>Phân biệt bốn bước trong quy trình phân loại và kiểm tra</summary>
        <ul>
          <li><strong>Tập huấn luyện và mô hình chạy hằng tuần:</strong> Tập huấn luyện gồm 400 bài được gán nhãn theo bộ quy tắc mã hóa bằng <em>Gemini 4</em>. Từ tập này, nhóm tác giả huấn luyện mô hình hồi quy logistic đa nhiệm có hiệu chỉnh xác suất chạy cục bộ trên máy chủ cập nhật hằng tuần, không gọi mô hình ngôn ngữ lớn trên đám mây khi tính điểm tuần mới.</li>
          <li><strong>Lấy mẫu hai pha và trọng số (<code>N = 150</code>):</strong> Mẫu kiểm tra gồm 150 bài được chọn phân tầng theo ba nhóm dự đoán (60/60 bài dự đoán nêu điểm chưa rõ; 50/109 bài dự đoán viết về chính sách nhưng không nêu điểm chưa rõ; 40/231 bài còn lại). Khi ước lượng precision, recall và tỷ lệ nhầm dương tính <code>g = 0,070</code>, các tầng được nhân trọng số nghịch đảo xác suất chọn mẫu.</li>
          <li><strong>Vai trò của AI và phân xử của hai tác giả:</strong> Trên mẫu {lp['n_articles']} bài, AI đưa gợi ý nhãn trước. Huỳnh Tấn Tới và Trần Thị Mỹ Hướng đọc bài, chấm nhãn rồi phân xử {lp['n_adjudicated']} bài khác ý kiến. Sau phân xử, nhãn cuối cùng trùng với gợi ý của AI ở <strong>{fmt_int_vi(lp['n_cells_equal_ai'])}/{fmt_int_vi(lp['n_cells'])}</strong> ô nhãn. Vì cả hai người đều xem cùng gợi ý, hệ số đồng thuận (Krippendorff α từ 0,811 đến 0,949) có thể cao hơn mức của hai người chấm hoàn toàn độc lập. Các tỷ lệ 55,5% và 21,3% ở trên vì thế cũng phụ thuộc vào chất lượng gợi ý của AI; cần thêm một mẫu chấm mù, không có gợi ý, để kiểm tra lại.</li>
          <li><strong>Bài chỉ nói về nước ngoài:</strong> Từ tuần 14–20/12/2026, bài có tiêu đề nêu một nước khác và phần nội dung lấy được không nhắc đến Việt Nam thì không được tính vào VN-DARA và VN-DARU. Bản cố định v2.3.5 không có bước lọc này. Khi áp dụng thử quy tắc trên đường dẫn của 310 tuần, khoảng 3% số bài nêu điểm chưa rõ thuộc nhóm bị loại, nên số liệu từ tuần 14–20/12/2026 có thể thấp hơn một chút so với mức gốc.</li>
          <li><strong>Số tuần bằng 0 và mốc so sánh năm 2024:</strong> Trong 308 tuần gốc, có 152 tuần mô hình không ghi nhận bài nào nêu điểm chưa rõ, nên chỉ một bài cũng làm điểm tuần thay đổi mạnh. Trên số bài quan sát được, tỷ suất sau mốc thay đổi năm 2024 (khoảng 15/7–25/11/2024) cao gấp <code>3,61</code> lần trước đó (khoảng hậu nghiệm 95%: <code>2,68 – 4,89</code>); nhưng nếu ước lượng tự do tỷ lệ dương tính giả <code>g</code> chỉ từ số đếm gộp thì tỷ số còn <code>0,91</code> (<code>0,14 – 7,08</code>), cho thấy kết quả phụ thuộc mạnh vào giả định sai số.</li>
          <li><strong>So sánh với GDELT:</strong> Nhóm tác giả so sánh với 47 nguồn báo chí khác trong GDELT (tương quan theo tháng <code>r = 0,885</code>; theo tuần <code>r = 0,702</code> trên 301 tuần có dữ liệu). Cả hai nhóm nguồn đều dùng cùng mô hình phân loại, nên phép so sánh này chủ yếu giúp xem kết quả có thay đổi khi đổi nguồn báo hay không.</li>
        </ul>
      </details>
    </section>

    <section class="card" id="nen-tai-ban-nao">
      <h2>Nên tải bản nào?</h2>
      <p>Nếu muốn kiểm tra lại kết quả nghiên cứu, hãy tải bản <strong>v2.3.5</strong> trên Zenodo (<a href="https://doi.org/10.5281/zenodo.24855725" target="_blank" rel="noopener">DOI: 10.5281/zenodo.24855725</a>; DOI chung cho mọi phiên bản: <a href="https://doi.org/10.5281/zenodo.24855724" target="_blank" rel="noopener">10.5281/zenodo.24855724</a>). Bản này gồm <strong>308 tuần từ 4/1/2021 đến 29/11/2026</strong> và được giữ nguyên như khi công bố.</p>
      <p>Nếu muốn xem các tuần sau đó, hãy tải tệp cập nhật tại trang <a href="{base_path}du-lieu/">Tải dữ liệu và trích dẫn</a>. Với tuần mới, nhóm tác giả chỉ dùng dữ liệu đã có đến cuối tuần đó để điều chỉnh lượng tin. Bảng ghi rõ những tuần nào còn tạm tính.</p>
      <p style="font-size:14.4px;color:#374f5d;">Lưu ý: Ngay trong 308 tuần của bản v2.3.5 cũng có <code>{pm['n_right_edge_provisional_weeks']}</code> tuần cuối còn tạm tính (<code>is_provisional = 1</code>). Khi có thêm <code>{pm['n_appended_realtime_weeks']}</code> tuần bổ sung sau ngày 29/11/2026, tổng số dòng tạm tính trong tệp <code>{pm['n_weeks']}</code> tuần là <code>{pm['n_provisional_weeks']}</code> tuần — không đồng nhất số tuần bổ sung với tổng số tuần tạm tính. Khi trích dẫn các tuần mới từ tệp cập nhật, hãy ghi rõ tên tệp, kỳ tuần cuối và ngày truy cập thay vì gắn riêng DOI của bản cố định 308 tuần cho các tuần sau ngày 29/11/2026.</p>
      <p><a class="btn" href="{base_path}du-lieu/">Mở trang tải dữ liệu</a> <a class="btn btn-sec" href="{base_path}downloads/DATA_DICTIONARY.md">Xem giải thích các cột dữ liệu</a></p>
    </section>
"""
    meth_p = docs_dir / "phuong-phap" / "index.html"
    meth_p.parent.mkdir(parents=True, exist_ok=True)
    meth_p.write_text(
        _render_shell(
            title="Phương pháp tính chỉ số và giới hạn sử dụng — VN-DARU",
            description="Giải thích hai con số 13 tuần (41,01 và 40,36), giới hạn của mô hình trên mẫu 150 bài và cách chọn giữa bản nghiên cứu v2.3.5 với tệp cập nhật.",
            canonical_url=meth_canon,
            og_image_url=f"{site_base}assets/og-preview.png",
            base_path=base_path,
            gsc_token=gsc_token,
            json_ld_obj=None,
            breadcrumb_html=f'<a href="{base_path}">VN-DARU</a> / Phương pháp',
            body_html=meth_body,
            footer_disclaimer_vi=inst_disclaimer_vi,
        ),
        encoding="utf-8",
        newline="\n",
    )
    sitemap_entries.append((meth_canon, "2026-12-20"))

    # 5. Standalone Verification Page (/kiem-chung/) — Section 6 line 182
    ver_canon = f"{site_base}kiem-chung/"
    ver_body = f"""
    <section class="intro" id="range-verifier">
      <div class="eyebrow">Tra cứu và tự kiểm tra</div>
      <h1>Đối chiếu số liệu</h1>
      <p class="lead">Chọn một khoảng thời gian để xem điểm từng tuần và số bài của từng báo. Bạn có thể tải cùng khoảng dữ liệu để tự kiểm tra.</p>
      <p style="margin:12px 0 0;"><a class="btn" href="{base_path}#range-verifier">Chọn thời gian trên trang chủ</a></p>
    </section>
    <section class="card">
      <h2>Các số liệu dùng để đối chiếu</h2>
      <div class="table-scroll">
        <table>
          <thead><tr><th>Đại lượng</th><th>Giá trị kỳ hiện tại</th><th>Tệp nguồn</th></tr></thead>
          <tbody>
            <tr><td>Tổng số tuần trong tệp cập nhật</td><td><strong>{pm['n_weeks']} tuần</strong> (308 tuần trong bản v2.3.5 và {pm['n_appended_realtime_weeks']} tuần bổ sung; tổng cộng {pm['n_provisional_weeks']} tuần mang cờ tạm tính; kết thúc ngày {_esc(fmt_date_natural_vi(pm['period_end_sunday']))})</td><td><code>VN_DARU_Weekly_Index.csv</code></td></tr>
            <tr><td>Tuần gần nhất ({_esc(fmt_week_natural_vi(pm['period_end_monday'], pm['period_end_sunday']))})</td><td><strong>{pm['latest_n_dara']}</strong> bài về chính sách (VN-DARA: <code>{_esc(fmt_num_vi(pm['latest_dara']))}</code> điểm) · <strong>{pm['latest_n_daru']}</strong> bài nêu điểm chưa rõ (VN-DARU: <code>{_esc(fmt_num_vi(pm['latest_bbd']))}</code> điểm)</td><td><code>VN_DARU_10Papers_Panel.csv</code></td></tr>
            <tr><td>Điểm trung bình mỗi tuần trong 13 tuần ({_esc(fmt_span_from_to_vi(pm['period_13w_start_monday'], pm['period_end_sunday'], include_from_word=False))})</td><td><strong>{_esc(fmt_num_vi(pm['latest_13w_mean']))} điểm</strong> (cộng 13 điểm tuần chia cho 13; có {pm['latest_13w_n_daru']} bài nêu điểm chưa rõ trong {pm['latest_13w_n_dara']} bài về chính sách)</td><td><code>VN_DARU_Weekly_Index.csv</code></td></tr>
            <tr><td>Điểm gộp cả kỳ 13 tuần và khoảng hậu nghiệm 95%</td><td><strong>{_esc(fmt_num_vi(pm['latest_13w_pooled']))} điểm</strong> · Khoảng hậu nghiệm 95% của điểm gộp: từ <strong>{_esc(fmt_num_vi(pm['latest_13w_ci_lo']))}</strong> đến <strong>{_esc(fmt_num_vi(pm['latest_13w_ci_hi']))}</strong> điểm</td><td><code>scripts/vndaru_stats.py</code></td></tr>
            <tr><td>Tuần có điểm cao nhất kể từ 2021</td><td><strong>{_esc(fmt_num_vi(pm['peak_bbd']))} điểm</strong> vào tuần {_esc(fmt_week_natural_vi(pm['peak_week']))} ({_esc(pm['peak_event_vi'] or 'không gắn sự kiện')}; {pm['peak_n_daru']} bài nêu điểm chưa rõ)</td><td><code>VN_DARU_v23_Weekly_308wks.csv</code></td></tr>
            <tr><td>Câu hỏi pháp lý (rà soát ngày {_esc(rev_nat_s)})</td><td><strong>{pm['open_questions_now']} mục cần làm rõ</strong> (<code>{_esc(', '.join(pm['open_question_ids_now']))}</code>), <strong>{pm['other_questions_now']} mục vừa có quy định mới chờ xác nhận</strong> và <strong>{pm['resolved_questions_now']} mục đã có quy định</strong> trên tổng số {pm['total_questions_now']} câu hỏi</td><td><code>tab_licensing_open_questions_ledger.csv</code></td></tr>
          </tbody>
        </table>
      </div>
      <p style="margin-top:14px;">
        <a class="btn" href="{base_path}#range-verifier">Chọn thời gian trên trang chủ</a>
        <a class="btn btn-sec" href="{base_path}downloads/VN_DARU_Metadata.json">Xem tệp VN_DARU_Metadata.json</a>
      </p>
    </section>
"""
    ver_p = docs_dir / "kiem-chung" / "index.html"
    ver_p.parent.mkdir(parents=True, exist_ok=True)
    ver_p.write_text(
        _render_shell(
            title="Đối chiếu số liệu — VN-DARU",
            description="Chọn một khoảng thời gian để xem điểm từng tuần và số bài của từng báo. Bạn có thể tải cùng khoảng dữ liệu để tự kiểm tra.",
            canonical_url=ver_canon,
            og_image_url=f"{site_base}assets/og-preview.png",
            base_path=base_path,
            gsc_token=gsc_token,
            json_ld_obj=None,
            breadcrumb_html=f'<a href="{base_path}">VN-DARU</a> / Đối chiếu số liệu',
            body_html=ver_body,
            footer_disclaimer_vi=inst_disclaimer_vi,
        ),
        encoding="utf-8",
        newline="\n",
    )
    sitemap_entries.append((ver_canon, latest_period_end))

    # 6. Standalone Data Catalog Page (/du-lieu/) — Section 6 line 183 & Section 7 line 203
    dl_canon = f"{site_base}du-lieu/"
    meta_full = json.loads((dl_dir / "VN_DARU_Metadata.json").read_text(encoding="utf-8"))
    frz_man_rows = int(pm.get("manifest_frozen_rows", 38089))
    live_man_rows = int(pm.get("manifest_live_rows", 38189))
    key_files = [
        ("VN_DARU_v23_Weekly_308wks.csv", "Bản nghiên cứu cố định v2.3.5 (308 tuần từ 4/1/2021 đến 29/11/2026 — khớp DOI Zenodo)"),
        ("VN_DARU_Weekly_Simple.csv", "Tệp rút gọn dễ dùng: mỗi tuần một dòng, một cột điểm duy nhất, khớp với số hiển thị trên trang chủ"),
        ("VN_DARU_Weekly_Index.csv", f"Tệp chỉ số tuần cập nhật ({pm['n_weeks']} tuần: 308 tuần gốc và {pm['n_appended_realtime_weeks']} tuần bổ sung; tổng cộng {pm['n_provisional_weeks']} tuần mang cờ tạm tính)"),
        ("VN_DARU_v23_Monthly_2021_2026.csv", "Tệp chỉ số theo tháng thuộc bản v2.3.5 (71 tháng, từ 1/2021 đến 11/2026)"),
        ("VN_DARU_10Papers_Panel.csv", f"Số bài theo tuần của từng báo trong 10 báo được theo dõi ({pm['n_weeks']} tuần)"),
        ("VN_DARU_v23_Article_Manifest_Public.csv", f"Danh sách {fmt_int_vi(frz_man_rows)} đường dẫn bài báo đưa vào phân loại của bản cố định v2.3.5 (không lưu tiêu đề hay toàn văn bài báo; không phải số bài tính vào VN-DARU)"),
        ("VN_DARU_Article_Manifest_Public.csv", f"Danh sách {fmt_int_vi(live_man_rows)} đường dẫn bài báo đưa vào phân loại của bản cập nhật (kèm kết quả và xác suất của mô hình; không lưu tiêu đề hay toàn văn bài báo)"),
        ("VN_DARU_v23_Statutory_Ledger_19_Frozen.csv", "Bảng 19 câu hỏi pháp lý thuộc bản cố định v2.3.5 (rà soát ngày 29/11/2026)"),
        ("tab_licensing_open_questions_ledger.csv", f"Bảng {pm['total_questions_now']} câu hỏi pháp lý theo lần rà soát gần nhất (ngày {rev_nat_s})"),
        ("tab_b3_v22_firm_consortium_dossiers_85.csv", "Dữ liệu vốn điều lệ và lợi nhuận quý III/2024 của 85 doanh nghiệp niêm yết (tra cứu ngày 1/12/2026; không áp dụng giấy phép CC BY 4.0 cho số liệu BCTC bên thứ ba)"),
        ("tab_asean_eu_capital_and_custody_comparison.csv", "Bảng so sánh quy định về vốn, lưu ký và thuế tại Việt Nam, 5 nước ASEAN khác và EU (đính chính dòng Indonesia ngày 11/12/2026)"),
        ("VN_DARU_Policy_Brief_Issue01_2026H2.pdf", "Tóm tắt chính sách số 01 bản tiếng Việt (PDF thuộc bản lưu Zenodo v2.3.5)"),
        ("VN_DARU_Policy_Brief_Issue01_2026H2_EN.pdf", "Tóm tắt chính sách số 01 bản tiếng Anh (PDF thuộc bản lưu Zenodo v2.3.5 — xem đính chính Q16 thành Q12 ở bên dưới)"),
        ("DATA_DICTIONARY.md", "Giải thích các cột dữ liệu bằng tiếng Việt (Markdown)"),
        ("DATA_DICTIONARY_EN.md", "Giải thích các cột dữ liệu bằng tiếng Anh (Markdown)"),
        ("VN_DARU_Citation.bib", "Tệp trích dẫn BibTeX (.bib)"),
        ("VN_DARU_Citation.ris", "Tệp trích dẫn RIS (.ris)"),
        ("CITATION.cff", "Tệp CITATION.cff"),
    ]
    f_map = {x["file"]: x for x in meta_full.get("files", [])}
    dl_rows_html = "".join(
        f"<tr><td><a href=\"{base_path}downloads/{_esc(fn)}\"><code>{_esc(fn)}</code></a></td>"
        f"<td>{_esc(desc)}</td>"
        f"<td class=\"num\">{fmt_int_vi(f_map[fn]['bytes'])} B</td></tr>"
        for fn, desc in key_files
        if fn in f_map
    )
    sha_rows_html = "".join(
        f"<tr><td><code>{_esc(fn)}</code></td>"
        f"<td class=\"num\">{fmt_int_vi(f_map[fn]['bytes'])} B</td>"
        f"<td><code style=\"font-size:12px;word-break:break-all;\">{_esc(f_map[fn]['sha256'])}</code></td></tr>"
        for fn, _ in key_files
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
      <div class="eyebrow">Dữ liệu mở CC BY 4.0</div>
      <h1>Tải dữ liệu và trích dẫn</h1>
      <p class="lead">Nếu muốn kiểm tra lại kết quả nghiên cứu, hãy tải bản <strong>v2.3.5</strong> trên Zenodo. Bản này gồm 308 tuần từ 4/1/2021 đến 29/11/2026 và được giữ nguyên như khi công bố.</p>
      <p class="lead">Nếu muốn xem các tuần sau đó, hãy tải tệp cập nhật bên dưới. Với tuần mới, nhóm tác giả chỉ dùng dữ liệu đã có đến cuối tuần đó để điều chỉnh lượng tin và ghi rõ những tuần nào còn tạm tính.</p>
      <div class="meta-line">
        <a class="btn" href="https://zenodo.org/records/24855725" target="_blank" rel="noopener">Tải bản nghiên cứu v2.3.5 · 308 tuần</a>
        <a class="btn btn-sec" href="{base_path}downloads/VN_DARU_Weekly_Index.csv" download>Tải số liệu cập nhật (CSV)</a>
      </div>
    </section>

    <section class="card">
      <h2>Các tệp có thể tải</h2>
      <div class="table-scroll">
        <table>
          <thead><tr><th>Tên tệp</th><th>Nội dung</th><th class="num">Dung lượng</th></tr></thead>
          <tbody>{dl_rows_html}</tbody>
        </table>
      </div>
      <p><a href="{base_path}{ERRATUM_REL_HREF}#policy-brief-issue01-en">Đính chính trang 2 bản tiếng Anh của Tóm tắt chính sách số 01</a> · Mã đúng là Q12 thay cho Q16. Tệp gốc trên Zenodo được giữ nguyên.</p>
      <details class="fold">
        <summary>Kiểm tra tệp tải về</summary>
        <p style="margin:8px 0;font-size:13.8px;color:#374f5d;">Đối chiếu mã băm SHA-256 bên dưới để chắc chắn tệp tải về không bị lỗi hoặc thay đổi:</p>
        <div class="table-scroll">
          <table>
            <thead><tr><th>Tên tệp</th><th class="num">Dung lượng</th><th>Mã SHA-256</th></tr></thead>
            <tbody>{sha_rows_html}</tbody>
          </table>
        </div>
      </details>
    </section>

    <section class="card">
      <h2>Cách trích dẫn bộ dữ liệu v2.3.5</h2>
      <pre class="cite">Huynh, T. T., &amp; Tran, T. M. H. (2026). VN-DARU and VN-DARA: Weekly and Monthly Indices of Digital-Asset Regulatory Uncertainty and Regulatory Attention in Vietnam, 2021–2026 (Version 2.3.5) [Data set]. Zenodo. https://doi.org/10.5281/zenodo.24855725 (Concept DOI: https://doi.org/10.5281/zenodo.24855724)</pre>
      <p style="font-size:14.2px;color:#374f5d;margin-top:10px;">Khi trích dẫn các tuần bổ sung từ tệp cập nhật sau ngày 29/11/2026, vui lòng ghi rõ tên tệp <code>VN_DARU_Weekly_Index.csv</code>, kỳ tuần cuối (hiện đến ngày <strong>{_esc(fmt_date_natural_vi(pm['period_end_sunday']))}</strong>) và ngày truy cập.</p>
    </section>

    <section class="card">
      <h2>Nguồn bên thứ ba và phạm vi giấy phép</h2>
      <p style="margin:0;">Nhóm tác giả công bố bộ chỉ số chính, danh sách đường dẫn phân loại và bảng câu hỏi pháp lý theo giấy phép CC BY 4.0. Dữ liệu đối chiếu từ <em>GDELT Project</em> (Leetaru &amp; Schrodt, 2013; truy vấn lần cuối ngày 2/12/2026) tuân theo điều khoản của GDELT. Các chỉ tiêu báo cáo tài chính quý III/2024 của 85 doanh nghiệp được tra cứu từ nguồn công bố công khai qua <em>Vietcap IQ-Insight</em> và <em>Simplize</em> ngày 1/12/2026; giấy phép CC BY 4.0 của dự án không áp dụng cho số liệu tài chính bên thứ ba. Dự án không lưu hay phân phối lại tiêu đề và toàn văn bài báo.</p>
    </section>
"""
    dl_p = docs_dir / "du-lieu" / "index.html"
    dl_p.parent.mkdir(parents=True, exist_ok=True)
    dl_p.write_text(
        _render_shell(
            title="Tải dữ liệu và trích dẫn — VN-DARU (v2.3.5 & CSV cập nhật)",
            description="Tải bản nghiên cứu cố định VN-DARU v2.3.5 (308 tuần trên Zenodo) hoặc tệp CSV cập nhật hằng tuần, kèm mã kiểm tra tệp và mẫu trích dẫn.",
            canonical_url=dl_canon,
            og_image_url=f"{site_base}assets/og-preview.png",
            base_path=base_path,
            gsc_token=gsc_token,
            json_ld_obj=dataset_ld,
            breadcrumb_html=f'<a href="{base_path}">VN-DARU</a> / Tải dữ liệu và trích dẫn',
            body_html=dl_body,
            footer_disclaimer_vi=inst_disclaimer_vi,
        ),
        encoding="utf-8",
        newline="\n",
    )
    sitemap_entries.append((dl_canon, latest_period_end))

    # 7. Extended Research Page (/nghien-cuu-mo-rong/) — Section 6 lines 184-185 & Section 7 line 204
    ext_canon = f"{site_base}nghien-cuu-mo-rong/"
    cap_vi_map = editorial_doc.get("asean_capital_7_vi", {})
    asean_rows_h_list = []
    for r in portal_bundle.get("asean_capital_7", []):
        jc = str(r.get("jurisdiction_code", "")).strip()
        j_vi = cap_vi_map.get(jc, {})
        j_name = j_vi.get("jurisdiction_name_vi") or r.get("jurisdiction_name", "")
        j_reg = j_vi.get("primary_regulator_vi") or r.get("primary_regulator", "")
        j_cap = j_vi.get("min_capital_rule_vi") or r.get("min_capital_rule", "")
        j_cust = j_vi.get("client_custody_segregation_vi") or r.get("client_custody_segregation", "")
        j_tax = j_vi.get("tax_and_travel_rule_vi") or r.get("tax_and_travel_rule", "")
        j_chk = j_vi.get("verification_note_vi") or fmt_date_natural_vi(r.get("last_checked_date"))
        asean_rows_h_list.append(
            f"<tr><td><strong>{_esc(j_name)}</strong><br/><small style='color:#455e69;'>{_esc(j_reg)}</small></td>"
            f"<td>{_esc(j_cap)}</td>"
            f"<td>{_esc(j_cust)}</td>"
            f"<td>{_esc(j_tax)}</td>"
            f"<td><small>{_esc(j_chk)}</small></td></tr>"
        )
    asean_rows_h = "".join(asean_rows_h_list)

    ext_body = f"""
    <section class="intro">
      <div class="eyebrow">Nghiên cứu mở rộng</div>
      <h1>Vốn của doanh nghiệp niêm yết và quy định về tài sản số</h1>
      <p class="lead">Trong 85 doanh nghiệp được khảo sát, có 67 doanh nghiệp thuộc các ngành ngân hàng, chứng khoán và công nghệ. 18 doanh nghiệp ngoài ngành tài chính được dùng làm nhóm đối chứng.</p>
    </section>

    <section class="card">
      <h2>1. Vốn điều lệ của 85 doanh nghiệp niêm yết · Quý III/2024</h2>
      <p><strong>Đơn vị và nguồn số liệu:</strong> Toàn bộ chỉ tiêu vốn chủ sở hữu, vốn điều lệ, tổng tài sản và lợi nhuận sau thuế 4 quý gần nhất tính bằng <strong>tỷ đồng</strong> trên báo cáo tài chính <strong>quý III/2024</strong> theo chuẩn mực kế toán Việt Nam, tra cứu qua <em>Vietcap IQ-Insight</em> và <em>Simplize</em> ngày <strong>1/12/2026</strong> (giấy phép CC BY 4.0 không áp dụng cho số liệu tài chính bên thứ ba).</p>
      <p><strong>Phạm vi so sánh:</strong> Phép đối chiếu này so sánh vốn điều lệ của <em>công ty mẹ niêm yết</em> với các ngưỡng vốn đặt ra cho đơn vị vận hành sàn. Theo Điều 8 Nghị quyết 05/2025/NQ-CP, tổ chức tham gia thí điểm phải lập pháp nhân riêng vận hành sàn và đáp ứng đồng thời điều kiện về vốn điều lệ tối thiểu 10.000 tỷ đồng, tỷ lệ góp vốn của các tổ chức và kết quả kinh doanh có lãi. Vì vậy, bảng chỉ hiển thị trạng thái <strong>“Đạt mức vốn so sánh”</strong> hoặc <strong>“Dưới mức vốn so sánh”</strong> (hoặc kết quả của từng điều kiện khi xét thêm lợi nhuận), không kết luận doanh nghiệp nào đủ điều kiện cấp phép.</p>
      <p>Trên mẫu <strong>67 doanh nghiệp</strong> thuộc ba ngành ngân hàng (27), chứng khoán (28) và công nghệ (12) ở quý III/2024, có <strong>24 trong 67 doanh nghiệp (35,8%)</strong> đạt đồng thời vốn điều lệ từ 10.000 tỷ đồng và lợi nhuận sau thuế 4 quý dương; trong riêng nhóm chứng khoán có <strong>3 trong 28 công ty (10,7%)</strong>.</p>
      <p>
        <a class="btn" href="{base_path}#firm-simulator">Mở bảng tra cứu và bộ lọc 85 doanh nghiệp →</a>
        <a class="btn btn-sec" href="{base_path}downloads/tab_b3_v22_firm_consortium_dossiers_85.csv" download>Tải tệp 85 doanh nghiệp (CSV)</a>
      </p>
    </section>

    <section class="card">
      <h2>2. So sánh quy định tại Việt Nam, 5 nước ASEAN và EU</h2>
      <p>Bảng so sánh quy định tại Việt Nam, 5 nước ASEAN khác và quy định của EU về thị trường tài sản mã hóa (MiCA). Trong bảng dưới đây, <em>Travel Rule</em> là yêu cầu về thông tin người chuyển và người nhận đi kèm giao dịch tài sản ảo theo khuyến nghị của Lực lượng đặc nhiệm tài chính (FATF). Bản dịch tóm tắt nhằm hỗ trợ tra cứu, tên văn bản gốc được giữ nguyên để đối chiếu nguồn.</p>
      <div class="table-scroll">
        <table>
          <thead><tr><th>Quốc gia hoặc khu vực và cơ quan quản lý</th><th>Vốn tối thiểu và tỷ lệ sở hữu</th><th>Tách riêng tài sản của khách hàng</th><th>Thuế, Travel Rule và mức phạt</th><th>Tình trạng kiểm tra</th></tr></thead>
          <tbody>{asean_rows_h}</tbody>
        </table>
      </div>
      <p style="margin-top:12px;"><a class="btn btn-sec" href="{base_path}#asean-mica">Xem bảng đầy đủ và cửa sổ điều khoản trên trang chủ →</a></p>
    </section>
"""
    ext_p = docs_dir / "nghien-cuu-mo-rong" / "index.html"
    ext_p.parent.mkdir(parents=True, exist_ok=True)
    ext_p.write_text(
        _render_shell(
            title="Vốn của doanh nghiệp niêm yết và quy định về tài sản số — VN-DARU",
            description="Trong 85 doanh nghiệp được khảo sát, có 67 doanh nghiệp thuộc các ngành ngân hàng, chứng khoán và công nghệ, cùng bảng so sánh quy định tại Việt Nam, 5 nước ASEAN và EU (MiCA).",
            canonical_url=ext_canon,
            og_image_url=f"{site_base}assets/og-preview.png",
            base_path=base_path,
            gsc_token=gsc_token,
            json_ld_obj=None,
            breadcrumb_html=f'<a href="{base_path}">VN-DARU</a> / Nghiên cứu mở rộng',
            body_html=ext_body,
            footer_disclaimer_vi=inst_disclaimer_vi,
        ),
        encoding="utf-8",
        newline="\n",
    )
    sitemap_entries.append((ext_canon, "2026-12-11"))

    # 8. Write canonical docs/sitemap.xml
    seen_locs: set[str] = set()
    sm_lines = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for loc_u, lmod in sitemap_entries:
        if loc_u in seen_locs:
            continue
        seen_locs.add(loc_u)
        sm_lines.append(f"  <url><loc>{_esc(loc_u)}</loc><lastmod>{_esc(lmod)}</lastmod></url>")
    sm_lines.append("</urlset>\n")
    (docs_dir / "sitemap.xml").write_text("\n".join(sm_lines), encoding="utf-8", newline="\n")

    # 9. Write Atom 1.0 docs/feed.xml (timezone-aware ICT timestamps; feed.updated == max entry.updated)
    ict_tz = dt.timezone(dt.timedelta(hours=7))
    entry_blocks: list[str] = []
    entry_dts: list[dt.datetime] = []
    for snap in snapshots[:20]:
        ws, we = snap["week_start"], snap["week_end"]
        cm = snap.get("closing_monday_cycle") or (dt.date.fromisoformat(we) + dt.timedelta(days=1)).isoformat()
        cm_d = dt.date.fromisoformat(str(cm))
        entry_dt = dt.datetime(cm_d.year, cm_d.month, cm_d.day, 8, 0, 0, tzinfo=ict_tz)
        nar_v = snap["narrative"]["vi"]
        eu = f"{site_base}ban-tin/{ws}/"
        note_v = notes_by_week_vi.get(ws)
        if note_v and note_v.get("published_on"):
            nd = dt.date.fromisoformat(str(note_v["published_on"]))
            note_dt = dt.datetime(nd.year, nd.month, nd.day, 8, 0, 0, tzinfo=ict_tz)
            if note_dt > entry_dt:
                entry_dt = note_dt
        entry_dts.append(entry_dt)
        upd_iso = entry_dt.isoformat()

        base_share_t = nar_v.get("share_title") or f"VN-DARU tuần {fmt_week_natural_vi(ws, we)}"
        e_title = f"{base_share_t} · Ghi chú: {note_v['title']}" if note_v else base_share_t
        delta_prefix = f"{nar_v['change_line']} " if nar_v.get("change_line") else ""
        e_sum = f"{delta_prefix}{nar_v.get('lead_brief', '')}".strip()
        if note_v:
            e_sum = f"[Ghi chú thứ Hai — {note_v['author']['name_vi']}]: {note_v['excerpt']} | {e_sum}"
        entry_blocks.append(
            f"""  <entry>
    <id>{_esc(eu)}</id>
    <title>{_esc(e_title)}</title>
    <link href="{_esc(eu)}" rel="alternate" />
    <updated>{_esc(upd_iso)}</updated>
    <author><name>{_esc(note_v['author']['name_vi'] if note_v else 'Bản tin tự động VN-DARU (nguồn dữ liệu: Huỳnh Tấn Tới và Trần Thị Mỹ Hướng)')}</name></author>
    <summary>{_esc(e_sum)}</summary>
  </entry>"""
        )

    if entry_dts:
        feed_updated = max(entry_dts).isoformat()
    else:
        lp_d = dt.date.fromisoformat(str(latest_period_end))
        feed_updated = dt.datetime(lp_d.year, lp_d.month, lp_d.day, 8, 0, 0, tzinfo=ict_tz).isoformat()

    feed_xml = f"""<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom" xml:lang="vi">
  <id>{_esc(site_base)}</id>
  <title>VN-DARU — Chỉ số bất định pháp lý về tài sản số tại Việt Nam</title>
  <subtitle>Bản tin theo tuần từ dữ liệu của 10 báo trong nước và Ghi chú thứ Hai của tác giả (Huỳnh Tấn Tới và Trần Thị Mỹ Hướng)</subtitle>
  <link href="{_esc(site_base)}feed.xml" rel="self" type="application/atom+xml" />
  <link href="{_esc(site_base)}" rel="alternate" type="text/html" />
  <updated>{_esc(feed_updated)}</updated>
  <rights>CC BY 4.0 — Huỳnh Tấn Tới và Trần Thị Mỹ Hướng (DOI: 10.5281/zenodo.24855725)</rights>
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
