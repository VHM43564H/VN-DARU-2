"""Unit and full-history verification of `scripts/weekly_change.py` (`explain_13w`) on real 310-week data and edge cases."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import unittest

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import weekly_change  # noqa: E402
from weekly_change import explain_13w  # noqa: E402
from vndaru_stats import compute_window_summary_raw, extract_validated_weekly_table  # noqa: E402


class TestWeeklyChangeProduct(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.mu = float(
            json.loads((ROOT / "models" / "v22_scaling_constants.json").read_text(encoding="utf-8"))[
                "mu_rate_daru_per10k"
            ]
        )
        w = pd.read_csv(ROOT / "docs" / "downloads" / "VN_DARU_Weekly_Index.csv")
        cls.v = extract_validated_weekly_table(w, mu_per10k=cls.mu, n_frozen=308)
        cls.v310 = cls.v.loc[cls.v["week"] <= "2026-12-07"].copy()

    def test_imports_product_module_not_reference(self) -> None:
        mod_path = Path(weekly_change.__file__).resolve()
        self.assertEqual(mod_path, (SCRIPTS_DIR / "weekly_change.py").resolve())

    def test_real_310_and_three_mandatory_periods(self) -> None:
        # 1. Period 2026-12-07 (week #310: two consecutive 0-score weeks, mean falls 50.45 -> 41.01, -9.44)
        x310 = explain_13w(
            self.v310,
            previous_publication={"week_start": "2026-11-30", "metrics": {"ma13_daru": 50.45}},
        )
        self.assertEqual(x310["previous_publication"], "same_display")
        self.assertEqual(
            [round(x310[k], 2) for k in ("previous_mean_raw", "current_mean_raw", "delta_raw", "next_if_zero_raw")],
            [50.45, 41.01, -9.44, 17.60],
        )
        self.assertEqual(
            [x310[k]["week"] for k in ("outgoing", "next_outgoing", "previous_week", "incoming")],
            ["2026-09-07", "2026-09-14", "2026-11-30", "2026-12-07"],
        )
        self.assertEqual(
            [x310[k]["score"] for k in ("outgoing", "next_outgoing", "previous_week", "incoming")],
            [122.751, 304.273, 0.0, 0.0],
        )
        self.assertEqual([x310["previous_daru"], x310["current_daru"], x310["next_outgoing"]["daru"]], [11, 9, 5])
        self.assertEqual([x310[k]["dara"] for k in ("previous_week", "incoming")], [18, 4])

        # 2. Period 2026-11-30 (week #309: incoming 0 replaces 233.611, 68.42 -> 50.45, -17.97)
        v309 = self.v310.iloc[:-1]
        x309 = explain_13w(v309)
        self.assertEqual(x309["incoming"]["week"], "2026-11-30")
        self.assertEqual(x309["outgoing"]["week"], "2026-08-31")
        self.assertEqual([x309["incoming"]["score"], x309["outgoing"]["score"]], [0.0, 233.611])
        self.assertEqual(
            [round(x309[k], 2) for k in ("previous_mean_raw", "current_mean_raw", "delta_raw")],
            [68.42, 50.45, -17.97],
        )

        # 3. Period 2026-11-23 (week #308: weekly score rose 0 -> 59.665 while mean fell 68.60 -> 68.42, -0.17 unrounded)
        v308 = self.v310.iloc[:-2]
        x308 = explain_13w(v308)
        self.assertEqual(x308["incoming"]["week"], "2026-11-23")
        self.assertEqual(x308["outgoing"]["week"], "2026-08-24")
        self.assertEqual([x308["previous_week"]["score"], x308["incoming"]["score"], x308["outgoing"]["score"]], [0.0, 59.665, 61.915])
        self.assertEqual(
            [round(x308[k], 2) for k in ("previous_mean_raw", "current_mean_raw", "delta_raw")],
            [68.60, 68.42, -0.17],
        )

    def test_all_adjacent_periods_match_window_summary(self) -> None:
        counts: dict[str, int] = {}
        for end in range(14, len(self.v) + 1):
            x = explain_13w(self.v.iloc[:end])
            old = compute_window_summary_raw(self.v.iloc[end - 14 : end - 1], self.mu, expected_weeks=13)
            new = compute_window_summary_raw(self.v.iloc[end - 13 : end], self.mu, expected_weeks=13)
            self.assertLessEqual(abs(x["previous_mean_raw"] - old["weekly_mean_daru_raw"]), 1e-9)
            self.assertLessEqual(abs(x["current_mean_raw"] - new["weekly_mean_daru_raw"]), 1e-9)
            self.assertLessEqual(
                abs((x["incoming"]["score"] - x["outgoing"]["score"]) / 13.0 - (new["weekly_mean_daru_raw"] - old["weekly_mean_daru_raw"])),
                1e-9,
            )
            if end < len(self.v):
                self.assertAlmostEqual(
                    x["next_if_zero_raw"] + self.v["active_daru"].iloc[end] / 13.0,
                    explain_13w(self.v.iloc[: end + 1])["current_mean_raw"],
                    places=10,
                )
            self.assertEqual((x["previous_daru"], x["current_daru"]), (old["n_daru"], new["n_daru"]))
            counts[x["display"]] = counts.get(x["display"], 0) + 1
        self.assertEqual(sum(counts.values()), len(self.v) - 13)
        if len(self.v) == 310:
            self.assertEqual(counts, {"down": 110, "same": 84, "up": 103})

    def test_no_lookahead(self) -> None:
        self.assertEqual(explain_13w(self.v310.iloc[:-1])["incoming"]["week"], "2026-11-30")
        self.assertEqual(explain_13w(self.v310.iloc[:-1])["incoming"]["dara"], 18)

    def test_thirteen_or_less(self) -> None:
        for n in (0, 1, 12, 13):
            self.assertFalse(explain_13w(self.v310.head(n))["available"])

    def test_invalid_input(self) -> None:
        bad_cases = (
            ("week", "2026-12-08"),
            ("week", "2026-11-30"),
            ("week", "2026-12-14"),
            ("active_daru", float("nan")),
            ("active_daru", -1),
            ("active_denom", 0),
            ("n_dara_stories", -1),
            ("n_daru_stories", 6),
            ("n_daru_stories", 0.5),
        )
        for key, bad in bad_cases:
            data = self.v310.copy()
            data[key] = data[key].astype(object)
            data.loc[data.index[-1], key] = bad
            with self.subTest(key=key, bad=bad), self.assertRaises(ValueError):
                explain_13w(data)

    def test_small_flat_and_nonzero(self) -> None:
        for score, expected in (
            (122.751, "same"),
            (122.752, "small"),
            (122.750, "small"),
            (123.50, "up"),
            (95.80, "down"),
        ):
            data = self.v310.copy()
            data.loc[data.index[-1], ["active_daru", "n_daru_stories"]] = [score, 1]
            self.assertEqual(explain_13w(data)["display"], expected)

    def test_genuine_zero(self) -> None:
        data = self.v310.tail(14).copy()
        for k in ("active_daru", "n_daru_stories", "n_dara_stories"):
            data[k] = 0
        x = explain_13w(data)
        self.assertEqual((x["display"], x["current_daru"], x["incoming"]["dara"]), ("same", 0, 0))

    def test_revision(self) -> None:
        snap = {"week_start": "2026-11-30", "metrics": {"ma13_daru": 51.12}}
        res = explain_13w(self.v310, previous_publication=snap)
        self.assertEqual(res["previous_publication"], "revised_or_rounding")
        self.assertEqual(res["previous_published_ma13"], 51.12)
        snap["week_start"] = "2026-11-23"
        with self.assertRaises(ValueError):
            explain_13w(self.v310, previous_publication=snap)


if __name__ == "__main__":
    unittest.main(verbosity=2)
