# -*- coding: utf-8 -*-
"""
Shared Vietnamese Editorial Catalog & Natural Formatting Helpers for VN-DARU
----------------------------------------------------------------------------
Loads `content/editorial_vi.json` so static HTML builds, interactive JS bundles,
automated weekly bulletins, static subpages, PDF exports, and Open Graph cards
all consume one canonical Vietnamese editorial dictionary and 19-question catalog.
"""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Any


def load_editorial_vi(repo_root: str | Path) -> dict[str, Any]:
    p = Path(repo_root) / "content" / "editorial_vi.json"
    if not p.is_file():
        fallback = Path(__file__).resolve().parents[1] / "content" / "editorial_vi.json"
        if fallback.is_file():
            p = fallback
        else:
            raise FileNotFoundError(f"Missing canonical Vietnamese editorial catalog: {p}")
    return json.loads(p.read_text(encoding="utf-8"))


def fmt_date_natural_vi(iso_date: str | None) -> str:
    """Formats YYYY-MM-DD as natural Vietnamese d/m/YYYY (e.g., '29/11/2026', '4/1/2021', '14/12/2026')."""
    if not iso_date:
        return "chưa xác minh"
    d = dt.date.fromisoformat(str(iso_date).strip())
    return f"{d.day}/{d.month}/{d.year}"


def fmt_week_natural_vi(mon_iso: str, sun_iso: str | None = None, include_year: bool = True) -> str:
    """Formats a 7-day ISO week in natural Vietnamese (e.g., '7–13/12/2026', '30/11–6/12/2026', '14/9 đến 13/12/2026')."""
    d0 = dt.date.fromisoformat(str(mon_iso).strip())
    d1 = dt.date.fromisoformat(str(sun_iso).strip()) if sun_iso else (d0 + dt.timedelta(days=6))
    yr_s = f"/{d1.year}" if include_year else ""
    if d0.year == d1.year and d0.month == d1.month:
        return f"{d0.day}–{d1.day}/{d1.month}{yr_s}"
    if d0.year == d1.year:
        return f"{d0.day}/{d0.month}–{d1.day}/{d1.month}{yr_s}"
    return f"{d0.day}/{d0.month}/{d0.year}–{d1.day}/{d1.month}/{d1.year}"


def fmt_span_from_to_vi(start_iso: str, end_iso: str, include_from_word: bool = False) -> str:
    """Formats a multi-week span such as '14/9 đến 13/12/2026' or 'từ 14/9 đến 13/12/2026'."""
    d0 = dt.date.fromisoformat(str(start_iso).strip())
    d1 = dt.date.fromisoformat(str(end_iso).strip())
    prefix = "từ " if include_from_word else ""
    if d0.year == d1.year:
        return f"{prefix}{d0.day}/{d0.month} đến {d1.day}/{d1.month}/{d1.year}"
    return f"{prefix}{d0.day}/{d0.month}/{d0.year} đến {d1.day}/{d1.month}/{d1.year}"


def compare_score_to_baseline_100_vi(score_2dec: float | None) -> tuple[str, str]:
    """
    Compares a display-rounded (2-decimal) 13-week average score against 100.00 using the exact
    display precision, returning `(comparison_word, full_explanation_vi)`.
    """
    if score_2dec is None:
        return (
            "chưa đủ dữ liệu",
            "Chưa đủ 13 tuần dữ liệu liên tiếp để tính mức trung bình 13 tuần.",
        )
    rounded = round(float(score_2dec), 2)
    if rounded < 100.00:
        return (
            "thấp hơn",
            "Trong 13 tuần này, tỷ lệ bài đề cập đến những điểm chưa rõ thấp hơn mức trung bình của giai đoạn gốc. Nhóm tác giả quy mức trung bình đó về 100 điểm.",
        )
    if rounded > 100.00:
        return (
            "cao hơn",
            "Trong 13 tuần này, tỷ lệ bài đề cập đến những điểm chưa rõ cao hơn mức trung bình của giai đoạn gốc. Nhóm tác giả quy mức trung bình đó về 100 điểm.",
        )
    return (
        "bằng mức gốc",
        "Trong 13 tuần này, tỷ lệ bài đề cập đến những điểm chưa rõ bằng mức gốc. Nhóm tác giả quy mức trung bình của giai đoạn gốc về 100 điểm.",
    )


def enrich_ledger_records_vi(records: list[dict[str, Any]], editorial_doc: dict[str, Any]) -> list[dict[str, Any]]:
    """Attaches Vietnamese question_vi, topic_vi, actor_vi, pillar_vi, status_vi, and clause notes without mutating CSV columns."""
    q_map = editorial_doc.get("questions_19", {})
    pil_map = editorial_doc.get("pillars_vi", {})
    st_map = editorial_doc.get("status_vi", {})
    out: list[dict[str, Any]] = []
    for r in records:
        qid = str(r.get("question_id", "")).strip()
        q_vi = q_map.get(qid, {})
        pil = str(r.get("pillar", "")).strip()
        st = str(r.get("adjudicated_status", "")).strip()
        item = dict(r)
        item["topic_vi"] = q_vi.get("topic_vi") or qid
        item["question_vi"] = q_vi.get("question_vi") or str(r.get("sub_question", ""))
        item["actor_vi"] = q_vi.get("actor_vi") or str(r.get("affected_actor", ""))
        item["pillar_vi"] = pil_map.get(pil, pil)
        item["status_vi"] = st_map.get(st, st)
        item["open_source_vi"] = q_vi.get("open_source_vi") or str(r.get("open_source", ""))
        item["partial_doc_clause_vi"] = q_vi.get("partial_doc_clause_vi") or str(r.get("partial_doc_clause", ""))
        item["resolved_doc_clause_vi"] = q_vi.get("resolved_doc_clause_vi") or str(r.get("resolved_doc_clause", ""))
        item["scope_note_vi"] = q_vi.get("scope_note_vi") or str(r.get("scope_note", ""))
        item["short_example_vi"] = q_vi.get("short_example_vi") or ""
        out.append(item)
    return out


def select_open_question_example(
    open_question_ids: list[str],
    editorial_doc: dict[str, Any],
    preferred_qid: str = "Q03",
) -> dict[str, str] | None:
    """
    Selects the illustrative open question for the weekly bulletin and homepage aside:
      - Prefers `Q03` if `Q03` is currently OPEN;
      - Otherwise picks the first open question from `open_question_ids`;
      - Returns `None` when `open_question_ids` is empty (all questions closed).
    """
    if not open_question_ids:
        return None
    q_map = editorial_doc.get("questions_19", {})
    chosen_id = preferred_qid if preferred_qid in open_question_ids else open_question_ids[0]
    q_entry = q_map.get(chosen_id, {})
    q_vi = q_entry.get("question_vi") or chosen_id
    short_ex = q_entry.get("short_example_vi") or f"Chẳng hạn, ở câu hỏi {chosen_id}: {q_vi}"
    return {
        "question_id": chosen_id,
        "topic_vi": q_entry.get("topic_vi") or chosen_id,
        "question_vi": q_vi,
        "actor_vi": q_entry.get("actor_vi") or "",
        "short_example_vi": short_ex,
    }
