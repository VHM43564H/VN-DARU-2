# -*- coding: utf-8 -*-
"""
Generates 1200x630 Open Graph social preview cards (PNG):
  1. `docs/assets/og-preview.png` for the main VN-DARU Observatory (monthly trajectory + latest 13-week readout).
  2. `docs/assets/og/ban-tin-<week_start>.png` for every per-period bulletin (`docs/data/period_snapshots/*.json`).
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from vndaru_stats import fmt_date_vi, fmt_num_vi, fmt_week_range_vi


def render_main_og_card(repo_root: str) -> str:
    p_json = os.path.join(repo_root, "docs", "data", "vndaru_portal_data.json")
    r_json = os.path.join(repo_root, "docs", "data", "vndaru_weekly_report.json")
    m_csv = os.path.join(repo_root, "docs", "downloads", "VN_DARU_v23_Monthly_2021_2026.csv")
    out_png = os.path.join(repo_root, "docs", "assets", "og-preview.png")

    meta: dict[str, Any] = {}
    if os.path.isfile(p_json):
        bundle = json.load(open(p_json, "r", encoding="utf-8"))
        meta = bundle.get("meta", {})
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
        return out_png

    rep: dict[str, Any] = {}
    if os.path.isfile(r_json):
        rep = json.load(open(r_json, "r", encoding="utf-8"))

    x = np.arange(len(df))
    ma13_val = rep.get("metrics", {}).get("ma13_daru", meta.get("latest_13w_mean", 100.0))
    n13_val = rep.get("metrics", {}).get("n_daru_13w", meta.get("latest_13w_n_daru", 0))
    close_mon = rep.get("closing_monday_cycle") or meta.get("closing_monday_cycle") or ""
    cyc_lbl = f" • Kỳ {fmt_date_vi(close_mon)}: bình quân 13 tuần {fmt_num_vi(ma13_val)} điểm (n = {n13_val} bài)" if close_mon else ""

    fig = plt.figure(figsize=(12.0, 6.3), dpi=100, facecolor="#102e49")
    fig.text(
        0.05,
        0.908,
        f"VN-DARU • DỮ LIỆU MỞ CC BY 4.0 • DOI: 10.5281/zenodo.24855725{cyc_lbl}",
        color="#6edac4",
        fontsize=10.2,
        fontweight="bold",
        family="DejaVu Sans",
    )
    fig.text(
        0.05,
        0.832,
        "Chỉ số bất định pháp lý về tài sản số tại Việt Nam",
        color="#ffffff",
        fontsize=22.0,
        fontweight="bold",
        family="DejaVu Sans",
    )
    fig.text(
        0.05,
        0.774,
        "Theo dõi mức độ 10 báo trong nước đề cập những điểm còn chưa rõ trong quy định về tài sản số (Gốc 308 tuần = 100)",
        color="#cbd5e1",
        fontsize=10.9,
        family="DejaVu Sans",
    )

    ax = fig.add_axes([0.06, 0.145, 0.89, 0.565], facecolor="#0c2238")
    for sp in ax.spines.values():
        sp.set_color("#2a4a66")
        sp.set_linewidth(1.0)

    ax.bar(x, y_daru, width=0.68, color="#14b8a6", alpha=0.88, label="VN-DARU theo tháng (bài gắn nhãn nêu bất định, Gốc = 100)", zorder=3)
    ax.plot(x, y_dara, color="#f59e0b", linewidth=2.3, label="VN-DARA theo tháng (bài viết về chính sách, Gốc = 100)", zorder=4)
    ax.axhline(100.0, color="#94a3b8", linestyle="--", linewidth=1.1, label="Mức trung bình giai đoạn gốc = 100", zorder=2)

    milestones = [
        ("2025-03", "CT 05", 0.91, "right", -0.35),
        ("2025-06", "Luật 71", 0.79, "center", 0.0),
        ("2025-09", "NQ 05", 0.91, "left", 0.35),
        ("2026-03", "TT 15 & 32", 0.83, "left", 0.45),
    ]
    y_top = max(float(np.nanmax(y_daru)), float(np.nanmax(y_dara))) * 1.18
    ax.set_ylim(0, y_top)
    yms_clean = [ym.rstrip("*") for ym in yms]
    for ym_code, lbl, y_frac, ha_align, dx in milestones:
        if ym_code in yms_clean:
            idx = yms_clean.index(ym_code)
            ax.axvline(idx, color="#6edac4", linestyle=":", linewidth=1.25, alpha=0.85, zorder=2)
            ax.text(
                idx + dx,
                y_top * y_frac,
                lbl,
                color="#e0f2fe",
                fontsize=9.6,
                fontweight="bold",
                ha=ha_align,
                family="DejaVu Sans",
                bbox=dict(boxstyle="round,pad=0.18", facecolor="#0c2238", edgecolor="none", alpha=0.82),
                zorder=5,
            )

    tick_idxs = [
        i
        for i, ym in enumerate(yms_clean)
        if (ym.endswith("-01") or ym.endswith("-07")) and (len(yms) - 1 - i) >= 4
    ]
    if len(yms) > 0:
        tick_idxs.append(len(yms) - 1)
    ax.set_xticks(tick_idxs)
    ax.set_xticklabels([yms[i] for i in tick_idxs], color="#cbd5e1", fontsize=9.8, family="DejaVu Sans")
    ax.tick_params(axis="y", colors="#cbd5e1", labelsize=9.8)
    ax.grid(axis="y", color="#1b3954", linestyle="-", linewidth=0.8, zorder=1)
    ax.set_xlim(-1.0, len(df) + 0.8)

    leg = ax.legend(loc="upper left", frameon=True, facecolor="#0c2238", edgecolor="#2a4a66", fontsize=9.8)
    for txt in leg.get_texts():
        txt.set_color("#f1f5f9")

    fig.text(
        0.05,
        0.040,
        "Đồng tác giả bộ dữ liệu: Huỳnh Tấn Tới & Trần Thị Mỹ Hướng • vhm43564h.github.io/VN-DARU-2 • Điểm chỉ số là tỷ suất chuẩn hóa, không phải thang điểm rủi ro.",
        color="#94a3b8",
        fontsize=9.8,
        family="DejaVu Sans",
    )

    os.makedirs(os.path.dirname(out_png), exist_ok=True)
    fig.savefig(out_png, dpi=100)
    plt.close(fig)
    return out_png


def render_period_og_card(snapshot: dict[str, Any], out_png: str | Path) -> str:
    """Renders a dedicated 1200x630 Open Graph PNG for a specific period bulletin."""
    out_p = Path(out_png)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    m = snapshot["metrics"]
    bars = snapshot.get("bars_13w", [])
    wk_start = snapshot["week_start"]
    wk_end = snapshot["week_end"]
    close_mon = snapshot.get("closing_monday_cycle", wk_end)
    wk_range_vi = fmt_week_range_vi(wk_start, wk_end, include_year=True)
    lr_date = (snapshot.get("legal_review") or {}).get("reviewed_date")
    lr_vi = fmt_date_vi(lr_date) if lr_date else "chưa xác minh"

    fig = plt.figure(figsize=(12.0, 6.3), dpi=100, facecolor="#faf9f5")
    # Header bar
    ax_top = fig.add_axes([0.0, 0.855, 1.0, 0.145], facecolor="#102e49")
    ax_top.set_xticks([])
    ax_top.set_yticks([])
    for sp in ax_top.spines.values():
        sp.set_visible(False)
    ax_top.text(
        0.05,
        0.60,
        f"VN-DARU • BẢN TIN DỮ LIỆU KỲ {fmt_date_vi(close_mon)} (TUẦN {wk_range_vi})",
        color="#6edac4",
        fontsize=12.2,
        fontweight="bold",
        family="DejaVu Sans",
        transform=ax_top.transAxes,
    )
    ax_top.text(
        0.05,
        0.18,
        "Chỉ số bất định pháp lý về tài sản số tại Việt Nam • Dữ liệu mở CC BY 4.0 • DOI: 10.5281/zenodo.24855725",
        color="#e2e8f0",
        fontsize=10.2,
        family="DejaVu Sans",
        transform=ax_top.transAxes,
    )

    # Left big score block (kept strictly within x in [0.05, 0.55] so it never touches the right 13-week chart)
    fig.text(0.05, 0.768, "VN-DARU / BÌNH QUÂN 13 TUẦN GẦN NHẤT", color="#006957", fontsize=11.0, fontweight="bold", family="DejaVu Sans")
    fig.text(0.05, 0.605, f"{fmt_num_vi(m['ma13_daru'])}", color="#005f53", fontsize=54.0, fontweight="bold", family="DejaVu Sans")
    fig.text(0.285, 0.618, "điểm\n(gốc = 100)", color="#374f5d", fontsize=12.2, fontweight="bold", family="DejaVu Sans")

    fig.text(
        0.05,
        0.495,
        f"Tỷ suất gộp 13 tuần: {fmt_num_vi(m['pooled13_daru'])} điểm\nKhoảng hậu nghiệm Jeffreys 95%: [{fmt_num_vi(m['ci13_lo'])}; {fmt_num_vi(m['ci13_hi'])}]",
        color="#122f48",
        fontsize=10.6,
        fontweight="bold",
        linespacing=1.38,
        family="DejaVu Sans",
    )
    fig.text(
        0.05,
        0.382,
        f"Tuần {wk_range_vi}: {m['n_dara_stories']} bài chính sách • {m['n_daru_stories']} bài nêu bất định\nĐiểm tuần đơn lẻ: {fmt_num_vi(m['vn_daru'])} điểm",
        color="#374f5d",
        fontsize=10.2,
        linespacing=1.38,
        family="DejaVu Sans",
    )
    fig.text(
        0.05,
        0.272,
        f"Theo dõi pháp lý (rà soát {lr_vi}): {m['open_questions']} / {m['total_questions']} câu hỏi mở\nMã còn mở: {', '.join(m.get('open_question_ids', []))}",
        color="#374f5d",
        fontsize=10.0,
        linespacing=1.38,
        family="DejaVu Sans",
    )

    # Right 13-week labeled story count bars
    if bars:
        ax_b = fig.add_axes([0.58, 0.30, 0.37, 0.46], facecolor="#e9f3ef")
        counts_13 = [int(b["n_daru"]) for b in bars]
        xs = np.arange(len(counts_13))
        cols = ["#b65026" if c == max(counts_13) and c > 0 else "#14766b" for c in counts_13]
        ax_b.bar(xs, [max(c, 0.08) for c in counts_13], color=cols, width=0.66)
        ymax_b = max(max(counts_13, default=1) + 1.2, 3.0)
        ax_b.set_ylim(0, ymax_b)
        for xi, ci in zip(xs, counts_13):
            ax_b.text(xi, ci + 0.14, str(ci), ha="center", va="bottom", fontsize=9.2, fontweight="bold", color="#102e49")
        ax_b.set_xticks([0, len(xs) - 1] if len(xs) > 1 else [0])
        ax_b.set_xticklabels(
            [fmt_date_vi(bars[0]["week_start"]), fmt_date_vi(bars[-1]["week_end"])] if len(xs) > 1 else [fmt_date_vi(bars[0]["week_start"])],
            fontsize=9.2,
            color="#374f5d",
        )
        ax_b.set_yticks([])
        ax_b.set_title(f"Số bài được gắn nhãn bất định mỗi tuần (13 tuần: {m['n_daru_13w']} bài)", fontsize=10.2, fontweight="bold", color="#102e49", pad=8)
        for side in ("top", "right", "left"):
            ax_b.spines[side].set_visible(False)
        ax_b.spines["bottom"].set_color("#728a8a")

    # Footer
    prov_note = "Có dữ liệu tạm tính" if snapshot.get("is_provisional_week") else "Bản nghiên cứu cố định v2.3.5"
    fig.text(
        0.05,
        0.135,
        f"Đồng tác giả bộ dữ liệu: Huỳnh Tấn Tới và Trần Thị Mỹ Hướng (Tác giả liên hệ)  •  Trạng thái kỳ: {prov_note}",
        color="#102e49",
        fontsize=11.2,
        fontweight="bold",
        family="DejaVu Sans",
    )
    fig.text(
        0.05,
        0.065,
        f"vhm43564h.github.io/VN-DARU-2/ban-tin/{wk_start}/  •  Bản tin dữ liệu tự động tách biệt với nhận định có chữ ký tác giả.",
        color="#455e69",
        fontsize=10.0,
        family="DejaVu Sans",
    )

    fig.savefig(str(out_p), dpi=100)
    plt.close(fig)
    return str(out_p)


def main() -> None:
    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    out_main = render_main_og_card(repo_root)
    snap_dir = Path(repo_root) / "docs" / "data" / "period_snapshots"
    og_dir = Path(repo_root) / "docs" / "assets" / "og"
    n_periods = 0
    if snap_dir.is_dir():
        for sp in sorted(snap_dir.glob("*.json")):
            snap = json.loads(sp.read_text(encoding="utf-8"))
            render_period_og_card(snap, og_dir / f"ban-tin-{snap['week_start']}.png")
            n_periods += 1
    print(f"[OK] Generated 1200x630 OG cards: {out_main} ({os.path.getsize(out_main):,} bytes) + {n_periods} period OG cards.")


if __name__ == "__main__":
    main()
