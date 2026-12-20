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
     differences (`recent_4w` vs. `prior_4w`, zero percentage increases) in technical metadata.
  4. Reads open legal question IDs (`open_question_ids`) and counts dynamically from the
     validated statutory ledger snapshot approved as of the report period (`review_registry.json`),
     never from hardcoded `Q16` strings or machine run timestamps.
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

from vndaru_stats import (
    compare_value_to_interval,
    compute_13w_summary,
    compute_adjacent_4w_comparison,
    extract_validated_weekly_table,
    fmt_date_vi,
    fmt_int_en,
    fmt_int_vi,
    fmt_num_en,
    fmt_num_vi,
    fmt_week_range_vi,
    jeffreys_bounds_scaled,
    jeffreys_bounds_scaled_raw,
    read_and_validate_ledger,
    resolve_approved_legal_review,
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
    "Khai báo bản tin dữ liệu tự động: Số liệu và câu mô tả dưới đây được kết xuất tự động bằng mẫu câu định sẵn đã kiểm thử "
    "từ tệp dữ liệu và bộ phân loại văn bản, không phải bài nhận định có chữ ký của tác giả. Do số bài theo tuần lẻ rất thưa "
    "(152/308 tuần gốc bằng 0), người đọc nên ưu tiên bình quân 13 tuần hoặc số liệu gộp theo tháng, quý."
)
DISCLOSURE_EN = (
    "Automated data bulletin disclosure: The figures and descriptive sentences below are generated deterministically from the dataset "
    "and text classifier via tested templates, separate from signed author commentary. Because single-week counts are sparse "
    "(152/308 baseline weeks equal zero), readers should rely on 13-week, monthly, or quarterly aggregates."
)
DISCLAIMER_VI = (
    "Miễn trừ trách nhiệm: Quan điểm học thuật trên trang thuộc về các tác giả dữ liệu (Huỳnh Tấn Tới và Trần Thị Mỹ Hướng), "
    "không đại diện cho Agribank hay Trường Đại học Ngân hàng TP. Hồ Chí Minh. Nội dung không phải tư vấn đầu tư hay tư vấn pháp lý. "
    "Dữ liệu và bản tin tự động được cung cấp nguyên trạng và có thể có sai sót phân loại."
)
DISCLAIMER_EN = (
    "Disclaimer: Academic views belong to the dataset authors (Huynh Tan Toi and Tran Thi My Huong) and do not represent Agribank "
    "or the Banking University of Ho Chi Minh City. Nothing herein constitutes investment or legal advice. Data and automated "
    "bulletins are provided as is and may contain classification errors."
)


def classify_story_theme(url: str, row: pd.Series) -> tuple[str, str, str, str]:
    """Returns `(category_vi, category_en, summary_vi, summary_en)` — system topic labels, NEVER verbatim titles."""
    u = str(url).lower()
    is_vn = int(row.get("pred_2_is_vn_reg", 0)) == 1
    is_crime = int(row.get("pred_6_crime_only", 0)) == 1 or any(
        x in u for x in ("lua-dao", "bat-tam-giam", "chiem-doat", "shark-binh")
    )
    is_fgn_geo = any(
        x in u
        for x in (
            "han-quoc",
            "hoa-ky",
            "sec-",
            "fed-",
            "-fed-",
            "mica",
            "chau-au",
            "singapore",
            "hong-kong",
            "nhat-ban",
            "trung-quoc",
        )
    )

    if is_crime:
        return (
            "Vụ việc hình sự / gian lận (đã tách khỏi chỉ số)",
            "Criminal / Fraud Case (Excluded from Index)",
            "Bài viết về điều tra hoặc cảnh báo hành vi lừa đảo liên quan đến tiền ảo không phép",
            "article covering investigation or warnings on unlicensed crypto fraud schemes",
        )
    if is_fgn_geo or not is_vn:
        if "han-quoc" in u and ("rua-tien" in u or "san-nuoc-ngoai" in u):
            return (
                "Tin quốc tế (Hàn Quốc — AML)",
                "Foreign News (South Korea — AML)",
                "Bài viết về quy định kiểm soát chống rửa tiền đối với giao dịch qua sàn nước ngoài và ví cá nhân tại Hàn Quốc",
                "article on South Korean anti-money-laundering controls for offshore exchanges and self-hosted wallets",
            )
        if "han-quoc" in u:
            return (
                "Tin quốc tế (Hàn Quốc)",
                "Foreign News (South Korea)",
                "Bài viết về tiến trình xây dựng khung pháp lý tài sản mã hóa tại Hàn Quốc",
                "article on digital-asset legislative developments in South Korea",
            )
        if "fed" in u or "lai-suat" in u:
            return (
                "Tin thị trường quốc tế",
                "Foreign Market Coverage",
                "Bài viết về diễn biến lãi suất tại Mỹ và biến động giá trên thị trường tài sản mã hóa quốc tế",
                "article on US interest-rate expectations and global crypto-asset price movements",
            )
        return (
            "Tin quốc tế",
            "Foreign Regulatory / Market News",
            "Bài viết đề cập diễn biến pháp lý hoặc thị trường tài sản mã hóa ở nước ngoài",
            "article covering foreign digital-asset regulatory or market developments",
        )
    if any(x in u for x in ("phap-nhan-thuong-mai", "20-ty-dong")):
        return (
            "Dự thảo chế tài pháp nhân (Nội địa)",
            "Draft Corporate Sanctions (Domestic)",
            "Bài viết về đề xuất mức phạt tiền đối với pháp nhân thương mại vi phạm quy định tài sản mã hóa",
            "article on proposed monetary fines for corporate entities violating crypto-asset rules",
        )
    if any(x in u for x in ("bo-luat-hinh-su", "bo-sung-toi-danh", "toi-danh")):
        return (
            "Dự thảo Bộ luật Hình sự (Nội địa)",
            "Draft Penal Code Provisions (Domestic)",
            "Bài viết về đề xuất bổ sung tội danh liên quan đến tài sản mã hóa trong dự thảo sửa đổi Bộ luật Hình sự",
            "article on proposals adding crypto-related offenses to the draft amended Penal Code",
        )
    if any(x in u for x in ("co-kip-khoi-dong", "khoi-dong", "thang-cuoi-nam")):
        return (
            "Tiến độ thí điểm (Nội địa)",
            "Pilot Implementation Timeline (Domestic)",
            "Bài viết thảo luận về tiến độ chuẩn bị và thời điểm vận hành thị trường thí điểm tài sản mã hóa",
            "article discussing preparation timelines for launching the domestic pilot crypto-asset market",
        )
    if any(x in u for x in ("thi-diem", "cap-phep", "nghi-quyet-05", "san-giao-dich", "96-qd")):
        return (
            "Cấp phép & Thí điểm (Nội địa)",
            "Licensing & Pilot Rules (Domestic)",
            "Bài viết về quy định cấp phép và chuẩn bị hồ sơ tham gia thị trường thí điểm tài sản mã hóa",
            "article on licensing requirements and application procedures under the pilot framework",
        )
    if any(x in u for x in ("thue", "ke-toan", "32-2026", "41-2026", "15-2026")):
        return (
            "Thuế & Kế toán (Nội địa)",
            "Tax & Accounting (Domestic)",
            "Bài viết về quy định thuế chuyển nhượng và hạch toán kế toán đối với tài sản mã hóa",
            "article on tax withholding and accounting rules for crypto-asset transactions",
        )
    return (
        "Chính sách tài sản số (Nội địa)",
        "Domestic Digital-Asset Policy",
        "Bài viết thảo luận quy định quản lý tài sản số trong nước",
        "article discussing domestic digital-asset regulatory rules",
    )


def extract_recent_media_signals(
    dl_dir: str,
    target_week: str,
    recent_weeks: list[str],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    man_p = os.path.join(dl_dir, "VN_DARU_Article_Manifest_Public.csv")
    if not os.path.isfile(man_p):
        return [], []
    df_m = pd.read_csv(man_p, low_memory=False)
    in_sm = df_m["in_sitemap_10"].astype(str).str.lower().isin(["true", "1"])
    df_m = df_m[in_sm].copy()
    if "is_unique_paper_story_week" in df_m.columns:
        df_m = df_m[df_m["is_unique_paper_story_week"].astype(float) == 1.0]

    def _rows_to_signals(sub_df: pd.DataFrame, limit: int = 16) -> list[dict[str, Any]]:
        if sub_df.empty:
            return []
        sub_df = sub_df.copy()
        sub_df["rank_score"] = (
            sub_df["pred_3_is_vn_strict_u"].astype(float) * 3.0
            + sub_df["pred_2_is_vn_reg"].astype(float) * 1.8
            + sub_df["pred_1_is_reg"].astype(float) * 0.9
            + sub_df["prob_3_is_vn_strict_u"].astype(float)
        )
        sub_df = sub_df.sort_values(["pub_date", "rank_score"], ascending=[False, False]).head(limit)
        out = []
        for _, r in sub_df.iterrows():
            cat_vi, cat_en, sum_vi, sum_en = classify_story_theme(r["url"], r)
            paper_c = str(r.get("sitemap_paper", ""))
            u_low = str(r.get("url", "")).lower()
            is_fgn_url = any(
                x in u_low
                for x in ("han-quoc", "hoa-ky", "chau-au", "singapore", "hong-kong", "nhat-ban", "trung-quoc", "fed-")
            )
            eff_vn_reg = 0 if is_fgn_url else int(r.get("pred_2_is_vn_reg", 0))
            out.append(
                {
                    "pub_date": str(r.get("pub_date", "")),
                    "week": str(r.get("week", "")),
                    "outlet_code": paper_c,
                    "outlet_vi": OUTLET_VI_MAP.get(paper_c, paper_c),
                    "outlet_en": OUTLET_EN_MAP.get(paper_c, paper_c),
                    "headline_vi": sum_vi,
                    "theme_en": sum_en,
                    "category_vi": cat_vi,
                    "category_en": cat_en,
                    "is_vn_reg": eff_vn_reg,
                    "is_daru": int(r.get("pred_3_is_vn_strict_u", 0)),
                    "is_crime_only": int(r.get("pred_6_crime_only", 0)),
                    "prob_u": round(float(r.get("prob_3_is_vn_strict_u", 0.0)), 2),
                    "url": str(r.get("url", "")),
                }
            )
        return out

    wk_signals = _rows_to_signals(df_m[(df_m["week"] == target_week) & (df_m["pred_1_is_reg"] == 1)], limit=10)
    recent_signals = _rows_to_signals(df_m[(df_m["week"].isin(recent_weeks)) & (df_m["pred_1_is_reg"] == 1)], limit=16)
    return wk_signals, recent_signals


def _load_site_base_url(repo_root: str) -> str:
    cfg_p = Path(repo_root) / "models" / "site_config.json"
    if cfg_p.is_file():
        cfg = json.loads(cfg_p.read_text(encoding="utf-8"))
        origin = str(cfg.get("site_origin", "https://vhm43564h.github.io")).rstrip("/")
        base_path = "/" + str(cfg.get("base_path", "/VN-DARU-2/")).strip("/") + "/"
        return origin + base_path
    return "https://vhm43564h.github.io/VN-DARU-2/"


def compute_report_statistics(
    repo_root: str,
    target_week_idx: int | None = None,
    generated_at_ict: str | None = None,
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
    # Key-based join validation against 10-newspaper panel (never positional-only)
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

    # Validate 10-newspaper counts sum to weekly counts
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
            active_daru_vi.append(f"{name_vi} (n = {c_u})")
            active_daru_en.append(f"{name_en} (n = {c_u})")

    if sum_p10_dara != n_dara or sum_p10_daru != n_daru:
        raise ValueError(
            f"Panel vs weekly story sum mismatch on {wk_start}: panel=({sum_p10_dara}, {sum_p10_daru}) vs weekly=({n_dara}, {n_daru})"
        )

    # Resolve approved statutory ledger review as of `wk_end` (never machine date!)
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
            "change_summary_vi": "Chưa có sổ đăng ký ngày rà soát pháp lý đã xác nhận.",
            "change_summary_en": "No confirmed legal review registry entry available.",
            "csv_path": dl_ledger_path,
        }
        ledger_csv_to_read = dl_ledger_path

    # Always validate both the selected snapshot and the public download ledger if they differ
    led_info = read_and_validate_ledger(ledger_csv_to_read)
    if dl_ledger_path.is_file() and Path(ledger_csv_to_read).resolve() != dl_ledger_path.resolve():
        dl_led_info = read_and_validate_ledger(dl_ledger_path)
        if target_week_idx == len(wk_full) - 1 and dl_led_info["open_question_ids"] != led_info["open_question_ids"]:
            raise ValueError(
                "Active public ledger tab_licensing_open_questions_ledger.csv diverges from latest approved review snapshot"
            )

    recent_4_weeks = wk["week"].iloc[-4:].astype(str).tolist()
    wk_signals, recent_signals = extract_recent_media_signals(dl_dir, wk_start, recent_4_weeks)

    # Trailing 52 weeks & trailing 13 weeks bar series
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
            "label_vi": "Số bài viết về chính sách tài sản số trong tuần",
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
            "label_vi": "Số bài được gắn nhãn nêu bất định pháp lý trong tuần",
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
            "label_vi": "Điểm chỉ số VN-DARU đơn tuần",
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
            "label_vi": "VN-DARU bình quân điểm tuần 13 tuần",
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
            "label_vi": "Chỉ số tỷ suất gộp 13 tuần (kèm khoảng hậu nghiệm Jeffreys 95%)",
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
            "label_vi": "VN-DARU bình quân điểm tuần 4 tuần gần nhất",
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
            "label_vi": f"Số câu hỏi pháp lý còn mở trong {led_info['total_questions']} câu theo dõi",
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

    return {
        "dataset_version": "2.3.5",
        "portal_version": "2.5.0-web",
        "schedule_cron_utc": "0 1 * * 1",
        "schedule_backup_cron_utc": "17 3 * * 1",
        "schedule_note": "Dự kiến cập nhật sáng thứ Hai (08:00 ICT / 01:00 UTC)",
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
        "recent_signals": recent_signals,
        "tail52": {
            "weeks": wk_tail["week"].astype(str).tolist(),
            "daru": [round(float(x), 2) for x in vtab_tail["active_daru"]],
            "dara": [round(float(x), 2) for x in vtab_tail["vn_dara"]],
            "ci_lo": lo_tail,
            "ci_hi": hi_tail,
        },
    }


def render_automated_narrative(stats: dict[str, Any]) -> dict[str, dict[str, str]]:
    """
    Pure deterministic text renderer producing Vietnamese and English descriptive summaries
    strictly from validated statistics in `stats`. Never infers trends or attaches author signatures.
    """
    m = stats["metrics"]
    wk_start = stats["week_start"]
    wk_end = stats["week_end"]
    w13_start = stats["window_13w_start"]
    w13_end = stats["window_13w_end"]
    wk_range_vi = fmt_week_range_vi(wk_start, wk_end, include_year=True)
    wk_range_short_vi = fmt_week_range_vi(wk_start, wk_end, include_year=False)
    w13_range_vi = fmt_week_range_vi(w13_start, w13_end, include_year=True)

    adj = stats["technical_diagnostics"]["adjacent_4w_comparison"]
    rec4 = adj["recent_4w"]
    prv4 = adj["prior_4w"]
    rec4_range_vi = fmt_week_range_vi(rec4["week_start"], rec4["week_end_sunday"], include_year=True)

    n_daru = m["n_daru_stories"]
    n_dara = m["n_dara_stories"]
    n_daru_4w = m["n_daru_4w"]
    n_daru_13w = m["n_daru_13w"]
    n_dara_13w = m["n_dara_13w"]

    # Concise plain-language lead summary (matching verified 14/12 reference standard)
    if n_daru == 0:
        wk_daru_sent_vi = "Không bài nào được gắn nhãn nêu bất định pháp lý."
        wk_daru_sent_en = "No article was labeled as mentioning regulatory uncertainty."
    elif n_daru == 1:
        wk_daru_sent_vi = "Có 1 bài được gắn nhãn nêu bất định pháp lý."
        wk_daru_sent_en = "One article was labeled as mentioning regulatory uncertainty."
    else:
        wk_daru_sent_vi = f"Có {n_daru} bài được gắn nhãn nêu bất định pháp lý."
        wk_daru_sent_en = f"A total of {n_daru} articles were labeled as mentioning regulatory uncertainty."

    if n_daru_4w == 0:
        w4_brief_vi = (
            f"Trong 4 tuần gần nhất ({rec4_range_vi}), hệ thống không ghi nhận bài nào thuộc nhóm nêu bất định pháp lý "
            f"(bình quân điểm tuần 4 tuần đạt {fmt_num_vi(m['ma4_daru'])} điểm). Chưa đủ cơ sở để kết luận xu hướng đã thay đổi."
        )
        w4_brief_en = (
            f"Over the trailing 4 weeks ({rec4['week_start']} to {rec4['week_end_sunday']}), zero articles were labeled in this category "
            f"(4-week weekly-score mean {fmt_num_en(m['ma4_daru'])}). Evidence is insufficient to conclude that the trend has changed."
        )
    elif n_daru_4w == 1:
        w4_brief_vi = (
            f"Trong 4 tuần gần nhất ({rec4_range_vi}), hệ thống chỉ ghi nhận một bài thuộc nhóm này "
            f"(bình quân điểm tuần 4 tuần đạt {fmt_num_vi(m['ma4_daru'])} điểm). Chưa đủ cơ sở để kết luận xu hướng đã thay đổi."
        )
        w4_brief_en = (
            f"Over the trailing 4 weeks ({rec4['week_start']} to {rec4['week_end_sunday']}), only 1 article was labeled in this category "
            f"(4-week weekly-score mean {fmt_num_en(m['ma4_daru'])}). Evidence is insufficient to conclude that the trend has changed."
        )
    elif n_daru_4w < 4:
        w4_brief_vi = (
            f"Trong 4 tuần gần nhất ({rec4_range_vi}), hệ thống chỉ ghi nhận {n_daru_4w} bài thuộc nhóm này "
            f"(bình quân điểm tuần 4 tuần đạt {fmt_num_vi(m['ma4_daru'])} điểm). Chưa đủ cơ sở để kết luận xu hướng đã thay đổi."
        )
        w4_brief_en = (
            f"Over the trailing 4 weeks ({rec4['week_start']} to {rec4['week_end_sunday']}), only {n_daru_4w} articles were labeled in this category "
            f"(4-week weekly-score mean {fmt_num_en(m['ma4_daru'])}). Evidence is insufficient to conclude that the trend has changed."
        )
    else:
        if prv4 is not None and adj["diff_mean_points"] is not None:
            prv4_range_vi = fmt_week_range_vi(prv4["week_start"], prv4["week_end_sunday"], include_year=True)
            diff_val = float(adj["diff_mean_points"])
            sign_s = "+" if diff_val > 0 else ""
            w4_brief_vi = (
                f"Trong 4 tuần gần nhất ({rec4_range_vi}, gồm {rec4['n_provisional_weeks']} tuần dữ liệu tạm tính), hệ thống ghi nhận "
                f"{n_daru_4w} bài được gắn nhãn nêu bất định với bình quân điểm tuần đạt {fmt_num_vi(m['ma4_daru'])} điểm; "
                f"4 tuần liền trước ({prv4_range_vi}, gồm {prv4['n_provisional_weeks']} tuần tạm tính) ghi nhận {prv4['n_daru']} bài "
                f"với bình quân {fmt_num_vi(prv4['mean_daru'])} điểm (chênh lệch {sign_s}{fmt_num_vi(diff_val)} điểm; "
                f"chỉ mô tả chênh lệch số học trên mẫu 10 báo, không tự suy ra kết luận xu hướng)."
            )
            w4_brief_en = (
                f"Over the trailing 4 weeks ({rec4['week_start']} to {rec4['week_end_sunday']}, {rec4['n_provisional_weeks']} provisional week(s)), "
                f"the system recorded {n_daru_4w} labeled uncertainty articles with a 4-week weekly-score mean of {fmt_num_en(m['ma4_daru'])}; "
                f"the preceding 4 weeks ({prv4['week_start']} to {prv4['week_end_sunday']}, {prv4['n_provisional_weeks']} provisional week(s)) "
                f"recorded {prv4['n_daru']} articles with a mean of {fmt_num_en(prv4['mean_daru'])} (point difference {sign_s}{fmt_num_en(diff_val)}; "
                f"purely descriptive arithmetic difference across the 10-newspaper sample without trend inference)."
            )
        else:
            w4_brief_vi = (
                f"Trong 4 tuần gần nhất ({rec4_range_vi}), hệ thống ghi nhận {n_daru_4w} bài được gắn nhãn nêu bất định "
                f"(bình quân điểm tuần 4 tuần đạt {fmt_num_vi(m['ma4_daru'])} điểm; dữ liệu mô tả trong phạm vi mẫu 10 báo)."
            )
            w4_brief_en = (
                f"Over the trailing 4 weeks ({rec4['week_start']} to {rec4['week_end_sunday']}), the system recorded {n_daru_4w} labeled uncertainty articles "
                f"(4-week weekly-score mean {fmt_num_en(m['ma4_daru'])}; descriptive count within the 10-newspaper panel)."
            )

    lead_brief_vi = (
        f"Tuần {wk_range_short_vi}, hệ thống ghi nhận {n_dara} bài viết về chính sách tài sản số. "
        f"{wk_daru_sent_vi} VN-DARU bình quân 13 tuần đạt {fmt_num_vi(m['ma13_daru'])} điểm, so với mức gốc 100 điểm. "
        f"{w4_brief_vi}"
    )
    lead_brief_en = (
        f"During the week of {wk_start} to {wk_end}, the system recorded {n_dara} domestic digital-asset policy article(s). "
        f"{wk_daru_sent_en} The 13-week average of weekly VN-DARU scores is {fmt_num_en(m['ma13_daru'])}, compared with the 100.00 baseline. "
        f"{w4_brief_en}"
    )

    dom_sigs = [s for s in stats.get("week_signals", []) if s["is_vn_reg"] == 1 and s["is_crime_only"] == 0]
    if dom_sigs:
        dom_list_vi = "; ".join(
            f"{s['outlet_vi']} ({fmt_date_vi(s['pub_date'])}) — Tóm tắt chủ đề tự động: {s['headline_vi'].lower()}"
            for s in dom_sigs[:3]
        )
        dom_note_vi = f"Các URL ứng viên chính sách nội địa trong tuần gồm: {dom_list_vi}."
        dom_list_en = "; ".join(
            f"{s['outlet_en']} ({s['pub_date']}) — Automated topic summary: {s['theme_en']}"
            for s in dom_sigs[:3]
        )
        dom_note_en = f"Recorded domestic policy candidate URLs during the week include: {dom_list_en}."
    else:
        dom_note_vi = "Hệ thống không ghi nhận URL ứng viên chính sách nội địa mới (ngoài nhóm tin hình sự/gian lận đã tách riêng) trong tuần."
        dom_note_en = "No new domestic policy candidate URLs (outside excluded crime/fraud items) were recorded during the week."

    outlets_vi = ", ".join(stats["active_daru_outlets_vi"]) if stats["active_daru_outlets_vi"] else "không có đầu báo nào có bài được gắn nhãn"
    outlets_en = ", ".join(stats["active_daru_outlets_en"]) if stats["active_daru_outlets_en"] else "none"

    p1_vi = (
        f"Tuần dữ liệu {wk_range_vi} (tổng {stats['n_total_weeks']} tuần, gồm {stats['n_baseline_weeks']} tuần bản nghiên cứu cố định và "
        f"{stats['n_appended_weeks']} tuần cập nhật), hệ thống ghi nhận {n_dara} bài viết về chính sách tài sản số "
        f"(điểm tuần VN-DARA = {fmt_num_vi(m['vn_dara'])}; bình quân 13 tuần = {fmt_num_vi(m['ma13_dara'])} trên {n_dara_13w} bài) "
        f"và {n_daru} bài được gắn nhãn nêu bất định pháp lý (điểm tuần VN-DARU = {fmt_num_vi(m['vn_daru'])}; "
        f"khoảng hậu nghiệm Jeffreys 95% đơn tuần: [{fmt_num_vi(m['ci95_lo'])}; {fmt_num_vi(m['ci95_hi'])}]; đầu báo: {outlets_vi}) "
        f"trên mẫu số chuẩn hóa {fmt_int_vi(m['tot_articles_stab'])} bài của 10 báo trong nước. "
        f"Tính trên 13 tuần từ {w13_range_vi} (tổng {n_daru_13w} bài được gắn nhãn nêu bất định), hai đại lượng tách biệt gồm: "
        f"(1) bình quân điểm tuần 13 tuần đạt {fmt_num_vi(m['ma13_daru'])} điểm (tổng điểm tuần chia 13, so với mức gốc 100,00 điểm); và "
        f"(2) chỉ số tỷ suất gộp 13 tuần đạt {fmt_num_vi(m['pooled13_daru'])} điểm, đi kèm khoảng hậu nghiệm Jeffreys 95% cho tỷ suất gộp quy đổi "
        f"[{fmt_num_vi(m['ci13_lo'])}; {fmt_num_vi(m['ci13_hi'])}]. {w4_brief_vi} {dom_note_vi}"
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
        f"Giá trị tuần đơn lẻ của 4 chỉ số thành phần theo nhóm chủ đề (chỉ dùng tham khảo, nên xem gộp theo tháng hoặc quý): "
        f"Cấp phép loại trừ bài nêu tên 85 doanh nghiệp mẫu (SUB_licensing_Exo) = {fmt_num_vi(m['sub_licensing_exo'])} "
        f"(bình quân 13 tuần: {fmt_num_vi(m['ma13_sub_licensing_exo'])}); "
        f"Phòng chống rửa tiền & giám sát (SUB_aml_fatf) = {fmt_num_vi(m['sub_aml_fatf'])} "
        f"(bình quân 13 tuần: {fmt_num_vi(m['ma13_sub_aml_fatf'])}); "
        f"Thuế & kế toán (SUB_tax_accounting) = {fmt_num_vi(m['sub_tax_accounting'])} "
        f"(bình quân 13 tuần: {fmt_num_vi(m['ma13_sub_tax_accounting'])}); "
        f"Quy chế tài sản & thanh toán (SUB_property_payment) = {fmt_num_vi(m['sub_property_payment'])} "
        f"(bình quân 13 tuần: {fmt_num_vi(m['ma13_sub_property_payment'])})."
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

    lr = stats["legal_review"]
    open_ids = m["open_question_ids"]
    tot_q = m["total_questions"]
    res_q = m["resolved_questions"]
    op_q = m["open_questions"]
    other_q = m.get("other_status_questions", 0)
    open_codes_str = ", ".join(open_ids) if open_ids else "không còn mã mở"
    open_codes_en = ", ".join(open_ids) if open_ids else "none"

    if lr["verified"] and lr["reviewed_date"]:
        rev_vi_lbl = f"lần rà soát thủ công đã xác nhận gần nhất ngày {fmt_date_vi(lr['reviewed_date'])}, tách riêng với tuần dữ liệu tin tức {wk_range_vi}"
        rev_en_lbl = f"latest confirmed manual legal review dated {lr['reviewed_date']}, separate from news data week {wk_start} to {wk_end}"
    else:
        rev_vi_lbl = f"ngày rà soát pháp lý cho kỳ báo cáo này: chưa xác minh (đọc trực tiếp bảng câu hỏi hiện hành)"
        rev_en_lbl = f"manual legal review date for this report period: unverified (read directly from current ledger CSV)"

    other_vi_clause = f", {other_q}/{tot_q} câu ở trạng thái khác" if other_q > 0 else ""
    other_en_clause = f", {other_q}/{tot_q} items in other statuses," if other_q > 0 else ""

    p3_vi = (
        f"Số bài viết đề cập pháp lý hoặc thị trường tài sản số nước ngoài trên 10 báo trong nước trong tuần là {m['n_foreign_stories']} bài "
        f"(tỷ suất {fmt_num_vi(m['foreign_rate_per10k'])} trên 10.000 bài; bình quân 13 tuần: {fmt_num_vi(m['foreign_rate_ma13_per10k'])} trên 10.000 bài; "
        f"đã loại trừ khỏi VN-DARU theo thiết kế). Trong bảng {tot_q} câu hỏi pháp lý cần theo dõi qua 16 văn bản quy phạm "
        f"({rev_vi_lbl}), có {res_q}/{tot_q} câu hỏi ở trạng thái đã có quy định (RESOLVED){other_vi_clause} "
        f"và {op_q}/{tot_q} câu hỏi còn mở (OPEN: mã {open_codes_str}). Việc báo chí ít đề cập trong tuần không đồng nghĩa câu hỏi pháp lý đã được giải quyết."
    )
    p3_en = (
        f"Articles covering foreign digital-asset regulation or markets across the 10 national outlets totaled {m['n_foreign_stories']} this week "
        f"({fmt_num_en(m['foreign_rate_per10k'])} per 10,000 articles; 13-week mean: {fmt_num_en(m['foreign_rate_ma13_per10k'])} per 10,000 articles; "
        f"excluded by construction from VN-DARU). Across the {tot_q} tracked legal questions spanning 16 statutory instruments "
        f"({rev_en_lbl}), {res_q}/{tot_q} items are coded RESOLVED{other_en_clause} "
        f"and {op_q}/{tot_q} items remain OPEN (codes {open_codes_en}). Low weekly press volume does not imply that open statutory questions have been resolved."
    )

    if stats["denominator_mode"] == "provisional_onesided":
        status_lbl_vi = "dữ liệu tạm tính nối tiếp một phía (is_provisional = 1)"
        status_lbl_en = "provisional one-sided live extension (is_provisional = 1)"
    elif stats["is_provisional_week"]:
        status_lbl_vi = "bản nghiên cứu cố định v2.3.5 — tuần biên phải tạm tính (is_provisional = 1)"
        status_lbl_en = "fixed research release v2.3.5 — provisional right-edge week (is_provisional = 1)"
    else:
        status_lbl_vi = "bản nghiên cứu cố định v2.3.5 (is_provisional = 0)"
        status_lbl_en = "fixed research release v2.3.5 (is_provisional = 0)"

    p4_vi = (
        f"Giới hạn mô hình & trạng thái dữ liệu: Tuần {wk_range_vi} thuộc {status_lbl_vi}. "
        f"Trên mẫu 150 bài có gợi ý AI được hai đồng tác giả rà soát, ước lượng tỷ lệ đúng trong số bài được gắn nhãn DARU (precision) là 0,555 "
        f"và độ nhạy (recall) là 0,213 (khoảng hậu nghiệm 95% rộng: [0,093; 0,427]). Các ước lượng này không suy rộng thành độ chính xác của toàn bộ trang "
        f"hay số bài thực tế bị bỏ sót mỗi tuần; VN-DARU chỉ theo dõi biến động tương đối theo thời gian của lượng bài được gắn nhãn trong mẫu 10 báo."
    )
    p4_en = (
        f"Model limits & data status: Week {wk_start} to {wk_end} belongs to the {status_lbl_en}. "
        f"On the N = 150 AI-assisted co-author-reviewed sample, estimated precision among articles labeled DARU is 0.555 "
        f"and sensitivity (recall) is 0.213 (wide 95% posterior interval [0.093, 0.427]). These sample estimates do not generalize to "
        f"site-wide accuracy or exact weekly missed-article counts; VN-DARU tracks relative over-time variation in labeled coverage within the 10-outlet panel."
    )

    narrative_vi = {
        "lead_brief": lead_brief_vi,
        "headline": (
            f"Bản tin dữ liệu kỳ {fmt_date_vi(stats['closing_monday_cycle'])} (tuần {wk_range_vi}): "
            f"Bình quân 13 tuần {fmt_num_vi(m['ma13_daru'])} điểm • Chỉ số gộp 13 tuần {fmt_num_vi(m['pooled13_daru'])} điểm "
            f"(n = {n_daru_13w} bài, Jeffreys 95%: [{fmt_num_vi(m['ci13_lo'])}; {fmt_num_vi(m['ci13_hi'])}]) • "
            f"Tuần cuối: {fmt_num_vi(m['vn_daru'])} điểm (n = {n_daru} bài DARU / {n_dara} bài chính sách)"
        ),
        "p1_exec": p1_vi,
        "p2_sub_and_ledger": p2_vi,
        "p3_regime_context": p3_vi,
        "p4_method_guard": p4_vi,
    }
    narrative_en = {
        "lead_brief": lead_brief_en,
        "headline": (
            f"Automated data readout ({wk_start} to {wk_end} • Mon {stats['closing_monday_cycle']} cycle): "
            f"13-week mean {fmt_num_en(m['ma13_daru'])} • 13-week pooled index {fmt_num_en(m['pooled13_daru'])} "
            f"(n = {n_daru_13w}, 95% Jeffreys: [{fmt_num_en(m['ci13_lo'])}, {fmt_num_en(m['ci13_hi'])}]) • "
            f"Single week: {fmt_num_en(m['vn_daru'])} (n = {n_daru} DARU / {n_dara} policy)"
        ),
        "p1_exec": p1_en,
        "p2_sub_and_ledger": p2_en,
        "p3_regime_context": p3_en,
        "p4_method_guard": p4_en,
    }
    return {"vi": narrative_vi, "en": narrative_en}


def build_report_payload(
    repo_root: str,
    target_week_idx: int | None = None,
    generated_at_ict: str | None = None,
) -> dict[str, Any]:
    """Computes validated statistics and attaches deterministic bilingual narrative."""
    stats = compute_report_statistics(
        repo_root=repo_root,
        target_week_idx=target_week_idx,
        generated_at_ict=generated_at_ict,
    )
    stats["narrative"] = render_automated_narrative(stats)
    return stats


def write_markdown_report(payload: dict[str, Any], out_md: str) -> None:
    m = payload["metrics"]
    n_vi = payload["narrative"]["vi"]
    n_en = payload["narrative"]["en"]
    lr = payload["legal_review"]
    wk_range_vi = fmt_week_range_vi(payload["week_start"], payload["week_end"], include_year=True)
    rev_str_vi = fmt_date_vi(lr["reviewed_date"]) if lr["verified"] and lr["reviewed_date"] else "chưa xác minh"

    outlet_lines = "\n".join(
        f"| {o['name_vi']} (`{o['code']}`) | {fmt_int_vi(o['tot_raw'])} | {o['dara']} | {o['daru']} |"
        for o in payload["outlets"]
    )
    sig_lines = "\n".join(
        f"- `{s['pub_date']}` • {s['outlet_vi']} (*{s['category_vi']}*) — Tóm tắt chủ đề (tự động từ URL): {s['headline_vi'].lower()} ([Liên kết bài gốc]({s['url']}))"
        for s in payload.get("week_signals", [])[:8]
    ) or "- Không ghi nhận URL ứng viên trong tuần."

    md = f"""# VN-DARU — Bản tin dữ liệu tuần tự động / Automated Weekly Data Bulletin

> **{payload['automation_disclosure_vi']}**
>
> *{payload['automation_disclosure_en']}*

- **Kỳ chốt Thứ Hai / Closing Monday Cycle:** `{payload['closing_monday_cycle']}` (`{fmt_date_vi(payload['closing_monday_cycle'])}`) — Tuần dữ liệu hoàn tất: `{payload['week_start']}` đến `{payload['week_end']}` (`{wk_range_vi}`, tổng `N = {payload['n_total_weeks']}` tuần ISO; gồm `{payload['n_baseline_weeks']}` tuần bản nghiên cứu cố định và `{payload['n_appended_weeks']}` tuần cập nhật)
- **Thời điểm dựng tệp / File Build Timestamp:** `{payload['generated_at_ict']}` (`{payload['run_origin']}` • `{payload['schedule_note']}`)
- **Đồng tác giả bộ dữ liệu / Dataset Co-Authors:** Huỳnh Tấn Tới (`0009-0008-2542-6645`) & Trần Thị Mỹ Hướng (`0009-0000-8579-680X`, Tác giả liên hệ)
- **DOI bản nghiên cứu cố định (`v2.3.5` · 308 tuần):** `https://doi.org/10.5281/zenodo.24855725` (Concept DOI: `https://doi.org/10.5281/zenodo.24855724`) | **Website:** `https://vhm43564h.github.io/VN-DARU-2/`

---

## Tóm tắt nhanh / Quick Readout (`{wk_range_vi}`)

> {n_vi['lead_brief']}

| Chỉ tiêu / Metric | Giá trị (VI / EN) | Số bài & Khoảng hậu nghiệm / Count & Interval |
|---|---|---|
| **Bình quân điểm tuần 13 tuần (`VN-DARU 13W Weekly Mean`)** | **`{fmt_num_vi(m['ma13_daru'])}`** (`{fmt_num_en(m['ma13_daru'])}`) | Tổng điểm 13 tuần chia 13 (`n = {m['n_daru_13w']}` bài nêu bất định / `{m['n_dara_13w']}` bài chính sách; mức gốc = `100,00`) |
| **Chỉ số tỷ suất gộp 13 tuần (`13W Pooled Rate Index`)** | **`{fmt_num_vi(m['pooled13_daru'])}`** (`{fmt_num_en(m['pooled13_daru'])}`) | Khoảng hậu nghiệm Jeffreys 95% cho tỷ suất gộp quy đổi: `[{fmt_num_vi(m['ci13_lo'])}; {fmt_num_vi(m['ci13_hi'])}]` (`[{fmt_num_en(m['ci13_lo'])}, {fmt_num_en(m['ci13_hi'])}]`) |
| **Tuần đơn lẻ (`Single Week`: `{wk_range_vi}`)** | `{fmt_num_vi(m['vn_daru'])}` (`{fmt_num_en(m['vn_daru'])}`) | `n = {m['n_daru_stories']}` bài được gắn nhãn nêu bất định • Khoảng Jeffreys 95%: `[{fmt_num_vi(m['ci95_lo'])}; {fmt_num_vi(m['ci95_hi'])}]` |
| **Bài viết về chính sách nội địa (`VN-DARA`)** | `{fmt_num_vi(m['vn_dara'])}` (13W: `{fmt_num_vi(m['ma13_dara'])}`) | `n = {m['n_dara_stories']}` bài trong tuần (`n = {m['n_dara_13w']}` bài trong 13 tuần) |
| **4 tuần gần nhất (`Trailing 4 Weeks`)** | `{fmt_num_vi(m['ma4_daru'])}` (`{fmt_num_en(m['ma4_daru'])}`) | `n = {m['n_daru_4w']}` bài được gắn nhãn nêu bất định trong 4 tuần |
| **{m['total_questions']} câu hỏi pháp lý cần theo dõi (rà soát: `{rev_str_vi}`)** | `{m['open_questions']} / {m['total_questions']}` còn mở | `{m['resolved_questions']}` câu đã có quy định • Mã đang mở: `{', '.join(m['open_question_ids'])}` |

---

## I. Bản tin mô tả số liệu tự động (Tiếng Việt)

1. **Số liệu chỉ số chính (13 tuần và tuần cuối):** {n_vi['p1_exec']}

2. **Số liệu các chỉ số thành phần:** {n_vi['p2_sub_and_ledger']}

3. **Tin quốc tế đã loại trừ & {m['total_questions']} câu hỏi pháp lý cần theo dõi:** {n_vi['p3_regime_context']}

4. **Giới hạn mô hình & trạng thái dữ liệu:** {n_vi['p4_method_guard']}

### Danh mục URL ứng viên trong tuần (tóm tắt chủ đề tự động từ URL, không phải tiêu đề nguyên văn)
{sig_lines}

---

## II. Automated Descriptive Data Readout (English)

1. **Primary Index Readout (13-Week & Single-Week):** {n_en['p1_exec']}

2. **Component Sub-Index Readings:** {n_en['p2_sub_and_ledger']}

3. **Excluded Foreign Coverage & {m['total_questions']} Tracked Legal Questions:** {n_en['p3_regime_context']}

4. **Model Limits & Data Status:** {n_en['p4_method_guard']}

---

## III. Bảng số đếm trên 10 báo trong nước (`{wk_range_vi}`)

| Đầu báo quốc gia / Newspaper | Tổng mục XML Sitemap | Bài viết về chính sách `DARA` (`n`) | Bài gắn nhãn nêu bất định `DARU` (`n`) |
|---|---:|---:|---:|
{outlet_lines}

---

*{payload['disclaimer_vi']}*

*{payload['disclaimer_en']}*
"""
    with open(out_md, "w", encoding="utf-8", newline="\n") as f:
        f.write(md)


def write_english_markdown_report(payload: dict[str, Any], out_md: str) -> None:
    m = payload["metrics"]
    n_en = payload["narrative"]["en"]
    lr = payload["legal_review"]
    rev_en = lr["reviewed_date"] if lr["verified"] and lr["reviewed_date"] else "unverified"

    outlet_lines = "\n".join(
        f"| `{o['code']}` | {o['name_en']} | {fmt_int_en(o['tot_raw'])} | {o['dara']} | **{o['daru']}** |"
        for o in payload["outlets"]
    )
    sig_lines = "\n".join(
        f"- `[{s['pub_date']} • {s['outlet_en']}]` **{s['category_en']}** — Automated topic summary from URL slug: {s['theme_en']} ([Source URL]({s['url']}))"
        for s in payload.get("week_signals", [])[:6]
    )
    sig_sec = (
        f"\n## Recorded Candidate URLs During Week ({payload['week_start']} to {payload['week_end']})\n"
        f"*Automated topic summary from URL slug — not verbatim newspaper headline:*\n{sig_lines}\n"
        if sig_lines
        else ""
    )
    md = f"""# VN-DARU Automated Weekly Data Bulletin ({payload['week_start']} to {payload['week_end']})

- **Fixed Research Dataset Release:** `v2.3.5` (308 ISO weeks • Release DOI: `10.5281/zenodo.24855725` • Concept DOI: `10.5281/zenodo.24855724`)
- **Dataset Co-Authors:** Huynh Tan Toi (`0009-0008-2542-6645`) & Tran Thi My Huong (`0009-0000-8579-680X`, Corresponding Author)
- **Closing Monday Cycle:** `{payload['closing_monday_cycle']}` • **File Built:** `{payload['generated_at_ict']}` (`{payload['run_origin']}`)
- **Legal Review Snapshot Date:** `{rev_en}` (`{m['open_questions']} / {m['total_questions']}` OPEN: `{', '.join(m['open_question_ids'])}`)

> {payload['automation_disclosure_en']}

## Quick Summary
> {n_en['lead_brief']}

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

---

*{payload['disclaimer_en']}*
"""
    with open(out_md, "w", encoding="utf-8", newline="\n") as f:
        f.write(md)


def write_html_report(payload: dict[str, Any], out_html: str) -> None:
    m = payload["metrics"]
    n_vi = payload["narrative"]["vi"]
    n_en = payload["narrative"]["en"]
    lr = payload["legal_review"]
    wk_range_vi = fmt_week_range_vi(payload["week_start"], payload["week_end"], include_year=True)
    rev_vi = fmt_date_vi(lr["reviewed_date"]) if lr["verified"] and lr["reviewed_date"] else "chưa xác minh"

    rows_html = "".join(
        f"<tr><td><strong>{o['name_vi']}</strong> <span style='color:#64748b;font-size:12px;'>({o['name_en']})</span></td>"
        f"<td style='text-align:right'>{fmt_int_vi(o['tot_raw'])}</td>"
        f"<td style='text-align:right'>{o['dara']}</td>"
        f"<td style='text-align:right;font-weight:700;'>{o['daru']}</td></tr>"
        for o in payload["outlets"]
    )
    sig_html = "".join(
        f"<li><span style='color:#64748b;font-size:12px;'>[{fmt_date_vi(s['pub_date'])} • {s['outlet_vi']}]</span> "
        f"<strong>{s['category_vi']}</strong> — Tóm tắt chủ đề (tự động từ URL): {s['headline_vi'].lower()} "
        f"(<a href='{s['url']}' target='_blank' rel='noopener' style='color:#006859;'>Mở bài gốc ↗</a>)</li>"
        for s in payload.get("week_signals", [])[:6]
    )

    html = f"""<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>VN-DARU — Bản tin dữ liệu tuần tự động ({wk_range_vi})</title>
  <meta name="description" content="Bản tin dữ liệu tự động kỳ {fmt_date_vi(payload['closing_monday_cycle'])} (tuần {wk_range_vi}) của chỉ số bất định pháp lý về tài sản số tại Việt Nam (VN-DARU, dữ liệu mở CC BY 4.0)." />
  <link rel="canonical" href="https://vhm43564h.github.io/VN-DARU-2/reports/VN_DARU_Weekly_Report_Latest.html" />
  <meta property="og:type" content="website" />
  <meta property="og:title" content="VN-DARU — Bản tin dữ liệu tuần ({wk_range_vi})" />
  <meta property="og:description" content="Bình quân 13 tuần đạt {fmt_num_vi(m['ma13_daru'])} điểm (chỉ số gộp 13 tuần: {fmt_num_vi(m['pooled13_daru'])}, n = {m['n_daru_13w']} bài) • Dữ liệu mở CC BY 4.0 • DOI: 10.5281/zenodo.24855725." />
  <meta property="og:image" content="https://vhm43564h.github.io/VN-DARU-2/assets/og-preview.png" />
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:image" content="https://vhm43564h.github.io/VN-DARU-2/assets/og-preview.png" />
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
    .sec-head {{ background:#f1f5f4; color:#102e49; border-left:4px solid #0b7062; padding:7px 12px; font-size:13px; font-weight:700; margin:18px 0 10px; display:flex; justify-content:space-between; flex-wrap:wrap; gap:6px; }}
    .bilingual {{ display:grid; grid-template-columns:1fr 1fr; gap:18px; font-size:13.2px; }}
    @media (max-width:800px) {{ .bilingual {{ grid-template-columns:1fr; }} }}
    .bilingual p {{ margin:0 0 10px; text-align:left; }}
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
      <h1>VN-DARU: Bản tin dữ liệu tuần tự động ({wk_range_vi} · Kỳ {fmt_date_vi(payload['closing_monday_cycle'])})</h1>
      <div class="sub">Automated Weekly Data Bulletin — Bản nghiên cứu cố định v2.3.5 (DOI: 10.5281/zenodo.24855725) + dữ liệu nối tiếp tạm tính</div>
      <div class="meta">
        <span><strong>Đồng tác giả dữ liệu:</strong> Huỳnh Tấn Tới (0009-0008-2542-6645) &amp; Trần Thị Mỹ Hướng (0009-0000-8579-680X, Tác giả liên hệ)</span>
        <span><strong>Thời điểm dựng tệp:</strong> {payload['generated_at_ict']} ({payload['run_origin']})</span>
      </div>
    </div>
    <div class="toolbar">
      <div>{payload['schedule_note']} · <a href="../ban-tin/{payload['week_start']}/" style="color:#006859;font-weight:700;">Đường dẫn cố định kỳ {payload['week_start']} ↗</a></div>
      <div>
        <a class="btn" href="../index.html">← Trang chủ VN-DARU</a>
        <a class="btn" href="VN_DARU_Weekly_Report_Latest_EN.html">English Edition ↗</a>
        <a class="btn btn-primary" href="VN_DARU_Weekly_Report_Latest.pdf" download>↓ Tải PDF (2 trang)</a>
        <button class="btn" onclick="window.print()">In / Lưu PDF</button>
      </div>
    </div>
    <div class="content">
      <div class="disclosure">
        <strong>{payload['automation_disclosure_vi']}</strong><br />
        <span style="font-size:12px;">{payload['automation_disclosure_en']}</span>
      </div>

      <div class="lead-box">{n_vi['lead_brief']}</div>

      <div class="kpis">
        <div class="kpi">
          <div class="lbl">VN-DARU bình quân 13 tuần (so với gốc 100)</div>
          <div class="val">{fmt_num_vi(m['ma13_daru'])} <span style="font-size:13px;font-weight:600;color:#006859;">điểm</span></div>
          <div class="sub">Chỉ số tỷ suất gộp 13 tuần: <strong>{fmt_num_vi(m['pooled13_daru'])}</strong> (n = {m['n_daru_13w']} bài; Jeffreys 95%: [{fmt_num_vi(m['ci13_lo'])}; {fmt_num_vi(m['ci13_hi'])}])</div>
        </div>
        <div class="kpi" style="border-top-color:#0b7062;">
          <div class="lbl">Tuần dữ liệu cuối ({wk_range_vi})</div>
          <div class="val" style="color:#0b7062;">{fmt_num_vi(m['vn_daru'])} <span style="font-size:13px;font-weight:600;">điểm</span></div>
          <div class="sub">{m['n_daru_stories']} bài nêu bất định / {m['n_dara_stories']} bài viết về chính sách • Jeffreys 95%: [{fmt_num_vi(m['ci95_lo'])}; {fmt_num_vi(m['ci95_hi'])}]</div>
        </div>
        <div class="kpi" style="border-top-color:#b65026;">
          <div class="lbl">{m['total_questions']} câu hỏi pháp lý cần theo dõi</div>
          <div class="val" style="color:#b65026;">{m['open_questions']} / {m['total_questions']} <span style="font-size:13px;font-weight:600;">còn mở</span></div>
          <div class="sub">Rà soát ngày {rev_vi}: {m['resolved_questions']} câu đã quy định • Mở: {', '.join(m['open_question_ids'])}</div>
        </div>
      </div>

      <div class="sec-head">
        <span>1. SỐ LIỆU CHỈ SỐ CHÍNH &amp; CHỈ SỐ THÀNH PHẦN (VI)</span>
        <span>1. PRIMARY INDEX &amp; SUB-INDEX READOUT (EN)</span>
      </div>
      <div class="bilingual">
        <div>
          <p>{n_vi['p1_exec']}</p>
          <p>{n_vi['p2_sub_and_ledger']}</p>
        </div>
        <div>
          <p>{n_en['p1_exec']}</p>
          <p>{n_en['p2_sub_and_ledger']}</p>
        </div>
      </div>

      {f"<div class='sig-box'><strong>Danh mục URL ứng viên trong tuần ({wk_range_vi}, tóm tắt chủ đề tự động — không phải tiêu đề nguyên văn):</strong><ul>{sig_html}</ul></div>" if sig_html else ""}

      <div class="sec-head">
        <span>2. TIN QUỐC TẾ, {m['total_questions']} CÂU HỎI PHÁP LÝ &amp; GIỚI HẠN MÔ HÌNH (VI)</span>
        <span>2. FOREIGN COUNTS, {m['total_questions']} LEGAL QUESTIONS &amp; MODEL LIMITS (EN)</span>
      </div>
      <div class="bilingual">
        <div>
          <p>{n_vi['p3_regime_context']}</p>
          <p>{n_vi['p4_method_guard']}</p>
        </div>
        <div>
          <p>{n_en['p3_regime_context']}</p>
          <p>{n_en['p4_method_guard']}</p>
        </div>
      </div>

      <div class="sec-head">
        <span>3. BẢNG SỐ ĐẾM TRÊN 10 BÁO TRONG NƯỚC ({wk_range_vi})</span>
        <span>3. 10-NEWSPAPER WEEKLY ARTICLE COUNTS</span>
      </div>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Đầu báo quốc gia / Newspaper</th>
              <th style="text-align:right">Tổng mục XML Sitemap</th>
              <th style="text-align:right">Bài viết về chính sách DARA (n)</th>
              <th style="text-align:right">Bài gắn nhãn nêu bất định DARU (n)</th>
            </tr>
          </thead>
          <tbody>
            {rows_html}
          </tbody>
        </table>
      </div>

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
        f.write(html)


def write_english_html_report(payload: dict[str, Any], out_html: str) -> None:
    m = payload["metrics"]
    n_en = payload["narrative"]["en"]
    lr = payload["legal_review"]
    rev_en = lr["reviewed_date"] if lr["verified"] and lr["reviewed_date"] else "unverified"

    rows_html = "".join(
        f"<tr><td><strong>{o['name_en']}</strong> <span style='color:#64748b;font-size:12px;'>({o['code']})</span></td>"
        f"<td style='text-align:right'>{fmt_int_en(o['tot_raw'])}</td>"
        f"<td style='text-align:right'>{o['dara']}</td>"
        f"<td style='text-align:right;font-weight:700;'>{o['daru']}</td></tr>"
        for o in payload["outlets"]
    )
    sig_html = "".join(
        f"<li><span style='color:#64748b;font-size:12px;'>[{s['pub_date']} • {s['outlet_en']}]</span> "
        f"<strong>{s['category_en']}</strong> — Automated topic summary (from URL slug): {s['theme_en']} "
        f"(<a href='{s['url']}' target='_blank' rel='noopener' style='color:#006859;'>Open source article ↗</a>)</li>"
        for s in payload.get("week_signals", [])[:6]
    )

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>VN-DARU — Automated Weekly Data Bulletin ({payload['week_start']} to {payload['week_end']})</title>
  <meta name="description" content="Automated weekly data bulletin for ISO week {payload['week_start']} to {payload['week_end']} of the Vietnam Digital-Asset Regulatory Uncertainty Index (VN-DARU, CC BY 4.0)." />
  <link rel="canonical" href="https://vhm43564h.github.io/VN-DARU-2/reports/VN_DARU_Weekly_Report_Latest_EN.html" />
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
        <a class="btn" href="VN_DARU_Weekly_Report_Latest.html">Bilingual / VI ↗</a>
        <a class="btn btn-primary" href="VN_DARU_Weekly_Report_Latest_EN.pdf" download>↓ Download PDF (2 pages, EN)</a>
        <button class="btn" onclick="window.print()">Print / Save PDF</button>
      </div>
    </div>
    <div class="content">
      <div class="disclosure">
        <strong>{payload['automation_disclosure_en']}</strong>
      </div>

      <div class="lead-box">{n_en['lead_brief']}</div>

      <div class="kpis">
        <div class="kpi">
          <div class="lbl">13-Week Weekly Mean (vs. 100 Baseline)</div>
          <div class="val">{fmt_num_en(m['ma13_daru'])}</div>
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

      {f"<div class='sig-box'><strong>Recorded Candidate URLs During Week ({payload['week_start']} to {payload['week_end']} — automated topic summary from URL slug, not verbatim newspaper headline):</strong><ul>{sig_html}</ul></div>" if sig_html else ""}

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

      <div class="disclaimer">
        <p style="margin:0;">{payload['disclaimer_en']}</p>
      </div>
    </div>
  </div>
</body>
</html>
"""
    with open(out_html, "w", encoding="utf-8", newline="\n") as f:
        f.write(html)


def write_pdf_report(payload: dict[str, Any], out_pdf: str) -> None:
    plt.rcParams["font.sans-serif"] = ["DejaVu Sans", "Arial", "Liberation Sans"]
    plt.rcParams["axes.unicode_minus"] = False

    m = payload["metrics"]
    t52 = payload["tail52"]
    n_vi = payload["narrative"]["vi"]
    n_en = payload["narrative"]["en"]
    lr = payload["legal_review"]
    wk_range_vi = fmt_week_range_vi(payload["week_start"], payload["week_end"], include_year=True)
    rev_vi = fmt_date_vi(lr["reviewed_date"]) if lr["verified"] and lr["reviewed_date"] else "chưa xác minh"

    def _wrap(s: str, width: int = 114) -> str:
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
            f"VN-DARU DỮ LIỆU MỞ (v2.3.5)  •  BẢN TIN DỮ LIỆU TUẦN TỰ ĐỘNG ({wk_range_vi} · KỲ {fmt_date_vi(payload['closing_monday_cycle'])})",
            color="#6edac4",
            fontsize=7.3,
            fontweight="bold",
            transform=ax_ban.transAxes,
        )
        ax_ban.text(
            0.02,
            0.43,
            "Bản tin số liệu tuần tự động (tách biệt với nhận định có chữ ký tác giả)",
            color="white",
            fontsize=10.2,
            fontweight="bold",
            transform=ax_ban.transAxes,
        )
        ax_ban.text(
            0.02,
            0.13,
            f"Đồng tác giả dữ liệu: Huỳnh Tấn Tới & Trần Thị Mỹ Hướng  •  DOI: 10.5281/zenodo.24855725  •  Built: {payload['generated_at_ict']}",
            color="#cbd5e1",
            fontsize=6.3,
            transform=ax_ban.transAxes,
        )

        kpi_specs = [
            (
                "BÌNH QUÂN 13 TUẦN (GỐC = 100)",
                f"{fmt_num_vi(m['ma13_daru'])}",
                f"Gộp 13T: {fmt_num_vi(m['pooled13_daru'])} [{fmt_num_vi(m['ci13_lo'])}; {fmt_num_vi(m['ci13_hi'])}] (n={m['n_daru_13w']})",
                "#102e49",
            ),
            (
                f"TUẦN CUỐI ({wk_range_vi})",
                f"{fmt_num_vi(m['vn_daru'])}",
                f"{m['n_daru_stories']} bài DARU / {m['n_dara_stories']} bài chính sách [{fmt_num_vi(m['ci95_lo'])}; {fmt_num_vi(m['ci95_hi'])}]",
                "#006859",
            ),
            (
                f"{m['total_questions']} CÂU HỎI PHÁP LÝ (RÀ SOÁT {rev_vi})",
                f"{m['open_questions']} / {m['total_questions']}",
                f"Mở: {', '.join(m['open_question_ids'])}",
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
            ax_k.text(0.04, 0.76, klbl, color="#455e69", fontsize=6.2, fontweight="bold", transform=ax_k.transAxes)
            ax_k.text(0.04, 0.36, kval, color=kcol, fontsize=12.0, fontweight="bold", transform=ax_k.transAxes)
            ax_k.text(0.04, 0.09, ksub, color="#334155", fontsize=5.9, transform=ax_k.transAxes)

        ax_ts = fig1.add_axes([0.075, 0.575, 0.875, 0.210])
        x_idx = np.arange(len(t52["weeks"]))
        daru_arr = np.array(t52["daru"], dtype=float)
        dara_arr = np.array(t52["dara"], dtype=float)
        ma13_arr = pd.Series(daru_arr).rolling(13, min_periods=1).mean().values
        ax_ts.fill_between(x_idx, t52["ci_lo"], t52["ci_hi"], color="#99f6e4", alpha=0.35, label="Khoảng Jeffreys 95% đơn tuần")
        ax_ts.bar(x_idx, daru_arr, color="#14766b", alpha=0.58, width=0.72, label="VN-DARU tuần")
        ax_ts.plot(x_idx, ma13_arr, color="#102e49", lw=1.9, label="VN-DARU (bình quân 13 tuần)")
        ax_ts.plot(x_idx, pd.Series(dara_arr).rolling(13, min_periods=1).mean().values, color="#d97706", lw=1.35, ls="--", label="VN-DARA (bình quân 13 tuần)")
        ax_ts.axhline(100.0, color="#dc2626", lw=0.9, ls=":")
        step_x = max(1, len(x_idx) // 7)
        ticks_x = [i for i in x_idx[::step_x] if (len(x_idx) - 1 - i) >= 5]
        if len(x_idx) > 0:
            ticks_x.append(int(x_idx[-1]))
        tick_lbls = [
            "T2 " + fmt_date_vi((dt.date.fromisoformat(t52["weeks"][i]) + dt.timedelta(days=7)).isoformat())
            if i == int(x_idx[-1])
            else fmt_date_vi((dt.date.fromisoformat(t52["weeks"][i]) + dt.timedelta(days=7)).isoformat())
            for i in ticks_x
        ]
        ax_ts.set_xticks(ticks_x)
        ax_ts.set_xticklabels(tick_lbls, fontsize=6.4)
        ax_ts.tick_params(axis="y", labelsize=7.0)
        ax_ts.set_ylabel("Điểm chỉ số (Gốc = 100)", fontsize=7.2)
        ax_ts.set_title(
            f"52 tuần ISO gần nhất (theo kỳ chốt sáng Thứ Hai; T2 {fmt_date_vi(payload['closing_monday_cycle'])} chốt tuần {wk_range_vi})",
            loc="left",
            fontsize=7.5,
            fontweight="bold",
        )
        ax_ts.legend(loc="upper right", fontsize=6.3, frameon=True, ncol=2)
        ax_ts.spines["top"].set_visible(False)
        ax_ts.spines["right"].set_visible(False)

        ax_txt1 = fig1.add_axes([0.04, 0.055, 0.92, 0.485])
        ax_txt1.axis("off")
        y_cur = 0.99
        for sec_t, body_s in [
            ("KHAI BÁO BẢN TIN DỮ LIỆU TỰ ĐỘNG", DISCLOSURE_VI),
            ("TÓM TẮT NHANH", n_vi["lead_brief"]),
            ("1. SỐ LIỆU CHỈ SỐ CHÍNH (13 TUẦN & TUẦN CUỐI — VI)", n_vi["p1_exec"]),
            ("2. PRIMARY INDEX READOUT (13-WEEK & SINGLE-WEEK — EN)", n_en["p1_exec"]),
        ]:
            ax_txt1.text(0.0, y_cur, sec_t, color="#102e49", fontsize=7.5, fontweight="bold", va="top", transform=ax_txt1.transAxes)
            y_cur -= 0.032
            wrapped = _wrap(body_s, 114)
            ax_txt1.text(0.0, y_cur, wrapped, color="#1e293b", fontsize=6.75, va="top", linespacing=1.20, transform=ax_txt1.transAxes)
            y_cur -= 0.029 * (wrapped.count("\n") + 1.75)

        fig1.text(
            0.5,
            0.022,
            "Trang 1 / 2  •  VN-DARU v2.3.5 (DOI: 10.5281/zenodo.24855725)  •  Bản tin dữ liệu tự động; không phải tư vấn đầu tư hay tư vấn pháp lý",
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
            f"3. BẢNG SỐ ĐẾM TRÊN 10 BÁO TRONG NƯỚC ({wk_range_vi})",
            color="#102e49",
            fontsize=8.3,
            fontweight="bold",
            va="top",
            transform=ax_p2.transAxes,
        )

        tbl_data = [["Mã báo", "Đầu báo quốc gia / Newspaper", "Tổng URL Sitemap", "Bài chính sách DARA", "Bài bất định DARU"]]
        for o in payload["outlets"]:
            tbl_data.append([o["code"], f"{o['name_vi']} ({o['name_en']})", fmt_int_vi(o["tot_raw"]), str(o["dara"]), str(o["daru"])])

        tbl = ax_p2.table(
            cellText=tbl_data[1:],
            colLabels=tbl_data[0],
            colWidths=[0.13, 0.41, 0.16, 0.15, 0.15],
            bbox=[0.0, 0.730, 1.0, 0.240],
            cellLoc="center",
        )
        tbl.auto_set_font_size(False)
        tbl.set_fontsize(6.9)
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

        y2 = 0.695
        for sec_t, body_s in [
            (f"4. CHỈ SỐ THÀNH PHẦN & {m['total_questions']} CÂU HỎI PHÁP LÝ CẦN THEO DÕI (VI)", n_vi["p2_sub_and_ledger"] + " " + n_vi["p3_regime_context"]),
            ("5. GIỚI HẠN MÔ HÌNH & TRẠNG THÁI DỮ LIỆU (VI)", n_vi["p4_method_guard"]),
            (f"6. SUB-INDICES, {m['total_questions']} LEGAL QUESTIONS & MODEL LIMITS (EN)", n_en["p2_sub_and_ledger"] + " " + n_en["p3_regime_context"] + " " + n_en["p4_method_guard"]),
            ("MIỄN TRỪ TRÁCH NHIỆM / DISCLAIMER", DISCLAIMER_VI + " " + DISCLAIMER_EN),
        ]:
            ax_p2.text(0.0, y2, sec_t, color="#102e49", fontsize=7.5, fontweight="bold", va="top", transform=ax_p2.transAxes)
            y2 -= 0.022
            wrapped2 = _wrap(body_s, 115)
            ax_p2.text(0.0, y2, wrapped2, color="#1e293b", fontsize=6.8, va="top", linespacing=1.19, transform=ax_p2.transAxes)
            y2 -= 0.0175 * (wrapped2.count("\n") + 1.8)

        fig2.text(0.5, 0.022, "Trang 2 / 2  •  https://vhm43564h.github.io/VN-DARU-2/  •  DOI: 10.5281/zenodo.24855725", ha="center", color="#64748b", fontsize=6.5)
        pdf.savefig(fig2)
        plt.close(fig2)


def write_english_pdf_report(payload: dict[str, Any], out_pdf: str) -> None:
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
                "SINGLE WEEK (SPARSE)",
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
            ("2. TOPIC SUB-INDEX READINGS (MONTHLY/QUARTERLY AGGREGATION RECOMMENDED)", n_en["p2_sub_and_ledger"]),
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
            f"3. 10-NEWSPAPER WEEKLY ARTICLE COUNTS ({payload['week_start']} TO {payload['week_end']})",
            color="#102e49",
            fontsize=8.4,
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
            bbox=[0.0, 0.720, 1.0, 0.248],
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

        y2 = 0.680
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
      - If it carries `ERRATUM_LOCKED`, writes `VN_DARU_Report_<week>[_EN]_rev1.md` instead.
      - Otherwise, preserves existing archive file intact unless `--force-archive-revision` writes `_revN.md`.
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
        writer(payload, rev_p)
        return rev_p

    # Existing archive without erratum lock: preserve original historical snapshot untouched
    return base_p


def save_period_snapshot(repo_root: str, payload: dict[str, Any]) -> str:
    """
    Saves an immutable per-period JSON snapshot (`docs/data/period_snapshots/<week_start>.json`)
    with a deterministic data fingerprint (`data_fingerprint_sha256`) so past bulletins and
    signed Monday Notes never depend solely on `Latest`.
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

    # Preserve original `generated_at_ict` if data fingerprint did not change!
    if snap_p.is_file():
        try:
            old_snap = json.loads(snap_p.read_text(encoding="utf-8"))
            if old_snap.get("data_fingerprint_sha256") == data_sha and old_snap.get("generated_at_ict"):
                snap_obj["first_recorded_at_ict"] = old_snap.get("first_recorded_at_ict") or old_snap["generated_at_ict"]
        except Exception:
            pass
    snap_obj.setdefault("first_recorded_at_ict", payload["generated_at_ict"])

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

    json_p = os.path.join(data_dir, "vndaru_weekly_report.json")
    preserved_ts = None
    if args.preserve_timestamp and os.path.isfile(json_p):
        try:
            old_rep = json.loads(Path(json_p).read_text(encoding="utf-8"))
            preserved_ts = old_rep.get("generated_at_ict")
        except Exception:
            preserved_ts = None

    payload = build_report_payload(repo_root, generated_at_ict=preserved_ts)
    data_sha = save_period_snapshot(repo_root, payload)
    payload["data_fingerprint_sha256"] = data_sha

    # Also ensure historical snapshots exist for weeks >= 307 (`2026-11-23`, `2026-11-30`, `2026-12-07`)
    for hist_idx in range(307, payload["n_total_weeks"] - 1):
        hist_p = build_report_payload(repo_root, target_week_idx=hist_idx, generated_at_ict=payload["generated_at_ict"])
        save_period_snapshot(repo_root, hist_p)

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
