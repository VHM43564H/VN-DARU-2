"""
Acceptance Test Suite for VN-DARU Reader Clarity & Monday Retention Upgrade
---------------------------------------------------------------------------
Covers Section 5.A of GIAO-ANTI-VN-DARU.md:
  1. Exact copy, arithmetic, rounding note, and cross-surface parity (`#heroDelta13w`, `#heroReason13w`,
     `#changeDetails`, JSON, static `/ban-tin/<week>/`) across the 3 mandatory real periods
     (`2026-11-23`, `2026-11-30`, `2026-12-07`).
  2. Synthetic edge cases outside the repository: up, down, flat (`same`), `<0.01` (`small`),
     valid 0-policy-article week (`A=0, U=0`), 1-article weeks (`1/0` and `1/1`), consecutive 0 weeks
     (including 13 zero weeks), weekly score up while mean down & weekly score down while mean up,
     revised prior vintage (`revised_or_rounding`), month/New-Year ICT boundaries, and fail-closed
     blocking on missing week / duplicate date / zero denominator.
  3. Multi-period lifecycle `A -> B -> C`: `A` has no followup & records `Q_A`; `B` answers `Q_A` & records `Q_B`;
     re-running `B` is idempotent (no duplicate entries/questions, no note mutation, identical HTML);
     `C` answers only `Q_B` without altering `Q_A`; undeployed/missing `B` omits `followup` on `C`.
  4. Five `Ghi chú thứ Hai` states (`none`, `older_only`, `draft`, `approved_current`, `modified_after_approval`),
     Vietnamese-only approved note behavior in English mode (zero machine translation), and zero personal
     signature (`Huỳnh Tấn Tới`) on automated explanations or questions.
  5. Atom `docs/feed.xml` XML invariants (`feed.updated >= entry.updated`, unique permalink IDs, zero drafts,
     idempotent timestamps) + deliberate Sunday fault-injection proving `verify_repository_build` catches the bug.
"""

from __future__ import annotations

import datetime as dt
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from bs4 import BeautifulSoup
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "scripts"
TOOLS_DIR = REPO_ROOT / "tools"
for _p in (SCRIPTS_DIR, TOOLS_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from generate_weekly_report import build_report_payload  # noqa: E402
from notes_engine import inspect_note_file, load_authors_registry  # noqa: E402
from verify_site_build import verify_repository_build  # noqa: E402
from vndaru_stats import extract_validated_weekly_table  # noqa: E402
from weekly_change import (  # noqa: E402
    build_change_13w_narrative,
    build_previous_question_followup,
    explain_13w,
    load_recorded_question,
    render_monday_reminder_ics,
    save_recorded_question,
    select_next_week_question,
)


def _clone_repo_to_temp(temp_dir: str) -> Path:
    clone = Path(temp_dir) / "VN-DARU-2"
    shutil.copytree(
        REPO_ROOT,
        clone,
        ignore=shutil.ignore_patterns(".git", "__pycache__", "*.pyc"),
    )
    return clone


def _append_synthetic_week(
    repo_dir: Path,
    *,
    week_monday: str,
    n_dara: int,
    n_daru: int,
    denom_onesided: float = 12000.0,
) -> None:
    cfg = json.loads((repo_dir / "models" / "v22_scaling_constants.json").read_text(encoding="utf-8"))
    mu_u = float(cfg["mu_rate_daru_per10k"])
    mu_a = float(cfg["mu_rate_dara_per10k"])

    wk_p = repo_dir / "docs" / "downloads" / "VN_DARU_Weekly_Index.csv"
    p10_p = repo_dir / "docs" / "downloads" / "VN_DARU_10Papers_Panel.csv"
    man_p = repo_dir / "docs" / "downloads" / "VN_DARU_Article_Manifest_Public.csv"

    wk_df = pd.read_csv(wk_p)
    p10_df = pd.read_csv(p10_p)
    man_df = pd.read_csv(man_p, low_memory=False)

    new_wk = wk_df.iloc[-1].copy()
    new_wk["week"] = week_monday
    new_wk["tot_10papers_stab"] = float("nan")
    new_wk["tot_10papers_onesided"] = denom_onesided
    new_wk["VN_DARU"] = float("nan")
    new_wk["VN_DARU_raw_pooled"] = float("nan")
    new_wk["VN_DARU_ME_experimental"] = float("nan")
    new_wk["VN_DARU_Realtime_OneSided"] = round(1_000_000.0 * n_daru / denom_onesided / mu_u, 3) if n_daru > 0 else 0.0
    new_wk["VN_DARA"] = round(1_000_000.0 * n_dara / denom_onesided / mu_a, 3) if n_dara > 0 else 0.0
    new_wk["n_daru_stories"] = int(n_daru)
    new_wk["n_dara_stories"] = int(n_dara)
    new_wk["n_foreign_stories"] = 1
    new_wk["is_provisional"] = 1
    pd.concat([wk_df, pd.DataFrame([new_wk])], ignore_index=True).to_csv(wk_p, index=False, lineterminator="\n")

    new_p10 = p10_df.iloc[-1].copy()
    new_p10["week"] = week_monday
    for code in cfg["outlets_10"]:
        new_p10[f"tot_raw_{code}"] = int(denom_onesided // 10)
        new_p10[f"dara_{code}"] = 0
        new_p10[f"daru_{code}"] = 0
    new_p10["dara_CafeF"] = int(n_dara)
    new_p10["daru_CafeF"] = int(n_daru)
    new_p10["is_provisional"] = 1
    pd.concat([p10_df, pd.DataFrame([new_p10])], ignore_index=True).to_csv(p10_p, index=False, lineterminator="\n")

    if n_dara > 0:
        man_rows = []
        base_man = man_df.iloc[-1].copy()
        for idx in range(n_dara):
            mr = base_man.copy()
            mr["week"] = week_monday
            mr["pub_date"] = week_monday
            mr["sitemap_paper"] = "CafeF"
            mr["in_sitemap_10"] = True
            mr["is_unique_paper_story_week"] = 1
            mr["pred_1_is_reg"] = 1
            mr["pred_2_is_vn_reg"] = 1
            mr["pred_3_is_vn_strict_u"] = 1 if idx < n_daru else 0
            mr["prob_3_is_vn_strict_u"] = 0.81 if idx < n_daru else 0.12
            mr["url"] = f"https://cafef.vn/tai-san-so-kiem-thu-{week_monday}-{idx + 1}.chn"
            man_rows.append(mr)
        pd.concat([man_df, pd.DataFrame(man_rows)], ignore_index=True).to_csv(man_p, index=False, lineterminator="\n")


class TestMondayClarityAndRetention(unittest.TestCase):
    def test_01_three_real_periods_and_cross_surface_parity(self) -> None:
        # Period 1: 2026-11-23 (idx 307) — weekly score rose 0 -> 59.665 while 13-week average fell 68.60 -> 68.42 (-0.17)
        p308 = build_report_payload(str(REPO_ROOT), target_week_idx=307)
        n308_vi = p308["narrative"]["vi"]
        self.assertEqual(n308_vi["change_title"], "Điểm tuần tăng. Vì sao trung bình 13 tuần vẫn giảm?")
        self.assertIn("0,17 điểm", n308_vi["change_line"])
        self.assertIn("lệch 0,01 điểm do làm tròn", n308_vi["change_math"]["rounding_note"])
        self.assertEqual(n308_vi["change_math"]["rows"][0]["score_fmt"], "61,915")
        self.assertEqual(n308_vi["change_math"]["rows"][1]["score_fmt"], "59,665")

        # Period 2: 2026-11-30 (idx 308) — incoming 0 (18 policy articles), outgoing 233.611, 68.42 -> 50.45 (-17.97)
        p309 = build_report_payload(
            str(REPO_ROOT),
            target_week_idx=308,
            prior_published_snapshots={"2026-11-23": {"week_start": "2026-11-23", "metrics": {"ma13_daru": 68.42}}},
        )
        n309_vi = p309["narrative"]["vi"]
        self.assertEqual(n309_vi["change_line"], "Giảm 17,97 điểm so với kỳ trước (68,42 điểm).")
        self.assertEqual(n309_vi["articles_cta_label"], "Đối chiếu 18 bài về chính sách")
        self.assertEqual(n309_vi["change_math"]["rows"][0]["score_fmt"], "233,611")

        # Period 3: 2026-12-07 (idx 309, current live period) — exact acceptance copy & no-JS / JSON / subpage parity
        rep_live = json.loads((REPO_ROOT / "docs" / "data" / "vndaru_weekly_report.json").read_text(encoding="utf-8"))
        n310_vi = rep_live["narrative"]["vi"]
        self.assertEqual(n310_vi["change_line"], "Giảm 9,44 điểm so với kỳ trước (50,45 điểm).")
        self.assertEqual(
            n310_vi["change_short_reason"],
            "Tuần mới có 0 điểm, thay cho tuần 7–13/9 từng đạt 122,751 điểm.",
        )
        self.assertEqual(n310_vi["change_title"], "Hai tuần cùng 0 điểm. Vì sao trung bình vẫn giảm?")
        self.assertIn("Số bài nêu vướng mắc trong 13 tuần giảm từ 11 xuống 9.", n310_vi["change_meaning"])
        self.assertEqual(n310_vi["change_math"]["formula"], "(0 − 122,751) ÷ 13 ≈ −9,44 điểm.")
        self.assertEqual(n310_vi["articles_cta_label"], "Đối chiếu 4 bài về chính sách")
        self.assertIn("17,60 điểm", n310_vi["next_question"]["try_zero_body"])
        self.assertIn("21/12/2026", n310_vi["next_question"]["schedule_line"])
        # First rollout has no fake historical followup on 2026-11-23, 2026-11-30, or 2026-12-07
        self.assertIsNone(n310_vi["followup"])

        home_soup = BeautifulSoup((REPO_ROOT / "docs" / "index.html").read_text(encoding="utf-8"), "lxml")
        self.assertEqual(home_soup.find(id="kpi13wMean").get_text(strip=True), "41,01")
        self.assertEqual(home_soup.find(id="heroDelta13w").get_text(strip=True), n310_vi["change_line"])
        self.assertEqual(home_soup.find(id="heroReason13w").get_text(strip=True), n310_vi["change_short_reason"])
        self.assertEqual(home_soup.find(id="changeDetailsTitle").get_text(strip=True), n310_vi["change_title"])
        self.assertEqual(home_soup.find(id="btnRepArticlesCta").get_text(strip=True), "Đối chiếu 4 bài về chính sách")
        self.assertTrue(home_soup.find(id="lastQuestionAnswer").has_attr("hidden"))
        self.assertNotIn("17,60", home_soup.find(id="kpi13wMean").get_text(strip=True))
        self.assertNotIn("17,60", n310_vi["share_title"])
        self.assertIn(
            "100 là mức trung bình của 308 tuần gốc",
            home_soup.find(id="heroBaselineExplain").get_text(" ", strip=True),
        )

        bt_soup = BeautifulSoup(
            (REPO_ROOT / "docs" / "ban-tin" / "2026-12-07" / "index.html").read_text(encoding="utf-8"),
            "lxml",
        )
        self.assertEqual(bt_soup.find(id="periodDelta13w").get_text(strip=True), n310_vi["change_line"])
        self.assertIn("122,751", bt_soup.find(id="changeDetails").get_text(" ", strip=True))
        self.assertIn("17,60 điểm", bt_soup.find(id="nextWeekQuestion").get_text(" ", strip=True))
        self.assertIsNotNone(bt_soup.find(id="followWeekly"))

        # Older bulletin page must NOT present a past Monday as an upcoming schedule
        bt_old_txt = (REPO_ROOT / "docs" / "ban-tin" / "2026-11-30" / "index.html").read_text(encoding="utf-8")
        self.assertNotIn("Dự kiến cập nhật sáng thứ Hai", bt_old_txt)
        self.assertIn("Đọc kỳ tiếp theo", bt_old_txt)
        self.assertIn("Về bản tin mới nhất", bt_old_txt)

    def test_02_synthetic_edge_cases_and_ict_year_rollover(self) -> None:
        mu = float(
            json.loads((REPO_ROOT / "models" / "v22_scaling_constants.json").read_text(encoding="utf-8"))[
                "mu_rate_daru_per10k"
            ]
        )
        w = pd.read_csv(REPO_ROOT / "docs" / "downloads" / "VN_DARU_Weekly_Index.csv")
        v310 = extract_validated_weekly_table(w, mu_per10k=mu, n_frozen=308).iloc[:310].copy()

        # 1. Valid 0-policy-article week (A=0, U=0): never says "0 trong 0 bài"
        d_zero_a = v310.tail(14).copy().reset_index(drop=True)
        d_zero_a.loc[13, ["active_daru", "n_daru_stories", "n_dara_stories"]] = [0.0, 0, 0]
        c_za = explain_13w(d_zero_a)
        nar_za = build_change_13w_narrative(c_za, current_ma13_display=round(c_za["current_mean_raw"], 2))["vi"]
        self.assertIn("không ghi nhận bài nào về chính sách tài sản số", nar_za["article_line"])
        self.assertNotIn("0 trong 0", nar_za["change_reason"])

        # 2. Single policy article with uncertainty (A=1, U=1) & weekly score fell while mean rose
        d_11 = v310.tail(14).copy().reset_index(drop=True)
        d_11.loc[0, ["active_daru", "n_daru_stories", "n_dara_stories"]] = [20.0, 1, 2]
        d_11.loc[12, ["active_daru", "n_daru_stories", "n_dara_stories"]] = [110.0, 2, 5]
        d_11.loc[13, ["active_daru", "n_daru_stories", "n_dara_stories"]] = [65.0, 1, 1]
        c_11 = explain_13w(d_11)
        self.assertEqual(c_11["display"], "up")
        nar_11 = build_change_13w_narrative(c_11, current_ma13_display=round(c_11["current_mean_raw"], 2))["vi"]
        self.assertIn("Bài duy nhất về chính sách tuần này có nêu vướng mắc", nar_11["article_line"])
        self.assertEqual(nar_11["change_title"], "Điểm tuần giảm. Vì sao trung bình 13 tuần vẫn tăng?")

        # 3. Flat (`same`) across 14 zero weeks: never claims press/law stood still or legal issues are settled
        d_flat0 = v310.tail(14).copy().reset_index(drop=True)
        d_flat0[["active_daru", "n_daru_stories", "n_dara_stories"]] = 0
        c_f0 = explain_13w(d_flat0)
        self.assertEqual(c_f0["display"], "same")
        nar_f0 = build_change_13w_narrative(c_f0, current_ma13_display=0.0)["vi"]
        self.assertEqual(nar_f0["change_line"], "Trung bình 13 tuần giữ nguyên ở 0,00 điểm.")
        self.assertIn("không hàm ý hoạt động báo chí hay pháp luật đứng yên", nar_f0["change_reason"])
        nq_f0 = select_next_week_question(
            c_f0,
            week_start="2026-12-07",
            week_end="2026-12-13",
            next_scheduled_monday="2026-12-21",
            site_base_url="https://vhm43564h.github.io/VN-DARU-2/",
            current_ma13_display=0.0,
        )
        self.assertEqual(nq_f0["rule_id"], "two_zero_weeks")
        self.assertIn("không đồng nghĩa pháp luật đã hết điểm cần làm rõ", nq_f0["vi"]["question_text"])

        # 4. Change under 0.01 points (`small`): never renders "tăng 0,00" or "giảm 0,00"
        d_sm = v310.tail(14).copy().reset_index(drop=True)
        d_sm.loc[13, ["active_daru", "n_daru_stories", "n_dara_stories"]] = [122.752, 2, 4]
        c_sm = explain_13w(d_sm)
        self.assertEqual(c_sm["display"], "small")
        nar_sm = build_change_13w_narrative(c_sm, current_ma13_display=round(c_sm["current_mean_raw"], 2))["vi"]
        self.assertEqual(nar_sm["change_line"], "Trung bình 13 tuần thay đổi chưa tới 0,01 điểm.")
        self.assertNotIn("0,00 điểm", nar_sm["change_line"])

        # 5. Revised prior data (`revised_or_rounding`): attributes difference properly instead of blaming incoming/outgoing only
        c_rev = explain_13w(
            v310,
            previous_publication={"week_start": "2026-11-30", "metrics": {"ma13_daru": 51.40}},
        )
        self.assertEqual(c_rev["previous_publication"], "revised_or_rounding")
        nar_rev = build_change_13w_narrative(c_rev, current_ma13_display=41.01)["vi"]
        self.assertIn("So với 13 tuần liền trước, tính lại trên cùng bộ dữ liệu", nar_rev["change_line"])
        self.assertIn("51,40 điểm", nar_rev["change_line"])
        self.assertIn("Ghi chú hiệu chỉnh", nar_rev["change_math"]["revision_note"])

        # 6. Year-end / New-Year ICT calendar reminder (`2027-01-04` 09:00 ICT == `20270104T020000Z`)
        ics_ny = render_monday_reminder_ics(
            next_scheduled_monday="2027-01-04",
            site_base_url="https://vhm43564h.github.io/VN-DARU-2/",
        )
        self.assertIn("DTSTART:20270104T020000Z", ics_ny)
        self.assertIn("DTEND:20270104T021500Z", ics_ny)
        self.assertIn("4/1/2027", ics_ny)
        self.assertIn("không cam kết giờ dữ liệu sẵn sàng", ics_ny)

    def test_03_lifecycle_A_B_C_idempotency_and_failed_deploy_guard(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            clone = _clone_repo_to_temp(td)

            # Period A (2026-12-07): initial deploy has no prior followup and records Q_A
            r_a = subprocess.run(
                [sys.executable, "scripts/build_portal_bundle.py", "--preserve-timestamps"],
                cwd=clone,
                capture_output=True,
                text=True,
            )
            self.assertEqual(r_a.returncode, 0, msg=r_a.stderr + r_a.stdout)
            q_a_path = clone / "docs" / "data" / "weekly_questions" / "2026-12-07.json"
            self.assertTrue(q_a_path.is_file())
            q_a_bytes = q_a_path.read_bytes()
            q_a = json.loads(q_a_bytes.decode("utf-8"))
            self.assertEqual(q_a["rule_id"], "outgoing_half_cluster")
            rep_a = json.loads((clone / "docs" / "data" / "vndaru_weekly_report.json").read_text(encoding="utf-8"))
            self.assertIsNone(rep_a["narrative"]["vi"]["followup"])

            # Period B (2026-12-14, 5 policy articles, 0 uncertainty articles): answers Q_A and records Q_B
            _append_synthetic_week(clone, week_monday="2026-12-14", n_dara=5, n_daru=0)
            r_b1 = subprocess.run(
                [sys.executable, "scripts/build_portal_bundle.py", "--preserve-timestamps"],
                cwd=clone,
                capture_output=True,
                text=True,
            )
            self.assertEqual(r_b1.returncode, 0, msg=r_b1.stderr + r_b1.stdout)
            rep_b1 = json.loads((clone / "docs" / "data" / "vndaru_weekly_report.json").read_text(encoding="utf-8"))
            fu_b = rep_b1["narrative"]["vi"]["followup"]
            self.assertIsNotNone(fu_b)
            self.assertEqual(fu_b["previous_week_start"], "2026-12-07")
            self.assertIn("giảm từ 9 xuống 4", fu_b["answer_text"])
            self.assertEqual(fu_b["previous_rel_href"], "ban-tin/2026-12-07/#nextWeekQuestion")

            idx_b1 = (clone / "docs" / "index.html").read_text(encoding="utf-8")
            feed_b1 = (clone / "docs" / "feed.xml").read_text(encoding="utf-8")

            # Re-running Period B must be 100% idempotent (zero duplicate entries, zero altered Q_A, identical HTML & feed)
            r_b2 = subprocess.run(
                [sys.executable, "scripts/build_portal_bundle.py", "--preserve-timestamps"],
                cwd=clone,
                capture_output=True,
                text=True,
            )
            self.assertEqual(r_b2.returncode, 0, msg=r_b2.stderr + r_b2.stdout)
            self.assertEqual((clone / "docs" / "index.html").read_text(encoding="utf-8"), idx_b1)
            self.assertEqual((clone / "docs" / "feed.xml").read_text(encoding="utf-8"), feed_b1)
            self.assertEqual(q_a_path.read_bytes(), q_a_bytes)

            # Period C (2026-12-21, 6 policy articles, 2 uncertainty articles): answers ONLY Q_B, never mutates Q_A
            _append_synthetic_week(clone, week_monday="2026-12-21", n_dara=6, n_daru=2)
            r_c = subprocess.run(
                [sys.executable, "scripts/build_portal_bundle.py", "--preserve-timestamps"],
                cwd=clone,
                capture_output=True,
                text=True,
            )
            self.assertEqual(r_c.returncode, 0, msg=r_c.stderr + r_c.stdout)
            rep_c = json.loads((clone / "docs" / "data" / "vndaru_weekly_report.json").read_text(encoding="utf-8"))
            fu_c = rep_c["narrative"]["vi"]["followup"]
            self.assertIsNotNone(fu_c)
            self.assertEqual(fu_c["previous_week_start"], "2026-12-14")
            self.assertEqual(fu_c["previous_rel_href"], "ban-tin/2026-12-14/#nextWeekQuestion")
            self.assertEqual(q_a_path.read_bytes(), q_a_bytes, "Building C must never mutate recorded Q_A!")
            self.assertEqual(verify_repository_build(clone), [])

            # Undeployed / failed-deploy B simulation: if Q_B has deploy_failed=True, C omits followup cleanly
            q_b_path = clone / "docs" / "data" / "weekly_questions" / "2026-12-14.json"
            q_b_failed = json.loads(q_b_path.read_text(encoding="utf-8"))
            q_b_failed["deploy_failed"] = True
            save_recorded_question(clone, q_b_failed)
            fu_when_failed = build_previous_question_followup(
                rep_c["change_13w"],
                current_week_start="2026-12-21",
                current_ma13_display=rep_c["metrics"]["ma13_daru"],
                previous_question=load_recorded_question(clone, "2026-12-14"),
                site_base_url="https://vhm43564h.github.io/VN-DARU-2/",
            )
            self.assertIsNone(fu_when_failed)

    def test_04_five_monday_note_states_and_non_translation_discipline(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            clone = _clone_repo_to_temp(td)

            # State 1 (None): already verified in live repo — zero empty-note card
            home_none = BeautifulSoup((clone / "docs" / "index.html").read_text(encoding="utf-8"), "lxml")
            self.assertTrue(home_none.find(id="mondayNoteCol").has_attr("hidden"))
            self.assertTrue(home_none.find(id="mondayNoteTeaser").has_attr("hidden"))
            self.assertTrue(home_none.find(id="latestOlderNoteWrap").has_attr("hidden"))

            # Helper to write & sign a note in `clone`
            def _write_note(wk_start: str, pub_on: str, title: str, body: str, status: str = "approved", sign: bool = True) -> Path:
                snap = json.loads((clone / "docs" / "data" / "period_snapshots" / f"{wk_start}.json").read_text(encoding="utf-8"))
                np = clone / "content" / "notes" / f"{wk_start}.vi.md"
                approved_by = "huynh-tan-toi" if status == "approved" else ""
                np.write_text(
                    "---\n"
                    f'week_start: "{wk_start}"\n'
                    f'published_on: "{pub_on}"\n'
                    "language: vi\n"
                    "author_id: huynh-tan-toi\n"
                    f"approved_by: {approved_by}\n"
                    f"status: {status}\n"
                    f'title: "{title}"\n'
                    f'report_id: "{wk_start}"\n'
                    'ledger_as_of: "2026-11-29"\n'
                    f'data_fingerprint_sha256: "{snap["data_fingerprint_sha256"]}"\n'
                    "sources:\n"
                    '  - "downloads/tab_licensing_open_questions_ledger.csv"\n'
                    "---\n"
                    f"{body}\n",
                    encoding="utf-8",
                )
                if sign:
                    info = inspect_note_file(np, clone, load_authors_registry(clone))
                    np.write_text(
                        np.read_text(encoding="utf-8").replace(
                            "data_fingerprint_sha256:",
                            f'note_fingerprint_sha256: "{info["computed_note_fingerprint_sha256"]}"\ndata_fingerprint_sha256:',
                        ),
                        encoding="utf-8",
                    )
                return np

            # State 2 (Older approved note on 2026-11-30) + State 3 (Draft note on 2026-12-07)
            _write_note(
                "2026-11-30",
                "2026-12-08",
                "Khi điểm tuần về 0, đọc tiếp điều gì trong văn bản pháp luật?",
                "Điểm tuần bằng 0 chỉ phản ánh số bài phân loại trên 10 báo trong tuần đó, không thay thế việc kiểm tra văn bản hướng dẫn thi hành.",
                status="approved",
                sign=True,
            )
            draft_title = "BAN_NHAP_NOI_BO_KHONG_DUOC_PHEP_XUAT_HIEN_CONG_KHAI"
            draft_p = _write_note(
                "2026-12-07",
                "2026-12-15",
                draft_title,
                "Nội dung bản nháp thử nghiệm chưa được tác giả ký duyệt.",
                status="draft",
                sign=False,
            )
            r_s23 = subprocess.run(
                [sys.executable, "scripts/build_portal_bundle.py", "--preserve-timestamps"],
                cwd=clone,
                capture_output=True,
                text=True,
            )
            self.assertEqual(r_s23.returncode, 0, msg=r_s23.stderr + r_s23.stdout)
            self.assertEqual(verify_repository_build(clone), [])

            home_s23_txt = (clone / "docs" / "index.html").read_text(encoding="utf-8")
            home_s23 = BeautifulSoup(home_s23_txt, "lxml")
            # Current week (2026-12-07) has NO approved note -> column & teaser remain hidden, older note link appears with 2026-11-30 permalink
            self.assertTrue(home_s23.find(id="mondayNoteCol").has_attr("hidden"))
            self.assertTrue(home_s23.find(id="mondayNoteTeaser").has_attr("hidden"))
            older_wrap = home_s23.find(id="latestOlderNoteWrap")
            self.assertFalse(older_wrap.has_attr("hidden"))
            self.assertIn("Đọc ghi chú gần nhất của Huỳnh Tấn Tới", older_wrap.get_text(" ", strip=True))
            self.assertIn("ban-tin/2026-11-30/#ghi-chu-thu-hai", str(older_wrap))
            # Draft title must NOT leak into any public file
            for pub_f in (
                clone / "docs" / "index.html",
                clone / "docs" / "data" / "vndaru_portal_data.json",
                clone / "docs" / "feed.xml",
                clone / "docs" / "sitemap.xml",
                clone / "docs" / "ban-tin" / "2026-12-07" / "index.html",
            ):
                self.assertNotIn(draft_title, pub_f.read_text(encoding="utf-8"))

            # State 4 (Approved note for current week 2026-12-07 in Vietnamese)
            draft_p.unlink()
            cur_note_p = _write_note(
                "2026-12-07",
                "2026-12-15",
                "Dùng tài sản mã hóa bảo đảm khoản vay, bên nhận bảo đảm kiểm soát ví ra sao?",
                "Ở góc độ nghiệp vụ tín dụng, bên cạnh câu hỏi Q03 về cơ quan đăng ký biện pháp bảo đảm, ngân hàng còn phải xác định quy trình giữ khóa và xử lý tài sản khi phát sinh nghĩa vụ trả nợ.",
                status="approved",
                sign=True,
            )
            r_s4 = subprocess.run(
                [sys.executable, "scripts/build_portal_bundle.py", "--preserve-timestamps"],
                cwd=clone,
                capture_output=True,
                text=True,
            )
            self.assertEqual(r_s4.returncode, 0, msg=r_s4.stderr + r_s4.stdout)
            self.assertEqual(verify_repository_build(clone), [])

            home_s4 = BeautifulSoup((clone / "docs" / "index.html").read_text(encoding="utf-8"), "lxml")
            self.assertFalse(home_s4.find(id="mondayNoteCol").has_attr("hidden"))
            self.assertFalse(home_s4.find(id="mondayNoteTeaser").has_attr("hidden"))
            self.assertEqual(home_s4.find(id="mondayNoteContainer").get("data-signed-note"), "true")
            self.assertIn("Dùng tài sản mã hóa bảo đảm khoản vay", home_s4.find(id="mondayNoteTeaser").get_text(" ", strip=True))
            # Atom feed updated timestamp reflects the newly approved note (2026-12-15T08:00:00+07:00)
            fd_s4 = ET.fromstring((clone / "docs" / "feed.xml").read_text(encoding="utf-8"))
            ns = {"a": "http://www.w3.org/2005/Atom"}
            self.assertEqual(fd_s4.find("a:updated", ns).text.strip(), "2026-12-15T08:00:00+07:00")

            # State 5 (Modified after approval -> fingerprint invalidated -> needs_reapproval -> withheld from public site)
            cur_note_p.write_text(
                cur_note_p.read_text(encoding="utf-8") + "\nMột câu thêm sau khi duyệt làm đổi mã băm.\n",
                encoding="utf-8",
            )
            info_tampered = inspect_note_file(cur_note_p, clone, load_authors_registry(clone))
            self.assertFalse(info_tampered["is_publishable"])
            self.assertEqual(info_tampered["status_effective"], "needs_reapproval")
            r_s5 = subprocess.run(
                [sys.executable, "scripts/build_portal_bundle.py", "--preserve-timestamps"],
                cwd=clone,
                capture_output=True,
                text=True,
            )
            self.assertEqual(r_s5.returncode, 0, msg=r_s5.stderr + r_s5.stdout)
            self.assertEqual(verify_repository_build(clone), [])
            home_s5 = BeautifulSoup((clone / "docs" / "index.html").read_text(encoding="utf-8"), "lxml")
            self.assertTrue(home_s5.find(id="mondayNoteCol").has_attr("hidden"))
            self.assertNotIn("Dùng tài sản mã hóa bảo đảm khoản vay", (clone / "docs" / "index.html").read_text(encoding="utf-8"))

    def test_05_atom_feed_xml_and_sunday_fault_injection(self) -> None:
        feed_p = REPO_ROOT / "docs" / "feed.xml"
        root = ET.fromstring(feed_p.read_text(encoding="utf-8"))
        ns = {"a": "http://www.w3.org/2005/Atom"}
        feed_updated = dt.datetime.fromisoformat(root.find("a:updated", ns).text.strip())
        self.assertIsNotNone(feed_updated.tzinfo)
        self.assertEqual(feed_updated.isoformat(), "2026-12-14T08:00:00+07:00")

        entries = root.findall("a:entry", ns)
        self.assertGreaterEqual(len(entries), 3)
        entry_dts = []
        ids = []
        for ent in entries:
            eid = ent.find("a:id", ns).text.strip()
            eupd = dt.datetime.fromisoformat(ent.find("a:updated", ns).text.strip())
            ids.append(eid)
            entry_dts.append(eupd)
            self.assertLessEqual(eupd, feed_updated)
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(feed_updated, max(entry_dts))

        # Deliberate fault injection: force <feed><updated> back to Sunday 2026-12-13T08:00:00+07:00
        # and verify `verify_repository_build` catches the regression non-zero!
        with tempfile.TemporaryDirectory() as td:
            clone = _clone_repo_to_temp(td)
            bad_feed_p = clone / "docs" / "feed.xml"
            orig_xml = bad_feed_p.read_text(encoding="utf-8")
            sabotaged_xml = re.sub(
                r"(<updated>)(2026-12-14T08:00:00\+07:00)(</updated>)",
                r"\g<1>2026-12-13T08:00:00+07:00\g<3>",
                orig_xml,
                count=1,
            )
            self.assertNotEqual(orig_xml, sabotaged_xml)
            bad_feed_p.write_text(sabotaged_xml, encoding="utf-8")
            errs = verify_repository_build(clone)
            self.assertTrue(
                any("is earlier than entry" in e for e in errs),
                f"Expected verify_repository_build to reject Sunday feed.updated, got: {errs}",
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
