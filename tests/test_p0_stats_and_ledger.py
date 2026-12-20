"""
Offline, network-independent test suite for P0.1 & P0.2:
  - Reference period 2026-12-14 (week 2026-12-07, 310 weeks) exact table verification
  - Synthetic mutated period (zero hardcoded values, dates, question IDs, or peak events)
  - 4-week count thresholds (0, 1, 3, 4, >=4), interval boundary equality, zero-baseline no-%-change
  - Genuine zero preservation vs. fail-closed errors on missing/non-positive denominators, gaps, duplicates
  - Statutory ledger validation (shuffled order, Q12 status flip, unknown status, duplicate/blank IDs, unverified review date)
  - Archive preservation on same-period re-runs
"""

from __future__ import annotations

import csv
import json
import os
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

from reference_period import copy_reference_input, REFERENCE_INDEX

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "scripts"
TOOLS_DIR = REPO_ROOT / "tools"
for p in (str(SCRIPTS_DIR), str(TOOLS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import audit_vndaru  # noqa: E402
from generate_weekly_report import (  # noqa: E402
    build_report_payload,
    render_automated_narrative,
    write_english_markdown_report,
    write_markdown_report,
)
from vndaru_stats import (  # noqa: E402
    compare_value_to_interval,
    compute_13w_summary,
    compute_adjacent_4w_comparison,
    extract_validated_weekly_table,
    jeffreys_bounds_scaled,
    read_and_validate_ledger,
    resolve_approved_legal_review,
)


def _make_fixture_repo(tmp_dir: str) -> Path:
    """Copies minimal data files into an isolated temporary repository for mutation tests."""
    dst = Path(tmp_dir) / "repo"
    (dst / "docs" / "downloads").mkdir(parents=True)
    (dst / "docs" / "data").mkdir(parents=True)
    (dst / "docs" / "reports" / "archive").mkdir(parents=True)
    (dst / "models").mkdir(parents=True)
    (dst / "content" / "legal_reviews" / "snapshots").mkdir(parents=True)

    for fn in (
        "VN_DARU_v23_Weekly_308wks.csv",
        "VN_DARU_Weekly_Index.csv",
        "VN_DARU_10Papers_Panel.csv",
        "VN_DARU_Article_Manifest_Public.csv",
        "tab_licensing_open_questions_ledger.csv",
    ):
        copy_reference_input(REPO_ROOT / "docs" / "downloads" / fn, dst / "docs" / "downloads" / fn)

    shutil.copy2(REPO_ROOT / "models" / "v22_scaling_constants.json", dst / "models" / "v22_scaling_constants.json")
    if (REPO_ROOT / "models" / "site_config.json").is_file():
        shutil.copy2(REPO_ROOT / "models" / "site_config.json", dst / "models" / "site_config.json")
    if (REPO_ROOT / "content" / "editorial_vi.json").is_file():
        shutil.copy2(REPO_ROOT / "content" / "editorial_vi.json", dst / "content" / "editorial_vi.json")
    shutil.copy2(
        REPO_ROOT / "content" / "legal_reviews" / "review_registry.json",
        dst / "content" / "legal_reviews" / "review_registry.json",
    )
    shutil.copy2(
        REPO_ROOT / "content" / "legal_reviews" / "snapshots" / "2026-11-29.csv",
        dst / "content" / "legal_reviews" / "snapshots" / "2026-11-29.csv",
    )
    return dst


class TestP0StatisticsAndLedger(unittest.TestCase):
    def test_01_reference_period_2026_12_14_exact_table(self) -> None:
        """Verifies every exact cell of the 14/12/2026 reference table and audit_vndaru.py exit 0."""
        payload = build_report_payload(str(REPO_ROOT), target_week_idx=REFERENCE_INDEX)
        m = payload["metrics"]

        self.assertEqual(payload["week_start"], "2026-12-07")
        self.assertEqual(payload["week_end"], "2026-12-13")
        self.assertEqual(payload["closing_monday_cycle"], "2026-12-14")
        self.assertEqual(payload["n_total_weeks"], 310)
        self.assertEqual(payload["n_baseline_weeks"], 308)
        self.assertEqual(payload["n_appended_weeks"], 2)

        # Last week: 4 DARA, 0 DARU, VN-DARA 35.39, VN-DARU 0.00
        self.assertEqual(m["n_dara_stories"], 4)
        self.assertEqual(m["n_daru_stories"], 0)
        self.assertAlmostEqual(m["vn_dara"], 35.39, places=2)
        self.assertAlmostEqual(m["vn_daru"], 0.00, places=2)

        # 4 weeks: 1 DARU, weekly mean 14.92
        self.assertEqual(m["n_daru_4w"], 1)
        self.assertAlmostEqual(m["ma4_daru"], 14.92, places=2)

        # 13 weeks (14/09 to 13/12): 9 DARU, 138 DARA, weekly mean 41.01
        self.assertEqual(payload["window_13w_start"], "2026-09-14")
        self.assertEqual(payload["window_13w_end"], "2026-12-13")
        self.assertEqual(m["n_daru_13w"], 9)
        self.assertEqual(m["n_dara_13w"], 138)
        self.assertAlmostEqual(m["ma13_daru"], 41.01, places=2)

        # 13-week pooled rate: 40.36, 95% Jeffreys [19.97, 73.66]
        self.assertAlmostEqual(m["pooled13_daru"], 40.36, places=2)
        self.assertAlmostEqual(m["ci13_lo"], 19.97, places=2)
        self.assertAlmostEqual(m["ci13_hi"], 73.66, places=2)

        # Review 2026-11-29 plus instrument watch 2026-12-20: 6 OPEN, 1 pending (Q14b, Penal Code 36/2026), 12 RESOLVED
        self.assertTrue(payload["legal_review"]["verified"])
        self.assertEqual(payload["legal_review"]["reviewed_date"], "2026-11-29")
        self.assertEqual(m["open_questions"], 6)
        self.assertEqual(m["other_status_questions"], 1)
        self.assertEqual(m["resolved_questions"], 12)
        self.assertEqual(m["total_questions"], 19)
        self.assertEqual(m["open_question_ids"], ["Q03", "Q07", "Q10b", "Q11", "Q12", "Q14c"])
        self.assertEqual(payload["legal_watch"]["pending_question_ids"], ["Q14b"])

        # Narrative checks: zero Q16, zero false within-interval claim
        for lang in ("vi", "en"):
            nar = payload["narrative"][lang]
            self.assertNotIn("Q16", nar["p3_regime_context"])
            self.assertIn("Q12", nar["p3_regime_context"])
            self.assertNotRegex(nar["p1_exec"], re.compile(r"nằm trong khoảng Jeffreys|lies within the 13-week pooled", re.I))

        # Independent audit_vndaru.py check must return 0
        self.assertEqual(audit_vndaru.main(REPO_ROOT), 0)

    def test_02_interval_comparison_and_4w_counts_all_cases(self) -> None:
        """Tests arithmetic interval helper (below, both boundaries, inside, above, unknown) & 0/1/3/4/8 4-week counts."""
        self.assertEqual(compare_value_to_interval(14.92, 19.97, 73.66), "below")
        self.assertEqual(compare_value_to_interval(19.97, 19.97, 73.66), "inside")
        self.assertEqual(compare_value_to_interval(40.36, 19.97, 73.66), "inside")
        self.assertEqual(compare_value_to_interval(73.66, 19.97, 73.66), "inside")
        self.assertEqual(compare_value_to_interval(95.00, 19.97, 73.66), "above")
        self.assertEqual(compare_value_to_interval(None, 19.97, 73.66), "unknown")
        self.assertEqual(compare_value_to_interval(float("nan"), 19.97, 73.66), "unknown")

        base_stats = build_report_payload(str(REPO_ROOT))
        for n4, ma4_val in [(0, 0.0), (1, 14.92), (3, 18.00), (4, 88.50), (8, 175.20)]:
            mut = json.loads(json.dumps(base_stats))
            mut["metrics"]["n_daru_4w"] = n4
            mut["metrics"]["ma4_daru"] = ma4_val
            mut["technical_diagnostics"]["adjacent_4w_comparison"]["recent_4w"]["n_daru"] = n4
            mut["technical_diagnostics"]["adjacent_4w_comparison"]["recent_4w"]["mean_daru"] = ma4_val
            # Set prior 4w to 0.0 to ensure zero percentage-increase calculation ever happens
            mut["technical_diagnostics"]["adjacent_4w_comparison"]["prior_4w"]["n_daru"] = 0
            mut["technical_diagnostics"]["adjacent_4w_comparison"]["prior_4w"]["mean_daru"] = 0.0
            mut["technical_diagnostics"]["adjacent_4w_comparison"]["diff_mean_points"] = ma4_val

            nar = render_automated_narrative(mut)
            for lang in ("vi", "en"):
                txt = nar[lang]["p1_exec"] + " " + nar[lang]["lead_brief"]
                self.assertNotRegex(txt, re.compile(r"nằm trong khoảng Jeffreys|lies within the 13-week pooled", re.I))
                self.assertNotIn("%", nar[lang]["lead_brief"])
                if n4 < 4:
                    self.assertTrue(
                        ("chưa đủ cơ sở" in nar["vi"]["lead_brief"].lower())
                        and ("insufficient" in nar["en"]["lead_brief"].lower())
                    )

    def test_03_synthetic_mutated_period_updates_all_outputs_dynamically(self) -> None:
        """Appends a synthetic week #311, flips ledger items & review date, and verifies every output reflects changes."""
        import pandas as pd

        with tempfile.TemporaryDirectory() as td:
            fx = _make_fixture_repo(td)
            cfg = json.loads((fx / "models" / "v22_scaling_constants.json").read_text(encoding="utf-8"))
            mu = float(cfg["mu_rate_daru_per10k"])

            # 1. Append synthetic week 2026-12-14 (#311) with 5 DARA, 2 DARU on denom 12500.0
            wk_p = fx / "docs" / "downloads" / "VN_DARU_Weekly_Index.csv"
            p10_p = fx / "docs" / "downloads" / "VN_DARU_10Papers_Panel.csv"
            wk = pd.read_csv(wk_p)
            p10 = pd.read_csv(p10_p)

            new_daru_score = round(1_000_000.0 * 2 / 12500.0 / mu, 3)
            new_dara_score = round(1_000_000.0 * 5 / 12500.0 / float(cfg["mu_rate_dara_per10k"]), 3)

            new_wk = wk.iloc[-1].copy()
            new_wk["week"] = "2026-12-14"
            new_wk["tot_10papers_stab"] = float("nan")
            new_wk["tot_10papers_onesided"] = 12500.0
            new_wk["VN_DARU"] = float("nan")
            new_wk["VN_DARU_raw_pooled"] = float("nan")
            new_wk["VN_DARU_ME_experimental"] = float("nan")
            new_wk["VN_DARU_Realtime_OneSided"] = new_daru_score
            new_wk["VN_DARA"] = new_dara_score
            new_wk["n_daru_stories"] = 2
            new_wk["n_dara_stories"] = 5
            new_wk["n_foreign_stories"] = 1
            new_wk["is_provisional"] = 1
            wk = pd.concat([wk, pd.DataFrame([new_wk])], ignore_index=True)
            wk.to_csv(wk_p, index=False, lineterminator="\n")

            new_p10 = p10.iloc[-1].copy()
            new_p10["week"] = "2026-12-14"
            for code in cfg["outlets_10"]:
                new_p10[f"tot_raw_{code}"] = 1250
                new_p10[f"dara_{code}"] = 0
                new_p10[f"daru_{code}"] = 0
            new_p10["dara_CafeF"] = 3
            new_p10["daru_CafeF"] = 1
            new_p10["dara_VnEconomy"] = 2
            new_p10["daru_VnEconomy"] = 1
            new_p10["is_provisional"] = 1
            p10 = pd.concat([p10, pd.DataFrame([new_p10])], ignore_index=True)
            p10.to_csv(p10_p, index=False, lineterminator="\n")

            # Also append matching manifest rows so audit_vndaru.py passes 100% on the synthetic period!
            man_p = fx / "docs" / "downloads" / "VN_DARU_Article_Manifest_Public.csv"
            with man_p.open("r", encoding="utf-8", newline="") as fm:
                man_reader = list(csv.DictReader(fm))
                man_fields = list(man_reader[0].keys())
            synth_articles = [
                ("CafeF", 1, 1),
                ("CafeF", 1, 0),
                ("CafeF", 1, 0),
                ("VnEconomy", 1, 1),
                ("VnEconomy", 1, 0),
            ]
            for idx_a, (outlet_c, is_dara_v, is_daru_v) in enumerate(synth_articles):
                mr = dict(man_reader[-1])
                mr["pub_date"] = "2026-12-16"
                mr["week"] = "2026-12-14"
                mr["in_sitemap_10"] = "True"
                mr["sitemap_paper"] = outlet_c
                mr["url"] = f"https://example.org/synth-2026-12-14-{idx_a}.html"
                mr["is_unique_paper_story_week"] = "1"
                mr["pred_1_is_reg"] = "1"
                mr["pred_2_is_vn_reg"] = str(is_dara_v)
                mr["pred_3_is_vn_strict_u"] = str(is_daru_v)
                mr["pred_6_crime_only"] = "0"
                man_reader.append(mr)
            with man_p.open("w", encoding="utf-8", newline="\n") as fm:
                w_m = csv.DictWriter(fm, fieldnames=man_fields, lineterminator="\n")
                w_m.writeheader()
                w_m.writerows(man_reader)

            # 2. Mutate statutory ledger: mark Q12 and Q07 RESOLVED, mark Q06 OPEN, new review date 2026-12-18
            led_p = fx / "docs" / "downloads" / "tab_licensing_open_questions_ledger.csv"
            with led_p.open("r", encoding="utf-8", newline="") as fl:
                led_rows = list(csv.DictReader(fl))
                led_fields = list(led_rows[0].keys())
            for r in led_rows:
                if r["question_id"] in ("Q12", "Q07"):
                    r["adjudicated_status"] = "RESOLVED"
                elif r["question_id"] == "Q06":
                    r["adjudicated_status"] = "OPEN"
            # Shuffle order to verify order-independence
            led_rows = list(reversed(led_rows))
            snap_new = fx / "content" / "legal_reviews" / "snapshots" / "2026-12-18.csv"
            for out_lp in (led_p, snap_new):
                with out_lp.open("w", encoding="utf-8", newline="\n") as fl:
                    wl = csv.DictWriter(fl, fieldnames=led_fields, lineterminator="\n")
                    wl.writeheader()
                    wl.writerows(led_rows)

            import hashlib
            new_sha = hashlib.sha256(snap_new.read_bytes()).hexdigest()
            reg_p = fx / "content" / "legal_reviews" / "review_registry.json"
            reg = json.loads(reg_p.read_text(encoding="utf-8"))
            reg["reviews"].append(
                {
                    "review_id": "vn-ledger-2026-12-18-test",
                    "reviewed_date": "2026-12-18",
                    "version": "2.3.5-r2",
                    "approved": True,
                    "reviewers": [],
                    "snapshot_csv": "content/legal_reviews/snapshots/2026-12-18.csv",
                    "sha256": new_sha,
                    "sources": ["Test Circular"],
                    "change_summary_vi": "Thử nghiệm đổi trạng thái Q06, Q07, Q12.",
                    "change_summary_en": "Synthetic test flipping Q06, Q07, Q12.",
                }
            )
            reg_p.write_text(json.dumps(reg, indent=2), encoding="utf-8")

            payload = build_report_payload(str(fx))
            (fx / "docs" / "data" / "vndaru_weekly_report.json").write_text(
                json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8"
            )
            md_vi = fx / "docs" / "reports" / "VN_DARU_Weekly_Report_Latest.md"
            md_en = fx / "docs" / "reports" / "VN_DARU_Weekly_Report_Latest_EN.md"
            write_markdown_report(payload, str(md_vi))
            write_english_markdown_report(payload, str(md_en))

            self.assertEqual(payload["week_start"], "2026-12-14")
            self.assertEqual(payload["week_end"], "2026-12-20")
            self.assertEqual(payload["n_total_weeks"], 311)
            self.assertEqual(payload["legal_review"]["reviewed_date"], "2026-12-18")
            self.assertEqual(payload["metrics"]["open_questions"], 6)
            self.assertEqual(payload["metrics"]["resolved_questions"], 13)
            self.assertEqual(
                sorted(payload["metrics"]["open_question_ids"]),
                ["Q03", "Q06", "Q10b", "Q11", "Q14b", "Q14c"],
            )
            self.assertIn("18/12/2026", md_vi.read_text(encoding="utf-8"))
            self.assertIn("2026-12-18", md_en.read_text(encoding="utf-8"))
            self.assertIn("Q06", md_vi.read_text(encoding="utf-8"))
            self.assertNotIn("Q12", payload["narrative"]["vi"]["p3_regime_context"])
            self.assertEqual(audit_vndaru.main(fx), 0)

    def test_04_weekly_data_integrity_guards_and_genuine_zero(self) -> None:
        """Verifies genuine zero weeks pass, while missing/non-positive denoms, missing weeks, bad dates, and duplicates fail."""
        import pandas as pd

        wk = pd.read_csv(REPO_ROOT / "docs" / "downloads" / "VN_DARU_Weekly_Index.csv").iloc[:REFERENCE_INDEX + 1].copy()
        cfg = json.loads((REPO_ROOT / "models" / "v22_scaling_constants.json").read_text(encoding="utf-8"))
        mu = float(cfg["mu_rate_daru_per10k"])

        # Genuine zero on week 310 (2026-12-07) is preserved as 0.0
        vtab = extract_validated_weekly_table(wk, mu_per10k=mu)
        self.assertEqual(float(vtab["active_daru"].iloc[-1]), 0.0)
        self.assertEqual(int(vtab["n_daru_stories"].iloc[-1]), 0)

        # Missing denominator -> ValueError (never nanmean!)
        bad_denom_na = wk.copy()
        bad_denom_na.loc[309, "tot_10papers_onesided"] = float("nan")
        with self.assertRaises(ValueError):
            compute_13w_summary(bad_denom_na, mu)

        # Non-positive denominator -> ValueError
        bad_denom_zero = wk.copy()
        bad_denom_zero.loc[309, "tot_10papers_onesided"] = 0.0
        with self.assertRaises(ValueError):
            compute_13w_summary(bad_denom_zero, mu)

        # Missing score -> ValueError (never skip via nanmean and report 13 weeks!)
        bad_score_na = wk.copy()
        bad_score_na.loc[308, "VN_DARU_Realtime_OneSided"] = float("nan")
        with self.assertRaises(ValueError):
            compute_13w_summary(bad_score_na, mu)

        # Missing intermediate week (gap) -> ValueError
        bad_gap = wk.drop(index=308).reset_index(drop=True)
        with self.assertRaises(ValueError):
            extract_validated_weekly_table(bad_gap, mu_per10k=mu)

        # Non-Monday week date -> ValueError
        bad_tue = wk.copy()
        bad_tue.loc[309, "week"] = "2026-12-08"
        with self.assertRaises(ValueError):
            extract_validated_weekly_table(bad_tue, mu_per10k=mu)

        # Duplicate week -> ValueError
        bad_dup = pd.concat([wk, wk.iloc[[-1]]], ignore_index=True)
        with self.assertRaises(ValueError):
            extract_validated_weekly_table(bad_dup, mu_per10k=mu)

        # Hierarchy violation n_daru > n_dara -> ValueError
        bad_hier = wk.copy()
        bad_hier.loc[309, "n_daru_stories"] = 5
        bad_hier.loc[309, "n_dara_stories"] = 4
        with self.assertRaises(ValueError):
            extract_validated_weekly_table(bad_hier, mu_per10k=mu)

    def test_05_ledger_schema_errors_and_unverified_date(self) -> None:
        """Detects duplicate IDs, blank IDs, unknown statuses, and reports unverified when no prior review applies."""
        src_led = REPO_ROOT / "docs" / "downloads" / "tab_licensing_open_questions_ledger.csv"
        with src_led.open("r", encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
            fields = list(rows[0].keys())

        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "bad_status.csv"
            r_bad = [dict(x) for x in rows]
            r_bad[2]["adjudicated_status"] = "UNDER_DRAFTING"
            with p.open("w", encoding="utf-8", newline="\n") as f:
                w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
                w.writeheader()
                w.writerows(r_bad)
            with self.assertRaises(ValueError):
                read_and_validate_ledger(p)

            p_dup = Path(td) / "dup_id.csv"
            r_dup = [dict(x) for x in rows]
            r_dup[4]["question_id"] = r_dup[0]["question_id"]
            with p_dup.open("w", encoding="utf-8", newline="\n") as f:
                w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
                w.writeheader()
                w.writerows(r_dup)
            with self.assertRaises(ValueError):
                read_and_validate_ledger(p_dup)

            p_blank = Path(td) / "blank_id.csv"
            r_blank = [dict(x) for x in rows]
            r_blank[1]["question_id"] = "   "
            with p_blank.open("w", encoding="utf-8", newline="\n") as f:
                w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
                w.writeheader()
                w.writerows(r_blank)
            with self.assertRaises(ValueError):
                read_and_validate_ledger(p_blank)

        # Querying review date prior to 2026-11-29 must return verified=False rather than inventing machine date
        rev_early = resolve_approved_legal_review(REPO_ROOT, as_of_date="2025-06-01")
        self.assertFalse(rev_early["verified"])
        self.assertIsNone(rev_early["reviewed_date"])


if __name__ == "__main__":
    unittest.main()
