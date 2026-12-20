"""
Shared statistical and statutory-ledger helpers for VN-DARU portal bundle and automated weekly summary.
-------------------------------------------------------------------------------------------------------
Design guarantees:
  1. Single mathematical source of truth across static HTML, JSON/JS bundles, Markdown, PDF, and OG cards.
  2. All intermediate quantities are computed in unrounded IEEE-754 double precision; rounding is applied
     strictly at display / serialization boundaries.
  3. Explicitly separates two 13-week quantities:
       - `ma13_daru`: unweighted arithmetic mean of the 13 weekly normalized VN-DARU scores (sum / 13).
       - `pooled13_daru`: 13-week pooled physical story rate index,
         `1_000_000 * sum(n_daru_13w) / sum(denom_13w) / mu_rate_daru_per10k`,
         paired with its exact 13-week pooled Jeffreys 95% posterior interval `[ci13_lo, ci13_hi]`.
  4. Bayesian convention: under the improper Jeffreys prior `pi(lambda) propto lambda^(-1/2)` (`Gamma(0.5, 0)`)
     and Poisson count likelihood `Y ~ Poisson(lambda)`, the exact posterior is `Gamma(Y + 0.5, scale=1)`.
     For `Y = 0`, the lower bound uses the zero-clipped convention `lo = 0.0` (rather than the two-sided
     2.5th quantile of `Gamma(0.5, 1)`), matching the published v2.3.5 dataset columns.
  5. Strict per-row `(score, denominator)` pairing and validation:
       - Frozen v2.3.5 rows (`VN_DARU` present): `(VN_DARU, tot_10papers_stab)`.
       - Provisional live extension rows (`VN_DARU` missing/empty): `(VN_DARU_Realtime_OneSided, tot_10papers_onesided)`.
       - Genuine `0` (`0.0`) is preserved as a valid observation; missing values or non-positive denominators
         raise `ValueError` rather than being silently skipped via `nanmean`.
"""

from __future__ import annotations

import csv
import datetime as dt
import hashlib
import json
import math
import io
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy.stats import gamma as sp_gamma

ALLOWED_LEDGER_STATUSES: tuple[str, ...] = ("OPEN", "RESOLVED", "PENDING_CONFIRMATION")


def fmt_num_vi(val: float | int | None, digits: int = 2) -> str:
    if val is None or not math.isfinite(float(val)):
        return "—"
    s = f"{float(val):,.{digits}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def fmt_num_en(val: float | int | None, digits: int = 2) -> str:
    if val is None or not math.isfinite(float(val)):
        return "—"
    return f"{float(val):,.{digits}f}"


def fmt_int_vi(val: int | float) -> str:
    return f"{int(round(float(val))):,d}".replace(",", ".")


def fmt_int_en(val: int | float) -> str:
    return f"{int(round(float(val))):,d}"


def fmt_date_vi(iso_date: str | None) -> str:
    if not iso_date:
        return "chưa xác minh"
    d = dt.date.fromisoformat(str(iso_date).strip())
    return d.strftime("%d/%m/%Y")


def fmt_week_range_vi(mon_iso: str, sun_iso: str | None = None, include_year: bool = True) -> str:
    d0 = dt.date.fromisoformat(str(mon_iso).strip())
    d1 = dt.date.fromisoformat(str(sun_iso).strip()) if sun_iso else (d0 + dt.timedelta(days=6))
    yr_s = f"/{d1.year}" if include_year else ""
    if d0.year == d1.year and d0.month == d1.month:
        return f"{d0.strftime('%d')}–{d1.strftime('%d/%m')}{yr_s}"
    if d0.year == d1.year:
        return f"{d0.strftime('%d/%m')}–{d1.strftime('%d/%m')}{yr_s}"
    return f"{d0.strftime('%d/%m/%Y')}–{d1.strftime('%d/%m/%Y')}"


def _require_finite(x: Any, label: str) -> float:
    if x is None or (isinstance(x, str) and not x.strip()):
        raise ValueError(f"Missing value for {label}")
    v = float(x)
    if not math.isfinite(v):
        raise ValueError(f"Non-finite value for {label}: {x!r}")
    return v


def _require_nonneg_int(x: Any, label: str) -> int:
    v = _require_finite(x, label)
    if v < 0 or not float(v).is_integer():
        raise ValueError(f"Invalid non-negative integer count for {label}: {x!r}")
    return int(v)


def _is_missing_cell(x: Any) -> bool:
    if x is None:
        return True
    if isinstance(x, str):
        return x.strip() == ""
    try:
        return bool(pd.isna(x))
    except Exception:
        return False


def jeffreys_bounds_scaled_raw(y_cnt: float | int, denom: float, mu_per10k: float) -> tuple[float, float]:
    """
    Unrounded 95% Bayesian posterior interval under the Jeffreys prior `Gamma(0.5, 0)`,
    yielding a `Gamma(Y + 0.5, scale=1)` posterior for the Poisson count parameter,
    scaled to index units (`Mean = 100`, i.e. `1e6 / (denom * mu_per10k)`).
    For `Y = 0`, uses the zero-clipped lower bound convention `lo = 0.0`.
    """
    y = _require_finite(y_cnt, "y_cnt")
    if y < 0:
        raise ValueError(f"Count y_cnt cannot be negative: {y_cnt!r}")
    dm = _require_finite(denom, "denom")
    mu = _require_finite(mu_per10k, "mu_per10k")
    if dm <= 0.0:
        raise ValueError(f"Denominator must be strictly positive, got {denom!r}")
    if mu <= 0.0:
        raise ValueError(f"Scaling constant mu_per10k must be strictly positive, got {mu_per10k!r}")

    lo_c = 0.0 if y == 0.0 else float(sp_gamma.ppf(0.025, y + 0.5, scale=1.0))
    hi_c = float(sp_gamma.ppf(0.975, y + 0.5, scale=1.0))
    mult = 1_000_000.0 / (dm * mu)
    return lo_c * mult, hi_c * mult


def jeffreys_bounds_scaled(y_cnt: float | int, denom: float, mu_per10k: float, ndigits: int = 2) -> tuple[float, float]:
    """Display-rounded 95% Jeffreys posterior interval."""
    lo, hi = jeffreys_bounds_scaled_raw(y_cnt, denom, mu_per10k)
    return round(lo, ndigits), round(hi, ndigits)


def extract_validated_weekly_table(
    wk: pd.DataFrame,
    mu_per10k: float | None = None,
    n_frozen: int = 308,
    check_monday_continuity: bool = True,
) -> pd.DataFrame:
    """
    Validates weekly rows and extracts exact per-week `(active_daru, active_denom, dara, n_daru, n_dara, is_provisional)`
    without dropping missing values via `nanmean`.
    """
    if wk is None or len(wk) == 0:
        raise ValueError("Weekly DataFrame is empty")
    if "week" not in wk.columns:
        raise ValueError("Weekly DataFrame missing required 'week' column")

    mu_val = None if mu_per10k is None else _require_finite(mu_per10k, "mu_per10k")
    if mu_val is not None and mu_val <= 0.0:
        raise ValueError(f"mu_per10k must be > 0, got {mu_per10k!r}")

    seen_weeks: set[str] = set()
    prev_dt: dt.date | None = None
    rows_out: list[dict[str, Any]] = []

    for idx, (_, row) in enumerate(wk.iterrows()):
        w_raw = row.get("week")
        if _is_missing_cell(w_raw):
            raise ValueError(f"Row {idx}: missing 'week' date")
        w_str = str(w_raw).strip()
        try:
            w_dt = dt.date.fromisoformat(w_str)
        except ValueError as exc:
            raise ValueError(f"Row {idx}: invalid ISO date {w_str!r}") from exc
        if w_dt.weekday() != 0:
            raise ValueError(f"Row {idx} ({w_str}): week start must be an ISO Monday")
        if w_str in seen_weeks:
            raise ValueError(f"Duplicate week record detected: {w_str}")
        seen_weeks.add(w_str)
        if check_monday_continuity and prev_dt is not None:
            if w_dt != prev_dt + dt.timedelta(days=7):
                raise ValueError(f"Non-consecutive ISO week gap or disorder: {prev_dt.isoformat()} -> {w_str}")
        prev_dt = w_dt

        has_centered_score = not _is_missing_cell(row.get("VN_DARU"))
        has_centered_denom = not _is_missing_cell(row.get("tot_10papers_stab"))

        if idx >= n_frozen:
            for forbidden_col in ("VN_DARU", "VN_DARU_raw_pooled", "VN_DARU_ME_experimental"):
                if forbidden_col in wk.columns and not _is_missing_cell(row.get(forbidden_col)):
                    raise ValueError(f"Live extension row {w_str} illegally populates frozen column {forbidden_col}")
            prov_flag = _require_nonneg_int(row.get("is_provisional"), f"{w_str}.is_provisional")
            if prov_flag != 1:
                raise ValueError(f"Live extension row {w_str} must carry is_provisional=1, got {prov_flag}")

        if has_centered_score or (idx < n_frozen and "VN_DARU_Realtime_OneSided" not in wk.columns):
            if not has_centered_score or not has_centered_denom:
                raise ValueError(f"Frozen row {w_str}: both VN_DARU and tot_10papers_stab are required")
            score = _require_finite(row.get("VN_DARU"), f"{w_str}.VN_DARU")
            denom = _require_finite(row.get("tot_10papers_stab"), f"{w_str}.tot_10papers_stab")
            is_realtime = False
        else:
            if has_centered_denom:
                raise ValueError(f"Live row {w_str}: mixed centered denominator with missing centered VN_DARU")
            if _is_missing_cell(row.get("VN_DARU_Realtime_OneSided")) or _is_missing_cell(row.get("tot_10papers_onesided")):
                raise ValueError(f"Live row {w_str}: missing VN_DARU_Realtime_OneSided or tot_10papers_onesided")
            score = _require_finite(row.get("VN_DARU_Realtime_OneSided"), f"{w_str}.VN_DARU_Realtime_OneSided")
            denom = _require_finite(row.get("tot_10papers_onesided"), f"{w_str}.tot_10papers_onesided")
            is_realtime = True

        if score < 0.0:
            raise ValueError(f"Row {w_str}: negative VN-DARU score {score}")
        if denom <= 0.0:
            raise ValueError(f"Row {w_str}: non-positive denominator {denom}")

        n_daru = _require_nonneg_int(row.get("n_daru_stories"), f"{w_str}.n_daru_stories")
        n_dara = _require_nonneg_int(row.get("n_dara_stories"), f"{w_str}.n_dara_stories")
        if n_daru > n_dara:
            raise ValueError(f"Row {w_str}: hierarchy violation n_daru_stories ({n_daru}) > n_dara_stories ({n_dara})")

        dara_score = _require_finite(row.get("VN_DARA"), f"{w_str}.VN_DARA")
        if dara_score < 0.0:
            raise ValueError(f"Row {w_str}: negative VN_DARA score {dara_score}")

        if mu_val is not None:
            implied = 1_000_000.0 * n_daru / denom / mu_val
            if abs(score - implied) >= 0.01:
                raise ValueError(
                    f"Row {w_str}: score/denominator mismatch (stored={score:.4f}, implied={implied:.4f})"
                )

        prov_int = _require_nonneg_int(row.get("is_provisional", 1 if is_realtime else 0), f"{w_str}.is_provisional")
        rows_out.append(
            {
                "week": w_str,
                "active_daru": score,
                "active_denom": denom,
                "vn_dara": dara_score,
                "n_daru_stories": n_daru,
                "n_dara_stories": n_dara,
                "is_provisional": prov_int,
                "is_realtime_onesided": is_realtime,
            }
        )

    return pd.DataFrame(rows_out)


def active_series_vec(wk: pd.DataFrame) -> np.ndarray:
    """Returns validated active VN-DARU vector (raises ValueError on any missing row)."""
    vtab = extract_validated_weekly_table(wk, mu_per10k=None, check_monday_continuity=False)
    return vtab["active_daru"].to_numpy(dtype=float)


def compute_window_summary_raw(
    vtab_slice: pd.DataFrame,
    mu_per10k: float,
    expected_weeks: int | None = None,
) -> dict[str, Any]:
    """Computes unrounded weekly-average and pooled-rate statistics on a validated slice."""
    n_wks = len(vtab_slice)
    if expected_weeks is not None and n_wks != expected_weeks:
        raise ValueError(f"Window requires exactly {expected_weeks} complete weeks, got {n_wks}")
    if n_wks == 0:
        raise ValueError("Cannot summarize empty weekly slice")

    mu = _require_finite(mu_per10k, "mu_per10k")
    if mu <= 0.0:
        raise ValueError("mu_per10k must be strictly positive")

    scores = vtab_slice["active_daru"].to_numpy(dtype=float)
    dara_scores = vtab_slice["vn_dara"].to_numpy(dtype=float)
    denoms = vtab_slice["active_denom"].to_numpy(dtype=float)
    if not (np.all(np.isfinite(scores)) and np.all(np.isfinite(dara_scores)) and np.all(np.isfinite(denoms))):
        raise ValueError("Non-finite score or denominator inside window")
    if np.any(denoms <= 0.0):
        raise ValueError("Non-positive denominator inside window")

    n_daru_sum = int(vtab_slice["n_daru_stories"].sum())
    n_dara_sum = int(vtab_slice["n_dara_stories"].sum())
    denom_sum = float(np.sum(denoms))

    weekly_mean_daru = float(np.sum(scores) / n_wks)
    weekly_mean_dara = float(np.sum(dara_scores) / n_wks)
    pooled_rate_daru = float(1_000_000.0 * n_daru_sum / denom_sum / mu)
    ci_lo_raw, ci_hi_raw = jeffreys_bounds_scaled_raw(n_daru_sum, denom_sum, mu)

    w_start = str(vtab_slice["week"].iloc[0])
    w_end_mon = str(vtab_slice["week"].iloc[-1])
    w_end_sun = (dt.date.fromisoformat(w_end_mon) + dt.timedelta(days=6)).isoformat()
    n_prov = int((vtab_slice["is_provisional"] == 1).sum())

    return {
        "n_weeks": n_wks,
        "week_start": w_start,
        "week_end_monday": w_end_mon,
        "week_end_sunday": w_end_sun,
        "weekly_mean_daru_raw": weekly_mean_daru,
        "weekly_mean_dara_raw": weekly_mean_dara,
        "pooled_rate_daru_raw": pooled_rate_daru,
        "ci95_lo_raw": ci_lo_raw,
        "ci95_hi_raw": ci_hi_raw,
        "n_daru": n_daru_sum,
        "n_dara": n_dara_sum,
        "denom_sum_raw": denom_sum,
        "n_provisional_weeks": n_prov,
    }


def compute_13w_summary(wk: pd.DataFrame, mu_per10k: float, n_frozen: int = 308) -> dict[str, Any]:
    """
    Computes trailing 13-week weekly average (`ma13_daru`), 13-week pooled rate index (`pooled13_daru`),
    article counts, and 13-week pooled Jeffreys 95% posterior interval (`ci13_lo`, `ci13_hi`).
    Raises `ValueError` if fewer than 13 valid consecutive weeks exist or any value/denominator is invalid.
    """
    vtab = extract_validated_weekly_table(wk, mu_per10k=mu_per10k, n_frozen=n_frozen)
    if len(vtab) < 13:
        raise ValueError(f"At least 13 complete weeks are required for 13-week summary, got {len(vtab)}")
    raw13 = compute_window_summary_raw(vtab.iloc[-13:], mu_per10k, expected_weeks=13)
    return {
        "ma13_daru": round(raw13["weekly_mean_daru_raw"], 2),
        "ma13_dara": round(raw13["weekly_mean_dara_raw"], 2),
        "pooled13_daru": round(raw13["pooled_rate_daru_raw"], 2),
        "n_daru_13w": raw13["n_daru"],
        "n_dara_13w": raw13["n_dara"],
        "denom_13w_sum": round(raw13["denom_sum_raw"], 1),
        "ci13_lo": round(raw13["ci95_lo_raw"], 2),
        "ci13_hi": round(raw13["ci95_hi_raw"], 2),
        "n_provisional_13w": raw13["n_provisional_weeks"],
        "week_13w_start": raw13["week_start"],
        "week_13w_end_sunday": raw13["week_end_sunday"],
        # Raw unrounded values for downstream arithmetic
        "ma13_daru_raw": raw13["weekly_mean_daru_raw"],
        "ma13_dara_raw": raw13["weekly_mean_dara_raw"],
        "pooled13_daru_raw": raw13["pooled_rate_daru_raw"],
        "ci13_lo_raw": raw13["ci95_lo_raw"],
        "ci13_hi_raw": raw13["ci95_hi_raw"],
        "denom_13w_sum_raw": raw13["denom_sum_raw"],
    }


def compare_value_to_interval(val: float | None, lo: float | None, hi: float | None) -> str:
    """
    Pure arithmetic position of `val` relative to closed interval `[lo, hi]`.
    Boundary equality (`val == lo` or `val == hi`) returns `'inside'`.
    Missing or non-finite inputs return `'unknown'`.
    Never infer trend, statistical significance, causality, or legal safety from this comparison.
    """
    if val is None or lo is None or hi is None:
        return "unknown"
    try:
        v, l_b, h_b = float(val), float(lo), float(hi)
    except (TypeError, ValueError):
        return "unknown"
    if not (math.isfinite(v) and math.isfinite(l_b) and math.isfinite(h_b)) or l_b > h_b:
        return "unknown"
    if v < l_b:
        return "below"
    if v > h_b:
        return "above"
    return "inside"


def compute_adjacent_4w_comparison(wk: pd.DataFrame, mu_per10k: float, n_frozen: int = 308) -> dict[str, Any]:
    """
    Compares the most recent 4 complete weeks (`t-3..t`) against the immediately preceding
    non-overlapping 4 complete weeks (`t-7..t-4`). Reports point differences only (never percentage change).
    """
    vtab = extract_validated_weekly_table(wk, mu_per10k=mu_per10k, n_frozen=n_frozen)
    if len(vtab) < 4:
        raise ValueError(f"At least 4 complete weeks are required for 4-week summary, got {len(vtab)}")

    rec = compute_window_summary_raw(vtab.iloc[-4:], mu_per10k, expected_weeks=4)
    recent_obj = {
        "week_start": rec["week_start"],
        "week_end_sunday": rec["week_end_sunday"],
        "mean_daru": round(rec["weekly_mean_daru_raw"], 2),
        "mean_daru_raw": rec["weekly_mean_daru_raw"],
        "mean_dara": round(rec["weekly_mean_dara_raw"], 2),
        "pooled_daru": round(rec["pooled_rate_daru_raw"], 2),
        "n_daru": rec["n_daru"],
        "n_dara": rec["n_dara"],
        "n_provisional_weeks": rec["n_provisional_weeks"],
    }

    if len(vtab) < 8:
        return {
            "recent_4w": recent_obj,
            "prior_4w": None,
            "diff_mean_points": None,
            "diff_mean_points_raw": None,
        }

    prv = compute_window_summary_raw(vtab.iloc[-8:-4], mu_per10k, expected_weeks=4)
    prior_obj = {
        "week_start": prv["week_start"],
        "week_end_sunday": prv["week_end_sunday"],
        "mean_daru": round(prv["weekly_mean_daru_raw"], 2),
        "mean_daru_raw": prv["weekly_mean_daru_raw"],
        "mean_dara": round(prv["weekly_mean_dara_raw"], 2),
        "pooled_daru": round(prv["pooled_rate_daru_raw"], 2),
        "n_daru": prv["n_daru"],
        "n_dara": prv["n_dara"],
        "n_provisional_weeks": prv["n_provisional_weeks"],
    }
    diff_raw = rec["weekly_mean_daru_raw"] - prv["weekly_mean_daru_raw"]
    return {
        "recent_4w": recent_obj,
        "prior_4w": prior_obj,
        "diff_mean_points": round(diff_raw, 2),
        "diff_mean_points_raw": diff_raw,
    }


def read_and_validate_ledger(
    csv_path: str | Path,
    allowed_statuses: tuple[str, ...] = ALLOWED_LEDGER_STATUSES,
) -> dict[str, Any]:
    """
    Reads `tab_licensing_open_questions_ledger.csv`, validates non-empty unique `question_id`
    and valid `adjudicated_status`, and counts `OPEN` and `RESOLVED` independently.
    """
    p = Path(csv_path)
    if not p.is_file():
        raise FileNotFoundError(f"Statutory ledger CSV not found: {p}")

    return _validate_ledger_text(p.read_text(encoding="utf-8-sig"), p, allowed_statuses)


def _validate_ledger_text(text: str, p: str | Path, allowed_statuses: tuple[str, ...] = ALLOWED_LEDGER_STATUSES) -> dict[str, Any]:
    with io.StringIO(text, newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames or "question_id" not in reader.fieldnames or "adjudicated_status" not in reader.fieldnames:
            raise ValueError(f"Invalid ledger CSV schema in {p}: missing 'question_id' or 'adjudicated_status'")
        records = list(reader)

    if not records:
        raise ValueError(f"Statutory ledger CSV is empty: {p}")

    seen_ids: set[str] = set()
    open_ids: list[str] = []
    resolved_ids: list[str] = []
    other_status_counts: dict[str, int] = {}

    for idx, r in enumerate(records, start=1):
        qid = str(r.get("question_id") or "").strip()
        if not qid:
            raise ValueError(f"Ledger row {idx}: empty question_id")
        if qid in seen_ids:
            raise ValueError(f"Ledger row {idx}: duplicate question_id {qid!r}")
        seen_ids.add(qid)

        st = str(r.get("adjudicated_status") or "").strip()
        if not st or st not in allowed_statuses:
            raise ValueError(
                f"Ledger row {idx} ({qid}): unrecognized adjudicated_status {st!r} (allowed: {allowed_statuses})"
            )
        if st == "OPEN":
            open_ids.append(qid)
        elif st == "RESOLVED":
            resolved_ids.append(qid)
        else:
            other_status_counts[st] = other_status_counts.get(st, 0) + 1

    return {
        "records": records,
        "total_questions": len(records),
        "open_questions": len(open_ids),
        "resolved_questions": len(resolved_ids),
        "other_questions": sum(other_status_counts.values()),
        "other_status_breakdown": other_status_counts,
        "open_question_ids": open_ids,
        "resolved_question_ids": resolved_ids,
    }


def resolve_effective_ledger(
    repo_root: str | Path, legal_rev: dict[str, Any], week_start: str, week_end: str
) -> tuple[dict[str, Any], dict[str, Any], bytes]:
    """
    Approved snapshot plus instruments the review has not considered (`instrument_watch.json`).
    Returns `(ledger_info, watch_summary, csv_bytes)`; without a watch file the snapshot is returned unchanged.
    """
    from content_guards import active_instruments, effective_ledger_csv, load_legal_watch, watch_summary

    watch = load_legal_watch(repo_root)
    instruments = active_instruments(watch, legal_rev, week_start, week_end)
    raw = effective_ledger_csv(legal_rev["csv_path"], instruments)
    info = _validate_ledger_text(raw.decode("utf-8-sig"), legal_rev["csv_path"])
    return info, watch_summary(watch, instruments, info["records"]), raw


def resolve_approved_legal_review(
    repo_root: str | Path,
    as_of_date: str | None = None,
) -> dict[str, Any]:
    """
    Selects the latest approved legal-ledger review at or before `as_of_date` from
    `content/legal_reviews/review_registry.json`. Never substitutes the machine clock date.
    Returns `verified=False` and `reviewed_date=None` if no approved snapshot applies.
    """
    root = Path(repo_root)
    reg_path = root / "content" / "legal_reviews" / "review_registry.json"
    fallback_csv = root / "docs" / "downloads" / "tab_licensing_open_questions_ledger.csv"

    if not reg_path.is_file():
        return {
            "verified": False,
            "review_id": None,
            "reviewed_date": None,
            "version": None,
            "reviewers": [],
            "sources": [],
            "change_summary_vi": "Chưa có bản đăng ký rà soát pháp lý được xác nhận.",
            "change_summary_en": "No confirmed legal review registry entry available.",
            "csv_path": fallback_csv if fallback_csv.is_file() else None,
        }

    reg = json.loads(reg_path.read_text(encoding="utf-8"))
    reviews = [r for r in reg.get("reviews", []) if r.get("approved") is True and r.get("reviewed_date")]
    if not reviews:
        return {
            "verified": False,
            "review_id": None,
            "reviewed_date": None,
            "version": None,
            "reviewers": [],
            "sources": [],
            "change_summary_vi": "Chưa có đợt rà soát pháp lý nào ở trạng thái đã duyệt.",
            "change_summary_en": "No approved legal review entry found.",
            "csv_path": None,
        }

    # Validate ISO dates
    for r in reviews:
        dt.date.fromisoformat(str(r["reviewed_date"]))
    reviews_sorted = sorted(reviews, key=lambda r: str(r["reviewed_date"]))

    if as_of_date:
        target_dt = dt.date.fromisoformat(str(as_of_date))
        eligible = [r for r in reviews_sorted if dt.date.fromisoformat(str(r["reviewed_date"])) <= target_dt]
        if not eligible:
            return {
                "verified": False,
                "review_id": None,
                "reviewed_date": None,
                "version": None,
                "reviewers": [],
                "sources": [],
                "change_summary_vi": f"Chưa có bản rà soát pháp lý đã xác nhận tại hoặc trước thời điểm {as_of_date}.",
                "change_summary_en": f"No confirmed legal review snapshot on or before {as_of_date}.",
                "csv_path": None,
            }
        chosen = eligible[-1]
    else:
        chosen = reviews_sorted[-1]

    snap_rel = chosen.get("snapshot_csv")
    snap_path = (root / snap_rel) if snap_rel else fallback_csv
    if not snap_path.is_file():
        return {
            "verified": False,
            "review_id": chosen.get("review_id"),
            "reviewed_date": None,
            "version": chosen.get("version"),
            "reviewers": chosen.get("reviewers", []),
            "sources": chosen.get("sources", []),
            "change_summary_vi": "Thiếu tệp CSV bản chụp rà soát pháp lý đã duyệt.",
            "change_summary_en": "Approved legal review snapshot CSV file is missing.",
            "csv_path": None,
        }

    expected_sha = chosen.get("sha256")
    if expected_sha:
        actual_sha = hashlib.sha256(snap_path.read_bytes()).hexdigest()
        if actual_sha != expected_sha:
            raise ValueError(
                f"Approved legal review snapshot SHA-256 mismatch for {snap_path}: expected {expected_sha}, got {actual_sha}"
            )

    return {
        "verified": True,
        "review_id": chosen.get("review_id"),
        "reviewed_date": str(chosen["reviewed_date"]),
        "version": chosen.get("version"),
        "reviewers": chosen.get("reviewers", []),
        "sources": chosen.get("sources", []),
        "change_summary_vi": chosen.get("change_summary_vi", ""),
        "change_summary_en": chosen.get("change_summary_en", ""),
        "csv_path": snap_path,
        "sha256": expected_sha,
        "instruments_considered": chosen.get("instruments_considered", []),
    }
