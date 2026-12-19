"""
VN-DARU Automated Weekly Statistical Summary Generator (v2.3.5)
---------------------------------------------------------------
Follows strict academic & statistical reporting rules:
  1. Purely descriptive mapping to exact data fields (zero causal claims; forbids verbs like
     "phản ánh", "cho thấy tác động", "chuyển trọng tâm", "thúc đẩy").
  2. Minimum signal threshold: comments on directional movement ONLY when the 4-week average
     falls outside the 13-week pooled Jeffreys 95% interval and >=4 DARU articles are observed in 4 weeks;
     otherwise explicitly reports low coverage volume and insufficient evidence for trend inference.
  3. Topic summaries derived from URL slugs are NEVER placed in quotation marks and are explicitly
     labeled "Tóm tắt chủ đề (tự động từ URL):" / "Automated topic summary (from URL):".
  4. Prominent AI & Automation Disclosure at the top of every output.
  5. Every index value is accompanied by article count (n) and Jeffreys 95% interval (never "95% CI").
  6. Distinguishes scheduled Monday 08:00 ICT cron runs from actual file build timestamps.
"""

import datetime as dt
import json
import os
import re
import textwrap

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
import numpy as np
import pandas as pd
from vndaru_stats import active_series_vec, compute_13w_summary, jeffreys_bounds_scaled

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
    "Khai báo tự động hóa: Văn bản và bảng số liệu dưới đây được tạo tự động bằng quy tắc định sẵn từ tệp dữ liệu "
    "và bộ phân loại văn bản, chưa qua biên tập thủ công của nhóm tác giả. Do chuỗi theo tuần có độ thưa cao "
    "(152/308 tuần bằng 0), người đọc nên sử dụng trung bình 13 tuần hoặc số liệu gộp theo tháng, quý."
)
DISCLOSURE_EN = (
    "Automation disclosure: The text and statistical tables below are generated automatically from the dataset "
    "and text classifier via deterministic templates, without manual author editing. Because weekly counts are sparse "
    "(152/308 weeks equal zero), readers should rely on 13-week averages or monthly/quarterly aggregates."
)
DISCLAIMER_VI = (
    "Miễn trừ trách nhiệm: Quan điểm thuộc về các tác giả, không đại diện cho Agribank hay Trường Đại học Ngân hàng TP.HCM. "
    "Nội dung không phải tư vấn đầu tư hay tư vấn pháp lý. Dữ liệu và báo cáo tự động được cung cấp nguyên trạng và có thể có sai sót."
)
DISCLAIMER_EN = (
    "Disclaimer: Views expressed are the authors' own and do not represent Agribank or the Banking University of Ho Chi Minh City. "
    "Nothing herein constitutes investment or legal advice. Data and automated summaries are provided as is and may contain errors."
)


def classify_story_theme(url: str, row: pd.Series) -> tuple[str, str, str, str]:
    """Returns `(category_vi, category_en, summary_vi, summary_en)` — author/system topic labels, NEVER verbatim titles."""
    u = str(url).lower()
    is_vn = int(row.get("pred_2_is_vn_reg", 0)) == 1
    is_crime = int(row.get("pred_6_crime_only", 0)) == 1 or any(x in u for x in ("lua-dao", "bat-tam-giam", "chiem-doat", "shark-binh"))
    is_fgn_geo = any(x in u for x in ("han-quoc", "hoa-ky", "sec-", "fed-", "-fed-", "mica", "chau-au", "singapore", "hong-kong", "nhat-ban", "trung-quoc"))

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


def extract_recent_media_signals(dl_dir: str, target_week: str, recent_weeks: list[str]) -> tuple[list[dict], list[dict]]:
    man_p = os.path.join(dl_dir, "VN_DARU_Article_Manifest_Public.csv")
    if not os.path.isfile(man_p):
        return [], []
    df_m = pd.read_csv(man_p, low_memory=False)
    df_m = df_m[df_m["in_sitemap_10"] == True].copy()
    if "is_unique_paper_story_week" in df_m.columns:
        df_m = df_m[df_m["is_unique_paper_story_week"] == 1]

    def _rows_to_signals(sub_df: pd.DataFrame, limit: int = 16) -> list[dict]:
        if sub_df.empty:
            return []
        sub_df = sub_df.copy()
        sub_df["u_low"] = sub_df["url"].astype(str).str.lower()
        sub_df["rank_score"] = (
            sub_df["pred_3_is_vn_strict_u"] * 3.0
            + sub_df["pred_2_is_vn_reg"] * 1.8
            + sub_df["pred_1_is_reg"] * 0.9
            + sub_df["prob_3_is_vn_strict_u"]
        )
        sub_df = sub_df.sort_values(["pub_date", "rank_score"], ascending=[False, False]).head(limit)
        out = []
        for _, r in sub_df.iterrows():
            cat_vi, cat_en, sum_vi, sum_en = classify_story_theme(r["url"], r)
            paper_c = str(r.get("sitemap_paper", ""))
            u_low = str(r.get("url", "")).lower()
            is_fgn_url = any(x in u_low for x in ("han-quoc", "hoa-ky", "chau-au", "singapore", "hong-kong", "nhat-ban", "trung-quoc", "fed-"))
            eff_vn_reg = 0 if is_fgn_url else int(r.get("pred_2_is_vn_reg", 0))
            out.append({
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
            })
        return out

    wk_signals = _rows_to_signals(df_m[(df_m["week"] == target_week) & (df_m["pred_1_is_reg"] == 1)], limit=10)
    recent_signals = _rows_to_signals(df_m[(df_m["week"].isin(recent_weeks)) & (df_m["pred_1_is_reg"] == 1)], limit=16)
    return wk_signals, recent_signals


def build_report_payload(repo_root: str) -> dict:
    dl_dir = os.path.join(repo_root, "docs", "downloads")
    cfg_path = os.path.join(repo_root, "models", "v22_scaling_constants.json")
    wk = pd.read_csv(os.path.join(dl_dir, "VN_DARU_Weekly_Index.csv"))
    p10 = pd.read_csv(os.path.join(dl_dir, "VN_DARU_10Papers_Panel.csv"))
    led = pd.read_csv(os.path.join(dl_dir, "tab_licensing_open_questions_ledger.csv"))
    sc_cfg = json.load(open(cfg_path, "r", encoding="utf-8"))
    mu_u = float(sc_cfg["mu_rate_daru_per10k"])

    u_vec = active_series_vec(wk)
    dara_vec = wk["VN_DARA"].astype(float).values
    idx_last = len(wk) - 1
    row_last = wk.iloc[idx_last]
    p10_last = p10.iloc[idx_last]

    wk_start = str(row_last["week"])
    wk_end = (dt.date.fromisoformat(wk_start) + dt.timedelta(days=6)).isoformat()
    is_realtime_row = bool(pd.isna(row_last.get("VN_DARU", np.nan)))
    mode_tag = "provisional_onesided" if is_realtime_row else "frozen_v235_centered"

    s13 = compute_13w_summary(wk, mu_u)
    val_u = round(float(u_vec[idx_last]), 2)
    ma4_u = round(float(np.nanmean(u_vec[max(0, idx_last - 3):idx_last + 1])), 2)
    ma13_u = s13["ma13_daru"]
    ma13_dara = s13["ma13_dara"]
    n_daru_13w = s13["n_daru_13w"]
    n_dara_13w = s13["n_dara_13w"]
    ci13_lo = s13["ci13_lo"]
    ci13_hi = s13["ci13_hi"]

    n_daru = int(round(float(row_last.get("n_daru_stories", 0))))
    n_dara = int(round(float(row_last.get("n_dara_stories", 0))))
    n_fgn = int(round(float(row_last.get("n_foreign_stories", 0))))
    fgn_rate = round(float(row_last.get("RATE_foreign_reg_per10k", 0.0)), 2)
    fgn_rate_ma13 = round(float(wk["RATE_foreign_reg_per10k"].iloc[max(0, idx_last - 12):idx_last + 1].mean()), 2)

    w4_slice = wk.iloc[max(0, idx_last - 3):idx_last + 1]
    w13_slice = wk.iloc[max(0, idx_last - 12):idx_last + 1]
    n_daru_4w = int(w4_slice["n_daru_stories"].sum())

    denom_used = (
        float(row_last["tot_10papers_stab"])
        if pd.notna(row_last.get("tot_10papers_stab", np.nan))
        else float(row_last["tot_10papers_onesided"])
    )

    if pd.notna(row_last.get("VN_DARU_ci95_lo", np.nan)) and pd.notna(row_last.get("VN_DARU_ci95_hi", np.nan)):
        ci_lo = round(float(row_last["VN_DARU_ci95_lo"]), 2)
        ci_hi = round(float(row_last["VN_DARU_ci95_hi"]), 2)
    else:
        ci_lo, ci_hi = jeffreys_bounds_scaled(n_daru, denom_used, mu_u)

    val_dara = round(float(dara_vec[idx_last]), 2)
    ma4_dara = round(float(np.nanmean(dara_vec[max(0, idx_last - 3):idx_last + 1])), 2)

    sub_lic_exo = round(float(row_last.get("SUB_licensing_Exo", 0.0)), 2)
    sub_aml = round(float(row_last.get("SUB_aml_fatf", 0.0)), 2)
    sub_tax = round(float(row_last.get("SUB_tax_accounting", 0.0)), 2)
    sub_prop = round(float(row_last.get("SUB_property_payment", 0.0)), 2)

    ma13_lic = round(float(w13_slice["SUB_licensing_Exo"].mean()), 2)
    ma13_aml = round(float(w13_slice["SUB_aml_fatf"].mean()), 2)
    ma13_tax = round(float(w13_slice["SUB_tax_accounting"].mean()), 2)
    ma13_prop = round(float(w13_slice["SUB_property_payment"].mean()), 2)

    open_rows = led[led["adjudicated_status"] == "OPEN"]
    open_q_now = int(len(open_rows))
    total_q = int(len(led))
    resolved_q = total_q - open_q_now

    recent_4_weeks = wk["week"].iloc[max(0, idx_last - 3):idx_last + 1].astype(str).tolist()
    wk_signals, recent_signals = extract_recent_media_signals(dl_dir, wk_start, recent_4_weeks)

    outlets_breakdown = []
    active_daru_vi, active_daru_en = [], []
    for code, name_en, name_vi in OUTLET_META:
        tot_r = int(p10_last.get(f"tot_raw_{code}", 0))
        c_r = int(p10_last.get(f"dara_{code}", 0))
        c_u = int(p10_last.get(f"daru_{code}", 0))
        outlets_breakdown.append({
            "code": code, "name_en": name_en, "name_vi": name_vi,
            "tot_raw": tot_r, "dara": c_r, "daru": c_u,
        })
        if c_u > 0:
            active_daru_vi.append(f"{name_vi} (n = {c_u})")
            active_daru_en.append(f"{name_en} (n = {c_u})")

    # Rule 2: Strict Minimum Statistical Threshold Check (4W-MA vs 13W Pooled Jeffreys Interval)
    if n_daru_4w >= 4 and ma4_u > ci13_hi:
        trend_clause_vi = (
            f"Trung bình 4 tuần ({ma4_u:.2f}, tổng n = {n_daru_4w} bài) nằm cao hơn cận trên khoảng Jeffreys 95% gộp 13 tuần "
            f"([{ci13_lo:.2f}; {ci13_hi:.2f}], trung bình 13 tuần đạt {ma13_u:.2f} với tổng n = {n_daru_13w} bài)."
        )
        trend_clause_en = (
            f"The 4-week average ({ma4_u:.2f}, total n = {n_daru_4w} articles) exceeds the upper bound of the 13-week pooled "
            f"Jeffreys 95% interval ([{ci13_lo:.2f}, {ci13_hi:.2f}], 13-week mean {ma13_u:.2f} across n = {n_daru_13w} articles)."
        )
    elif n_daru_4w >= 4 and ma4_u < ci13_lo:
        trend_clause_vi = (
            f"Trung bình 4 tuần ({ma4_u:.2f}, tổng n = {n_daru_4w} bài) nằm thấp hơn cận dưới khoảng Jeffreys 95% gộp 13 tuần "
            f"([{ci13_lo:.2f}; {ci13_hi:.2f}], trung bình 13 tuần đạt {ma13_u:.2f} với tổng n = {n_daru_13w} bài)."
        )
        trend_clause_en = (
            f"The 4-week average ({ma4_u:.2f}, total n = {n_daru_4w} articles) lies below the lower bound of the 13-week pooled "
            f"Jeffreys 95% interval ([{ci13_lo:.2f}, {ci13_hi:.2f}], 13-week mean {ma13_u:.2f} across n = {n_daru_13w} articles)."
        )
    else:
        trend_clause_vi = (
            f"Mức đưa tin trong tuần thấp (n = {n_daru} bài bất định; tổng 4 tuần n = {n_daru_4w} bài) và trung bình 4 tuần ({ma4_u:.2f}) "
            f"nằm trong khoảng Jeffreys 95% gộp 13 tuần ([{ci13_lo:.2f}; {ci13_hi:.2f}], trung bình 13 tuần đạt {ma13_u:.2f} trên n = {n_daru_13w} bài); "
            f"không đủ dữ liệu để nhận định thay đổi xu hướng."
        )
        trend_clause_en = (
            f"Weekly coverage volume is low (n = {n_daru} uncertainty article(s); 4-week total n = {n_daru_4w}) and the 4-week average ({ma4_u:.2f}) "
            f"lies within the 13-week pooled Jeffreys 95% interval ([{ci13_lo:.2f}, {ci13_hi:.2f}], 13-week mean {ma13_u:.2f} across n = {n_daru_13w} articles); "
            f"data are insufficient to infer a trend change."
        )

    # Rule 1 & 3: Purely descriptive counts, NO quotation marks around automated summaries
    dom_sigs = [s for s in wk_signals if s["is_vn_reg"] == 1 and s["is_crime_only"] == 0]
    if dom_sigs:
        dom_list_vi = "; ".join(f"{s['outlet_vi']} ({s['pub_date']}) — Tóm tắt chủ đề: {s['headline_vi'].lower()}" for s in dom_sigs[:3])
        dom_note_vi = f"Các URL ứng viên nội địa trong tuần gồm: {dom_list_vi}."
        dom_list_en = "; ".join(f"{s['outlet_en']} ({s['pub_date']}) — Topic summary: {s['theme_en']}" for s in dom_sigs[:3])
        dom_note_en = f"Recorded domestic candidate URLs during the week include: {dom_list_en}."
    else:
        dom_note_vi = "Không ghi nhận URL ứng viên chính sách nội địa mới trong tuần."
        dom_note_en = "No new domestic policy candidate URLs were recorded during the week."

    p1_vi = (
        f"Trong tuần ISO từ {wk_start} đến {wk_end}, trung bình 13 tuần gần nhất của chỉ số VN-DARU đạt {ma13_u:.2f} "
        f"(tổng n = {n_daru_13w} bài được phân loại bất định trên 13 tuần; khoảng Jeffreys 95% gộp 13 tuần: [{ci13_lo:.2f}; {ci13_hi:.2f}], "
        f"chuẩn lịch sử 2021–2026 = 100,00). Riêng tuần {wk_start} – {wk_end} ghi nhận giá trị {val_u:.2f} với n = {n_daru} bài bất định "
        f"(khoảng Jeffreys 95% của tuần: [{ci_lo:.2f}; {ci_hi:.2f}]; đầu báo ghi nhận: {', '.join(active_daru_vi) if active_daru_vi else 'không có'}) "
        f"trên mẫu số chuẩn hóa {int(round(denom_used)):,d} bài của 10 đầu báo quốc gia; số bài chú ý pháp lý nội địa VN-DARA là n = {n_dara} bài "
        f"(chỉ số tuần = {val_dara:.2f}; trung bình 13 tuần = {ma13_dara:.2f}, n = {n_dara_13w} bài). {trend_clause_vi} {dom_note_vi}"
    )
    p1_en = (
        f"For the ISO week {wk_start} to {wk_end}, the trailing 13-week mean of VN-DARU stands at {ma13_u:.2f} "
        f"(total n = {n_daru_13w} classified uncertainty articles over 13 weeks; 13-week pooled Jeffreys 95% interval: [{ci13_lo:.2f}, {ci13_hi:.2f}], "
        f"2021–2026 baseline = 100.00). The single-week reading for {wk_start} – {wk_end} is {val_u:.2f} based on n = {n_daru} classified uncertainty article(s) "
        f"(single-week Jeffreys 95% interval: [{ci_lo:.2f}, {ci_hi:.2f}]; outlet(s): {', '.join(active_daru_en) if active_daru_en else 'none'}) "
        f"across {int(round(denom_used)):,d} standardized articles from 10 national newspapers; domestic regulatory-attention stories total n = {n_dara} "
        f"(weekly VN-DARA = {val_dara:.2f}; 13-week mean = {ma13_dara:.2f}, n = {n_dara_13w}). {trend_clause_en} {dom_note_en}"
    )

    p2_vi = (
        f"Giá trị tuần đơn lẻ của 4 chỉ số con theo nhóm chủ đề (chỉ dùng tham khảo, khuyến nghị gộp theo quý): "
        f"Cấp phép loại trừ bài nêu tên 85 doanh nghiệp mẫu (SUB_licensing_Exo) = {sub_lic_exo:.2f} (trung bình 13 tuần: {ma13_lic:.2f}); "
        f"Phòng chống rửa tiền & giám sát (SUB_aml_fatf) = {sub_aml:.2f} (trung bình 13 tuần: {ma13_aml:.2f}); "
        f"Thuế & kế toán (SUB_tax_accounting) = {sub_tax:.2f} (trung bình 13 tuần: {ma13_tax:.2f}); "
        f"Quy chế tài sản & thanh toán (SUB_property_payment) = {sub_prop:.2f} (trung bình 13 tuần: {ma13_prop:.2f})."
    )
    p2_en = (
        f"Single-week sub-index readings by topic (reported for completeness; quarterly aggregation is recommended): "
        f"Firm-excluded licensing (SUB_licensing_Exo) = {sub_lic_exo:.2f} (13-week mean: {ma13_lic:.2f}); "
        f"AML/FATF & supervision (SUB_aml_fatf) = {sub_aml:.2f} (13-week mean: {ma13_aml:.2f}); "
        f"Tax & accounting (SUB_tax_accounting) = {sub_tax:.2f} (13-week mean: {ma13_tax:.2f}); "
        f"Civil property & payment (SUB_property_payment) = {sub_prop:.2f} (13-week mean: {ma13_prop:.2f})."
    )

    legal_rev_iso = "2026-11-29"
    legal_rev_vi = "29/11/2026"
    p3_vi = (
        f"Số bài viết đề cập pháp lý hoặc thị trường tài sản số nước ngoài trên 10 đầu báo quốc gia trong tuần là n = {n_fgn} bài "
        f"(tỷ suất {fgn_rate:.2f} trên 10.000 bài; trung bình 13 tuần: {fgn_rate_ma13:.2f} trên 10.000 bài; các bài này đã được loại trừ khỏi VN-DARU). "
        f"Trên Sổ cái 19 câu hỏi pháp lý theo dõi qua 16 văn bản quy phạm (ngày rà soát pháp lý thủ công gần nhất: {legal_rev_vi}, tách riêng với tuần dữ liệu tin tức {wk_start} – {wk_end}), {resolved_q}/19 câu hỏi ở trạng thái đã quy định (RESOLVED) "
        f"và {open_q_now}/19 câu hỏi ở trạng thái đang mở (OPEN: mã Q03, Q07, Q10b, Q11, Q14b, Q14c, Q16)."
    )
    p3_en = (
        f"Articles covering foreign digital-asset regulation or markets across the 10 national outlets totaled n = {n_fgn} this week "
        f"({fgn_rate:.2f} per 10,000 articles; 13-week mean: {fgn_rate_ma13:.2f} per 10,000 articles; excluded by construction from VN-DARU). "
        f"In the 19-question statutory ledger tracked across 16 legal instruments (last manual legal review: {legal_rev_iso}, separate from latest news week {wk_start} – {wk_end}), {resolved_q}/19 items are coded RESOLVED "
        f"and {open_q_now}/19 items remain OPEN (codes Q03, Q07, Q10b, Q11, Q14b, Q14c, Q16)."
    )

    status_lbl_vi = "dòng nối tiếp tạm tính một phía (is_provisional = 1)" if is_realtime_row else "bản phát hành đóng băng v2.3.5 (is_provisional = 0)"
    status_lbl_en = "provisional one-sided extension (is_provisional = 1)" if is_realtime_row else "frozen release v2.3.5 (is_provisional = 0)"

    p4_vi = (
        f"Giới hạn đo lường & trạng thái phiên bản: Tuần {wk_start} – {wk_end} thuộc {status_lbl_vi}. "
        f"Trên mẫu có gợi ý AI, được đồng tác giả rà soát (N = 150 bài), tỷ lệ đúng trong các bài được gắn nhãn DARU đạt 56% (P = 0,56) và độ nhạy đạt Se = 0,21 "
        f"(khoảng hậu nghiệm 95% [0,09; 0,43]; trên tập huấn luyện N = 400 bài: tỷ lệ đúng trong các bài được gắn nhãn DARU đạt 61%, Se = 0,41). "
        f"Do đó, VN-DARU chỉ đo biến động tương đối theo thời gian của lượng bài được phân loại, không đo số lượng tuyệt đối ngoài tổng thể."
    )
    p4_en = (
        f"Measurement limits & version status: Week {wk_start} – {wk_end} belongs to the {status_lbl_en}. "
        f"Against the N = 150 AI-assisted, co-author-reviewed validation sample, the share of true positives among articles labeled DARU (precision) is P = 0.56 and sensitivity is Se = 0.21 "
        f"(95% posterior interval [0.09, 0.43]; against N = 400 training labels: P = 0.61 and Se = 0.41). "
        f"Accordingly, VN-DARU measures relative over-time variation in classified press coverage rather than absolute population counts."
    )

    narrative_vi = {
        "headline": (
            f"Tổng hợp số liệu tuần {wk_start} – {wk_end}: Trung bình 13 tuần đạt {ma13_u:.2f} (n = {n_daru_13w} bài, khoảng Jeffreys 95%: [{ci13_lo:.2f}; {ci13_hi:.2f}]) "
            f"• Tuần đơn lẻ: {val_u:.2f} (n = {n_daru} bài, [{ci_lo:.2f}; {ci_hi:.2f}])"
        ),
        "p1_exec": p1_vi,
        "p2_sub_and_ledger": p2_vi,
        "p3_regime_context": p3_vi,
        "p4_method_guard": p4_vi,
    }
    narrative_en = {
        "headline": (
            f"Statistical readout ({wk_start} to {wk_end}): 13-week mean {ma13_u:.2f} (n = {n_daru_13w}, Jeffreys 95% interval: [{ci13_lo:.2f}, {ci13_hi:.2f}]) "
            f"• Single week: {val_u:.2f} (n = {n_daru}, [{ci_lo:.2f}, {ci_hi:.2f}])"
        ),
        "p1_exec": p1_en,
        "p2_sub_and_ledger": p2_en,
        "p3_regime_context": p3_en,
        "p4_method_guard": p4_en,
    }

    tail_n = min(52, len(wk))
    wk_tail = wk.iloc[-tail_n:].copy()
    u_tail = u_vec[-tail_n:]
    dara_tail = dara_vec[-tail_n:]
    lo_tail, hi_tail = [], []
    for _, r_t in wk_tail.iterrows():
        if pd.notna(r_t.get("VN_DARU_ci95_lo", np.nan)) and pd.notna(r_t.get("VN_DARU_ci95_hi", np.nan)):
            lo_tail.append(round(float(r_t["VN_DARU_ci95_lo"]), 2))
            hi_tail.append(round(float(r_t["VN_DARU_ci95_hi"]), 2))
        else:
            dm_t = float(r_t["tot_10papers_stab"]) if pd.notna(r_t.get("tot_10papers_stab", np.nan)) else float(r_t["tot_10papers_onesided"])
            l_i, h_i = jeffreys_bounds_scaled(float(r_t.get("n_daru_stories", 0)), dm_t, mu_u)
            lo_tail.append(l_i)
            hi_tail.append(h_i)

    generated_ict = dt.datetime.now(dt.timezone(dt.timedelta(hours=7))).strftime("%Y-%m-%d %H:%M ICT")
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
        "schedule_cron_utc": "0 1 * * 1",
        "schedule_note": "Scheduled weekly append runs Mondays at 08:00 ICT (01:00 UTC)",
        "run_origin": run_origin,
        "generated_at_ict": generated_ict,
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
        "week_start": wk_start,
        "week_end": wk_end,
        "denominator_mode": mode_tag,
        "metrics": {
            "vn_daru": val_u,
            "ci95_lo": ci_lo,
            "ci95_hi": ci_hi,
            "ma4_daru": ma4_u,
            "ma13_daru": ma13_u,
            "ci13_lo": ci13_lo,
            "ci13_hi": ci13_hi,
            "n_daru_4w": n_daru_4w,
            "n_daru_13w": n_daru_13w,
            "n_dara_13w": n_dara_13w,
            "vn_dara": val_dara,
            "ma4_dara": ma4_dara,
            "ma13_dara": ma13_dara,
            "n_daru_stories": n_daru,
            "n_dara_stories": n_dara,
            "n_foreign_stories": n_fgn,
            "tot_articles_stab": round(denom_used, 1),
            "sub_licensing_exo": sub_lic_exo,
            "sub_aml_fatf": sub_aml,
            "sub_tax_accounting": sub_tax,
            "sub_property_payment": sub_prop,
            "open_questions": open_q_now,
            "resolved_questions": resolved_q,
            "total_questions": total_q,
        },
        "outlets": outlets_breakdown,
        "week_signals": wk_signals,
        "recent_signals": recent_signals,
        "tail52": {
            "weeks": wk_tail["week"].astype(str).tolist(),
            "daru": [round(float(x), 2) for x in u_tail],
            "dara": [round(float(x), 2) for x in dara_tail],
            "ci_lo": lo_tail,
            "ci_hi": hi_tail,
        },
        "narrative": {
            "vi": narrative_vi,
            "en": narrative_en,
        },
    }


def write_markdown_report(payload: dict, out_md: str):
    m = payload["metrics"]
    n_vi = payload["narrative"]["vi"]
    n_en = payload["narrative"]["en"]

    outlet_lines = "\n".join(
        f"| {o['name_vi']} (`{o['code']}`) | {o['tot_raw']:,} | {o['dara']} | {o['daru']} |"
        for o in payload["outlets"]
    )
    sig_lines = "\n".join(
        f"- `{s['pub_date']}` • {s['outlet_vi']} (*{s['category_vi']}*) — Tóm tắt chủ đề (tự động từ URL): {s['headline_vi'].lower()} ([Liên kết bài gốc]({s['url']}))"
        for s in payload.get("week_signals", [])[:8]
    ) or "- Không ghi nhận URL ứng viên trong tuần."

    md = f"""# VN-DARU — Báo cáo số liệu tuần tự động / Automated Weekly Statistical Summary

> **{payload['automation_disclosure_vi']}**
>
> *{payload['automation_disclosure_en']}*

- **Tuần dữ liệu cuối / Latest ISO Week:** `{payload['week_start']}` đến `{payload['week_end']}` (Tổng `N = {payload['n_total_weeks']}` tuần ISO; tuần đầu bắt đầu `2021-01-04`)
- **Thời điểm tạo tệp / File Build Timestamp:** `{payload['generated_at_ict']}` (`{payload['run_origin']}` • `{payload['schedule_note']}`)
- **Tác giả bộ dữ liệu / Dataset Authors:** Huynh Tan Toi (`0009-0008-2542-6645`) & Tran Thi My Huong (`0009-0000-8579-680X`)
- **DOI bộ dữ liệu (`v2.3.5`):** `https://doi.org/10.5281/zenodo.24855725` (Concept DOI: `https://doi.org/10.5281/zenodo.24855724`) | **URL:** `https://vhm43564h.github.io/VN-DARU-2/`

---

## Bảng tóm tắt chỉ số / Statistical Summary (`{payload['week_start']}` – `{payload['week_end']}`)

| Chỉ tiêu / Metric | Giá trị / Value | Số bài & Khoảng hậu nghiệm / Count & Interval |
|---|---|---|
| **Trung bình 13 tuần gần nhất (`VN-DARU 13W Mean`)** | **`{m['ma13_daru']:.2f}`** | `n = {m['n_daru_13w']}` bài (13 tuần) • Khoảng Jeffreys 95% gộp: `[{m['ci13_lo']:.2f}, {m['ci13_hi']:.2f}]` |
| **Giá trị tuần đơn lẻ (`VN-DARU Single Week`)** | `{m['vn_daru']:.2f}` | `n = {m['n_daru_stories']}` bài • Khoảng Jeffreys 95%: `[{m['ci95_lo']:.2f}, {m['ci95_hi']:.2f}]` |
| **Chỉ số chú ý pháp lý nội địa (`VN-DARA`)** | `{m['vn_dara']:.2f}` (13W: `{m['ma13_dara']:.2f}`) | `n = {m['n_dara_stories']}` bài trong tuần (`n = {m['n_dara_13w']}` bài trong 13 tuần) |
| **Chỉ số con tuần (`Lic-Excl / AML / Tax / Prop`)** | `{m['sub_licensing_exo']:.2f}` / `{m['sub_aml_fatf']:.2f}` / `{m['sub_tax_accounting']:.2f}` / `{m['sub_property_payment']:.2f}` | Khuyến nghị sử dụng theo quý |
| **Sổ cái 19 câu hỏi pháp lý** | `{m['open_questions']} / {m['total_questions']}` đang mở | `{m['resolved_questions']}` câu hỏi đã quy định tại văn bản hiện hành |

---

## I. Tổng hợp mô tả số liệu (Tiếng Việt)

1. **Số liệu chỉ số chính & ngưỡng nhận định:** {n_vi['p1_exec']}

2. **Số liệu các chỉ số thành phần:** {n_vi['p2_sub_and_ledger']}

3. **Số đếm bài quốc tế & trạng thái sổ cái 19 câu hỏi:** {n_vi['p3_regime_context']}

4. **Giới hạn đo lường & trạng thái phiên bản:** {n_vi['p4_method_guard']}

### Danh mục URL ứng viên trong tuần (tóm tắt chủ đề tự động, không phải tiêu đề nguyên văn)
{sig_lines}

---

## II. Descriptive Statistical Summary (English)

1. **Primary Index Readout & Threshold Check:** {n_en['p1_exec']}

2. **Component Sub-Index Readings:** {n_en['p2_sub_and_ledger']}

3. **Foreign Article Counts & 19-Question Statutory Ledger:** {n_en['p3_regime_context']}

4. **Measurement Limits & Version Status:** {n_en['p4_method_guard']}

---

## III. Bảng số đếm trên 10 đầu báo quốc gia (`{payload['week_start']}` – `{payload['week_end']}`)

| Đầu báo quốc gia / Newspaper | Tổng mục XML Sitemap | Số bài `VN-DARA` (`n`) | Số bài `VN-DARU` (`n`) |
|---|---:|---:|---:|
{outlet_lines}

---

*{payload['disclaimer_vi']}*

*{payload['disclaimer_en']}*
"""
    with open(out_md, "w", encoding="utf-8", newline="\n") as f:
        f.write(md)


def write_html_report(payload: dict, out_html: str):
    m = payload["metrics"]
    n_vi = payload["narrative"]["vi"]
    n_en = payload["narrative"]["en"]

    rows_html = "".join(
        f"<tr><td><strong>{o['name_vi']}</strong> <span style='color:#64748b;font-size:12px;'>({o['name_en']})</span></td>"
        f"<td style='text-align:right'>{o['tot_raw']:,}</td>"
        f"<td style='text-align:right'>{o['dara']}</td>"
        f"<td style='text-align:right;font-weight:700;'>{o['daru']}</td></tr>"
        for o in payload["outlets"]
    )
    sig_html = "".join(
        f"<li><span style='color:#64748b;font-size:12px;'>[{s['pub_date']} • {s['outlet_vi']}]</span> "
        f"<strong>{s['category_vi']}</strong> — Tóm tắt chủ đề (tự động từ URL): {s['headline_vi'].lower()} "
        f"(<a href='{s['url']}' target='_blank' rel='noopener' style='color:#1d4ed8;'>Mở bài gốc ↗</a>)</li>"
        for s in payload.get("week_signals", [])[:6]
    )

    html = f"""<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>VN-DARU — Báo cáo số liệu tuần tự động ({payload['week_start']} – {payload['week_end']})</title>
  <meta name="description" content="Báo cáo thống kê mô tả tuần {payload['week_start']} – {payload['week_end']} của chỉ số bất định pháp lý tài sản số Việt Nam (VN-DARU, dữ liệu mở CC-BY 4.0)." />
  <meta property="og:type" content="article" />
  <meta property="og:title" content="VN-DARU — Báo cáo số liệu tuần ({payload['week_start']} – {payload['week_end']})" />
  <meta property="og:description" content="Trung bình 13 tuần đạt {m['ma13_daru']:.2f} (n = {m['n_daru_13w']} bài) • Dữ liệu mở CC-BY 4.0 từ 10 báo quốc gia • DOI: 10.5281/zenodo.24855725." />
  <meta property="og:image" content="https://vhm43564h.github.io/VN-DARU-2/assets/og-preview.png" />
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:image" content="https://vhm43564h.github.io/VN-DARU-2/assets/og-preview.png" />
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif; background:#f8fafc; color:#0f172a; margin:0; padding:24px; line-height:1.58; }}
    .sheet {{ max-width:960px; margin:0 auto; background:#ffffff; border-radius:8px; overflow:hidden; border:1px solid #cbd5e1; }}
    .banner {{ background:#0f172a; color:#ffffff; padding:18px 24px; border-bottom:3px solid #1d4ed8; }}
    .banner h1 {{ font-size:19px; margin:0 0 4px; line-height:1.35; }}
    .banner .sub {{ color:#cbd5e1; font-size:13px; margin-bottom:8px; }}
    .banner .meta {{ font-size:12px; color:#e2e8f0; border-top:1px solid rgba(255,255,255,0.16); padding-top:8px; display:flex; justify-content:space-between; flex-wrap:wrap; gap:8px; }}
    .toolbar {{ background:#f1f5f9; padding:10px 24px; border-bottom:1px solid #cbd5e1; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; font-size:12px; color:#334155; }}
    .btn {{ display:inline-block; padding:5px 12px; border-radius:5px; font-size:12px; font-weight:600; text-decoration:none; cursor:pointer; border:1px solid #cbd5e1; background:#fff; color:#0f172a; }}
    .btn-primary {{ background:#1d4ed8; color:#fff; border-color:#1d4ed8; }}
    .content {{ padding:20px 24px; }}
    .disclosure {{ background:#fffbeb; border:1px solid #fde68a; border-left:4px solid #d97706; padding:10px 14px; border-radius:6px; font-size:12.5px; color:#78350f; margin-bottom:16px; }}
    .kpis {{ display:grid; grid-template-columns:repeat(3,1fr); gap:12px; margin-bottom:18px; }}
    @media (max-width:760px) {{ .kpis {{ grid-template-columns:1fr; }} }}
    .kpi {{ background:#f8fafc; border:1px solid #e2e8f0; border-top:3px solid #0f172a; border-radius:6px; padding:11px 14px; }}
    .kpi .lbl {{ font-size:11.5px; font-weight:700; color:#475569; }}
    .kpi .val {{ font-size:21px; font-weight:800; color:#0f172a; margin:3px 0; }}
    .kpi .sub {{ font-size:11.5px; color:#475569; }}
    .sec-head {{ background:#f1f5f9; color:#0f172a; border-left:4px solid #0f172a; padding:7px 12px; font-size:13px; font-weight:700; margin:18px 0 10px; display:flex; justify-content:space-between; }}
    .bilingual {{ display:grid; grid-template-columns:1fr 1fr; gap:18px; font-size:13.2px; }}
    @media (max-width:800px) {{ .bilingual {{ grid-template-columns:1fr; }} }}
    .bilingual p {{ margin:0 0 10px; text-align:left; }}
    .sig-box {{ background:#f8fafc; border:1px solid #e2e8f0; border-radius:6px; padding:12px 16px; margin-top:14px; font-size:12.8px; }}
    .sig-box ul {{ margin:6px 0 0 18px; padding:0; }}
    .sig-box li {{ margin-bottom:5px; }}
    table {{ width:100%; border-collapse:collapse; font-size:12.6px; margin-top:8px; }}
    th, td {{ border-bottom:1px solid #e2e8f0; padding:7px 9px; text-align:left; }}
    th {{ background:#f1f5f9; font-weight:700; color:#334155; }}
    .disclaimer {{ margin-top:20px; padding-top:12px; border-top:1px solid #cbd5e1; font-size:11.8px; color:#64748b; }}
    @media print {{ body {{ background:#fff; padding:0; }} .toolbar {{ display:none; }} .sheet {{ border:none; }} }}
  </style>
</head>
<body>
  <div class="sheet">
    <div class="banner">
      <h1>VN-DARU: Báo cáo số liệu tuần tự động ({payload['week_start']} – {payload['week_end']})</h1>
      <div class="sub">Automated Weekly Statistical Summary — Dataset v2.3.5 (DOI: 10.5281/zenodo.24855725)</div>
      <div class="meta">
        <span><strong>Tác giả / Authors:</strong> Huynh Tan Toi (0009-0008-2542-6645) &amp; Tran Thi My Huong (0009-0000-8579-680X)</span>
        <span><strong>Thời điểm tạo tệp / Built:</strong> {payload['generated_at_ict']} ({payload['run_origin']})</span>
      </div>
    </div>
    <div class="toolbar">
      <div>Lịch cập nhật tự động định kỳ: 08:00 Thứ Hai hàng tuần (ICT)</div>
      <div>
        <a class="btn" href="../index.html">← Quay lại trang dữ liệu</a>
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

      <div class="kpis">
        <div class="kpi">
          <div class="lbl">Trung bình 13 tuần gần nhất (VN-DARU)</div>
          <div class="val">{m['ma13_daru']:.2f}</div>
          <div class="sub">n = {m['n_daru_13w']} bài (13 tuần) • Khoảng Jeffreys 95%: [{m['ci13_lo']:.2f}; {m['ci13_hi']:.2f}]</div>
        </div>
        <div class="kpi" style="border-top-color:#1d4ed8;">
          <div class="lbl">Tuần đơn lẻ ({payload['week_start']} – {payload['week_end']})</div>
          <div class="val" style="color:#1d4ed8;">{m['vn_daru']:.2f}</div>
          <div class="sub">n = {m['n_daru_stories']} bài bất định / {m['n_dara_stories']} bài DARA • Jeffreys 95%: [{m['ci95_lo']:.2f}; {m['ci95_hi']:.2f}]</div>
        </div>
        <div class="kpi" style="border-top-color:#0f766e;">
          <div class="lbl">Sổ cái câu hỏi pháp lý còn mở</div>
          <div class="val" style="color:#0f766e;">{m['open_questions']} / {m['total_questions']}</div>
          <div class="sub">{m['resolved_questions']} câu hỏi đã được quy định tại văn bản hiện hành</div>
        </div>
      </div>

      <div class="sec-head">
        <span>1. TỔNG HỢP SỐ LIỆU CHỈ SỐ &amp; CHỈ SỐ CON (VI)</span>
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

      {f"<div class='sig-box'><strong>Danh mục URL ứng viên trong tuần ({payload['week_start']} – {payload['week_end']}, tóm tắt chủ đề tự động — không phải tiêu đề nguyên văn):</strong><ul>{sig_html}</ul></div>" if sig_html else ""}

      <div class="sec-head">
        <span>2. SỐ ĐẾM BÀI QUỐC TẾ, SỔ CÁI 19 CÂU HỎI &amp; GIỚI HẠN ĐO LƯỜNG (VI)</span>
        <span>2. FOREIGN COUNTS, 19-ITEM LEDGER &amp; MEASUREMENT LIMITS (EN)</span>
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
        <span>3. BẢNG SỐ ĐẾM TRÊN 10 ĐẦU BÁO QUỐC GIA ({payload['week_start']} – {payload['week_end']})</span>
        <span>3. 10-NEWSPAPER WEEKLY ARTICLE COUNTS</span>
      </div>
      <table>
        <thead>
          <tr>
            <th>Đầu báo quốc gia / Newspaper</th>
            <th style="text-align:right">Tổng mục XML Sitemap</th>
            <th style="text-align:right">Số bài VN-DARA (n)</th>
            <th style="text-align:right">Số bài VN-DARU (n)</th>
          </tr>
        </thead>
        <tbody>
          {rows_html}
        </tbody>
      </table>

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


def write_pdf_report(payload: dict, out_pdf: str):
    plt.rcParams["font.sans-serif"] = ["DejaVu Sans", "Arial", "Liberation Sans"]
    plt.rcParams["axes.unicode_minus"] = False

    m = payload["metrics"]
    t52 = payload["tail52"]
    n_vi = payload["narrative"]["vi"]
    n_en = payload["narrative"]["en"]

    def _wrap(s: str, width: int = 115) -> str:
        return "\n".join(textwrap.wrap(s, width=width))

    with PdfPages(out_pdf) as pdf:
        # PAGE 1
        fig1 = plt.figure(figsize=(8.27, 11.69), dpi=300)
        fig1.patch.set_facecolor("white")

        ax_ban = fig1.add_axes([0.04, 0.895, 0.92, 0.080])
        ax_ban.set_facecolor("#0f172a")
        ax_ban.set_xticks([])
        ax_ban.set_yticks([])
        for sp in ax_ban.spines.values():
            sp.set_visible(False)
        ax_ban.text(0.02, 0.77, f"VN-DARU OPEN DATA (v2.3.5)  •  AUTOMATED WEEKLY STATISTICAL SUMMARY ({payload['week_start']} TO {payload['week_end']})", color="#93c5fd", fontsize=7.4, fontweight="bold", transform=ax_ban.transAxes)
        ax_ban.text(0.02, 0.43, "Báo cáo số liệu tuần tự động (chưa qua biên tập thủ công của tác giả)", color="white", fontsize=10.4, fontweight="bold", transform=ax_ban.transAxes)
        ax_ban.text(0.02, 0.13, f"DOI: 10.5281/zenodo.24855725  •  Built: {payload['generated_at_ict']} ({payload['run_origin']})", color="#cbd5e1", fontsize=6.4, transform=ax_ban.transAxes)

        kpi_specs = [
            ("13-WEEK MEAN (PRIMARY)", f"{m['ma13_daru']:.2f}", f"n = {m['n_daru_13w']} (13w) • Jeffreys 95% [{m['ci13_lo']:.1f}, {m['ci13_hi']:.1f}]", "#0f172a"),
            ("SINGLE WEEK (SPARSE)", f"{m['vn_daru']:.2f}", f"n = {m['n_daru_stories']} • Jeffreys 95% [{m['ci95_lo']:.1f}, {m['ci95_hi']:.1f}]", "#1d4ed8"),
            ("OPEN LEGAL QUESTIONS", f"{m['open_questions']} / {m['total_questions']}", f"{m['resolved_questions']} items resolved across 16 texts", "#0f766e"),
        ]
        for idx_k, (klbl, kval, ksub, kcol) in enumerate(kpi_specs):
            x0 = 0.04 + idx_k * 0.312
            ax_k = fig1.add_axes([x0, 0.818, 0.296, 0.064])
            ax_k.set_facecolor("#f8fafc")
            ax_k.set_xticks([])
            ax_k.set_yticks([])
            for side, sp in ax_k.spines.items():
                sp.set_color(kcol if side == "top" else "#cbd5e1")
                sp.set_linewidth(2.0 if side == "top" else 0.7)
            ax_k.text(0.04, 0.76, klbl, color="#475569", fontsize=6.6, fontweight="bold", transform=ax_k.transAxes)
            ax_k.text(0.04, 0.36, kval, color=kcol, fontsize=12.2, fontweight="bold", transform=ax_k.transAxes)
            ax_k.text(0.04, 0.09, ksub, color="#334155", fontsize=6.3, transform=ax_k.transAxes)

        ax_ts = fig1.add_axes([0.075, 0.570, 0.875, 0.215])
        x_idx = np.arange(len(t52["weeks"]))
        daru_arr = np.array(t52["daru"], dtype=float)
        dara_arr = np.array(t52["dara"], dtype=float)
        ma13_arr = pd.Series(daru_arr).rolling(13, min_periods=1).mean().values
        ax_ts.fill_between(x_idx, t52["ci_lo"], t52["ci_hi"], color="#93c5fd", alpha=0.28, label="Single-week Jeffreys 95% interval")
        ax_ts.bar(x_idx, daru_arr, color="#93c5fd", alpha=0.58, width=0.72, label="Weekly VN-DARU")
        ax_ts.plot(x_idx, ma13_arr, color="#0f172a", lw=1.9, label="VN-DARU (13W-MA)")
        ax_ts.plot(x_idx, pd.Series(dara_arr).rolling(13, min_periods=1).mean().values, color="#d97706", lw=1.35, ls="--", label="VN-DARA (13W-MA)")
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
        ax_ts.set_xticklabels(tick_lbls, fontsize=6.6)
        ax_ts.tick_params(axis="y", labelsize=7.0)
        ax_ts.set_ylabel("Index (Mean = 100)", fontsize=7.4)
        close_m_pdf = payload.get("closing_monday_cycle") or (dt.date.fromisoformat(payload["week_end"]) + dt.timedelta(days=1)).isoformat()
        ax_ts.set_title(f"Trailing 52 ISO Weeks (plotted by Monday 08:00 ICT closing cycle; Mon {close_m_pdf} closes {payload['week_start']} to {payload['week_end']})", loc="left", fontsize=7.7, fontweight="bold")
        ax_ts.legend(loc="upper right", fontsize=6.4, frameon=True, ncol=2)
        ax_ts.spines["top"].set_visible(False)
        ax_ts.spines["right"].set_visible(False)

        ax_txt1 = fig1.add_axes([0.04, 0.055, 0.92, 0.478])
        ax_txt1.axis("off")
        y_cur = 0.99
        for sec_t, body_s in [
            ("KHAI BÁO TỰ ĐỘNG HÓA / AUTOMATION DISCLOSURE", DISCLOSURE_VI),
            ("1. SỐ LIỆU CHỈ SỐ CHÍNH & NGƯỠNG NHẬN ĐỊNH (VI)", n_vi["p1_exec"]),
            ("2. PRIMARY INDEX READOUT & THRESHOLD CHECK (EN)", n_en["p1_exec"]),
        ]:
            ax_txt1.text(0.0, y_cur, sec_t, color="#0f172a", fontsize=7.7, fontweight="bold", va="top", transform=ax_txt1.transAxes)
            y_cur -= 0.035
            wrapped = _wrap(body_s, 115)
            ax_txt1.text(0.0, y_cur, wrapped, color="#1e293b", fontsize=6.95, va="top", linespacing=1.22, transform=ax_txt1.transAxes)
            y_cur -= 0.0315 * (wrapped.count("\n") + 1.8)

        fig1.text(0.5, 0.022, "Page 1 / 2  •  VN-DARU v2.3.5 (DOI: 10.5281/zenodo.24855725)  •  Automated descriptive summary; not investment or legal advice", ha="center", color="#64748b", fontsize=6.6)
        pdf.savefig(fig1)
        plt.close(fig1)

        # PAGE 2
        fig2 = plt.figure(figsize=(8.27, 11.69), dpi=300)
        fig2.patch.set_facecolor("white")

        ax_p2 = fig2.add_axes([0.04, 0.055, 0.92, 0.905])
        ax_p2.axis("off")
        ax_p2.text(0.0, 0.992, f"3. BẢNG SỐ ĐẾM TRÊN 10 ĐẦU BÁO QUỐC GIA ({payload['week_start']} – {payload['week_end']})", color="#0f172a", fontsize=8.3, fontweight="bold", va="top", transform=ax_p2.transAxes)

        tbl_data = [["Mã báo", "Đầu báo quốc gia / Newspaper", "Tổng URL Sitemap", "Số bài DARA (n)", "Số bài DARU (n)"]]
        for o in payload["outlets"]:
            tbl_data.append([o["code"], f"{o['name_vi']} ({o['name_en']})", f"{o['tot_raw']:,}", str(o["dara"]), str(o["daru"])])

        tbl = ax_p2.table(
            cellText=tbl_data[1:],
            colLabels=tbl_data[0],
            colWidths=[0.14, 0.42, 0.16, 0.14, 0.14],
            bbox=[0.0, 0.730, 1.0, 0.240],
            cellLoc="center",
        )
        tbl.auto_set_font_size(False)
        tbl.set_fontsize(7.0)
        for (r_i, c_i), cell in tbl.get_celld().items():
            cell.set_edgecolor("#cbd5e1")
            if r_i == 0:
                cell.set_facecolor("#0f172a")
                cell.get_text().set_color("white")
                cell.get_text().set_weight("bold")
            else:
                cell.set_facecolor("#f8fafc" if r_i % 2 == 1 else "white")
                if c_i == 1:
                    cell.get_text().set_ha("left")
                    cell.PAD = 0.03

        y2 = 0.695
        for sec_t, body_s in [
            ("4. SỐ LIỆU CHỈ SỐ THÀNH PHẦN & SỔ CÁI 19 CÂU HỎI (VI)", n_vi["p2_sub_and_ledger"] + " " + n_vi["p3_regime_context"]),
            ("5. GIỚI HẠN ĐO LƯỜNG & TRẠNG THÁI PHIÊN BẢN (VI)", n_vi["p4_method_guard"]),
            ("6. SUB-INDICES, 19-ITEM LEDGER & MEASUREMENT LIMITS (EN)", n_en["p2_sub_and_ledger"] + " " + n_en["p3_regime_context"] + " " + n_en["p4_method_guard"]),
            ("MIỄN TRỪ TRÁCH NHIỆM / DISCLAIMER", DISCLAIMER_VI + " " + DISCLAIMER_EN),
        ]:
            ax_p2.text(0.0, y2, sec_t, color="#0f172a", fontsize=7.6, fontweight="bold", va="top", transform=ax_p2.transAxes)
            y2 -= 0.022
            wrapped2 = _wrap(body_s, 116)
            ax_p2.text(0.0, y2, wrapped2, color="#1e293b", fontsize=6.85, va="top", linespacing=1.20, transform=ax_p2.transAxes)
            y2 -= 0.0175 * (wrapped2.count("\n") + 1.8)

        fig2.text(0.5, 0.022, "Page 2 / 2  •  https://vhm43564h.github.io/VN-DARU-2/  •  DOI: 10.5281/zenodo.24855725", ha="center", color="#64748b", fontsize=6.6)
        pdf.savefig(fig2)
        plt.close(fig2)


def write_english_markdown_report(payload: dict, out_md: str):
    m = payload["metrics"]
    n_en = payload["narrative"]["en"]
    outlet_lines = "\n".join(
        f"| `{o['code']}` | {o['name_en']} | {o['tot_raw']:,} | {o['dara']} | **{o['daru']}** |"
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
    md = f"""# VN-DARU Automated Weekly Statistical Summary ({payload['week_start']} to {payload['week_end']})

- **Dataset Release:** `v2.3.5` (Release DOI: `10.5281/zenodo.24855725` • Concept DOI: `10.5281/zenodo.24855724`)
- **Authors:** Huynh Tan Toi (`0009-0008-2542-6645`) & Tran Thi My Huong (`0009-0000-8579-680X`)
- **Generated:** `{payload['generated_at_ict']}` (`{payload['run_origin']}`)

> {payload['automation_disclosure_en']}

## 1. Primary Index & Sub-Index Readout
{n_en['p1_exec']}

{n_en['p2_sub_and_ledger']}
{sig_sec}
## 2. Foreign Coverage Counts, 19-Question Statutory Ledger & Measurement Limits
{n_en['p3_regime_context']}

{n_en['p4_method_guard']}

## 3. 10-Newspaper Weekly Article Counts ({payload['week_start']} to {payload['week_end']})

| Code | National Newspaper | Raw XML Sitemap URLs | VN-DARA Stories (n) | VN-DARU Stories (n) |
|---|---|---:|---:|---:|
{outlet_lines}

---

*{payload['disclaimer_en']}*
"""
    with open(out_md, "w", encoding="utf-8", newline="\n") as f:
        f.write(md)


def write_english_html_report(payload: dict, out_html: str):
    m = payload["metrics"]
    n_en = payload["narrative"]["en"]

    rows_html = "".join(
        f"<tr><td><strong>{o['name_en']}</strong> <span style='color:#64748b;font-size:12px;'>({o['code']})</span></td>"
        f"<td style='text-align:right'>{o['tot_raw']:,}</td>"
        f"<td style='text-align:right'>{o['dara']}</td>"
        f"<td style='text-align:right;font-weight:700;'>{o['daru']}</td></tr>"
        for o in payload["outlets"]
    )
    sig_html = "".join(
        f"<li><span style='color:#64748b;font-size:12px;'>[{s['pub_date']} • {s['outlet_en']}]</span> "
        f"<strong>{s['category_en']}</strong> — Automated topic summary (from URL slug): {s['theme_en']} "
        f"(<a href='{s['url']}' target='_blank' rel='noopener' style='color:#1d4ed8;'>Open source article ↗</a>)</li>"
        for s in payload.get("week_signals", [])[:6]
    )

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>VN-DARU — Automated Weekly Statistical Summary ({payload['week_start']} to {payload['week_end']})</title>
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif; background:#f8fafc; color:#0f172a; margin:0; padding:24px; line-height:1.58; }}
    .sheet {{ max-width:960px; margin:0 auto; background:#ffffff; border-radius:8px; overflow:hidden; border:1px solid #cbd5e1; }}
    .banner {{ background:#0f172a; color:#ffffff; padding:18px 24px; border-bottom:3px solid #1d4ed8; }}
    .banner h1 {{ font-size:19px; margin:0 0 4px; line-height:1.35; }}
    .banner .sub {{ color:#cbd5e1; font-size:13px; margin-bottom:8px; }}
    .banner .meta {{ font-size:12px; color:#e2e8f0; border-top:1px solid rgba(255,255,255,0.16); padding-top:8px; display:flex; justify-content:space-between; flex-wrap:wrap; gap:8px; }}
    .toolbar {{ background:#f1f5f9; padding:10px 24px; border-bottom:1px solid #cbd5e1; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; font-size:12px; color:#334155; }}
    .btn {{ display:inline-block; padding:5px 12px; border-radius:5px; font-size:12px; font-weight:600; text-decoration:none; cursor:pointer; border:1px solid #cbd5e1; background:#fff; color:#0f172a; }}
    .btn-primary {{ background:#1d4ed8; color:#fff; border-color:#1d4ed8; }}
    .content {{ padding:20px 24px; }}
    .disclosure {{ background:#fffbeb; border:1px solid #fde68a; border-left:4px solid #d97706; padding:10px 14px; border-radius:6px; font-size:12.5px; color:#78350f; margin-bottom:16px; }}
    .kpis {{ display:grid; grid-template-columns:repeat(3,1fr); gap:12px; margin-bottom:18px; }}
    @media (max-width:760px) {{ .kpis {{ grid-template-columns:1fr; }} }}
    .kpi {{ background:#f8fafc; border:1px solid #e2e8f0; border-top:3px solid #0f172a; border-radius:6px; padding:11px 14px; }}
    .kpi .lbl {{ font-size:11.5px; font-weight:700; color:#475569; }}
    .kpi .val {{ font-size:21px; font-weight:800; color:#0f172a; margin:3px 0; }}
    .kpi .sub {{ font-size:11.5px; color:#475569; }}
    .sec-head {{ background:#f1f5f9; color:#0f172a; border-left:4px solid #0f172a; padding:7px 12px; font-size:13px; font-weight:700; margin:18px 0 10px; }}
    .prose p {{ margin:0 0 10px; font-size:13.4px; text-align:left; }}
    .sig-box {{ background:#f8fafc; border:1px solid #e2e8f0; border-radius:6px; padding:12px 16px; margin-top:14px; font-size:12.8px; }}
    .sig-box ul {{ margin:6px 0 0 18px; padding:0; }}
    .sig-box li {{ margin-bottom:5px; }}
    table {{ width:100%; border-collapse:collapse; font-size:12.6px; margin-top:8px; }}
    th, td {{ border-bottom:1px solid #e2e8f0; padding:7px 9px; text-align:left; }}
    th {{ background:#f1f5f9; font-weight:700; color:#334155; }}
    .disclaimer {{ margin-top:20px; padding-top:12px; border-top:1px solid #cbd5e1; font-size:11.8px; color:#64748b; }}
    @media print {{ body {{ background:#fff; padding:0; }} .toolbar {{ display:none; }} .sheet {{ border:none; }} }}
  </style>
</head>
<body>
  <div class="sheet">
    <div class="banner">
      <h1>VN-DARU: Automated Weekly Statistical Summary ({payload['week_start']} to {payload['week_end']})</h1>
      <div class="sub">Dataset Release v2.3.5 (Release DOI: 10.5281/zenodo.24855725 • Concept DOI: 10.5281/zenodo.24855724) — English Edition</div>
      <div class="meta">
        <span><strong>Authors:</strong> Huynh Tan Toi (0009-0008-2542-6645) &amp; Tran Thi My Huong (0009-0000-8579-680X)</span>
        <span><strong>Built:</strong> {payload['generated_at_ict']} ({payload['run_origin']})</span>
      </div>
    </div>
    <div class="toolbar">
      <div>Scheduled weekly execution: Mondays at 08:00 ICT (01:00 UTC) via GitHub Actions</div>
      <div>
        <a class="btn" href="../index.html?lang=en">← Back to Open Data Portal</a>
        <a class="btn" href="VN_DARU_Weekly_Report_Latest.html">Bilingual / VI ↗</a>
        <a class="btn btn-primary" href="VN_DARU_Weekly_Report_Latest_EN.pdf" download>↓ Download PDF (2 pages, EN)</a>
        <button class="btn" onclick="window.print()">Print / Save PDF</button>
      </div>
    </div>
    <div class="content">
      <div class="disclosure">
        <strong>{payload['automation_disclosure_en']}</strong>
      </div>

      <div class="kpis">
        <div class="kpi">
          <div class="lbl">Trailing 13-Week Mean (VN-DARU, Primary)</div>
          <div class="val">{m['ma13_daru']:.2f}</div>
          <div class="sub">n = {m['n_daru_13w']} stories (13w) • Pooled Jeffreys 95%: [{m['ci13_lo']:.2f}, {m['ci13_hi']:.2f}]</div>
        </div>
        <div class="kpi" style="border-top-color:#1d4ed8;">
          <div class="lbl">Single-Week Reading ({payload['week_start']} to {payload['week_end']})</div>
          <div class="val" style="color:#1d4ed8;">{m['vn_daru']:.2f}</div>
          <div class="sub">n = {m['n_daru_stories']} uncertainty / {m['n_dara_stories']} DARA • Jeffreys 95%: [{m['ci95_lo']:.2f}, {m['ci95_hi']:.2f}]</div>
        </div>
        <div class="kpi" style="border-top-color:#0f766e;">
          <div class="lbl">Open Statutory Questions</div>
          <div class="val" style="color:#0f766e;">{m['open_questions']} / {m['total_questions']}</div>
          <div class="sub">{m['resolved_questions']} items codified across 16 statutory instruments</div>
        </div>
      </div>

      <div class="sec-head">1. PRIMARY INDEX &amp; TOPIC SUB-INDEX READOUT</div>
      <div class="prose">
        <p>{n_en['p1_exec']}</p>
        <p>{n_en['p2_sub_and_ledger']}</p>
      </div>

      {f"<div class='sig-box'><strong>Recorded Candidate URLs During Week ({payload['week_start']} to {payload['week_end']} — automated topic summary from URL slug, not verbatim newspaper headline):</strong><ul>{sig_html}</ul></div>" if sig_html else ""}

      <div class="sec-head">2. FOREIGN COVERAGE COUNTS, 19-ITEM STATUTORY LEDGER &amp; MEASUREMENT LIMITS</div>
      <div class="prose">
        <p>{n_en['p3_regime_context']}</p>
        <p>{n_en['p4_method_guard']}</p>
      </div>

      <div class="sec-head">3. 10-NEWSPAPER WEEKLY ARTICLE COUNTS ({payload['week_start']} TO {payload['week_end']})</div>
      <table>
        <thead>
          <tr>
            <th>National Newspaper</th>
            <th style="text-align:right">Raw XML Sitemap URLs</th>
            <th style="text-align:right">VN-DARA Stories (n)</th>
            <th style="text-align:right">VN-DARU Stories (n)</th>
          </tr>
        </thead>
        <tbody>
          {rows_html}
        </tbody>
      </table>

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


def write_english_pdf_report(payload: dict, out_pdf: str):
    plt.rcParams["font.sans-serif"] = ["DejaVu Sans", "Arial", "Liberation Sans"]
    plt.rcParams["axes.unicode_minus"] = False

    m = payload["metrics"]
    t52 = payload["tail52"]
    n_en = payload["narrative"]["en"]

    def _wrap(s: str, width: int = 114) -> str:
        return "\n".join(textwrap.wrap(s, width=width))

    with PdfPages(out_pdf) as pdf:
        # PAGE 1 (100% Pure English)
        fig1 = plt.figure(figsize=(8.27, 11.69), dpi=300)
        fig1.patch.set_facecolor("white")

        ax_ban = fig1.add_axes([0.04, 0.895, 0.92, 0.080])
        ax_ban.set_facecolor("#0f172a")
        ax_ban.set_xticks([])
        ax_ban.set_yticks([])
        for sp in ax_ban.spines.values():
            sp.set_visible(False)
        ax_ban.text(0.02, 0.77, f"VN-DARU OPEN DATA (v2.3.5)  •  ENGLISH EDITION  •  WEEK OF {payload['week_start']} TO {payload['week_end']}", color="#93c5fd", fontsize=7.4, fontweight="bold", transform=ax_ban.transAxes)
        ax_ban.text(0.02, 0.43, "Automated Weekly Statistical Summary (Rule-Based Template — Unedited)", color="white", fontsize=10.3, fontweight="bold", transform=ax_ban.transAxes)
        ax_ban.text(0.02, 0.13, f"Release DOI: 10.5281/zenodo.24855725  •  Concept DOI: 10.5281/zenodo.24855724  •  Built: {payload['generated_at_ict']}", color="#cbd5e1", fontsize=6.3, transform=ax_ban.transAxes)

        kpi_specs = [
            ("13-WEEK MEAN (PRIMARY)", f"{m['ma13_daru']:.2f}", f"n = {m['n_daru_13w']} (13w) • Jeffreys 95% [{m['ci13_lo']:.2f}, {m['ci13_hi']:.2f}]", "#0f172a"),
            ("SINGLE WEEK (SPARSE)", f"{m['vn_daru']:.2f}", f"n = {m['n_daru_stories']} • Jeffreys 95% [{m['ci95_lo']:.2f}, {m['ci95_hi']:.2f}]", "#1d4ed8"),
            ("OPEN LEGAL QUESTIONS", f"{m['open_questions']} / {m['total_questions']}", f"{m['resolved_questions']} items resolved across 16 texts", "#0f766e"),
        ]
        for idx_k, (klbl, kval, ksub, kcol) in enumerate(kpi_specs):
            x0 = 0.04 + idx_k * 0.312
            ax_k = fig1.add_axes([x0, 0.818, 0.296, 0.064])
            ax_k.set_facecolor("#f8fafc")
            ax_k.set_xticks([])
            ax_k.set_yticks([])
            for side, sp in ax_k.spines.items():
                sp.set_color(kcol if side == "top" else "#cbd5e1")
                sp.set_linewidth(2.0 if side == "top" else 0.7)
            ax_k.text(0.04, 0.76, klbl, color="#475569", fontsize=6.6, fontweight="bold", transform=ax_k.transAxes)
            ax_k.text(0.04, 0.36, kval, color=kcol, fontsize=12.2, fontweight="bold", transform=ax_k.transAxes)
            ax_k.text(0.04, 0.09, ksub, color="#334155", fontsize=6.3, transform=ax_k.transAxes)

        ax_ts = fig1.add_axes([0.075, 0.560, 0.875, 0.225])
        x_idx = np.arange(len(t52["weeks"]))
        daru_arr = np.array(t52["daru"], dtype=float)
        dara_arr = np.array(t52["dara"], dtype=float)
        ma13_arr = pd.Series(daru_arr).rolling(13, min_periods=1).mean().values
        ax_ts.fill_between(x_idx, t52["ci_lo"], t52["ci_hi"], color="#93c5fd", alpha=0.28, label="Single-week Jeffreys 95% interval")
        ax_ts.bar(x_idx, daru_arr, color="#93c5fd", alpha=0.58, width=0.72, label="Weekly VN-DARU")
        ax_ts.plot(x_idx, ma13_arr, color="#0f172a", lw=1.9, label="VN-DARU (13W-MA)")
        ax_ts.plot(x_idx, pd.Series(dara_arr).rolling(13, min_periods=1).mean().values, color="#d97706", lw=1.35, ls="--", label="VN-DARA (13W-MA)")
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
        ax_ts.set_xticklabels(tick_lbls, fontsize=6.6)
        ax_ts.tick_params(axis="y", labelsize=7.0)
        ax_ts.set_ylabel("Index (Mean = 100)", fontsize=7.4)
        close_m_pdf = payload.get("closing_monday_cycle") or (dt.date.fromisoformat(payload["week_end"]) + dt.timedelta(days=1)).isoformat()
        ax_ts.set_title(f"Trailing 52 ISO Weeks (plotted by Monday 08:00 ICT closing cycle; Mon {close_m_pdf} closes {payload['week_start']} to {payload['week_end']})", loc="left", fontsize=7.7, fontweight="bold")
        ax_ts.legend(loc="upper right", fontsize=6.4, frameon=True, ncol=2)
        ax_ts.spines["top"].set_visible(False)
        ax_ts.spines["right"].set_visible(False)

        ax_txt1 = fig1.add_axes([0.04, 0.055, 0.92, 0.468])
        ax_txt1.axis("off")
        y_cur = 0.99
        for sec_t, body_s in [
            ("AUTOMATION DISCLOSURE", payload["automation_disclosure_en"]),
            ("1. PRIMARY INDEX READOUT & THRESHOLD CHECK", n_en["p1_exec"]),
            ("2. TOPIC SUB-INDEX READINGS (QUARTERLY AGGREGATION RECOMMENDED)", n_en["p2_sub_and_ledger"]),
        ]:
            ax_txt1.text(0.0, y_cur, sec_t, color="#0f172a", fontsize=7.9, fontweight="bold", va="top", transform=ax_txt1.transAxes)
            y_cur -= 0.038
            wrapped = _wrap(body_s, 113)
            ax_txt1.text(0.0, y_cur, wrapped, color="#1e293b", fontsize=7.15, va="top", linespacing=1.26, transform=ax_txt1.transAxes)
            y_cur -= 0.034 * (wrapped.count("\n") + 1.9)

        fig1.text(0.5, 0.022, "Page 1 / 2  •  VN-DARU v2.3.5 (DOI: 10.5281/zenodo.24855725)  •  English Edition  •  Automated descriptive summary; not investment or legal advice", ha="center", color="#64748b", fontsize=6.6)
        pdf.savefig(fig1)
        plt.close(fig1)

        # PAGE 2 (100% Pure English)
        fig2 = plt.figure(figsize=(8.27, 11.69), dpi=300)
        fig2.patch.set_facecolor("white")

        ax_p2 = fig2.add_axes([0.04, 0.055, 0.92, 0.905])
        ax_p2.axis("off")
        ax_p2.text(0.0, 0.992, f"3. 10-NEWSPAPER WEEKLY ARTICLE COUNTS ({payload['week_start']} TO {payload['week_end']})", color="#0f172a", fontsize=8.4, fontweight="bold", va="top", transform=ax_p2.transAxes)

        tbl_data = [["Code", "National Newspaper (English Title)", "Raw Sitemap URLs", "VN-DARA (n)", "VN-DARU (n)"]]
        for o in payload["outlets"]:
            tbl_data.append([o["code"], o["name_en"], f"{o['tot_raw']:,}", str(o["dara"]), str(o["daru"])])

        tbl = ax_p2.table(
            cellText=tbl_data[1:],
            colLabels=tbl_data[0],
            colWidths=[0.14, 0.42, 0.16, 0.14, 0.14],
            bbox=[0.0, 0.720, 1.0, 0.248],
            cellLoc="center",
        )
        tbl.auto_set_font_size(False)
        tbl.set_fontsize(7.2)
        for (r_i, c_i), cell in tbl.get_celld().items():
            cell.set_edgecolor("#cbd5e1")
            if r_i == 0:
                cell.set_facecolor("#0f172a")
                cell.get_text().set_color("white")
                cell.get_text().set_weight("bold")
            else:
                cell.set_facecolor("#f8fafc" if r_i % 2 == 1 else "white")
                if c_i == 1:
                    cell.get_text().set_ha("left")
                    cell.PAD = 0.03

        y2 = 0.680
        for sec_t, body_s in [
            ("4. FOREIGN COVERAGE COUNTS & 19-QUESTION STATUTORY LEDGER", n_en["p3_regime_context"]),
            ("5. CLASSIFIER ERROR BOUNDS & RELEASE VERSION STATUS", n_en["p4_method_guard"]),
            ("DISCLAIMER", payload["disclaimer_en"]),
        ]:
            ax_p2.text(0.0, y2, sec_t, color="#0f172a", fontsize=7.8, fontweight="bold", va="top", transform=ax_p2.transAxes)
            y2 -= 0.025
            wrapped2 = _wrap(body_s, 113)
            ax_p2.text(0.0, y2, wrapped2, color="#1e293b", fontsize=7.1, va="top", linespacing=1.25, transform=ax_p2.transAxes)
            y2 -= 0.020 * (wrapped2.count("\n") + 2.0)

        fig2.text(0.5, 0.022, "Page 2 / 2  •  https://vhm43564h.github.io/VN-DARU-2/?lang=en  •  Release DOI: 10.5281/zenodo.24855725  •  Concept DOI: 10.5281/zenodo.24855724", ha="center", color="#64748b", fontsize=6.6)
        pdf.savefig(fig2)
        plt.close(fig2)


def main():
    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    data_dir = os.path.join(repo_root, "docs", "data")
    rep_dir = os.path.join(repo_root, "docs", "reports")
    arch_dir = os.path.join(rep_dir, "archive")
    os.makedirs(data_dir, exist_ok=True)
    os.makedirs(rep_dir, exist_ok=True)
    os.makedirs(arch_dir, exist_ok=True)

    payload = build_report_payload(repo_root)

    json_p = os.path.join(data_dir, "vndaru_weekly_report.json")
    js_p = os.path.join(data_dir, "vndaru_weekly_report.js")
    with open(json_p, "w", encoding="utf-8", newline="\n") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    with open(js_p, "w", encoding="utf-8", newline="\n") as f:
        f.write("window.VNDARU_WEEKLY_REPORT = ")
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
        f.write(";\n")

    md_latest = os.path.join(rep_dir, "VN_DARU_Weekly_Report_Latest.md")
    md_latest_en = os.path.join(rep_dir, "VN_DARU_Weekly_Report_Latest_EN.md")
    md_arch = os.path.join(arch_dir, f"VN_DARU_Report_{payload['week_start']}.md")
    md_arch_en = os.path.join(arch_dir, f"VN_DARU_Report_{payload['week_start']}_EN.md")
    html_latest = os.path.join(rep_dir, "VN_DARU_Weekly_Report_Latest.html")
    html_latest_en = os.path.join(rep_dir, "VN_DARU_Weekly_Report_Latest_EN.html")
    pdf_latest = os.path.join(rep_dir, "VN_DARU_Weekly_Report_Latest.pdf")
    pdf_latest_en = os.path.join(rep_dir, "VN_DARU_Weekly_Report_Latest_EN.pdf")

    write_markdown_report(payload, md_latest)
    write_markdown_report(payload, md_arch)
    write_english_markdown_report(payload, md_latest_en)
    write_english_markdown_report(payload, md_arch_en)
    write_html_report(payload, html_latest)
    write_english_html_report(payload, html_latest_en)
    write_pdf_report(payload, pdf_latest)
    write_english_pdf_report(payload, pdf_latest_en)

    m = payload["metrics"]
    print(
        f"[OK] Generated Descriptive Weekly Statistical Summary ({payload['week_start']} to {payload['week_end']}): "
        f"13W-Mean={m['ma13_daru']:.2f} (n={m['n_daru_13w']}), Single-Week={m['vn_daru']:.2f} (n={m['n_daru_stories']}) -> {html_latest}"
    )


if __name__ == "__main__":
    main()
