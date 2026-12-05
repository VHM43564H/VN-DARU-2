"""
VN-DARU Automated Monday Weekly Report Generator (v2.3.5 Regulatory Uncertainty Edition)
----------------------------------------------------------------------------------------
Runs automatically every Monday (08:00 ICT) immediately after `weekly_incremental_update.py`
(and on manual rebuilds) to generate synchronized bilingual (VI / EN) monitoring reports whose
terminology, statistical framing, and methodological guardrails strictly mirror revised Paper 1A:
  "Measuring Digital-Asset Regulatory Uncertainty in Vietnam (VN-DARU):
   A News-Based Index and Evidence on Measurement Error"

Outputs generated in `VN-DARU-2/`:
  1. `docs/data/vndaru_weekly_report.json` & `docs/data/vndaru_weekly_report.js` (live portal feed)
  2. `docs/reports/VN_DARU_Weekly_Report_Latest.html` (standalone bilingual printable web report)
  3. `docs/reports/VN_DARU_Weekly_Report_Latest.pdf` (2-page vector PDF report via Matplotlib PdfPages)
  4. `docs/reports/VN_DARU_Weekly_Report_Latest.md` + `docs/reports/archive/VN_DARU_Report_<week>.md`
"""

import datetime as dt
import json
import os
import textwrap
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
import numpy as np
import pandas as pd
from scipy.stats import gamma as sp_gamma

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


def _jeffreys_bounds_scaled(y_cnt: float, denom: float, mu_per10k: float) -> tuple[float, float]:
    """Uniform Jeffreys Gamma(Y + 0.5) 95% credible bounds on normalized index scale (Mean=100)."""
    y = max(0.0, float(y_cnt))
    lo_c = 0.0 if y == 0.0 else float(sp_gamma.ppf(0.025, y + 0.5, scale=1.0))
    hi_c = float(sp_gamma.ppf(0.975, y + 0.5, scale=1.0))
    mult = 100.0 * (10000.0 / max(float(denom), 1.0)) / max(float(mu_per10k), 1e-6)
    return round(lo_c * mult, 2), round(hi_c * mult, 2)


def _active_series_vec(wk: pd.DataFrame) -> np.ndarray:
    """Uses centered `VN_DARU` on historical rows and `VN_DARU_Realtime_OneSided` on appended rows."""
    obs = wk["VN_DARU"].values.astype(float)
    rt = wk["VN_DARU_Realtime_OneSided"].values.astype(float) if "VN_DARU_Realtime_OneSided" in wk.columns else obs
    return np.where(np.isnan(obs), rt, obs)


def build_report_payload(repo_root: str) -> dict:
    dl_dir = os.path.join(repo_root, "docs", "downloads")
    cfg_path = os.path.join(repo_root, "models", "v22_scaling_constants.json")
    wk = pd.read_csv(os.path.join(dl_dir, "VN_DARU_Weekly_Index.csv"))
    p10 = pd.read_csv(os.path.join(dl_dir, "VN_DARU_10Papers_Panel.csv"))
    led = pd.read_csv(os.path.join(dl_dir, "tab_licensing_open_questions_ledger.csv"))
    sc_cfg = json.load(open(cfg_path, "r", encoding="utf-8"))

    u_vec = _active_series_vec(wk)
    dara_vec = wk["VN_DARA"].astype(float).values
    idx_last = len(wk) - 1
    row_last = wk.iloc[idx_last]
    p10_last = p10.iloc[idx_last]

    wk_start = str(row_last["week"])
    wk_end = (dt.date.fromisoformat(wk_start) + dt.timedelta(days=6)).isoformat()
    is_realtime_row = bool(pd.isna(row_last.get("VN_DARU", np.nan)))
    mode_tag = "realtime_onesided" if is_realtime_row else "historical_centered"

    val_u = round(float(u_vec[idx_last]), 2)
    val_prev = round(float(u_vec[idx_last - 1]), 2) if idx_last >= 1 else val_u
    delta_wow = round(val_u - val_prev, 2)
    ma4_u = round(float(np.nanmean(u_vec[max(0, idx_last - 3):idx_last + 1])), 2)
    ma13_u = round(float(np.nanmean(u_vec[max(0, idx_last - 12):idx_last + 1])), 2)

    n_daru = int(round(float(row_last.get("n_daru_stories", 0))))
    n_dara = int(round(float(row_last.get("n_dara_stories", 0))))
    denom_used = (
        float(row_last["tot_10papers_stab"])
        if pd.notna(row_last.get("tot_10papers_stab", np.nan))
        else float(row_last["tot_10papers_onesided"])
    )

    if pd.notna(row_last.get("VN_DARU_ci95_lo", np.nan)) and pd.notna(row_last.get("VN_DARU_ci95_hi", np.nan)):
        ci_lo = round(float(row_last["VN_DARU_ci95_lo"]), 2)
        ci_hi = round(float(row_last["VN_DARU_ci95_hi"]), 2)
    else:
        ci_lo, ci_hi = _jeffreys_bounds_scaled(n_daru, denom_used, float(sc_cfg["mu_rate_daru_per10k"]))

    val_dara = round(float(dara_vec[idx_last]), 2)
    ma4_dara = round(float(np.nanmean(dara_vec[max(0, idx_last - 3):idx_last + 1])), 2)
    cond_share_pct = round(100.0 * n_daru / n_dara, 1) if n_dara > 0 else 0.0

    sub_lic_exo = round(float(row_last.get("SUB_licensing_Exo", 0.0)), 2)
    sub_aml = round(float(row_last.get("SUB_aml_fatf", 0.0)), 2)
    sub_tax = round(float(row_last.get("SUB_tax_accounting", 0.0)), 2)
    sub_prop = round(float(row_last.get("SUB_property_payment", 0.0)), 2)

    open_q_now = int(row_last.get("open_questions_total", 7))
    total_q = int(len(led))
    resolved_q = total_q - open_q_now

    # Level descriptor strictly describing relative position vs. Mean = 100.00
    if val_u == 0.0:
        lvl_en = "at zero classified uncertainty stories (0.00 vs. the 308-week baseline mean of 100.00)"
        lvl_vi = "ở mức 0 bài báo bất định được phân loại (0,00 so với trung bình mẫu chuẩn 308 tuần = 100,00)"
    elif val_u < 80.0:
        lvl_en = f"below the 2021–2026 baseline mean of 100.00 ({val_u:.2f})"
        lvl_vi = f"thấp hơn mức trung bình chuẩn 2021–2026 là 100,00 ({val_u:.2f})"
    elif val_u <= 125.0:
        lvl_en = f"near the 2021–2026 baseline mean of 100.00 ({val_u:.2f})"
        lvl_vi = f"quanh mức trung bình chuẩn 2021–2026 là 100,00 ({val_u:.2f})"
    else:
        lvl_en = f"above the 2021–2026 baseline mean of 100.00 ({val_u:.2f})"
        lvl_vi = f"cao hơn mức trung bình chuẩn 2021–2026 là 100,00 ({val_u:.2f})"

    sign_s = "+" if delta_wow >= 0 else ""

    outlets_breakdown = []
    active_outlets_en, active_outlets_vi = [], []
    for code, name_en, name_vi in OUTLET_META:
        tot_r = int(p10_last.get(f"tot_raw_{code}", 0))
        c_r = int(p10_last.get(f"dara_{code}", 0))
        c_u = int(p10_last.get(f"daru_{code}", 0))
        outlets_breakdown.append({
            "code": code,
            "name_en": name_en,
            "name_vi": name_vi,
            "tot_raw": tot_r,
            "dara": c_r,
            "daru": c_u,
        })
        if c_u > 0:
            active_outlets_en.append(f"{name_en} ({c_u})")
            active_outlets_vi.append(f"{name_vi} ({c_u})")

    outlet_clause_en = (
        f"{'The classified uncertainty story' if n_daru == 1 else 'Classified uncertainty stories'} appeared in {', '.join(active_outlets_en)}."
        if active_outlets_en
        else "None of the ten monitored national outlets recorded a classified domestic regulatory uncertainty story during this week."
    )
    outlet_clause_vi = (
        f"{'Bài báo phản ánh bất định pháp lý' if n_daru == 1 else 'Các bài báo phản ánh bất định pháp lý'} xuất hiện trên {', '.join(active_outlets_vi)}."
        if active_outlets_vi
        else "Không có đầu báo nào trong 10 báo quốc gia ghi nhận bài báo bất định pháp lý nội địa trong tuần này."
    )

    denom_label_en = (
        "one-sided backward-looking 13-week rolling-median denominator; column VN_DARU_Realtime_OneSided"
        if is_realtime_row
        else "centered 13-week rolling-median historical denominator; column VN_DARU"
    )
    denom_label_vi = (
        "mẫu số trung vị trượt 13 tuần một phía lùi về trước; cột VN_DARU_Realtime_OneSided"
        if is_realtime_row
        else "mẫu số trung vị trượt 13 tuần hai phía của mẫu lịch sử; cột VN_DARU"
    )
    dara_story_en = "story" if n_dara == 1 else "stories"
    daru_story_en = "story" if n_daru == 1 else "stories"

    # Bilingual prose strictly mirroring revised Paper 1A
    narrative_en = {
        "headline": (
            f"ISO Week {wk_start} to {wk_end}: Observed VN-DARU = {val_u:.2f} "
            f"(95% Jeffreys CI [{ci_lo:.2f}, {ci_hi:.2f}]; 4W-MA = {ma4_u:.2f})"
        ),
        "p1_exec": (
            f"For the completed Monday–Sunday ISO week from {wk_start} to {wk_end}, Vietnam's observed "
            f"digital-asset regulatory uncertainty rate (VN-DARU, computed on the {denom_label_en}) stood "
            f"{lvl_en}, with a uniform Jeffreys Gamma(Y + 0.5) 95% credible interval of [{ci_lo:.2f}, {ci_hi:.2f}] "
            f"({sign_s}{delta_wow:.2f} index points vs. prior week {val_prev:.2f}; four-week moving average {ma4_u:.2f}; "
            f"13-week average {ma13_u:.2f}). Across {int(round(denom_used)):,d} stabilized articles from the selected "
            f"ten national outlets, the calibrated multi-task pipeline classified {n_dara} deduplicated domestic "
            f"regulatory attention {dara_story_en} (VN-DARA = {val_dara:.2f}; 4W-MA = {ma4_dara:.2f}) and {n_daru} strict "
            f"domestic regulatory uncertainty {daru_story_en} (conditional share {cond_share_pct:.1f}%). {outlet_clause_en}"
        ),
        "p2_sub_and_ledger": (
            f"Across statutory sub-topics, firm-excluded licensing coverage (SUB_licensing_Exo, excluding articles "
            f"naming the 85 listed sample firms) registered {sub_lic_exo:.2f}, AML/FATF and supervision (SUB_aml_fatf) "
            f"registered {sub_aml:.2f}, tax and accounting (SUB_tax_accounting) registered {sub_tax:.2f}, and property "
            f"and payment rules (SUB_property_payment) registered {sub_prop:.2f} (narrow weekly sub-topics are recommended "
            f"for monthly or quarterly aggregation). In the media-independent 19-question statutory ledger across 16 "
            f"official legal instruments, {resolved_q} questions have been codified through Law No. 71/2025/QH15, "
            f"Resolution No. 05/2025/NQ-CP, Circulars No. 15, 32, and 41/2026/TT-BTC, and Decree No. 284/2026/ND-CP, "
            f"while {open_q_now} operational questions remain open (notably first VASP operating license grants, IFC "
            f"sandbox decrees under Resolution No. 222/2025/QH15, and Travel Rule interoperability)."
        ),
        "p3_regime_context": (
            "Structural and market benchmarks (Paper 1A baseline, N = 308 ISO weeks): In the observed-count "
            "Negative-Binomial change-point model, the post-break article rate is 3.61 times the pre-break rate "
            "(95% credible interval 2.68–4.89), and the 95% credible interval for the break date runs from 15 July "
            "to 25 November 2024—ahead of Directive 05/CT-TTg and Law 71/2025/QH15; when the false-positive rate g "
            "is estimated freely from aggregate counts, the direction and magnitude of the change remain uncertain "
            "(0.91, 95% interval 0.14–7.08). Before the March 2025 split, the domestic VN-DARU slope on Bitcoin "
            "volatility was close to zero (+0.010 SD), whereas excluded foreign regulatory coverage was positively "
            "associated with Bitcoin volatility (+0.467 SD); the subsequent change in the domestic slope was inconclusive. "
            "In illustrative 2025–2026 equity regressions, licensing coverage shows an inconclusive association with "
            "aggregate VN-Index volatility under the primary ±0.10 SD ROPE (posterior probability 0.72; 0.97 within "
            "±0.20 SD) and a positive association with a brokerage–control volatility spread (+0.206 SD) that weakens "
            "when omitting Resolution 05 week (2025-09-08)."
        ),
        "p4_method_guard": (
            "Measurement and real-time update architecture: Out-of-fold classifier precision and sensitivity are "
            "0.61 and 0.41 against 400 codebook-guided LLM training labels (Gemini 4), and 0.56 and 0.21 (95% CI "
            "0.09–0.43; leave-one-article-out range 0.204–0.258) against 150 AI-prefilled labels (ChatGPT 6.2 Sol) "
            "reviewed and adjudicated by both co-authors. We therefore publish the observed classified article rate "
            "as the primary series and read it strictly as a measure of relative dynamics rather than absolute levels. "
            "Scheduled Monday (08:00 ICT) crawls extract HTML article:published_time and append backward-looking "
            "one-sided observed columns only, leaving centered historical columns and experimental measurement-error "
            "columns (VN_DARU_ME_experimental) as NaN until periodic full-sample re-estimation."
        ),
    }

    narrative_vi = {
        "headline": (
            f"Tuần ISO {wk_start} đến {wk_end}: VN-DARU Quan Sát = {val_u:.2f} "
            f"(Dải tin cậy Jeffreys 95% [{ci_lo:.2f}; {ci_hi:.2f}]; 4W-MA = {ma4_u:.2f})"
        ),
        "p1_exec": (
            f"Trong tuần ISO hoàn chỉnh từ Thứ Hai {wk_start} đến Chủ Nhật {wk_end}, tỷ lệ bài báo bất định pháp lý "
            f"tài sản số nội địa quan sát tại Việt Nam (VN-DARU, tính trên {denom_label_vi}) ghi nhận {lvl_vi}, với "
            f"khoảng tin cậy đều Jeffreys Gamma(Y + 0,5) 95% là [{ci_lo:.2f}; {ci_hi:.2f}] ({sign_s}{delta_wow:.2f} điểm "
            f"so với tuần liền trước {val_prev:.2f}; trung bình trượt 4 tuần đạt {ma4_u:.2f}; trung bình 13 tuần đạt "
            f"{ma13_u:.2f}). Trên tổng số {int(round(denom_used)):,d} bài báo chuẩn hóa từ mẫu 10 đầu báo quốc gia, "
            f"bộ phân loại đa nhiệm hiệu chuẩn xác định {n_dara} câu chuyện chú ý pháp lý nội địa đã khử trùng lặp "
            f"(VN-DARA = {val_dara:.2f}; 4W-MA = {ma4_dara:.2f}) và {n_daru} câu chuyện bất định pháp lý nội địa chặt "
            f"(tỷ trọng có điều kiện {cond_share_pct:.1f}%). {outlet_clause_vi}"
        ),
        "p2_sub_and_ledger": (
            f"Theo nhóm chủ đề pháp lý, chỉ số cấp phép loại trừ bài nêu tên 85 doanh nghiệp mẫu (SUB_licensing_Exo) "
            f"đạt {sub_lic_exo:.2f}, phòng chống rửa tiền/FATF & giám sát (SUB_aml_fatf) đạt {sub_aml:.2f}, thuế & kế "
            f"toán (SUB_tax_accounting) đạt {sub_tax:.2f}, và quy chế tài sản & thanh toán (SUB_property_payment) đạt "
            f"{sub_prop:.2f} (các chỉ số con hẹp được khuyến nghị gộp theo tháng hoặc quý khi phân tích định lượng). "
            f"Trên sổ cái 19 câu hỏi pháp lý độc lập truyền thông qua 16 văn bản quy phạm, {resolved_q}/19 câu hỏi đã "
            f"được luật hóa qua Luật 71/2025/QH15, Nghị quyết 05/2025/NQ-CP, các Thông tư 15, 32, 41/2026/TT-BTC và "
            f"Nghị định 284/2026/NĐ-CP; còn {open_q_now} câu hỏi thực thi đang mở (trọng tâm là quyết định cấp phép VASP "
            f"đầu tiên kích hoạt thời hạn chuyển tiếp 6 tháng, nghị định sandbox theo NQ 222 và chuẩn liên thông Travel Rule)."
        ),
        "p3_regime_context": (
            "Đối chiếu nền tảng cấu trúc & thị trường (mẫu chuẩn 308 tuần ISO): Mô hình một điểm gãy nhị thức âm trên "
            "số đếm quan sát ước lượng tỷ lệ bài sau gãy gấp 3,61 lần trước gãy (khoảng tin cậy 95% [2,68; 4,89]), với "
            "khoảng tin cậy 95% của ngày gãy từ 15/07 đến 25/11/2024 — diễn ra trước Chỉ thị 05/CT-TTg và Luật 71/2025/QH15; "
            "khi ước lượng tự do tỷ lệ dương tính giả g từ số đếm gộp, chiều hướng và độ lớn thay đổi trở nên rất bất "
            "định (0,91; khoảng 95% [0,14; 7,08]). Trước mốc chia tháng 03/2025, hệ số góc nội địa của VN-DARU theo biến "
            "động Bitcoin xấp xỉ 0 (+0,010 SD) trong khi tin pháp lý nước ngoài có liên hệ dương (+0,467 SD); thay đổi "
            "sau mốc chia của hệ số nội địa chưa kết luận được. Trong ứng dụng minh họa trên thị trường cổ phiếu (2025–2026), "
            "tin cấp phép cho kết quả chưa kết luận được với biến động VN-Index chung dưới vùng ROPE chính ±0,10 SD "
            "(xác suất tương đương 0,72; đạt 0,97 ở biên ±0,20 SD) và có liên hệ dương với chênh lệch biến động danh mục "
            "CTCK – đối chứng (+0,206 SD), nhưng yếu đi khi bỏ tuần ban hành Nghị quyết 05 (2025-09-08)."
        ),
        "p4_method_guard": (
            "Minh bạch sai số phân loại & kiến trúc cập nhật Thứ Hai hàng tuần: Độ chính xác (precision) và độ nhạy "
            "(sensitivity) ngoài mẫu đạt 0,61 và 0,41 so với 400 nhãn huấn luyện LLM (Gemini 4), và đạt 0,56 cùng 0,21 "
            "(khoảng tin cậy 95% [0,09; 0,43]; biên độ bỏ từng bài 0,204–0,258) so với 150 nhãn điền sẵn (ChatGPT 6.2 Sol) "
            "được hai đồng tác giả rà soát và phân xử. Do đó, VN-DARU công bố tỷ lệ bài phân loại quan sát làm chuỗi "
            "chính và được đọc nghiêm ngặt như thước đo động học tương đối theo thời gian chứ không phải mức đếm tuyệt đối. "
            "Tác vụ tự động 08:00 sáng Thứ Hai hàng tuần trích xuất ngày đăng thực từ HTML (article:published_time) và "
            "chỉ ghi nối tiếp vào các cột quan sát một phía (VN_DARU_Realtime_OneSided), giữ nguyên NaN ở cột mẫu số hai "
            "phía lịch sử và cột thử nghiệm sai số đo lường (VN_DARU_ME_experimental) cho tới kỳ tái ước lượng toàn mẫu."
        ),
    }

    # Trailing 52 weeks for report chart
    tail_n = min(52, len(wk))
    wk_tail = wk.iloc[-tail_n:].copy()
    u_tail = u_vec[-tail_n:]
    dara_tail = dara_vec[-tail_n:]
    lo_tail, hi_tail = [], []
    mu_u = float(sc_cfg["mu_rate_daru_per10k"])
    for _, r_t in wk_tail.iterrows():
        if pd.notna(r_t.get("VN_DARU_ci95_lo", np.nan)) and pd.notna(r_t.get("VN_DARU_ci95_hi", np.nan)):
            lo_tail.append(round(float(r_t["VN_DARU_ci95_lo"]), 2))
            hi_tail.append(round(float(r_t["VN_DARU_ci95_hi"]), 2))
        else:
            dm_t = float(r_t["tot_10papers_stab"]) if pd.notna(r_t.get("tot_10papers_stab", np.nan)) else float(r_t["tot_10papers_onesided"])
            l_i, h_i = _jeffreys_bounds_scaled(float(r_t.get("n_daru_stories", 0)), dm_t, mu_u)
            lo_tail.append(l_i)
            hi_tail.append(h_i)

    generated_ict = dt.datetime.now(dt.timezone(dt.timedelta(hours=7))).strftime("%Y-%m-%d %H:%M ICT")
    return {
        "report_version": "v2.3.5-automated-monday-monitor",
        "schedule_cron_utc": "0 1 * * 1",
        "schedule_human": "Every Monday at 08:00 ICT (01:00 UTC)",
        "generated_at_ict": generated_ict,
        "n_total_weeks": int(len(wk)),
        "n_baseline_weeks": 308,
        "week_start": wk_start,
        "week_end": wk_end,
        "denominator_mode": mode_tag,
        "metrics": {
            "vn_daru": val_u,
            "vn_daru_prev": val_prev,
            "delta_wow": delta_wow,
            "ci95_lo": ci_lo,
            "ci95_hi": ci_hi,
            "ma4_daru": ma4_u,
            "ma13_daru": ma13_u,
            "vn_dara": val_dara,
            "ma4_dara": ma4_dara,
            "n_daru_stories": n_daru,
            "n_dara_stories": n_dara,
            "cond_share_pct": cond_share_pct,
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
    sign_s = "+" if m["delta_wow"] >= 0 else ""

    outlet_lines = "\n".join(
        f"| {o['name_vi']} (`{o['code']}`) | {o['tot_raw']:,} | {o['dara']} | **{o['daru']}** |"
        for o in payload["outlets"]
    )
    md = f"""# VN-DARU Automated Weekly Monitoring Report / Báo Cáo Giám Sát Tuần Tự Động

- **Completed ISO Week / Tuần ISO hoàn chỉnh:** `{payload['week_start']}` to `{payload['week_end']}` (`N = {payload['n_total_weeks']}` weeks)
- **Generated / Thời điểm xuất tự động:** `{payload['generated_at_ict']}` (`{payload['schedule_human']}`)
- **Authors / Nhóm tác giả:** **Huynh Tan Toi** (*Agribank, HCMC*; ORCID `0009-0008-2542-6645`) & **Tran Thi My Huong\\*** (*Banking University of HCMC*; ORCID `0009-0000-8579-680X`; `Huongttm@hub.edu.vn`)
- **Dataset Archive (CC-BY 4.0):** `https://doi.org/10.5281/zenodo.24855725` | **Live Portal:** `https://vhm43564h.github.io/VN-DARU-2/`

---

## Key Weekly Indicators / Chỉ Báo Trọng Tâm Tuần `{payload['week_start']}`

| Metric / Chỉ báo | Value / Giá trị | Reference / Tham chiếu |
|---|---|---|
| **Observed `VN-DARU` (Base = 100)** | **`{m['vn_daru']:.2f}`** (`{sign_s}{m['delta_wow']:.2f}` WoW) | Uniform Jeffreys 95% CI: `[ {m['ci95_lo']:.2f}, {m['ci95_hi']:.2f} ]` |
| **4-Week / 13-Week Moving Average** | `{m['ma4_daru']:.2f}` / `{m['ma13_daru']:.2f}` | 2021–2026 Historical Mean = `100.00` |
| **Companion `VN-DARA` (Regulatory Attention)** | `{m['vn_dara']:.2f}` (4W-MA: `{m['ma4_dara']:.2f}`) | `{m['n_daru_stories']}` `DARU` / `{m['n_dara_stories']}` `DARA` stories (`{m['cond_share_pct']:.1f}%`) |
| **Statutory Sub-Indices (`Lic-Exo / AML / Tax* / Prop.*`)** | `{m['sub_licensing_exo']:.1f}` / `{m['sub_aml_fatf']:.1f}` / `{m['sub_tax_accounting']:.1f}` / `{m['sub_property_payment']:.1f}` | Firm-excluded licensing & statutory pillars |
| **19-Question Statutory Ledger** | **`{m['open_questions']}` open** / `{m['resolved_questions']}` resolved | Across 16 official legal instruments |

---

## I. Bản Tin Phân Tích Tiếng Việt (Chuẩn Hóa Theo Bản Thảo Paper 1A)

**1. Diễn biến tuần hoàn chỉnh gần nhất:** {n_vi['p1_exec']}

**2. Chỉ số thành phần & sổ cái câu hỏi pháp lý:** {n_vi['p2_sub_and_ledger']}

**3. Bối cảnh điểm gãy năm 2024 & liên hệ thị trường:** {n_vi['p3_regime_context']}

**4. Minh bạch sai số phân loại & kiến trúc cập nhật Thứ Hai:** {n_vi['p4_method_guard']}

---

## II. English Analytical Summary (Aligned with Revised Paper 1A)

**1. Latest Completed Week Summary:** {n_en['p1_exec']}

**2. Statutory Sub-Indices & Legal Ledger:** {n_en['p2_sub_and_ledger']}

**3. 2024 Structural Break & Market Context:** {n_en['p3_regime_context']}

**4. Measurement Error & Real-Time Architecture:** {n_en['p4_method_guard']}

---

## III. 10-Outlet Disaggregated Activity (`{payload['week_start']}` to `{payload['week_end']}`)

| National Outlet / Đầu báo | Raw Sitemap URLs | `VN-DARA` Stories | `VN-DARU` Stories |
|---|---:|---:|---:|
{outlet_lines}
"""
    with open(out_md, "w", encoding="utf-8", newline="\n") as f:
        f.write(md)


def write_html_report(payload: dict, out_html: str):
    m = payload["metrics"]
    n_vi = payload["narrative"]["vi"]
    n_en = payload["narrative"]["en"]
    sign_s = "+" if m["delta_wow"] >= 0 else ""

    rows_html = "".join(
        f"<tr><td><strong>{o['name_vi']}</strong> <span style='color:#64748b;font-size:12px;'>({o['name_en']})</span></td>"
        f"<td style='text-align:right'>{o['tot_raw']:,}</td>"
        f"<td style='text-align:right'>{o['dara']}</td>"
        f"<td style='text-align:right;font-weight:700;color:{'#b91c1c' if o['daru']>0 else '#475569'}'>{o['daru']}</td></tr>"
        for o in payload["outlets"]
    )

    html = f"""<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>VN-DARU Automated Weekly Report — {payload['week_start']} to {payload['week_end']}</title>
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif; background:#f1f5f9; color:#0f172a; margin:0; padding:24px; line-height:1.55; }}
    .sheet {{ max-width:980px; margin:0 auto; background:#ffffff; border-radius:10px; box-shadow:0 4px 18px rgba(15,23,42,0.08); overflow:hidden; border:1px solid #cbd5e1; }}
    .banner {{ background:#0b2545; color:#ffffff; padding:20px 26px; border-bottom:4px solid #38bdf8; }}
    .eyebrow {{ color:#7dd3fc; font-size:11.5px; font-weight:700; letter-spacing:0.06em; text-transform:uppercase; }}
    .banner h1 {{ font-size:20px; margin:6px 0 4px; line-height:1.3; }}
    .banner .sub {{ color:#cbd5e1; font-size:13.5px; margin-bottom:8px; }}
    .banner .meta {{ font-size:12px; color:#e2e8f0; border-top:1px solid rgba(255,255,255,0.16); padding-top:8px; display:flex; justify-content:space-between; flex-wrap:wrap; gap:8px; }}
    .toolbar {{ background:#f8fafc; padding:10px 26px; border-bottom:1px solid #e2e8f0; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; }}
    .btn {{ display:inline-block; padding:6px 13px; border-radius:6px; font-size:12.5px; font-weight:600; text-decoration:none; cursor:pointer; border:1px solid #cbd5e1; background:#fff; color:#0f172a; }}
    .btn-primary {{ background:#1d4ed8; color:#fff; border-color:#1d4ed8; }}
    .content {{ padding:22px 26px; }}
    .kpis {{ display:grid; grid-template-columns:repeat(4,1fr); gap:12px; margin-bottom:20px; }}
    @media (max-width:760px) {{ .kpis {{ grid-template-columns:repeat(2,1fr); }} }}
    .kpi {{ background:#f8fafc; border:1px solid #e2e8f0; border-top:3px solid #0b2545; border-radius:8px; padding:12px 14px; }}
    .kpi .lbl {{ font-size:11px; font-weight:700; text-transform:uppercase; color:#64748b; }}
    .kpi .val {{ font-size:22px; font-weight:800; color:#0b2545; margin:3px 0; }}
    .kpi .sub {{ font-size:11.5px; color:#475569; }}
    .sec-head {{ background:#0b2545; color:#fff; padding:7px 12px; border-radius:5px; font-size:13px; font-weight:700; margin:18px 0 10px; display:flex; justify-content:space-between; }}
    .bilingual {{ display:grid; grid-template-columns:1fr 1fr; gap:18px; font-size:13.5px; }}
    @media (max-width:800px) {{ .bilingual {{ grid-template-columns:1fr; }} }}
    .bilingual p {{ margin:0 0 10px; text-align:justify; }}
    table {{ width:100%; border-collapse:collapse; font-size:12.8px; margin-top:8px; }}
    th, td {{ border-bottom:1px solid #e2e8f0; padding:7px 9px; text-align:left; }}
    th {{ background:#f1f5f9; font-weight:700; color:#334155; }}
    @media print {{ body {{ background:#fff; padding:0; }} .toolbar {{ display:none; }} .sheet {{ box-shadow:none; border:none; }} }}
  </style>
</head>
<body>
  <div class="sheet">
    <div class="banner">
      <div class="eyebrow">VN-DARU / ASEAN-DARU OPEN DATA OBSERVATORY • AUTOMATED MONDAY REPORT ({payload['schedule_human']})</div>
      <h1>Đo Lường Bất Định Pháp Lý Tài Sản Số Tại Việt Nam (VN-DARU): Báo Cáo Tuần {payload['week_start']} – {payload['week_end']}</h1>
      <div class="sub">Measuring Digital-Asset Regulatory Uncertainty in Vietnam (VN-DARU): Weekly Monitoring Report</div>
      <div class="meta">
        <span><strong>Authors:</strong> Huynh Tan Toi (<em>Agribank</em> • 0009-0008-2542-6645) &amp; Tran Thi My Huong* (<em>Banking University of HCMC</em> • 0009-0000-8579-680X)</span>
        <span><strong>DOI:</strong> 10.5281/zenodo.24855725 • <strong>Generated:</strong> {payload['generated_at_ict']}</span>
      </div>
    </div>
    <div class="toolbar">
      <div style="font-size:12.5px;color:#475569;"><strong>Status:</strong> Verified Automated Build • Zero Copyrighted Prose • Observed-Primary Architecture (v2.3.5)</div>
      <div>
        <a class="btn" href="../index.html">← Quay lại Cổng Dữ Liệu / Back to Observatory</a>
        <a class="btn btn-primary" href="VN_DARU_Weekly_Report_Latest.pdf" download>⬇ Tải PDF (2 Trang)</a>
        <button class="btn" onclick="window.print()">🖨 In / Lưu PDF</button>
      </div>
    </div>
    <div class="content">
      <div class="kpis">
        <div class="kpi">
          <div class="lbl">Observed VN-DARU ({payload['week_start']})</div>
          <div class="val">{m['vn_daru']:.2f}</div>
          <div class="sub">Jeffreys 95% CI: [{m['ci95_lo']:.2f}, {m['ci95_hi']:.2f}] ({sign_s}{m['delta_wow']:.2f} WoW)</div>
        </div>
        <div class="kpi" style="border-top-color:#1d4ed8;">
          <div class="lbl">4W / 13W Moving Average</div>
          <div class="val" style="color:#1d4ed8;">{m['ma4_daru']:.2f}</div>
          <div class="sub">13W Mean: {m['ma13_daru']:.2f} • Baseline Mean = 100.00</div>
        </div>
        <div class="kpi" style="border-top-color:#0f766e;">
          <div class="lbl">Companion VN-DARA Attention</div>
          <div class="val" style="color:#0f766e;">{m['vn_dara']:.2f}</div>
          <div class="sub">{m['n_daru_stories']} DARU / {m['n_dara_stories']} DARA stories ({m['cond_share_pct']:.1f}%)</div>
        </div>
        <div class="kpi" style="border-top-color:#b91c1c;">
          <div class="lbl">19-Question Statutory Ledger</div>
          <div class="val" style="color:#b91c1c;">{m['open_questions']} / {m['total_questions']} Open</div>
          <div class="sub">{m['resolved_questions']} resolved across 16 legal instruments</div>
        </div>
      </div>

      <div class="sec-head">
        <span>1. TỔNG HỢP DIỄN BIẾN TUẦN &amp; CHỈ SỐ THÀNH PHẦN (VI)</span>
        <span>1. WEEKLY EXECUTIVE SUMMARY &amp; SUB-INDICES (EN)</span>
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

      <div class="sec-head">
        <span>2. ĐỐI CHIẾU ĐIỂM GÃY 2024, THỊ TRƯỜNG &amp; SAI SỐ ĐO LƯỜNG (VI)</span>
        <span>2. 2024 BREAK, MARKET BENCHMARKS &amp; MEASUREMENT ERROR (EN)</span>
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
        <span>3. PHÂN RÃ THEO 10 ĐẦU BÁO QUỐC GIA ({payload['week_start']} – {payload['week_end']})</span>
        <span>3. 10-OUTLET DISAGGREGATED ACTIVITY</span>
      </div>
      <table>
        <thead>
          <tr>
            <th>Đầu báo Quốc gia / National Outlet</th>
            <th style="text-align:right">Tổng mục Sitemap / Raw Sitemap URLs</th>
            <th style="text-align:right">Số tin Chú ý Pháp lý (VN-DARA)</th>
            <th style="text-align:right">Số tin Bất định Pháp lý (VN-DARU)</th>
          </tr>
        </thead>
        <tbody>
          {rows_html}
        </tbody>
      </table>
    </div>
  </div>
</body>
</html>
"""
    with open(out_html, "w", encoding="utf-8", newline="\n") as f:
        f.write(html)


def write_pdf_report(payload: dict, out_pdf: str):
    """Renders a crisp 2-page bilingual vector PDF using DejaVu Sans (works on Windows & Linux CI)."""
    plt.rcParams["font.sans-serif"] = ["DejaVu Sans", "Arial", "Liberation Sans"]
    plt.rcParams["axes.unicode_minus"] = False

    m = payload["metrics"]
    t52 = payload["tail52"]
    n_vi = payload["narrative"]["vi"]
    n_en = payload["narrative"]["en"]
    sign_s = "+" if m["delta_wow"] >= 0 else ""

    with PdfPages(out_pdf) as pdf:
        # ---------------- PAGE 1: KPIs + Trailing 52W Chart + Outlet Breakdown ----------------
        fig1 = plt.figure(figsize=(8.27, 11.69), dpi=300)
        fig1.patch.set_facecolor("white")

        # Top Navy Banner
        ax_ban = fig1.add_axes([0.04, 0.895, 0.92, 0.082])
        ax_ban.set_facecolor("#0b2545")
        ax_ban.set_xticks([])
        ax_ban.set_yticks([])
        for sp in ax_ban.spines.values():
            sp.set_visible(False)
        ax_ban.text(
            0.02, 0.80,
            f"VN-DARU / ASEAN-DARU AUTOMATED MONDAY MONITOR  •  ISO WEEK {payload['week_start']} TO {payload['week_end']}",
            color="#7dd3fc", fontsize=7.8, fontweight="bold", transform=ax_ban.transAxes,
        )
        ax_ban.text(
            0.02, 0.46,
            "Measuring Digital-Asset Regulatory Uncertainty in Vietnam (VN-DARU): Weekly Report",
            color="white", fontsize=10.8, fontweight="bold", transform=ax_ban.transAxes,
        )
        ax_ban.text(
            0.02, 0.14,
            f"Authors: Huynh Tan Toi (0009-0008-2542-6645) & Tran Thi My Huong* (0009-0000-8579-680X)  •  DOI: 10.5281/zenodo.24855725  •  {payload['generated_at_ict']}",
            color="#cbd5e1", fontsize=6.5, transform=ax_ban.transAxes,
        )

        # 4 KPI Boxes
        kpi_specs = [
            ("OBSERVED VN-DARU", f"{m['vn_daru']:.2f}", f"95% Jeffreys [{m['ci95_lo']:.1f}, {m['ci95_hi']:.1f}] ({sign_s}{m['delta_wow']:.1f})", "#0b2545"),
            ("4W / 13W MOVING AVG", f"{m['ma4_daru']:.2f}", f"13W Avg: {m['ma13_daru']:.2f} (Mean = 100.0)", "#1d4ed8"),
            ("VN-DARA ATTENTION", f"{m['vn_dara']:.2f}", f"{m['n_daru_stories']} DARU / {m['n_dara_stories']} DARA ({m['cond_share_pct']:.1f}%)", "#0f766e"),
            ("19-QUESTION LEDGER", f"{m['open_questions']} / {m['total_questions']} Open", f"{m['resolved_questions']} resolved across 16 texts", "#b91c1c"),
        ]
        for idx_k, (klbl, kval, ksub, kcol) in enumerate(kpi_specs):
            x0 = 0.04 + idx_k * 0.233
            ax_k = fig1.add_axes([x0, 0.818, 0.221, 0.065])
            ax_k.set_facecolor("#f8fafc")
            ax_k.set_xticks([])
            ax_k.set_yticks([])
            for side, sp in ax_k.spines.items():
                sp.set_color(kcol if side == "top" else "#cbd5e1")
                sp.set_linewidth(2.2 if side == "top" else 0.7)
            ax_k.text(0.05, 0.76, klbl, color="#64748b", fontsize=6.6, fontweight="bold", transform=ax_k.transAxes)
            ax_k.text(0.05, 0.36, kval, color=kcol, fontsize=12.5, fontweight="bold", transform=ax_k.transAxes)
            ax_k.text(0.05, 0.09, ksub, color="#334155", fontsize=6.4, transform=ax_k.transAxes)

        # Trailing 52-Week Time-Series Plot
        ax_ts = fig1.add_axes([0.075, 0.562, 0.875, 0.222])
        x_idx = np.arange(len(t52["weeks"]))
        daru_arr = np.array(t52["daru"], dtype=float)
        dara_arr = np.array(t52["dara"], dtype=float)
        ma4_arr = pd.Series(daru_arr).rolling(4, min_periods=1).mean().values
        ax_ts.fill_between(x_idx, t52["ci_lo"], t52["ci_hi"], color="#fca5a5", alpha=0.28, label="Jeffreys 95% Credible Band")
        ax_ts.bar(x_idx, daru_arr, color="#fca5a5", alpha=0.55, width=0.72, label="Weekly Observed VN-DARU")
        ax_ts.plot(x_idx, ma4_arr, color="#991b1b", lw=1.8, label="VN-DARU (4W-MA)")
        ax_ts.plot(x_idx, pd.Series(dara_arr).rolling(4, min_periods=1).mean().values, color="#1d4ed8", lw=1.4, ls="--", label="VN-DARA Attention (4W-MA)")
        ax_ts.axhline(100.0, color="#475569", lw=0.9, ls=":")
        step_x = max(1, len(x_idx) // 8)
        ax_ts.set_xticks(x_idx[::step_x])
        ax_ts.set_xticklabels([t52["weeks"][i] for i in x_idx[::step_x]], fontsize=6.9)
        ax_ts.tick_params(axis="y", labelsize=7.1)
        ax_ts.set_ylabel("Index (2021–2026 Mean = 100)", fontsize=7.6)
        ax_ts.set_title("A. Trailing 52-Week Observed VN-DARU (with Jeffreys 95% Band) vs. VN-DARA Regulatory Attention", loc="left", fontsize=8.6, fontweight="bold")
        ax_ts.legend(loc="upper right", fontsize=6.7, frameon=True, ncol=2)
        ax_ts.spines["top"].set_visible(False)
        ax_ts.spines["right"].set_visible(False)

        # English & Vietnamese Executive Commentary on Page 1
        ax_txt1 = fig1.add_axes([0.04, 0.055, 0.92, 0.465])
        ax_txt1.axis("off")

        def _wrap(s: str, width: int = 118) -> str:
            return "\n".join(textwrap.wrap(s, width=width))

        y_cur = 0.985
        for sec_t, body_s in [
            ("1. WEEKLY SUMMARY — DIGITAL-ASSET REGULATORY UNCERTAINTY (EN)", n_en["p1_exec"]),
            ("2. TỔNG HỢP DIỄN BIẾN BẤT ĐỊNH PHÁP LÝ TUẦN QUA (VI)", n_vi["p1_exec"]),
            ("3. STATUTORY SUB-INDICES & 19-QUESTION LEGAL LEDGER (EN / VI)", n_en["p2_sub_and_ledger"]),
        ]:
            ax_txt1.text(0.0, y_cur, sec_t, color="#0b2545", fontsize=8.1, fontweight="bold", va="top", transform=ax_txt1.transAxes)
            y_cur -= 0.040
            wrapped = _wrap(body_s, 118)
            ax_txt1.text(0.0, y_cur, wrapped, color="#1e293b", fontsize=7.25, va="top", linespacing=1.25, transform=ax_txt1.transAxes)
            y_cur -= 0.0345 * (wrapped.count("\n") + 1.95)

        fig1.text(0.5, 0.022, "Page 1 / 2  •  VN-DARU Automated Weekly Monitoring Report (CC-BY 4.0)  •  https://vhm43564h.github.io/VN-DARU-2/", ha="center", color="#64748b", fontsize=6.9)
        pdf.savefig(fig1)
        plt.close(fig1)

        # ---------------- PAGE 2: 10-Outlet Table + Regime Context & Measurement Guardrails ----------------
        fig2 = plt.figure(figsize=(8.27, 11.69), dpi=300)
        fig2.patch.set_facecolor("white")

        ax_p2 = fig2.add_axes([0.04, 0.055, 0.92, 0.905])
        ax_p2.axis("off")
        ax_p2.text(
            0.0, 0.992,
            f"4. 10-OUTLET DISAGGREGATED SITEMAP & CLASSIFICATION COUNTS ({payload['week_start']} TO {payload['week_end']})",
            color="#0b2545", fontsize=8.5, fontweight="bold", va="top", transform=ax_p2.transAxes,
        )

        tbl_data = [["Outlet Code", "National Newspaper (VI / EN)", "Raw Sitemap URLs", "VN-DARA Stories", "VN-DARU Stories"]]
        for o in payload["outlets"]:
            tbl_data.append([o["code"], f"{o['name_vi']} ({o['name_en']})", f"{o['tot_raw']:,}", str(o["dara"]), str(o["daru"])])

        tbl = ax_p2.table(
            cellText=tbl_data[1:],
            colLabels=tbl_data[0],
            colWidths=[0.15, 0.41, 0.16, 0.14, 0.14],
            bbox=[0.0, 0.728, 1.0, 0.242],
            cellLoc="center",
        )
        tbl.auto_set_font_size(False)
        tbl.set_fontsize(7.1)
        for (r_i, c_i), cell in tbl.get_celld().items():
            cell.set_edgecolor("#cbd5e1")
            if r_i == 0:
                cell.set_facecolor("#0b2545")
                cell.get_text().set_color("white")
                cell.get_text().set_weight("bold")
            else:
                cell.set_facecolor("#f8fafc" if r_i % 2 == 1 else "white")
                if c_i == 1:
                    cell.get_text().set_ha("left")
                    cell.PAD = 0.03

        y2 = 0.695
        for sec_t, body_s in [
            ("5. 2024 BREAK & MARKET VOLATILITY BENCHMARKS (ALIGNED WITH PAPER 1A — EN)", n_en["p3_regime_context"]),
            ("6. ĐỐI CHIẾU ĐIỂM GÃY NĂM 2024 & BIẾN ĐỘNG THỊ TRƯỜNG (CHUẨN HÓA THEO PAPER 1A — VI)", n_vi["p3_regime_context"]),
            ("7. CLASSIFIER ERROR & REAL-TIME MONDAY ARCHITECTURE (EN)", n_en["p4_method_guard"]),
            ("8. MINH BẠCH SAI SỐ PHÂN LOẠI & KIẾN TRÚC CẬP NHẬT THỨ HAI HÀNG TUẦN (VI)", n_vi["p4_method_guard"]),
        ]:
            ax_p2.text(0.0, y2, sec_t, color="#0b2545", fontsize=7.9, fontweight="bold", va="top", transform=ax_p2.transAxes)
            y2 -= 0.023
            wrapped2 = _wrap(body_s, 120)
            ax_p2.text(0.0, y2, wrapped2, color="#1e293b", fontsize=7.0, va="top", linespacing=1.22, transform=ax_p2.transAxes)
            y2 -= 0.0178 * (wrapped2.count("\n") + 1.95)

        fig2.text(0.5, 0.022, "Page 2 / 2  •  https://vhm43564h.github.io/VN-DARU-2/  •  DOI: 10.5281/zenodo.24855725", ha="center", color="#64748b", fontsize=6.9)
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
    md_arch = os.path.join(arch_dir, f"VN_DARU_Report_{payload['week_start']}.md")
    html_latest = os.path.join(rep_dir, "VN_DARU_Weekly_Report_Latest.html")
    pdf_latest = os.path.join(rep_dir, "VN_DARU_Weekly_Report_Latest.pdf")

    write_markdown_report(payload, md_latest)
    write_markdown_report(payload, md_arch)
    write_html_report(payload, html_latest)
    write_pdf_report(payload, pdf_latest)

    print(
        f"[OK] Generated Automated Weekly Report ({payload['week_start']} to {payload['week_end']}): "
        f"VN-DARU={payload['metrics']['vn_daru']:.2f} [{payload['metrics']['ci95_lo']:.2f}, {payload['metrics']['ci95_hi']:.2f}] -> "
        f"{html_latest} & {pdf_latest}"
    )


if __name__ == "__main__":
    main()
