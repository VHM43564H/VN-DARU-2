"""Consistency of published labels with the public weekly panel, including true zero weeks."""
import csv
import json
from collections import Counter
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"


class TestPublicLabels(unittest.TestCase):
    def test_each_article_matches_the_manifest(self):
        report = json.loads((DOCS / "data/vndaru_weekly_report.json").read_text(encoding="utf-8"))
        expected = {}
        with (DOCS / "downloads/VN_DARU_Article_Manifest_Public.csv").open(encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                if (row["week"] != report["week_start"] or row["in_sitemap_10"].lower() not in ("1", "true")
                        or float(row["is_unique_paper_story_week"]) != 1):
                    continue
                expected[row["sitemap_paper"], row["url"]] = (
                    int(float(row["pred_2_is_vn_reg"])), int(float(row["pred_3_is_vn_strict_u"])))
        counted = Counter()
        for entry in report["week_signals"]:
            key = (entry["outlet_code"], entry["url"])
            flags = entry["is_vn_reg"], entry["is_daru"]
            self.assertEqual(flags, expected[key])
            if flags[0]:
                self.assertNotIn("ngoài chỉ số", entry["category_vi"].lower())
                self.assertNotIn("excluded from index", entry["category_en"].lower())
                counted[key] += 1
        self.assertEqual(counted, Counter(k for k, (a, _) in expected.items() if a))
        self.assertEqual(sum(counted.values()), report["metrics"]["n_dara_stories"])
        self.assertEqual(sum(expected[k][1] for k in counted), report["metrics"]["n_daru_stories"])

    def test_live_score_and_week_move_together(self):
        from bs4 import BeautifulSoup
        with (DOCS / "downloads/VN_DARU_Weekly_Index.csv").open(encoding="utf-8-sig", newline="") as f:
            window = list(csv.DictReader(f))[-13:]
        self.assertEqual(len(window), 13)
        mean = sum(float(w["VN_DARU"] or w["VN_DARU_Realtime_OneSided"]) for w in window) / 13
        n = sum(int(float(w["n_daru_stories"])) for w in window)
        denom = sum(float(w["tot_10papers_stab"] or w["tot_10papers_onesided"]) for w in window)
        mu = json.loads((ROOT / "models/v22_scaling_constants.json").read_text(encoding="utf-8"))["mu_rate_daru_per10k"]
        pooled = 1_000_000 * n / denom / mu
        home = BeautifulSoup((DOCS / "index.html").read_bytes().decode("utf-8"), "html.parser")
        self.assertEqual(home.find(id="kpi13wMean").get_text(strip=True), f"{mean:.2f}".replace(".", ","))
        self.assertIn(f"{pooled:.2f}".replace(".", ","), home.find(id="kpi13wSub").get_text(" ", strip=True))
        bulletin = DOCS / "ban-tin" / window[-1]["week"] / "index.html"
        text = BeautifulSoup(bulletin.read_bytes().decode("utf-8"), "html.parser").get_text(" ", strip=True)
        for val in (mean, pooled):
            self.assertIn(f"{val:.2f}".replace(".", ","), text)
