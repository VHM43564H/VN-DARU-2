# -*- coding: utf-8 -*-
"""
VN-DARU Automated Weekly Data Bulletin Generator (v2.3.5+ Open Data Observatory)
--------------------------------------------------------------------------------
Architecture & Governance Guarantees:
  1. Separates pure statistical computation (`compute_report_statistics`) from deterministic
     bilingual template rendering (`render_automated_narrative`). Zero LLM usage, zero causal
     claims, and zero author signature on automated text.
  2. Separates the 13-week unweighted weekly mean (`ma13_daru`) from the 13-week pooled
     story-rate index (`pooled13_daru`), pairing the 13-week pooled Jeffreys 95% posterior
     interval (`[ci13_lo, ci13_hi]`) strictly with `pooled13_daru`.
  3. Eliminates comparing the 4-week unweighted average against the overlapping 13-week pooled
     posterior interval in automated commentary. Reports adjacent non-overlapping 4-week point
     differences (`recent_4w` vs. `prior_4w`, zero percentage increases) when `n_daru_4w >= 4`.
  4. Reads open legal question IDs (`open_question_ids`), counts, and dynamic Vietnamese open
     question examples (`Q03` when open, fallback to next open ID, hidden when 0 open) from the
     validated statutory ledger snapshot approved as of the report period (`review_registry.json`)
     and `content/editorial_vi.json`.
  5. Preserves historical archived reports (`docs/reports/archive/`) against silent overwrites
     and saves per-period data snapshots (`docs/data/period_snapshots/<week_start>.json`).
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import textwrap
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
import numpy as np
import pandas as pd

from editorial_vi import (
    fmt_date_natural_vi,
    fmt_span_from_to_vi,
    fmt_week_natural_vi,
    load_editorial_vi,
    select_open_question_example,
)
from vndaru_stats import (
    compare_value_to_interval,
    compute_13w_summary,
    compute_adjacent_4w_comparison,
    extract_validated_weekly_table,
    fmt_int_en,
    fmt_int_vi,
    fmt_num_en,
    fmt_num_vi,
    jeffreys_bounds_scaled,
    jeffreys_bounds_scaled_raw,
    read_and_validate_ledger,
    resolve_approved_legal_review,
    resolve_effective_ledger,
)
from weekly_change import (
    build_change_13w_narrative,
    build_previous_question_followup,
    explain_13w,
    load_recorded_question,
    render_monday_reminder_ics,
    save_recorded_question,
    select_next_week_question,
)

OUTLET_META = [
    ("BaoChinhPhu", "Bao Chinh phu", "Báo Chính phủ"),
    ("NhanDan", "Nhan Dan", "Nhân Dân"),
    ("CafeF", "CafeF", "CafeF"),
    ("VnEconomy", "VnEconomy", "VnEconomy"),
    ("TinNhanhCK", "Tin Nhanh Chung Khoan", "Tin Nhanh Chứng Khoán"),
    ("TuoiTre", "Tuoi Tre", "Tuổi Trẻ"),
    ("ThanhNien", "Thanh Nien", "Thanh Niên"),
    ("DanTri", "Dan Tri", "Dân Trí"),
    ("VietNamNet", "VietNamNet", "VietNamNet"),
    ("VTV", "VTV News", "VTV News"),
]
OUTLET_VI_MAP = {c: vi for c, _, vi in OUTLET_META}
OUTLET_EN_MAP = {c: en for c, en, _ in OUTLET_META}

DISCLOSURE_VI = (
    "Bản tin này được tổng hợp tự động từ dữ liệu của kỳ. "
    "Đây không phải nhận định riêng của tác giả."
)
DISCLOSURE_EN = (
    "Automated data bulletin disclosure: The figures and descriptive sentences below are generated deterministically from the dataset "
    "and text classifier, separate from signed author commentary in Monday Notes. Because single-week counts are often zero "
    "(152/308 baseline weeks), readers should rely on 13-week, monthly, or quarterly aggregates."
)
DISCLAIMER_VI = (
    "Các tác giả trình bày quan điểm cá nhân. Nội dung trên trang không đại diện cho Agribank hay Trường Đại học Ngân hàng TP.HCM "
    "và không thay thế tư vấn pháp lý hoặc đầu tư."
)
DISCLAIMER_EN = (
    "Disclaimer: Academic views belong to the dataset authors (Huynh Tan Toi and Tran Thi My Huong) and do not represent Agribank "
    "or the Banking University of Ho Chi Minh City. Nothing herein constitutes investment or legal advice. Data and automated "
    "bulletins are provided as is and may contain classification errors."
)


def format_model_index_membership(is_vn_reg: int, is_daru: int) -> dict[str, str]:
    """
    Deterministically describes which indices the frozen classifier assigned an article to,
    strictly from `pred_2_is_vn_reg` (VN-DARA) and `pred_3_is_vn_strict_u` (VN-DARU).
    Never uses URL keywords, personal names, or place names to alter index membership.
    """
    in_a = int(is_vn_reg) == 1
    in_u = int(is_daru) == 1
    if in_a and in_u:
        st_vi = "Mô hình xếp bài này vào nhóm chính sách (VN-DARA) và nhóm nêu điểm chưa rõ (VN-DARU)."
        st_en = "Model classified this article into the policy group (VN-DARA) and unresolved-points group (VN-DARU)."
    elif in_a and not in_u:
        st_vi = "Mô hình xếp bài này vào nhóm chính sách (VN-DARA). Bài không thuộc nhóm nêu điểm chưa rõ (VN-DARU)."
        st_en = "Model classified this article into the policy group (VN-DARA). Not in the unresolved-points group (VN-DARU)."
    elif (not in_a) and in_u:
        st_vi = "Mô hình không xếp bài này vào nhóm chính sách (VN-DARA), có cờ nêu điểm chưa rõ."
        st_en = "Model did not classify into the policy group (VN-DARA); flagged unresolved points."
    else:
        st_vi = "Mô hình không xếp bài này vào nhóm chính sách trong nước (ngoài VN-DARA và VN-DARU)."
        st_en = "Model did not classify this article into the domestic policy group (outside VN-DARA and VN-DARU)."
    return {
        "index_status_vi": st_vi,
        "index_status_en": st_en,
        "in_dara_vi": "Có" if in_a else "Không",
        "in_daru_vi": "Có" if in_u else "Không",
        "in_dara_en": "Yes" if in_a else "No",
        "in_daru_en": "Yes" if in_u else "No",
    }


def suggest_url_topic_hint(url: str) -> tuple[str, str]:
    """
    Returns `(topic_hint_vi, topic_hint_en)` — cautious topic hint from generic policy terms in URL slug.
    Strictly decoupled from model classification flags; never uses personal names or geographic names
    to assert criminal nature, foreign scope, or index inclusion/exclusion.
    """
    u = str(url or "").lower()
    if any(x in u for x in ("co-kip-khoi-dong", "khoi-dong", "thang-cuoi-nam")):
        return (
            "Gợi ý chủ đề từ đường dẫn: tiến độ chuẩn bị thí điểm thị trường tài sản mã hóa",
            "URL slug topic hint: preparation timeline for pilot crypto-asset market",
        )
    if any(x in u for x in ("thi-diem", "cap-phep", "nghi-quyet-05", "san-giao-dich", "96-qd")):
        return (
            "Gợi ý chủ đề từ đường dẫn: quy định cấp phép và thí điểm dịch vụ tài sản mã hóa",
            "URL slug topic hint: licensing and pilot rules for crypto-asset services",
        )
    if any(x in u for x in ("thue", "ke-toan", "32-2026", "41-2026", "15-2026", "uu-dai-thue")):
        return (
            "Gợi ý chủ đề từ đường dẫn: thuế và hạch toán kế toán đối với tài sản mã hóa",
            "URL slug topic hint: tax and accounting rules for crypto-assets",
        )
    if any(x in u for x in ("rua-tien", "fatf", "travel-rule")):
        return (
            "Gợi ý chủ đề từ đường dẫn: phòng, chống rửa tiền đối với giao dịch tài sản mã hóa",
            "URL slug topic hint: anti-money-laundering controls on crypto transactions",
        )
    if any(x in u for x in ("trung-tam-tai-chinh", "tai-chinh-so")):
        return (
            "Gợi ý chủ đề từ đường dẫn: định hướng trung tâm tài chính số và tài sản mã hóa",
            "URL slug topic hint: digital financial center and crypto-asset policy",
        )
    if any(x in u for x in ("ngan-hang-nha-nuoc", "canh-bao")):
        return (
            "Gợi ý chủ đề từ đường dẫn: thông tin quản lý và cảnh báo về tiền số",
            "URL slug topic hint: regulatory notice and warning on digital currencies",
        )
    if any(x in u for x in ("phap-nhan-thuong-mai", "20-ty-dong", "xu-phat", "284-2026")):
        return (
            "Gợi ý chủ đề từ đường dẫn: mức xử phạt hành chính liên quan đến tài sản mã hóa",
            "URL slug topic hint: administrative sanctions related to crypto-assets",
        )
    if any(x in u for x in ("bo-luat-hinh-su", "bo-sung-toi-danh", "toi-danh")):
        return (
            "Gợi ý chủ đề từ đường dẫn: đề xuất quy định tội danh liên quan đến tài sản mã hóa",
            "URL slug topic hint: Penal Code amendment proposals related to crypto-assets",
        )
    if any(x in u for x in ("dau-tu-tien-ao", "app-gia", "lua-dao", "bat-tam-giam", "chiem-doat")):
        return (
            "Gợi ý chủ đề từ đường dẫn: cảnh báo hoặc vụ việc liên quan đến đầu tư tiền ảo",
            "URL slug topic hint: warning or case involving virtual-currency investment schemes",
        )
    if any(x in u for x in ("lai-suat", "trai-phieu", "quy-huu-tri")):
        return (
            "Gợi ý chủ đề từ đường dẫn: diễn biến thị trường tài chính và tài sản mã hóa",
            "URL slug topic hint: financial market and crypto-asset developments",
        )
    return (
        "Gợi ý chủ đề từ đường dẫn: tin, bài có từ khóa liên quan đến tiền số hoặc tài sản mã hóa",
        "URL slug topic hint: article matching digital-asset or crypto keywords",
    )


def classify_story_theme(url: str, row: pd.Series) -> tuple[str, str, str, str]:
    """
    Backward-compatible helper returning `(index_status_vi, index_status_en, topic_hint_vi, topic_hint_en)`.
    Keeps index membership strictly tied to model columns `pred_2_is_vn_reg` and `pred_3_is_vn_strict_u`.
    """
    idx_info = format_model_index_membership(
        int(row.get("pred_2_is_vn_reg", 0)),
        int(row.get("pred_3_is_vn_strict_u", 0)),
    )
    hint_vi, hint_en = suggest_url_topic_hint(url)
    return (
        idx_info["index_status_vi"],
        idx_info["index_status_en"],
        hint_vi,
        hint_en,
    )


def extract_recent_media_signals(
    dl_dir: str,
    target_week: str,
    recent_weeks: list[str],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    man_p = os.path.join(dl_dir, "VN_DARU_Article_Manifest_Public.csv")
    empty_meta = {
        "total_week_reg_candidates": 0,
        "total_week_dara": 0,
        "total_week_daru": 0,
        "shown_week_signals": 0,
        "is_truncated": False,
    }
    if not os.path.isfile(man_p):
        return [], [], empty_meta
    df_m = pd.read_csv(man_p, low_memory=False)
    in_sm = df_m["in_sitemap_10"].astype(str).str.lower().isin(["true", "1"])
    df_m = df_m[in_sm].copy()
    if "is_unique_paper_story_week" in df_m.columns:
        df_m = df_m[df_m["is_unique_paper_story_week"].astype(float) == 1.0]

    def _rows_to_signals(sub_df: pd.DataFrame, limit: int | None = None) -> list[dict[str, Any]]:
        if sub_df.empty:
            return []
        sub_df = sub_df.copy()
        sub_df["_daru_i"] = sub_df["pred_3_is_vn_strict_u"].astype(int)
        sub_df["_dara_i"] = sub_df["pred_2_is_vn_reg"].astype(int)
        sub_df["rank_score"] = (
            sub_df["pred_3_is_vn_strict_u"].astype(float) * 3.0
            + sub_df["pred_2_is_vn_reg"].astype(float) * 1.8
            + sub_df["pred_1_is_reg"].astype(float) * 0.9
            + sub_df["prob_3_is_vn_strict_u"].astype(float)
        )
        sub_df = sub_df.sort_values(
            ["_daru_i", "_dara_i", "pub_date", "rank_score"],
            ascending=[False, False, False, False],
        )
        if limit is not None:
            sub_df = sub_df.head(limit)
        out = []
        for _, r in sub_df.iterrows():
            is_vn_reg_val = int(r.get("pred_2_is_vn_reg", 0))
            is_daru_val = int(r.get("pred_3_is_vn_strict_u", 0))
            is_crime_val = int(r.get("pred_6_crime_only", 0))
            idx_info = format_model_index_membership(is_vn_reg_val, is_daru_val)
            hint_vi, hint_en = suggest_url_topic_hint(str(r.get("url", "")))
            paper_c = str(r.get("sitemap_paper", ""))
            pub_d = str(r.get("pub_date", ""))
            out_vi = OUTLET_VI_MAP.get(paper_c, paper_c)
            out_en = OUTLET_EN_MAP.get(paper_c, paper_c)
            out.append(
                {
                    "pub_date": pub_d,
                    "week": str(r.get("week", "")),
                    "outlet_code": paper_c,
                    "outlet_vi": out_vi,
                    "outlet_en": out_en,
                    "headline_vi": hint_vi,
                    "theme_en": hint_en,
                    "topic_hint_vi": hint_vi,
                    "topic_hint_en": hint_en,
                    "category_vi": idx_info["index_status_vi"],
                    "category_en": idx_info["index_status_en"],
                    "index_status_vi": idx_info["index_status_vi"],
                    "index_status_en": idx_info["index_status_en"],
                    "display_line_vi": f"{out_vi} · {fmt_date_natural_vi(pub_d)} · {idx_info['index_status_vi']}",
                    "in_dara_vi": idx_info["in_dara_vi"],
                    "in_daru_vi": idx_info["in_daru_vi"],
                    "in_dara_en": idx_info["in_dara_en"],
                    "in_daru_en": idx_info["in_daru_en"],
                    "is_vn_reg": is_vn_reg_val,
                    "is_daru": is_daru_val,
                    "is_crime_only": is_crime_val,
                    "prob_u": round(float(r.get("prob_3_is_vn_strict_u", 0.0)), 2),
                    "url": str(r.get("url", "")),
                }
            )
        return out

    wk_sub = df_m[
        (df_m["week"] == target_week)
        & ((df_m["pred_1_is_reg"].astype(int) == 1) | (df_m["pred_2_is_vn_reg"].astype(int) == 1))
    ]
    total_wk_reg = int(len(wk_sub))
    total_wk_dara = int((wk_sub["pred_2_is_vn_reg"].astype(int) == 1).sum()) if not wk_sub.empty else 0
    total_wk_daru = int((wk_sub["pred_3_is_vn_strict_u"].astype(int) == 1).sum()) if not wk_sub.empty else 0
    # Always preserve 100% of domestic policy (VN-DARA) rows so readers can reconcile every single counted article
    wk_limit = max(20, total_wk_dara)
    wk_signals = _rows_to_signals(wk_sub, limit=wk_limit)
    sig_meta = {
        "total_week_reg_candidates": total_wk_reg,
        "total_week_dara": total_wk_dara,
        "total_week_daru": total_wk_daru,
        "shown_week_signals": len(wk_signals),
        "is_truncated": len(wk_signals) < total_wk_reg,
    }
    rec_sub = df_m[
        (df_m["week"].isin(recent_weeks))
        & ((df_m["pred_1_is_reg"].astype(int) == 1) | (df_m["pred_2_is_vn_reg"].astype(int) == 1))
    ]
    recent_signals = _rows_to_signals(rec_sub, limit=20)
    return wk_signals, recent_signals, sig_meta


def _load_site_base_url(repo_root: str | Path | None) -> str:
    if repo_root:
        cfg_p = Path(repo_root) / "models" / "site_config.json"
        if cfg_p.is_file():
            cfg = json.loads(cfg_p.read_text(encoding="utf-8"))
            origin = str(cfg.get("site_origin", "https://vhm43564h.github.io")).rstrip("/")
            base_path = "/" + str(cfg.get("base_path", "/VN-DARU-2/")).strip("/") + "/"
            return origin + base_path
    return "https://vhm43564h.github.io/VN-DARU-2/"


def render_incomplete_week_notice(
    missing_week_start: str,
    missing_week_end: str | None,
    last_complete_start: str,
    last_complete_end: str | None = None,
) -> dict[str, str]:
    """
    Deterministic notice when a target week's feed/data is incomplete or still under verification.
    Never assigns 0 to a missing week and explicitly points to the latest complete week.
    """
    miss_vi = fmt_week_natural_vi(missing_week_start, missing_week_end, include_year=True)
    last_vi = fmt_week_natural_vi(last_complete_start, last_complete_end, include_year=True)
    m_end = missing_week_end or (dt.date.fromisoformat(missing_week_start) + dt.timedelta(days=6)).isoformat()
    l_end = last_complete_end or (dt.date.fromisoformat(last_complete_start) + dt.timedelta(days=6)).isoformat()
    return {
        "vi": f"Số liệu tuần {miss_vi} đang được kiểm tra. Kỳ gần nhất có đủ dữ liệu là {last_vi}.",
        "en": f"Data for week {missing_week_start} to {m_end} is currently under verification. The most recent complete week is {last_complete_start} to {l_end}.",
    }


def compute_report_statistics(
    repo_root: str,
    target_week_idx: int | None = None,
    generated_at_ict: str | None = None,
    prior_published_snapshots: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """
    Pure statistical aggregation and validation for a completed ISO week (`target_week_idx`,
    defaulting to the final row of `VN_DARU_Weekly_Index.csv`). Computes all quantities from
    unrounded source data and validates cross-table alignment by `week` and outlet code.
    """
    dl_dir = os.path.join(repo_root, "docs", "downloads")
    cfg_path = os.path.join(repo_root, "models", "v22_scaling_constants.json")
    wk_full = pd.read_csv(os.path.join(dl_dir, "VN_DARU_Weekly_Index.csv"))
    p10_full = pd.read_csv(os.path.join(dl_dir, "VN_DARU_10Papers_Panel.csv"))
    with open(cfg_path, "r", encoding="utf-8") as f_cfg:
        sc_cfg = json.load(f_cfg)
    mu_u = float(sc_cfg["mu_rate_daru_per10k"])
    cfg_outlets = list(sc_cfg["outlets_10"].keys()) if isinstance(sc_cfg["outlets_10"], dict) else list(sc_cfg["outlets_10"])
    if len(cfg_outlets) != 10:
        raise ValueError(f"Expected 10 outlets in scaling config, got {len(cfg_outlets)}")

    if len(wk_full) == 0:
        raise ValueError("VN_DARU_Weekly_Index.csv is empty")
    if target_week_idx is None:
        target_week_idx = len(wk_full) - 1
    if target_week_idx < 12 or target_week_idx >= len(wk_full):
        raise ValueError(f"Invalid target_week_idx={target_week_idx} for len(wk)={len(wk_full)}")

    wk = wk_full.iloc[: target_week_idx + 1].copy().reset_index(drop=True)
    if "week" not in p10_full.columns:
        raise ValueError("VN_DARU_10Papers_Panel.csv missing 'week' column")
    if p10_full["week"].duplicated().any():
        raise ValueError("Duplicate 'week' rows in VN_DARU_10Papers_Panel.csv")
    p10_indexed = p10_full.set_index("week", drop=False)
    missing_panel_weeks = [w for w in wk["week"].astype(str) if w not in p10_indexed.index]
    if missing_panel_weeks:
        raise ValueError(f"Weeks missing from VN_DARU_10Papers_Panel.csv: {missing_panel_weeks[:5]}")
    p10 = p10_indexed.loc[wk["week"].astype(str)].reset_index(drop=True)

    vtab = extract_validated_weekly_table(wk, mu_per10k=mu_u, n_frozen=308)
    idx_last = len(wk) - 1
    row_last = wk.iloc[idx_last]
    vrow_last = vtab.iloc[idx_last]
    p10_last = p10.iloc[idx_last]

    wk_start = str(vrow_last["week"])
    wk_end = (dt.date.fromisoformat(wk_start) + dt.timedelta(days=6)).isoformat()
    is_realtime_row = bool(vrow_last["is_realtime_onesided"])
    is_prov_row = int(vrow_last["is_provisional"]) == 1
    mode_tag = "provisional_onesided" if is_realtime_row else "frozen_v235_centered"

    s13 = compute_13w_summary(wk, mu_u, n_frozen=308)
    adj4 = compute_adjacent_4w_comparison(wk, mu_u, n_frozen=308)

    val_u_raw = float(vrow_last["active_daru"])
    denom_used_raw = float(vrow_last["active_denom"])
    val_dara_raw = float(vrow_last["vn_dara"])
    n_daru = int(vrow_last["n_daru_stories"])
    n_dara = int(vrow_last["n_dara_stories"])

    ma4_u_raw = float(adj4["recent_4w"]["mean_daru_raw"])
    ma4_dara_raw = float(vtab["vn_dara"].iloc[-4:].sum() / 4.0)
    n_daru_4w = int(adj4["recent_4w"]["n_daru"])
    n_dara_4w = int(adj4["recent_4w"]["n_dara"])

    if not is_realtime_row and pd.notna(row_last.get("VN_DARU_ci95_lo", np.nan)) and pd.notna(row_last.get("VN_DARU_ci95_hi", np.nan)):
        ci_lo_raw = float(row_last["VN_DARU_ci95_lo"])
        ci_hi_raw = float(row_last["VN_DARU_ci95_hi"])
    else:
        ci_lo_raw, ci_hi_raw = jeffreys_bounds_scaled_raw(n_daru, denom_used_raw, mu_u)

    n_fgn_raw = row_last.get("n_foreign_stories", 0)
    if pd.isna(n_fgn_raw):
        raise ValueError(f"Missing n_foreign_stories on {wk_start}")
    n_fgn = int(round(float(n_fgn_raw)))
    fgn_rate_raw = float(row_last.get("RATE_foreign_reg_per10k", 0.0))
    w13_slice = wk.iloc[-13:]
    if w13_slice["RATE_foreign_reg_per10k"].isna().any():
        raise ValueError("Missing RATE_foreign_reg_per10k in 13-week window")
    fgn_rate_ma13_raw = float(w13_slice["RATE_foreign_reg_per10k"].astype(float).sum() / 13.0)

    sub_cols = ("SUB_licensing_Exo", "SUB_aml_fatf", "SUB_tax_accounting", "SUB_property_payment")
    for sc in sub_cols:
        if w13_slice[sc].isna().any():
            raise ValueError(f"Missing {sc} in 13-week window")
    sub_lic_exo_raw = float(row_last["SUB_licensing_Exo"])
    sub_aml_raw = float(row_last["SUB_aml_fatf"])
    sub_tax_raw = float(row_last["SUB_tax_accounting"])
    sub_prop_raw = float(row_last["SUB_property_payment"])

    ma13_lic_raw = float(w13_slice["SUB_licensing_Exo"].astype(float).sum() / 13.0)
    ma13_aml_raw = float(w13_slice["SUB_aml_fatf"].astype(float).sum() / 13.0)
    ma13_tax_raw = float(w13_slice["SUB_tax_accounting"].astype(float).sum() / 13.0)
    ma13_prop_raw = float(w13_slice["SUB_property_payment"].astype(float).sum() / 13.0)

    outlets_breakdown = []
    active_daru_vi, active_daru_en = [], []
    sum_p10_dara, sum_p10_daru = 0, 0
    for code, name_en, name_vi in OUTLET_META:
        tot_r = int(round(float(p10_last[f"tot_raw_{code}"])))
        c_r = int(round(float(p10_last[f"dara_{code}"])))
        c_u = int(round(float(p10_last[f"daru_{code}"])))
        if tot_r < 0 or c_r < 0 or c_u < 0 or c_u > c_r:
            raise ValueError(f"Invalid outlet counts on {wk_start} for {code}: tot={tot_r}, dara={c_r}, daru={c_u}")
        sum_p10_dara += c_r
        sum_p10_daru += c_u
        outlets_breakdown.append(
            {
                "code": code,
                "name_en": name_en,
                "name_vi": name_vi,
                "tot_raw": tot_r,
                "dara": c_r,
                "daru": c_u,
            }
        )
        if c_u > 0:
            active_daru_vi.append(f"{name_vi} ({c_u} bài)")
            active_daru_en.append(f"{name_en} (n = {c_u})")

    if sum_p10_dara != n_dara or sum_p10_daru != n_daru:
        raise ValueError(
            f"Panel vs weekly story sum mismatch on {wk_start}: panel=({sum_p10_dara}, {sum_p10_daru}) vs weekly=({n_dara}, {n_daru})"
        )

    reg_file = Path(repo_root) / "content" / "legal_reviews" / "review_registry.json"
    dl_ledger_path = Path(dl_dir) / "tab_licensing_open_questions_ledger.csv"
    if reg_file.is_file():
        legal_rev = resolve_approved_legal_review(repo_root, as_of_date=wk_end)
        ledger_csv_to_read = legal_rev["csv_path"] if legal_rev["verified"] and legal_rev["csv_path"] else dl_ledger_path
    else:
        legal_rev = {
            "verified": False,
            "review_id": None,
            "reviewed_date": None,
            "version": None,
            "reviewers": [],
            "sources": [],
            "change_summary_vi": "Chưa có danh mục ngày rà soát pháp lý đã xác nhận.",
            "change_summary_en": "No confirmed legal review registry entry available.",
            "csv_path": dl_ledger_path,
        }
        ledger_csv_to_read = dl_ledger_path

    legal_watch: dict[str, Any] = {}
    if legal_rev["verified"] and legal_rev["csv_path"]:
        led_info, legal_watch, _ = resolve_effective_ledger(repo_root, legal_rev, wk_start, wk_end)
    else:
        led_info = read_and_validate_ledger(ledger_csv_to_read)
    if dl_ledger_path.is_file() and Path(ledger_csv_to_read).resolve() != dl_ledger_path.resolve():
        dl_led_info = read_and_validate_ledger(dl_ledger_path)
        if target_week_idx == len(wk_full) - 1 and dl_led_info["open_question_ids"] != led_info["open_question_ids"]:
            raise ValueError(
                "Active public ledger tab_licensing_open_questions_ledger.csv diverges from latest approved review snapshot"
            )

    recent_4_weeks = wk["week"].iloc[-4:].astype(str).tolist()
    wk_signals, recent_signals, wk_signals_meta = extract_recent_media_signals(dl_dir, wk_start, recent_4_weeks)

    tail_n = min(52, len(wk))
    wk_tail = wk.iloc[-tail_n:].copy()
    vtab_tail = vtab.iloc[-tail_n:].copy()
    lo_tail, hi_tail = [], []
    for (_, r_t), (_, vr_t) in zip(wk_tail.iterrows(), vtab_tail.iterrows()):
        if not vr_t["is_realtime_onesided"] and pd.notna(r_t.get("VN_DARU_ci95_lo", np.nan)) and pd.notna(r_t.get("VN_DARU_ci95_hi", np.nan)):
            lo_tail.append(round(float(r_t["VN_DARU_ci95_lo"]), 2))
            hi_tail.append(round(float(r_t["VN_DARU_ci95_hi"]), 2))
        else:
            l_i, h_i = jeffreys_bounds_scaled(int(vr_t["n_daru_stories"]), float(vr_t["active_denom"]), mu_u)
            lo_tail.append(l_i)
            hi_tail.append(h_i)

    vtab_13 = vtab.iloc[-13:].copy()
    bars_13w = []
    for _, vr13 in vtab_13.iterrows():
        w_m = str(vr13["week"])
        w_s = (dt.date.fromisoformat(w_m) + dt.timedelta(days=6)).isoformat()
        bars_13w.append(
            {
                "week_start": w_m,
                "week_end": w_s,
                "n_daru": int(vr13["n_daru_stories"]),
                "n_dara": int(vr13["n_dara_stories"]),
                "vn_daru": round(float(vr13["active_daru"]), 2),
                "vn_dara": round(float(vr13["vn_dara"]), 2),
                "is_provisional": int(vr13["is_provisional"]),
            }
        )

    site_base = _load_site_base_url(repo_root)
    verifier_13w_url = f"{site_base}kiem-chung/#range-verifier"
    ledger_url = f"{site_base}#statutory-ledger"

    arith_pos = compare_value_to_interval(ma4_u_raw, s13["ci13_lo_raw"], s13["ci13_hi_raw"])

    quantitative_claims = [
        {
            "claim_id": "weekly_dara_stories",
            "period": f"{wk_start}/{wk_end}",
            "metric": "n_dara_stories",
            "label_vi": "Bài về chính sách tài sản số trong tuần",
            "label_en": "Domestic digital-asset policy articles in week",
            "value": n_dara,
            "unit": "articles",
            "is_provisional": is_prov_row,
            "verifier_url": verifier_13w_url,
        },
        {
            "claim_id": "weekly_daru_stories",
            "period": f"{wk_start}/{wk_end}",
            "metric": "n_daru_stories",
            "label_vi": "Bài nêu điểm chưa rõ trong quy định trong tuần",
            "label_en": "Articles labeled as mentioning regulatory uncertainty in week",
            "value": n_daru,
            "unit": "articles",
            "is_provisional": is_prov_row,
            "verifier_url": verifier_13w_url,
        },
        {
            "claim_id": "weekly_vn_daru_score",
            "period": f"{wk_start}/{wk_end}",
            "metric": "vn_daru",
            "label_vi": "Điểm VN-DARU của tuần",
            "label_en": "Single-week VN-DARU normalized score",
            "value": round(val_u_raw, 2),
            "unit": "index_points_baseline_100",
            "is_provisional": is_prov_row,
            "verifier_url": verifier_13w_url,
        },
        {
            "claim_id": "trailing_13w_weekly_mean",
            "period": f"{s13['week_13w_start']}/{s13['week_13w_end_sunday']}",
            "metric": "ma13_daru",
            "label_vi": "VN-DARU trung bình 13 tuần",
            "label_en": "13-week average of weekly VN-DARU scores",
            "value": s13["ma13_daru"],
            "unit": "index_points_baseline_100",
            "is_provisional": s13["n_provisional_13w"] > 0,
            "provisional_weeks_in_window": s13["n_provisional_13w"],
            "verifier_url": verifier_13w_url,
        },
        {
            "claim_id": "trailing_13w_pooled_rate",
            "period": f"{s13['week_13w_start']}/{s13['week_13w_end_sunday']}",
            "metric": "pooled13_daru",
            "label_vi": "Điểm gộp 13 tuần (kèm khoảng hậu nghiệm 95%)",
            "label_en": "13-week pooled story-rate index (with 95% Jeffreys posterior interval)",
            "value": s13["pooled13_daru"],
            "interval_95": [s13["ci13_lo"], s13["ci13_hi"]],
            "unit": "index_points_baseline_100",
            "is_provisional": s13["n_provisional_13w"] > 0,
            "provisional_weeks_in_window": s13["n_provisional_13w"],
            "verifier_url": verifier_13w_url,
        },
        {
            "claim_id": "trailing_4w_weekly_mean",
            "period": f"{adj4['recent_4w']['week_start']}/{adj4['recent_4w']['week_end_sunday']}",
            "metric": "ma4_daru",
            "label_vi": "Điểm trung bình 4 tuần gần nhất",
            "label_en": "4-week average of weekly VN-DARU scores",
            "value": round(ma4_u_raw, 2),
            "article_count": n_daru_4w,
            "unit": "index_points_baseline_100",
            "is_provisional": adj4["recent_4w"]["n_provisional_weeks"] > 0,
            "provisional_weeks_in_window": adj4["recent_4w"]["n_provisional_weeks"],
            "verifier_url": verifier_13w_url,
        },
        {
            "claim_id": "open_legal_questions",
            "period": legal_rev["reviewed_date"] or "unverified",
            "metric": "open_questions",
            "label_vi": f"Số câu hỏi pháp lý cần làm rõ trong {led_info['total_questions']} câu theo dõi",
            "label_en": f"Open statutory questions out of {led_info['total_questions']} tracked items",
            "value": led_info["open_questions"],
            "open_question_ids": led_info["open_question_ids"],
            "unit": "questions",
            "is_provisional": not bool(legal_rev["verified"]),
            "verifier_url": ledger_url,
        },
    ]

    if not generated_at_ict:
        generated_at_ict = dt.datetime.now(dt.timezone(dt.timedelta(hours=7))).strftime("%Y-%m-%d %H:%M ICT")
    is_gha = os.environ.get("GITHUB_ACTIONS", "").lower() == "true"
    gha_ev = os.environ.get("GITHUB_EVENT_NAME", "").lower()
    if is_gha and gha_ev == "schedule":
        run_origin = "GitHub Actions scheduled run (Mondays 08:00 ICT)"
    elif is_gha and gha_ev == "workflow_dispatch":
        run_origin = "GitHub Actions manual dispatch"
    elif is_gha:
        run_origin = f"GitHub Actions ({gha_ev or 'ci'} build)"
    else:
        run_origin = "Repository build from current CSV release"

    closing_mon = (dt.date.fromisoformat(wk_end) + dt.timedelta(days=1)).isoformat()
    next_closing_mon = (dt.date.fromisoformat(wk_end) + dt.timedelta(days=8)).isoformat()
    ongoing_wk_start = closing_mon
    ongoing_wk_end = (dt.date.fromisoformat(closing_mon) + dt.timedelta(days=6)).isoformat()

    prev_pub_snap: dict[str, Any] | None = None
    prev_q_rec: dict[str, Any] | None = None
    if len(vtab) >= 14:
        prev_wk_iso = str(vtab["week"].iloc[-2])
        if prior_published_snapshots is not None:
            cand_snap = prior_published_snapshots.get(prev_wk_iso)
        else:
            prev_snap_p = Path(repo_root) / "docs" / "data" / "period_snapshots" / f"{prev_wk_iso}.json"
            cand_snap = json.loads(prev_snap_p.read_text(encoding="utf-8")) if prev_snap_p.is_file() else None
        if isinstance(cand_snap, dict) and cand_snap.get("week_start") == prev_wk_iso and "ma13_daru" in (cand_snap.get("metrics") or {}):
            prev_pub_snap = cand_snap
        prev_q_rec = load_recorded_question(repo_root, prev_wk_iso)

    change_13w = explain_13w(vtab, previous_publication=prev_pub_snap)
    if change_13w.get("available"):
        if abs(float(change_13w["current_mean_raw"]) - float(s13["ma13_daru_raw"])) > 1e-9:
            raise ArithmeticError(
                f"13-week mean mismatch on {wk_start}: explain_13w={change_13w['current_mean_raw']} vs vndaru_stats={s13['ma13_daru_raw']}"
            )
        if round(float(change_13w["current_mean_raw"]), 2) != float(s13["ma13_daru"]):
            raise ArithmeticError(
                f"Rounded 13-week mean mismatch on {wk_start}: {round(float(change_13w['current_mean_raw']), 2)} != {s13['ma13_daru']}"
            )

    is_latest_period = target_week_idx == len(wk_full) - 1
    cur_q_rec = load_recorded_question(repo_root, wk_start)
    if cur_q_rec is None and is_latest_period and change_13w.get("available"):
        cur_q_rec = select_next_week_question(
            change_13w,
            week_start=wk_start,
            week_end=wk_end,
            next_scheduled_monday=next_closing_mon,
            site_base_url=site_base,
            current_ma13_display=s13["ma13_daru"],
            previous_question=prev_q_rec,
        )

    followup_q = build_previous_question_followup(
        change_13w,
        current_week_start=wk_start,
        current_ma13_display=s13["ma13_daru"],
        previous_question=prev_q_rec,
        site_base_url=site_base,
        data_incomplete=False,
    )

    return {
        "dataset_version": "2.3.5",
        "portal_version": "2.5.0-web",
        "site_base_url": site_base,
        "schedule_cron_utc": "0 1 * * 1",
        "schedule_backup_cron_utc": "17 3 * * 1",
        "schedule_note": "Dự kiến cập nhật vào sáng thứ Hai",
        "schedule_note_en": "Expected update: Monday mornings (08:00 ICT / 01:00 UTC)",
        "run_origin": run_origin,
        "generated_at_ict": generated_at_ict,
        "closing_monday_cycle": closing_mon,
        "ongoing_week_start": ongoing_wk_start,
        "ongoing_week_end": ongoing_wk_end,
        "next_scheduled_monday": next_closing_mon,
        "automation_disclosure_vi": DISCLOSURE_VI,
        "automation_disclosure_en": DISCLOSURE_EN,
        "disclaimer_vi": DISCLAIMER_VI,
        "disclaimer_en": DISCLAIMER_EN,
        "n_total_weeks": int(len(wk)),
        "n_baseline_weeks": 308,
        "n_appended_weeks": max(0, int(len(wk)) - 308),
        "n_provisional_total": int((vtab["is_provisional"] == 1).sum()),
        "week_start": wk_start,
        "week_end": wk_end,
        "window_13w_start": s13["week_13w_start"],
        "window_13w_end": s13["week_13w_end_sunday"],
        "denominator_mode": mode_tag,
        "is_provisional_week": is_prov_row,
        "legal_review": {
            "verified": bool(legal_rev["verified"]),
            "review_id": legal_rev.get("review_id"),
            "reviewed_date": legal_rev.get("reviewed_date"),
            "version": legal_rev.get("version"),
            "sources": legal_rev.get("sources", []),
            "change_summary_vi": legal_rev.get("change_summary_vi", ""),
            "change_summary_en": legal_rev.get("change_summary_en", ""),
        },
        "legal_watch": legal_watch,
        "change_13w": change_13w,
        "followup_question": followup_q,
        "next_week_question": cur_q_rec,
        "metrics": {
            "vn_daru": round(val_u_raw, 2),
            "ci95_lo": round(ci_lo_raw, 2),
            "ci95_hi": round(ci_hi_raw, 2),
            "ma4_daru": round(ma4_u_raw, 2),
            "ma13_daru": s13["ma13_daru"],
            "pooled13_daru": s13["pooled13_daru"],
            "ci13_lo": s13["ci13_lo"],
            "ci13_hi": s13["ci13_hi"],
            "denom_13w_sum": s13["denom_13w_sum"],
            "n_daru_4w": n_daru_4w,
            "n_dara_4w": n_dara_4w,
            "n_daru_13w": s13["n_daru_13w"],
            "n_dara_13w": s13["n_dara_13w"],
            "vn_dara": round(val_dara_raw, 2),
            "ma4_dara": round(ma4_dara_raw, 2),
            "ma13_dara": s13["ma13_dara"],
            "n_daru_stories": n_daru,
            "n_dara_stories": n_dara,
            "n_foreign_stories": n_fgn,
            "foreign_rate_per10k": round(fgn_rate_raw, 2),
            "foreign_rate_ma13_per10k": round(fgn_rate_ma13_raw, 2),
            "tot_articles_stab": round(denom_used_raw, 1),
            "sub_licensing_exo": round(sub_lic_exo_raw, 2),
            "sub_aml_fatf": round(sub_aml_raw, 2),
            "sub_tax_accounting": round(sub_tax_raw, 2),
            "sub_property_payment": round(sub_prop_raw, 2),
            "ma13_sub_licensing_exo": round(ma13_lic_raw, 2),
            "ma13_sub_aml_fatf": round(ma13_aml_raw, 2),
            "ma13_sub_tax_accounting": round(ma13_tax_raw, 2),
            "ma13_sub_property_payment": round(ma13_prop_raw, 2),
            "open_questions": led_info["open_questions"],
            "resolved_questions": led_info["resolved_questions"],
            "other_status_questions": led_info["other_questions"],
            "total_questions": led_info["total_questions"],
            "open_question_ids": led_info["open_question_ids"],
        },
        "technical_diagnostics": {
            "adjacent_4w_comparison": {
                "recent_4w": {
                    k: v for k, v in adj4["recent_4w"].items() if not k.endswith("_raw")
                },
                "prior_4w": (
                    {k: v for k, v in adj4["prior_4w"].items() if not k.endswith("_raw")}
                    if adj4["prior_4w"]
                    else None
                ),
                "diff_mean_points": adj4["diff_mean_points"],
                "note": "Point difference between trailing 4 weeks and preceding non-overlapping 4 weeks; percentage changes are never computed when baseline windows can be zero.",
            },
            "arithmetic_ma4_vs_pooled13_ci95_position": arith_pos,
            "arithmetic_position_note": (
                "Pure arithmetic location of unweighted 4-week weekly mean relative to 13-week pooled rate 95% interval "
                "(boundary equality = inside). Overlapping windows and distinct aggregators: excluded from automated prose "
                "and never used for trend, significance, causal, or legal-safety inference."
            ),
        },
        "quantitative_claims": quantitative_claims,
        "active_daru_outlets_vi": active_daru_vi,
        "active_daru_outlets_en": active_daru_en,
        "outlets": outlets_breakdown,
        "bars_13w": bars_13w,
        "week_signals": wk_signals,
        "week_signals_meta": wk_signals_meta,
        "recent_signals": recent_signals,
        "tail52": {
            "weeks": wk_tail["week"].astype(str).tolist(),
            "daru": [round(float(x), 2) for x in vtab_tail["active_daru"]],
            "dara": [round(float(x), 2) for x in vtab_tail["vn_dara"]],
            "ci_lo": lo_tail,
            "ci_hi": hi_tail,
        },
    }


def _fmt_4w_span_natural_vi(start_iso: str, end_iso: str, ref_year: str) -> str:
    d0 = dt.date.fromisoformat(start_iso)
    d1 = dt.date.fromisoformat(end_iso)
    if d0.year == d1.year and str(d1.year) == str(ref_year):
        return f"{d0.day}/{d0.month} đến {d1.day}/{d1.month}"
    if d0.year == d1.year:
        return f"{d0.day}/{d0.month} đến {d1.day}/{d1.month}/{d1.year}"
    return f"{d0.day}/{d0.month}/{d0.year} đến {d1.day}/{d1.month}/{d1.year}"


def render_automated_narrative(
    stats: dict[str, Any],
    editorial_doc: dict[str, Any] | None = None,
) -> dict[str, dict[str, Any]]:
    """
    Pure deterministic text renderer producing natural Vietnamese and English descriptive summaries
    strictly from validated statistics in `stats`. Never infers causal/market sentiment claims or
    attaches author signatures.
    """
    if editorial_doc is None:
        default_root = Path(__file__).resolve().parents[1]
        if (default_root / "content" / "editorial_vi.json").is_file():
            editorial_doc = load_editorial_vi(default_root)
        else:
            editorial_doc = {"questions_19": {}}

    m = stats["metrics"]
    wk_start = stats["week_start"]
    wk_end = stats["week_end"]
    w13_start = stats["window_13w_start"]
    w13_end = stats["window_13w_end"]
    site_base = stats.get("site_base_url") or _load_site_base_url(None)
    period_url = f"{site_base}ban-tin/{wk_start}/"

    wk_range_vi = fmt_week_natural_vi(wk_start, wk_end, include_year=True)
    wk_range_short_vi = fmt_week_natural_vi(wk_start, wk_end, include_year=False)
    w13_span_vi = fmt_span_from_to_vi(w13_start, w13_end, include_from_word=False)
    close_cycle_vi = fmt_date_natural_vi(stats.get("closing_monday_cycle"))

    adj = stats["technical_diagnostics"]["adjacent_4w_comparison"]
    rec4 = adj["recent_4w"]
    prv4 = adj["prior_4w"]
    rec4_span_short = _fmt_4w_span_natural_vi(rec4["week_start"], rec4["week_end_sunday"], wk_end[:4])

    n_daru = int(m["n_daru_stories"])
    n_dara = int(m["n_dara_stories"])
    n_daru_4w = int(m["n_daru_4w"])
    n_daru_13w = int(m["n_daru_13w"])
    n_dara_13w = int(m["n_dara_13w"])
    data_incomplete = bool(stats.get("data_incomplete", False))

    lr = stats["legal_review"]
    open_ids = list(m.get("open_question_ids", []))
    tot_q = int(m["total_questions"])
    res_q = int(m["resolved_questions"])
    op_q = int(m["open_questions"])
    other_q = int(m.get("other_status_questions", 0))
    open_codes_str = ", ".join(open_ids) if open_ids else "không còn mã mở"
    open_codes_en = ", ".join(open_ids) if open_ids else "none"
    rev_date_nat = fmt_date_natural_vi(lr["reviewed_date"]) if (lr.get("verified") and lr.get("reviewed_date")) else "chưa xác minh"

    upd_nat = (stats.get("legal_watch") or {}).get("checked_on_vi", "")
    if upd_nat:
        rev_date_nat = f"{rev_date_nat}, cập nhật ngày {upd_nat}"

    # 1. Primary weekly sentence & short headline (zero repeated date in headline)
    is_true_zero_week = (not data_incomplete) and (n_daru == 0) and (round(float(m["vn_daru"]), 2) == 0.0)
    if data_incomplete:
        miss_start = str(stats.get("missing_week_start") or wk_start)
        miss_end = stats.get("missing_week_end")
        inc_notice = render_incomplete_week_notice(miss_start, miss_end, wk_start, wk_end)
        week_story_vi = inc_notice["vi"]
        wk_daru_sent_en = inc_notice["en"]
        short_headline_vi = "Đang kiểm tra số liệu tuần mới"
        headline_vi = "Đang kiểm tra số liệu tuần mới"
    else:
        if is_true_zero_week and op_q > 0:
            headline_vi = f"Vì sao VN-DARU bằng 0 mà vẫn còn {op_q} câu hỏi pháp lý?"
        else:
            headline_vi = "Báo chí viết gì về chính sách tài sản số tuần này?"
        if n_dara == 0:
            week_story_vi = "Tuần này, mô hình không ghi nhận bài nào về chính sách tài sản số trong nước trên 10 báo được theo dõi."
            wk_daru_sent_en = "No domestic digital-asset policy articles were recorded across the 10 monitored newspapers."
            short_headline_vi = "Chưa ghi nhận bài mới về chính sách tài sản số"
        elif n_dara == 1 and n_daru == 0:
            week_story_vi = "Mô hình ghi nhận một bài về chính sách tài sản số. Bài này không được xếp vào nhóm nêu điểm chưa rõ."
            wk_daru_sent_en = "One domestic policy article was recorded; it was not classified as mentioning regulatory uncertainty."
            short_headline_vi = "1 bài về chính sách, chưa ghi nhận bài nêu điểm chưa rõ"
        elif n_dara > 1 and n_daru == 0:
            week_story_vi = (
                f"Tuần này, 10 báo được theo dõi có {n_dara} bài về chính sách tài sản số. "
                "Mô hình không tìm thấy bài nào trong số đó đề cập đến vướng mắc trong cách hiểu hoặc áp dụng quy định."
            )
            wk_daru_sent_en = "No article was labeled as mentioning regulatory uncertainty."
            short_headline_vi = f"{n_dara} bài về chính sách, 0 bài nêu điểm chưa rõ"
        elif n_dara == 1 and n_daru == 1:
            week_story_vi = "Bài duy nhất về chính sách tài sản số mà mô hình ghi nhận tuần này có nêu điểm chưa rõ trong quy định."
            wk_daru_sent_en = "The single domestic policy article recorded this week was labeled as mentioning regulatory uncertainty."
            short_headline_vi = "1 bài về chính sách có nêu điểm chưa rõ"
        else:
            week_story_vi = f"Trong {n_dara} bài về chính sách tài sản số, mô hình xác định {n_daru} bài có nêu điểm chưa rõ trong quy định."
            wk_daru_sent_en = f"A total of {n_daru} out of {n_dara} policy articles were labeled as mentioning regulatory uncertainty."
            short_headline_vi = f"{n_daru} trong {n_dara} bài về chính sách nêu điểm chưa rõ"

    # 2. Trailing 4-week paragraph
    if n_daru_4w == 0:
        four_week_vi = (
            f"Tính cả 4 tuần từ {rec4_span_short}, mô hình không ghi nhận bài nào nêu điểm chưa rõ. "
            "Với số bài ít như vậy, chưa đủ cơ sở để kết luận xu hướng đã thay đổi."
        )
        w4_brief_en = (
            f"Over the trailing 4 weeks ({rec4['week_start']} to {rec4['week_end_sunday']}), zero articles were labeled in this category "
            f"(4-week weekly-score mean {fmt_num_en(m['ma4_daru'])}). Evidence is insufficient to conclude that the trend has changed."
        )
    elif n_daru_4w == 1:
        four_week_vi = (
            f"Tính cả 4 tuần từ {rec4_span_short}, mô hình chỉ ghi nhận một bài nêu vướng mắc. "
            "Với số bài ít như vậy, chưa đủ cơ sở để kết luận xu hướng đã thay đổi."
        )
        w4_brief_en = (
            f"Over the trailing 4 weeks ({rec4['week_start']} to {rec4['week_end_sunday']}), only 1 article was labeled in this category "
            f"(4-week weekly-score mean {fmt_num_en(m['ma4_daru'])}). Evidence is insufficient to conclude that the trend has changed."
        )
    elif n_daru_4w < 4:
        four_week_vi = (
            f"Tính cả 4 tuần từ {rec4_span_short}, mô hình chỉ ghi nhận {n_daru_4w} bài nêu điểm chưa rõ. "
            "Với số bài ít như vậy, chưa đủ cơ sở để kết luận xu hướng đã thay đổi."
        )
        w4_brief_en = (
            f"Over the trailing 4 weeks ({rec4['week_start']} to {rec4['week_end_sunday']}), only {n_daru_4w} articles were labeled in this category "
            f"(4-week weekly-score mean {fmt_num_en(m['ma4_daru'])}). Evidence is insufficient to conclude that the trend has changed."
        )
    else:
        if prv4 is not None and adj["diff_mean_points"] is not None:
            prv4_span_short = _fmt_4w_span_natural_vi(prv4["week_start"], prv4["week_end_sunday"], wk_end[:4])
            diff_val = float(adj["diff_mean_points"])
            sign_s = "+" if diff_val > 0 else ""
            if abs(diff_val) < 0.005:
                cmp_4w_vi = f"bằng mức trung bình của 4 tuần liền trước ({prv4_span_short})"
            elif diff_val > 0:
                cmp_4w_vi = f"cao hơn {fmt_num_vi(abs(diff_val))} điểm so với 4 tuần liền trước ({prv4_span_short}, {prv4['n_daru']} bài)"
            else:
                cmp_4w_vi = f"thấp hơn {fmt_num_vi(abs(diff_val))} điểm so với 4 tuần liền trước ({prv4_span_short}, {prv4['n_daru']} bài)"
            four_week_vi = (
                f"Tính cả 4 tuần từ {rec4_span_short}, mô hình ghi nhận {n_daru_4w} bài nêu điểm chưa rõ "
                f"(trung bình {fmt_num_vi(m['ma4_daru'])} điểm, {cmp_4w_vi}). "
                "Chênh lệch này phản ánh số lượng bài trên 10 báo, không dùng để suy ra tâm lý thị trường hay hiệu lực văn bản."
            )
            w4_brief_en = (
                f"Over the trailing 4 weeks ({rec4['week_start']} to {rec4['week_end_sunday']}, {rec4['n_provisional_weeks']} provisional week(s)), "
                f"the system recorded {n_daru_4w} labeled uncertainty articles with a 4-week weekly-score mean of {fmt_num_en(m['ma4_daru'])}; "
                f"the preceding 4 weeks ({prv4['week_start']} to {prv4['week_end_sunday']}, {prv4['n_provisional_weeks']} provisional week(s)) "
                f"recorded {prv4['n_daru']} articles with a mean of {fmt_num_en(prv4['mean_daru'])} (point difference {sign_s}{fmt_num_en(diff_val)}; "
                f"purely descriptive arithmetic difference across the 10-newspaper sample without trend inference)."
            )
        else:
            four_week_vi = (
                f"Tính cả 4 tuần từ {rec4_span_short}, mô hình ghi nhận {n_daru_4w} bài nêu điểm chưa rõ "
                f"(trung bình {fmt_num_vi(m['ma4_daru'])} điểm trên mẫu 10 báo)."
            )
            w4_brief_en = (
                f"Over the trailing 4 weeks ({rec4['week_start']} to {rec4['week_end_sunday']}), the system recorded {n_daru_4w} labeled uncertainty articles "
                f"(4-week weekly-score mean {fmt_num_en(m['ma4_daru'])}; descriptive count within the 10-newspaper panel)."
            )

    # 3. Dynamic Legal Contrast & Open Question Example (never repeating headline verbatim in body)
    ex_q = select_open_question_example(open_ids, editorial_doc, preferred_qid="Q03")

    if is_true_zero_week and op_q > 0:
        legal_why_heading = "Tin báo chí trong tuần và rà soát văn bản pháp luật"
        if lr.get("verified") and lr.get("reviewed_date"):
            legal_why_para = (
                f"Điểm tuần bằng 0 cho biết kết quả phân loại tin trong tuần. Để biết vấn đề nào còn cần làm rõ, nhóm tác giả đọc các văn bản pháp luật. "
                f"Lần rà soát ngày {rev_date_nat}{',' if upd_nat else ''} cho thấy {op_q} trong {tot_q} câu hỏi vẫn còn mở."
            )
        else:
            legal_why_para = (
                f"Điểm tuần bằng 0 cho biết kết quả phân loại tin trong tuần. Để biết vấn đề nào còn cần làm rõ, nhóm tác giả đọc các văn bản pháp luật. "
                f"Bảng theo dõi hiện ghi nhận {op_q} trong {tot_q} câu hỏi vẫn còn mở."
            )
    elif (not data_incomplete) and op_q > 0:
        legal_why_heading = f"Số bài trên báo và {op_q} câu hỏi pháp lý cần làm rõ"
        legal_why_para = (
            f"Điểm chỉ số phản ánh lượng tin trên 10 báo trong tuần, tách riêng với việc rà soát văn bản pháp luật. "
            f"Ở lần rà soát ngày {rev_date_nat}, vẫn còn {op_q} trong {tot_q} câu hỏi cần làm rõ."
        )
    elif (not data_incomplete) and op_q == 0:
        legal_why_heading = f"Trạng thái {tot_q} câu hỏi pháp lý đã rà soát"
        legal_why_para = (
            f"Điểm chỉ số phản ánh lượng tin trên 10 báo trong tuần. Ở lần rà soát văn bản ngày {rev_date_nat}, "
            f"cả {tot_q} câu hỏi trong phạm vi theo dõi đều đã có quy định."
        )
    else:
        legal_why_heading = "Câu hỏi pháp lý theo lần rà soát gần nhất"
        legal_why_para = (
            f"Ở lần rà soát văn bản ngày {rev_date_nat}, có {op_q} trong {tot_q} câu hỏi cần làm rõ và {res_q} câu hỏi đã có quy định."
        )

    if ex_q and op_q > 0:
        legal_example_qid = ex_q["question_id"]
        legal_example_topic_vi = ex_q["topic_vi"]
        legal_example_para = ex_q["short_example_vi"]
        legal_cta_label = f"Xem câu hỏi {ex_q['question_id']} và căn cứ pháp lý"
    else:
        legal_example_qid = ""
        legal_example_topic_vi = ""
        legal_example_para = ""
        legal_cta_label = f"Xem bảng {tot_q} câu hỏi pháp lý"

    # 4. Structured 4 Topic Groups (`Bốn nhóm chủ đề`)
    topic_rows = [
        {
            "code": "SUB_licensing_Exo",
            "label_vi": "Cấp phép và thí điểm (đã lọc tên doanh nghiệp)",
            "label_en": "Firm-excluded licensing & pilot",
            "note_vi": "Đã loại các bài nhắc tên 85 doanh nghiệp trong mẫu nghiên cứu.",
            "week_score": m["sub_licensing_exo"],
            "ma13_score": m["ma13_sub_licensing_exo"],
        },
        {
            "code": "SUB_tax_accounting",
            "label_vi": "Thuế và kế toán",
            "label_en": "Tax & accounting",
            "note_vi": "Theo dõi bài về thuế chuyển nhượng, hạch toán và tách riêng tài sản khách hàng.",
            "week_score": m["sub_tax_accounting"],
            "ma13_score": m["ma13_sub_tax_accounting"],
        },
        {
            "code": "SUB_aml_fatf",
            "label_vi": "Phòng, chống rửa tiền và FATF",
            "label_en": "AML / FATF & supervision",
            "note_vi": "Theo dõi bài về nhận biết khách hàng, thông tin đi kèm giao dịch và yêu cầu của FATF.",
            "week_score": m["sub_aml_fatf"],
            "ma13_score": m["ma13_sub_aml_fatf"],
        },
        {
            "code": "SUB_property_payment",
            "label_vi": "Tài sản và thanh toán",
            "label_en": "Civil property & payment",
            "note_vi": "Theo dõi bài về tư cách tài sản dân sự, biện pháp bảo đảm và phương tiện thanh toán.",
            "week_score": m["sub_property_payment"],
            "ma13_score": m["ma13_sub_property_payment"],
        },
    ]

    # 5. Foreign news note & Legal status note (kept distinct, and combined cleanly in p3_regime_context)
    n_fgn = int(m["n_foreign_stories"])
    if n_fgn == 0:
        foreign_news_note_vi = "Tuần này không có bài nào về thị trường hoặc quy định ở nước ngoài trên 10 báo. Những bài thuộc nhóm này nằm ngoài phạm vi VN-DARU."
    else:
        foreign_news_note_vi = f"Tuần này có {n_fgn} bài về thị trường hoặc quy định ở nước ngoài. Những bài này nằm ngoài phạm vi VN-DARU."

    other_vi_clause = f", {other_q} câu vừa có quy định mới đang chờ hai tác giả xác nhận" if other_q > 0 else ""
    if op_q > 0:
        legal_status_note_vi = (
            f"Ở lần rà soát văn bản ngày {rev_date_nat} (tách riêng với tuần báo chí {wk_range_vi}), "
            f"có {res_q} trong {tot_q} câu hỏi đã có quy định{other_vi_clause} và {op_q} câu hỏi cần làm rõ ({open_codes_str})."
        )
    else:
        legal_status_note_vi = (
            f"Ở lần rà soát văn bản ngày {rev_date_nat} (tách riêng với tuần báo chí {wk_range_vi}), "
            f"cả {tot_q} câu hỏi trong phạm vi theo dõi đều đã có quy định."
        )

    # 6. Share draft (Section 3 line 91 — no personal spokesperson name attached)
    if data_incomplete:
        share_s1 = week_story_vi
    elif n_dara == 0:
        share_s1 = f"Tuần {wk_range_short_vi}, mô hình không ghi nhận bài nào về chính sách tài sản số trong nước trên 10 báo được theo dõi."
    elif n_dara == 1 and n_daru == 0:
        share_s1 = f"Tuần {wk_range_short_vi}, mô hình ghi nhận 1 bài về chính sách tài sản số, nhưng bài này không được xếp vào nhóm nêu điểm chưa rõ."
    elif n_dara > 1 and n_daru == 0:
        share_s1 = f"Tuần {wk_range_short_vi}, mô hình ghi nhận {n_dara} bài về chính sách tài sản số, nhưng không bài nào được xếp vào nhóm nêu điểm chưa rõ."
    elif n_dara == 1 and n_daru == 1:
        share_s1 = f"Tuần {wk_range_short_vi}, bài duy nhất về chính sách tài sản số mà mô hình ghi nhận có nêu điểm chưa rõ trong quy định."
    else:
        share_s1 = f"Tuần {wk_range_short_vi}, trong {n_dara} bài về chính sách tài sản số, mô hình xác định {n_daru} bài có nêu điểm chưa rõ trong quy định."

    if is_true_zero_week and op_q > 0:
        share_s2 = f"Vì sao VN-DARU bằng 0 mà vẫn còn {op_q} câu hỏi pháp lý?"
    elif op_q > 0:
        share_s2 = f"Bên cạnh tin tức trong tuần, hiện vẫn còn {op_q} câu hỏi pháp lý cần làm rõ."
    else:
        share_s2 = f"Ở lần rà soát ngày {rev_date_nat}, cả {tot_q} câu hỏi pháp lý theo dõi đều đã có quy định."

    share_draft_prefix = f"{share_s1} {share_s2} Xem bản tin và căn cứ của từng câu hỏi tại"
    share_draft_full = f"{share_draft_prefix} {period_url}"

    # 7. Concise structured paragraphs for Markdown/HTML/PDF & audit_vndaru.py
    lead_brief_vi = f"{week_story_vi} {four_week_vi}".strip() if not data_incomplete else week_story_vi
    lead_brief_en = (
        f"During the week of {wk_start} to {wk_end}, the system recorded {n_dara} domestic digital-asset policy article(s). "
        f"{wk_daru_sent_en} The 13-week average of weekly VN-DARU scores is {fmt_num_en(m['ma13_daru'])}, compared with the 100.00 baseline. "
        f"{w4_brief_en}"
    )

    outlets_vi = ", ".join(stats["active_daru_outlets_vi"]) if stats["active_daru_outlets_vi"] else "chưa có báo nào ghi nhận bài trong nhóm này"
    outlets_en = ", ".join(stats["active_daru_outlets_en"]) if stats["active_daru_outlets_en"] else "none"
    dom_sigs = [s for s in stats.get("week_signals", []) if s["is_vn_reg"] == 1]
    if dom_sigs:
        dom_list_en = "; ".join(
            f"{s['outlet_en']} ({s['pub_date']}) — {s['index_status_en']} ({s['theme_en']})"
            for s in dom_sigs[:4]
        )
        dom_note_en = f"Recorded domestic policy articles (VN-DARA) during the week include: {dom_list_en}."
    else:
        dom_note_en = "No domestic policy articles (VN-DARA) were recorded during the week."

    p1_vi = (
        f"{week_story_vi} {four_week_vi} "
        f"Tính trong 13 tuần từ {w13_span_vi} ({n_daru_13w} bài nêu điểm chưa rõ trong {n_dara_13w} bài về chính sách), "
        f"VN-DARU trung bình 13 tuần đạt {fmt_num_vi(m['ma13_daru'])} điểm và điểm gộp cả kỳ đạt {fmt_num_vi(m['pooled13_daru'])} điểm "
        f"(khoảng hậu nghiệm 95% của điểm gộp: từ {fmt_num_vi(m['ci13_lo'])} đến {fmt_num_vi(m['ci13_hi'])} điểm; mốc gốc = 100 điểm). "
        f"Riêng tuần {wk_range_vi}, điểm VN-DARU là {fmt_num_vi(m['vn_daru'])} điểm ({outlets_vi})."
    )
    p1_en = (
        f"For data week {wk_start} to {wk_end} ({stats['n_total_weeks']} total ISO weeks: {stats['n_baseline_weeks']} fixed baseline weeks plus "
        f"{stats['n_appended_weeks']} live update week(s)), the system recorded {n_dara} domestic policy-attention article(s) "
        f"(weekly VN-DARA = {fmt_num_en(m['vn_dara'])}; 13-week weekly mean = {fmt_num_en(m['ma13_dara'])} across {n_dara_13w} articles) "
        f"and {n_daru} article(s) labeled as mentioning regulatory uncertainty (weekly VN-DARU = {fmt_num_en(m['vn_daru'])}; "
        f"single-week 95% Jeffreys posterior interval: [{fmt_num_en(m['ci95_lo'])}, {fmt_num_en(m['ci95_hi'])}]; outlet(s): {outlets_en}) "
        f"over a stabilized 10-newspaper denominator of {fmt_int_en(m['tot_articles_stab'])} articles. "
        f"Across the 13-week window {w13_start} to {w13_end} ({n_daru_13w} labeled uncertainty articles), the two distinct 13-week quantities are: "
        f"(1) the unweighted 13-week weekly-score average of {fmt_num_en(m['ma13_daru'])} (sum of 13 weekly scores divided by 13, baseline = 100.00); and "
        f"(2) the 13-week pooled rate index of {fmt_num_en(m['pooled13_daru'])}, paired with its 95% Jeffreys posterior interval for the scaled pooled rate "
        f"[{fmt_num_en(m['ci13_lo'])}, {fmt_num_en(m['ci13_hi'])}]. {w4_brief_en} {dom_note_en}"
    )

    p2_vi = (
        f"Bốn nhóm chủ đề (điểm tuần / trung bình 13 tuần): "
        f"Cấp phép và thí điểm (đã lọc tên doanh nghiệp) {fmt_num_vi(m['sub_licensing_exo'])} / {fmt_num_vi(m['ma13_sub_licensing_exo'])}; "
        f"Thuế và kế toán {fmt_num_vi(m['sub_tax_accounting'])} / {fmt_num_vi(m['ma13_sub_tax_accounting'])}; "
        f"Phòng, chống rửa tiền và FATF {fmt_num_vi(m['sub_aml_fatf'])} / {fmt_num_vi(m['ma13_sub_aml_fatf'])}; "
        f"Tài sản và thanh toán {fmt_num_vi(m['sub_property_payment'])} / {fmt_num_vi(m['ma13_sub_property_payment'])}."
    )
    p2_en = (
        f"Single-week topic sub-index readings (reported for reference; monthly or quarterly aggregation is recommended): "
        f"Firm-excluded licensing (SUB_licensing_Exo) = {fmt_num_en(m['sub_licensing_exo'])} "
        f"(13-week weekly mean: {fmt_num_en(m['ma13_sub_licensing_exo'])}); "
        f"AML/FATF & supervision (SUB_aml_fatf) = {fmt_num_en(m['sub_aml_fatf'])} "
        f"(13-week weekly mean: {fmt_num_en(m['ma13_sub_aml_fatf'])}); "
        f"Tax & accounting (SUB_tax_accounting) = {fmt_num_en(m['sub_tax_accounting'])} "
        f"(13-week weekly mean: {fmt_num_en(m['ma13_sub_tax_accounting'])}); "
        f"Civil property & payment (SUB_property_payment) = {fmt_num_en(m['sub_property_payment'])} "
        f"(13-week weekly mean: {fmt_num_en(m['ma13_sub_property_payment'])})."
    )

    p3_vi = f"{foreign_news_note_vi} {legal_status_note_vi}"
    upd_en = f" with instrument update {stats['legal_watch']['checked_on']}" if upd_nat else ""
    if lr["verified"] and lr["reviewed_date"]:
        rev_en_lbl = f"latest confirmed manual legal review dated {lr['reviewed_date']}{upd_en}, separate from news data week {wk_start} to {wk_end}"
    else:
        rev_en_lbl = "manual legal review date for this report period: unverified (read directly from current ledger CSV)"
    other_en_clause = f", {other_q}/{tot_q} newly answered by an enacted instrument and awaiting co-author confirmation," if other_q > 0 else ""
    p3_en = (
        f"Articles covering foreign digital-asset regulation or markets across the 10 national outlets totaled {m['n_foreign_stories']} this week "
        f"({fmt_num_en(m['foreign_rate_per10k'])} per 10,000 articles; 13-week mean: {fmt_num_en(m['foreign_rate_ma13_per10k'])} per 10,000 articles; "
        f"excluded by construction from VN-DARU). Across the {tot_q} tracked legal questions spanning 16 statutory instruments "
        f"({rev_en_lbl}), {res_q}/{tot_q} items are coded RESOLVED{other_en_clause} "
        f"and {op_q}/{tot_q} items remain OPEN (codes {open_codes_en}). Low weekly press volume does not imply that open statutory questions have been resolved."
    )

    if stats["denominator_mode"] == "provisional_onesided":
        prov_vi_sent = f"Số liệu tạm tính của tuần {wk_range_vi} có thể thay đổi."
        status_lbl_en = "provisional one-sided live extension (is_provisional = 1)"
    elif stats["is_provisional_week"]:
        prov_vi_sent = f"Tuần {wk_range_vi} thuộc 4 tuần cuối còn tạm tính của bản v2.3.5."
        status_lbl_en = "fixed research release v2.3.5 — 4 trailing provisional weeks (is_provisional = 1)"
    else:
        prov_vi_sent = f"Tuần {wk_range_vi} thuộc bản nghiên cứu cố định v2.3.5."
        status_lbl_en = "fixed research release v2.3.5 (is_provisional = 0)"

    p4_vi = (
        f"{prov_vi_sent} Hai tác giả đã kiểm tra 150 bài với sự hỗ trợ của AI. Trong số bài mô hình xếp vào nhóm nêu điểm chưa rõ, "
        "khoảng 55,5% được tác giả xác nhận đúng. Trong số bài tác giả xác định có nêu điểm chưa rõ, "
        "mô hình tìm được khoảng 21,3% (khoảng hậu nghiệm 95% từ 9,3% đến 42,7%). "
        "Vì vậy, tuần có điểm 0 vẫn có thể có bài mà mô hình bỏ sót."
    )
    p4_en = (
        f"Model limits & data status: Week {wk_start} to {wk_end} belongs to the {status_lbl_en}. "
        f"On the N = 150 AI-assisted co-author-reviewed sample, among articles the model classified into the unresolved-points group, "
        f"about 55.5% were confirmed by the authors (precision = 0.555); among articles the authors identified as mentioning unresolved points, "
        f"the model found about 21.3% (recall = 0.213, 95% posterior interval [0.093, 0.427]). These sample estimates do not generalize to "
        f"site-wide accuracy or exact weekly missed-article counts; VN-DARU tracks relative over-time variation in labeled coverage within the 10-outlet panel."
    )

    if data_incomplete:
        miss_lbl_vi = fmt_week_natural_vi(str(stats.get("missing_week_start") or wk_start), stats.get("missing_week_end"), include_year=True)
        eyebrow_vi = f"Bản tin tự động · Tuần {miss_lbl_vi} · Đang kiểm tra số liệu"
        status_badge_vi = "Bản tin tự động · Đang kiểm tra số liệu"
    elif stats["is_provisional_week"]:
        eyebrow_vi = f"Bản tin tự động · Tuần {wk_range_vi} · Số liệu tạm tính"
        status_badge_vi = "Bản tin tự động · Số liệu tạm tính"
    else:
        eyebrow_vi = f"Bản tin tự động · Tuần {wk_range_vi} · Bản nghiên cứu cố định"
        status_badge_vi = "Bản tin tự động · Bản nghiên cứu cố định"
    date_status_vi = eyebrow_vi
    period_info_vi = f"Kỳ công bố: {close_cycle_vi} · Tuần dữ liệu: {wk_range_vi}"

    ch_nar = build_change_13w_narrative(
        stats.get("change_13w"),
        current_ma13_display=float(m["ma13_daru"]),
        data_incomplete=data_incomplete,
    )
    ch_vi = ch_nar["vi"]
    ch_en = ch_nar["en"]

    raw_followup = None if data_incomplete else stats.get("followup_question")
    followup_vi = None
    followup_en = None
    if isinstance(raw_followup, dict) and raw_followup.get("vi") and raw_followup.get("en"):
        followup_vi = {
            **raw_followup["vi"],
            "previous_week_start": raw_followup["previous_week_start"],
            "previous_url": raw_followup["previous_url"],
            "previous_rel_href": raw_followup["previous_rel_href"],
            "vintage_revised": bool(raw_followup.get("vintage_revised")),
        }
        followup_en = {
            **raw_followup["en"],
            "previous_week_start": raw_followup["previous_week_start"],
            "previous_url": raw_followup["previous_url"],
            "previous_rel_href": raw_followup["previous_rel_href"],
            "vintage_revised": bool(raw_followup.get("vintage_revised")),
        }

    raw_next_q = None if data_incomplete else stats.get("next_week_question")
    next_q_vi = None
    next_q_en = None
    if isinstance(raw_next_q, dict) and raw_next_q.get("vi") and raw_next_q.get("en"):
        next_q_vi = {
            **raw_next_q["vi"],
            "rule_id": raw_next_q["rule_id"],
            "mode": raw_next_q["mode"],
            "expected_answer_week": raw_next_q["expected_answer_week"],
            "next_scheduled_monday": raw_next_q["next_scheduled_monday"],
            "source_url": raw_next_q["source_url"],
        }
        next_q_en = {
            **raw_next_q["en"],
            "rule_id": raw_next_q["rule_id"],
            "mode": raw_next_q["mode"],
            "expected_answer_week": raw_next_q["expected_answer_week"],
            "next_scheduled_monday": raw_next_q["next_scheduled_monday"],
            "source_url": raw_next_q["source_url"],
        }

    if (not data_incomplete) and n_dara > 0:
        articles_cta_vi = f"Đối chiếu {n_dara} bài về chính sách"
        articles_cta_en = f"Cross-check {n_dara} policy article{'s' if n_dara != 1 else ''}"
        articles_cta_mode = "signals"
    else:
        articles_cta_vi = "Xem số liệu 10 báo"
        articles_cta_en = "View 10-newspaper counts"
        articles_cta_mode = "outlets"

    narrative_vi: dict[str, Any] = {
        "headline": headline_vi,
        "short_headline": short_headline_vi,
        "share_title": f"VN-DARU tuần {wk_range_vi} | {short_headline_vi}",
        "meta_description": week_story_vi,
        "eyebrow_line": eyebrow_vi,
        "date_status_line": date_status_vi,
        "period_info_line": period_info_vi,
        "status_badge": status_badge_vi,
        "week_story_para": week_story_vi,
        "four_week_para": four_week_vi,
        "lead_brief": lead_brief_vi,
        "change_available": bool(ch_vi["available"]),
        "article_line": ch_vi["article_line"],
        "change_line": ch_vi["change_line"],
        "change_short_reason": ch_vi["change_short_reason"],
        "change_cta_label": ch_vi["change_cta_label"],
        "change_title": ch_vi["change_title"],
        "change_reason": ch_vi["change_reason"],
        "change_meaning_heading": ch_vi["change_meaning_heading"],
        "change_meaning": ch_vi["change_meaning"],
        "change_math": ch_vi["change_math"],
        "followup": followup_vi,
        "next_question": next_q_vi,
        "articles_cta_label": articles_cta_vi,
        "articles_cta_mode": articles_cta_mode,
        "legal_why_heading": legal_why_heading,
        "legal_why_para": legal_why_para,
        "legal_example_qid": legal_example_qid,
        "legal_example_topic_vi": legal_example_topic_vi,
        "legal_example_para": legal_example_para,
        "legal_cta_label": legal_cta_label,
        "topic_rows": topic_rows,
        "foreign_news_note": foreign_news_note_vi,
        "legal_status_note": legal_status_note_vi,
        "legal_watch_line": (stats.get("legal_watch") or {}).get("line_vi", ""),
        "share_draft_prefix": share_draft_prefix,
        "share_draft": share_draft_full,
        "p1_exec": p1_vi,
        "p2_sub_and_ledger": p2_vi,
        "p3_regime_context": p3_vi,
        "p4_method_guard": p4_vi,
    }
    narrative_en: dict[str, Any] = {
        "lead_brief": lead_brief_en,
        "headline": (
            f"Automated data readout ({wk_start} to {wk_end} • Mon {stats['closing_monday_cycle']} cycle): "
            f"13-week mean {fmt_num_en(m['ma13_daru'])} • 13-week pooled index {fmt_num_en(m['pooled13_daru'])} "
            f"(n = {n_daru_13w}, 95% Jeffreys: [{fmt_num_en(m['ci13_lo'])}, {fmt_num_en(m['ci13_hi'])}]) • "
            f"Single week: {fmt_num_en(m['vn_daru'])} (n = {n_daru} DARU / {n_dara} policy)"
        ),
        "change_available": bool(ch_en["available"]),
        "article_line": ch_en["article_line"],
        "change_line": ch_en["change_line"],
        "change_short_reason": ch_en["change_short_reason"],
        "change_cta_label": ch_en["change_cta_label"],
        "change_title": ch_en["change_title"],
        "change_reason": ch_en["change_reason"],
        "change_meaning_heading": ch_en["change_meaning_heading"],
        "change_meaning": ch_en["change_meaning"],
        "change_math": ch_en["change_math"],
        "followup": followup_en,
        "next_question": next_q_en,
        "articles_cta_label": articles_cta_en,
        "articles_cta_mode": articles_cta_mode,
        "p1_exec": p1_en,
        "p2_sub_and_ledger": p2_en,
        "legal_watch_line": (stats.get("legal_watch") or {}).get("line_en", ""),
        "p3_regime_context": p3_en,
        "p4_method_guard": p4_en,
    }
    return {"vi": narrative_vi, "en": narrative_en}


def build_report_payload(
    repo_root: str,
    target_week_idx: int | None = None,
    generated_at_ict: str | None = None,
    prior_published_snapshots: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Computes validated statistics and attaches deterministic bilingual narrative."""
    stats = compute_report_statistics(
        repo_root=repo_root,
        target_week_idx=target_week_idx,
        generated_at_ict=generated_at_ict,
        prior_published_snapshots=prior_published_snapshots,
    )
    ed_doc = load_editorial_vi(repo_root)
    stats["narrative"] = render_automated_narrative(stats, editorial_doc=ed_doc)
    return stats


def write_markdown_report(payload: dict[str, Any], out_md: str) -> None:
    m = payload["metrics"]
    n_vi = payload["narrative"]["vi"]
    lr = payload["legal_review"]
    wk_range_vi = fmt_week_natural_vi(payload["week_start"], payload["week_end"], include_year=True)
    close_vi = fmt_date_natural_vi(payload["closing_monday_cycle"])
    rev_str_vi = fmt_date_natural_vi(lr["reviewed_date"]) if lr["verified"] and lr["reviewed_date"] else "chưa xác minh"

    topic_lines = "\n".join(
        f"| {tr['label_vi']} (`{tr['code']}`) | {fmt_num_vi(tr['week_score'])} | {fmt_num_vi(tr['ma13_score'])} | {tr['note_vi']} |"
        for tr in n_vi.get("topic_rows", [])
    )
    outlet_lines = "\n".join(
        f"| {o['name_vi']} (`{o['code']}`) | {fmt_int_vi(o['tot_raw'])} | {o['dara']} | {o['daru']} |"
        for o in payload["outlets"]
    )
    all_sigs = payload.get("week_signals", [])
    sig_meta = payload.get("week_signals_meta") or {}
    tot_reg = int(sig_meta.get("total_week_reg_candidates", len(all_sigs)))
    sigs = all_sigs[:16]
    is_partial_sigs = len(sigs) < tot_reg
    sig_heading_md = "Một số bài để đối chiếu" if is_partial_sigs else "Bài báo để đối chiếu"
    if sigs:
        sig_note_md = (
            f"*Hiển thị {len(sigs)} trong {tot_reg} bài đưa vào đối chiếu; cột chỉ số phản ánh đúng nhãn của mô hình, phần gợi ý chủ đề lấy tự động từ đường dẫn (không phải tiêu đề gốc của báo).*\n\n"
            if is_partial_sigs
            else "*Cột chỉ số phản ánh đúng kết quả phân loại của mô hình; gợi ý chủ đề lấy tự động từ đường dẫn, không phải tiêu đề gốc của báo.*\n\n"
        )
        sig_tbl_rows = "\n".join(
            f"| {s['outlet_vi']} | {fmt_date_natural_vi(s['pub_date'])} | {s.get('in_dara_vi', 'Có' if s['is_vn_reg'] == 1 else 'Không')} | "
            f"{s.get('in_daru_vi', 'Có' if s['is_daru'] == 1 else 'Không')} | "
            f"{s.get('index_status_vi', s['category_vi'])} ({s.get('topic_hint_vi', s['headline_vi']).lower()}) · [Mở bài báo]({s['url']}) |"
            for s in sigs
        )
        sig_lines = (
            sig_note_md
            + "| Báo | Ngày đăng | Nhóm chính sách (`VN-DARA`) | Nhóm nêu điểm chưa rõ (`VN-DARU`) | Ghi chú phân loại và đường dẫn |\n"
            + "|---|---|:---:|:---:|---|\n"
            + sig_tbl_rows
        )
    else:
        sig_lines = "- Tuần này không có bài báo nào trong danh sách đối chiếu."

    ex_para_md = f"\n\n{n_vi['legal_example_para']}" if n_vi.get("legal_example_para") else ""
    eyebrow_md = n_vi.get("eyebrow_line") or n_vi["date_status_line"]

    followup_md = ""
    if n_vi.get("followup"):
        fu = n_vi["followup"]
        followup_md = f"\n\n### {fu['heading']}\n\n{fu['answer_text']} ([{fu['link_label']}]({fu['previous_url']}))"

    change_md = ""
    if n_vi.get("change_available") and n_vi.get("change_math"):
        cm_obj = n_vi["change_math"]
        r_out, r_in = cm_obj["rows"][0], cm_obj["rows"][1]
        extra_notes = " ".join(x for x in (cm_obj.get("rounding_note", ""), cm_obj.get("revision_note", "")) if x).strip()
        extra_notes_md = f"\n\n*{extra_notes}*" if extra_notes else ""
        change_md = (
            f"\n\n## {n_vi['change_title']}\n\n"
            f"**{n_vi['change_line']}**\n\n"
            f"{n_vi['change_reason']}\n\n"
            f"**{n_vi['change_meaning_heading']}** {n_vi['change_meaning']}\n\n"
            f"| Vai trò | Tuần | Điểm tuần | Bài nêu vướng mắc |\n"
            f"|---|---|---:|---:|\n"
            f"| {r_out['role']} | {r_out['week_label']} | {r_out['score_fmt']} | {r_out['daru']} |\n"
            f"| {r_in['role']} | {r_in['week_label']} | {r_in['score_fmt']} | {r_in['daru']} |\n\n"
            f"> {cm_obj['intro']}\n>\n> {cm_obj['formula']}{extra_notes_md}"
        )

    next_q_md = ""
    if n_vi.get("next_question"):
        nq = n_vi["next_question"]
        q_body_md = f"{nq['question_text']}\n\n" if nq.get("question_text") else ""
        next_q_md = (
            f"\n\n## {nq['heading']} *(Từ số liệu tuần)*\n\n"
            f"{q_body_md}{nq['schedule_line']}\n\n"
            f"- *{nq['try_zero_toggle']}:* {nq['try_zero_body']}"
        )

    md = f"""**{eyebrow_md}**

# {n_vi['headline']}

> {payload['automation_disclosure_vi']}

## Tuần này có gì đáng chú ý?

{n_vi['week_story_para']}{followup_md}

{n_vi['four_week_para']}{change_md}

### {n_vi['legal_why_heading']}

{n_vi['legal_why_para']}{ex_para_md}

| Đại lượng | Giá trị | Ghi chú |
|---|---:|---|
| **VN-DARU trung bình 13 tuần** | **`{fmt_num_vi(m['ma13_daru'])} điểm`** | Cộng điểm 13 tuần rồi chia cho 13 (`{m['n_daru_13w']}` bài nêu điểm chưa rõ trong `{m['n_dara_13w']}` bài về chính sách; mốc gốc = `100`) |
| **Điểm gộp 13 tuần** | **`{fmt_num_vi(m['pooled13_daru'])} điểm`** | Khoảng hậu nghiệm 95% của điểm gộp: từ `{fmt_num_vi(m['ci13_lo'])}` đến `{fmt_num_vi(m['ci13_hi'])}` điểm |
| **Điểm VN-DARU tuần `{wk_range_vi}`** | `{fmt_num_vi(m['vn_daru'])} điểm` | `{m['n_daru_stories']}` bài nêu điểm chưa rõ / `{m['n_dara_stories']}` bài về chính sách |
| **VN-DARA (mức độ đưa tin về chính sách)** | `{fmt_num_vi(m['vn_dara'])} điểm` | Trung bình 13 tuần: `{fmt_num_vi(m['ma13_dara'])} điểm` |
| **Câu hỏi pháp lý (rà soát ngày `{rev_str_vi}`)** | `{m['open_questions']} / {m['total_questions']}` cần làm rõ | `{m['resolved_questions']}` câu đã có quy định · Mã cần làm rõ: `{', '.join(m['open_question_ids']) or '—'}` |

---

## Bốn nhóm chủ đề

| Nhóm chủ đề | Điểm tuần | Trung bình 13 tuần | Phạm vi theo dõi |
|---|---:|---:|---|
{topic_lines}

## Tin quốc tế và câu hỏi pháp lý

- **Tin quốc tế:** {n_vi['foreign_news_note']}
- **Câu hỏi pháp lý:** {n_vi['legal_status_note']}

## Số liệu có thể sai ở đâu?

{n_vi['p4_method_guard']}

## {sig_heading_md}

{sig_lines}

## Số bài của từng báo (`{wk_range_vi}`)

| Báo | Số đường dẫn trong sơ đồ trang | Bài về chính sách | Bài nêu điểm chưa rõ |
|---|---:|---:|---:|
{outlet_lines}

## Lời chia sẻ mẫu

> {n_vi['share_draft']}{next_q_md}

---

## Thông tin bản tin và lưu ý

- **Kỳ công bố:** `{close_vi}` · **Phạm vi dữ liệu:** `{payload['n_total_weeks']}` tuần (`{payload['n_baseline_weeks']}` tuần trong bản nghiên cứu cố định `v2.3.5` và `{payload['n_appended_weeks']}` tuần bổ sung)
- **Nguồn dữ liệu:** Huỳnh Tấn Tới (`0009-0008-2542-6645`) và Trần Thị Mỹ Hướng (`0009-0000-8579-680X`, Tác giả liên hệ)
- **DOI bản nghiên cứu cố định (`v2.3.5` · 308 tuần):** `https://doi.org/10.5281/zenodo.24855725` (Concept DOI: `https://doi.org/10.5281/zenodo.24855724`) | **Trang bản tin:** `https://vhm43564h.github.io/VN-DARU-2/ban-tin/{payload['week_start']}/`
- **Thời điểm tạo bản tin** · {payload['generated_at_ict']}

*{payload['disclaimer_vi']}*
"""
    with open(out_md, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(ln.rstrip() for ln in md.splitlines()) + "\n")


def write_english_markdown_report(payload: dict[str, Any], out_md: str) -> None:
    m = payload["metrics"]
    n_en = payload["narrative"]["en"]
    lr = payload["legal_review"]
    rev_en = lr["reviewed_date"] if lr["verified"] and lr["reviewed_date"] else "unverified"

    outlet_lines = "\n".join(
        f"| `{o['code']}` | {o['name_en']} | {fmt_int_en(o['tot_raw'])} | {o['dara']} | **{o['daru']}** |"
        for o in payload["outlets"]
    )
    all_sigs_en = payload.get("week_signals", [])
    tot_reg_en = int((payload.get("week_signals_meta") or {}).get("total_week_reg_candidates", len(all_sigs_en)))
    sigs_en = all_sigs_en[:12]
    sig_head_en = "Selected Articles for Reference" if len(sigs_en) < tot_reg_en else "Articles for Reference"
    sig_lines = "\n".join(
        f"- `{s['outlet_en']} · {s['pub_date']}` — **{s.get('index_status_en', s['category_en'])}** ({s.get('topic_hint_en', s['theme_en'])}; [Source URL]({s['url']}))"
        for s in sigs_en
    )
    sig_sec = (
        f"\n## {sig_head_en} ({payload['week_start']} to {payload['week_end']})\n"
        f"*Index membership reflects classifier outputs (`VN-DARA` / `VN-DARU`); URL slug topic hints are not verbatim newspaper headlines:*\n{sig_lines}\n"
        if sig_lines
        else ""
    )
    en_followup_md = ""
    if n_en.get("followup"):
        fu_e = n_en["followup"]
        en_followup_md = f"\n\n### {fu_e['heading']}\n{fu_e['answer_text']} ([{fu_e['link_label']}]({fu_e['previous_url']}))"
    en_change_md = ""
    if n_en.get("change_available") and n_en.get("change_math"):
        cm_e = n_en["change_math"]
        r0_e, r1_e = cm_e["rows"][0], cm_e["rows"][1]
        en_notes = " ".join(x for x in (cm_e.get("rounding_note", ""), cm_e.get("revision_note", "")) if x).strip()
        en_notes_md = f"\n\n*{en_notes}*" if en_notes else ""
        en_change_md = (
            f"\n\n### {n_en['change_title']}\n"
            f"**{n_en['change_line']}** {n_en['change_reason']}\n\n"
            f"**{n_en['change_meaning_heading']}** {n_en['change_meaning']}\n\n"
            f"| Window Role | Week | Weekly Score | Obstacle Articles |\n"
            f"|---|---|---:|---:|\n"
            f"| {r0_e['role']} | {r0_e['week_label']} | {r0_e['score_fmt']} | {r0_e['daru']} |\n"
            f"| {r1_e['role']} | {r1_e['week_label']} | {r1_e['score_fmt']} | {r1_e['daru']} |\n\n"
            f"> {cm_e['intro']}\n>\n> {cm_e['formula']}{en_notes_md}"
        )
    en_next_q_md = ""
    if n_en.get("next_question"):
        nq_e = n_en["next_question"]
        qb_e = f"{nq_e['question_text']}\n\n" if nq_e.get("question_text") else ""
        en_next_q_md = (
            f"\n## 4. {nq_e['heading']} *(From weekly data)*\n"
            f"{qb_e}{nq_e['schedule_line']}\n\n"
            f"- *{nq_e['try_zero_toggle']}:* {nq_e['try_zero_body']}\n"
        )
    md = f"""# VN-DARU Automated Weekly Data Bulletin ({payload['week_start']} to {payload['week_end']})

- **Fixed Research Dataset Release:** `v2.3.5` (308 ISO weeks • Release DOI: `10.5281/zenodo.24855725` • Concept DOI: `10.5281/zenodo.24855724`)
- **Dataset Co-Authors:** Huynh Tan Toi (`0009-0008-2542-6645`) & Tran Thi My Huong (`0009-0000-8579-680X`, Corresponding Author)
- **Closing Monday Cycle:** `{payload['closing_monday_cycle']}` • **File Built:** `{payload['generated_at_ict']}` (`{payload['run_origin']}`)
- **Legal Review Snapshot Date:** `{rev_en}` (`{m['open_questions']} / {m['total_questions']}` OPEN: `{', '.join(m['open_question_ids'])}`)

> {payload['automation_disclosure_en']}

## Quick Summary
> {n_en['lead_brief']}{en_followup_md}{en_change_md}

## 1. Primary Index & Sub-Index Readout
{n_en['p1_exec']}

{n_en['p2_sub_and_ledger']}
{sig_sec}
## 2. Excluded Foreign Coverage, {m['total_questions']} Tracked Legal Questions & Model Limits
{n_en['p3_regime_context']}

{n_en['p4_method_guard']}

## 3. 10-Newspaper Weekly Article Counts ({payload['week_start']} to {payload['week_end']})

| Code | National Newspaper | Raw XML Sitemap URLs | Policy-Attention Stories `DARA` (n) | Labeled Uncertainty Stories `DARU` (n) |
|---|---|---:|---:|---:|
{outlet_lines}
{en_next_q_md}
---

*{payload['disclaimer_en']}*
"""
    with open(out_md, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(ln.rstrip() for ln in md.splitlines()) + "\n")


def write_html_report(payload: dict[str, Any], out_html: str) -> None:
    m = payload["metrics"]
    n_vi = payload["narrative"]["vi"]
    n_en = payload["narrative"]["en"]
    lr = payload["legal_review"]
    wk_range_vi = fmt_week_natural_vi(payload["week_start"], payload["week_end"], include_year=True)
    rev_vi = fmt_date_natural_vi(lr["reviewed_date"]) if lr["verified"] and lr["reviewed_date"] else "chưa xác minh"
    site_base = payload.get("site_base_url") or "https://vhm43564h.github.io/VN-DARU-2/"

    topic_rows_html = "".join(
        f"<tr><td><strong>{tr['label_vi']}</strong><br/><span style='color:#64748b;font-size:12px;'>{tr['note_vi']}</span></td>"
        f"<td style='text-align:right;font-weight:700;'>{fmt_num_vi(tr['week_score'])}</td>"
        f"<td style='text-align:right;'>{fmt_num_vi(tr['ma13_score'])}</td></tr>"
        for tr in n_vi.get("topic_rows", [])
    )
    rows_html = "".join(
        f"<tr><td><strong>{o['name_vi']}</strong></td>"
        f"<td style='text-align:right'>{fmt_int_vi(o['tot_raw'])}</td>"
        f"<td style='text-align:right'>{o['dara']}</td>"
        f"<td style='text-align:right;font-weight:700;'>{o['daru']}</td></tr>"
        for o in payload["outlets"]
    )
    all_sigs_h = payload.get("week_signals", [])
    tot_reg_h = int((payload.get("week_signals_meta") or {}).get("total_week_reg_candidates", len(all_sigs_h)))
    sigs = all_sigs_h[:16]
    is_partial_h = len(sigs) < tot_reg_h
    sig_sec_title_vi = (
        f"Một số bài để đối chiếu ({wk_range_vi} · hiển thị {len(sigs)}/{tot_reg_h})"
        if is_partial_h
        else f"Bài báo để đối chiếu ({wk_range_vi})"
    )
    sig_rows_html = "".join(
        f"<tr><td><strong>{s['outlet_vi']}</strong></td>"
        f"<td style='white-space:nowrap;'>{fmt_date_natural_vi(s['pub_date'])}</td>"
        f"<td style='text-align:center;font-weight:700;'>{s.get('in_dara_vi', 'Có' if s['is_vn_reg'] == 1 else 'Không')}</td>"
        f"<td style='text-align:center;font-weight:700;'>{s.get('in_daru_vi', 'Có' if s['is_daru'] == 1 else 'Không')}</td>"
        f"<td>{s.get('index_status_vi', s['category_vi'])}<br/>"
        f"<span style='color:#64748b;font-size:12.2px;'>{s.get('topic_hint_vi', s['headline_vi'])} · "
        f"<a href='{s['url']}' target='_blank' rel='noopener' style='color:#006859;'>Mở bài báo ↗</a></span></td></tr>"
        for s in sigs
    )
    ex_html = f"<p style='margin:8px 0 0;'>{n_vi['legal_example_para']}</p>" if n_vi.get("legal_example_para") else ""
    eyebrow_h = n_vi.get("eyebrow_line") or n_vi["date_status_line"]
    close_vi_h = fmt_date_natural_vi(payload["closing_monday_cycle"])

    followup_html = ""
    if n_vi.get("followup"):
        fu = n_vi["followup"]
        followup_html = (
            f"<div class='note-box' style='margin-bottom:14px;border-left:4px solid #006859;'>"
            f"<div style='font-size:11.8px;font-weight:700;color:#006859;text-transform:uppercase;'>{fu['eyebrow']} · {fu['heading']}</div>"
            f"<p style='margin:6px 0 0;'>{fu['answer_text']} <a href='../{fu['previous_rel_href']}' style='color:#006859;font-weight:600;'>{fu['link_label']} →</a></p></div>"
        )

    change_html = ""
    if n_vi.get("change_available") and n_vi.get("change_math"):
        cm_obj = n_vi["change_math"]
        r_out, r_in = cm_obj["rows"][0], cm_obj["rows"][1]
        extra_n = " ".join(x for x in (cm_obj.get("rounding_note", ""), cm_obj.get("revision_note", "")) if x).strip()
        extra_n_html = f"<p style='margin:8px 0 0;font-size:12.6px;color:#455e69;'>{extra_n}</p>" if extra_n else ""
        change_html = (
            f"<div class='story-card'>"
            f"<h2 style='margin-top:0;'>{n_vi['change_title']}</h2>"
            f"<p><strong>{n_vi['change_line']}</strong></p>"
            f"<p>{n_vi['change_reason']}</p>"
            f"<p><strong>{n_vi['change_meaning_heading']}</strong> {n_vi['change_meaning']}</p>"
            f"<details style='margin-top:10px;border-top:1px solid #d7e3df;padding-top:10px;'>"
            f"<summary style='cursor:pointer;font-weight:700;color:#006859;'>{cm_obj['toggle_label']}</summary>"
            f"<p style='margin:8px 0;'>{cm_obj['intro']}</p>"
            f"<div class='table-wrap'><table><thead><tr><th>Vai trò</th><th>Tuần</th><th style='text-align:right'>Điểm tuần</th><th style='text-align:right'>Bài nêu vướng mắc</th></tr></thead>"
            f"<tbody><tr><td>{r_out['role']}</td><td>{r_out['week_label']}</td><td style='text-align:right'>{r_out['score_fmt']}</td><td style='text-align:right'>{r_out['daru']}</td></tr>"
            f"<tr><td><strong>{r_in['role']}</strong></td><td><strong>{r_in['week_label']}</strong></td><td style='text-align:right'><strong>{r_in['score_fmt']}</strong></td><td style='text-align:right'><strong>{r_in['daru']}</strong></td></tr></tbody></table></div>"
            f"<p style='margin:8px 0 0;font-weight:700;'>{cm_obj['formula']}</p>{extra_n_html}</details></div>"
        )

    next_q_html = ""
    if n_vi.get("next_question"):
        nq = n_vi["next_question"]
        q_p = f"<p style='margin:6px 0 8px;'>{nq['question_text']}</p>" if nq.get("question_text") else ""
        next_q_html = (
            f"<div class='story-card' style='background:#fff8e7;border-color:#e5dec6;'>"
            f"<div style='font-size:11.8px;font-weight:700;color:#76520a;text-transform:uppercase;'>{nq['eyebrow']}</div>"
            f"<h2 style='margin:4px 0 8px;'>{nq['heading']}</h2>"
            f"{q_p}"
            f"<p style='margin:0 0 8px;font-size:13.4px;color:#455e69;'>{nq['schedule_line']}</p>"
            f"<details style='border-top:1px solid #e5dec6;padding-top:8px;'>"
            f"<summary style='cursor:pointer;font-weight:700;color:#006859;'>{nq['try_zero_toggle']}</summary>"
            f"<p style='margin:6px 0 0;font-size:13.8px;'>{nq['try_zero_body']}</p></details></div>"
        )

    en_change_html = ""
    if n_en.get("change_available") and n_en.get("change_math"):
        cm_eh = n_en["change_math"]
        r0_eh, r1_eh = cm_eh["rows"][0], cm_eh["rows"][1]
        en_extra = " ".join(x for x in (cm_eh.get("rounding_note", ""), cm_eh.get("revision_note", "")) if x).strip()
        en_extra_h = f"<p style='margin:6px 0 0;font-size:12px;color:#455e69;'>{en_extra}</p>" if en_extra else ""
        en_change_html = (
            f"<div class='sig-box' style='margin-bottom:16px;border-left:4px solid #0b7062;'>"
            f"<strong>{n_en['change_title']}</strong>"
            f"<p style='margin:6px 0;'><strong>{n_en['change_line']}</strong> {n_en['change_reason']}</p>"
            f"<p style='margin:6px 0;'><strong>{n_en['change_meaning_heading']}</strong> {n_en['change_meaning']}</p>"
            f"<details style='margin-top:8px;'><summary style='cursor:pointer;font-weight:700;color:#006859;'>{cm_eh['toggle_label']}</summary>"
            f"<p style='margin:6px 0;'>{cm_eh['intro']}</p>"
            f"<div class='table-wrap'><table><thead><tr><th>Window Role</th><th>Week</th><th style='text-align:right'>Weekly Score</th><th style='text-align:right'>Obstacle Articles</th></tr></thead>"
            f"<tbody><tr><td>{r0_eh['role']}</td><td>{r0_eh['week_label']}</td><td style='text-align:right'>{r0_eh['score_fmt']}</td><td style='text-align:right'>{r0_eh['daru']}</td></tr>"
            f"<tr><td><strong>{r1_eh['role']}</strong></td><td><strong>{r1_eh['week_label']}</strong></td><td style='text-align:right'><strong>{r1_eh['score_fmt']}</strong></td><td style='text-align:right'><strong>{r1_eh['daru']}</strong></td></tr></tbody></table></div>"
            f"<p style='margin:6px 0 0;font-weight:700;'>{cm_eh['formula']}</p>{en_extra_h}</details></div>"
        )
    en_followup_html = ""
    if n_en.get("followup"):
        fu_eh = n_en["followup"]
        en_followup_html = (
            f"<div class='sig-box' style='margin-bottom:12px;border-left:4px solid #102e49;'>"
            f"<strong>{fu_eh['heading']}:</strong> {fu_eh['answer_text']} "
            f"(<a href='../{fu_eh['previous_rel_href']}' style='color:#006859;font-weight:600;'>{fu_eh['link_label']} →</a>)</div>"
        )
    en_next_q_html = ""
    if n_en.get("next_question"):
        nq_eh = n_en["next_question"]
        qp_eh = f"<p style='margin:6px 0;'>{nq_eh['question_text']}</p>" if nq_eh.get("question_text") else ""
        en_next_q_html = (
            f"<div class='sig-box' style='margin-top:16px;background:#fff8e7;border-color:#e5dec6;'>"
            f"<div style='font-size:11.5px;font-weight:700;color:#76520a;text-transform:uppercase;'>{nq_eh['eyebrow']}</div>"
            f"<strong>{nq_eh['heading']}</strong>{qp_eh}"
            f"<p style='margin:4px 0 8px;color:#455e69;'>{nq_eh['schedule_line']}</p>"
            f"<details><summary style='cursor:pointer;font-weight:700;color:#006859;'>{nq_eh['try_zero_toggle']}</summary>"
            f"<p style='margin:6px 0 0;'>{nq_eh['try_zero_body']}</p></details></div>"
        )

    html_doc = f"""<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{n_vi['share_title']}</title>
  <meta name="description" content="{n_vi['meta_description']}" />
  <link rel="canonical" href="{site_base}reports/VN_DARU_Weekly_Report_Latest.html" />
  <link rel="alternate" type="application/atom+xml" title="VN-DARU — Bản tin theo tuần (Atom)" href="{site_base}feed.xml" />
  <meta property="og:type" content="website" />
  <meta property="og:title" content="{n_vi['share_title']}" />
  <meta property="og:description" content="{n_vi['meta_description']}" />
  <meta property="og:image" content="{site_base}assets/og/ban-tin-{payload['week_start']}.png" />
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:image" content="{site_base}assets/og/ban-tin-{payload['week_start']}.png" />
  <style>
    body {{ font-family: "Segoe UI", -apple-system, BlinkMacSystemFont, Roboto, Arial, sans-serif; background:#faf9f5; color:#122f48; margin:0; padding:20px; line-height:1.62; }}
    .sheet {{ max-width:980px; margin:0 auto; background:#ffffff; border-radius:8px; overflow:hidden; border:1px solid #c9d7d3; }}
    .banner {{ background:#102e49; color:#ffffff; padding:20px 24px; border-bottom:3px solid #0b7062; }}
    .banner .eyebrow {{ color:#6edac4; font-size:12.5px; font-weight:700; margin-bottom:6px; }}
    .banner h1 {{ font-size:23px; margin:0 0 8px; line-height:1.32; font-family: "Times New Roman", Georgia, serif; font-weight:normal; }}
    .banner .meta {{ font-size:12.8px; color:#e2e8f0; border-top:1px solid rgba(255,255,255,0.16); padding-top:8px; display:flex; justify-content:space-between; flex-wrap:wrap; gap:8px; }}
    .toolbar {{ background:#e9f3ef; padding:10px 24px; border-bottom:1px solid #c9d7d3; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; font-size:13px; color:#122f48; }}
    .btn {{ display:inline-block; padding:6px 12px; border-radius:5px; font-size:12.5px; font-weight:600; text-decoration:none; cursor:pointer; border:1px solid #b7ccc5; background:#fff; color:#122f48; }}
    .btn-primary {{ background:#006859; color:#fff; border-color:#006859; }}
    .content {{ padding:22px 24px; }}
    .disclosure {{ background:#f2f7f5; border:1px solid #c9d7d3; border-left:4px solid #0b7062; padding:10px 14px; border-radius:6px; font-size:13px; color:#1e3a4c; margin-bottom:18px; }}
    .story-card {{ background:#ffffff; border:1px solid #d7e3df; border-radius:8px; padding:18px 20px; margin-bottom:18px; }}
    .story-card h2 {{ font-size:18px; margin:14px 0 8px; color:#102e49; font-family: "Times New Roman", Georgia, serif; }}
    .story-card p {{ margin:0 0 10px; font-size:15.2px; }}
    .kpis {{ display:grid; grid-template-columns:repeat(3,1fr); gap:12px; margin-bottom:18px; }}
    @media (max-width:760px) {{ .kpis {{ grid-template-columns:1fr; }} body {{ padding:10px; }} }}
    .kpi {{ background:#f8faf9; border:1px solid #d7e3df; border-top:3px solid #102e49; border-radius:6px; padding:12px 14px; }}
    .kpi .lbl {{ font-size:12px; font-weight:700; color:#455e69; }}
    .kpi .val {{ font-size:23px; font-weight:800; color:#102e49; margin:4px 0; font-variant-numeric:tabular-nums; }}
    .kpi .sub {{ font-size:12.2px; color:#455e69; }}
    .sec-head {{ background:#f1f5f4; color:#102e49; border-left:4px solid #0b7062; padding:8px 12px; font-size:13.5px; font-weight:700; margin:20px 0 10px; display:flex; justify-content:space-between; flex-wrap:wrap; gap:6px; }}
    .two-col {{ display:grid; grid-template-columns:1fr 1fr; gap:16px; }}
    @media (max-width:800px) {{ .two-col {{ grid-template-columns:1fr; }} }}
    .note-box {{ background:#f8fafc; border:1px solid #e2e8f0; border-radius:6px; padding:13px 16px; font-size:13.8px; }}
    .sig-box {{ background:#f8fafc; border:1px solid #e2e8f0; border-radius:6px; padding:13px 16px; margin-top:12px; font-size:13.5px; }}
    .sig-box ul {{ margin:8px 0 0 18px; padding:0; }}
    .sig-box li {{ margin-bottom:6px; }}
    .table-wrap {{ overflow-x:auto; }}
    table {{ width:100%; border-collapse:collapse; font-size:13.2px; margin-top:8px; font-variant-numeric:tabular-nums; }}
    th, td {{ border-bottom:1px solid #e2e8f0; padding:8px 10px; text-align:left; vertical-align:top; }}
    th {{ background:#f1f5f4; font-weight:700; color:#102e49; }}
    .disclaimer {{ margin-top:22px; padding-top:12px; border-top:1px solid #cbd5e1; font-size:12.3px; color:#64748b; }}
    @media print {{ body {{ background:#fff; padding:0; }} .toolbar {{ display:none; }} .sheet {{ border:none; }} }}
  </style>
</head>
<body>
  <div class="sheet">
    <div class="banner">
      <div class="eyebrow">{eyebrow_h}</div>
      <h1>{n_vi['headline']}</h1>
      <div class="meta">
        <span><strong>Nguồn dữ liệu:</strong> Huỳnh Tấn Tới (0009-0008-2542-6645) và Trần Thị Mỹ Hướng (0009-0000-8579-680X, Tác giả liên hệ)</span>
        <span>Kỳ công bố: {close_vi_h} · <a href="https://doi.org/10.5281/zenodo.24855725" style="color:#6edac4;">DOI v2.3.5: 10.5281/zenodo.24855725</a></span>
      </div>
    </div>
    <div class="toolbar">
      <div>{payload['schedule_note']} · <a href="../ban-tin/{payload['week_start']}/" style="color:#006859;font-weight:700;">Mở trang bản tin tuần {wk_range_vi} ↗</a></div>
      <div>
        <a class="btn" href="../index.html">← Trang chủ VN-DARU</a>
        <a class="btn" href="VN_DARU_Weekly_Report_Latest_EN.html">English Edition ↗</a>
        <a class="btn btn-primary" href="VN_DARU_Weekly_Report_Latest.pdf" download>Tải bản PDF (2 trang)</a>
        <button class="btn" onclick="window.print()">In / Lưu PDF</button>
      </div>
    </div>
    <div class="content">
      <div class="disclosure">{payload['automation_disclosure_vi']}</div>
      {followup_html}

      <div class="story-card">
        <p>{n_vi['week_story_para']}</p>
        <p>{n_vi['four_week_para']}</p>
        <h2>{n_vi['legal_why_heading']}</h2>
        <p style="margin-bottom:0;">{n_vi['legal_why_para']}</p>
        {ex_html}
      </div>

      {change_html}

      <div class="kpis">
        <div class="kpi">
          <div class="lbl">VN-DARU trung bình 13 tuần</div>
          <div class="val">{fmt_num_vi(m['ma13_daru'])} <span style="font-size:13.5px;font-weight:600;color:#006859;">điểm</span></div>
          {f"<div class='sub' style='font-weight:700;color:#102e49;margin-bottom:3px;'>{n_vi['change_line']}</div>" if n_vi.get("change_line") else ""}
          <div class="sub">Điểm gộp cả kỳ: <strong>{fmt_num_vi(m['pooled13_daru'])} điểm</strong><br/>Khoảng hậu nghiệm 95% của điểm gộp: {fmt_num_vi(m['ci13_lo'])} – {fmt_num_vi(m['ci13_hi'])} ({m['n_daru_13w']} / {m['n_dara_13w']} bài)</div>
        </div>
        <div class="kpi" style="border-top-color:#0b7062;">
          <div class="lbl">Tuần {wk_range_vi}</div>
          <div class="val" style="color:#0b7062;">{fmt_num_vi(m['vn_daru'])} <span style="font-size:13.5px;font-weight:600;">điểm</span></div>
          <div class="sub">{m['n_dara_stories']} bài về chính sách · {m['n_daru_stories']} bài nêu điểm chưa rõ</div>
        </div>
        <div class="kpi" style="border-top-color:#b65026;">
          <div class="lbl">Câu hỏi pháp lý cần làm rõ (rà soát {rev_vi})</div>
          <div class="val" style="color:#b65026;">{m['open_questions']} / {m['total_questions']}</div>
          <div class="sub">{m['resolved_questions']} câu đã có quy định · Cần làm rõ: {', '.join(m['open_question_ids']) or '—'}</div>
        </div>
      </div>

      <div class="sec-head"><span>Bốn nhóm chủ đề</span><span style="font-weight:400;font-size:12.5px;">Xem tên biến trong từ điển dữ liệu</span></div>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Nhóm chủ đề</th>
              <th style="text-align:right">Điểm tuần</th>
              <th style="text-align:right">Trung bình 13 tuần</th>
            </tr>
          </thead>
          <tbody>{topic_rows_html}</tbody>
        </table>
      </div>

      <div class="sec-head"><span>Tin quốc tế và câu hỏi pháp lý</span></div>
      <div class="two-col">
        <div class="note-box"><strong>Tin quốc tế</strong><p style="margin:6px 0 0;">{n_vi['foreign_news_note']}</p></div>
        <div class="note-box"><strong>Câu hỏi pháp lý</strong><p style="margin:6px 0 0;">{n_vi['legal_status_note']}</p></div>
      </div>

      <div class="sec-head"><span>Số liệu có thể sai ở đâu?</span><a href="../phuong-phap/" style="font-size:12.5px;color:#006859;">Xem phương pháp và giới hạn →</a></div>
      <div class="note-box">{n_vi['p4_method_guard']}</div>

      <div class="sec-head"><span>{sig_sec_title_vi}</span></div>
      <div class="sig-box">
        <div style="color:#455e69;font-size:12.6px;">Hai cột chỉ số cho biết kết quả phân loại của mô hình; gợi ý chủ đề lấy tự động từ đường dẫn, không phải tiêu đề gốc của bài báo.</div>
        {f"<div class='table-wrap'><table><thead><tr><th>Báo</th><th>Ngày</th><th style='text-align:center'>VN-DARA</th><th style='text-align:center'>VN-DARU</th><th>Kết quả phân loại và đường dẫn</th></tr></thead><tbody>{sig_rows_html}</tbody></table></div>" if sig_rows_html else "<p style='margin:8px 0 0;'>Tuần này không có bài báo nào trong danh sách đối chiếu.</p>"}
      </div>

      <div class="sec-head"><span>Số bài của từng báo ({wk_range_vi})</span></div>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Báo</th>
              <th style="text-align:right">Số đường dẫn trong sơ đồ trang</th>
              <th style="text-align:right">Bài về chính sách</th>
              <th style="text-align:right">Bài nêu điểm chưa rõ</th>
            </tr>
          </thead>
          <tbody>
            {rows_html}
          </tbody>
        </table>
      </div>

      {next_q_html}

      <details style="margin-top:18px;font-size:12.8px;color:#455e69;">
        <summary style="cursor:pointer;font-weight:600;color:#102e49;">Thông tin bản dựng kỹ thuật và bản tóm tắt tiếng Anh (English Summary)</summary>
        <p style="margin:8px 0;">Bản tin được tạo lúc <code>{payload['generated_at_ict']}</code>.</p>
        <p style="margin:6px 0;">{n_en['p1_exec']}</p>
        <p style="margin:6px 0;">{n_en['p3_regime_context']}</p>
      </details>

      {en_next_q_html}

      <div class="disclaimer">
        <p style="margin:0 0 4px;">{payload['disclaimer_vi']}</p>
        <p style="margin:0;">{payload['disclaimer_en']}</p>
      </div>
    </div>
  </div>
</body>
</html>
"""
    with open(out_html, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(ln.rstrip() for ln in html_doc.splitlines()) + "\n")


def write_english_html_report(payload: dict[str, Any], out_html: str) -> None:
    m = payload["metrics"]
    n_en = payload["narrative"]["en"]
    lr = payload["legal_review"]
    rev_en = lr["reviewed_date"] if lr["verified"] and lr["reviewed_date"] else "unverified"
    site_base = payload.get("site_base_url") or "https://vhm43564h.github.io/VN-DARU-2/"

    rows_html = "".join(
        f"<tr><td><strong>{o['name_en']}</strong> <span style='color:#64748b;font-size:12px;'>({o['code']})</span></td>"
        f"<td style='text-align:right'>{fmt_int_en(o['tot_raw'])}</td>"
        f"<td style='text-align:right'>{o['dara']}</td>"
        f"<td style='text-align:right;font-weight:700;'>{o['daru']}</td></tr>"
        for o in payload["outlets"]
    )
    all_sigs_eh = payload.get("week_signals", [])
    tot_reg_eh = int((payload.get("week_signals_meta") or {}).get("total_week_reg_candidates", len(all_sigs_eh)))
    sigs_eh = all_sigs_eh[:12]
    sig_title_eh = "Selected Articles for Reference" if len(sigs_eh) < tot_reg_eh else "Articles for Reference"
    sig_html = "".join(
        f"<li><span style='color:#64748b;font-size:12px;'>[{s['pub_date']} • {s['outlet_en']}]</span> "
        f"<strong>{s.get('index_status_en', s['category_en'])}</strong> — {s.get('topic_hint_en', s['theme_en'])} "
        f"(<a href='{s['url']}' target='_blank' rel='noopener' style='color:#006859;'>Open source article ↗</a>)</li>"
        for s in sigs_eh
    )

    en_change_html = ""
    if n_en.get("change_available") and n_en.get("change_math"):
        cm_eh = n_en["change_math"]
        r0_eh, r1_eh = cm_eh["rows"][0], cm_eh["rows"][1]
        en_extra = " ".join(x for x in (cm_eh.get("rounding_note", ""), cm_eh.get("revision_note", "")) if x).strip()
        en_extra_h = f"<p style='margin:6px 0 0;font-size:12px;color:#455e69;'>{en_extra}</p>" if en_extra else ""
        en_change_html = (
            f"<div class='sig-box' style='margin-bottom:16px;border-left:4px solid #0b7062;'>"
            f"<strong>{n_en['change_title']}</strong>"
            f"<p style='margin:6px 0;'><strong>{n_en['change_line']}</strong> {n_en['change_reason']}</p>"
            f"<p style='margin:6px 0;'><strong>{n_en['change_meaning_heading']}</strong> {n_en['change_meaning']}</p>"
            f"<details style='margin-top:8px;'><summary style='cursor:pointer;font-weight:700;color:#006859;'>{cm_eh['toggle_label']}</summary>"
            f"<p style='margin:6px 0;'>{cm_eh['intro']}</p>"
            f"<div class='table-wrap'><table><thead><tr><th>Window Role</th><th>Week</th><th style='text-align:right'>Weekly Score</th><th style='text-align:right'>Obstacle Articles</th></tr></thead>"
            f"<tbody><tr><td>{r0_eh['role']}</td><td>{r0_eh['week_label']}</td><td style='text-align:right'>{r0_eh['score_fmt']}</td><td style='text-align:right'>{r0_eh['daru']}</td></tr>"
            f"<tr><td><strong>{r1_eh['role']}</strong></td><td><strong>{r1_eh['week_label']}</strong></td><td style='text-align:right'><strong>{r1_eh['score_fmt']}</strong></td><td style='text-align:right'><strong>{r1_eh['daru']}</strong></td></tr></tbody></table></div>"
            f"<p style='margin:6px 0 0;font-weight:700;'>{cm_eh['formula']}</p>{en_extra_h}</details></div>"
        )
    en_followup_html = ""
    if n_en.get("followup"):
        fu_eh = n_en["followup"]
        en_followup_html = (
            f"<div class='sig-box' style='margin-bottom:12px;border-left:4px solid #102e49;'>"
            f"<strong>{fu_eh['heading']}:</strong> {fu_eh['answer_text']} "
            f"(<a href='../{fu_eh['previous_rel_href']}' style='color:#006859;font-weight:600;'>{fu_eh['link_label']} →</a>)</div>"
        )
    en_next_q_html = ""
    if n_en.get("next_question"):
        nq_eh = n_en["next_question"]
        qp_eh = f"<p style='margin:6px 0;'>{nq_eh['question_text']}</p>" if nq_eh.get("question_text") else ""
        en_next_q_html = (
            f"<div class='sig-box' style='margin-top:16px;background:#fff8e7;border-color:#e5dec6;'>"
            f"<div style='font-size:11.5px;font-weight:700;color:#76520a;text-transform:uppercase;'>{nq_eh['eyebrow']}</div>"
            f"<strong>{nq_eh['heading']}</strong>{qp_eh}"
            f"<p style='margin:4px 0 8px;color:#455e69;'>{nq_eh['schedule_line']}</p>"
            f"<details><summary style='cursor:pointer;font-weight:700;color:#006859;'>{nq_eh['try_zero_toggle']}</summary>"
            f"<p style='margin:6px 0 0;'>{nq_eh['try_zero_body']}</p></details></div>"
        )

    html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>VN-DARU — Automated Weekly Data Bulletin ({payload['week_start']} to {payload['week_end']})</title>
  <meta name="description" content="Automated weekly data bulletin for ISO week {payload['week_start']} to {payload['week_end']} of the Vietnam Digital-Asset Regulatory Uncertainty Index (VN-DARU, CC BY 4.0)." />
  <link rel="canonical" href="{site_base}reports/VN_DARU_Weekly_Report_Latest_EN.html" />
  <link rel="alternate" type="application/atom+xml" title="VN-DARU — Weekly Data Bulletin (Atom)" href="{site_base}feed.xml" />
  <style>
    body {{ font-family: "Segoe UI", -apple-system, BlinkMacSystemFont, Roboto, Arial, sans-serif; background:#faf9f5; color:#122f48; margin:0; padding:20px; line-height:1.58; }}
    .sheet {{ max-width:980px; margin:0 auto; background:#ffffff; border-radius:8px; overflow:hidden; border:1px solid #c9d7d3; }}
    .banner {{ background:#102e49; color:#ffffff; padding:18px 24px; border-bottom:3px solid #0b7062; }}
    .banner h1 {{ font-size:20px; margin:0 0 4px; line-height:1.35; font-family: Georgia, "Times New Roman", serif; }}
    .banner .sub {{ color:#cbd5e1; font-size:13px; margin-bottom:8px; }}
    .banner .meta {{ font-size:12px; color:#e2e8f0; border-top:1px solid rgba(255,255,255,0.16); padding-top:8px; display:flex; justify-content:space-between; flex-wrap:wrap; gap:8px; }}
    .toolbar {{ background:#e9f3ef; padding:10px 24px; border-bottom:1px solid #c9d7d3; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; font-size:12.5px; color:#122f48; }}
    .btn {{ display:inline-block; padding:6px 12px; border-radius:5px; font-size:12px; font-weight:600; text-decoration:none; cursor:pointer; border:1px solid #b7ccc5; background:#fff; color:#122f48; }}
    .btn-primary {{ background:#006859; color:#fff; border-color:#006859; }}
    .content {{ padding:20px 24px; }}
    .disclosure {{ background:#fffbeb; border:1px solid #fde68a; border-left:4px solid #d97706; padding:10px 14px; border-radius:6px; font-size:12.5px; color:#78350f; margin-bottom:16px; }}
    .lead-box {{ background:#e9f3ef; border-left:4px solid #0b7062; padding:12px 16px; border-radius:6px; font-size:14.2px; color:#102e49; margin-bottom:16px; font-weight:500; }}
    .kpis {{ display:grid; grid-template-columns:repeat(3,1fr); gap:12px; margin-bottom:18px; }}
    @media (max-width:760px) {{ .kpis {{ grid-template-columns:1fr; }} body {{ padding:10px; }} }}
    .kpi {{ background:#f8faf9; border:1px solid #d7e3df; border-top:3px solid #102e49; border-radius:6px; padding:11px 14px; }}
    .kpi .lbl {{ font-size:11.5px; font-weight:700; color:#455e69; }}
    .kpi .val {{ font-size:22px; font-weight:800; color:#102e49; margin:3px 0; font-variant-numeric:tabular-nums; }}
    .kpi .sub {{ font-size:11.5px; color:#455e69; }}
    .sec-head {{ background:#f1f5f4; color:#102e49; border-left:4px solid #0b7062; padding:7px 12px; font-size:13px; font-weight:700; margin:18px 0 10px; }}
    .prose p {{ margin:0 0 10px; font-size:13.4px; text-align:left; }}
    .sig-box {{ background:#f8fafc; border:1px solid #e2e8f0; border-radius:6px; padding:12px 16px; margin-top:14px; font-size:12.8px; }}
    .sig-box ul {{ margin:6px 0 0 18px; padding:0; }}
    .sig-box li {{ margin-bottom:5px; }}
    .table-wrap {{ overflow-x:auto; }}
    table {{ width:100%; border-collapse:collapse; font-size:12.6px; margin-top:8px; font-variant-numeric:tabular-nums; }}
    th, td {{ border-bottom:1px solid #e2e8f0; padding:7px 9px; text-align:left; }}
    th {{ background:#f1f5f4; font-weight:700; color:#334155; }}
    .disclaimer {{ margin-top:20px; padding-top:12px; border-top:1px solid #cbd5e1; font-size:11.8px; color:#64748b; }}
    @media print {{ body {{ background:#fff; padding:0; }} .toolbar {{ display:none; }} .sheet {{ border:none; }} }}
  </style>
</head>
<body>
  <div class="sheet">
    <div class="banner">
      <h1>VN-DARU: Automated Weekly Data Bulletin ({payload['week_start']} to {payload['week_end']} · Mon {payload['closing_monday_cycle']})</h1>
      <div class="sub">Fixed Research Release v2.3.5 (Release DOI: 10.5281/zenodo.24855725 • Concept DOI: 10.5281/zenodo.24855724) — English Edition</div>
      <div class="meta">
        <span><strong>Dataset Co-Authors:</strong> Huynh Tan Toi (0009-0008-2542-6645) &amp; Tran Thi My Huong (0009-0000-8579-680X, Corresponding Author)</span>
        <span><strong>Built:</strong> {payload['generated_at_ict']} ({payload['run_origin']})</span>
      </div>
    </div>
    <div class="toolbar">
      <div>{payload['schedule_note_en']}</div>
      <div>
        <a class="btn" href="../index.html?lang=en">← Back to VN-DARU Home</a>
        <a class="btn" href="VN_DARU_Weekly_Report_Latest.html">Tiếng Việt ↗</a>
        <a class="btn btn-primary" href="VN_DARU_Weekly_Report_Latest_EN.pdf" download>↓ Download PDF (2 pages, EN)</a>
        <button class="btn" onclick="window.print()">Print / Save PDF</button>
      </div>
    </div>
    <div class="content">
      <div class="disclosure">
        <strong>{payload['automation_disclosure_en']}</strong>
      </div>

      <div class="lead-box">{n_en['lead_brief']}</div>
      {en_followup_html}
      {en_change_html}

      <div class="kpis">
        <div class="kpi">
          <div class="lbl">13-Week Weekly Mean (vs. 100 Baseline)</div>
          <div class="val">{fmt_num_en(m['ma13_daru'])}</div>
          {f"<div class='sub' style='font-weight:700;color:#102e49;margin-bottom:3px;'>{n_en['change_line']}</div>" if n_en.get("change_line") else ""}
          <div class="sub">13-week pooled rate index: <strong>{fmt_num_en(m['pooled13_daru'])}</strong> (n = {m['n_daru_13w']}; 95% Jeffreys: [{fmt_num_en(m['ci13_lo'])}, {fmt_num_en(m['ci13_hi'])}])</div>
        </div>
        <div class="kpi" style="border-top-color:#0b7062;">
          <div class="lbl">Single-Week Reading ({payload['week_start']} to {payload['week_end']})</div>
          <div class="val" style="color:#0b7062;">{fmt_num_en(m['vn_daru'])}</div>
          <div class="sub">{m['n_daru_stories']} labeled uncertainty / {m['n_dara_stories']} policy articles • 95% Jeffreys: [{fmt_num_en(m['ci95_lo'])}, {fmt_num_en(m['ci95_hi'])}]</div>
        </div>
        <div class="kpi" style="border-top-color:#b65026;">
          <div class="lbl">{m['total_questions']} Tracked Legal Questions</div>
          <div class="val" style="color:#b65026;">{m['open_questions']} / {m['total_questions']} <span style="font-size:13px;font-weight:600;">OPEN</span></div>
          <div class="sub">Reviewed {rev_en}: {m['resolved_questions']} resolved • Open: {', '.join(m['open_question_ids'])}</div>
        </div>
      </div>

      <div class="sec-head">1. PRIMARY INDEX &amp; TOPIC SUB-INDEX READOUT</div>
      <div class="prose">
        <p>{n_en['p1_exec']}</p>
        <p>{n_en['p2_sub_and_ledger']}</p>
      </div>

      {f"<div class='sig-box'><strong>{sig_title_eh} ({payload['week_start']} to {payload['week_end']} — model index membership separated from URL slug topic hints):</strong><ul>{sig_html}</ul></div>" if sig_html else ""}

      <div class="sec-head">2. EXCLUDED FOREIGN COVERAGE, {m['total_questions']} TRACKED LEGAL QUESTIONS &amp; MODEL LIMITS</div>
      <div class="prose">
        <p>{n_en['p3_regime_context']}</p>
        <p>{n_en['p4_method_guard']}</p>
      </div>

      <div class="sec-head">3. 10-NEWSPAPER WEEKLY ARTICLE COUNTS ({payload['week_start']} TO {payload['week_end']})</div>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>National Newspaper</th>
              <th style="text-align:right">Raw XML Sitemap URLs</th>
              <th style="text-align:right">Policy-Attention Stories DARA (n)</th>
              <th style="text-align:right">Labeled Uncertainty Stories DARU (n)</th>
            </tr>
          </thead>
          <tbody>
            {rows_html}
          </tbody>
        </table>
      </div>

      {en_next_q_html}

      <div class="disclaimer">
        <p style="margin:0;">{payload['disclaimer_en']}</p>
      </div>
    </div>
  </div>
</body>
</html>
"""
    with open(out_html, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(ln.rstrip() for ln in html_doc.splitlines()) + "\n")


def write_pdf_report(payload: dict[str, Any], out_pdf: str) -> None:
    plt.rcParams["pdf.fonttype"] = 42
    plt.rcParams["ps.fonttype"] = 42
    plt.rcParams["font.sans-serif"] = ["DejaVu Sans", "Arial", "Liberation Sans"]
    plt.rcParams["axes.unicode_minus"] = False

    m = payload["metrics"]
    t52 = payload["tail52"]
    n_vi = payload["narrative"]["vi"]
    lr = payload["legal_review"]
    wk_range_vi = fmt_week_natural_vi(payload["week_start"], payload["week_end"], include_year=True)
    rev_vi = fmt_date_natural_vi(lr["reviewed_date"]) if lr["verified"] and lr["reviewed_date"] else "chưa xác minh"

    def _wrap(s: str, width: int = 110) -> str:
        return "\n".join(textwrap.wrap(s, width=width))

    with PdfPages(out_pdf) as pdf:
        # PAGE 1
        fig1 = plt.figure(figsize=(8.27, 11.69), dpi=300)
        fig1.patch.set_facecolor("white")

        ax_ban = fig1.add_axes([0.04, 0.892, 0.92, 0.082])
        ax_ban.set_facecolor("#102e49")
        ax_ban.set_xticks([])
        ax_ban.set_yticks([])
        for sp in ax_ban.spines.values():
            sp.set_visible(False)
        eyebrow_pdf = (n_vi.get("eyebrow_line") or n_vi["date_status_line"]).upper()
        ax_ban.text(
            0.02,
            0.76,
            f"VN-DARU  ·  {eyebrow_pdf}",
            color="#6edac4",
            fontsize=7.3,
            fontweight="bold",
            transform=ax_ban.transAxes,
        )
        ax_ban.text(
            0.02,
            0.42,
            n_vi["headline"],
            color="white",
            fontsize=10.5,
            fontweight="bold",
            transform=ax_ban.transAxes,
        )
        ax_ban.text(
            0.02,
            0.13,
            "Nguồn dữ liệu: Huỳnh Tấn Tới và Trần Thị Mỹ Hướng (Tác giả liên hệ)  ·  DOI v2.3.5: 10.5281/zenodo.24855725",
            color="#cbd5e1",
            fontsize=6.5,
            transform=ax_ban.transAxes,
        )

        kpi_specs = [
            (
                "VN-DARU TRUNG BÌNH 13 TUẦN",
                f"{fmt_num_vi(m['ma13_daru'])} điểm",
                f"Điểm gộp 13 tuần: {fmt_num_vi(m['pooled13_daru'])} (khoảng 95%: {fmt_num_vi(m['ci13_lo'])}–{fmt_num_vi(m['ci13_hi'])})",
                "#102e49",
            ),
            (
                f"TUẦN {wk_range_vi}",
                f"{fmt_num_vi(m['vn_daru'])} điểm",
                f"{m['n_dara_stories']} bài về chính sách · {m['n_daru_stories']} bài nêu điểm chưa rõ",
                "#006859",
            ),
            (
                f"CÂU HỎI PHÁP LÝ (RÀ SOÁT {rev_vi})",
                f"{m['open_questions']} / {m['total_questions']} cần làm rõ",
                f"Mã mở: {', '.join(m['open_question_ids']) or '—'}",
                "#b65026",
            ),
        ]
        for idx_k, (klbl, kval, ksub, kcol) in enumerate(kpi_specs):
            x0 = 0.04 + idx_k * 0.312
            ax_k = fig1.add_axes([x0, 0.812, 0.296, 0.066])
            ax_k.set_facecolor("#f8faf9")
            ax_k.set_xticks([])
            ax_k.set_yticks([])
            for side, sp in ax_k.spines.items():
                sp.set_color(kcol if side == "top" else "#cbd5e1")
                sp.set_linewidth(2.0 if side == "top" else 0.7)
            ax_k.text(0.04, 0.76, klbl, color="#455e69", fontsize=6.2, fontweight="bold", transform=ax_k.transAxes)
            ax_k.text(0.04, 0.36, kval, color=kcol, fontsize=11.4, fontweight="bold", transform=ax_k.transAxes)
            ax_k.text(0.04, 0.09, ksub, color="#334155", fontsize=5.8, transform=ax_k.transAxes)

        ax_ts = fig1.add_axes([0.075, 0.558, 0.875, 0.215])
        x_idx = np.arange(len(t52["weeks"]))
        daru_arr = np.array(t52["daru"], dtype=float)
        dara_arr = np.array(t52["dara"], dtype=float)
        ma13_arr = pd.Series(daru_arr).rolling(13, min_periods=1).mean().values
        ax_ts.fill_between(x_idx, t52["ci_lo"], t52["ci_hi"], color="#99f6e4", alpha=0.35, label="Khoảng 95% từng tuần")
        ax_ts.bar(x_idx, daru_arr, color="#14766b", alpha=0.58, width=0.72, label="VN-DARU từng tuần")
        ax_ts.plot(x_idx, ma13_arr, color="#102e49", lw=1.9, label="VN-DARU trung bình 13 tuần")
        ax_ts.plot(x_idx, pd.Series(dara_arr).rolling(13, min_periods=1).mean().values, color="#d97706", lw=1.35, ls="--", label="VN-DARA trung bình 13 tuần")
        ax_ts.axhline(100.0, color="#dc2626", lw=0.9, ls=":", label="Mức gốc 100 điểm")
        step_x = max(1, len(x_idx) // 7)
        ticks_x = [i for i in x_idx[::step_x] if (len(x_idx) - 1 - i) >= 5]
        if len(x_idx) > 0:
            ticks_x.append(int(x_idx[-1]))
        tick_lbls = [
            fmt_date_natural_vi((dt.date.fromisoformat(t52["weeks"][i]) + dt.timedelta(days=6)).isoformat())
            for i in ticks_x
        ]
        ax_ts.set_xticks(ticks_x)
        ax_ts.set_xticklabels(tick_lbls, fontsize=6.4)
        ax_ts.tick_params(axis="y", labelsize=7.0)
        ax_ts.set_ylabel("Điểm (mức gốc = 100)", fontsize=7.2)
        ax_ts.set_title(
            f"Diễn biến 52 tuần gần nhất (đến hết ngày {fmt_date_natural_vi(payload['week_end'])})",
            loc="left",
            fontsize=7.6,
            fontweight="bold",
        )
        ax_ts.legend(loc="upper right", fontsize=6.2, frameon=True, ncol=2)
        ax_ts.spines["top"].set_visible(False)
        ax_ts.spines["right"].set_visible(False)

        ax_txt1 = fig1.add_axes([0.04, 0.055, 0.92, 0.468])
        ax_txt1.axis("off")
        legal_body_pdf = n_vi["legal_why_para"] + (f" {n_vi['legal_example_para']}" if n_vi.get("legal_example_para") else "")
        sections_p1 = [
            ("GHI CHÚ VỀ BẢN TIN TỰ ĐỘNG", DISCLOSURE_VI),
            ("TUẦN NÀY CÓ GÌ ĐÁNG CHÚ Ý?", f"{n_vi['week_story_para']} {n_vi['four_week_para']}"),
            (n_vi["legal_why_heading"].upper(), legal_body_pdf),
            ("TIN QUỐC TẾ VÀ CÂU HỎI PHÁP LÝ", f"{n_vi['foreign_news_note']} {n_vi['legal_status_note']}"),
            ("SỐ LIỆU CÓ THỂ SAI Ở ĐÂU?", n_vi["p4_method_guard"]),
        ]
        y_cur = 0.99
        for sec_t, body_s in sections_p1:
            ax_txt1.text(0.0, y_cur, sec_t, color="#102e49", fontsize=7.6, fontweight="bold", va="top", transform=ax_txt1.transAxes)
            y_cur -= 0.036
            wrapped = _wrap(body_s, 111)
            ax_txt1.text(0.0, y_cur, wrapped, color="#1e293b", fontsize=7.0, va="top", linespacing=1.24, transform=ax_txt1.transAxes)
            y_cur -= 0.031 * (wrapped.count("\n") + 1.8)

        fig1.text(
            0.5,
            0.022,
            "Trang 1 / 2  ·  VN-DARU v2.3.5 (DOI: 10.5281/zenodo.24855725)  ·  Huỳnh Tấn Tới và Trần Thị Mỹ Hướng",
            ha="center",
            color="#475569",
            fontsize=6.6,
        )
        pdf.savefig(fig1)
        plt.close(fig1)

        # PAGE 2
        fig2 = plt.figure(figsize=(8.27, 11.69), dpi=300)
        fig2.patch.set_facecolor("white")

        ax_p2 = fig2.add_axes([0.04, 0.055, 0.92, 0.905])
        ax_p2.axis("off")

        ax_p2.text(
            0.0,
            0.992,
            f"BỐN NHÓM CHỦ ĐỀ (TUẦN {wk_range_vi} VÀ TRUNG BÌNH 13 TUẦN)",
            color="#102e49",
            fontsize=8.2,
            fontweight="bold",
            va="top",
            transform=ax_p2.transAxes,
        )
        topic_tbl_data = [["Nhóm chủ đề", "Điểm tuần", "Trung bình 13 tuần"]]
        for tr in n_vi.get("topic_rows", []):
            topic_tbl_data.append([tr["label_vi"], fmt_num_vi(tr["week_score"]), fmt_num_vi(tr["ma13_score"])])
        tbl_top = ax_p2.table(
            cellText=topic_tbl_data[1:],
            colLabels=topic_tbl_data[0],
            colWidths=[0.62, 0.19, 0.19],
            bbox=[0.0, 0.825, 1.0, 0.145],
            cellLoc="center",
        )
        tbl_top.auto_set_font_size(False)
        tbl_top.set_fontsize(7.1)
        for (r_i, c_i), cell in tbl_top.get_celld().items():
            cell.set_edgecolor("#cbd5e1")
            if r_i == 0:
                cell.set_facecolor("#102e49")
                cell.get_text().set_color("white")
                cell.get_text().set_weight("bold")
            else:
                cell.set_facecolor("#f8fafc" if r_i % 2 == 1 else "white")
                if c_i == 0:
                    cell.get_text().set_ha("left")
                    cell.PAD = 0.03

        ax_p2.text(
            0.0,
            0.790,
            f"SỐ BÀI CỦA TỪNG BÁO ({wk_range_vi})",
            color="#102e49",
            fontsize=8.2,
            fontweight="bold",
            va="top",
            transform=ax_p2.transAxes,
        )
        tbl_data = [["Mã", "Báo", "Đường dẫn sơ đồ trang", "Bài về chính sách", "Bài nêu điểm chưa rõ"]]
        for o in payload["outlets"]:
            tbl_data.append([o["code"], o["name_vi"], fmt_int_vi(o["tot_raw"]), str(o["dara"]), str(o["daru"])])

        tbl = ax_p2.table(
            cellText=tbl_data[1:],
            colLabels=tbl_data[0],
            colWidths=[0.13, 0.31, 0.22, 0.17, 0.17],
            bbox=[0.0, 0.515, 1.0, 0.252],
            cellLoc="center",
        )
        tbl.auto_set_font_size(False)
        tbl.set_fontsize(6.95)
        for (r_i, c_i), cell in tbl.get_celld().items():
            cell.set_edgecolor("#cbd5e1")
            if r_i == 0:
                cell.set_facecolor("#102e49")
                cell.get_text().set_color("white")
                cell.get_text().set_weight("bold")
            else:
                cell.set_facecolor("#f8fafc" if r_i % 2 == 1 else "white")
                if c_i == 1:
                    cell.get_text().set_ha("left")
                    cell.PAD = 0.03

        all_sigs_pdf = payload.get("week_signals", [])
        tot_reg_pdf = int((payload.get("week_signals_meta") or {}).get("total_week_reg_candidates", len(all_sigs_pdf)))
        sigs = all_sigs_pdf[:5]
        sig_head_pdf = "MỘT SỐ BÀI ĐỂ ĐỐI CHIẾU" if len(sigs) < tot_reg_pdf else "BÀI BÁO ĐỂ ĐỐI CHIẾU"
        if sigs:
            sig_lines = []
            for s in sigs:
                st_txt = str(s.get("index_status_vi", s["category_vi"])).rstrip(".")
                sig_lines.append(f"• {s['outlet_vi']} · {fmt_date_natural_vi(s['pub_date'])} · {st_txt}.")
            sig_body = "\n".join(sig_lines)
        else:
            sig_body = "Tuần này không có bài báo nào trong danh sách đối chiếu."

        close_vi_pdf = fmt_date_natural_vi(payload["closing_monday_cycle"])
        y2 = 0.478
        for idx_s2, (sec_t, body_s) in enumerate([
            (sig_head_pdf, sig_body),
            ("LỜI CHIA SẺ MẪU", n_vi["share_draft"]),
            ("THÔNG TIN BẢN TIN VÀ LƯU Ý", f"Kỳ công bố: {close_vi_pdf} · Tạo lúc {payload['generated_at_ict']}. {DISCLAIMER_VI}"),
        ]):
            ax_p2.text(0.0, y2, sec_t, color="#102e49", fontsize=7.6, fontweight="bold", va="top", transform=ax_p2.transAxes)
            y2 -= 0.024
            wrapped2 = "\n".join(_wrap(ln, 111) for ln in body_s.split("\n")) if idx_s2 == 0 else _wrap(body_s, 111)
            ax_p2.text(0.0, y2, wrapped2, color="#1e293b", fontsize=6.9, va="top", linespacing=1.20, transform=ax_p2.transAxes)
            y2 -= 0.0185 * (wrapped2.count("\n") + 1.9)

        fig2.text(
            0.5,
            0.022,
            f"Trang 2 / 2  ·  https://vhm43564h.github.io/VN-DARU-2/ban-tin/{payload['week_start']}/  ·  CC BY 4.0",
            ha="center",
            color="#475569",
            fontsize=6.6,
        )
        pdf.savefig(fig2)
        plt.close(fig2)


def write_english_pdf_report(payload: dict[str, Any], out_pdf: str) -> None:
    plt.rcParams["pdf.fonttype"] = 42
    plt.rcParams["ps.fonttype"] = 42
    plt.rcParams["font.sans-serif"] = ["DejaVu Sans", "Arial", "Liberation Sans"]
    plt.rcParams["axes.unicode_minus"] = False

    m = payload["metrics"]
    t52 = payload["tail52"]
    n_en = payload["narrative"]["en"]
    lr = payload["legal_review"]
    rev_en = lr["reviewed_date"] if lr["verified"] and lr["reviewed_date"] else "unverified"

    def _wrap(s: str, width: int = 113) -> str:
        return "\n".join(textwrap.wrap(s, width=width))

    with PdfPages(out_pdf) as pdf:
        fig1 = plt.figure(figsize=(8.27, 11.69), dpi=300)
        fig1.patch.set_facecolor("white")

        ax_ban = fig1.add_axes([0.04, 0.895, 0.92, 0.080])
        ax_ban.set_facecolor("#102e49")
        ax_ban.set_xticks([])
        ax_ban.set_yticks([])
        for sp in ax_ban.spines.values():
            sp.set_visible(False)
        ax_ban.text(
            0.02,
            0.77,
            f"VN-DARU OPEN DATA (v2.3.5)  •  ENGLISH EDITION  •  WEEK OF {payload['week_start']} TO {payload['week_end']}",
            color="#6edac4",
            fontsize=7.4,
            fontweight="bold",
            transform=ax_ban.transAxes,
        )
        ax_ban.text(
            0.02,
            0.43,
            "Automated Weekly Data Bulletin (Deterministic Template — Separate from Signed Notes)",
            color="white",
            fontsize=10.1,
            fontweight="bold",
            transform=ax_ban.transAxes,
        )
        ax_ban.text(
            0.02,
            0.13,
            f"Co-Authors: Huynh Tan Toi & Tran Thi My Huong  •  DOI: 10.5281/zenodo.24855725  •  Built: {payload['generated_at_ict']}",
            color="#cbd5e1",
            fontsize=6.3,
            transform=ax_ban.transAxes,
        )

        kpi_specs = [
            (
                "13-WEEK WEEKLY MEAN (BASE=100)",
                f"{fmt_num_en(m['ma13_daru'])}",
                f"Pooled 13W: {fmt_num_en(m['pooled13_daru'])} [{fmt_num_en(m['ci13_lo'])}, {fmt_num_en(m['ci13_hi'])}] (n={m['n_daru_13w']})",
                "#102e49",
            ),
            (
                "SINGLE WEEK",
                f"{fmt_num_en(m['vn_daru'])}",
                f"n={m['n_daru_stories']} DARU / {m['n_dara_stories']} policy [{fmt_num_en(m['ci95_lo'])}, {fmt_num_en(m['ci95_hi'])}]",
                "#006859",
            ),
            (
                f"{m['total_questions']} LEGAL QUESTIONS ({rev_en})",
                f"{m['open_questions']} / {m['total_questions']}",
                f"Open: {', '.join(m['open_question_ids'])}",
                "#b65026",
            ),
        ]
        for idx_k, (klbl, kval, ksub, kcol) in enumerate(kpi_specs):
            x0 = 0.04 + idx_k * 0.312
            ax_k = fig1.add_axes([x0, 0.818, 0.296, 0.064])
            ax_k.set_facecolor("#f8faf9")
            ax_k.set_xticks([])
            ax_k.set_yticks([])
            for side, sp in ax_k.spines.items():
                sp.set_color(kcol if side == "top" else "#cbd5e1")
                sp.set_linewidth(2.0 if side == "top" else 0.7)
            ax_k.text(0.04, 0.76, klbl, color="#455e69", fontsize=6.3, fontweight="bold", transform=ax_k.transAxes)
            ax_k.text(0.04, 0.36, kval, color=kcol, fontsize=12.0, fontweight="bold", transform=ax_k.transAxes)
            ax_k.text(0.04, 0.09, ksub, color="#334155", fontsize=5.9, transform=ax_k.transAxes)

        ax_ts = fig1.add_axes([0.075, 0.565, 0.875, 0.220])
        x_idx = np.arange(len(t52["weeks"]))
        daru_arr = np.array(t52["daru"], dtype=float)
        dara_arr = np.array(t52["dara"], dtype=float)
        ma13_arr = pd.Series(daru_arr).rolling(13, min_periods=1).mean().values
        ax_ts.fill_between(x_idx, t52["ci_lo"], t52["ci_hi"], color="#99f6e4", alpha=0.35, label="Single-week 95% Jeffreys interval")
        ax_ts.bar(x_idx, daru_arr, color="#14766b", alpha=0.58, width=0.72, label="Weekly VN-DARU")
        ax_ts.plot(x_idx, ma13_arr, color="#102e49", lw=1.9, label="VN-DARU (13W weekly mean)")
        ax_ts.plot(x_idx, pd.Series(dara_arr).rolling(13, min_periods=1).mean().values, color="#d97706", lw=1.35, ls="--", label="VN-DARA (13W weekly mean)")
        ax_ts.axhline(100.0, color="#dc2626", lw=0.9, ls=":")
        step_x = max(1, len(x_idx) // 7)
        ticks_x = [i for i in x_idx[::step_x] if (len(x_idx) - 1 - i) >= 5]
        if len(x_idx) > 0:
            ticks_x.append(int(x_idx[-1]))
        tick_lbls = [
            "Mon " + (dt.date.fromisoformat(t52["weeks"][i]) + dt.timedelta(days=7)).isoformat()
            if i == int(x_idx[-1])
            else (dt.date.fromisoformat(t52["weeks"][i]) + dt.timedelta(days=7)).isoformat()
            for i in ticks_x
        ]
        ax_ts.set_xticks(ticks_x)
        ax_ts.set_xticklabels(tick_lbls, fontsize=6.5)
        ax_ts.tick_params(axis="y", labelsize=7.0)
        ax_ts.set_ylabel("Index (Baseline = 100)", fontsize=7.4)
        ax_ts.set_title(
            f"Trailing 52 ISO Weeks (plotted by Monday 08:00 ICT closing cycle; Mon {payload['closing_monday_cycle']} closes {payload['week_start']} to {payload['week_end']})",
            loc="left",
            fontsize=7.6,
            fontweight="bold",
        )
        ax_ts.legend(loc="upper right", fontsize=6.4, frameon=True, ncol=2)
        ax_ts.spines["top"].set_visible(False)
        ax_ts.spines["right"].set_visible(False)

        ax_txt1 = fig1.add_axes([0.04, 0.055, 0.92, 0.472])
        ax_txt1.axis("off")
        y_cur = 0.99
        for sec_t, body_s in [
            ("AUTOMATED DATA BULLETIN DISCLOSURE", payload["automation_disclosure_en"]),
            ("QUICK SUMMARY", n_en["lead_brief"]),
            ("1. PRIMARY INDEX READOUT (13-WEEK & SINGLE-WEEK)", n_en["p1_exec"]),
        ]:
            ax_txt1.text(0.0, y_cur, sec_t, color="#102e49", fontsize=7.6, fontweight="bold", va="top", transform=ax_txt1.transAxes)
            y_cur -= 0.034
            wrapped = _wrap(body_s, 113)
            ax_txt1.text(0.0, y_cur, wrapped, color="#1e293b", fontsize=6.9, va="top", linespacing=1.22, transform=ax_txt1.transAxes)
            y_cur -= 0.030 * (wrapped.count("\n") + 1.8)

        fig1.text(
            0.5,
            0.022,
            "Page 1 / 2  •  VN-DARU v2.3.5 (DOI: 10.5281/zenodo.24855725)  •  English Edition  •  Automated data bulletin; not investment or legal advice",
            ha="center",
            color="#64748b",
            fontsize=6.5,
        )
        pdf.savefig(fig1)
        plt.close(fig1)

        # PAGE 2
        fig2 = plt.figure(figsize=(8.27, 11.69), dpi=300)
        fig2.patch.set_facecolor("white")

        ax_p2 = fig2.add_axes([0.04, 0.055, 0.92, 0.905])
        ax_p2.axis("off")
        ax_p2.text(
            0.0,
            0.992,
            "2. TOPIC SUB-INDEX READINGS (MONTHLY/QUARTERLY AGGREGATION RECOMMENDED)",
            color="#102e49",
            fontsize=7.8,
            fontweight="bold",
            va="top",
            transform=ax_p2.transAxes,
        )
        wrapped_s2 = _wrap(n_en["p2_sub_and_ledger"], 113)
        ax_p2.text(
            0.0,
            0.967,
            wrapped_s2,
            color="#1e293b",
            fontsize=7.0,
            va="top",
            linespacing=1.22,
            transform=ax_p2.transAxes,
        )
        ax_p2.text(
            0.0,
            0.880,
            f"3. 10-NEWSPAPER WEEKLY ARTICLE COUNTS ({payload['week_start']} TO {payload['week_end']})",
            color="#102e49",
            fontsize=8.2,
            fontweight="bold",
            va="top",
            transform=ax_p2.transAxes,
        )

        tbl_data = [["Code", "National Newspaper (English Title)", "Raw Sitemap URLs", "Policy DARA (n)", "Labeled DARU (n)"]]
        for o in payload["outlets"]:
            tbl_data.append([o["code"], o["name_en"], fmt_int_en(o["tot_raw"]), str(o["dara"]), str(o["daru"])])

        tbl = ax_p2.table(
            cellText=tbl_data[1:],
            colLabels=tbl_data[0],
            colWidths=[0.14, 0.40, 0.16, 0.15, 0.15],
            bbox=[0.0, 0.602, 1.0, 0.252],
            cellLoc="center",
        )
        tbl.auto_set_font_size(False)
        tbl.set_fontsize(7.1)
        for (r_i, c_i), cell in tbl.get_celld().items():
            cell.set_edgecolor("#cbd5e1")
            if r_i == 0:
                cell.set_facecolor("#102e49")
                cell.get_text().set_color("white")
                cell.get_text().set_weight("bold")
            else:
                cell.set_facecolor("#f8fafc" if r_i % 2 == 1 else "white")
                if c_i == 1:
                    cell.get_text().set_ha("left")
                    cell.PAD = 0.03

        y2 = 0.562
        for sec_t, body_s in [
            (f"4. EXCLUDED FOREIGN COVERAGE & {m['total_questions']} TRACKED LEGAL QUESTIONS", n_en["p3_regime_context"]),
            ("5. CLASSIFIER VALIDATION LIMITS & DATA VERSION STATUS", n_en["p4_method_guard"]),
            ("DISCLAIMER", payload["disclaimer_en"]),
        ]:
            ax_p2.text(0.0, y2, sec_t, color="#102e49", fontsize=7.8, fontweight="bold", va="top", transform=ax_p2.transAxes)
            y2 -= 0.025
            wrapped2 = _wrap(body_s, 113)
            ax_p2.text(0.0, y2, wrapped2, color="#1e293b", fontsize=7.1, va="top", linespacing=1.25, transform=ax_p2.transAxes)
            y2 -= 0.020 * (wrapped2.count("\n") + 2.0)

        fig2.text(
            0.5,
            0.022,
            "Page 2 / 2  •  https://vhm43564h.github.io/VN-DARU-2/?lang=en  •  Release DOI: 10.5281/zenodo.24855725  •  Concept DOI: 10.5281/zenodo.24855724",
            ha="center",
            color="#64748b",
            fontsize=6.5,
        )
        pdf.savefig(fig2)
        plt.close(fig2)


def _write_archive_safely(payload: dict[str, Any], arch_dir: str, is_en: bool) -> str:
    """
    Never overwrites an existing erratum-locked or already-published historical archive report.
    If `VN_DARU_Report_<week>[_EN].md` already exists:
      - If it carries `ERRATUM_LOCKED`, preserves existing `_rev1.md` if already issued, or creates `_rev1.md` once.
      - Otherwise, preserves existing archive file intact.
    """
    suffix = "_EN" if is_en else ""
    base_p = os.path.join(arch_dir, f"VN_DARU_Report_{payload['week_start']}{suffix}.md")
    writer = write_english_markdown_report if is_en else write_markdown_report

    if not os.path.isfile(base_p):
        writer(payload, base_p)
        return base_p

    existing_txt = Path(base_p).read_text(encoding="utf-8")
    if "ERRATUM_LOCKED" in existing_txt:
        rev_p = os.path.join(arch_dir, f"VN_DARU_Report_{payload['week_start']}{suffix}_rev1.md")
        if not os.path.isfile(rev_p):
            writer(payload, rev_p)
        return rev_p

    return base_p


def save_period_snapshot(
    repo_root: str,
    payload: dict[str, Any],
    prior_disk_snap: dict[str, Any] | None = None,
) -> str:
    """
    Saves a per-period JSON snapshot (`docs/data/period_snapshots/<week_start>.json`)
    with a deterministic data fingerprint (`data_fingerprint_sha256`) so past bulletins and
    signed Monday Notes never depend solely on `Latest`. Preserves `first_published_ma13_daru`
    from any previously published snapshot for cross-vintage revision detection.
    """
    snap_dir = Path(repo_root) / "docs" / "data" / "period_snapshots"
    snap_dir.mkdir(parents=True, exist_ok=True)
    core_for_hash = {
        "week_start": payload["week_start"],
        "week_end": payload["week_end"],
        "n_total_weeks": payload["n_total_weeks"],
        "metrics": payload["metrics"],
        "outlets": payload["outlets"],
        "legal_review_date": payload["legal_review"].get("reviewed_date"),
    }
    canonical_bytes = json.dumps(core_for_hash, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    data_sha = hashlib.sha256(canonical_bytes).hexdigest()

    snap_obj = dict(payload)
    snap_obj["data_fingerprint_sha256"] = data_sha
    snap_p = snap_dir / f"{payload['week_start']}.json"

    old_snap = prior_disk_snap
    if old_snap is None and snap_p.is_file():
        try:
            old_snap = json.loads(snap_p.read_text(encoding="utf-8"))
        except Exception:
            old_snap = None

    if isinstance(old_snap, dict):
        if old_snap.get("data_fingerprint_sha256") == data_sha and old_snap.get("generated_at_ict"):
            snap_obj["first_recorded_at_ict"] = old_snap.get("first_recorded_at_ict") or old_snap["generated_at_ict"]
        old_first_ma13 = old_snap.get("first_published_ma13_daru", (old_snap.get("metrics") or {}).get("ma13_daru"))
        if old_first_ma13 is not None:
            snap_obj["first_published_ma13_daru"] = float(old_first_ma13)

    snap_obj.setdefault("first_recorded_at_ict", payload["generated_at_ict"])
    snap_obj.setdefault("first_published_ma13_daru", float(payload["metrics"]["ma13_daru"]))

    snap_p.write_text(json.dumps(snap_obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return data_sha


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate VN-DARU automated weekly data bulletin.")
    parser.add_argument("--preserve-timestamp", action="store_true", help="Keep existing generated_at_ict if data period unchanged")
    args = parser.parse_args()

    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    data_dir = os.path.join(repo_root, "docs", "data")
    rep_dir = os.path.join(repo_root, "docs", "reports")
    arch_dir = os.path.join(rep_dir, "archive")
    os.makedirs(data_dir, exist_ok=True)
    os.makedirs(rep_dir, exist_ok=True)
    os.makedirs(arch_dir, exist_ok=True)

    # Capture pre-existing published snapshots BEFORE rebuilding so cross-vintage revisions are detected reliably
    snap_dir_p = Path(data_dir) / "period_snapshots"
    prior_snaps_on_disk: dict[str, dict[str, Any]] = {}
    if snap_dir_p.is_dir():
        for sp in sorted(snap_dir_p.glob("*.json")):
            try:
                sobj = json.loads(sp.read_text(encoding="utf-8"))
                if isinstance(sobj, dict) and sobj.get("week_start"):
                    prior_snaps_on_disk[str(sobj["week_start"])] = sobj
            except Exception:
                pass

    json_p = os.path.join(data_dir, "vndaru_weekly_report.json")
    preserved_ts = None
    if args.preserve_timestamp and os.path.isfile(json_p):
        try:
            old_rep = json.loads(Path(json_p).read_text(encoding="utf-8"))
            preserved_ts = old_rep.get("generated_at_ict")
        except Exception:
            preserved_ts = None

    n_total_csv = len(pd.read_csv(os.path.join(repo_root, "docs", "downloads", "VN_DARU_Weekly_Index.csv")))
    for hist_idx in range(307, n_total_csv - 1):
        hist_p = build_report_payload(
            repo_root,
            target_week_idx=hist_idx,
            generated_at_ict=preserved_ts,
            prior_published_snapshots=prior_snaps_on_disk,
        )
        save_period_snapshot(repo_root, hist_p, prior_disk_snap=prior_snaps_on_disk.get(hist_p["week_start"]))

    payload = build_report_payload(
        repo_root,
        generated_at_ict=preserved_ts,
        prior_published_snapshots=prior_snaps_on_disk,
    )
    if payload.get("next_week_question") and load_recorded_question(repo_root, payload["week_start"]) is None:
        save_recorded_question(repo_root, payload["next_week_question"])
    data_sha = save_period_snapshot(repo_root, payload, prior_disk_snap=prior_snaps_on_disk.get(payload["week_start"]))
    payload["data_fingerprint_sha256"] = data_sha

    ics_p = os.path.join(data_dir, "vn-daru-monday-reminder.ics")
    ics_txt = render_monday_reminder_ics(
        next_scheduled_monday=payload["next_scheduled_monday"],
        site_base_url=payload["site_base_url"],
        dtstamp_utc=f"{payload['closing_monday_cycle'].replace('-', '')}T010000Z",
    )
    with open(ics_p, "w", encoding="utf-8", newline="") as f_ics:
        f_ics.write(ics_txt)

    js_p = os.path.join(data_dir, "vndaru_weekly_report.js")
    with open(json_p, "w", encoding="utf-8", newline="\n") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
        f.write("\n")
    with open(js_p, "w", encoding="utf-8", newline="\n") as f:
        f.write("window.VNDARU_WEEKLY_REPORT = ")
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
        f.write(";\n")

    md_latest = os.path.join(rep_dir, "VN_DARU_Weekly_Report_Latest.md")
    md_latest_en = os.path.join(rep_dir, "VN_DARU_Weekly_Report_Latest_EN.md")
    html_latest = os.path.join(rep_dir, "VN_DARU_Weekly_Report_Latest.html")
    html_latest_en = os.path.join(rep_dir, "VN_DARU_Weekly_Report_Latest_EN.html")
    pdf_latest = os.path.join(rep_dir, "VN_DARU_Weekly_Report_Latest.pdf")
    pdf_latest_en = os.path.join(rep_dir, "VN_DARU_Weekly_Report_Latest_EN.pdf")

    write_markdown_report(payload, md_latest)
    write_english_markdown_report(payload, md_latest_en)
    arch_vi_out = _write_archive_safely(payload, arch_dir, is_en=False)
    _write_archive_safely(payload, arch_dir, is_en=True)
    write_html_report(payload, html_latest)
    write_english_html_report(payload, html_latest_en)
    write_pdf_report(payload, pdf_latest)
    write_english_pdf_report(payload, pdf_latest_en)

    m = payload["metrics"]
    print(
        f"[OK] Generated Automated Weekly Data Bulletin ({payload['week_start']} to {payload['week_end']}): "
        f"13W-Mean={m['ma13_daru']:.2f}, 13W-Pooled={m['pooled13_daru']:.2f} [{m['ci13_lo']:.2f}, {m['ci13_hi']:.2f}] "
        f"(n={m['n_daru_13w']}), Single-Week={m['vn_daru']:.2f} (n={m['n_daru_stories']}), "
        f"OpenQ={m['open_questions']}/{m['total_questions']} ({','.join(m['open_question_ids'])}) -> {html_latest} (archive: {os.path.basename(arch_vi_out)})"
    )


if __name__ == "__main__":
    main()
