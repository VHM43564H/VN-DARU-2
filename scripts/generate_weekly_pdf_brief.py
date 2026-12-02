"""
VN-DARU 2 (Big Data Edition) — Automated 2-Page Bilingual PDF Report Generator
------------------------------------------------------------------------------
Runs automatically every Monday on GitHub Actions (`ubuntu-latest`) as well as locally
on Windows (`Arial` or `DejaVuSans` Unicode TTF). Reads the latest rows of
`docs/downloads/VN_DARU_Weekly_Index.csv`, renders a fresh 300-DPI dual-panel figure,
and outputs a strictly 2-page A4 Bilingual (Vietnamese + English) Executive Policy Brief
to `docs/downloads/VN_DARU_2_Policy_Brief_Latest.pdf`.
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
    sub["ma4"] = sub["VN_DARU_BBD"].rolling(4, min_periods=1).mean()
    last_dt = sub["dt"].max()

    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 8.2,
        "axes.spines.top": False,
        "axes.spines.right": False,
    })
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.4, 3.25), gridspec_kw={"width_ratios": [1.32, 1.0]})

    ax1.axvspan(last_dt - pd.Timedelta(days=150), last_dt + pd.Timedelta(days=6),
                color="#e0f2fe", alpha=0.55, label="Recent Monitoring Window")
    ax1.fill_between(sub["dt"], 0, sub["VN_DARU_BBD"], color="#93c5fd", alpha=0.28)
    ax1.plot(sub["dt"], sub["VN_DARU_BBD"], color="#64748b", lw=0.85, alpha=0.65, label="Weekly VN-DARU 2 (Mean=100)")
    ax1.plot(sub["dt"], sub["ma4"], color="#0b2545", lw=1.95, label="4-Week Moving Average")
    ax1.axhline(100.0, color="#dc2626", ls=":", lw=1.0, label="2021–2026 Baseline (100)")

    events = [
        ("2025-03-03", "PM Dir.\n(542.4)", 546, "#0369a1"),
        ("2025-06-09", "Law 71\n& Res 222", 315, "#15803d"),
        ("2025-09-08", "Res 05 Pilot\n(572.0)", 576, "#b91c1c"),
        ("2026-01-19", "Dec 96\nLicensing", 445, "#7c2d12"),
        ("2026-07-13", "AML Wave\n(392.8)", 405, "#6d28d9"),
        ("2026-10-12", "Tax Consult\n(168.1)", 215, "#b45309"),
    ]
    for d_str, lbl, y_pos, col in events:
        d_ts = pd.Timestamp(d_str)
        if d_ts <= last_dt:
            ax1.axvline(d_ts, color=col, ls="--", lw=0.82, alpha=0.75)
            ax1.text(d_ts, y_pos, lbl, fontsize=6.7, fontweight="bold", color=col,
                     ha="center", va="bottom", bbox=dict(boxstyle="round,pad=0.14", fc="white", ec="none", alpha=0.88))

    ax1.set_ylim(0, 745)
    ax1.set_xlim(pd.Timestamp("2024-01-01"), last_dt + pd.Timedelta(days=10))
    ax1.xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1, 7]))
    ax1.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
    ax1.set_ylabel("VN-DARU 2 (Baseline Mean = 100)")
    ax1.set_title(f"A. VN-DARU 2 Trajectory Through {df['week'].iloc[-1]}", fontweight="bold", loc="left", fontsize=8.8)
    ax1.legend(loc="upper left", frameon=True, facecolor="white", edgecolor="none", framealpha=0.92, fontsize=6.9, ncol=2)

    df["yq"] = df["dt"].dt.year.astype(str) + "Q" + df["dt"].dt.quarter.astype(str)
    q_df = df.groupby("yq", as_index=False)[
        ["SUB_licensing_sandbox", "SUB_tax_accounting", "SUB_aml_fatf", "SUB_property_payment"]
    ].mean().tail(8).reset_index(drop=True)
    x = np.arange(len(q_df))
    w = 0.19
    for col, lbl, c, offset in [
        ("SUB_licensing_sandbox", "Licensing & Sandbox", "#1d4ed8", -1.5 * w),
        ("SUB_tax_accounting", "Tax & Accounting", "#d97706", -0.5 * w),
        ("SUB_aml_fatf", "AML/FATF & KYC", "#7c3aed", 0.5 * w),
        ("SUB_property_payment", "Property & Payment", "#0d9488", 1.5 * w),
    ]:
        ax2.bar(x + offset, q_df[col].values - 100.0, width=w, color=c, alpha=0.90, label=lbl)

    ax2.axhline(0.0, color="#334155", lw=0.9)
    ax2.set_xticks(x)
    ax2.set_xticklabels(q_df["yq"].tolist(), fontsize=7.6)
    ax2.set_ylabel("Quarterly Deviation (SD Units)")
    ax2.set_title("B. Latest 8-Quarter Statutory Sub-Index Drivers", fontweight="bold", loc="left", fontsize=8.8)
    ax2.legend(loc="upper right", frameon=True, facecolor="white", edgecolor="none", framealpha=0.9, fontsize=6.9)

    fig.tight_layout(pad=0.85)
    fig.savefig(out_png, dpi=300)
    plt.close(fig)


def draw_sec_bar(pdf: FPDF, y: float, left_txt: str, right_txt: str):
    pdf.set_xy(11, y)
    pdf.set_fill_color(11, 37, 69)
    pdf.rect(11, y, 188, 6.2, style="F")
    pdf.set_font("VNFont", "B", 8.3)
    pdf.set_text_color(255, 255, 255)
    pdf.set_xy(13, y + 1.1)
    pdf.cell(92, 4.0, left_txt, align="L")
    pdf.set_text_color(186, 230, 253)
    pdf.cell(92, 4.0, right_txt, align="R")


def draw_two_col_text(pdf: FPDF, y_start: float, vi_text: str, en_text: str, font_size: float = 7.9, line_h: float = 3.85) -> float:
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
    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    wk_path = os.path.join(repo_root, "docs", "downloads", "VN_DARU_Weekly_Index.csv")
    out_pdf = os.path.join(repo_root, "docs", "downloads", "VN_DARU_2_Policy_Brief_Latest.pdf")

    df = pd.read_csv(wk_path)
    df["dt"] = pd.to_datetime(df["week"])
    df["yq"] = df["dt"].dt.year.astype(str) + "Q" + df["dt"].dt.quarter.astype(str)

    last_wk = str(df["week"].iloc[-1])
    last_val = float(df["VN_DARU_BBD"].iloc[-1])
    ma4_val = float(df["VN_DARU_BBD"].tail(4).mean())
    peak_idx = df["VN_DARU_BBD"].idxmax()
    peak_wk = str(df.loc[peak_idx, "week"])
    peak_val = float(df.loc[peak_idx, "VN_DARU_BBD"])

    q_summary = df.groupby("yq", as_index=False).agg(
        bbd=("VN_DARU_BBD", "mean"),
        pure=("VN_DARU_PolicyPure", "mean"),
        lic=("SUB_licensing_sandbox", "mean"),
        tax=("SUB_tax_accounting", "mean"),
        aml=("SUB_aml_fatf", "mean"),
        prop=("SUB_property_payment", "mean"),
    ).tail(8).reset_index(drop=True)

    cur_q = q_summary.iloc[-1]
    prev_q = q_summary.iloc[-2]
    qoq_pct = 100.0 * (cur_q["bbd"] - prev_q["bbd"]) / max(prev_q["bbd"], 1e-6)

    # Identify dominant sub-index in the latest 12 weeks
    recent12 = df.tail(12)
    sub_means = {
        "Licensing & Sandbox": float(recent12["SUB_licensing_sandbox"].mean()),
        "Tax & Accounting": float(recent12["SUB_tax_accounting"].mean()),
        "AML/FATF & KYC": float(recent12["SUB_aml_fatf"].mean()),
        "Property & Payment": float(recent12["SUB_property_payment"].mean()),
    }
    top_pillar_en = max(sub_means, key=sub_means.get)
    pillar_vi_map = {
        "Licensing & Sandbox": "Thí điểm & Cấp phép",
        "Tax & Accounting": "Thuế & Kế toán",
        "AML/FATF & KYC": "PCRT/AML & Định danh e-KYC",
        "Property & Payment": "Tài sản & Thanh toán",
    }
    top_pillar_vi = pillar_vi_map[top_pillar_en]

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
        # Top Masthead Banner
        pdf.set_fill_color(11, 37, 69)
        pdf.rect(11, 10, 188, 25, style="F")
        pdf.set_xy(14, 11.8)
        pdf.set_font("VNFont", "B", 7.6)
        pdf.set_text_color(186, 230, 253)
        pdf.cell(182, 3.8, f"VN-DARU 2 (BIG DATA EDITION) • AUTO-GENERATED WEEKLY BRIEF • THROUGH ISO WEEK {last_wk}", align="L", new_x="LMARGIN", new_y="NEXT")

        pdf.set_x(14)
        pdf.set_font("VNFont", "B", 11.2)
        pdf.set_text_color(255, 255, 255)
        pdf.cell(182, 5.4, "Báo Cáo Định Kỳ VN-DARU 2: Động Lực Thuế, Cấp Phép & AML Trong Chu Kỳ Thí Điểm", align="L", new_x="LMARGIN", new_y="NEXT")

        pdf.set_x(14)
        pdf.set_font("VNFont", "B", 9.4)
        pdf.set_text_color(186, 230, 253)
        pdf.cell(182, 4.8, "VN-DARU 2 Weekly Monitor: Tax, Licensing & AML Uncertainty Drivers in Vietnam's Pilot Era", align="L", new_x="LMARGIN", new_y="NEXT")

        pdf.set_x(14)
        pdf.set_font("VNFont", "", 7.3)
        pdf.set_text_color(226, 232, 240)
        pdf.cell(182, 4.2, "Authors: Huynh Tan Toi (Agribank) & Tran Thi My Huong (Banking University of HCMC — Huongttm@hub.edu.vn)  |  github.com/VHM43564H/VN-DARU-2", align="L")

        # 4 KPI Cards
        kpis = [
            (f"LATEST WEEK ({last_wk})", f"{last_val:.2f}", f"4-Week MA: {ma4_val:.2f}", (11, 37, 69)),
            (f"CURRENT QTR ({cur_q['yq']})", f"{cur_q['bbd']:.2f}", f"{qoq_pct:+.1f}% vs. {prev_q['yq']} ({prev_q['bbd']:.1f})", (29, 78, 216)),
            ("ALL-TIME PEAK (RES 05)", f"{peak_val:.2f}", f"ISO Week {peak_wk}", (185, 28, 28)),
            ("BROKERAGE CAPITAL", "+51.4%", "2024Q4–2026Q3 (vs +5.3% Ctrl)", (15, 118, 110)),
        ]
        card_w = 45.5
        for idx, (k_lbl, k_val, k_sub, rgb) in enumerate(kpis):
            cx = 11 + idx * (card_w + 2.0)
            cy = 37.5
            pdf.set_fill_color(241, 245, 249)
            pdf.set_draw_color(203, 213, 225)
            pdf.rect(cx, cy, card_w, 16.5, style="DF")
            pdf.set_xy(cx + 1, cy + 1.4)
            pdf.set_font("VNFont", "B", 6.7)
            pdf.set_text_color(100, 116, 139)
            pdf.cell(card_w - 2, 3.3, k_lbl, align="C")
            pdf.set_xy(cx + 1, cy + 5.3)
            pdf.set_font("VNFont", "B", 12.2)
            pdf.set_text_color(*rgb)
            pdf.cell(card_w - 2, 5.5, k_val, align="C")
            pdf.set_xy(cx + 1, cy + 11.6)
            pdf.set_font("VNFont", "", 6.7)
            pdf.set_text_color(51, 65, 85)
            pdf.cell(card_w - 2, 3.3, k_sub, align="C")

        # Dual-Panel 300 DPI Chart
        pdf.image(chart_png, x=11, y=56, w=188)
        pdf.set_xy(11, 111.5)
        pdf.set_font("VNFont", "", 6.7)
        pdf.set_text_color(100, 116, 139)
        pdf.multi_cell(188, 3.2, f"Nguồn / Source: VN-DARU 2 Big Data ({len(df)} tuần liên tục, 3.58M bài từ XML Sitemap 10 báo chủ lực + 14.26M bản ghi GDELT toàn quốc trên 165 tên miền; mô hình học máy toàn văn ROC-AUC=0.9354 khử 36.4% nhiễu tin quốc tế).")

        # Section 1: Executive Readout
        draw_sec_bar(pdf, 119.5, "1. TỔNG QUAN DIỄN BIẾN MỚI NHẤT (VI)", "1. LATEST EXECUTIVE READOUT (EN)")

        vi_s1 = (
            f"Cập nhật đến tuần ISO {last_wk}: Chỉ số VN-DARU 2 ghi nhận mức {last_val:.2f} điểm (trung bình trượt 4 tuần đạt {ma4_val:.2f}). "
            f"Tính chung trong quý {cur_q['yq']}, mặt bằng bất định trung bình ở mức {cur_q['bbd']:.2f} ({qoq_pct:+.1f}% so với mức {prev_q['bbd']:.2f} của {prev_q['yq']}). "
            f"Trong 12 tuần gần nhất, trụ cột hoạt động mạnh nhất là {top_pillar_vi} ({sub_means[top_pillar_en]:.2f} điểm).\n\n"
            "Chuyển dịch cấu trúc từ 'Xây dựng khung luật' sang 'Vận hành thực thi': Sau hai đỉnh lập pháp lịch sử tại Quý 3/2025 "
            "(243.99 điểm khi Chính phủ ban hành Nghị quyết 05/2025/NQ-CP ngày 09/09/2025) và Quý 1/2026 (224.07 điểm khi Bộ Tài chính ban hành "
            "Quyết định 96/QĐ-BTC ngày 20/01/2026 mở thủ tục cấp phép sàn thí điểm), bất định tổng thể nửa cuối năm 2026 đã hạ nhiệt về vùng vận hành, "
            "xen kẽ bởi hai nhịp sóng chuyên biệt: đợt cao điểm thanh tra PCRT/e-KYC xuyên biên giới tháng 07/2026 (392.81 điểm) và nhịp thảo luận khung "
            "thuế chuyển nhượng & chuẩn mực kế toán lưu ký VAS tháng 10/2026 (168.14 điểm).\n\n"
            "Khắc phục triệt để hạn chế của Version 1 bằng Big Data: Thay vì dựa đơn lẻ vào metadata GDELT như Ver 1 (vốn mất trắng 5 tuần sập hệ thống tháng 6/2025, "
            "bị nhiễu bảng giá Bitcoin cột bên và lẫn 36.4% tin dịch SEC/MiCA quốc tế), VN-DARU 2 tích hợp 100% XML Sitemap gốc của 10 báo quốc gia (3.58 triệu bài) "
            "cùng 14.26 triệu bản ghi toàn quốc, bóc tách thân bài <article> sạch và chuẩn hóa mẫu số chính xác theo Baker–Bloom–Davis (2016)."
        )
        en_s1 = (
            f"Update through ISO week {last_wk}: Headline VN-DARU 2 stands at {last_val:.2f} (4-week moving average: {ma4_val:.2f}). "
            f"Across {cur_q['yq']}, the quarterly mean equals {cur_q['bbd']:.2f} ({qoq_pct:+.1f}% relative to {prev_q['bbd']:.2f} in {prev_q['yq']}). "
            f"Over the trailing 12 weeks, the leading thematic pillar has been {top_pillar_en} ({sub_means[top_pillar_en]:.2f}).\n\n"
            "Shift from Statutory Design to Pilot Execution: Following the two landmark legislative peaks in 2025Q3 (243.99 upon Government Resolution "
            "No. 05/2025/NQ-CP launching the 5-year crypto market pilot) and 2026Q1 (224.07 upon MoF Decision No. 96/QD-BTC opening exchange-licensing procedures), "
            "aggregate policy uncertainty normalized toward operational execution in H2 2026, punctuated by a July 2026 cross-border AML/e-KYC enforcement surge (392.81) "
            "and an October 2026 consultation pulse on crypto transfer taxation and VAS custody accounting (168.14).\n\n"
            "How VN-DARU 2 Big Data Overcomes Version 1 Limitations: Whereas first-generation metadata-only series suffered from GDELT's 5-week June 2025 outage, "
            "sidebar Bitcoin price-ticker contamination, and 36.4% imported foreign-news leakage, VN-DARU 2 unites 3.58M complete publisher XML sitemap records across "
            "10 flagship national newspapers with 14.26M nationwide GDELT records, clean <article> HTML extraction, and supervised ML calibration (ROC-AUC = 0.9354)."
        )
        draw_two_col_text(pdf, 127.5, vi_s1, en_s1, font_size=7.85, line_h=3.82)

        # ==================== PAGE 2 ====================
        pdf.add_page()
        draw_sec_bar(pdf, 10, "2. MA TRẬN PHÂN RÃ 8 QUÝ GẦN NHẤT", "2. TRAILING 8-QUARTER ATTRIBUTION MATRIX")

        driver_notes = {
            "2025Q1": "Chỉ thị TTg 03/2025 trình khung thí điểm / PM Sandbox Directive",
            "2025Q2": "Thông qua Luật 71/2025/QH15 & NQ 222 / Law 71 & IFC Enactment",
            "2025Q3": "Ban hành NQ 05/2025/NQ-CP (vốn 10.000 tỷ) / Res. 05 Pilot Launch",
            "2025Q4": "Rà soát FATF & chuẩn bị liên danh cổ đông / FATF & Consortium Prep",
            "2026Q1": "QĐ 96/QĐ-BTC mở cấp phép & khung thuế / Dec. 96 & Tax Wave",
            "2026Q2": "Bình thường hóa sau đợt nộp hồ sơ / Post-Application Normalization",
            "2026Q3": "Cao điểm thanh tra PCRT/e-KYC xuyên biên giới / AML Enforcement",
            "2026Q4": "Vận hành thí điểm & lấy ý kiến thuế T10 / Execution & Tax Consult",
        }

        # Render crisp 8-quarter table
        ty = 18.0
        col_ws = [15, 16, 16, 16, 16, 16, 16, 77]
        headers = ["Qtr", "VN-DARU2", "PolPure", "Licens.", "Tax/Acc", "AML/KYC", "Prop/Pay", "Động lực Pháp lý Trọng tâm / Primary Driver"]
        pdf.set_xy(11, ty)
        pdf.set_fill_color(226, 232, 240)
        pdf.set_font("VNFont", "B", 7.1)
        pdf.set_text_color(15, 23, 42)
        for w_c, h_txt in zip(col_ws, headers):
            pdf.cell(w_c, 5.2, h_txt, border="TB", align="L" if w_c > 30 or w_c == 15 else "R", fill=True)
        ty += 5.2

        pdf.set_font("VNFont", "", 7.1)
        for r_i, row in q_summary.iterrows():
            yq_s = str(row["yq"])
            highlight = yq_s in ("2025Q3", "2026Q1", str(cur_q["yq"]))
            pdf.set_xy(11, ty)
            pdf.set_fill_color(240, 249, 255 if highlight else 255)
            pdf.set_font("VNFont", "B" if highlight else "", 7.0)
            vals = [
                yq_s, f"{row['bbd']:.2f}", f"{row['pure']:.2f}", f"{row['lic']:.2f}",
                f"{row['tax']:.2f}", f"{row['aml']:.2f}", f"{row['prop']:.2f}",
                driver_notes.get(yq_s, f"Cập nhật tự động quý {yq_s} / Automated quarterly readout"),
            ]
            for j, (w_c, v_s) in enumerate(zip(col_ws, vals)):
                pdf.cell(w_c, 4.8, v_s, border="B", align="L" if j in (0, 7) else "R", fill=highlight)
            ty += 4.8

        pdf.set_xy(11, ty + 1.2)
        pdf.set_font("VNFont", "", 6.6)
        pdf.set_text_color(100, 116, 139)
        pdf.cell(188, 3.4, f"*Ghi chú: VN-DARU 2 có trung bình chuẩn hóa 2021–2026 = 100; PolicyPure và 4 chỉ số con chuẩn hóa 100 ± 1 SD (dữ liệu cập nhật đến {last_wk}).")

        # Section 3: Firm-level Bank & Brokerage Transmission
        y_s3 = ty + 6.5
        draw_sec_bar(pdf, y_s3, "3. TÁC ĐỘNG CẤP DOANH NGHIỆP: NGÂN HÀNG & CTCK", "3. FIRM-LEVEL TRANSMISSION (85 LISTED FIRMS)")
        vi_s3 = (
            "Kết hợp VN-DARU 2 với dữ liệu vi mô của 85 doanh nghiệp niêm yết (27 Ngân hàng, 28 CTCK, 12 Công nghệ, 18 Đối chứng; "
            "25,728 tuần-doanh nghiệp và 1,951 quý BCTC VAS) xác lập 3 quy luật thực chứng:\n"
            "• Miễn nhiễm rộng nhưng định giá chọn lọc rất mạnh: VN-Index chung hoàn toàn miễn nhiễm (BF10 = 0.29), nhưng bất định Cấp phép "
            "truyền dẫn quyết định vào biến động cổ phiếu và thanh khoản của các định chế đủ chuẩn Nghị quyết 05 (t = +3.95, BF10 = 287.1; "
            "khi lọc bỏ tin lừa đảo lẻ PolicyPure, BF10 vọt lên 796.4; mở rộng 165 báo đạt BF10 = 28,475.6).\n"
            "• Chiến lược quyền chọn thực phân kỳ: Giữa 2024Q4 và 2026Q3, các CTCK đủ chuẩn tăng mạnh vốn điều lệ trung vị +51.4% "
            "(so với +5.3% nhóm đối chứng; t = +2.27) để vượt sàn vốn luật định 10,000 tỷ đồng, nhưng trì hoãn giải ngân chi phí chìm phần mềm lõi "
            "(BF01 = 20:1 nghiêng về không đổi) cho tới khi hoàn tất phân bổ giấy phép.\n"
            "• Đệm an toàn số hóa tại 27 Ngân hàng thương mại: Các ngân hàng đầu tư sớm e-KYC, sinh trắc học và giám sát giao dịch trước năm 2025 "
            "chịu áp lực trích lập dự phòng rủi ro tín dụng thấp hơn rõ rệt trong các đợt siết chặt AML/FATF (t = -2.82, BF10 = 11.44)."
        )
        en_s3 = (
            "Matching VN-DARU 2 with an audited micro-panel of 85 listed corporations (27 Banks, 28 Brokerages, 12 Tech, 18 Controls; "
            "25,728 firm-weeks and 1,951 VAS quarters) documents three core channels:\n"
            "• Broad Market Insulation vs. Targeted Intermediary Pricing: Composite VN-Index volatility is insulated (BF10 = 0.29), whereas "
            "licensing uncertainty decisively amplifies stock volatility and turnover among Resolution 05-eligible intermediaries (t = +3.95, BF10 = 287.1; "
            "rising to BF10 = 796.4 under crime-free PolicyPure licensing and 28,475.6 across 165 domains).\n"
            "• Staged Real-Options Adaptation: Between 2024Q4 and 2026Q3, eligible brokerages expanded charter capital by a median +51.4% "
            "(vs. +5.3% for controls; t = +2.27) to clear the 10,000B VND statutory floor while holding back irreversible exchange-software capex "
            "(BF01 = 20:1 favoring the null) pending license allocation.\n"
            "• Banking Prudential Buffer: Across 27 commercial banks (594 bank-quarters), pre-2025 e-KYC and digital compliance readiness significantly "
            "cushioned loan-loss reserve ratios during AML/FATF enforcement waves (t = -2.82, BF10 = 11.44)."
        )
        y_after_s3 = draw_two_col_text(pdf, y_s3 + 8.0, vi_s3, en_s3, font_size=7.8, line_h=3.8)

        # Section 4: Actionable Recommendations
        y_s4 = y_after_s3 + 3.5
        draw_sec_bar(pdf, y_s4, "4. KHUYẾN NGHỊ ĐIỀU HÀNH CHU KỲ 2025–2030", "4. POLICY & BOARD IMPLICATIONS (2025–2030)")
        vi_s4 = (
            "1. Cơ quan quản lý (Bộ Tài chính, UBCKNN, NHNN): Bất định thảo luận mở (creating) là nguồn duy nhất gây biến động cổ phiếu trung gian tài chính "
            "(BF10 = 40.9) trong khi văn bản giải tỏa khung pháp lý giúp ổn định thị trường (BF10 = 0.15). Công bố sớm lộ trình Thông tư Thuế chuyển nhượng "
            "và Chuẩn mực Kế toán lưu ký VAS sẽ kích hoạt giải ngân đầu tư công nghệ lõi.\n"
            "2. HĐQT Ngân hàng & CTCK: Kết hợp chuẩn bị vốn điều lệ linh hoạt với đầu tư hạ tầng tuân thủ dùng chung (e-KYC, FATF Travel Rule, truy vết on-chain).\n"
            "3. Khai thác dữ liệu mở hàng tuần: Tải miễn phí CSV & PDF cập nhật tự động sáng Thứ Hai tại kho dữ liệu mở bên dưới."
        )
        en_s4 = (
            "1. Financial Regulators (MoF, SSC, SBV): Because intermediary equity volatility stems solely from open-ended policy ambiguity (BF10 = 40.9) "
            "while framework-resolving rules calm markets (BF10 = 0.15), publishing clear guidance timetables for crypto transfer taxation and VAS custody "
            "accounting will unlock deferred core-IT investment.\n"
            "2. Bank & Brokerage Boards: Pair reversible consortium equity readiness with dual-use AML/e-KYC and Travel Rule upgrades.\n"
            "3. Weekly Open Data Feed: Access checksum-verified CSVs and automated Monday PDF briefs via the official repository below."
        )
        draw_two_col_text(pdf, y_s4 + 8.0, vi_s4, en_s4, font_size=7.75, line_h=3.75)

        # Bottom Official Citation Box (100% Live Published URLs Only!)
        pdf.set_fill_color(241, 245, 249)
        pdf.set_draw_color(203, 213, 225)
        pdf.rect(11, 271, 188, 15.5, style="DF")
        pdf.set_xy(13, 272.5)
        pdf.set_font("VNFont", "B", 7.2)
        pdf.set_text_color(11, 37, 69)
        pdf.cell(184, 3.8, "How to Cite VN-DARU 2 / Trích dẫn chuẩn (Official Open Dataset & Automated Observatory — CC-BY 4.0):", new_x="LMARGIN", new_y="NEXT")
        pdf.set_x(13)
        pdf.set_font("VNFont", "", 6.9)
        pdf.set_text_color(51, 65, 85)
        pdf.multi_cell(184, 3.5, "Huynh, T. T., & Tran, T. M. H. (2026). VN-DARU 2 (Big Data Edition): Vietnam Digital-Asset Regulatory Uncertainty Index and Statutory Sub-Indices [Open dataset & automated weekly brief]. GitHub: https://github.com/VHM43564H/VN-DARU-2  |  Live Portal: https://vhm43564h.github.io/VN-DARU-2/")

        os.makedirs(os.path.dirname(out_pdf), exist_ok=True)
        pdf.output(out_pdf)
        print(f"[OK] Generated 2-page bilingual PDF: {out_pdf} (pages={pdf.pages_count}, size={os.path.getsize(out_pdf)/1024:.1f} KB)")


if __name__ == "__main__":
    main()
