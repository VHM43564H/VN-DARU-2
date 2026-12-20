"""
VN-DARU Stratified Blind Human-Review Sampler & Classifier Quality Evaluator (P1.6)
-----------------------------------------------------------------------------------
Supports ongoing quality auditing without external LLM APIs and without overwriting
published v2.3.5 model predictions:
  1. Stratified sampling across up to 4 strata:
       - Stratum 1 (`DARU`): all articles with `pred_3_is_vn_strict_u == 1` when volume permits
         (or random sample with recorded inclusion probability `pi_1`).
       - Stratum 2 (`DARA_non_DARU`): random sample from `pred_2_is_vn_reg == 1 & pred_3 == 0`.
       - Stratum 3 (`InFilter_non_DARA`): random sample from `pred_2_is_vn_reg == 0` within manifest.
       - Stratum 4 (`OutOfKeywordFilter`, optional): random sample from an unfiltered sitemap URL
         frame CSV (`--raw-sitemap-frame`), explicitly noting when no out-of-filter frame is supplied
         so total press coverage is never over-claimed from keyword-filtered URLs alone.
  2. Exports blind dual-coder sheets (`coder_A_blind.csv`, `coder_B_blind.csv`) hiding machine
     labels (`pred_*`, `prob_*`, `stratum`) to prevent anchoring bias, alongside a separate sealed
     key (`sampling_frame_key.json`) and an offline statutory verification reading packet (`reading_packet.md`).
  3. Evaluates completed dual-coder + adjudicated CSVs on held-out temporal windows by period,
     outlet, and `content_tier` (`slug_only`, `title_lead`, `full_body`), reporting unweighted and
     inverse-probability-weighted `TP/FP/FN/TN`, `Precision`, `Recall`, and Beta-Binomial 95%
     credible intervals ONLY when denominators are positive.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import math
import random
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import pandas as pd
from scipy.stats import beta as sp_beta

CODEBOOK_VERSION = "v2.2"


def beta_jeffreys_interval_95(k: int, n: int) -> tuple[float | None, float | None]:
    """Exact 95% Beta(k + 0.5, n - k + 0.5) credible interval for binomial proportion when n > 0."""
    if n <= 0 or k < 0 or k > n:
        return None, None
    lo = 0.0 if k == 0 else float(sp_beta.ppf(0.025, k + 0.5, n - k + 0.5))
    hi = 1.0 if k == n else float(sp_beta.ppf(0.975, k + 0.5, n - k + 0.5))
    return round(lo, 4), round(hi, 4)


def build_blind_review_package(
    repo_root: str | Path,
    out_dir: str | Path,
    start_week: str | None = None,
    end_week: str | None = None,
    max_daru: int = 50,
    n_dara_non_daru: int = 20,
    n_non_dara: int = 15,
    n_out_of_filter: int = 15,
    raw_sitemap_frame_csv: str | Path | None = None,
    seed: int = 20261220,
) -> dict[str, Any]:
    """
    Generates blind dual-coder CSV workbooks, a sealed sampling key JSON, and an offline
    author reading packet (highlighting clustered dates/outlets) for a target time window.
    """
    root = Path(repo_root)
    out_p = Path(out_dir)
    out_p.mkdir(parents=True, exist_ok=True)

    man_p = root / "docs" / "downloads" / "VN_DARU_Article_Manifest_Public.csv"
    df = pd.read_csv(man_p, low_memory=False)
    in_sm = df["in_sitemap_10"].astype(str).str.lower().isin(["true", "1"])
    df = df[in_sm].copy()
    if "is_unique_paper_story_week" in df.columns:
        df = df[df["is_unique_paper_story_week"].astype(float) == 1.0].copy()

    all_weeks = sorted(df["week"].astype(str).unique())
    if not start_week:
        # Default: trailing 13 weeks in manifest
        wk_csv = pd.read_csv(root / "docs" / "downloads" / "VN_DARU_Weekly_Index.csv")
        start_week = str(wk_csv["week"].iloc[max(0, len(wk_csv) - 13)])
    if not end_week:
        wk_csv = pd.read_csv(root / "docs" / "downloads" / "VN_DARU_Weekly_Index.csv")
        end_week = str(wk_csv["week"].iloc[-1])

    sub = df[(df["week"].astype(str) >= start_week) & (df["week"].astype(str) <= end_week)].copy().reset_index(drop=True)
    rng = random.Random(seed)

    s1_pool = sub[sub["pred_3_is_vn_strict_u"].astype(int) == 1].to_dict(orient="records")
    s2_pool = sub[(sub["pred_2_is_vn_reg"].astype(int) == 1) & (sub["pred_3_is_vn_strict_u"].astype(int) == 0)].to_dict(orient="records")
    s3_pool = sub[sub["pred_2_is_vn_reg"].astype(int) == 0].to_dict(orient="records")

    def _draw_stratum(pool: list[dict[str, Any]], target_n: int, stratum_name: str, source_tag: str) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        N_h = len(pool)
        if N_h == 0 or target_n <= 0:
            return [], {"stratum": stratum_name, "N_frame": N_h, "n_sampled": 0, "inclusion_prob": 0.0, "sampling_weight": None, "source": source_tag}
        n_h = min(N_h, target_n)
        chosen = list(pool) if n_h == N_h else rng.sample(pool, n_h)
        pi_h = n_h / N_h
        wt_h = 1.0 / pi_h
        for r in chosen:
            r["_stratum"] = stratum_name
            r["_inclusion_prob"] = round(pi_h, 6)
            r["_sampling_weight"] = round(wt_h, 4)
            r["_frame_source"] = source_tag
        return chosen, {
            "stratum": stratum_name,
            "N_frame": N_h,
            "n_sampled": n_h,
            "inclusion_prob": round(pi_h, 6),
            "sampling_weight": round(wt_h, 4),
            "source": source_tag,
        }

    s1_drawn, s1_meta = _draw_stratum(s1_pool, max_daru, "S1_DARU_Predicted", "VN_DARU_Article_Manifest_Public.csv")
    s2_drawn, s2_meta = _draw_stratum(s2_pool, n_dara_non_daru, "S2_DARA_NonDARU", "VN_DARU_Article_Manifest_Public.csv")
    s3_drawn, s3_meta = _draw_stratum(s3_pool, n_non_dara, "S3_InFilter_NonDARA", "VN_DARU_Article_Manifest_Public.csv")

    s4_drawn: list[dict[str, Any]] = []
    out_of_filter_available = False
    if raw_sitemap_frame_csv and Path(raw_sitemap_frame_csv).is_file():
        out_of_filter_available = True
        raw_df = pd.read_csv(raw_sitemap_frame_csv, low_memory=False)
        known_urls = set(df["url"].astype(str))
        raw_sub = raw_df[
            (raw_df["week"].astype(str) >= start_week)
            & (raw_df["week"].astype(str) <= end_week)
            & (~raw_df["url"].astype(str).isin(known_urls))
        ].to_dict(orient="records")
        for r in raw_sub:
            r.setdefault("pred_1_is_reg", 0)
            r.setdefault("pred_2_is_vn_reg", 0)
            r.setdefault("pred_3_is_vn_strict_u", 0)
            r.setdefault("pred_6_crime_only", 0)
            r.setdefault("content_tier", "out_of_filter_url")
        s4_drawn, s4_meta = _draw_stratum(raw_sub, n_out_of_filter, "S4_OutOfKeywordFilter", str(Path(raw_sitemap_frame_csv).name))
    else:
        s4_meta = {
            "stratum": "S4_OutOfKeywordFilter",
            "N_frame": None,
            "n_sampled": 0,
            "inclusion_prob": None,
            "sampling_weight": None,
            "source": None,
            "coverage_warning": (
                "No unfiltered raw sitemap URL frame provided; sample evaluates precision/recall strictly within the "
                "26-keyword candidate URL universe and CANNOT measure recall over all newspaper articles."
            ),
        }

    combined = s1_drawn + s2_drawn + s3_drawn + s4_drawn
    # Shuffle combined order so coders cannot infer stratum from row position!
    rng.shuffle(combined)

    blind_fields = [
        "sample_id",
        "pub_date",
        "week",
        "sitemap_paper",
        "content_tier",
        "url",
        "codebook_version",
        "criteria_reminder",
        "coder_id",
        "coded_date",
        "human_1_is_reg",
        "human_2_is_vn_reg",
        "human_3_is_vn_strict_u",
        "human_6_crime_only",
        "statutory_instrument_or_draft",
        "linked_question_id",
        "rationale_notes",
    ]
    adjudication_fields = [
        "sample_id",
        "pub_date",
        "week",
        "sitemap_paper",
        "url",
        "coder_A_daru",
        "coder_B_daru",
        "disagreement_flag",
        "adjudicated_1_is_reg",
        "adjudicated_2_is_vn_reg",
        "adjudicated_3_is_vn_strict_u",
        "adjudicated_6_crime_only",
        "adjudicator_id",
        "adjudication_rationale",
    ]

    blind_rows: list[dict[str, Any]] = []
    sealed_items: list[dict[str, Any]] = []
    for idx, item in enumerate(combined, start=1):
        sid = f"REV-{start_week.replace('-', '')}-{idx:03d}"
        blind_rows.append(
            {
                "sample_id": sid,
                "pub_date": str(item.get("pub_date", "")),
                "week": str(item.get("week", "")),
                "sitemap_paper": str(item.get("sitemap_paper", "")),
                "content_tier": str(item.get("content_tier", "")),
                "url": str(item.get("url", "")),
                "codebook_version": CODEBOOK_VERSION,
                "criteria_reminder": "DARA=chính sách tài sản số VN; DARU=nêu điểm chưa rõ/dự thảo/vướng mắc pháp lý VN (không tính vụ án hình sự thuần túy)",
                "coder_id": "",
                "coded_date": "",
                "human_1_is_reg": "",
                "human_2_is_vn_reg": "",
                "human_3_is_vn_strict_u": "",
                "human_6_crime_only": "",
                "statutory_instrument_or_draft": "",
                "linked_question_id": "",
                "rationale_notes": "",
            }
        )
        sealed_items.append(
            {
                "sample_id": sid,
                "url": str(item.get("url", "")),
                "pub_date": str(item.get("pub_date", "")),
                "week": str(item.get("week", "")),
                "sitemap_paper": str(item.get("sitemap_paper", "")),
                "content_tier": str(item.get("content_tier", "")),
                "stratum": item["_stratum"],
                "inclusion_prob": item["_inclusion_prob"],
                "sampling_weight": item["_sampling_weight"],
                "machine_pred_1_is_reg": int(item.get("pred_1_is_reg", 0)),
                "machine_pred_2_is_vn_reg": int(item.get("pred_2_is_vn_reg", 0)),
                "machine_pred_3_is_vn_strict_u": int(item.get("pred_3_is_vn_strict_u", 0)),
                "machine_pred_6_crime_only": int(item.get("pred_6_crime_only", 0)),
                "machine_prob_3_is_vn_strict_u": round(float(item.get("prob_3_is_vn_strict_u", 0.0) or 0.0), 6),
            }
        )

    for coder_tag in ("coder_A_blind.csv", "coder_B_blind.csv"):
        with (out_p / coder_tag).open("w", encoding="utf-8", newline="\n") as f_c:
            w = csv.DictWriter(f_c, fieldnames=blind_fields, lineterminator="\n")
            w.writeheader()
            w.writerows(blind_rows)

    with (out_p / "adjudication_template.csv").open("w", encoding="utf-8", newline="\n") as f_a:
        wa = csv.DictWriter(f_a, fieldnames=adjudication_fields, lineterminator="\n")
        wa.writeheader()
        for br in blind_rows:
            wa.writerow(
                {
                    "sample_id": br["sample_id"],
                    "pub_date": br["pub_date"],
                    "week": br["week"],
                    "sitemap_paper": br["sitemap_paper"],
                    "url": br["url"],
                    "coder_A_daru": "",
                    "coder_B_daru": "",
                    "disagreement_flag": "",
                    "adjudicated_1_is_reg": "",
                    "adjudicated_2_is_vn_reg": "",
                    "adjudicated_3_is_vn_strict_u": "",
                    "adjudicated_6_crime_only": "",
                    "adjudicator_id": "",
                    "adjudication_rationale": "",
                }
            )

    generated_date = dt.date.today().isoformat()
    key_payload = {
        "schema_version": "1.0",
        "codebook_version": CODEBOOK_VERSION,
        "generated_date": generated_date,
        "seed": seed,
        "window_start_week": start_week,
        "window_end_week": end_week,
        "out_of_filter_frame_included": out_of_filter_available,
        "strata_summary": [s1_meta, s2_meta, s3_meta, s4_meta],
        "total_sampled": len(sealed_items),
        "items": sealed_items,
    }
    (out_p / "sampling_frame_key.json").write_text(
        json.dumps(key_payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )

    # Generate offline Author Reading & Statutory Grouping Packet (zero external API!)
    by_date = defaultdict(list)
    for r in sorted(s1_pool, key=lambda x: (str(x.get("pub_date", "")), str(x.get("sitemap_paper", "")))):
        by_date[str(r.get("pub_date", ""))].append(r)

    cluster_lines = []
    for pdate, items_d in sorted(by_date.items(), reverse=True):
        outlets_d = sorted({str(x.get("sitemap_paper", "")) for x in items_d})
        cluster_lines.append(f"### Ngày `{pdate}` — `{len(items_d)}` bài gắn nhãn DARU trên `{len(outlets_d)}` báo ({', '.join(outlets_d)})")
        for x in items_d:
            cluster_lines.append(
                f"- `{x.get('sitemap_paper')}` (`tier={x.get('content_tier')}`): {x.get('url')}\n"
                f"  - *Câu hỏi kiểm tra cho tác giả:* Bài này đề cập văn bản/dự thảo nào (số hiệu, điều khoản, tình trạng hiệu lực)? "
                f"Có trùng cùng một sự kiện/dự thảo với bài khác cùng ngày không? Thuộc mã nào trong 19 câu hỏi pháp lý?"
            )
    clusters_md = "\n".join(cluster_lines) or "- Không có bài gắn nhãn DARU trong khoảng tuần đã chọn."

    packet_md = f"""# Gói đọc đối chiếu thủ công & gợi ý câu hỏi biên tập ({start_week} → {end_week})

- **Phiên bản Codebook:** `{CODEBOOK_VERSION}` (`prompts/CODEBOOK_VN_DARU_v2_2.md`)
- **Tổng số bài gắn nhãn DARU trong kỳ:** `{len(s1_pool)}` bài (đã chọn `{s1_meta['n_sampled']}` bài vào tệp chấm mù hai người độc lập `coder_A_blind.csv` & `coder_B_blind.csv`)
- **Khung lấy mẫu ngoài bộ lọc từ khóa:** `{'Có' if out_of_filter_available else 'Chưa cung cấp (chỉ đánh giá trong tập URL qua bộ lọc 26 từ khóa)'}`
- **Nguyên tắc bắt buộc:** Ẩn nhãn máy khi hai người chấm độc lập; không dùng kết quả tuần lẻ để tự ghi đè nhãn mô hình `v2.3.5` đã phát hành; không kết luận `N` bài báo tương ứng `N` thay đổi pháp luật trước khi nhóm các bài theo văn bản quy phạm gốc.

## Danh sách bài gắn nhãn DARU nhóm theo ngày đăng để tác giả đọc đối chiếu
{clusters_md}
"""
    (out_p / "reading_packet.md").write_text(packet_md, encoding="utf-8", newline="\n")
    return key_payload


def evaluate_adjudicated_sample(
    sampling_key_json: str | Path,
    adjudicated_csv: str | Path,
    coder_a_csv: str | Path | None = None,
    coder_b_csv: str | Path | None = None,
) -> dict[str, Any]:
    """
    Evaluates machine predictions against completed human-adjudicated labels on held-out windows.
    Reports unweighted & design-weighted TP/FP/FN/TN, Precision, Recall, Beta-Binomial 95% intervals,
    and breakdowns by week, outlet, and content_tier, computing ratios ONLY when denominators > 0.
    """
    key_data = json.loads(Path(sampling_key_json).read_text(encoding="utf-8"))
    key_by_id = {it["sample_id"]: it for it in key_data["items"]}

    adj_df = pd.read_csv(adjudicated_csv)
    records = []
    for _, row in adj_df.iterrows():
        sid = str(row["sample_id"]).strip()
        if sid not in key_by_id:
            raise ValueError(f"Unknown sample_id in adjudicated CSV: {sid!r}")
        raw_h = row.get("adjudicated_3_is_vn_strict_u")
        if pd.isna(raw_h) or str(raw_h).strip() == "":
            raise ValueError(f"Missing adjudicated_3_is_vn_strict_u for {sid}")
        h_daru = int(float(raw_h))
        if h_daru not in (0, 1):
            raise ValueError(f"Invalid binary label {raw_h!r} for {sid}")
        meta = key_by_id[sid]
        records.append(
            {
                **meta,
                "human_daru": h_daru,
                "machine_daru": int(meta["machine_pred_3_is_vn_strict_u"]),
                "weight": float(meta["sampling_weight"] or 1.0),
            }
        )

    def _summarize_group(items: list[dict[str, Any]]) -> dict[str, Any]:
        tp = sum(1 for x in items if x["machine_daru"] == 1 and x["human_daru"] == 1)
        fp = sum(1 for x in items if x["machine_daru"] == 1 and x["human_daru"] == 0)
        fn = sum(1 for x in items if x["machine_daru"] == 0 and x["human_daru"] == 1)
        tn = sum(1 for x in items if x["machine_daru"] == 0 and x["human_daru"] == 0)

        w_tp = sum(x["weight"] for x in items if x["machine_daru"] == 1 and x["human_daru"] == 1)
        w_fp = sum(x["weight"] for x in items if x["machine_daru"] == 1 and x["human_daru"] == 0)
        w_fn = sum(x["weight"] for x in items if x["machine_daru"] == 0 and x["human_daru"] == 1)
        w_tn = sum(x["weight"] for x in items if x["machine_daru"] == 0 and x["human_daru"] == 0)

        pred_pos = tp + fp
        true_pos = tp + fn
        prec_unw = round(tp / pred_pos, 4) if pred_pos > 0 else None
        rec_unw = round(tp / true_pos, 4) if true_pos > 0 else None
        prec_ci = beta_jeffreys_interval_95(tp, pred_pos) if pred_pos > 0 else (None, None)
        rec_ci = beta_jeffreys_interval_95(tp, true_pos) if true_pos > 0 else (None, None)

        w_pred_pos = w_tp + w_fp
        w_true_pos = w_tp + w_fn
        prec_wt = round(w_tp / w_pred_pos, 4) if w_pred_pos > 0 else None
        rec_wt = round(w_tp / w_true_pos, 4) if w_true_pos > 0 else None

        return {
            "n_evaluated": len(items),
            "tp": tp,
            "fp": fp,
            "fn": fn,
            "tn": tn,
            "precision_unweighted": prec_unw,
            "precision_unweighted_ci95": list(prec_ci),
            "recall_unweighted": rec_unw,
            "recall_unweighted_ci95": list(rec_ci),
            "weighted_tp": round(w_tp, 3),
            "weighted_fp": round(w_fp, 3),
            "weighted_fn": round(w_fn, 3),
            "weighted_tn": round(w_tn, 3),
            "precision_design_weighted": prec_wt,
            "recall_design_weighted": rec_wt,
        }

    by_tier: dict[str, Any] = {}
    for tier in sorted({x["content_tier"] for x in records}):
        by_tier[tier] = _summarize_group([x for x in records if x["content_tier"] == tier])

    by_outlet: dict[str, Any] = {}
    for outlet in sorted({x["sitemap_paper"] for x in records}):
        by_outlet[outlet] = _summarize_group([x for x in records if x["sitemap_paper"] == outlet])

    by_week: dict[str, Any] = {}
    for wk in sorted({x["week"] for x in records}):
        by_week[wk] = _summarize_group([x for x in records if x["week"] == wk])

    inter_coder = None
    if coder_a_csv and coder_b_csv and Path(coder_a_csv).is_file() and Path(coder_b_csv).is_file():
        dfa = pd.read_csv(coder_a_csv).set_index("sample_id")
        dfb = pd.read_csv(coder_b_csv).set_index("sample_id")
        common_ids = [sid for sid in dfa.index if sid in dfb.index]
        n_agree, n_disagree = 0, 0
        for sid in common_ids:
            va = int(float(dfa.loc[sid, "human_3_is_vn_strict_u"]))
            vb = int(float(dfb.loc[sid, "human_3_is_vn_strict_u"]))
            if va == vb:
                n_agree += 1
            else:
                n_disagree += 1
        n_tot_c = n_agree + n_disagree
        inter_coder = {
            "n_dual_coded": n_tot_c,
            "n_concordant": n_agree,
            "n_disagreements": n_disagree,
            "raw_agreement_rate": round(n_agree / n_tot_c, 4) if n_tot_c > 0 else None,
        }

    return {
        "window_start_week": key_data["window_start_week"],
        "window_end_week": key_data["window_end_week"],
        "codebook_version": key_data["codebook_version"],
        "out_of_filter_frame_included": key_data["out_of_filter_frame_included"],
        "overall": _summarize_group(records),
        "inter_coder_pre_adjudication": inter_coder,
        "by_content_tier": by_tier,
        "by_outlet": by_outlet,
        "by_week": by_week,
        "governance_note": (
            "Held-out evaluation report only. Published v2.3.5 labels are never overwritten; "
            "any formal classifier revision requires a versioned study comparison table and changelog entry."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate blind stratified review sample or evaluate adjudicated labels.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_gen = sub.add_parser("sample", help="Create blind coder sheets & offline reading packet")
    p_gen.add_argument("--out-dir", required=True, help="Directory to write blind coder sheets & key")
    p_gen.add_argument("--start-week", default=None)
    p_gen.add_argument("--end-week", default=None)
    p_gen.add_argument("--raw-sitemap-frame", default=None)
    p_gen.add_argument("--seed", type=int, default=20261220)

    p_ev = sub.add_parser("evaluate", help="Evaluate completed adjudicated CSV against sealed sampling key")
    p_ev.add_argument("--key", required=True, help="Path to sampling_frame_key.json")
    p_ev.add_argument("--adjudicated", required=True, help="Path to completed adjudication CSV")
    p_ev.add_argument("--coder-a", default=None)
    p_ev.add_argument("--coder-b", default=None)
    p_ev.add_argument("--out-json", default=None)

    args = parser.parse_args()
    repo_root = Path(__file__).resolve().parents[1]

    if args.cmd == "sample":
        res = build_blind_review_package(
            repo_root=repo_root,
            out_dir=args.out_dir,
            start_week=args.start_week,
            end_week=args.end_week,
            raw_sitemap_frame_csv=args.raw_sitemap_frame,
            seed=args.seed,
        )
        print(f"[OK] Generated blind review package ({res['total_sampled']} items) in {args.out_dir}")
    elif args.cmd == "evaluate":
        ev = evaluate_adjudicated_sample(args.key, args.adjudicated, args.coder_a, args.coder_b)
        txt = json.dumps(ev, indent=2, ensure_ascii=False)
        if args.out_json:
            Path(args.out_json).write_text(txt + "\n", encoding="utf-8", newline="\n")
        print(txt)


if __name__ == "__main__":
    main()
