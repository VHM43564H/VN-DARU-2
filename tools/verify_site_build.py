#!/usr/bin/env python3
"""
VN-DARU Cross-Artifact Site, Report, SEO & Editorial Build Verifier
-------------------------------------------------------------------
Verifies internal and cross-format consistency across CSVs, JSON/JS bundles,
Markdown/HTML/PDF Latest bulletins, 1200x630 Open Graph PNGs, static HTML pages,
JSON-LD schemas, sitemap.xml, feed.xml, and editorial draft-exclusion rules.

Exits 0 when all checks pass, 1 when any mismatch or governance violation is detected.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import struct
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from bs4 import BeautifulSoup
import pandas as pd


def verify_content_guards(repo_root: Path, portal: dict[str, Any], legal_rev: dict[str, Any], week_start: str, week_end: str) -> list[str]:
    """Blocks publication when the legal table, scope check, label disclosure or reader CSV drift from their sources."""
    from content_guards import PENDING_STATUS, announces_new_instrument, label_provenance, load_legal_watch
    from vndaru_stats import fmt_int_vi, resolve_effective_ledger

    errs: list[str] = []
    docs, dl, pm = repo_root / "docs", repo_root / "docs" / "downloads", portal["meta"]
    watch = load_legal_watch(repo_root)
    if not watch:
        return ["Missing content/legal_reviews/instrument_watch.json"]

    # A. Live ledger = approved snapshot + instruments not considered by that review
    _, summary, raw = resolve_effective_ledger(repo_root, legal_rev, week_start, week_end)
    if (dl / "tab_licensing_open_questions_ledger.csv").read_bytes() != raw:
        errs.append("Live ledger CSV differs from approved snapshot plus instrument watch")
    by_id = {r["question_id"]: r for r in portal["ledger_19"]}
    for ins in summary.get("instruments", []):
        for af in ins["affects"]:
            row = by_id[af["question_id"]]
            if af["effect"] == "answers_question" and row["adjudicated_status"] == "OPEN":
                errs.append(f"{af['question_id']} is still OPEN although {ins['id']} ({ins['issued_date']}) answers it")
            if af["note_vi"] not in row["scope_note_vi"]:
                errs.append(f"{af['question_id']} does not show the note for {ins['id']}")
            if row["adjudicated_status"] == PENDING_STATUS and not row.get("effective_date") and ins.get("effective_date"):
                errs.append(f"{af['question_id']} is missing the effective date of {ins['id']}")

    # B. A new review may only be approved after both authors dealt with every instrument known on that date
    reg = json.loads((repo_root / "content" / "legal_reviews" / "review_registry.json").read_text(encoding="utf-8"))
    for rv in reg["reviews"]:
        if rv.get("approved") and str(rv["reviewed_date"]) >= str(watch["checked_on"]):
            left = [i["id"] for i in watch["instruments"] if i["issued_date"] <= rv["reviewed_date"] and i["id"] not in (rv.get("instruments_considered") or [])]
            if left:
                errs.append(f"Review {rv['review_id']} does not list these instruments in instruments_considered: {left}")
            if not {"huynh-tan-toi", "tran-thi-my-huong"} <= {str(a.get("id")) for a in rv.get("reviewers", [])}:
                errs.append(f"Review {rv['review_id']} is not signed by both co-authors")

    # C. The press scanner must keep recognising the headline that was missed in November 2026
    if not announces_new_instrument("https://x.vn/bo-luat-hinh-su-sua-doi-bo-sung-toi-danh-ve-tai-san-ma-hoa-post401812.html"):
        errs.append("Press scanner no longer detects the Penal Code headline (regression)")

    # D. Method page discloses how many final labels equal the AI pre-fill
    lp = label_provenance(dl)
    frac = f"{fmt_int_vi(lp['n_cells_equal_ai'])}/{fmt_int_vi(lp['n_cells'])}"
    meth = (docs / "phuong-phap" / "index.html").read_text(encoding="utf-8")
    if frac not in meth or frac not in (docs / "index.html").read_text(encoding="utf-8"):
        errs.append(f"Label provenance {frac} is not disclosed on the homepage and method page")
    if "độc lập đọc, chấm nhãn" in meth:
        errs.append("Method page claims independent labelling although both coders saw the AI suggestions")

    # E. Main download button points to the reader CSV
    if 'href="downloads/VN_DARU_Weekly_Simple.csv" id="btnHeroLiveCsv"' not in (docs / "index.html").read_text(encoding="utf-8"):
        errs.append("Homepage download button must point to VN_DARU_Weekly_Simple.csv")

    # F. Confirmed foreign-only articles are disclosed next to the headline score
    sc = pm.get("scope_check_13w") or {}
    if sc.get("n_foreign_confirmed") and sc.get("line_vi") not in (docs / "index.html").read_text(encoding="utf-8"):
        errs.append("Confirmed foreign-only articles are counted but not disclosed on the homepage")
    return errs


def read_png_dimensions(png_path: Path) -> tuple[int, int]:
    data = png_path.read_bytes()
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        raise ValueError(f"Not a valid PNG file: {png_path}")
    width, height = struct.unpack(">II", data[16:24])
    return int(width), int(height)


def verify_pdf_file(pdf_path: Path) -> list[str]:
    errs: list[str] = []
    if not pdf_path.is_file():
        return [f"Missing PDF report: {pdf_path.name}"]
    raw = pdf_path.read_bytes()
    if len(raw) < 10_000:
        errs.append(f"PDF {pdf_path.name} suspiciously small ({len(raw)} bytes)")
    if not raw.startswith(b"%PDF-"):
        errs.append(f"PDF {pdf_path.name} missing %PDF- header")
    if b"%%EOF" not in raw[-2048:]:
        errs.append(f"PDF {pdf_path.name} missing %%EOF trailer")
    # Inspect lines individually. PDF extractors may group colliding body and footer lines.
    import pymupdf

    with pymupdf.open(str(pdf_path)) as doc:
        if len(doc) != 2:
            errs.append(f"PDF {pdf_path.name} expected 2 pages, got {len(doc)}")
        for pno, page in enumerate(doc, 1):
            lines = []
            for block in page.get_text("dict", flags=pymupdf.TEXTFLAGS_TEXT)["blocks"]:
                for line in block.get("lines", []):
                    text = "".join(span["text"] for span in line["spans"]).strip()
                    if text:
                        lines.append((line["bbox"], text))
            footer = [item for item in lines if re.match(rf"^(Trang|Page)\s+{pno}\s*/\s*2\b", item[1])]
            if len(footer) != 1:
                errs.append(f"PDF {pdf_path.name} page {pno} missing or duplicate footer")
                continue
            footer_y = footer[0][0][1]
            for box, text in lines:
                if (box, text) != footer[0] and box[3] > footer_y + 0.5:
                    errs.append(f"PDF {pdf_path.name} page {pno} body text overlaps footer: {text[:60]!r}")
    return errs


def map_site_url_to_local_path(url: str, site_base: str, docs_dir: Path) -> Path | None:
    clean_u = url.split("#", 1)[0].split("?", 1)[0]
    if not clean_u.startswith(site_base):
        return None
    rel = clean_u[len(site_base) :]
    if not rel or rel.endswith("/"):
        return docs_dir / rel.strip("/") / "index.html" if rel.strip("/") else docs_dir / "index.html"
    cand = docs_dir / rel
    if cand.is_dir():
        return cand / "index.html"
    return cand


def verify_repository_build(repo_root: Path) -> list[str]:
    scripts_dir = repo_root / "scripts"
    if str(scripts_dir) not in sys.path:
        sys.path.insert(0, str(scripts_dir))

    from notes_engine import inspect_note_file, load_authors_registry, load_notes_catalog  # type: ignore
    from vndaru_stats import (  # type: ignore
        compute_13w_summary,
        extract_validated_weekly_table,
        fmt_date_vi,
        fmt_num_en,
        fmt_num_vi,
        read_and_validate_ledger,
        resolve_approved_legal_review,
    )

    errors: list[str] = []
    docs_dir = repo_root / "docs"
    dl_dir = docs_dir / "downloads"
    data_dir = docs_dir / "data"
    rep_dir = docs_dir / "reports"

    site_cfg_p = repo_root / "models" / "site_config.json"
    site_cfg = json.loads(site_cfg_p.read_text(encoding="utf-8")) if site_cfg_p.is_file() else {}
    site_origin = str(site_cfg.get("site_origin", "https://vhm43564h.github.io")).rstrip("/")
    base_path = "/" + str(site_cfg.get("base_path", "/VN-DARU-2/")).strip("/") + "/"
    site_base = site_origin + base_path

    # 1. Source CSV ground truth
    wk_df = pd.read_csv(dl_dir / "VN_DARU_Weekly_Index.csv")
    sc_cfg = json.loads((repo_root / "models" / "v22_scaling_constants.json").read_text(encoding="utf-8"))
    mu_u = float(sc_cfg["mu_rate_daru_per10k"])
    vtab = extract_validated_weekly_table(wk_df, mu_per10k=mu_u, n_frozen=308)
    s13 = compute_13w_summary(wk_df, mu_u, n_frozen=308)

    period_end_monday = str(vtab["week"].iloc[-1])
    period_end_sunday = (dt.date.fromisoformat(period_end_monday) + dt.timedelta(days=6)).isoformat()
    led_info = read_and_validate_ledger(dl_dir / "tab_licensing_open_questions_ledger.csv")
    legal_rev = resolve_approved_legal_review(repo_root, as_of_date=period_end_sunday)

    # 2. Metadata & JSON/JS bundle checks
    meta_json = json.loads((dl_dir / "VN_DARU_Metadata.json").read_text(encoding="utf-8"))
    portal_json_txt = (data_dir / "vndaru_portal_data.json").read_text(encoding="utf-8").strip()
    portal_js_txt = (data_dir / "vndaru_portal_data.js").read_text(encoding="utf-8").strip()
    portal_data = json.loads(portal_json_txt)
    if not portal_js_txt.startswith("window.VNDARU_DATA = ") or not portal_js_txt.endswith(";"):
        errors.append("vndaru_portal_data.js wrapper malformed")
    else:
        js_inner = portal_js_txt[len("window.VNDARU_DATA = ") : -1].strip()
        if json.loads(js_inner) != portal_data:
            errors.append("vndaru_portal_data.js diverges from vndaru_portal_data.json")

    rep_json_txt = (data_dir / "vndaru_weekly_report.json").read_text(encoding="utf-8").strip()
    rep_js_txt = (data_dir / "vndaru_weekly_report.js").read_text(encoding="utf-8").strip()
    rep_data = json.loads(rep_json_txt)
    if not rep_js_txt.startswith("window.VNDARU_WEEKLY_REPORT = ") or not rep_js_txt.endswith(";"):
        errors.append("vndaru_weekly_report.js wrapper malformed")
    else:
        rjs_inner = rep_js_txt[len("window.VNDARU_WEEKLY_REPORT = ") : -1].strip()
        if json.loads(rjs_inner) != rep_data:
            errors.append("vndaru_weekly_report.js diverges from vndaru_weekly_report.json")

    pm = portal_data.get("meta", {})
    rm = rep_data.get("metrics", {})

    if int(meta_json.get("n_weeks", -1)) != len(wk_df) or int(pm.get("n_weeks", -1)) != len(wk_df) or int(rep_data.get("n_total_weeks", -1)) != len(wk_df):
        errors.append(f"Total week count mismatch across metadata/portal/report vs CSV ({len(wk_df)})")
    if (
        meta_json.get("period_end_monday") != period_end_monday
        or pm.get("period_end_monday") != period_end_monday
        or rep_data.get("week_start") != period_end_monday
    ):
        errors.append(f"Latest week_start mismatch across metadata/portal/report vs CSV ({period_end_monday})")

    # 13-week change explanation & continuity invariants
    ch13 = rep_data.get("change_13w") or {}
    if len(wk_df) >= 14:
        if not ch13.get("available"):
            errors.append(f"vndaru_weekly_report.json change_13w unavailable despite len(wk_df)={len(wk_df)}")
        else:
            if abs(float(ch13.get("current_mean_raw", -1.0)) - float(s13["ma13_daru_raw"])) > 1e-9:
                errors.append(
                    f"change_13w.current_mean_raw ({ch13.get('current_mean_raw')}) != s13.ma13_daru_raw ({s13['ma13_daru_raw']})"
                )
            inc_sc = float((ch13.get("incoming") or {}).get("score", 0.0))
            out_sc = float((ch13.get("outgoing") or {}).get("score", 0.0))
            exp_d = (inc_sc - out_sc) / 13.0
            got_d = float(ch13.get("current_mean_raw", 0.0)) - float(ch13.get("previous_mean_raw", 0.0))
            if abs(exp_d - got_d) > 1e-9 or abs(float(ch13.get("delta_raw", 0.0)) - got_d) > 1e-9:
                errors.append("change_13w incoming/outgoing identity violation > 1e-9")

    # Automated narratives must never carry personal author signatures
    rep_nar_vi = (rep_data.get("narrative") or {}).get("vi") or {}
    rep_nar_en = (rep_data.get("narrative") or {}).get("en") or {}
    for auto_blob in (
        rep_nar_vi.get("change_line", ""),
        rep_nar_vi.get("change_reason", ""),
        rep_nar_vi.get("change_meaning", ""),
        json.dumps(rep_nar_vi.get("followup") or {}, ensure_ascii=False),
        json.dumps(rep_nar_vi.get("next_question") or {}, ensure_ascii=False),
        rep_nar_en.get("change_line", ""),
        rep_nar_en.get("change_reason", ""),
        json.dumps(rep_nar_en.get("followup") or {}, ensure_ascii=False),
        json.dumps(rep_nar_en.get("next_question") or {}, ensure_ascii=False),
    ):
        if "Huỳnh Tấn Tới" in auto_blob or "Huynh Tan Toi" in auto_blob:
            errors.append("Automated 13w explanation or weekly question contains personal author name")

    # Clean-clone self-containment checks (human validation & spillover posteriors must not vanish!)
    vs = meta_json.get("validation_summary", {})
    if "stream10_precision_daru" not in vs or "stream10_se_daru" not in vs:
        errors.append("VN_DARU_Metadata.json lost stream10 human validation metrics (sibling-repo leak)")
    if not portal_data.get("spillovers"):
        errors.append("vndaru_portal_data.json has empty spillovers array (clean-clone regression loss)")

    # Key 13-week & legal-review metrics synchronization
    checks_float = [
        ("pm.latest_13w_mean", pm.get("latest_13w_mean"), s13["ma13_daru"]),
        ("rm.ma13_daru", rm.get("ma13_daru"), s13["ma13_daru"]),
        ("pm.latest_13w_pooled", pm.get("latest_13w_pooled"), s13["pooled13_daru"]),
        ("rm.pooled13_daru", rm.get("pooled13_daru"), s13["pooled13_daru"]),
        ("pm.latest_13w_ci_lo", pm.get("latest_13w_ci_lo"), s13["ci13_lo"]),
        ("rm.ci13_lo", rm.get("ci13_lo"), s13["ci13_lo"]),
        ("pm.latest_13w_ci_hi", pm.get("latest_13w_ci_hi"), s13["ci13_hi"]),
        ("rm.ci13_hi", rm.get("ci13_hi"), s13["ci13_hi"]),
    ]
    for lbl, got, exp in checks_float:
        if got is None or abs(float(got) - float(exp)) > 1e-6:
            errors.append(f"Metric mismatch on {lbl}: got {got}, expected {exp}")

    if pm.get("open_question_ids_now") != led_info["open_question_ids"] or rm.get("open_question_ids") != led_info["open_question_ids"]:
        errors.append(
            f"Open question IDs mismatch: portal={pm.get('open_question_ids_now')}, report={rm.get('open_question_ids')}, ledger={led_info['open_question_ids']}"
        )
    if legal_rev["verified"]:
        if pm.get("legal_ledger_vn_reviewed_date") != legal_rev["reviewed_date"]:
            errors.append(f"Portal legal review date {pm.get('legal_ledger_vn_reviewed_date')} != {legal_rev['reviewed_date']}")
        if (rep_data.get("legal_review") or {}).get("reviewed_date") != legal_rev["reviewed_date"]:
            errors.append("Weekly report legal_review.reviewed_date mismatch")

    # Quantitative claim metadata schema check
    q_claims = rep_data.get("quantitative_claims", [])
    if len(q_claims) < 5:
        errors.append("vndaru_weekly_report.json missing structured quantitative_claims array")
    for qc in q_claims:
        for req_k in ("claim_id", "period", "metric", "value", "unit", "is_provisional", "verifier_url"):
            if req_k not in qc:
                errors.append(f"quantitative_claim missing field {req_k!r}: {qc}")
        if not str(qc.get("verifier_url", "")).startswith(site_base):
            errors.append(f"quantitative_claim verifier_url outside site_base: {qc.get('verifier_url')}")

    # 3. Latest Markdown, HTML & PDF report checks
    md_vi = (rep_dir / "VN_DARU_Weekly_Report_Latest.md").read_text(encoding="utf-8")
    md_en = (rep_dir / "VN_DARU_Weekly_Report_Latest_EN.md").read_text(encoding="utf-8")
    html_vi = (rep_dir / "VN_DARU_Weekly_Report_Latest.html").read_text(encoding="utf-8")
    html_en = (rep_dir / "VN_DARU_Weekly_Report_Latest_EN.html").read_text(encoding="utf-8")

    for name_t, txt_vi in (("Latest.md", md_vi), ("Latest.html", html_vi)):
        for expected_tok in (
            fmt_num_vi(s13["ma13_daru"]),
            fmt_num_vi(s13["pooled13_daru"]),
            fmt_num_vi(s13["ci13_lo"]),
            fmt_num_vi(s13["ci13_hi"]),
            *led_info["open_question_ids"],
        ):
            if expected_tok not in txt_vi:
                errors.append(f"{name_t} missing expected synchronized token {expected_tok!r}")
        if "Q16" in txt_vi:
            errors.append(f"{name_t} still contains nonexistent question code Q16")
        if re.search(r"4\s*tuần[^.]{0,140}nằm trong khoảng", txt_vi, re.I):
            errors.append(f"{name_t} contains prohibited 4-week vs 13-week within-interval claim")

    for name_t, txt_en in (("Latest_EN.md", md_en), ("Latest_EN.html", html_en)):
        for expected_tok in (
            fmt_num_en(s13["ma13_daru"]),
            fmt_num_en(s13["pooled13_daru"]),
            fmt_num_en(s13["ci13_lo"]),
            fmt_num_en(s13["ci13_hi"]),
            *led_info["open_question_ids"],
        ):
            if expected_tok not in txt_en:
                errors.append(f"{name_t} missing expected synchronized token {expected_tok!r}")
        if "Q16" in txt_en:
            errors.append(f"{name_t} still contains nonexistent question code Q16")
        if re.search(r"4-week[^.]{0,140}(lies within|within the 13-week)", txt_en, re.I):
            errors.append(f"{name_t} contains prohibited 4-week vs 13-week within-interval claim")

    errors.extend(verify_pdf_file(rep_dir / "VN_DARU_Weekly_Report_Latest.pdf"))
    errors.extend(verify_pdf_file(rep_dir / "VN_DARU_Weekly_Report_Latest_EN.pdf"))

    # 4. Open Graph PNG 1200x630 checks
    og_main = docs_dir / "assets" / "og-preview.png"
    if not og_main.is_file():
        errors.append("Missing docs/assets/og-preview.png")
    else:
        w_og, h_og = read_png_dimensions(og_main)
        if (w_og, h_og) != (1200, 630):
            errors.append(f"og-preview.png dimensions {(w_og, h_og)} != (1200, 630)")

    og_period = docs_dir / "assets" / "og" / f"ban-tin-{period_end_monday}.png"
    if not og_period.is_file():
        errors.append(f"Missing period OG card: docs/assets/og/ban-tin-{period_end_monday}.png")
    else:
        for og_p in sorted((docs_dir / "assets" / "og").glob("ban-tin-*.png")):
            wp, hp = read_png_dimensions(og_p)
            if (wp, hp) != (1200, 630):
                errors.append(f"{og_p.name} dimensions {(wp, hp)} != (1200, 630)")

    # 5. Homepage static HTML, CSS integrity & Peak Event Label Check
    css_p = docs_dir / "assets" / "style.css"
    if not css_p.is_file():
        errors.append("Missing docs/assets/style.css")
    else:
        css_txt = css_p.read_text(encoding="utf-8")
        if css_txt.count("{") != css_txt.count("}"):
            errors.append(f"docs/assets/style.css has unbalanced braces: {{={css_txt.count('{')} vs }}={css_txt.count('}')}")
        if 'html[data-theme="dark"]' not in css_txt:
            errors.append('docs/assets/style.css missing html[data-theme="dark"] theme block')

    idx_html_p = docs_dir / "index.html"
    idx_soup = BeautifulSoup(idx_html_p.read_text(encoding="utf-8"), "lxml")

    all_hbars = idx_soup.select(".hbar")
    inner_hbars = idx_soup.select("#hero13wBars > .hbar")
    if len(all_hbars) != 13 or len(inner_hbars) != 13:
        errors.append(
            f"docs/index.html 13-week bar DOM mismatch (idempotency check): total .hbar={len(all_hbars)}, direct #hero13wBars>.hbar={len(inner_hbars)} (expected 13)"
        )

    el_13w = idx_soup.find(id="kpi13wMean")
    if not el_13w or el_13w.get_text(strip=True) != fmt_num_vi(s13["ma13_daru"]):
        errors.append(
            f"docs/index.html #kpi13wMean mismatch: got {el_13w.get_text(strip=True) if el_13w else None}, expected {fmt_num_vi(s13['ma13_daru'])}"
        )
    if len(wk_df) >= 14:
        el_delta13 = idx_soup.find(id="heroDelta13w")
        exp_delta13 = str(rep_nar_vi.get("change_line") or "").strip()
        if not el_delta13 or el_delta13.has_attr("hidden") or el_delta13.get_text(strip=True) != exp_delta13:
            errors.append(
                f"docs/index.html #heroDelta13w mismatch: got {el_delta13.get_text(strip=True) if el_delta13 else None!r}, expected {exp_delta13!r}"
            )
        el_reason13 = idx_soup.find(id="heroReason13w")
        exp_reason13 = str(rep_nar_vi.get("change_short_reason") or "").strip()
        if not el_reason13 or el_reason13.get_text(strip=True) != exp_reason13:
            errors.append(
                f"docs/index.html #heroReason13w mismatch: got {el_reason13.get_text(strip=True) if el_reason13 else None!r}, expected {exp_reason13!r}"
            )
        el_chg_title = idx_soup.find(id="changeDetailsTitle")
        exp_chg_title = str(rep_nar_vi.get("change_title") or "").strip()
        if not el_chg_title or el_chg_title.get_text(strip=True) != exp_chg_title:
            errors.append(
                f"docs/index.html #changeDetailsTitle mismatch: got {el_chg_title.get_text(strip=True) if el_chg_title else None!r}, expected {exp_chg_title!r}"
            )
    ics_p = data_dir / "vn-daru-monday-reminder.ics"
    if not ics_p.is_file():
        errors.append("Missing docs/data/vn-daru-monday-reminder.ics")
    else:
        ics_txt = ics_p.read_text(encoding="utf-8")
        if "BEGIN:VCALENDAR" not in ics_txt or "END:VCALENDAR" not in ics_txt:
            errors.append("docs/data/vn-daru-monday-reminder.ics malformed VCALENDAR")
    el_open = idx_soup.find(id="kpiOpenQ")
    exp_open_str = f"{led_info['open_questions']} / {led_info['total_questions']}"
    if not el_open or el_open.get_text(strip=True) != exp_open_str:
        errors.append(
            f"docs/index.html #kpiOpenQ mismatch: got {el_open.get_text(strip=True) if el_open else None}, expected {exp_open_str}"
        )
    el_pk_sub = idx_soup.find(id="kpiPeakSub")
    if el_pk_sub and pm.get("peak_week") != "2025-03-03":
        pk_sub_txt = el_pk_sub.get_text(" ", strip=True)
        if "Chỉ thị 05" in pk_sub_txt or "Directive 05" in pk_sub_txt:
            errors.append(f"docs/index.html #kpiPeakSub hardcoded Directive 05 onto non-matching peak week {pm.get('peak_week')}")

    # 6. Editorial Draft & Unapproved Note Exclusion + Two-Mode Empty-Block Suppression Check
    notes_cat = load_notes_catalog(repo_root)
    approved_vi_weeks = {
        str(n.get("week_start"))
        for n in notes_cat.get("approved_notes", [])
        if str(n.get("language")) == "vi"
    }
    if "Tuần này chưa có ghi chú của tác giả" in idx_html_p.read_text(encoding="utf-8"):
        errors.append("docs/index.html still renders legacy empty 'Tuần này chưa có ghi chú của tác giả' placeholder")
    if period_end_monday not in approved_vi_weeks:
        el_mn_col = idx_soup.find(id="mondayNoteCol")
        el_mn_teaser = idx_soup.find(id="mondayNoteTeaser")
        el_mn_cont = idx_soup.find(id="mondayNoteContainer")
        if el_mn_col and not el_mn_col.has_attr("hidden"):
            errors.append("docs/index.html #mondayNoteCol must have hidden attribute when no note is approved for current week")
        if el_mn_teaser and not el_mn_teaser.has_attr("hidden"):
            errors.append("docs/index.html #mondayNoteTeaser must have hidden attribute when no note is approved for current week")
        if el_mn_cont and el_mn_cont.get("data-signed-note") == "true":
            errors.append("docs/index.html #mondayNoteContainer must not carry data-signed-note=true without an approved note")
    authors_map = load_authors_registry(repo_root)
    withheld_titles: list[str] = []
    notes_dir = repo_root / "content" / "notes"
    if notes_dir.is_dir():
        for md_p in sorted(notes_dir.glob("*.md")):
            if md_p.name.startswith("_"):
                continue
            info = inspect_note_file(md_p, repo_root, authors_map, base_path=base_path)
            if not info["is_publishable"] and len(info["title"]) >= 12:
                withheld_titles.append(info["title"])

    for forbidden_dir in (docs_dir / "notes", docs_dir / "content"):
        if forbidden_dir.exists():
            errors.append(f"Forbidden raw editorial directory inside public docs/: {forbidden_dir}")

    if withheld_titles:
        public_check_files = [
            data_dir / "vndaru_portal_data.json",
            idx_html_p,
        ]
        for extra_f in (docs_dir / "sitemap.xml", docs_dir / "feed.xml"):
            if extra_f.is_file():
                public_check_files.append(extra_f)
        if (docs_dir / "ban-tin").is_dir():
            public_check_files.extend(sorted((docs_dir / "ban-tin").rglob("*.html")))
        for pf in public_check_files:
            ptxt = pf.read_text(encoding="utf-8")
            for wt in withheld_titles:
                if wt in ptxt:
                    errors.append(f"Unapproved/withheld note title {wt!r} leaked into public file {pf.relative_to(repo_root)}")

    # 7. Static HTML Pages, Canonical URLs, OG Images, JSON-LD & hreflang Checks
    html_pages = [idx_html_p]
    for sub_folder in ("ban-tin", "tac-gia", "phuong-phap", "kiem-chung", "du-lieu", "nghien-cuu-mo-rong"):
        sf_p = docs_dir / sub_folder
        if sf_p.is_dir():
            html_pages.extend(sorted(sf_p.rglob("index.html")))

    for hp in html_pages:
        rel_hp = hp.relative_to(repo_root)
        sp = BeautifulSoup(hp.read_text(encoding="utf-8"), "lxml")
        if not sp.title or not sp.title.get_text(strip=True):
            errors.append(f"{rel_hp}: missing <title>")
        m_desc = sp.find("meta", attrs={"name": "description"})
        if not m_desc or len(str(m_desc.get("content") or "").strip()) < 25:
            errors.append(f"{rel_hp}: missing or too-short meta description")
        h1 = sp.find("h1")
        if not h1 or not h1.get_text(strip=True):
            errors.append(f"{rel_hp}: missing static <h1> (no-JS readability check)")
        canon = sp.find("link", attrs={"rel": "canonical"})
        canon_href = str(canon.get("href") or "").strip() if canon else ""
        if not canon_href.startswith(site_base):
            errors.append(f"{rel_hp}: canonical URL {canon_href!r} must start with {site_base!r}")

        og_img = sp.find("meta", attrs={"property": "og:image"})
        og_url = str(og_img.get("content") or "").strip() if og_img else ""
        if not og_url.startswith(site_base):
            errors.append(f"{rel_hp}: og:image {og_url!r} must start with {site_base!r}")
        else:
            local_og = map_site_url_to_local_path(og_url, site_base, docs_dir)
            if not local_og or not local_og.is_file():
                errors.append(f"{rel_hp}: og:image target file missing on disk ({og_url})")
            else:
                w_i, h_i = read_png_dimensions(local_og)
                if (w_i, h_i) != (1200, 630):
                    errors.append(f"{rel_hp}: og:image {local_og.name} is {(w_i, h_i)}, expected (1200, 630)")

        # Root-domain link escape guard (`/foo` without `/VN-DARU-2/` breaks on GitHub Project Pages!)
        # plus non-existent future `/ban-tin/YYYY-MM-DD/` permalink guard
        for a_tag in sp.find_all(["a", "link"], href=True):
            href = str(a_tag["href"]).strip()
            if href.startswith("/") and not href.startswith(base_path) and not href.startswith("//"):
                errors.append(f"{rel_hp}: root-relative URL {href!r} escapes project base_path {base_path!r}")
            if href.startswith(site_origin + "/") and not href.startswith(site_base):
                errors.append(f"{rel_hp}: absolute URL {href!r} points to github.io root instead of {site_base!r}")
            m_bt = re.search(r"(?:^|/)ban-tin/(\d{4}-\d{2}-\d{2})(?:/|$|#|\?)", href)
            if m_bt:
                bt_wk = m_bt.group(1)
                if not (docs_dir / "ban-tin" / bt_wk / "index.html").is_file():
                    errors.append(f"{rel_hp}: links to non-existent bulletin period {bt_wk!r} ({href!r})")

        # Bulletin page-specific governance checks (empty Monday Note suppression, past-date schedule guard, Atom autodiscovery)
        hp_raw_txt = hp.read_text(encoding="utf-8")
        if "Tuần này chưa có ghi chú của tác giả" in hp_raw_txt:
            errors.append(f"{rel_hp}: contains removed empty-note placeholder 'Tuần này chưa có ghi chú của tác giả'")
        if hp == idx_html_p or hp.parent.name == "ban-tin" or hp.parent.parent.name == "ban-tin":
            atom_alt = sp.find("link", attrs={"rel": "alternate", "type": "application/atom+xml"})
            atom_href = str(atom_alt.get("href") or "").strip() if atom_alt else ""
            if atom_href != f"{site_base}feed.xml":
                errors.append(f"{rel_hp}: missing or mismatched Atom autodiscovery <link> (got {atom_href!r})")
        if hp.parent.parent.name == "ban-tin" and re.fullmatch(r"\d{4}-\d{2}-\d{2}", hp.parent.name):
            bt_wk_name = hp.parent.name
            if bt_wk_name not in approved_vi_weeks and sp.find(attrs={"data-signed-note": "true"}):
                errors.append(f"{rel_hp}: carries data-signed-note='true' without approved Vietnamese note for {bt_wk_name}")
            if bt_wk_name != period_end_monday and "Dự kiến cập nhật sáng thứ Hai" in hp_raw_txt:
                errors.append(f"{rel_hp}: archival period page presents past Monday as an upcoming schedule")

        # hreflang discipline: only valid when distinct language URLs exist
        hreflangs = sp.find_all("link", attrs={"rel": "alternate", "hreflang": True})
        if hreflangs:
            hl_urls = [str(x.get("href") or "").strip() for x in hreflangs if str(x.get("hreflang")).lower() != "x-default"]
            if len(hl_urls) != len(set(hl_urls)):
                errors.append(f"{rel_hp}: duplicate hreflang URLs declared without separate language URLs")

        # JSON-LD validation
        page_has_signed_note = bool(sp.find(attrs={"data-signed-note": "true"}))
        for ld_tag in sp.find_all("script", attrs={"type": "application/ld+json"}):
            try:
                ld_obj = json.loads(ld_tag.string or "")
            except Exception as exc:
                errors.append(f"{rel_hp}: invalid JSON-LD ({exc})")
                continue
            nodes = ld_obj.get("@graph", [ld_obj]) if isinstance(ld_obj, dict) else (ld_obj if isinstance(ld_obj, list) else [])
            for node in nodes:
                if not isinstance(node, dict):
                    continue
                ntype = node.get("@type")
                if ntype == "Dataset" and "24855725" in json.dumps(node):
                    if node.get("temporalCoverage") != "2021-01-04/2026-11-29":
                        errors.append(
                            f"{rel_hp}: Dataset schema linked to DOI v2.3.5 must keep temporalCoverage '2021-01-04/2026-11-29' (got {node.get('temporalCoverage')!r})"
                        )
                if ntype in ("Article", "NewsArticle", "BlogPosting", "ScholarlyArticle") and not page_has_signed_note:
                    errors.append(f"{rel_hp}: Schema.org {ntype} attached to page without an approved human-authored article/note")

    # 8. sitemap.xml & feed.xml checks (when generated)
    sm_path = docs_dir / "sitemap.xml"
    if sm_path.is_file():
        try:
            sm_root = ET.fromstring(sm_path.read_text(encoding="utf-8"))
            ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
            locs = [el.text.strip() for el in sm_root.findall("sm:url/sm:loc", ns) if el.text]
            if not locs:
                errors.append("docs/sitemap.xml contains zero <loc> entries")
            if len(locs) != len(set(locs)):
                errors.append("docs/sitemap.xml contains duplicate URLs")
            for loc in locs:
                if not loc.startswith(site_base):
                    errors.append(f"sitemap.xml URL outside {site_base}: {loc}")
                if "?" in loc or "#" in loc:
                    errors.append(f"sitemap.xml must not contain query parameters or fragments: {loc}")
                mapped = map_site_url_to_local_path(loc, site_base, docs_dir)
                if not mapped or not mapped.is_file():
                    errors.append(f"sitemap.xml URL does not resolve to a built file in docs/: {loc}")
        except Exception as exc:
            errors.append(f"Invalid docs/sitemap.xml: {exc}")

    feed_path = docs_dir / "feed.xml"
    if feed_path.is_file():
        try:
            fd_root = ET.fromstring(feed_path.read_text(encoding="utf-8"))
            atom_ns = {"a": "http://www.w3.org/2005/Atom"}
            links = [el.attrib.get("href", "") for el in fd_root.findall(".//a:link", atom_ns) if el.attrib.get("href")]
            if not links:
                errors.append("docs/feed.xml contains zero <link> elements")
            for lk in links:
                if not lk.startswith(site_base):
                    errors.append(f"feed.xml link outside {site_base}: {lk}")
            feed_upd_el = fd_root.find("a:updated", atom_ns)
            if feed_upd_el is None or not (feed_upd_el.text or "").strip():
                errors.append("docs/feed.xml missing <feed><updated>")
            else:
                feed_upd_dt = dt.datetime.fromisoformat(feed_upd_el.text.strip())
                if feed_upd_dt.tzinfo is None:
                    errors.append("docs/feed.xml <feed><updated> must include explicit timezone offset")
                entries = fd_root.findall("a:entry", atom_ns)
                if not entries:
                    errors.append("docs/feed.xml contains zero <entry> elements")
                seen_ids: set[str] = set()
                entry_dts: list[dt.datetime] = []
                for ent in entries:
                    id_el = ent.find("a:id", atom_ns)
                    e_upd_el = ent.find("a:updated", atom_ns)
                    e_lnk_el = ent.find("a:link", atom_ns)
                    eid = (id_el.text or "").strip() if id_el is not None else ""
                    ehref = (e_lnk_el.attrib.get("href", "") if e_lnk_el is not None else "").strip()
                    if not eid or eid in seen_ids:
                        errors.append(f"docs/feed.xml missing or duplicate <entry><id>: {eid!r}")
                    seen_ids.add(eid)
                    if eid != ehref or not eid.startswith(f"{site_base}ban-tin/"):
                        errors.append(f"docs/feed.xml entry id/link permalink mismatch: id={eid!r}, href={ehref!r}")
                    else:
                        mapped_ent = map_site_url_to_local_path(eid, site_base, docs_dir)
                        if not mapped_ent or not mapped_ent.is_file():
                            errors.append(f"docs/feed.xml entry URL does not resolve to built period page: {eid}")
                    if e_upd_el is None or not (e_upd_el.text or "").strip():
                        errors.append(f"docs/feed.xml entry {eid!r} missing <updated>")
                    else:
                        e_dt = dt.datetime.fromisoformat(e_upd_el.text.strip())
                        if e_dt.tzinfo is None:
                            errors.append(f"docs/feed.xml entry {eid!r} <updated> missing timezone offset")
                        else:
                            entry_dts.append(e_dt)
                            if feed_upd_dt.tzinfo is not None and feed_upd_dt < e_dt:
                                errors.append(
                                    f"docs/feed.xml <feed><updated> ({feed_upd_el.text.strip()}) is earlier than entry {eid} ({e_upd_el.text.strip()})"
                                )
                if entry_dts and feed_upd_dt.tzinfo is not None and feed_upd_dt != max(entry_dts):
                    errors.append(
                        f"docs/feed.xml <feed><updated> ({feed_upd_dt.isoformat()}) != max entry <updated> ({max(entry_dts).isoformat()})"
                    )
        except Exception as exc:
            errors.append(f"Invalid docs/feed.xml: {exc}")

    # 9. Vietnamese Editorial Quality, Banned-Jargon, Non-Duplication & Article Reconciliation Guards
    banned_vi_phrases = (
        "mẫu câu định sẵn có kiểm thử",
        "mẫu câu định sẵn đã kiểm thử",
        "hợp nhất qua GitHub Pull Request",
        "hợp nhất qua GitHub",
        "sổ cái pháp lý",
        "khóa sổ",
        "độ thưa",
        "URL ứng viên",
        "Lưu ý ngay cạnh số liệu",
        "Không đủ N",
        "đạt độ chính xác khoảng 55,5%",
        "mang cờ tạm tính ở biên phải",
    )
    if "Automated data bulletin disclosure" in md_vi:
        errors.append("VN_DARU_Weekly_Report_Latest.md still contains English 'Automated data bulletin disclosure' block")

    el_rep_hl = idx_soup.find(id="repHeadline")
    el_rep_sub_hl = idx_soup.find(id="repLegalWhyHeadingStatic")
    if el_rep_hl and el_rep_sub_hl:
        if el_rep_hl.get_text(strip=True) == el_rep_sub_hl.get_text(strip=True):
            errors.append("docs/index.html repeats #repHeadline verbatim inside #repLegalWhyHeadingStatic")

    # Reconcile week_signals against VN_DARU_Article_Manifest_Public.csv
    man_p = dl_dir / "VN_DARU_Article_Manifest_Public.csv"
    if not man_p.is_file():
        errors.append("Missing public article manifest")
    else:
        df_man = pd.read_csv(man_p, low_memory=False)
        in_sm = df_man["in_sitemap_10"].astype(str).str.lower().isin(["true", "1"])
        uniq_m = df_man["is_unique_paper_story_week"].astype(float) == 1.0
        wk_man = df_man[in_sm & uniq_m & (df_man["week"].astype(str) == period_end_monday)]
        by_story = {(str(r["sitemap_paper"]), str(r["url"])): r for _, r in wk_man.iterrows()}
        seen = set()
        wk_sigs = rep_data.get("week_signals", [])
        for s in wk_sigs:
            u_s = str(s.get("url", ""))
            key = (str(s.get("outlet_code", "")), u_s)
            if key in seen:
                errors.append(f"Duplicate week_signals article: {key}")
            seen.add(key)
            if key not in by_story:
                errors.append(f"week_signals URL not found in manifest for {period_end_monday}: {u_s}")
                continue
            mr = by_story[key]
            if int(s.get("is_vn_reg", -1)) != int(mr["pred_2_is_vn_reg"]):
                errors.append(f"week_signals.is_vn_reg diverged from pred_2_is_vn_reg for {u_s}")
            if int(s.get("is_daru", -1)) != int(mr["pred_3_is_vn_strict_u"]):
                errors.append(f"week_signals.is_daru diverged from pred_3_is_vn_strict_u for {u_s}")
            if int(s.get("is_vn_reg", 0)) == 1 and "ngoài chỉ số" in str(s.get("category_vi", "")).lower():
                errors.append(f"week_signals labeled VN-DARA article as 'ngoài chỉ số': {u_s}")
        expected_dara_n = int(rm.get("n_dara_stories", 0))
        shown_dara_n = sum(1 for s in wk_sigs if int(s.get("is_vn_reg", 0)) == 1)
        if shown_dara_n != expected_dara_n:
            errors.append(f"week_signals contains {shown_dara_n} VN-DARA articles, expected all {expected_dara_n}")
    editorial_scan_files = [
        docs_dir / "assets" / "app.js",
        data_dir / "vndaru_weekly_report.json",
        rep_dir / "VN_DARU_Weekly_Report_Latest.md",
        rep_dir / "VN_DARU_Weekly_Report_Latest.html",
        *html_pages,
    ]
    if feed_path.is_file():
        editorial_scan_files.append(feed_path)

    for ef in editorial_scan_files:
        if not ef.is_file():
            continue
        etxt = ef.read_text(encoding="utf-8")
        rel_ef = ef.relative_to(repo_root)
        for bp in banned_vi_phrases:
            if re.search(re.escape(bp), etxt, flags=re.IGNORECASE):
                errors.append(f"{rel_ef}: contains prohibited legacy jargon {bp!r}")

    rendered_text_files = [
        rep_dir / "VN_DARU_Weekly_Report_Latest.md",
        rep_dir / "VN_DARU_Weekly_Report_Latest.html",
        *html_pages,
    ]
    if feed_path.is_file():
        rendered_text_files.append(feed_path)

    for rf in rendered_text_files:
        if not rf.is_file():
            continue
        rtxt = rf.read_text(encoding="utf-8")
        clean_rtxt = re.sub(r"<(style|script)\b[^>]*>.*?</\1>", "", rtxt, flags=re.S | re.I)
        rel_rf = rf.relative_to(repo_root)
        ph_match = re.search(r"\{[a-zA-Z_][a-zA-Z0-9_]*\}", clean_rtxt)
        if ph_match:
            errors.append(f"{rel_rf}: contains unresolved template placeholder {ph_match.group(0)!r}")
        for bad_tok in ("undefined", "NaN"):
            if re.search(r"\b" + bad_tok + r"\b", clean_rtxt):
                errors.append(f"{rel_rf}: contains leaked runtime token {bad_tok!r}")

    errors.extend(verify_content_guards(repo_root, portal_data, legal_rev, period_end_monday, period_end_sunday))

    led_19_portal = portal_data.get("ledger_19", [])
    if len(led_19_portal) != 19:
        errors.append(f"vndaru_portal_data.json ledger_19 expected 19 items, got {len(led_19_portal)}")
    for q_row in led_19_portal:
        for req_q_field in ("question_id", "question_vi", "topic_vi", "actor_vi", "status_vi"):
            if not str(q_row.get(req_q_field) or "").strip():
                errors.append(f"ledger_19 item {q_row.get('question_id')!r} missing {req_q_field}")

    return errors


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    repo_root = Path(args[0]).resolve() if args else Path(".").resolve()
    errs = verify_repository_build(repo_root)
    if errs:
        for e in errs:
            print(f"[SITE-VERIFY FAIL] {e}", file=sys.stderr)
        return 1
    print("[SITE-VERIFY PASS] All CSV, JSON/JS, HTML, MD, PDF, 1200x630 OG PNG, schema, and draft-isolation checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
