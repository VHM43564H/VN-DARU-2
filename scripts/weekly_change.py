# -*- coding: utf-8 -*-
"""
VN-DARU 13-Week Average Change Explainer, Next-Week Question Selector & ICS Reminder Helper
-------------------------------------------------------------------------------------------
Implements:
  1. `explain_13w(vtab, *, previous_publication=None)`: exact 14-week adjacent-window comparison
     in a single dataset vintage using `Decimal` arithmetic on validated weekly rows, never
     subtracting rounded display values.
  2. `build_change_13w_narrative(change_13w, *, current_ma13_display, data_incomplete=False)`:
     deterministic Vietnamese & English explanations across all priority branches (true zero,
     two consecutive zero weeks with falling mean, weekly score rising while 13-week mean falls
     or vice versa, unchanged mean, <0.01 point shift, and prior-vintage revision disclosure).
  3. `select_next_week_question(...)`, `load_recorded_question(...)`, `save_recorded_question(...)`,
     and `build_previous_question_followup(...)`: automated data-driven Monday question continuity
     persisted under `docs/data/weekly_questions/<week_start>.json` without altering scientific CSVs
     or backfilling unverified historical questions.
  4. `render_monday_reminder_ics(...)`: one-shot `.ics` calendar reminder for 09:00 ICT on the
     upcoming Monday without external servers, accounts, or tracking.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
import json
import math
from pathlib import Path
from typing import Any

from editorial_vi import fmt_date_natural_vi, fmt_week_natural_vi
from vndaru_stats import fmt_num_en, fmt_num_vi


def _number(value: Any) -> Decimal:
    try:
        n = Decimal(str(value))
    except (ValueError, InvalidOperation) as exc:
        raise ValueError("Invalid weekly value") from exc
    if not n.is_finite() or n < 0:
        raise ValueError("Missing, negative or non-finite weekly value")
    return n


def _count(value: Any) -> int:
    n = _number(value)
    if n != int(n):
        raise ValueError("Invalid article count")
    return int(n)


def explain_13w(vtab: Any, *, previous_publication: dict[str, Any] | None = None) -> dict[str, Any]:
    """Explanatory data, not the authority for KPI rounding. previous_publication is a previous snapshot, if available."""
    rows = vtab.tail(14).to_dict(orient="records")
    dates: list[date] = []
    scores: list[Decimal] = []
    facts: list[dict[str, Any]] = []
    for row in rows:
        day = date.fromisoformat(str(row["week"]))
        if day.weekday() != 0 or (dates and day - dates[-1] != timedelta(days=7)):
            raise ValueError("Expected consecutive ISO Mondays")
        dates.append(day)
        score = _number(row["active_daru"])
        if _number(row["active_denom"]) <= 0:
            raise ValueError("Invalid denominator")
        u, a = _count(row["n_daru_stories"]), _count(row["n_dara_stories"])
        if u > a or (u == 0 and score != 0):
            raise ValueError("Inconsistent counts or score")
        scores.append(score)
        facts.append(
            dict(
                week=day.isoformat(),
                end=(day + timedelta(days=6)).isoformat(),
                score=float(score),
                daru=u,
                dara=a,
            )
        )
    if len(rows) < 14:
        return dict(available=False, reason="need_14_weeks")

    # Compare adjacent windows in ONE vintage, never their rounded display values.
    old_sum, new_sum = sum(scores[:-1]), sum(scores[1:])
    difference = scores[-1] - scores[0]
    if new_sum - old_sum != difference:
        raise ArithmeticError("Window identity failed")
    old, new, delta = old_sum / 13, new_sum / 13, difference / 13

    prior_status = "not_checked"
    prior_published_val: float | None = None
    if previous_publication is not None:
        if previous_publication.get("week_start") != facts[-2]["week"]:
            raise ValueError("Previous publication belongs to another week")
        raw_prior = previous_publication.get(
            "first_published_ma13_daru",
            (previous_publication.get("metrics") or {}).get("ma13_daru"),
        )
        prior = _number(raw_prior)
        prior_published_val = float(prior)
        prior_status = "same_display" if round(float(old), 2) == float(prior) else "revised_or_rounding"

    display = "same" if difference == 0 else ("up" if difference > 0 else "down")
    if difference and (abs(delta) < Decimal("0.01") or round(float(new), 2) == round(float(old), 2)):
        display = "small"

    result: dict[str, Any] = dict(
        available=True,
        previous_mean_raw=float(old),
        current_mean_raw=float(new),
        delta_raw=float(delta),
        display=display,
        previous_publication=prior_status,
        previous_published_ma13=prior_published_val,
        incoming=facts[-1],
        previous_week=facts[-2],
        outgoing=facts[0],
        next_outgoing=facts[1],
        current_daru=sum(f["daru"] for f in facts[1:]),
        previous_daru=sum(f["daru"] for f in facts[:-1]),
        next_if_zero_raw=float(sum(scores[2:]) / 13),
    )
    if any(isinstance(v, float) and not math.isfinite(v) for v in result.values()):
        raise ValueError("Non-finite summary")
    return result


def fmt_week_score_prose_vi(val: float) -> str:
    """Formats weekly score for natural Vietnamese prose/formula: '0' when zero, otherwise up to 3 decimals with comma."""
    f = float(val)
    if abs(f) < 1e-12:
        return "0"
    s = f"{f:,.3f}".rstrip("0").rstrip(".")
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def fmt_week_score_prose_en(val: float) -> str:
    """Formats weekly score for English prose/formula: '0' when zero, otherwise up to 3 decimals."""
    f = float(val)
    if abs(f) < 1e-12:
        return "0"
    return f"{f:,.3f}".rstrip("0").rstrip(".")


def build_article_count_sentence(n_dara: int, n_daru: int) -> tuple[str, str]:
    """
    Deterministic weekly article-count sentence following Section 2.3 priority table:
      - dara == 0 -> never writes '0 trong 0 bài'
      - dara > 0, daru == 0 -> 'Trong [A] bài về chính sách tuần này, mô hình chưa tìm thấy bài nào nêu vướng mắc.'
      - dara == 1, daru == 1 -> 'Bài duy nhất về chính sách tuần này có nêu vướng mắc theo phân loại của mô hình.'
      - daru > 0 -> 'Trong [A] bài về chính sách tuần này, mô hình nhận diện [U] bài nêu vướng mắc.'
    """
    a = int(n_dara)
    u = int(n_daru)
    if a == 0:
        return (
            "Tuần này, mô hình không ghi nhận bài nào về chính sách tài sản số trong 10 báo được theo dõi.",
            "This week, the model recorded no digital-asset policy articles across the 10 monitored newspapers.",
        )
    if u == 0:
        return (
            f"Trong {a} bài về chính sách tuần này, mô hình chưa tìm thấy bài nào nêu vướng mắc.",
            f"Across {a} policy article{'s' if a != 1 else ''} this week, the model did not find any article mentioning regulatory obstacles.",
        )
    if a == 1 and u == 1:
        return (
            "Bài duy nhất về chính sách tuần này có nêu vướng mắc theo phân loại của mô hình.",
            "The single policy article recorded this week mentioned regulatory obstacles according to the model's classification.",
        )
    return (
        f"Trong {a} bài về chính sách tuần này, mô hình nhận diện {u} bài nêu vướng mắc.",
        f"Across {a} policy articles this week, the model identified {u} article{'s' if u != 1 else ''} mentioning regulatory obstacles.",
    )


def build_change_13w_narrative(
    change_13w: dict[str, Any] | None,
    *,
    current_ma13_display: float,
    data_incomplete: bool = False,
) -> dict[str, dict[str, Any]]:
    """
    Builds synchronized Vietnamese and English explanatory fields (`change_line`, `change_short_reason`,
    `change_cta_label`, `change_title`, `change_reason`, `change_meaning`, `change_math`) strictly from
    `change_13w` facts without hardcoded numbers.
    """
    if data_incomplete or not change_13w or not change_13w.get("available"):
        reason_code = "data_incomplete" if data_incomplete else str((change_13w or {}).get("reason") or "unavailable")
        empty_side = {
            "available": False,
            "reason": reason_code,
            "article_line": "",
            "change_line": "",
            "change_short_reason": "",
            "change_cta_label": "",
            "change_title": "",
            "change_reason": "",
            "change_meaning_heading": "",
            "change_meaning": "",
            "change_math": None,
        }
        return {"vi": dict(empty_side), "en": dict(empty_side)}

    inc = change_13w["incoming"]
    prev_wk = change_13w["previous_week"]
    out = change_13w["outgoing"]
    disp = str(change_13w["display"])
    prior_status = str(change_13w.get("previous_publication") or "not_checked")
    prior_pub_val = change_13w.get("previous_published_ma13")

    old_raw = float(change_13w["previous_mean_raw"])
    new_raw = float(change_13w["current_mean_raw"])
    delta_raw = float(change_13w["delta_raw"])
    cur_daru = int(change_13w["current_daru"])
    prev_daru = int(change_13w["previous_daru"])

    old_disp = round(old_raw, 2)
    new_disp = round(float(current_ma13_display), 2)
    abs_delta_2d = round(abs(delta_raw), 2)

    inc_short_vi = fmt_week_natural_vi(inc["week"], inc["end"], include_year=False)
    prev_short_vi = fmt_week_natural_vi(prev_wk["week"], prev_wk["end"], include_year=False)
    out_short_vi = fmt_week_natural_vi(out["week"], out["end"], include_year=False)
    inc_full_vi = fmt_week_natural_vi(inc["week"], inc["end"], include_year=True)
    out_full_vi = fmt_week_natural_vi(out["week"], out["end"], include_year=True)

    inc_sc_vi = fmt_week_score_prose_vi(inc["score"])
    prev_sc_vi = fmt_week_score_prose_vi(prev_wk["score"])
    out_sc_vi = fmt_week_score_prose_vi(out["score"])

    inc_sc_en = fmt_week_score_prose_en(inc["score"])
    prev_sc_en = fmt_week_score_prose_en(prev_wk["score"])
    out_sc_en = fmt_week_score_prose_en(out["score"])

    art_vi, art_en = build_article_count_sentence(int(inc["dara"]), int(inc["daru"]))

    # 1. `change_line` (1-line summary directly below the 13-week average score)
    if disp == "same":
        if prior_status == "revised_or_rounding" and prior_pub_val is not None:
            change_line_vi = (
                f"So với 13 tuần liền trước, tính lại trên cùng bộ dữ liệu, mức trung bình giữ nguyên ở "
                f"{fmt_num_vi(new_disp)} điểm (bản công bố kỳ trước ghi {fmt_num_vi(prior_pub_val)} điểm)."
            )
            change_line_en = (
                f"Compared with the preceding 13 weeks recalculated on the same dataset, the average held steady at "
                f"{fmt_num_en(new_disp)} points (previously published as {fmt_num_en(prior_pub_val)} points)."
            )
        else:
            change_line_vi = f"Trung bình 13 tuần giữ nguyên ở {fmt_num_vi(new_disp)} điểm."
            change_line_en = f"13-week average unchanged at {fmt_num_en(new_disp)} points."
    elif disp == "small":
        if prior_status == "revised_or_rounding" and prior_pub_val is not None:
            change_line_vi = (
                f"So với 13 tuần liền trước, tính lại trên cùng bộ dữ liệu ({fmt_num_vi(old_disp)} điểm), "
                f"thay đổi chưa tới 0,01 điểm (bản công bố kỳ trước ghi {fmt_num_vi(prior_pub_val)} điểm)."
            )
            change_line_en = (
                f"Compared with the preceding 13 weeks recalculated on the same dataset ({fmt_num_en(old_disp)} points), "
                f"changed by less than 0.01 points (previously published as {fmt_num_en(prior_pub_val)} points)."
            )
        else:
            change_line_vi = "Trung bình 13 tuần thay đổi chưa tới 0,01 điểm."
            change_line_en = "13-week average changed by less than 0.01 points."
    else:
        dir_cap_vi = "Tăng" if disp == "up" else "Giảm"
        dir_low_vi = "tăng" if disp == "up" else "giảm"
        dir_cap_en = "Up" if disp == "up" else "Down"
        dir_low_en = "up" if disp == "up" else "down"
        d_vi = fmt_num_vi(abs_delta_2d, 2)
        d_en = fmt_num_en(abs_delta_2d, 2)
        if prior_status == "same_display":
            change_line_vi = f"{dir_cap_vi} {d_vi} điểm so với kỳ trước ({fmt_num_vi(old_disp)} điểm)."
            change_line_en = f"{dir_cap_en} {d_en} points from the previous period ({fmt_num_en(old_disp)} points)."
        elif prior_status == "revised_or_rounding" and prior_pub_val is not None:
            change_line_vi = (
                f"So với 13 tuần liền trước, tính lại trên cùng bộ dữ liệu ({fmt_num_vi(old_disp)} điểm), "
                f"{dir_low_vi} {d_vi} điểm (bản công bố kỳ trước ghi {fmt_num_vi(prior_pub_val)} điểm)."
            )
            change_line_en = (
                f"Compared with the preceding 13 weeks recalculated on the same dataset ({fmt_num_en(old_disp)} points), "
                f"{dir_low_en} {d_en} points (prior bulletin reported {fmt_num_en(prior_pub_val)} points)."
            )
        else:
            change_line_vi = f"{dir_cap_vi} {d_vi} điểm so với 13 tuần liền trước ({fmt_num_vi(old_disp)} điểm)."
            change_line_en = f"{dir_cap_en} {d_en} points compared with the preceding 13 weeks ({fmt_num_en(old_disp)} points)."

    # 2. Priority selection for `change_title`, `change_short_reason`, `change_cta_label`, `change_reason`
    both_recent_zero = (float(inc["score"]) == 0.0) and (float(prev_wk["score"]) == 0.0)
    wk_rose_mean_fell = (float(inc["score"]) > float(prev_wk["score"])) and (delta_raw < 0.0) and (disp in ("down", "small"))
    wk_fell_mean_rose = (float(inc["score"]) < float(prev_wk["score"])) and (delta_raw > 0.0) and (disp in ("up", "small"))

    if both_recent_zero and disp == "down":
        title_vi = "Hai tuần cùng 0 điểm. Vì sao trung bình vẫn giảm?"
        title_en = "Two consecutive weeks scored 0. Why did the 13-week average still fall?"
        cta_vi = "Vì sao hai tuần cùng 0 điểm mà trung bình vẫn giảm?"
        cta_en = "Why did the average fall when both recent weeks scored 0?"
        short_vi = f"Tuần mới có 0 điểm, thay cho tuần {out_short_vi} từng đạt {out_sc_vi} điểm."
        short_en = f"The new week scored 0 points, replacing week {out['week']} to {out['end']} ({out_sc_en} points)."
        reason_vi = (
            f"{art_vi} Hai tuần gần nhất đều có điểm 0. Khi tính lại trung bình 13 tuần, "
            f"tuần mới thay cho tuần {out_short_vi} từng đạt {out_sc_vi} điểm. Vì vậy, mức trung bình giảm."
        )
        reason_en = (
            f"{art_en} Both of the two most recent weeks scored 0 points. When recalculating the 13-week average, "
            f"the new week replaced week {out['week']} to {out['end']} ({out_sc_en} points), so the 13-week average decreased."
        )
    elif wk_rose_mean_fell:
        title_vi = "Điểm tuần tăng. Vì sao trung bình 13 tuần vẫn giảm?"
        title_en = "The weekly score rose. Why did the 13-week average still decrease?"
        cta_vi = "Vì sao điểm tuần tăng mà trung bình vẫn giảm?"
        cta_en = "Why did the 13-week average fall even though the weekly score rose?"
        short_vi = (
            f"Điểm tuần tăng từ {prev_sc_vi} lên {inc_sc_vi} điểm, nhưng thấp hơn tuần {out_short_vi} "
            f"({out_sc_vi} điểm) vừa ra khỏi phép tính."
        )
        short_en = (
            f"The weekly score rose from {prev_sc_en} to {inc_sc_en} points, but stayed below outgoing week "
            f"{out['week']} ({out_sc_en} points)."
        )
        tail_vi = "giảm nhẹ" if abs_delta_2d < 1.0 else f"giảm {fmt_num_vi(abs_delta_2d)} điểm"
        reason_vi = (
            f"{art_vi} So với tuần liền trước ({prev_short_vi}), điểm tuần tăng từ {prev_sc_vi} lên {inc_sc_vi} điểm. "
            f"Tuy nhiên, tuần {out_short_vi} với {out_sc_vi} điểm vừa ra khỏi phép tính; tuần mới thấp hơn tuần được thay thế nên trung bình 13 tuần vẫn {tail_vi}."
        )
        reason_en = (
            f"{art_en} Compared with the immediately preceding week ({prev_wk['week']}), the weekly score rose from {prev_sc_en} to {inc_sc_en} points. "
            f"However, week {out['week']} to {out['end']} ({out_sc_en} points) left the 13-week window; because the incoming week scored slightly lower than the outgoing week, the 13-week average edged down."
        )
    elif wk_fell_mean_rose:
        title_vi = "Điểm tuần giảm. Vì sao trung bình 13 tuần vẫn tăng?"
        title_en = "The weekly score fell. Why did the 13-week average still rise?"
        cta_vi = "Vì sao điểm tuần giảm mà trung bình vẫn tăng?"
        cta_en = "Why did the 13-week average rise even though the weekly score fell?"
        short_vi = (
            f"Điểm tuần giảm từ {prev_sc_vi} xuống {inc_sc_vi} điểm, nhưng vẫn cao hơn tuần {out_short_vi} "
            f"({out_sc_vi} điểm) vừa ra khỏi phép tính."
        )
        short_en = (
            f"The weekly score fell from {prev_sc_en} to {inc_sc_en} points, yet exceeded outgoing week "
            f"{out['week']} ({out_sc_en} points)."
        )
        reason_vi = (
            f"{art_vi} So với tuần liền trước ({prev_short_vi}), điểm tuần giảm từ {prev_sc_vi} xuống {inc_sc_vi} điểm. "
            f"Tuy nhiên, tuần mới thay cho tuần {out_short_vi} từng ở mức {out_sc_vi} điểm thấp hơn, nên trung bình 13 tuần vẫn tăng."
        )
        reason_en = (
            f"{art_en} Compared with the immediately preceding week ({prev_wk['week']}), the weekly score decreased from {prev_sc_en} to {inc_sc_en} points. "
            f"However, it replaced outgoing week {out['week']} to {out['end']} ({out_sc_en} points), so the 13-week average still increased."
        )
    elif disp == "same":
        title_vi = "Vì sao trung bình 13 tuần giữ nguyên?"
        title_en = "Why did the 13-week average stay unchanged?"
        cta_vi = "Xem hai tuần vào và ra khỏi phép tính"
        cta_en = "Inspect the incoming and outgoing weeks"
        short_vi = f"Tuần mới ({inc_short_vi}) và tuần ra khỏi phép tính ({out_short_vi}) cùng có mức {inc_sc_vi} điểm."
        short_en = f"Both the new week ({inc['week']}) and outgoing week ({out['week']}) scored {inc_sc_en} points."
        reason_vi = (
            f"{art_vi} Tuần mới ({inc_short_vi}) và tuần không còn tính ({out_short_vi}) cùng ở mức {inc_sc_vi} điểm, "
            f"nên trung bình 13 tuần giữ nguyên ở {fmt_num_vi(new_disp)} điểm. Kết quả này chỉ phản ánh số bài được phân loại trên 10 báo, không hàm ý hoạt động báo chí hay pháp luật đứng yên."
        )
        reason_en = (
            f"{art_en} Both the incoming week ({inc['week']}) and outgoing week ({out['week']}) scored {inc_sc_en} points, "
            f"leaving the 13-week average at {fmt_num_en(new_disp)} points. This reflects classified counts across 10 newspapers and does not imply that press or regulatory activity stood still."
        )
    elif disp == "small":
        title_vi = "Vì sao trung bình 13 tuần thay đổi chưa tới 0,01 điểm?"
        title_en = "Why did the 13-week average change by less than 0.01 points?"
        cta_vi = "Xem hai tuần làm thay đổi điểm"
        cta_en = "Inspect the two weeks shifting the average"
        short_vi = f"Tuần mới có {inc_sc_vi} điểm, gần bằng mức {out_sc_vi} điểm của tuần {out_short_vi} không còn tính."
        short_en = f"The new week scored {inc_sc_en} points, nearly matching outgoing week {out['week']} ({out_sc_en} points)."
        reason_vi = (
            f"{art_vi} Khi tính lại trung bình 13 tuần, tuần mới ({inc_sc_vi} điểm) thay cho tuần {out_short_vi} "
            f"({out_sc_vi} điểm), nên mức trung bình thay đổi chưa tới 0,01 điểm."
        )
        reason_en = (
            f"{art_en} When recalculating the 13-week average, the new week ({inc_sc_en} points) replaced week "
            f"{out['week']} to {out['end']} ({out_sc_en} points), shifting the average by less than 0.01 points."
        )
    else:
        dir_low_vi = "tăng" if disp == "up" else "giảm"
        dir_low_en = "increased" if disp == "up" else "decreased"
        d_vi = fmt_num_vi(abs_delta_2d, 2)
        d_en = fmt_num_en(abs_delta_2d, 2)
        if float(inc["score"]) == 0.0 and int(inc["dara"]) > 0 and disp == "down":
            title_vi = f"Có {inc['dara']} bài về chính sách, điểm tuần bằng 0. Vì sao trung bình giảm?"
            title_en = f"{inc['dara']} policy articles, weekly score 0. Why did the 13-week average fall?"
        else:
            title_vi = f"Vì sao trung bình 13 tuần {dir_low_vi} {d_vi} điểm?"
            title_en = f"Why did the 13-week average {'rise' if disp == 'up' else 'fall'} by {d_en} points?"
        cta_vi = "Xem hai tuần làm thay đổi điểm"
        cta_en = "See which two weeks shifted the average"
        short_vi = f"Tuần mới có {inc_sc_vi} điểm, thay cho tuần {out_short_vi} từng đạt {out_sc_vi} điểm."
        short_en = f"The new week scored {inc_sc_en} points, replacing week {out['week']} to {out['end']} ({out_sc_en} points)."
        reason_vi = (
            f"{art_vi} Điểm tuần mới là {inc_sc_vi} điểm. Khi tính lại trung bình 13 tuần, "
            f"tuần mới thay cho tuần {out_short_vi} từng đạt {out_sc_vi} điểm, nên mức trung bình {dir_low_vi} {d_vi} điểm."
        )
        reason_en = (
            f"{art_en} The new week's score is {inc_sc_en} points. When recalculating the 13-week average, "
            f"the new week replaced week {out['week']} to {out['end']} ({out_sc_en} points), so the 13-week average {dir_low_en} by {d_en} points."
        )

    # 3. `change_meaning` ("Điều này có ý nghĩa gì?")
    if cur_daru < prev_daru:
        cnt_vi = f"Số bài nêu vướng mắc trong 13 tuần giảm từ {prev_daru} xuống {cur_daru}."
        cnt_en = f"The 13-week count of articles mentioning regulatory obstacles decreased from {prev_daru} to {cur_daru}."
    elif cur_daru > prev_daru:
        cnt_vi = f"Số bài nêu vướng mắc trong 13 tuần tăng từ {prev_daru} lên {cur_daru}."
        cnt_en = f"The 13-week count of articles mentioning regulatory obstacles increased from {prev_daru} to {cur_daru}."
    else:
        cnt_vi = f"Số bài nêu vướng mắc trong 13 tuần giữ ở mức {cur_daru} bài."
        cnt_en = f"The 13-week count of articles mentioning regulatory obstacles stayed at {cur_daru}."

    if disp == "up":
        meaning_vi = (
            f"{cnt_vi} Mô hình có thể bỏ sót hoặc xếp nhầm bài. Chỉ từ những con số này, "
            "chưa thể suy ra mức độ rủi ro pháp lý hay gán nguyên nhân cho sự kiện ngoài dữ liệu."
        )
        meaning_en = (
            f"{cnt_en} The classifier can miss or misclassify articles. From these press counts alone, "
            "one cannot infer legal risk probabilities or attribute causality to external events."
        )
    else:
        meaning_vi = (
            f"{cnt_vi} Mô hình có thể bỏ sót bài. Chỉ từ những con số này, "
            "chưa thể kết luận các vướng mắc pháp lý đã được giải quyết."
        )
        meaning_en = (
            f"{cnt_en} The classifier can miss articles. From these numbers alone, "
            "one cannot conclude that regulatory obstacles have been resolved."
        )

    # 4. `change_math` ("Xem cách tính" 2-row/2-column breakdown + unrounded vs display rounding note)
    if delta_raw == 0.0:
        formula_vi = f"({inc_sc_vi} − {out_sc_vi}) ÷ 13 = 0,00 điểm."
        formula_en = f"({inc_sc_en} − {out_sc_en}) ÷ 13 = 0.00 points."
    elif disp == "small":
        sign_sym = "+" if delta_raw > 0 else "−"
        formula_vi = f"({inc_sc_vi} − {out_sc_vi}) ÷ 13 ≈ {sign_sym}{fmt_num_vi(abs(delta_raw), 4)} điểm (chưa tới 0,01 điểm)."
        formula_en = f"({inc_sc_en} − {out_sc_en}) ÷ 13 ≈ {sign_sym}{fmt_num_en(abs(delta_raw), 4)} points (under 0.01 points)."
    else:
        sign_sym = "+" if delta_raw > 0 else "−"
        formula_vi = f"({inc_sc_vi} − {out_sc_vi}) ÷ 13 ≈ {sign_sym}{fmt_num_vi(abs_delta_2d, 2)} điểm."
        formula_en = f"({inc_sc_en} − {out_sc_en}) ÷ 13 ≈ {sign_sym}{fmt_num_en(abs_delta_2d, 2)} points."

    display_diff_2d = round(abs(round(new_raw, 2) - old_disp), 2)
    rounding_note_vi = ""
    rounding_note_en = ""
    if disp in ("up", "down") and abs(display_diff_2d - abs_delta_2d) >= 0.005:
        rounding_note_vi = (
            f"Chênh lệch {fmt_num_vi(abs_delta_2d)} điểm được tính từ số gốc trước khi làm tròn; "
            f"hiệu trực tiếp giữa hai số hiển thị ({fmt_num_vi(new_disp)} và {fmt_num_vi(old_disp)}) lệch 0,01 điểm do làm tròn."
        )
        rounding_note_en = (
            f"The {fmt_num_en(abs_delta_2d)}-point change is computed from unrounded values; "
            f"subtracting the two rounded display figures ({fmt_num_en(new_disp)} and {fmt_num_en(old_disp)}) differs by 0.01 due to rounding."
        )

    revision_note_vi = ""
    revision_note_en = ""
    if prior_status == "revised_or_rounding" and prior_pub_val is not None:
        revision_note_vi = (
            f"Ghi chú hiệu chỉnh: Bản tin kỳ trước từng hiển thị {fmt_num_vi(prior_pub_val)} điểm. "
            f"Khi tính lại 13 tuần liền trước trên bộ dữ liệu hiện hành, mức trung bình là {fmt_num_vi(old_disp)} điểm; "
            "phép tính hai tuần vào và ra chỉ giải thích biến động trên cùng phiên bản dữ liệu."
        )
        revision_note_en = (
            f"Revision note: The previous bulletin displayed {fmt_num_en(prior_pub_val)} points. "
            f"Recalculated on the current dataset vintage, the preceding 13-week mean is {fmt_num_en(old_disp)} points; "
            "the incoming-minus-outgoing identity explains only the same-vintage shift."
        )

    math_vi = {
        "toggle_label": "Xem cách tính",
        "intro": "Hai kỳ có chung 12 tuần. Chỉ cần lấy điểm tuần mới trừ điểm tuần cũ rồi chia cho 13.",
        "formula": formula_vi,
        "rounding_note": rounding_note_vi,
        "revision_note": revision_note_vi,
        "rows": [
            {
                "role": "Tuần không còn tính",
                "week_label": out_full_vi,
                "week_iso": out["week"],
                "score_fmt": fmt_num_vi(out["score"], 3),
                "daru": int(out["daru"]),
                "dara": int(out["dara"]),
            },
            {
                "role": "Tuần vừa thêm",
                "week_label": inc_full_vi,
                "week_iso": inc["week"],
                "score_fmt": fmt_num_vi(inc["score"], 3),
                "daru": int(inc["daru"]),
                "dara": int(inc["dara"]),
            },
        ],
    }
    math_en = {
        "toggle_label": "See how this change is calculated",
        "intro": "The two 13-week windows share 12 weeks. Subtract the outgoing week's score from the new week's score and divide by 13.",
        "formula": formula_en,
        "rounding_note": rounding_note_en,
        "revision_note": revision_note_en,
        "rows": [
            {
                "role": "Outgoing week (dropped)",
                "week_label": f"{out['week']} to {out['end']}",
                "week_iso": out["week"],
                "score_fmt": fmt_num_en(out["score"], 3),
                "daru": int(out["daru"]),
                "dara": int(out["dara"]),
            },
            {
                "role": "Incoming week (added)",
                "week_label": f"{inc['week']} to {inc['end']}",
                "week_iso": inc["week"],
                "score_fmt": fmt_num_en(inc["score"], 3),
                "daru": int(inc["daru"]),
                "dara": int(inc["dara"]),
            },
        ],
    }

    return {
        "vi": {
            "available": True,
            "reason": "ok",
            "article_line": art_vi,
            "change_line": change_line_vi,
            "change_short_reason": short_vi,
            "change_cta_label": cta_vi,
            "change_title": title_vi,
            "change_reason": reason_vi,
            "change_meaning_heading": "Điều này có ý nghĩa gì?",
            "change_meaning": meaning_vi,
            "change_math": math_vi,
        },
        "en": {
            "available": True,
            "reason": "ok",
            "article_line": art_en,
            "change_line": change_line_en,
            "change_short_reason": short_en,
            "change_cta_label": cta_en,
            "change_title": title_en,
            "change_reason": reason_en,
            "change_meaning_heading": "What does this mean?",
            "change_meaning": meaning_en,
            "change_math": math_en,
        },
    }


def _questions_dir(repo_root: str | Path) -> Path:
    return Path(repo_root) / "docs" / "data" / "weekly_questions"


def load_recorded_question(repo_root: str | Path, week_start: str) -> dict[str, Any] | None:
    p = _questions_dir(repo_root) / f"{week_start}.json"
    if not p.is_file():
        return None
    try:
        obj = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(obj, dict) and obj.get("week_start") == week_start:
            return obj
    except Exception:
        return None
    return None


def save_recorded_question(repo_root: str | Path, question_record: dict[str, Any]) -> Path:
    qdir = _questions_dir(repo_root)
    qdir.mkdir(parents=True, exist_ok=True)
    wk = str(question_record["week_start"])
    out_p = qdir / f"{wk}.json"
    out_p.write_text(json.dumps(question_record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return out_p


def select_next_week_question(
    change_13w: dict[str, Any],
    *,
    week_start: str,
    week_end: str,
    next_scheduled_monday: str,
    site_base_url: str,
    current_ma13_display: float,
    previous_question: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    """
    Selects ONE concrete, data-verifiable question for the following Monday according to Section 3.2:
      1. Outgoing week next period (`next_outgoing`) accounts for >= 1/2 of the 13-week DARU articles and >= 2 articles.
      2. Two consecutive weeks recorded 0 DARU articles.
      3. Current week recorded >= 1 DARU article.
      4. Fallback policy-application count question (collapsing to schedule-only if identical consecutively with unchanged score).
    Never signs with an author name. Includes illustrative `try_if_zero` math without placing it into KPI/forecast fields.
    """
    if not change_13w or not change_13w.get("available"):
        return None

    inc = change_13w["incoming"]
    prev_wk = change_13w["previous_week"]
    next_out = change_13w["next_outgoing"]
    cur_u13 = int(change_13w["current_daru"])
    inc_u = int(inc["daru"])
    inc_a = int(inc["dara"])
    prev_u = int(prev_wk["daru"])
    nout_u = int(next_out["daru"])
    if_zero_raw = float(change_13w["next_if_zero_raw"])
    if_zero_2d = round(if_zero_raw, 2)

    next_wk_start = (date.fromisoformat(week_start) + timedelta(days=7)).isoformat()
    next_wk_end = (date.fromisoformat(next_wk_start) + timedelta(days=6)).isoformat()
    next_wk_short_vi = fmt_week_natural_vi(next_wk_start, next_wk_end, include_year=False)
    nout_short_vi = fmt_week_natural_vi(next_out["week"], next_out["end"], include_year=False)
    sched_vi = f"Dự kiến cập nhật sáng thứ Hai, {fmt_date_natural_vi(next_scheduled_monday)}."
    sched_en = f"Expected update: Monday morning, {next_scheduled_monday} (ICT)."

    mode = "question"
    if cur_u13 > 0 and nout_u >= 2 and (nout_u * 2 >= cur_u13):
        rule_id = "outgoing_half_cluster"
        q_vi = (
            f"Trong {cur_u13} bài nêu vướng mắc của 13 tuần qua, có {nout_u} bài xuất hiện ở tuần {nout_short_vi}. "
            "Sang kỳ tới, tuần này sẽ ra khỏi phép tính. Tuần mới có bao nhiêu bài nêu vướng mắc, và trung bình 13 tuần sẽ thay đổi ra sao?"
        )
        q_en = (
            f"Of the {cur_u13} articles mentioning regulatory obstacles over the past 13 weeks, {nout_u} appeared in week "
            f"{next_out['week']} to {next_out['end']}, which leaves the window next period. How many obstacle articles will the new week record, and how will the 13-week average shift?"
        )
    elif inc_u == 0 and prev_u == 0:
        rule_id = "two_zero_weeks"
        if cur_u13 == 0:
            q_vi = (
                "Cả hai tuần gần nhất và 13 tuần qua chưa ghi nhận bài nêu vướng mắc theo phân loại của mô hình "
                "(điều này không đồng nghĩa pháp luật đã hết điểm cần làm rõ). Tuần tới, trong số các bài về chính sách, mô hình có ghi nhận bài nào nêu vướng mắc không?"
            )
            q_en = (
                "Neither the two most recent weeks nor the trailing 13-week window recorded any classified obstacle articles "
                "(which does not imply that regulatory questions are settled). Next week, among policy articles, will the model record any article mentioning regulatory obstacles?"
            )
        else:
            q_vi = (
                f"Hai tuần liên tiếp vừa qua có 0 bài nêu vướng mắc (trong khi tuần {nout_short_vi} sắp rời phép tính có {nout_u} bài). "
                "Tuần tới, trong số các bài về chính sách, mô hình có ghi nhận bài nào nêu vướng mắc không?"
            )
            q_en = (
                f"The past two consecutive weeks recorded 0 obstacle articles (while outgoing week {next_out['week']} carries {nout_u}). "
                "Next week, among policy articles, will the model record any article mentioning regulatory obstacles?"
            )
    elif inc_u > 0:
        rule_id = "current_positive_daru"
        q_vi = (
            f"Tuần này mô hình ghi nhận {inc_u} bài nêu vướng mắc trong {inc_a} bài về chính sách. "
            f"Sang tuần tới, số bài nêu vướng mắc có còn ở mức {inc_u} bài không?"
        )
        q_en = (
            f"This week the model recorded {inc_u} article{'s' if inc_u != 1 else ''} mentioning regulatory obstacles out of {inc_a} policy article{'s' if inc_a != 1 else ''}. "
            f"Next week, will the count of obstacle articles remain at {inc_u}?"
        )
    else:
        rule_id = "general_policy_watch"
        q_vi = "Tuần tới, trong các bài về chính sách tài sản số, có bao nhiêu bài đề cập đến cách áp dụng quy định?"
        q_en = "Next week, among digital-asset policy articles, how many will address how regulations are applied in practice?"
        if (
            previous_question
            and previous_question.get("rule_id") == "general_policy_watch"
            and (previous_question.get("vi") or {}).get("question_text") == q_vi
            and change_13w.get("display") == "same"
        ):
            mode = "schedule_only"
            q_vi = ""
            q_en = ""

    try_zero_vi = (
        f"Nếu điểm tuần {next_wk_short_vi} bằng 0 và các tuần còn lại giữ nguyên, "
        f"trung bình 13 tuần sẽ là {fmt_num_vi(if_zero_2d, 2)} điểm. Đây là ví dụ để hiểu cách tính."
    )
    try_zero_en = (
        f"If week {next_wk_start} to {next_wk_end} scores 0 points and the remaining weeks stay unchanged, "
        f"the 13-week average would be {fmt_num_en(if_zero_2d, 2)} points. This is an example to illustrate the calculation."
    )

    base = site_base_url.rstrip("/") + "/"
    return {
        "schema_version": "1.0",
        "week_start": week_start,
        "week_end": week_end,
        "expected_answer_week": next_wk_start,
        "next_scheduled_monday": next_scheduled_monday,
        "published": True,
        "rule_id": rule_id,
        "mode": mode,
        "source_url": f"{base}ban-tin/{week_start}/#nextWeekQuestion",
        "facts": {
            "current_daru_13w": cur_u13,
            "shared_12w_daru": cur_u13 - nout_u,
            "next_outgoing_week": next_out["week"],
            "next_outgoing_end": next_out["end"],
            "next_outgoing_daru": nout_u,
            "next_outgoing_score": float(next_out["score"]),
            "incoming_daru": inc_u,
            "incoming_dara": inc_a,
            "incoming_score": float(inc["score"]),
            "current_ma13_display": round(float(current_ma13_display), 2),
            "next_if_zero_display": if_zero_2d,
        },
        "vi": {
            "eyebrow": "Từ số liệu tuần",
            "heading": "Điều đáng xem vào thứ Hai tới",
            "question_text": q_vi,
            "schedule_line": sched_vi,
            "try_zero_toggle": "Thử tính nếu tuần tới vẫn 0 điểm",
            "try_zero_body": try_zero_vi,
        },
        "en": {
            "eyebrow": "From weekly data",
            "heading": "What to watch next Monday",
            "question_text": q_en,
            "schedule_line": sched_en,
            "try_zero_toggle": "Illustrative check if next week scores 0",
            "try_zero_body": try_zero_en,
        },
    }


def build_previous_question_followup(
    change_13w: dict[str, Any] | None,
    *,
    current_week_start: str,
    current_ma13_display: float,
    previous_question: dict[str, Any] | None,
    site_base_url: str,
    data_incomplete: bool = False,
) -> dict[str, Any] | None:
    """
    Answers the IMMEDIATELY preceding period's published question in <= 2 factual sentences
    once the new week's data is verified. Returns `None` if no prior question was published,
    if prior deploy failed (`published == False` or `deploy_failed == True`), if prior mode
    was `schedule_only`, or if current period data is incomplete.
    """
    if data_incomplete or not change_13w or not change_13w.get("available") or not previous_question:
        return None
    if not previous_question.get("published", True) or previous_question.get("deploy_failed") is True:
        return None
    if previous_question.get("mode") == "schedule_only" or not (previous_question.get("vi") or {}).get("question_text"):
        return None

    prev_wk_expected = (date.fromisoformat(current_week_start) - timedelta(days=7)).isoformat()
    if previous_question.get("week_start") != prev_wk_expected:
        return None

    inc = change_13w["incoming"]
    out = change_13w["outgoing"]
    new_u = int(inc["daru"])
    new_a = int(inc["dara"])
    new_sc = float(inc["score"])
    cur_u13 = int(change_13w["current_daru"])
    new_ma13 = round(float(current_ma13_display), 2)

    pfacts = previous_question.get("facts") or {}
    old_u13 = int(pfacts.get("current_daru_13w", change_13w["previous_daru"]))
    shared_12_expected = int(pfacts.get("shared_12w_daru", old_u13 - int(out["daru"])))
    old_ma13_recorded = pfacts.get("current_ma13_display")
    old_ma13_now = round(float(change_13w["previous_mean_raw"]), 2)

    shared_12_now = cur_u13 - new_u
    vintage_revised = (shared_12_now != shared_12_expected) or (
        old_ma13_recorded is not None and round(float(old_ma13_recorded), 2) != old_ma13_now
    )

    base = site_base_url.rstrip("/") + "/"
    prev_wk_iso = str(previous_question["week_start"])
    prev_link_abs = f"{base}ban-tin/{prev_wk_iso}/#nextWeekQuestion"
    prev_link_rel = f"ban-tin/{prev_wk_iso}/#nextWeekQuestion"
    out_short_vi = fmt_week_natural_vi(out["week"], out["end"], include_year=False)
    inc_short_vi = fmt_week_natural_vi(inc["week"], inc["end"], include_year=False)

    rule_id = str(previous_question.get("rule_id") or "")

    if vintage_revised:
        ans_vi = (
            f"Một số số liệu nền đã được hiệu chỉnh trong phiên bản dữ liệu hiện hành. "
            f"Tuần {inc_short_vi} ghi nhận {new_u} bài nêu vướng mắc trong {new_a} bài về chính sách; tổng 13 tuần hiện là {cur_u13} bài ({fmt_num_vi(new_ma13)} điểm)."
        )
        ans_en = (
            f"Underlying figures were revised in the current dataset vintage. "
            f"Week {inc['week']} recorded {new_u} obstacle article{'s' if new_u != 1 else ''} out of {new_a} policy article{'s' if new_a != 1 else ''}, bringing the 13-week count to {cur_u13} ({fmt_num_en(new_ma13)} points)."
        )
    elif rule_id == "outgoing_half_cluster":
        out_u = int(out["daru"])
        if new_u == 0:
            ans_vi = (
                "Tuần mới không ghi nhận thêm bài nêu vướng mắc theo phân loại của mô hình. "
                f"Khi tuần {out_short_vi} với {out_u} bài không còn được tính, tổng số bài trong 13 tuần giảm từ {old_u13} xuống {cur_u13}."
            )
            ans_en = (
                "The new week recorded no additional obstacle articles according to the model. "
                f"Once week {out['week']} ({out_u} articles) left the window, the 13-week total decreased from {old_u13} to {cur_u13}."
            )
        else:
            dir_u_vi = "giảm từ" if cur_u13 < old_u13 else ("tăng từ" if cur_u13 > old_u13 else "giữ ở mức")
            cnt_cmp_vi = f"{dir_u_vi} {old_u13} {'xuống' if cur_u13 < old_u13 else 'lên'} {cur_u13}" if cur_u13 != old_u13 else f"giữ ở mức {cur_u13}"
            ans_vi = (
                f"Tuần mới ghi nhận thêm {new_u} bài nêu vướng mắc trong {new_a} bài về chính sách (điểm tuần {fmt_num_vi(new_sc)} điểm). "
                f"Khi tuần {out_short_vi} với {out_u} bài không còn được tính, tổng số bài trong 13 tuần {cnt_cmp_vi} và trung bình 13 tuần đạt {fmt_num_vi(new_ma13)} điểm."
            )
            ans_en = (
                f"The new week recorded {new_u} obstacle article{'s' if new_u != 1 else ''} out of {new_a} policy article{'s' if new_a != 1 else ''} (weekly score {fmt_num_en(new_sc)} points). "
                f"With week {out['week']} ({out_u} articles) leaving the window, the 13-week count moved from {old_u13} to {cur_u13} and the 13-week average stands at {fmt_num_en(new_ma13)} points."
            )
    elif rule_id == "two_zero_weeks":
        if new_u == 0:
            if new_a == 0:
                ans_vi = (
                    "Tuần này mô hình không ghi nhận bài nào về chính sách tài sản số trên 10 báo được theo dõi. "
                    f"Trung bình 13 tuần hiện ở mức {fmt_num_vi(new_ma13)} điểm ({cur_u13} bài trong 13 tuần)."
                )
                ans_en = (
                    "This week the model recorded no digital-asset policy articles across the 10 monitored newspapers. "
                    f"The 13-week average is now {fmt_num_en(new_ma13)} points ({cur_u13} articles across 13 weeks)."
                )
            else:
                ans_vi = (
                    f"Trong {new_a} bài về chính sách tuần này, mô hình vẫn chưa tìm thấy bài nào nêu vướng mắc. "
                    f"Trung bình 13 tuần hiện ở mức {fmt_num_vi(new_ma13)} điểm ({cur_u13} bài trong 13 tuần)."
                )
                ans_en = (
                    f"Across {new_a} policy article{'s' if new_a != 1 else ''} this week, the model still recorded 0 obstacle articles. "
                    f"The 13-week average is now {fmt_num_en(new_ma13)} points ({cur_u13} articles across 13 weeks)."
                )
        else:
            ans_vi = (
                f"Trong {new_a} bài về chính sách tuần này, mô hình đã ghi nhận {new_u} bài nêu vướng mắc (điểm tuần {fmt_num_vi(new_sc)} điểm). "
                f"Trung bình 13 tuần hiện ở mức {fmt_num_vi(new_ma13)} điểm."
            )
            ans_en = (
                f"Across {new_a} policy article{'s' if new_a != 1 else ''} this week, the model recorded {new_u} obstacle article{'s' if new_u != 1 else ''} (weekly score {fmt_num_en(new_sc)} points). "
                f"The 13-week average is now {fmt_num_en(new_ma13)} points."
            )
    elif rule_id == "current_positive_daru":
        old_u = int(pfacts.get("incoming_daru", change_13w["previous_week"]["daru"]))
        old_a = int(pfacts.get("incoming_dara", change_13w["previous_week"]["dara"]))
        ans_vi = (
            f"Kỳ trước có {old_u} bài nêu vướng mắc trong {old_a} bài về chính sách; tuần này mô hình ghi nhận {new_u} bài nêu vướng mắc trong {new_a} bài về chính sách. "
            f"Trung bình 13 tuần hiện ở mức {fmt_num_vi(new_ma13)} điểm."
        )
        ans_en = (
            f"Last period recorded {old_u} obstacle article{'s' if old_u != 1 else ''} out of {old_a} policy article{'s' if old_a != 1 else ''}; "
            f"this week recorded {new_u} out of {new_a}, with the 13-week average at {fmt_num_en(new_ma13)} points."
        )
    else:
        if new_a == 0:
            ans_vi = (
                "Tuần này mô hình không ghi nhận bài nào về chính sách tài sản số trong 10 báo được theo dõi. "
                f"Trung bình 13 tuần hiện ở mức {fmt_num_vi(new_ma13)} điểm."
            )
            ans_en = (
                "This week the model recorded no digital-asset policy articles across the 10 monitored newspapers. "
                f"The 13-week average stands at {fmt_num_en(new_ma13)} points."
            )
        else:
            ans_vi = (
                f"Trong {new_a} bài về chính sách tuần này, mô hình ghi nhận {new_u} bài nêu vướng mắc khi áp dụng quy định. "
                f"Trung bình 13 tuần hiện ở mức {fmt_num_vi(new_ma13)} điểm."
            )
            ans_en = (
                f"Across {new_a} policy article{'s' if new_a != 1 else ''} this week, the model recorded {new_u} article{'s' if new_u != 1 else ''} mentioning regulatory obstacles. "
                f"The 13-week average stands at {fmt_num_en(new_ma13)} points."
            )

    return {
        "previous_week_start": prev_wk_iso,
        "previous_rule_id": rule_id,
        "vintage_revised": vintage_revised,
        "previous_url": prev_link_abs,
        "previous_rel_href": prev_link_rel,
        "vi": {
            "eyebrow": "Từ số liệu tuần",
            "heading": "Nhìn lại câu hỏi kỳ trước",
            "answer_text": ans_vi,
            "link_label": "Xem câu hỏi tuần trước",
        },
        "en": {
            "eyebrow": "From weekly data",
            "heading": "Looking back at last week's question",
            "answer_text": ans_en,
            "link_label": "View last week's question",
        },
    }


def render_monday_reminder_ics(
    *,
    next_scheduled_monday: str,
    site_base_url: str,
    dtstamp_utc: str = "20261214T010000Z",
) -> str:
    """
    Generates a deterministic one-time RFC 5545 `.ics` calendar reminder for 09:00–09:15 ICT
    (`02:00–02:15 UTC`) on `next_scheduled_monday`. Clearly states it is a reading reminder,
    not a guarantee of data readiness, and collects zero personal data.
    """
    d_mon = date.fromisoformat(str(next_scheduled_monday).strip())
    # 09:00 ICT (UTC+7) == 02:00 UTC
    start_utc = datetime(d_mon.year, d_mon.month, d_mon.day, 2, 0, 0, tzinfo=timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    end_utc = datetime(d_mon.year, d_mon.month, d_mon.day, 2, 15, 0, tzinfo=timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    base = site_base_url.rstrip("/") + "/"
    uid = f"vndaru-monday-read-{d_mon.strftime('%Y%m%d')}@vhm43564h.github.io"
    desc = (
        f"Lịch nhắc đọc bản tin tuần VN-DARU lúc 09:00 sáng thứ Hai (giờ Việt Nam) tại {base}ban-tin/ "
        "(đây là lịch nhắc đọc một lần, không cam kết giờ dữ liệu sẵn sàng)."
    )
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//VN-DARU Open Data//Monday Bulletin Reminder//VI",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "BEGIN:VEVENT",
        f"UID:{uid}",
        f"DTSTAMP:{dtstamp_utc}",
        f"DTSTART:{start_utc}",
        f"DTEND:{end_utc}",
        f"SUMMARY:VN-DARU · Xem bản tin thứ Hai ({fmt_date_natural_vi(d_mon.isoformat())})",
        f"DESCRIPTION:{desc}",
        f"URL:{base}ban-tin/",
        "END:VEVENT",
        "END:VCALENDAR",
        "",
    ]
    return "\r\n".join(lines)
