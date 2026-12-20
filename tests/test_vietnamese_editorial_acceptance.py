"""
Comprehensive Vietnamese Editorial Acceptance Test Suite (Section 8 of VN-DARU Editorial Spec):
  1. Zero prohibited legacy jargon phrases, zero unresolved `{placeholder}` tokens, zero `undefined`/`NaN` leaks,
     zero repeated punctuation (`..`, `,,`, `··`), and 2-page Vietnamese PDF diacritic & content integrity.
  2. All 19 statutory questions (`Q01`..`Q14c`) mapped to Vietnamese question, short topic, affected actors,
     quantitative thresholds (`Q05`, `Q08a`, `Q14c`), `7` `Cần làm rõ` + `12` `Đã có quy định` on `29/11/2026`,
     and dynamic open-question contrast (`Q03` open, `Q03` closed -> `Q07`, all 19 closed, `vn_daru > 0`,
     distinct legal review date vs. news week).
  3. Reference period (`7–13/12/2026`) exact metrics & distinctions (`41,01` weekly mean vs. `40,36` pooled `[19,97; 73,66]`,
     `38.089` vs. `38.189` manifest rows, `1,24593451` scaling constant with zero hardcoded `0.130198`/`11400` fallbacks,
     `24/67` = `35,8%` vs. `18` control firms) + synthetic next period (`14–20/12/2026`, week `#311`) proving zero hardcoded text.
  4. Edge cases: incomplete/missing week notice (never assigning 0), zero policy denominator (`n_dara = 0`),
     single article (`1/0` and `1/1`), multi-article (`5/2`, `n_daru_4w >= 4`), non-provisional fixed week,
     and presence vs. absence of author-approved `Ghi chú thứ Hai` (strict separation from unsigned automated bulletins).
"""

from __future__ import annotations

import copy
import csv
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from bs4 import BeautifulSoup
import pymupdf

from reference_period import copy_reference_input, REFERENCE_INDEX

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from editorial_vi import load_editorial_vi, select_open_question_example  # noqa: E402
from generate_weekly_report import (  # noqa: E402
    DISCLOSURE_VI,
    build_report_payload,
    render_automated_narrative,
    render_incomplete_week_notice,
    write_html_report,
    write_markdown_report,
    write_pdf_report,
)


BANNED_VI_PHRASES = (
    "mẫu câu định sẵn có kiểm thử",
    "mẫu câu định sẵn đã kiểm thử",
    "hợp nhất qua GitHub Pull Request",
    "hợp nhất qua GitHub",
    "sổ cái pháp lý",
    "sổ cái",
    "khóa sổ",
    "độ thưa",
    "URL ứng viên",
    "Lưu ý ngay cạnh số liệu",
    "Không đủ N",
)


class TestVietnameseEditorialAcceptance(unittest.TestCase):
    def test_01_zero_banned_phrases_placeholders_and_pdf_integrity(self) -> None:
        scan_files = [
            REPO_ROOT / "content" / "authors.json",
            REPO_ROOT / "content" / "editorial_vi.json",
            REPO_ROOT / "content" / "notes" / "_TEMPLATE.vi.md",
            REPO_ROOT / "HUONG_DAN_VAN_HANH_GITHUB_WEB.md",
            REPO_ROOT / "docs" / "downloads" / "DATA_DICTIONARY.md",
            REPO_ROOT / "docs" / "index.html",
            REPO_ROOT / "docs" / "assets" / "app.js",
            REPO_ROOT / "docs" / "data" / "vndaru_weekly_report.json",
            REPO_ROOT / "docs" / "data" / "vndaru_portal_data.json",
            REPO_ROOT / "docs" / "reports" / "VN_DARU_Weekly_Report_Latest.md",
            REPO_ROOT / "docs" / "reports" / "VN_DARU_Weekly_Report_Latest.html",
            REPO_ROOT / "docs" / "feed.xml",
        ]
        html_pages = [REPO_ROOT / "docs" / "index.html"]
        for sub in ("ban-tin", "tac-gia", "phuong-phap", "kiem-chung", "du-lieu", "nghien-cuu-mo-rong"):
            p = REPO_ROOT / "docs" / sub
            self.assertTrue(p.is_dir(), f"Missing generated static folder: {p}")
            sub_htmls = sorted(p.rglob("*.html"))
            self.assertGreater(len(sub_htmls), 0)
            scan_files.extend(sub_htmls)
            html_pages.extend(sub_htmls)

        for f in scan_files:
            txt = f.read_text(encoding="utf-8")
            for phrase in BANNED_VI_PHRASES:
                self.assertIsNone(
                    re.search(re.escape(phrase), txt, flags=re.IGNORECASE),
                    f"Banned phrase {phrase!r} found in {f.relative_to(REPO_ROOT)}",
                )

        rendered_outputs = [
            REPO_ROOT / "docs" / "reports" / "VN_DARU_Weekly_Report_Latest.md",
            REPO_ROOT / "docs" / "reports" / "VN_DARU_Weekly_Report_Latest.html",
            REPO_ROOT / "docs" / "feed.xml",
            *html_pages,
        ]
        for rf in rendered_outputs:
            raw = rf.read_text(encoding="utf-8")
            clean = re.sub(r"<(style|script)\b[^>]*>.*?</\1>", "", raw, flags=re.S | re.I)
            self.assertIsNone(
                re.search(r"\{[a-zA-Z_][a-zA-Z0-9_]*\}", clean),
                f"Unresolved {{placeholder}} in {rf.relative_to(REPO_ROOT)}",
            )
            self.assertIsNone(re.search(r"\bundefined\b", clean), f"'undefined' leaked in {rf.relative_to(REPO_ROOT)}")
            self.assertIsNone(re.search(r"\bNaN\b", clean), f"'NaN' leaked in {rf.relative_to(REPO_ROOT)}")
            if rf.suffix == ".html":
                vis_text = BeautifulSoup(clean, "lxml").get_text(" ", strip=True)
                self.assertNotIn(",,", vis_text, f"Repeated comma in {rf.relative_to(REPO_ROOT)}")
                self.assertNotIn("··", vis_text, f"Repeated mid-dot in {rf.relative_to(REPO_ROOT)}")
                self.assertIsNone(
                    re.search(r"(?<!\.)\.\.(?!\.)", vis_text),
                    f"Repeated double period '..' in {rf.relative_to(REPO_ROOT)}",
                )

        # Verify 2-page A4 Vietnamese PDF text, diacritics, disclosure, and zero banned phrases
        pdf_path = REPO_ROOT / "docs" / "reports" / "VN_DARU_Weekly_Report_Latest.pdf"
        self.assertTrue(pdf_path.is_file())
        with pymupdf.open(pdf_path) as doc:
            self.assertEqual(len(doc), 2, "Latest Vietnamese PDF bulletin must fit cleanly on 2 A4 pages")
            pdf_text = "\n".join(page.get_text("text") for page in doc)
        latest = build_report_payload(str(REPO_ROOT))
        metrics = latest["metrics"]
        scores = [f"{metrics[k]:.2f}".replace(".", ",") for k in
                  ("ma13_daru", "pooled13_daru", "ci13_lo", "ci13_hi")]
        for req_tok in (
            "VN-DARU",
            "Huỳnh Tấn Tới",
            "Trần Thị Mỹ Hướng",
            *scores,
            *metrics["open_question_ids"],
            "tổng hợp tự động",
        ):
            self.assertIn(req_tok, pdf_text, f"PDF missing expected Vietnamese token {req_tok!r}")
        for phrase in BANNED_VI_PHRASES:
            self.assertIsNone(re.search(re.escape(phrase), pdf_text, flags=re.IGNORECASE))

    def test_02_all_19_questions_and_dynamic_legal_contrast_cases(self) -> None:
        ed = load_editorial_vi(REPO_ROOT)
        portal = json.loads((REPO_ROOT / "docs" / "data" / "vndaru_portal_data.json").read_text(encoding="utf-8"))
        ledger_19 = portal["ledger_19"]
        self.assertEqual(len(ledger_19), 19)

        open_rows = [r for r in ledger_19 if r["adjudicated_status"] == "OPEN"]
        res_rows = [r for r in ledger_19 if r["adjudicated_status"] == "RESOLVED"]
        current = build_report_payload(str(REPO_ROOT))["metrics"]
        self.assertEqual(len(open_rows), current["open_questions"])
        self.assertEqual(len(res_rows), current["resolved_questions"])

        by_id = {r["question_id"]: r for r in ledger_19}
        for qid, r in by_id.items():
            self.assertTrue(r["question_vi"].endswith("?"), f"{qid} question_vi must be a natural Vietnamese question")
            self.assertTrue(len(r["topic_vi"]) >= 5)
            self.assertTrue(len(r["actor_vi"]) >= 5)
            self.assertIn(r["status_vi"], ("Cần làm rõ", "Đã có quy định", "Có quy định mới, chờ xác nhận"))
            self.assertTrue(len(r["sub_question"]) >= 10, f"{qid} must preserve original English sub_question")

        # Quantitative details preserved on Q05, Q08a, Q14c
        self.assertIn("10.000 tỷ", by_id["Q05"]["scope_note_vi"])
        self.assertIn("65%", by_id["Q05"]["scope_note_vi"])
        self.assertIn("35%", by_id["Q05"]["scope_note_vi"])
        self.assertIn("49%", by_id["Q05"]["scope_note_vi"])
        self.assertIn("0,1%", by_id["Q08a"]["scope_note_vi"])
        self.assertIn("6 tháng", by_id["Q14c"]["question_vi"])

        base_payload = build_report_payload(str(REPO_ROOT), target_week_idx=REFERENCE_INDEX)

        # Case A: Reference week (VN-DARU == 0, Q03 open, 7 open questions, review date 29/11 != week 7-13/12)
        nar_a = render_automated_narrative(base_payload, editorial_doc=ed)["vi"]
        self.assertEqual(nar_a["headline"], "Vì sao VN-DARU bằng 0 mà vẫn còn 6 câu hỏi pháp lý?")
        self.assertEqual(nar_a["legal_example_qid"], "Q03")
        self.assertIn("Q03", nar_a["legal_cta_label"])
        self.assertIn("29/11/2026", nar_a["legal_status_note"])
        self.assertIn("7–13/12/2026", nar_a["legal_status_note"])

        # Case B: Q03 closed -> selects next open question (Q07), zero Q03 reference
        st_b = copy.deepcopy(base_payload)
        st_b["metrics"]["open_question_ids"] = ["Q07", "Q10b", "Q11", "Q12", "Q14c"]
        st_b["metrics"]["open_questions"] = 5
        st_b["metrics"]["resolved_questions"] = 13
        nar_b = render_automated_narrative(st_b, editorial_doc=ed)["vi"]
        self.assertEqual(nar_b["headline"], "Vì sao VN-DARU bằng 0 mà vẫn còn 5 câu hỏi pháp lý?")
        self.assertEqual(nar_b["legal_example_qid"], "Q07")
        self.assertNotIn("Q03", nar_b["legal_example_para"])
        self.assertNotIn("Q03", nar_b["p3_regime_context"])

        # Case C: All 19 questions closed -> hides example paragraph completely
        st_c = copy.deepcopy(base_payload)
        st_c["metrics"]["open_question_ids"] = []
        st_c["metrics"]["open_questions"] = 0
        st_c["metrics"]["resolved_questions"] = 19
        nar_c = render_automated_narrative(st_c, editorial_doc=ed)["vi"]
        self.assertIsNone(select_open_question_example([], ed))
        self.assertEqual(nar_c["legal_example_qid"], "")
        self.assertEqual(nar_c["legal_example_para"], "")
        self.assertNotIn("mà vẫn còn", nar_c["legal_why_heading"])
        self.assertIn("cả 19 câu hỏi", nar_c["legal_why_para"])

        # Case D: Week with VN-DARU > 0 -> heading never claims VN-DARU == 0
        st_d = copy.deepcopy(base_payload)
        st_d["metrics"]["n_dara_stories"] = 4
        st_d["metrics"]["n_daru_stories"] = 2
        st_d["metrics"]["vn_daru"] = 112.45
        nar_d = render_automated_narrative(st_d, editorial_doc=ed)["vi"]
        self.assertNotIn("bằng 0", nar_d["legal_why_heading"])
        self.assertIn("6 câu hỏi pháp lý", nar_d["legal_why_heading"])

    def test_03_reference_numbers_no_unsafe_fallbacks_and_synthetic_next_week(self) -> None:
        portal = json.loads((REPO_ROOT / "docs" / "data" / "vndaru_portal_data.json").read_text(encoding="utf-8"))
        rep = json.loads((REPO_ROOT / "docs" / "data" / "vndaru_weekly_report.json").read_text(encoding="utf-8"))
        pm = portal["meta"]
        current = build_report_payload(str(REPO_ROOT))
        self.assertEqual(rep["week_start"], current["week_start"])
        for name in ("n_dara_stories", "n_daru_stories", "ma13_daru", "pooled13_daru"):
            self.assertAlmostEqual(rep["metrics"][name], current["metrics"][name], places=2)
        rep = build_report_payload(str(REPO_ROOT), target_week_idx=REFERENCE_INDEX)
        rm = rep["metrics"]

        # Exact reference period verification
        self.assertEqual(rm["n_dara_stories"], 4)
        self.assertEqual(rm["n_daru_stories"], 0)
        self.assertEqual(rm["n_daru_13w"], 9)
        self.assertEqual(rm["n_dara_13w"], 138)
        self.assertAlmostEqual(rm["ma13_daru"], 41.01, places=2)
        self.assertAlmostEqual(rm["pooled13_daru"], 40.36, places=2)
        self.assertAlmostEqual(rm["ci13_lo"], 19.97, places=2)
        self.assertAlmostEqual(rm["ci13_hi"], 73.66, places=2)
        self.assertEqual(rep["n_total_weeks"], 310)
        self.assertEqual(rep["n_baseline_weeks"], 308)
        self.assertEqual(rep["n_appended_weeks"], 2)
        self.assertEqual(rep["n_provisional_total"], 6)
        self.assertEqual(pm["manifest_frozen_rows"], 38089)
        with (REPO_ROOT / "docs/downloads/VN_DARU_Article_Manifest_Public.csv").open(encoding="utf-8-sig") as stream:
            weeks = [r["week"] for r in csv.DictReader(stream)]
        self.assertEqual(len(weeks), pm["manifest_live_rows"])
        self.assertEqual(sum(w <= rep["week_start"] for w in weeks), 38189)

        # Verify scaling constant consistency & zero legacy hardcoded fallbacks (0.130198 / 11400)
        app_js = (REPO_ROOT / "docs" / "assets" / "app.js").read_text(encoding="utf-8")
        meth_html = (REPO_ROOT / "docs" / "phuong-phap" / "index.html").read_text(encoding="utf-8")
        dl_html = (REPO_ROOT / "docs" / "du-lieu" / "index.html").read_text(encoding="utf-8")
        ext_html = (REPO_ROOT / "docs" / "nghien-cuu-mo-rong" / "index.html").read_text(encoding="utf-8")

        self.assertNotIn("0.130198", app_js)
        self.assertNotIn("0,13019795", meth_html)
        self.assertIn("1,24593451", meth_html)
        self.assertIn("38.089", dl_html)
        self.assertIn(f"{len(weeks):,}".replace(",", "."), dl_html)
        self.assertIn("24", ext_html)
        self.assertIn("67", ext_html)
        self.assertIn("18", ext_html)
        self.assertIn("35,8%", ext_html)

        # Synthetic next period (week #311: 2026-12-14..2026-12-20, 6 policy, 3 unclear, Q03 closed on 2026-12-19)
        import pandas as pd

        with tempfile.TemporaryDirectory() as td:
            fx = Path(td) / "repo"
            for sub in ("docs/downloads", "docs/data", "docs/reports", "models", "content/legal_reviews/snapshots"):
                (fx / sub).mkdir(parents=True, exist_ok=True)
            for fn in (
                "VN_DARU_v23_Weekly_308wks.csv",
                "VN_DARU_Weekly_Index.csv",
                "VN_DARU_10Papers_Panel.csv",
                "VN_DARU_Article_Manifest_Public.csv",
                "tab_licensing_open_questions_ledger.csv",
            ):
                copy_reference_input(REPO_ROOT / "docs" / "downloads" / fn, fx / "docs" / "downloads" / fn)
            for mfn in ("v22_scaling_constants.json", "site_config.json"):
                shutil.copy2(REPO_ROOT / "models" / mfn, fx / "models" / mfn)
            shutil.copy2(REPO_ROOT / "content" / "editorial_vi.json", fx / "content" / "editorial_vi.json")
            shutil.copy2(
                REPO_ROOT / "content" / "legal_reviews" / "review_registry.json",
                fx / "content" / "legal_reviews" / "review_registry.json",
            )
            shutil.copy2(
                REPO_ROOT / "content" / "legal_reviews" / "snapshots" / "2026-11-29.csv",
                fx / "content" / "legal_reviews" / "snapshots" / "2026-11-29.csv",
            )

            cfg = json.loads((fx / "models" / "v22_scaling_constants.json").read_text(encoding="utf-8"))
            mu = float(cfg["mu_rate_daru_per10k"])
            wk_p = fx / "docs" / "downloads" / "VN_DARU_Weekly_Index.csv"
            p10_p = fx / "docs" / "downloads" / "VN_DARU_10Papers_Panel.csv"
            wk = pd.read_csv(wk_p)
            p10 = pd.read_csv(p10_p)

            new_wk = wk.iloc[-1].copy()
            new_wk["week"] = "2026-12-14"
            new_wk["tot_10papers_stab"] = float("nan")
            new_wk["tot_10papers_onesided"] = 12000.0
            new_wk["VN_DARU"] = float("nan")
            new_wk["VN_DARU_raw_pooled"] = float("nan")
            new_wk["VN_DARU_ME_experimental"] = float("nan")
            new_wk["VN_DARU_Realtime_OneSided"] = round(1_000_000.0 * 3 / 12000.0 / mu, 3)
            new_wk["VN_DARA"] = round(1_000_000.0 * 6 / 12000.0 / float(cfg["mu_rate_dara_per10k"]), 3)
            new_wk["n_daru_stories"] = 3
            new_wk["n_dara_stories"] = 6
            new_wk["n_foreign_stories"] = 2
            new_wk["is_provisional"] = 1
            pd.concat([wk, pd.DataFrame([new_wk])], ignore_index=True).to_csv(wk_p, index=False, lineterminator="\n")

            new_p10 = p10.iloc[-1].copy()
            new_p10["week"] = "2026-12-14"
            for code in cfg["outlets_10"]:
                new_p10[f"tot_raw_{code}"] = 1200
                new_p10[f"dara_{code}"] = 0
                new_p10[f"daru_{code}"] = 0
            new_p10["dara_CafeF"] = 4
            new_p10["daru_CafeF"] = 2
            new_p10["dara_TuoiTre"] = 2
            new_p10["daru_TuoiTre"] = 1
            new_p10["is_provisional"] = 1
            pd.concat([p10, pd.DataFrame([new_p10])], ignore_index=True).to_csv(p10_p, index=False, lineterminator="\n")

            # Close Q03 in a new 2026-12-19 legal review
            led_p = fx / "docs" / "downloads" / "tab_licensing_open_questions_ledger.csv"
            with led_p.open("r", encoding="utf-8", newline="") as f:
                lrows = list(csv.DictReader(f))
                lfields = list(lrows[0].keys())
            for r in lrows:
                if r["question_id"] == "Q03":
                    r["adjudicated_status"] = "RESOLVED"
            snap_19 = fx / "content" / "legal_reviews" / "snapshots" / "2026-12-19.csv"
            for lp in (led_p, snap_19):
                with lp.open("w", encoding="utf-8", newline="\n") as f:
                    w = csv.DictWriter(f, fieldnames=lfields, lineterminator="\n")
                    w.writeheader()
                    w.writerows(lrows)
            reg_p = fx / "content" / "legal_reviews" / "review_registry.json"
            reg = json.loads(reg_p.read_text(encoding="utf-8"))
            reg["reviews"].append(
                {
                    "review_id": "vn-ledger-2026-12-19-synth",
                    "reviewed_date": "2026-12-19",
                    "version": "2.3.5-r2",
                    "approved": True,
                    "reviewers": [],
                    "snapshot_csv": "content/legal_reviews/snapshots/2026-12-19.csv",
                    "sha256": hashlib.sha256(snap_19.read_bytes()).hexdigest(),
                    "sources": ["Nghị định hướng dẫn đăng ký biện pháp bảo đảm"],
                    "change_summary_vi": "Đóng Q03 trong kịch bản giả lập.",
                    "change_summary_en": "Closed Q03 in synthetic test.",
                }
            )
            reg_p.write_text(json.dumps(reg, indent=2), encoding="utf-8")

            synth_payload = build_report_payload(str(fx))
            md_out = fx / "docs" / "reports" / "synth.md"
            html_out = fx / "docs" / "reports" / "synth.html"
            pdf_out = fx / "docs" / "reports" / "synth.pdf"
            write_markdown_report(synth_payload, str(md_out))
            write_html_report(synth_payload, str(html_out))
            write_pdf_report(synth_payload, str(pdf_out))

            nvi = synth_payload["narrative"]["vi"]
            self.assertIn("14–20/12/2026", nvi["date_status_line"])
            self.assertIn("Trong 6 bài về chính sách tài sản số, mô hình xác định 3 bài", nvi["week_story_para"])
            self.assertEqual(nvi["legal_example_qid"], "Q07")
            self.assertIn("19/12/2026", nvi["legal_status_note"])
            self.assertNotIn("7–13/12/2026", nvi["date_status_line"])
            self.assertNotIn("41,01", nvi["p1_exec"])
            with pymupdf.open(pdf_out) as pdoc:
                self.assertEqual(len(pdoc), 2)
                ptxt = "\n".join(pg.get_text("text") for pg in pdoc)
            self.assertIn("14–20/12/2026", ptxt)
            self.assertIn("Q07", ptxt)

    def test_04_edge_cases_and_signed_author_note_presence_vs_absence(self) -> None:
        ed = load_editorial_vi(REPO_ROOT)
        base = build_report_payload(str(REPO_ROOT))

        # 1. Incomplete / missing week notice: never assigns 0
        inc = render_incomplete_week_notice("2026-12-14", "2026-12-20", "2026-12-07", "2026-12-13")
        self.assertEqual(
            inc["vi"],
            "Số liệu tuần 14–20/12/2026 đang được kiểm tra. Kỳ gần nhất có đủ dữ liệu là 7–13/12/2026.",
        )
        st_inc = copy.deepcopy(base)
        st_inc["data_incomplete"] = True
        st_inc["missing_week_start"] = "2026-12-14"
        st_inc["missing_week_end"] = "2026-12-20"
        nar_inc = render_automated_narrative(st_inc, editorial_doc=ed)["vi"]
        self.assertIn("đang được kiểm tra", nar_inc["week_story_para"])
        self.assertNotIn("bằng 0", nar_inc["legal_why_heading"])

        # 2. Zero policy denominator (n_dara = 0, n_daru = 0): zero fake 0%
        st_z = copy.deepcopy(base)
        st_z["metrics"]["n_dara_stories"] = 0
        st_z["metrics"]["n_daru_stories"] = 0
        nar_z = render_automated_narrative(st_z, editorial_doc=ed)["vi"]
        self.assertIn("không ghi nhận bài nào về chính sách tài sản số", nar_z["week_story_para"])
        self.assertNotIn("0%", nar_z["week_story_para"])

        # 3. Single policy article (1/0 and 1/1) & multi-article with >=4 in 4 weeks & non-provisional fixed week
        st_10 = copy.deepcopy(base)
        st_10["metrics"]["n_dara_stories"] = 1
        st_10["metrics"]["n_daru_stories"] = 0
        self.assertIn("một bài về chính sách tài sản số", render_automated_narrative(st_10, editorial_doc=ed)["vi"]["week_story_para"])

        st_11 = copy.deepcopy(base)
        st_11["metrics"]["n_dara_stories"] = 1
        st_11["metrics"]["n_daru_stories"] = 1
        st_11["metrics"]["vn_daru"] = 68.50
        self.assertIn("Bài duy nhất về chính sách tài sản số", render_automated_narrative(st_11, editorial_doc=ed)["vi"]["week_story_para"])

        st_fixed = copy.deepcopy(base)
        st_fixed["denominator_mode"] = "frozen_v235_centered"
        st_fixed["is_provisional_week"] = False
        st_fixed["metrics"]["n_dara_stories"] = 5
        st_fixed["metrics"]["n_daru_stories"] = 2
        st_fixed["metrics"]["vn_daru"] = 95.40
        st_fixed["metrics"]["n_daru_4w"] = 5
        st_fixed["metrics"]["ma4_daru"] = 84.20
        st_fixed["technical_diagnostics"]["adjacent_4w_comparison"]["recent_4w"]["n_daru"] = 5
        st_fixed["technical_diagnostics"]["adjacent_4w_comparison"]["recent_4w"]["mean_daru"] = 84.20
        st_fixed["technical_diagnostics"]["adjacent_4w_comparison"]["diff_mean_points"] = 22.10
        nar_fixed = render_automated_narrative(st_fixed, editorial_doc=ed)["vi"]
        self.assertEqual(nar_fixed["status_badge"], "Bản tin tự động · Bản nghiên cứu cố định")
        self.assertNotIn("Tạm tính", nar_fixed["date_status_line"])
        self.assertIn("thuộc bản nghiên cứu cố định v2.3.5", nar_fixed["p4_method_guard"])
        self.assertIn("cao hơn 22,10 điểm", nar_fixed["four_week_para"])

        # 4. Without approved note (current state): `#ghi-chu-da-ky` hidden on author page, automated disclosure present
        toi_page = (REPO_ROOT / "docs" / "tac-gia" / "huynh-tan-toi" / "index.html").read_text(encoding="utf-8")
        self.assertNotIn('id="ghi-chu-da-ky"', toi_page)
        ban_tin_latest = (REPO_ROOT / "docs" / "ban-tin" / "2026-12-07" / "index.html").read_text(encoding="utf-8")
        self.assertIn(DISCLOSURE_VI, ban_tin_latest)
        self.assertNotIn('data-signed-note="true"', ban_tin_latest)

        # 5. With 1 author-approved note in an isolated temp clone: `#ghi-chu-da-ky` appears while automated bulletin stays unsigned
        with tempfile.TemporaryDirectory() as td:
            clone = Path(td) / "VN-DARU-2"
            shutil.copytree(
                REPO_ROOT,
                clone,
                ignore=shutil.ignore_patterns(".git", "__pycache__", "*.pyc"),
            )
            snap = json.loads((clone / "docs" / "data" / "period_snapshots" / "2026-12-07.json").read_text(encoding="utf-8"))
            note_p = clone / "content" / "notes" / "2026-12-07.vi.md"
            note_p.write_text(
                "---\n"
                'week_start: "2026-12-07"\n'
                'published_on: "2026-12-15"\n'
                "language: vi\n"
                "author_id: huynh-tan-toi\n"
                "approved_by: huynh-tan-toi\n"
                "status: approved\n"
                'title: "Nếu dùng tài sản mã hóa để bảo đảm khoản vay, đăng ký ở đâu?"\n'
                'report_id: "2026-12-07"\n'
                'ledger_as_of: "2026-11-29"\n'
                f'data_fingerprint_sha256: "{snap["data_fingerprint_sha256"]}"\n'
                "sources:\n"
                '  - "downloads/tab_licensing_open_questions_ledger.csv"\n'
                '  - "downloads/VN_DARU_Weekly_Index.csv"\n'
                "---\n"
                "Luật Công nghiệp công nghệ số 2025 đã công nhận tài sản số là tài sản dân sự, nhưng đến ngày 29/11/2026 vẫn chưa có quy định riêng hướng dẫn đăng ký biện pháp bảo đảm và cưỡng chế thi hành án đối với khóa riêng tư.\n",
                encoding="utf-8",
            )
            from notes_engine import inspect_note_file, load_authors_registry
            note_info = inspect_note_file(note_p, clone, load_authors_registry(clone))
            self.assertFalse(note_info["is_publishable"])
            note_p.write_text(
                note_p.read_text(encoding="utf-8").replace(
                    "data_fingerprint_sha256:", f'note_fingerprint_sha256: "{note_info["computed_note_fingerprint_sha256"]}"\ndata_fingerprint_sha256:'
                ), encoding="utf-8"
            )
            r_b = subprocess.run(
                [sys.executable, "scripts/build_portal_bundle.py", "--preserve-timestamps"],
                cwd=clone,
                capture_output=True,
                text=True,
            )
            self.assertEqual(r_b.returncode, 0, msg=r_b.stderr + r_b.stdout)

            toi_with_note = (clone / "docs" / "tac-gia" / "huynh-tan-toi" / "index.html").read_text(encoding="utf-8")
            self.assertIn('id="ghi-chu-da-ky"', toi_with_note)
            self.assertIn("Nếu dùng tài sản mã hóa để bảo đảm khoản vay, đăng ký ở đâu?", toi_with_note)
            bt_with_note = (clone / "docs" / "ban-tin" / "2026-12-07" / "index.html").read_text(encoding="utf-8")
            self.assertIn('data-signed-note="true"', bt_with_note)
            self.assertIn(DISCLOSURE_VI, bt_with_note)


if __name__ == "__main__":
    unittest.main()
