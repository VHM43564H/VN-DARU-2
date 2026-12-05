"""
VN-DARU (v2.1 Calibrated Edition) — Automated 2-Page Bilingual PDF Report Generator
-----------------------------------------------------------------------------------
Runs automatically on GitHub Actions (`ubuntu-latest`) as well as locally on Windows.
Reads `docs/downloads/VN_DARU_Weekly_Index.csv` (v2.1 schema), renders a 300-DPI dual-panel
figure, and outputs a strictly 2-page A4 Bilingual (Vietnamese + English) Executive Policy
Brief to `docs/downloads/VN_DARU_2_Policy_Brief_Latest.pdf`.
"""

import os
import tempfile
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import numpy as np
import pandas as pd
from fpdf import FPDF


def find_unicode_fonts() -> tuple[str, str]:
    candidates = [
        (r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\arialbd.ttf"),
        ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        ("/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"),
    ]
    for reg, bld in candidates:
        if os.path.isfile(reg) and os.path.isfile(bld):
            return reg, bld
    raise FileNotFoundError("No Unicode TrueType font (Arial or DejaVuSans) found on host.")


def render_exec_chart(df: pd.DataFrame, out_png: str):
    df = df.copy()
    df["dt"] = pd.to_datetime(df["week"])
    sub = df[df["dt"] >= "2024-01-01"].copy().reset_index(drop=True)
    sub["ma4_u"] = sub["VN_DARU"].rolling(4, min_periods=1).mean()
    sub["ma4_a"] = sub["VN_DARA"].rolling(4, min_periods=1).mean()
    last_dt = sub["dt"].max()

    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 8.1,
        "axes.spines.top": False,
        "axes.spines.right": False,
    })
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.4, 3.25), gridspec_kw={"width_ratios": [1.34, 1.0]})

    ax1.fill_between(sub["dt"], sub["VN_DARU_ci95_lo"], sub["VN_DARU_ci95_hi"], color="#93c5fd", alpha=0.38, label="95% Bootstrap CI")
    ax1.plot(sub["dt"], sub["ma4_u"], color="#0b2545", lw=1.9, label="Strict VN-DARU (4W-MA)")
    ax1.plot(sub["dt"], sub["ma4_a"], color="#d97706", lw=1.35, ls="--", label="VN-DARA Attention (4W-MA)")
    ax1.axhline(100.0, color="#dc2626", ls=":", lw=0.95)

    for d_str, lbl, col in [
        ("2025-03-03", "Dir. 05/CT-TTg", "#0369a1"),
        ("2025-06-09", "Law 71", "#15803d"),
        ("2025-09-08", "Res. 05", "#b91c1c"),
        ("2026-01-19", "Dec. 96", "#7c2d12"),
    ]:
        d_ts = pd.Timestamp(d_str)
        if d_ts <= last_dt:
            ax1.axvline(d_ts, color=col, ls="--", lw=0.82, alpha=0.75)
            ax1.text(d_ts, 880, lbl, fontsize=6.8, fontweight="bold", color=col, rotation=90, ha="right", va="top")

    ax1.set_ylim(0, 960)
    ax1.set_xlim(pd.Timestamp("2024-01-01"), last_dt + pd.Timedelta(days=10))
    ax1.xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1, 7]))
    ax1.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
    ax1.set_ylabel("Index (2021–2026 Mean = 100)")
    ax1.set_title(f"A. Strict VN-DARU vs. VN-DARA Through {df['week'].iloc[-1]}", fontweight="bold", loc="left", fontsize=8.7)
    ax1.legend(loc="upper left", frameon=True, facecolor="white", edgecolor="none", fontsize=6.9)

    df["yq"] = df["dt"].dt.year.astype(str) + "Q" + df["dt"].dt.quarter.astype(str)
    q_df = df.groupby("yq", as_index=False)[
        ["VN_DARU", "SUB_licensing_Exo", "SUB_aml_fatf"]
    ].mean().tail(8).reset_index(drop=True)
    x = np.arange(len(q_df))
    w = 0.25
    ax2.bar(x - w, q_df["VN_DARU"], width=w, color="#0b2545", alpha=0.9, label="Headline VN-DARU")
    ax2.bar(x, q_df["SUB_licensing_Exo"], width=w, color="#1d4ed8", alpha=0.88, label="Exogenous Licensing")
    ax2.bar(x + w, q_df["SUB_aml_fatf"], width=w, color="#7c3aed", alpha=0.85, label="AML/FATF")
    ax2.axhline(100.0, color="#dc2626", ls=":", lw=0.95)
    ax2.set_xticks(x)
    ax2.set_xticklabels(q_df["yq"].tolist(), fontsize=7.6)
    ax2.set_ylabel("Quarterly Mean (Mean = 100)")
    ax2.set_title("B. Latest 8-Quarter Policy Uncertainty Drivers", fontweight="bold", loc="left", fontsize=8.7)
    ax2.legend(loc="upper right", frameon=True, facecolor="white", edgecolor="none", fontsize=6.9)

    fig.tight_layout(pad=0.8)
    fig.savefig(out_png, dpi=300, bbox_inches="tight")
    plt.close(fig)


def draw_sec_bar(pdf: FPDF, y: float, left_txt: str, right_txt: str):
    pdf.set_xy(11, y)
    pdf.set_fill_color(11, 37, 69)
    pdf.rect(11, y, 188, 6.2, style="F")
    pdf.set_font("VNFont", "B", 8.2)
    pdf.set_text_color(255, 255, 255)
    pdf.set_xy(13, y + 1.1)
    pdf.cell(92, 4.0, left_txt, align="L")
    pdf.set_text_color(186, 230, 253)
    pdf.cell(92, 4.0, right_txt, align="R")


def draw_two_col_text(pdf: FPDF, y_start: float, vi_text: str, en_text: str, font_size: float = 7.8, line_h: float = 3.8) -> float:
    pdf.set_font("VNFont", "", font_size)
    pdf.set_text_color(15, 23, 42)
    pdf.set_xy(11, y_start)
    pdf.multi_cell(91.5, line_h, vi_text, align="J")
    y_left = pdf.get_y()

    pdf.set_xy(107.5, y_start)
    pdf.multi_cell(91.5, line_h, en_text, align="J")
    y_right = pdf.get_y()

    y_end = max(y_left, y_right)
    pdf.set_draw_color(203, 213, 225)
    pdf.set_line_width(0.25)
    pdf.line(104.5, y_start, 104.5, y_end)
    return y_end


def main():
    import sys
    if "--allow-legacy-v21" not in sys.argv:
        raise SystemExit(
            "[GUARD] generate_weekly_pdf_brief.py is the archived v2.1 Policy Brief script. "
            "Live v2.3.5+ Monday PDF reports are generated by `scripts/generate_weekly_report.py` "
            "(writing `docs/reports/VN_DARU_Weekly_Report_Latest.pdf`). Pass `--allow-legacy-v21` only if intentionally rebuilding legacy v2.1."
        )
    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    wk_path = os.path.join(repo_root, "docs", "downloads", "VN_DARU_Weekly_Index.csv")
    out_pdf = os.path.join(repo_root, "docs", "downloads", "VN_DARU_2_Policy_Brief_Latest.pdf")

    df = pd.read_csv(wk_path)
    df["dt"] = pd.to_datetime(df["week"])
    df["yq"] = df["dt"].dt.year.astype(str) + "Q" + df["dt"].dt.quarter.astype(str)

    last_wk = str(df["week"].iloc[-1])
    last_val = float(df["VN_DARU"].iloc[-1])
    ma4_val = float(df["VN_DARU"].tail(4).mean())
    peak_idx = df["VN_DARU"].idxmax()
    peak_wk = str(df.loc[peak_idx, "week"])
    peak_val = float(df.loc[peak_idx, "VN_DARU"])

    q_summary = df.groupby("yq", as_index=False).agg(
        bbd=("VN_DARU", "mean"),
        dara=("VN_DARA", "mean"),
        lic=("SUB_licensing_Exo", "mean"),
        aml=("SUB_aml_fatf", "mean"),
        tax=("SUB_tax_accounting", "mean"),
        prop=("SUB_property_payment", "mean"),
    ).tail(8).reset_index(drop=True)

    cur_q = q_summary.iloc[-1]
    prev_q = q_summary.iloc[-2]
    qoq_pct = 100.0 * (cur_q["bbd"] - prev_q["bbd"]) / max(prev_q["bbd"], 1e-6)

    reg_font, bold_font = find_unicode_fonts()

    with tempfile.TemporaryDirectory() as tmpdir:
        chart_png = os.path.join(tmpdir, "exec_chart.png")
        render_exec_chart(df, chart_png)

        pdf = FPDF(orientation="P", unit="mm", format="A4")
        pdf.set_auto_page_break(auto=False)
        pdf.add_font("VNFont", "", reg_font)
        pdf.add_font("VNFont", "B", bold_font)

        # ==================== PAGE 1 ====================
        pdf.add_page()
        pdf.set_fill_color(11, 37, 69)
        pdf.rect(11, 10, 188, 25, style="F")
        pdf.set_xy(14, 11.8)
        pdf.set_font("VNFont", "B", 7.5)
        pdf.set_text_color(186, 230, 253)
        pdf.cell(182, 3.8, f"VN-DARU (RELEASE v2.1.0) • AUTO-GENERATED WEEKLY BRIEF • THROUGH COMPLETE ISO WEEK {last_wk}", align="L", new_x="LMARGIN", new_y="NEXT")

        pdf.set_x(14)
        pdf.set_font("VNFont", "B", 11.0)
        pdf.set_text_color(255, 255, 255)
        pdf.cell(182, 5.4, "Báo Cáo Định Kỳ VN-DARU v2.1: Bất Định Chính Sách (D×R×U), Cấp Phép Ngoại Sinh & AML", align="L", new_x="LMARGIN", new_y="NEXT")

        pdf.set_x(14)
        pdf.set_font("VNFont", "B", 9.2)
        pdf.set_text_color(186, 230, 253)
        pdf.cell(182, 4.8, "VN-DARU v2.1 Weekly Monitor: Calibrated Policy Uncertainty, Exogenous Licensing & AML Drivers", align="L", new_x="LMARGIN", new_y="NEXT")

        pdf.set_x(14)
        pdf.set_font("VNFont", "", 7.2)
        pdf.set_text_color(226, 232, 240)
        pdf.cell(182, 4.2, "Authors: Huynh Tan Toi (Agribank) & Tran Thi My Huong (Banking University of HCMC — Huongttm@hub.edu.vn)  |  github.com/VHM43564H/VN-DARU-2", align="L")

        kpis = [
            (f"LATEST WEEK ({last_wk})", f"{last_val:.2f}", f"4-Week MA: {ma4_val:.2f}", (11, 37, 69)),
            (f"CURRENT QTR ({cur_q['yq']})", f"{cur_q['bbd']:.2f}", f"{qoq_pct:+.1f}% vs. {prev_q['yq']} ({prev_q['bbd']:.1f})", (29, 78, 216)),
            ("ALL-TIME PEAK (RES 05)", f"{peak_val:.2f}", f"ISO Week {peak_wk}", (185, 28, 28)),
            ("DISJOINT GDELT VALID.", "r = 0.901", "Monthly (N=71, 0 Overlap)", (15, 118, 110)),
        ]
        card_w = 45.5
        for idx, (k_lbl, k_val, k_sub, rgb) in enumerate(kpis):
            cx = 11 + idx * (card_w + 2.0)
            cy = 37.5
            pdf.set_fill_color(241, 245, 249)
            pdf.set_draw_color(203, 213, 225)
            pdf.rect(cx, cy, card_w, 16.5, style="DF")
            pdf.set_xy(cx + 1, cy + 1.4)
            pdf.set_font("VNFont", "B", 6.6)
            pdf.set_text_color(100, 116, 139)
            pdf.cell(card_w - 2, 3.3, k_lbl, align="C")
            pdf.set_xy(cx + 1, cy + 5.3)
            pdf.set_font("VNFont", "B", 12.0)
            pdf.set_text_color(*rgb)
            pdf.cell(card_w - 2, 5.5, k_val, align="C")
            pdf.set_xy(cx + 1, cy + 11.6)
            pdf.set_font("VNFont", "", 6.6)
            pdf.set_text_color(51, 65, 85)
            pdf.cell(card_w - 2, 3.3, k_sub, align="C")

        pdf.image(chart_png, x=11, y=56, w=188)
        pdf.set_xy(11, 111.5)
        pdf.set_font("VNFont", "", 6.6)
        pdf.set_text_color(100, 116, 139)
        pdf.multi_cell(188, 3.2, f"Nguồn / Source: Bộ dữ liệu mở VN-DARU v2.1 ({len(df)} tuần ISO đầy đủ, 3.58M URL từ XML Sitemap 10 báo quốc gia ổn định mẫu số trung vị trượt 13 tuần + 14.26M bản ghi GDELT; tách VN-DARU [D×R×U] và VN-DARA [D×R], kiểm định ngoại mẫu OOT AUC = 0.912 / 0.817, co giãn Empirical-Bayes và dải tin cậy Bootstrap 1.000 lượt).")

        draw_sec_bar(pdf, 120.0, "1. TỔNG QUAN CHẾ ĐỘ & DIỄN BIẾN MỚI NHẤT (VI)", "1. REGIME TIMING & LATEST READOUT (EN)")

        vi_s1 = (
            f"Cập nhật đến tuần ISO đầy đủ {last_wk}: Chỉ số bất định nghiêm ngặt VN-DARU ở mức {last_val:.2f} điểm (trung bình trượt 4 tuần: {ma4_val:.2f}). "
            f"Trung bình quý {cur_q['yq']} đạt {cur_q['bbd']:.2f} ({qoq_pct:+.1f}% so với {prev_q['bbd']:.2f} của {prev_q['yq']}).\n\n"
            "Điểm gãy cấu trúc bắt đầu từ giai đoạn khởi thảo đầu năm 2025: Kiểm định điểm gãy nội sinh Andrews sup-Wald (max F = 33.21, p < 0.01) "
            "và quy hoạch động Bai–Perron (m* = 2 điểm gãy tối ưu BIC tại 2025-02-17 và 2026-01-05) xác nhận bất định chính sách tăng vọt ngay từ khi "
            "Quốc hội thảo luận Dự thảo Luật Công nghiệp Công nghệ số (11/2024) và Thủ tướng ban hành Chỉ thị 05/CT-TTg (01/03/2025) — trước khi đạt đỉnh "
            "tại tuần ban hành Nghị quyết 05/2025/NQ-CP (849.17 điểm) và hạ nhiệt sau Quyết định 96/QĐ-BTC (20/01/2026).\n\n"
            "Kiểm chứng độc lập kép: Chuỗi VN-DARU tương quan r = 0.901 theo tháng với chỉ số GDELT độc lập không trùng 10 báo chủ lực và r = 0.673 "
            "theo tháng với Sổ cái 14 câu hỏi pháp lý mở trích xuất trực tiếp từ văn bản quy phạm pháp luật."
        )
        en_s1 = (
            f"Update through complete ISO week {last_wk}: Strict policy uncertainty VN-DARU stands at {last_val:.2f} (4-week MA: {ma4_val:.2f}). "
            f"Across {cur_q['yq']}, the quarterly mean is {cur_q['bbd']:.2f} ({qoq_pct:+.1f}% vs. {prev_q['bbd']:.2f} in {prev_q['yq']}).\n\n"
            "Regime Shift Began at Early-2025 Drafting Onset: Unknown-break Andrews sup-Wald scans (max F = 33.21, p < 0.01) and Bai–Perron BIC "
            "selection (m* = 2 breaks at 2025-02-17 and 2026-01-05) show that domestic policy uncertainty shifted upward when parliamentary drafting "
            "(Nov 2024) and PM Directive No. 05/CT-TTg (1 Mar 2025) opened the pilot agenda — peaking around Government Resolution No. 05/2025/NQ-CP "
            "(849.17) before moderating after MoF Decision No. 96/QD-BTC (20 Jan 2026).\n\n"
            "Dual Independent Validation: Headline VN-DARU correlates at r = 0.901 monthly with a strictly disjoint non-10-paper GDELT panel and "
            "r = 0.673 monthly with a media-independent 14-question official statutory ledger."
        )
        draw_two_col_text(pdf, 128.0, vi_s1, en_s1, font_size=7.75, line_h=3.8)

        # ==================== PAGE 2 ====================
        pdf.add_page()
        draw_sec_bar(pdf, 10, "2. MA TRẬN CHỈ SỐ 8 QUÝ GẦN NHẤT (MEAN = 100)", "2. TRAILING 8-QUARTER SUB-INDEX MATRIX")

        driver_notes = {
            "2025Q1": "Chỉ thị 05/CT-TTg (01/03/2025) mở dự thảo thí điểm / PM Directive 05",
            "2025Q2": "Luật 71/2025/QH15 (Điều 105 BLDS) & NQ 222 / Law 71 & IFC Sandboxes",
            "2025Q3": "NQ 05/2025/NQ-CP (Điều 8: vốn >=10.000 tỷ) / Res. 05 Pilot Rules",
            "2025Q4": "Chuẩn bị liên danh cổ đông & rà soát FATF / Consortium & AML Prep",
            "2026Q1": "Luật 71 hiệu lực & QĐ 96/QĐ-BTC nhận hồ sơ / Dec. 96 Intake",
            "2026Q2": "Hạ nhiệt sau hướng dẫn thủ tục cấp phép / Post-Procedural Moderation",
            "2026Q3": "Giám sát tuân thủ e-KYC & dòng tiền xuyên biên giới / AML Supervision",
            "2026Q4": "Vận hành thí điểm & thảo luận thuế chuyển nhượng / Tax Consultations",
        }

        ty = 18.0
        col_ws = [15, 16, 16, 16, 16, 16, 16, 77]
        headers = ["Qtr", "VN-DARU", "VN-DARA", "Exo-Lic", "AML/FATF", "Tax*", "Prop.*", "Mốc Pháp lý & Động lực / Institutional Driver"]
        pdf.set_xy(11, ty)
        pdf.set_fill_color(226, 232, 240)
        pdf.set_font("VNFont", "B", 7.0)
        pdf.set_text_color(15, 23, 42)
        for w_c, h_txt in zip(col_ws, headers):
            pdf.cell(w_c, 5.2, h_txt, border="TB", align="L" if w_c > 30 or w_c == 15 else "R", fill=True)
        ty += 5.2

        for _, row in q_summary.iterrows():
            yq_s = str(row["yq"])
            highlight = yq_s in ("2025Q3", "2026Q1", str(cur_q["yq"]))
            pdf.set_xy(11, ty)
            pdf.set_fill_color(240, 249, 255 if highlight else 255)
            pdf.set_font("VNFont", "B" if highlight else "", 6.9)
            vals = [
                yq_s, f"{row['bbd']:.1f}", f"{row['dara']:.1f}", f"{row['lic']:.1f}",
                f"{row['aml']:.1f}", f"{row['tax']:.1f}", f"{row['prop']:.1f}",
                driver_notes.get(yq_s, f"Cập nhật quý {yq_s} / Automated readout"),
            ]
            for j, (w_c, v_s) in enumerate(zip(col_ws, vals)):
                pdf.cell(w_c, 4.8, v_s, border="B", align="L" if j in (0, 7) else "R", fill=highlight)
            ty += 4.8

        pdf.set_xy(11, ty + 1.2)
        pdf.set_font("VNFont", "", 6.5)
        pdf.set_text_color(100, 116, 139)
        pdf.cell(188, 3.4, f"*Ghi chú: Toàn bộ chuỗi chuẩn hóa đồng nhất trung bình 2021–2026 = 100 (co giãn Empirical-Bayes κ0=50). Exo-Lic = đã lọc tên 85 DN mẫu.")

        y_s3 = ty + 6.5
        draw_sec_bar(pdf, y_s3, "3. KIỂM ĐỊNH CẤP DOANH NGHIỆP (85 DN, CỤM HAI CHIỀU)", "3. FIRM-LEVEL EVIDENCE (TWO-WAY CLUSTERED SEs)")
        vi_s3 = (
            "Ghép chuỗi cấp phép ngoại sinh (SUB_licensing_Exo) với bảng dữ liệu 85 doanh nghiệp niêm yết (23,903 tuần-DN; 1,864 quý-DN; "
            "sai số chuẩn cụm hai chiều Firm × Time và kiểm soát beta trước 2025 × biến động/thanh khoản VN-Index):\n"
            "• VN-Index tương đương không đổi, định chế đủ chuẩn phản ứng có chọn lọc: VN-Index thỏa kiểm định tương đương TOST trong biên ±0.20 SD "
            "(p_TOST = 0.044, JZS BF10 = 0.12). Mô hình panel 85 DN ghi nhận tác động dương lên nhóm đủ điều kiện Nghị quyết 05 (β = +0.0378, t = 3.18, "
            "p = 0.002, JZS BF10 = 12.38; bỏ tuần NQ 05 2025-09-08 vẫn giữ β = +0.0413, p = 0.002), trong khi nhóm giả dược phi tài chính beta cao bằng 0 (p = 0.998).\n"
            "• Tăng vốn điều lệ khả nghịch trước — Hoãn CapEx phần mềm sau: Nhóm CTCK đủ chuẩn tăng vốn điều lệ trung vị +51.4% giai đoạn 2024Q4–2026Q3 "
            "(β = +0.1957, t = 2.78, p = 0.011), còn tài sản vô hình/phần mềm chưa tăng bất thường (t = -0.72, p = 0.482).\n"
            "• Đệm số hóa ngân hàng trước cú sốc AML: Tại 27 ngân hàng niêm yết (594 quý-NH), sẵn sàng số/e-KYC trước 2025 giúp giảm tỷ lệ dự phòng rủi ro "
            "tín dụng khi bất định AML tăng (β = -0.1424, t = -2.66, p = 0.015)."
        )
        en_s3 = (
            "Pairing firm-purged exogenous licensing news (SUB_licensing_Exo) with our 85-firm panel (23,903 firm-weeks; 1,864 VAS quarters; "
            "two-way clustered SEs Firm × Time and pre-2025 beta × market volatility/turnover controls):\n"
            "• Aggregate Market Equivalence vs. Selective Intermediary Pricing: Broad VN-Index volatility passes TOST equivalence within ±0.20 SD "
            "(p_TOST = 0.044, JZS BF10 = 0.12). The 85-firm panel isolates a moderate positive volatility effect in ex-ante eligible institutions "
            "(β = +0.0378, t = 3.18, p = 0.002, JZS BF10 = 12.38; excluding 2025-09-08: β = +0.0413, p = 0.002) alongside a null in high-beta placebos (p = 0.998).\n"
            "• Staged Capital Scaling Ahead of Sunk IT CapEx: Eligible brokerages expanded log charter capital post-2025 (β = +0.1957, t = 2.78, p = 0.011; "
            "median growth +51.4% vs. +5.3% for controls) while holding capitalized software assets flat (t = -0.72, p = 0.482).\n"
            "• Banking Digital-AML Buffer: Across 27 listed banks (594 bank-quarters), pre-2025 digital/e-KYC readiness mitigated loan-loss reserve pressure "
            "during AML scrutiny (β = -0.1424, t = -2.66, p = 0.015)."
        )
        y_after_s3 = draw_two_col_text(pdf, y_s3 + 8.0, vi_s3, en_s3, font_size=7.7, line_h=3.75)

        y_s4 = y_after_s3 + 3.5
        draw_sec_bar(pdf, y_s4, "4. KHUYẾN NGHỊ CHÍNH SÁCH & LƯU Ý PHƯƠNG PHÁP", "4. POLICY TAKEAWAYS & METHODOLOGICAL NOTES")
        vi_s4 = (
            "1. Hoàn thiện 7 câu hỏi thực thi còn mở sau Quyết định 96/QĐ-BTC (phân bổ hạn ngạch giấy phép, thông tư thuế chuyển nhượng, chuẩn mực kế toán lưu ký VAS, "
            "quy chuẩn Travel Rule và chế tài xử phạt hành chính) nhằm giải phóng đầu tư công nghệ lõi đang tạm hoãn.\n"
            "2. Lưu ý sử dụng dữ liệu: Với các chỉ số con tần suất thấp (Tax, Property), người dùng nên kết hợp file chuỗi tháng VN_DARU_v21_Monthly_2021_2026.csv."
        )
        en_s4 = (
            "1. Resolving the 7 remaining statutory implementation gaps after Decision No. 96/QD-BTC (final license allocation, transfer tax circulars, VAS custody "
            "accounting standards, FATF Travel Rule specs, and penalty decrees) will help unlock deferred core-IT capex.\n"
            "2. Data Usage Note: For sparse sub-topics (Tax, Property), pair weekly releases with our monthly panel VN_DARU_v21_Monthly_2021_2026.csv."
        )
        draw_two_col_text(pdf, y_s4 + 8.0, vi_s4, en_s4, font_size=7.7, line_h=3.75)

        pdf.set_fill_color(241, 245, 249)
        pdf.set_draw_color(203, 213, 225)
        pdf.rect(11, 271, 188, 15.5, style="DF")
        pdf.set_xy(13, 272.5)
        pdf.set_font("VNFont", "B", 7.1)
        pdf.set_text_color(11, 37, 69)
        pdf.cell(184, 3.8, "How to Cite Open Dataset / Trích dẫn chuẩn (CC-BY 4.0):", new_x="LMARGIN", new_y="NEXT")
        pdf.set_x(13)
        pdf.set_font("VNFont", "", 6.85)
        pdf.set_text_color(51, 65, 85)
        pdf.multi_cell(184, 3.5, "Huynh, T. T., & Tran, T. M. H. (2026). VN-DARU: Vietnam Digital-Asset Regulatory Uncertainty Index and Statutory Sub-Indices (Open Dataset v2.1.0) [Data set]. GitHub: https://github.com/VHM43564H/VN-DARU-2  |  Live Portal: https://vhm43564h.github.io/VN-DARU-2/")

        os.makedirs(os.path.dirname(out_pdf), exist_ok=True)
        pdf.output(out_pdf)
        print(f"[OK] Generated 2-page bilingual PDF: {out_pdf} (pages={pdf.pages_count}, size={os.path.getsize(out_pdf)/1024:.1f} KB)")


if __name__ == "__main__":
    main()
