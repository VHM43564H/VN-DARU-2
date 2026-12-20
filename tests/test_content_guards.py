"""Regression tests for the errors corrected on 2026-12-20. Each test fails if one of them comes back."""
import copy
import csv
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))
sys.path.insert(0, str(REPO_ROOT / "tools"))

import content_guards as cg  # noqa: E402
from verify_site_build import verify_content_guards  # noqa: E402
from vndaru_stats import resolve_approved_legal_review, resolve_effective_ledger  # noqa: E402

WEEK = ("2026-12-07", "2026-12-13")


class TestContentGuards(unittest.TestCase):
    def setUp(self):
        self.review = resolve_approved_legal_review(REPO_ROOT, as_of_date=WEEK[1])
        self.watch = cg.load_legal_watch(REPO_ROOT)

    def test_q14b_is_not_open_and_authors_are_not_signed_for(self):
        review = {**self.review, "instruments_considered": []}
        rows = list(csv.DictReader(io.StringIO(resolve_effective_ledger(REPO_ROOT, review, *WEEK)[2].decode("utf-8"))))
        q = next(r for r in rows if r["question_id"] == "Q14b")
        self.assertEqual(q["adjudicated_status"], "PENDING_CONFIRMATION")
        self.assertEqual((q["coder_A_status"], q["coder_B_status"]), ("OPEN", "OPEN"))
        self.assertEqual((q["resolved_date"], q["effective_date"]), ("2026-11-20", "2027-03-01"))

    def test_watch_entries_disappear_once_a_review_considers_them(self):
        done = {**self.review, "instruments_considered": [i["id"] for i in self.watch["instruments"]]}
        self.assertEqual(cg.active_instruments(self.watch, done, *WEEK), [])
        self.assertEqual(cg.active_instruments(self.watch, self.review, "2026-11-30", "2026-12-06"), [])

    def test_press_scanner(self):
        hits = (
            "https://www.tinnhanhchungkhoan.vn/bo-luat-hinh-su-sua-doi-bo-sung-toi-danh-ve-tai-san-ma-hoa-post401812.html",
            "https://www.tinnhanhchungkhoan.vn/nhung-quy-dinh-moi-ve-bao-cao-cong-bo-thong-tin-tren-thi-truong-tai-san-ma-hoa-post400750.html",
        )
        for u in hits:
            self.assertTrue(cg.announces_new_instrument(u), u)
        self.assertFalse(cg.announces_new_instrument("https://x.vn/de-xuat-sua-doi-luat-thue-tai-san-ma-hoa.htm"))
        self.assertFalse(cg.announces_new_instrument("https://x.vn/gia-bitcoin-quay-dau-tang-manh.htm"))

    def test_foreign_only_guard(self):
        kr = "https://vtv.vn/han-quoc-lap-khuon-kho-phap-ly-cho-tai-san-ma-hoa-100261123160817852.htm"
        self.assertTrue(cg.is_foreign_only(kr, "Hàn Quốc lập khuôn khổ pháp lý cho tài sản mã hóa", "", "Dự luật của Hàn Quốc chuyển sang cấp phép."))
        self.assertFalse(cg.is_foreign_only(kr, "Hàn Quốc lập khuôn khổ pháp lý", "", "Đây là gợi mở cho Việt Nam khi sửa quy định."))
        self.assertFalse(cg.is_foreign_only("https://x.vn/thu-giu-750-trieu-tien-ma-hoa.htm"))
        self.assertFalse(cg.is_foreign_only("https://x.vn/thu-thue-chuyen-nhuong-tai-san-so.htm", "Thu thuế chuyển nhượng tài sản số"))

    def test_scoring_excludes_foreign_only_from_live_weeks_only(self):
        import pickle

        import weekly_incremental_update as wiu

        cfg = json.loads((REPO_ROOT / "models" / "v22_scaling_constants.json").read_text(encoding="utf-8"))
        with (REPO_ROOT / "models" / "v22_multitask_models.pkl").open("rb") as f:
            bundle = pickle.load(f)
        p10 = pd.read_csv(REPO_ROOT / "docs" / "downloads" / "VN_DARU_10Papers_Panel.csv").tail(13)
        cand = pd.DataFrame(
            [{
                "pub_date": "2026-12-15", "sitemap_paper": "VTV",
                "url": "https://vtv.vn/han-quoc-lap-khuon-kho-phap-ly-cho-tai-san-ma-hoa-1.htm",
                "title": "Hàn Quốc lập khuôn khổ pháp lý cho tài sản mã hóa",
                "lead": "Cơ quan quản lý Hàn Quốc chưa có hướng dẫn cụ thể về cấp phép sàn giao dịch tài sản mã hóa.",
                "body": "Dự luật quy định cấp phép tổ chức cung cấp dịch vụ tài sản mã hóa, thí điểm sàn giao dịch và vốn điều lệ. "
                        "Khoảng trống pháp lý, vướng mắc và thiếu hướng dẫn khiến doanh nghiệp khó triển khai theo nghị quyết của Chính phủ. " * 4,
            }]
        )
        tot = {p: int(p10[f"tot_raw_{p}"].median()) for p in wiu.PAPERS_10}
        n = {}
        for wk in ("2026-12-07", "2026-12-14"):
            excluded: list = []
            row, _ = wiu.score_and_aggregate_week_v22(wk, cand, tot, p10, bundle, cfg, 6, out_manifest_rows=[], out_scope_excluded=excluded)
            n[wk] = (row["n_dara_stories"], row["n_foreign_stories"], len(excluded), row["method_version"])
        self.assertEqual(n["2026-12-07"], (1, 0, 0, cg.LIVE_METHOD_VERSION))
        self.assertEqual(n["2026-12-14"], (0, 1, 1, cg.LIVE_METHOD_VERSION_SCOPED))

    def test_reader_csv_reproduces_headline_mean_for_reference_week(self):
        df = pd.read_csv(REPO_ROOT / "docs" / "downloads" / cg.READER_CSV)
        self.assertFalse(df["diem_vn_daru"].isna().any())
        ref = df[df["tuan_bat_dau"] <= WEEK[0]]
        self.assertAlmostEqual(ref["diem_vn_daru"].tail(13).mean(), 41.01, places=2)
        self.assertAlmostEqual(ref["trung_binh_13_tuan"].iloc[-1], 41.01, places=2)

    def test_gate_blocks_each_known_error(self):
        portal = json.loads((REPO_ROOT / "docs" / "data" / "vndaru_portal_data.json").read_text(encoding="utf-8"))
        wk = (portal["meta"]["period_end_monday"], portal["meta"]["period_end_sunday"])
        review = resolve_approved_legal_review(REPO_ROOT, as_of_date=wk[1])
        self.assertEqual(verify_content_guards(REPO_ROOT, portal, review, *wk), [])
        with tempfile.TemporaryDirectory() as td:
            fx = Path(td) / "r"
            for rel in ("content", "docs/phuong-phap"):
                shutil.copytree(REPO_ROOT / rel, fx / rel)
            (fx / "docs" / "downloads").mkdir(parents=True)
            for rel in (
                "docs/index.html",
                "docs/downloads/tab_licensing_open_questions_ledger.csv",
                "docs/downloads/prefilled_150_ai_suggestions.csv",
                "docs/downloads/completed_human_150_adjudicated.csv",
            ):
                shutil.copy2(REPO_ROOT / rel, fx / rel)
            rv = resolve_approved_legal_review(fx, as_of_date=wk[1])

            def errors(p=portal):
                return "\n".join(verify_content_guards(fx, p, rv, *wk))

            self.assertEqual(errors(), "")

            # Unsigned or incomplete review
            reg_p = fx / "content" / "legal_reviews" / "review_registry.json"
            reg_txt = reg_p.read_text(encoding="utf-8")
            reg = json.loads(reg_txt)
            reg["reviews"].append({"review_id": "x", "reviewed_date": "2027-01-04", "approved": True, "reviewers": [{"id": "huynh-tan-toi"}]})
            reg_p.write_text(json.dumps(reg), encoding="utf-8")
            self.assertIn("instruments_considered", errors())
            self.assertIn("not signed by both co-authors", errors())
            reg_p.write_text(reg_txt, encoding="utf-8")

            # Label disclosure removed from the method page
            meth = fx / "docs" / "phuong-phap" / "index.html"
            meth_txt = meth.read_text(encoding="utf-8")
            meth.write_text(meth_txt.replace("1.050/1.050", ""), encoding="utf-8")
            self.assertIn("not disclosed", errors())
            meth.write_text(meth_txt, encoding="utf-8")

            # Download button reverted to the technical file
            idx = fx / "docs" / "index.html"
            idx_txt = idx.read_text(encoding="utf-8")
            idx.write_text(idx_txt.replace("VN_DARU_Weekly_Simple.csv", "VN_DARU_Weekly_Index.csv"), encoding="utf-8")
            self.assertIn("download button", errors())
            idx.write_text(idx_txt, encoding="utf-8")

            # Q14b put back to OPEN on the site
            if cg.active_instruments(cg.load_legal_watch(fx), rv, *wk):
                bad = copy.deepcopy(portal)
                next(r for r in bad["ledger_19"] if r["question_id"] == "Q14b")["adjudicated_status"] = "OPEN"
                self.assertIn("Q14b is still OPEN", errors(bad))


if __name__ == "__main__":
    unittest.main()
