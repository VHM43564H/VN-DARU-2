# -*- coding: utf-8 -*-
"""
Generates the 1200x630 Open Graph / LinkedIn / Facebook social preview card
at docs/assets/og-preview.png directly from the monthly VN-DARU & VN-DARA series.
"""

import json
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def main():
    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    p_json = os.path.join(repo_root, "docs", "data", "vndaru_portal_data.json")
    m_csv = os.path.join(repo_root, "docs", "downloads", "VN_DARU_v23_Monthly_2021_2026.csv")
    out_png = os.path.join(repo_root, "docs", "assets", "og-preview.png")

    if os.path.isfile(p_json):
        bundle = json.load(open(p_json, "r", encoding="utf-8"))
        m_rows = bundle.get("monthly", [])
        df = pd.DataFrame(m_rows)
        y_daru = df["daru"].astype(float).values
        y_dara = df["dara"].astype(float).values
        yms = [f"{r['ym']}*" if r.get("is_provisional") and idx == len(m_rows) - 1 else str(r["ym"]) for idx, r in enumerate(m_rows)]
    elif os.path.isfile(m_csv):
        df = pd.read_csv(m_csv)
        y_daru = df["VN_DARU"].values
        y_dara = df["VN_DARA"].values
        yms = df["ym"].astype(str).tolist()
    else:
        return
    x = np.arange(len(df))

    fig = plt.figure(figsize=(12.0, 6.3), dpi=100, facecolor="#0b2545")
    fig.text(0.05, 0.905, "VN-DARU • DỮ LIỆU MỞ (CC-BY 4.0) • DOI: 10.5281/zenodo.24855725",
             color="#38bdf8", fontsize=12.2, fontweight="bold", family="DejaVu Sans")
    fig.text(0.05, 0.830, "Chỉ số bất định pháp lý tài sản số Việt Nam (2021–2026)",
             color="#ffffff", fontsize=22.5, fontweight="bold", family="DejaVu Sans")
    fig.text(0.05, 0.772,
             "Chuỗi tháng từ 10 báo quốc gia (Trung bình = 100): Chú ý chính sách (VN-DARA) vs. Bất định (VN-DARU) & Sổ cái 19 câu hỏi pháp lý",
             color="#cbd5e1", fontsize=11.0, family="DejaVu Sans")

    ax = fig.add_axes([0.06, 0.145, 0.89, 0.565], facecolor="#0f172a")
    for sp in ax.spines.values():
        sp.set_color("#334155")
        sp.set_linewidth(1.0)

    ax.bar(x, y_daru, width=0.68, color="#3b82f6", alpha=0.88, label="VN-DARU theo tháng (tin có nêu bất định, Mean = 100)", zorder=3)
    ax.plot(x, y_dara, color="#f59e0b", linewidth=2.3, label="VN-DARA theo tháng (tổng tin chú ý chính sách, Mean = 100)", zorder=4)
    ax.axhline(100.0, color="#94a3b8", linestyle="--", linewidth=1.1, label="Mức trung bình giai đoạn gốc = 100", zorder=2)

    milestones = [
        ("2025-03", "CT 05", 0.91, "right", -0.35),
        ("2025-06", "Luật 71", 0.79, "center", 0.0),
        ("2025-09", "NQ 05", 0.91, "left", 0.35),
        ("2026-03", "TT 15 & 32", 0.83, "left", 0.45),
    ]
    y_top = max(float(np.nanmax(y_daru)), float(np.nanmax(y_dara))) * 1.18
    ax.set_ylim(0, y_top)
    for ym_code, lbl, y_frac, ha_align, dx in milestones:
        if ym_code in yms:
            idx = yms.index(ym_code)
            ax.axvline(idx, color="#38bdf8", linestyle=":", linewidth=1.25, alpha=0.85, zorder=2)
            ax.text(
                idx + dx, y_top * y_frac, lbl,
                color="#e0f2fe", fontsize=9.6, fontweight="bold", ha=ha_align, family="DejaVu Sans",
                bbox=dict(boxstyle="round,pad=0.18", facecolor="#0f172a", edgecolor="none", alpha=0.78),
                zorder=5,
            )

    tick_idxs = [i for i, ym in enumerate(yms) if (ym.rstrip("*").endswith("-01") or ym.rstrip("*").endswith("-07")) and (len(yms) - 1 - i) >= 4]
    if len(yms) > 0:
        tick_idxs.append(len(yms) - 1)
    ax.set_xticks(tick_idxs)
    ax.set_xticklabels([yms[i] for i in tick_idxs], color="#cbd5e1", fontsize=9.8, family="DejaVu Sans")
    ax.tick_params(axis="y", colors="#cbd5e1", labelsize=9.8)
    ax.grid(axis="y", color="#1e293b", linestyle="-", linewidth=0.8, zorder=1)
    ax.set_xlim(-1.0, len(df) + 0.8)

    leg = ax.legend(loc="upper left", frameon=True, facecolor="#0f172a", edgecolor="#334155", fontsize=10.0)
    for txt in leg.get_texts():
        txt.set_color("#f1f5f9")

    fig.text(0.05, 0.040,
             "Huynh Tan Toi & Tran Thi My Huong (2026) • vhm43564h.github.io/VN-DARU-2 • Điểm chỉ số là tỷ suất chuẩn hóa, không phải thang điểm rủi ro.",
             color="#94a3b8", fontsize=10.0, family="DejaVu Sans")

    os.makedirs(os.path.dirname(out_png), exist_ok=True)
    fig.savefig(out_png, dpi=100)
    plt.close(fig)
    print(f"[OK] Generated 1200x630 Open Graph preview image: {out_png} ({os.path.getsize(out_png):,} bytes)")


if __name__ == "__main__":
    main()
