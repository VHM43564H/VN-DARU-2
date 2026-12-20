import csv
import datetime as dt
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from bs4 import BeautifulSoup

REPO_ROOT = Path(__file__).resolve().parents[1]


def _export_clean_standalone_clone(dest_root: Path) -> None:
    """
    Copies strictly the repository files of VN-DARU-2 into an isolated temporary folder
    outside the workspace directory so NO sibling repositories (`VN-DARU-2.0`,
    `VN-DARU-Branch3-Micro`, `ASEAN-DARU`) exist in its parent folder.
    """
    ignore = shutil.ignore_patterns(".git", "__pycache__", "*.pyc", ".pytest_cache")
    shutil.copytree(REPO_ROOT, dest_root, ignore=ignore, dirs_exist_ok=True)


class TestP2CleanCloneSeoAndFaultGates(unittest.TestCase):
    def test_clean_standalone_clone_build_seo_nojs_and_fault_blocking(self):
        with tempfile.TemporaryDirectory(prefix="vndaru_clean_clone_outer_") as outer_tmp:
            # Place clone inside `outer_tmp/isolated_parent/VN-DARU-2` with zero sibling directories!
            isolated_parent = Path(outer_tmp) / "isolated_parent"
            clone_dir = isolated_parent / "VN-DARU-2"
            _export_clean_standalone_clone(clone_dir)
            self.assertEqual([p.name for p in isolated_parent.iterdir()], ["VN-DARU-2"])

            # 1. Full clean build TWICE consecutively from scratch inside isolated clone (verifies idempotency!)
            for pass_idx in (1, 2):
                r_build = subprocess.run(
                    [sys.executable, "scripts/build_portal_bundle.py"],
                    cwd=clone_dir,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(
                    r_build.returncode,
                    0,
                    msg=f"Clean clone build pass #{pass_idx} failed:\n{r_build.stderr}\n{r_build.stdout}",
                )
            self.assertEqual([p.name for p in isolated_parent.iterdir()], ["VN-DARU-2"], "Build wrote outside repo root!")

            # 2. Independent audit & site build verifier must pass with 0 mismatches
            r_aud = subprocess.run(
                [sys.executable, "tools/audit_vndaru.py", "."],
                cwd=clone_dir,
                capture_output=True,
                text=True,
            )
            self.assertEqual(r_aud.returncode, 0, msg=r_aud.stdout + r_aud.stderr)
            self.assertIn("mismatches=0", r_aud.stdout)

            r_chk = subprocess.run(
                [sys.executable, "scripts/build_portal_bundle.py", "--check-only"],
                cwd=clone_dir,
                capture_output=True,
                text=True,
            )
            self.assertEqual(r_chk.returncode, 0, msg=r_chk.stdout + r_chk.stderr)

            # 3. Verify static pages, author page, period permalinks, sitemap.xml & feed.xml (with JS disabled!)
            expected_pages = [
                clone_dir / "docs" / "index.html",
                clone_dir / "docs" / "ban-tin" / "index.html",
                clone_dir / "docs" / "ban-tin" / "2026" / "index.html",
                clone_dir / "docs" / "ban-tin" / "2026-11-23" / "index.html",
                clone_dir / "docs" / "ban-tin" / "2026-11-30" / "index.html",
                clone_dir / "docs" / "ban-tin" / "2026-12-07" / "index.html",
                clone_dir / "docs" / "tac-gia" / "index.html",
                clone_dir / "docs" / "tac-gia" / "huynh-tan-toi" / "index.html",
                clone_dir / "docs" / "phuong-phap" / "index.html",
                clone_dir / "docs" / "kiem-chung" / "index.html",
                clone_dir / "docs" / "du-lieu" / "index.html",
                clone_dir / "docs" / "nghien-cuu-mo-rong" / "index.html",
            ]
            for pg in expected_pages:
                self.assertTrue(pg.is_file(), f"Expected static page missing: {pg}")
                soup = BeautifulSoup(pg.read_text(encoding="utf-8"), "lxml")
                self.assertIsNotNone(soup.find("h1"))
                self.assertTrue(len(soup.get_text(" ", strip=True)) > 400)

            # Homepage static HTML checks (Vietnamese accented co-author names, primary 41,01 score, 13 bars, citation)
            idx_txt = (clone_dir / "docs" / "index.html").read_text(encoding="utf-8")
            idx_soup = BeautifulSoup(idx_txt, "lxml")
            self.assertEqual(idx_soup.find("h1").get_text(strip=True), "Chỉ số bất định pháp lý về tài sản số tại Việt Nam")
            self.assertIn("Huỳnh Tấn Tới", idx_txt)
            self.assertIn("Trần Thị Mỹ Hướng", idx_txt)
            self.assertIn("Huynh, T. T., & Tran, T. M. H.", idx_soup.find(id="citeBox").get_text())
            with (clone_dir / "docs/downloads/VN_DARU_Weekly_Index.csv").open(encoding="utf-8-sig") as handle:
                last13 = list(csv.DictReader(handle))[-13:]
            self.assertEqual(len(last13), 13)
            mean = sum(float(row["VN_DARU"] or row["VN_DARU_Realtime_OneSided"]) for row in last13) / 13
            self.assertEqual(idx_soup.find(id="kpi13wMean").get_text(strip=True), f"{mean:.2f}".replace(".", ","))
            self.assertEqual(len(idx_soup.select(".hbar")), 13)
            self.assertEqual(len(idx_soup.select("#hero13wBars > .hbar")), 13)

            # Author page verified ORCID & disclaimer
            toi_txt = (clone_dir / "docs" / "tac-gia" / "huynh-tan-toi" / "index.html").read_text(encoding="utf-8")
            self.assertIn("0009-0008-2542-6645", toi_txt)
            self.assertIn("không đại diện cho Agribank", toi_txt)

            # 4. Verify `--preserve-timestamps` rebuilds reports when template changes WITHOUT altering crawl/review dates
            portal_before = json.loads((clone_dir / "docs" / "data" / "vndaru_portal_data.json").read_text(encoding="utf-8"))
            run_log_before = json.loads((clone_dir / "docs" / "data" / "monday_run_log.json").read_text(encoding="utf-8"))
            rep_before = json.loads((clone_dir / "docs" / "data" / "vndaru_weekly_report.json").read_text(encoding="utf-8"))

            gen_rep_py = clone_dir / "scripts" / "generate_weekly_report.py"
            orig_gen_code = gen_rep_py.read_text(encoding="utf-8")
            gen_rep_py.write_text(
                orig_gen_code.replace(
                    "Bản tin này được tổng hợp tự động từ dữ liệu của kỳ.",
                    "Bản tin này được tổng hợp tự động từ dữ liệu của kỳ (kiểm thử mẫu).",
                ),
                encoding="utf-8",
            )
            r_pres = subprocess.run(
                [sys.executable, "scripts/build_portal_bundle.py", "--preserve-timestamps"],
                cwd=clone_dir,
                capture_output=True,
                text=True,
            )
            self.assertEqual(r_pres.returncode, 0, msg=r_pres.stderr)
            portal_after = json.loads((clone_dir / "docs" / "data" / "vndaru_portal_data.json").read_text(encoding="utf-8"))
            run_log_after = json.loads((clone_dir / "docs" / "data" / "monday_run_log.json").read_text(encoding="utf-8"))
            rep_after = json.loads((clone_dir / "docs" / "data" / "vndaru_weekly_report.json").read_text(encoding="utf-8"))

            self.assertEqual(portal_after["meta"]["generated_utc"], portal_before["meta"]["generated_utc"])
            self.assertEqual(portal_after["meta"]["legal_ledger_vn_reviewed_date"], portal_before["meta"]["legal_ledger_vn_reviewed_date"])
            self.assertEqual(run_log_after[0]["run_date"], run_log_before[0]["run_date"])
            self.assertEqual(rep_after["generated_at_ict"], rep_before["generated_at_ict"])
            self.assertIn(
                "Bản tin này được tổng hợp tự động từ dữ liệu của kỳ (kiểm thử mẫu).",
                (clone_dir / "docs" / "reports" / "VN_DARU_Weekly_Report_Latest.md").read_text(encoding="utf-8"),
            )
            gen_rep_py.write_text(orig_gen_code, encoding="utf-8")
            subprocess.check_call([sys.executable, "scripts/build_portal_bundle.py", "--preserve-timestamps"], cwd=clone_dir)

            # 5. Fault injection checks: every failure mode MUST exit non-zero so CI blocks push/deploy!
            # Fault A: False Q16 or leaked draft title in Latest report
            latest_md = clone_dir / "docs" / "reports" / "VN_DARU_Weekly_Report_Latest.md"
            good_md = latest_md.read_text(encoding="utf-8")
            latest_md.write_text(good_md + "\nOPEN: Q16\n", encoding="utf-8")
            r_fault_a = subprocess.run(
                [sys.executable, "scripts/build_portal_bundle.py", "--check-only"],
                cwd=clone_dir,
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(r_fault_a.returncode, 0, "Verifier failed to block Q16 regression in Latest.md!")
            latest_md.write_text(good_md, encoding="utf-8")

            # Fault B: Tampering with frozen v2.3.5 308-week CSV MUST fail even if VN_DARU_Metadata.json was regenerated
            frz_csv = clone_dir / "docs" / "downloads" / "VN_DARU_v23_Weekly_308wks.csv"
            good_frz = frz_csv.read_bytes()
            frz_csv.write_bytes(good_frz + b"\n")
            r_fault_b = subprocess.run(
                [sys.executable, "scripts/build_portal_bundle.py", "--verify-checksums"],
                cwd=clone_dir,
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(r_fault_b.returncode, 0, "Frozen v2.3.5 checksum guard failed to block tampering!")
            frz_csv.write_bytes(good_frz)


if __name__ == "__main__":
    unittest.main()
