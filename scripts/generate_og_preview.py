# -*- coding: utf-8 -*-
"""
Generates 1200x630 Open Graph social preview cards (PNG) following editorial rule:
"Trên ảnh chỉ để một số chính kèm đơn vị, tên đại lượng và khoảng ngày."
  1. `docs/assets/og-preview.png` for the main VN-DARU Observatory.
  2. `docs/assets/og/ban-tin-<week_start>.png` for every per-period bulletin.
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

from editorial_vi import fmt_span_from_to_vi, fmt_week_natural_vi
from vndaru_stats import fmt_num_vi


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
    elif os.path.isfile(m_csv):
        df = pd.read_csv(m_csv)
        y_daru = df["VN_DARU"].values
    else:
        return out_png

    rep: dict[str, Any] = {}
    if os.path.isfile(r_json):
        rep = json.load(open(r_json, "r", encoding="utf-8"))

    ma13_val = rep.get("metrics", {}).get("ma13_daru", meta.get("latest_13w_mean", 100.0))
    w13_start = rep.get("window_13w_start") or meta.get("period_13w_start_monday") or "2026-09-14"
    w13_end = rep.get("window_13w_end") or meta.get("period_end_sunday") or "2026-12-13"
    span_vi = fmt_span_from_to_vi(w13_start, w13_end, include_from_word=True)

    fig = plt.figure(figsize=(12.0, 6.3), dpi=100, facecolor="#102e49")

    # Subtle top accent bar
    ax_accent = fig.add_axes([0.0, 0.982, 1.0, 0.018], facecolor="#14b8a6")
    ax_accent.axis("off")

    fig.text(
        0.06,
        0.875,
        "VN-DARU",
        color="#6edac4",
        fontsize=16.0,
        fontweight="bold",
        family="DejaVu Sans",
    )
    fig.text(
        0.06,
        0.790,
        "Chỉ số bất định pháp lý về tài sản số tại Việt Nam",
        color="#ffffff",
        fontsize=21.5,
        fontweight="bold",
        family="DejaVu Sans",
    )

    # Left panel: strictly ONE primary number + unit, metric name, and date range
    fig.text(
        0.06,
        0.545,
        f"{fmt_num_vi(ma13_val)}",
        color="#6edac4",
        fontsize=64.0,
        fontweight="bold",
        family="DejaVu Sans",
    )
    fig.text(
        0.315,
        0.562,
        "điểm",
        color="#e2e8f0",
        fontsize=22.0,
        fontweight="bold",
        family="DejaVu Sans",
    )
    fig.text(
        0.06,
        0.430,
        "VN-DARU trung bình 13 tuần",
        color="#ffffff",
        fontsize=17.5,
        fontweight="bold",
        family="DejaVu Sans",
    )
    fig.text(
        0.06,
        0.355,
        span_vi.capitalize(),
        color="#cbd5e1",
        fontsize=15.0,
        family="DejaVu Sans",
    )

    # Right panel: clean visual monthly silhouette (zero extra numbers)
    ax = fig.add_axes([0.53, 0.25, 0.41, 0.45], facecolor="#0c2238")
    x = np.arange(len(y_daru))
    ax.bar(x, y_daru, width=0.72, color="#14b8a6", alpha=0.88, zorder=3)
    ax.axhline(100.0, color="#94a3b8", linestyle="--", linewidth=1.1, alpha=0.75, zorder=2)
    ax.set_xticks([])
    ax.set_yticks([])
    ax.set_xlim(-1.0, len(y_daru) + 0.5)
    ax.set_ylim(0, max(float(np.nanmax(y_daru)), 120.0) * 1.12)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color("#2a4a66")

    fig.text(
        0.06,
        0.105,
        "Huỳnh Tấn Tới và Trần Thị Mỹ Hướng · Đồng tác giả bộ dữ liệu",
        color="#94a3b8",
        fontsize=12.5,
        family="DejaVu Sans",
    )

    os.makedirs(os.path.dirname(out_png), exist_ok=True)
    fig.savefig(out_png, dpi=100)
    plt.close(fig)
    return out_png


def render_period_og_card(snapshot: dict[str, Any], out_png: str | Path) -> str:
    """
    Renders a 1200x630 Open Graph PNG for a weekly bulletin with strictly one primary
    number + unit, metric name, and date range.
    """
    out_p = Path(out_png)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    m = snapshot["metrics"]
    bars = snapshot.get("bars_13w", [])
    wk_start = snapshot["week_start"]
    wk_end = snapshot["week_end"]
    wk_range_vi = fmt_week_natural_vi(wk_start, wk_end, include_year=True)
    w13_span_vi = fmt_span_from_to_vi(snapshot["window_13w_start"], snapshot["window_13w_end"], include_from_word=True)

    fig = plt.figure(figsize=(12.0, 6.3), dpi=100, facecolor="#faf9f5")

    ax_top = fig.add_axes([0.0, 0.84, 1.0, 0.16], facecolor="#102e49")
    ax_top.set_xticks([])
    ax_top.set_yticks([])
    for sp in ax_top.spines.values():
        sp.set_visible(False)
    ax_top.text(
        0.06,
        0.58,
        f"VN-DARU · Bản tin tuần {wk_range_vi}",
        color="#6edac4",
        fontsize=14.5,
        fontweight="bold",
        family="DejaVu Sans",
        transform=ax_top.transAxes,
    )
    ax_top.text(
        0.06,
        0.18,
        "Chỉ số bất định pháp lý về tài sản số tại Việt Nam",
        color="#ffffff",
        fontsize=12.0,
        family="DejaVu Sans",
        transform=ax_top.transAxes,
    )

    # Strictly ONE primary number + unit, metric name, and date range
    fig.text(
        0.06,
        0.545,
        f"{fmt_num_vi(m['ma13_daru'])}",
        color="#005f53",
        fontsize=64.0,
        fontweight="bold",
        family="DejaVu Sans",
    )
    fig.text(
        0.315,
        0.562,
        "điểm",
        color="#374f5d",
        fontsize=22.0,
        fontweight="bold",
        family="DejaVu Sans",
    )
    fig.text(
        0.06,
        0.425,
        "VN-DARU trung bình 13 tuần",
        color="#102e49",
        fontsize=18.0,
        fontweight="bold",
        family="DejaVu Sans",
    )
    fig.text(
        0.06,
        0.348,
        w13_span_vi.capitalize(),
        color="#455e69",
        fontsize=15.0,
        family="DejaVu Sans",
    )

    # Clean unnumbered 13-bar silhouette on the right
    if bars:
        ax_b = fig.add_axes([0.56, 0.27, 0.38, 0.44], facecolor="#e9f3ef")
        counts_13 = [int(b["n_daru"]) for b in bars]
        xs = np.arange(len(counts_13))
        max_c = max(counts_13) if counts_13 else 0
        cols = ["#b65026" if (c == max_c and c > 0) else "#14766b" for c in counts_13]
        ax_b.bar(xs, [max(c, 0.08) for c in counts_13], color=cols, width=0.66)
        ax_b.set_ylim(0, max(max_c + 1.0, 3.0))
        ax_b.set_xticks([])
        ax_b.set_yticks([])
        for side in ("top", "right", "left"):
            ax_b.spines[side].set_visible(False)
        ax_b.spines["bottom"].set_color("#728a8a")

    fig.text(
        0.06,
        0.105,
        "Huỳnh Tấn Tới và Trần Thị Mỹ Hướng · Đồng tác giả bộ dữ liệu",
        color="#455e69",
        fontsize=12.5,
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
