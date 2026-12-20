# -*- coding: utf-8 -*-
"""
VN-DARU Open Data Observatory — Self-Contained Bundle Builder & Immutable Checksum Verifier
-------------------------------------------------------------------------------------------
P0.4 & P1–P2 Isolation & Integrity Guarantees:
  1. 100% self-contained inside `VN-DARU-2`: zero reads from and zero writes to parent or
     sibling repositories (`../VN-DARU-2.0`, `../VN-DARU-Branch3-Micro`, `../ASEAN-DARU`).
     Clean standalone clones produce identical `VN_DARU_Metadata.json` and `vndaru_portal_data.json`.
  2. Never overwrites live `VN_DARU_Weekly_Index.csv`, `VN_DARU_10Papers_Panel.csv`, or
     `VN_DARU_Article_Manifest_Public.csv` with 308-week baseline files.
  3. Independent immutable reference verification (`verify_frozen_v235_immutability`) checks
     every frozen `v2.3.5` release artifact against `models/frozen_v235_checksums.json` AND
     verifies the first 308 rows of live CSVs remain byte/value identical to `v2.3.5`.
  4. True read-only verification modes (`--verify-checksums` and `--check-only`) make ZERO
     file modifications.
  5. `--preserve-timestamps` rebuilds reports, HTML, OG cards, and static pages without
     altering crawl dates or legal review dates.
  6. Synchronizes shared Vietnamese editorial catalog (`content/editorial_vi.json`) across
     `vndaru_portal_data.json`, pre-JS `docs/index.html`, static subpages, and OG cards.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import html as _html_lib
import json
import os
import re as _re
import subprocess
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from content_guards import (
    QUEUE_REL,
    READER_CSV,
    enrich_rows_with_watch_vi,
    label_provenance,
    load_legal_watch,
    reader_csv_bytes,
    scan_press_for_instruments,
    scope_sensitivity,
)
from editorial_vi import (
    compare_score_to_baseline_100_vi,
    enrich_ledger_records_vi,
    fmt_date_natural_vi,
    fmt_span_from_to_vi,
    fmt_week_natural_vi,
    load_editorial_vi,
    select_open_question_example,
)
from notes_engine import load_authors_registry, load_notes_catalog
from vndaru_stats import (
    compute_13w_summary,
    extract_validated_weekly_table,
    fmt_int_vi,
    fmt_num_vi,
    jeffreys_bounds_scaled,
    read_and_validate_ledger,
    resolve_approved_legal_review,
    resolve_effective_ledger,
)


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _count_csv_data_rows(path: str | Path) -> int:
    """Counts non-header data rows in a UTF-8 CSV without loading columns into memory."""
    if not os.path.isfile(path):
        return 0
    with open(path, "rb") as f:
        n_lines = sum(1 for line in f if line.strip())
    return max(0, n_lines - 1)


def _load_portal_spillovers(repo_root: str) -> list[dict[str, Any]]:
    """Loads frozen v2.3.5 posterior regression summary rows strictly from inside VN-DARU-2."""
    sp_model_p = os.path.join(repo_root, "models", "v23_spillover_posteriors.json")
    if os.path.isfile(sp_model_p):
        return json.load(open(sp_model_p, "r", encoding="utf-8"))
    old_bundle = os.path.join(repo_root, "docs", "data", "vndaru_portal_data.json")
    if os.path.isfile(old_bundle):
        try:
            return json.load(open(old_bundle, "r", encoding="utf-8")).get("spillovers", [])
        except Exception:
            pass
    return []


def verify_frozen_v235_immutability(repo_root: str) -> None:
    """
    Verifies all frozen v2.3.5 Zenodo release files against the independent immutable manifest
    `models/frozen_v235_checksums.json`, AND checks that rows 0..307 of live rolling CSVs
    match the 308-week frozen release.
    """
    frz_manifest_p = os.path.join(repo_root, "models", "frozen_v235_checksums.json")
    if not os.path.isfile(frz_manifest_p):
        raise FileNotFoundError(f"Missing immutable frozen reference manifest: {frz_manifest_p}")
    frz_manifest = json.load(open(frz_manifest_p, "r", encoding="utf-8"))
    dl_dir = os.path.join(repo_root, "docs", "downloads")

    errors: list[str] = []
    for fn, spec in frz_manifest.get("files", {}).items():
        fp = os.path.join(dl_dir, fn)
        if not os.path.isfile(fp):
            errors.append(f"Frozen v2.3.5 file missing: {fn}")
            continue
        actual_b = os.path.getsize(fp)
        actual_h = sha256_file(fp)
        if actual_b != int(spec["bytes"]):
            errors.append(f"Frozen v2.3.5 byte-size altered on {fn}: expected {spec['bytes']}, got {actual_b}")
        if actual_h != spec["sha256"]:
            errors.append(f"Frozen v2.3.5 SHA-256 altered on {fn}: expected {spec['sha256']}, got {actual_h}")

    frz_wk_p = os.path.join(dl_dir, "VN_DARU_v23_Weekly_308wks.csv")
    live_wk_p = os.path.join(dl_dir, "VN_DARU_Weekly_Index.csv")
    if os.path.isfile(frz_wk_p) and os.path.isfile(live_wk_p):
        df_frz = pd.read_csv(frz_wk_p)
        df_live = pd.read_csv(live_wk_p)
        if len(df_live) < 308:
            errors.append(f"VN_DARU_Weekly_Index.csv has fewer than 308 baseline rows ({len(df_live)})")
        else:
            for col in ("week", "VN_DARU", "VN_DARA", "n_daru_stories", "n_dara_stories", "tot_10papers_stab", "is_provisional"):
                for i in range(308):
                    a, b = df_frz.loc[i, col], df_live.loc[i, col]
                    if col == "week":
                        if str(a) != str(b):
                            errors.append(f"Baseline week row {i+1} altered: {a} -> {b}")
                            break
                    elif abs(float(a) - float(b)) > 1e-9:
                        errors.append(f"Baseline {col} row {i+1} altered: {a} -> {b}")
                        break

    if errors:
        for e in errors:
            print(f"[FROZEN-GUARD ERROR] {e}", file=sys.stderr)
        sys.exit(1)
    print(f"[FROZEN-GUARD PASS] All {len(frz_manifest.get('files', {}))} immutable v2.3.5 release files and 308 baseline rows verified.")


def verify_downloads_integrity(dl_dir: str, repo_root: str | None = None) -> None:
    """Read-only CI gate: verifies SHA-256 + byte size, 0 prose leaks, 0 legacy columns, Mean=100, and frozen immutability."""
    if repo_root is None:
        repo_root = os.path.abspath(os.path.join(dl_dir, "..", ".."))
    verify_frozen_v235_immutability(repo_root)

    meta_p = os.path.join(dl_dir, "VN_DARU_Metadata.json")
    if not os.path.isfile(meta_p):
        print("[VERIFY ERROR] Missing VN_DARU_Metadata.json", file=sys.stderr)
        sys.exit(1)
    with open(meta_p, "r", encoding="utf-8") as f:
        meta = json.load(f)

    rec_sha = meta.get("sha256_checksums", {})
    rec_files = {x["file"]: x for x in meta.get("files", [])}
    actual_files = sorted(
        fn for fn in os.listdir(dl_dir) if os.path.isfile(os.path.join(dl_dir, fn)) and fn != "VN_DARU_Metadata.json"
    )

    errors: list[str] = []
    if set(actual_files) != set(rec_sha.keys()):
        errors.append(f"File list mismatch: disk={actual_files} vs metadata={sorted(rec_sha.keys())}")

    for fn in actual_files:
        fp = os.path.join(dl_dir, fn)
        actual_h = sha256_file(fp)
        actual_b = os.path.getsize(fp)
        if rec_sha.get(fn) != actual_h:
            errors.append(f"SHA-256 mismatch on {fn}: expected {rec_sha.get(fn)}, got {actual_h}")
        if fn in rec_files and int(rec_files[fn]["bytes"]) != actual_b:
            errors.append(f"Byte-length mismatch on {fn}: expected {rec_files[fn]['bytes']}, got {actual_b}")
        if fn.endswith(".csv"):
            cols_orig = set(pd.read_csv(fp, nrows=1).columns)
            cols_low = {c.lower() for c in cols_orig}
            leaked = cols_low & {"title", "lead", "body"}
            if leaked:
                errors.append(f"Copyright guard triggered on {fn}: forbidden prose columns {leaked}")
            dep_e2e = cols_orig & {
                "VN_DARU_e2e_ci95_lo",
                "VN_DARU_e2e_ci95_hi",
                "VN_DARU_boot_median",
                "VN_DARA_boot_median",
                "VN_DARU_post_median",
            }
            if dep_e2e:
                errors.append(f"Deprecated column guard triggered on {fn}: {dep_e2e}")
            if fn in {"VN_DARU_v23_Weekly_308wks.csv", "VN_DARU_Weekly_Index.csv"}:
                df_chk = pd.read_csv(fp, nrows=308)
                m_u = float(df_chk["VN_DARU"].dropna().mean())
                if abs(m_u - 100.0) > 0.05:
                    errors.append(f"Mean=100 guard triggered on {fn}: mean(VN_DARU)={m_u:.4f} != 100.0")
                if "VN_DARU_raw_pooled" in df_chk.columns:
                    max_d = float((df_chk["VN_DARU"] - df_chk["VN_DARU_raw_pooled"]).abs().max())
                    if max_d > 0.01:
                        errors.append(f"Observed-Primary guard triggered on {fn}: max|VN_DARU - VN_DARU_raw_pooled|={max_d:.4f}")

    if errors:
        for e in errors:
            print(f"[VERIFY ERROR] {e}", file=sys.stderr)
        sys.exit(1)
    print(f"[VERIFY PASS] All {len(actual_files)} files in docs/downloads/ match exact SHA-256, byte size, zero-prose & v2.3 ME guards.")


def run_readonly_full_check(repo_root: str) -> None:
    """Strictly read-only verification of checksums, frozen baseline, notes catalog, and audit_vndaru.py."""
    dl_dir = os.path.join(repo_root, "docs", "downloads")
    verify_downloads_integrity(dl_dir, repo_root=repo_root)
    load_notes_catalog(repo_root)
    tools_audit = os.path.join(repo_root, "tools", "audit_vndaru.py")
    if os.path.isfile(tools_audit):
        rc = subprocess.call([sys.executable, tools_audit, repo_root])
        if rc != 0:
            sys.exit(rc)
    verify_site = os.path.join(repo_root, "tools", "verify_site_build.py")
    if os.path.isfile(verify_site):
        rc2 = subprocess.call([sys.executable, verify_site, repo_root])
        if rc2 != 0:
            sys.exit(rc2)
    print("[CHECK-ONLY PASS] Read-only repository, statistical, and site verification succeeded.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Self-contained VN-DARU portal bundle builder & checksum verifier.")
    parser.add_argument("--verify-checksums", action="store_true", help="Read-only: verify docs/downloads/ & frozen v2.3.5 checksums and exit")
    parser.add_argument("--check-only", action="store_true", help="Read-only: full checksum, frozen baseline, notes, and statistical audit")
    parser.add_argument("--preserve-timestamps", action="store_true", help="Rebuild bundle, reports, OG & HTML without altering crawl/build dates")
    parser.add_argument("--verify-only-source", action="store_true", help="Backward-compatible alias for self-contained build from docs/downloads/")
    args = parser.parse_args()

    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    dl_dir = os.path.join(repo_root, "docs", "downloads")
    data_dir = os.path.join(repo_root, "docs", "data")
    models_dir = os.path.join(repo_root, "models")
    os.makedirs(dl_dir, exist_ok=True)
    os.makedirs(data_dir, exist_ok=True)

    if args.verify_checksums:
        verify_downloads_integrity(dl_dir, repo_root=repo_root)
        return
    if args.check_only:
        run_readonly_full_check(repo_root)
        return

    editorial_doc = load_editorial_vi(repo_root)

    site_cfg_p = os.path.join(models_dir, "site_config.json")
    site_cfg = json.load(open(site_cfg_p, "r", encoding="utf-8")) if os.path.isfile(site_cfg_p) else {}
    portal_version = str(site_cfg.get("portal_version", "2.5.0-web"))
    site_origin = str(site_cfg.get("site_origin", "https://vhm43564h.github.io")).rstrip("/")
    base_path = "/" + str(site_cfg.get("base_path", "/VN-DARU-2/")).strip("/") + "/"
    portal_url = site_origin + base_path

    root_cff = os.path.join(repo_root, "CITATION.cff")
    if os.path.isfile(root_cff):
        cff_bytes = open(root_cff, "rb").read().replace(b"\r\n", b"\n")
        open(os.path.join(repo_root, "docs", "CITATION.cff"), "wb").write(cff_bytes)
        open(os.path.join(dl_dir, "CITATION.cff"), "wb").write(cff_bytes)

    wk = pd.read_csv(os.path.join(dl_dir, "VN_DARU_Weekly_Index.csv"))
    sc_cfg_p = os.path.join(models_dir, "v22_scaling_constants.json")
    sc_cfg_obj = json.load(open(sc_cfg_p, "r", encoding="utf-8"))
    mu_u_cfg = float(sc_cfg_obj["mu_rate_daru_per10k"])
    mu_a_cfg = float(sc_cfg_obj["mu_rate_dara_per10k"])
    vtab = extract_validated_weekly_table(wk, mu_per10k=mu_u_cfg, n_frozen=308)

    period_end_monday = str(vtab["week"].iloc[-1])
    period_end_sunday = (dt.date.fromisoformat(period_end_monday) + dt.timedelta(days=6)).isoformat()

    legal_rev = resolve_approved_legal_review(repo_root, as_of_date=period_end_sunday)
    live_ledger_p = Path(dl_dir) / "tab_licensing_open_questions_ledger.csv"
    legal_watch: dict[str, Any] = {}
    if legal_rev["verified"] and legal_rev["csv_path"] and Path(legal_rev["csv_path"]).resolve() != live_ledger_p.resolve():
        _, legal_watch, snap_bytes = resolve_effective_ledger(repo_root, legal_rev, period_end_monday, period_end_sunday)
        if not live_ledger_p.is_file() or live_ledger_p.read_bytes() != snap_bytes:
            live_ledger_p.write_bytes(snap_bytes)
    led_info = read_and_validate_ledger(live_ledger_p)
    legal_rev_date = legal_rev["reviewed_date"] if legal_rev["verified"] else None

    # Reader CSV: one score column that reproduces the 13-week mean on the homepage
    Path(dl_dir, READER_CSV).write_bytes(
        reader_csv_bytes(
            [
                {"week": str(r["week"]), "score": float(r["active_daru"]), "n_dara": r["n_dara_stories"], "n_daru": r["n_daru_stories"], "is_provisional": r["is_provisional"]}
                for _, r in vtab.iterrows()
            ]
        )
    )
    man_rows = pd.read_csv(os.path.join(dl_dir, "VN_DARU_Article_Manifest_Public.csv"), low_memory=False)
    man_tail = man_rows[man_rows["week"].astype(str) >= str(vtab["week"].iloc[max(0, len(vtab) - 13)])].to_dict("records")
    scope_check = scope_sensitivity(
        repo_root,
        man_tail,
        [
            {"week": str(r["week"]), "score": float(r["active_daru"]), "n_daru": int(r["n_daru_stories"]), "denom": float(r["active_denom"])}
            for _, r in vtab.iloc[-13:].iterrows()
        ],
        mu_u_cfg,
    )
    watch_doc = load_legal_watch(repo_root)
    press_queue = scan_press_for_instruments(man_tail, str(watch_doc["press_triaged_through"])) if watch_doc else []
    with open(os.path.join(repo_root, QUEUE_REL), "w", encoding="utf-8", newline="\n") as f_q:
        json.dump({"triaged_through": watch_doc.get("press_triaged_through"), "pending_articles": press_queue}, f_q, indent=2, ensure_ascii=False)
        f_q.write("\n")
    if os.environ.get("GITHUB_ACTIONS") == "true":
        for q_item in press_queue:
            print(f"::warning title=Van ban moi can doi chieu::{q_item['pub_date']} {q_item['url']}")
        for q_url in scope_check["unreviewed_urls"]:
            print(f"::warning title=Bai nghi chi noi ve nuoc ngoai::{q_url}")
    label_prov = label_provenance(dl_dir)

    manifest_frozen_rows = _count_csv_data_rows(os.path.join(dl_dir, "VN_DARU_v23_Article_Manifest_Public.csv"))
    manifest_live_rows = _count_csv_data_rows(os.path.join(dl_dir, "VN_DARU_Article_Manifest_Public.csv"))

    cv_meta: dict[str, Any] = {
        "llm_training_pool_n": 400,
        "two_phase_human_validation_n": 150,
        "two_phase_strata": "60/60 LLM DARU=1; 50/109 LLM DARA=1 & DARU=0; 40/231 LLM DARA=0",
        "deduplicated_10outlet_candidates_C_sum": 12898,
        "predicted_10outlet_dara_D_sum": 2943,
        "sitemap_10domain_coverage_on_slug_gdelt_daru_pct": 80.7,
        "domain_matched_gdelt_weekly_n": 301,
        "domain_matched_gdelt_missing_weeks": [
            "2022-10-31",
            "2023-03-20",
            "2023-03-27",
            "2023-04-03",
            "2023-04-10",
            "2025-06-16",
            "2025-06-23",
        ],
        "domain_matched_gdelt_weekly_r": 0.702,
        "domain_matched_gdelt_monthly_r": 0.885,
        "statutory_ledger_monthly_r": 0.716,
    }
    hv_local_p = os.path.join(dl_dir, "tab_v23_human_validation.csv")
    if os.path.isfile(hv_local_p):
        hv_df = pd.read_csv(hv_local_p)
        col_st = "Benchmark_Status" if "Benchmark_Status" in hv_df.columns else "Validation_Status"
        cv_meta["validation_status"] = str(hv_df[col_st].iloc[0])
        r_u = hv_df[hv_df["Task_Code"] == "3_is_vn_strict_u"].iloc[0]
        if "Human_Human_Alpha_150" in hv_df.columns and pd.notna(r_u["Human_Human_Alpha_150"]):
            cv_meta["coauthor_alpha_150_daru"] = round(float(r_u["Human_Human_Alpha_150"]), 4)
        cv_meta["stream10_precision_daru"] = round(float(r_u["Stream10_Precision_Med"]), 3)
        cv_meta["stream10_se_daru"] = round(float(r_u["Stream10_Se_Recall_Med"]), 3)
        cv_meta["stream10_g_per_dara"] = round(float(r_u["Stream10_g_per_DARA_Med"]), 4)

    dl_files = sorted(
        fn for fn in os.listdir(dl_dir) if os.path.isfile(os.path.join(dl_dir, fn)) and fn != "VN_DARU_Metadata.json"
    )
    checksums: dict[str, str] = {}
    files_arr: list[dict[str, Any]] = []
    for fn in dl_files:
        fp = os.path.join(dl_dir, fn)
        sh = sha256_file(fp)
        bz = os.path.getsize(fp)
        checksums[fn] = sh
        files_arr.append({"file": fn, "bytes": bz, "sha256": sh})

    meta_out: dict[str, Any] = {
        "index_family": "VN-DARU",
        "canonical_title": "VN-DARU and VN-DARA: Weekly and Monthly Indices of Digital-Asset Regulatory Uncertainty and Regulatory Attention in Vietnam, 2021-2026 (Release v2.3.5)",
        "version": "2.3.5",
        "portal_version": portal_version,
        "authors": [
            {
                "name": "Huynh Tan Toi",
                "name_vi": "Huỳnh Tấn Tới",
                "affiliation": "Agribank, Ho Chi Minh City, Vietnam",
                "email": "Huynhtantoi.law@gmail.com",
                "orcid": "0009-0008-2542-6645",
            },
            {
                "name": "Tran Thi My Huong",
                "name_vi": "Trần Thị Mỹ Hướng",
                "affiliation": "Faculty of Economic Law, Banking University of Ho Chi Minh City, Vietnam",
                "email": "Huongttm@hub.edu.vn",
                "orcid": "0009-0000-8579-680X",
                "corresponding": True,
            },
        ],
        "license": "CC-BY-4.0 (primary index, manifest & statutory ledgers; third-party VAS financial summaries excluded from CC-BY relicensing)",
        "doi": "10.5281/zenodo.24855725",
        "concept_doi": "10.5281/zenodo.24855724",
        "portal_url": portal_url,
        "repo_url": "https://github.com/VHM43564H/VN-DARU-2",
        "period_start_monday": str(wk["week"].iloc[0]),
        "period_end_monday": period_end_monday,
        "period_end_sunday": period_end_sunday,
        "period_13w_start_monday": str(wk["week"].iloc[max(0, len(wk) - 13)]),
        "period_human_vi": (
            f"{len(wk)} tuần, từ 4/1/2021 đến {fmt_date_natural_vi(period_end_sunday)}"
            + (f" (gồm 308 tuần trong bản nghiên cứu cố định v2.3.5 và {len(wk) - 308} tuần bổ sung)" if len(wk) > 308 else "")
        ),
        "period_human_en": (
            f"{len(wk)} ISO weeks, first week starting 2021-01-04, final week {period_end_monday} to {period_end_sunday}"
            + (f" (308 fixed v2.3.5 + {len(wk) - 308} provisional extension)" if len(wk) > 308 else "")
        ),
        "n_weeks": int(len(wk)),
        "n_frozen_weeks": 308,
        "n_frozen_nonprov_weeks": int((wk.iloc[:308]["is_provisional"] == 0).sum()),
        "n_right_edge_provisional_weeks": int((wk.iloc[:308]["is_provisional"] == 1).sum()),
        "n_appended_realtime_weeks": max(0, int(len(wk)) - 308),
        "n_provisional_weeks": int((vtab["is_provisional"] == 1).sum()),
        "manifest_frozen_rows": manifest_frozen_rows,
        "manifest_live_rows": manifest_live_rows,
        "closing_monday_cycle": (dt.date.fromisoformat(period_end_sunday) + dt.timedelta(days=1)).isoformat(),
        "ongoing_week_monday": (dt.date.fromisoformat(period_end_sunday) + dt.timedelta(days=1)).isoformat(),
        "ongoing_week_sunday": (dt.date.fromisoformat(period_end_sunday) + dt.timedelta(days=7)).isoformat(),
        "next_scheduled_monday": (dt.date.fromisoformat(period_end_sunday) + dt.timedelta(days=8)).isoformat(),
        "legal_ledger_vn_reviewed_date": legal_rev_date,
        "legal_ledger_vn_verified": bool(legal_rev["verified"]),
        "legal_watch": legal_watch,
        "legal_press_queue_n": len(press_queue),
        "scope_check_13w": scope_check,
        "label_provenance_150": label_prov,
        "legal_ledger_asean_reviewed_date": "2026-12-11",
        "frozen_v235_release": {
            "version": "2.3.5",
            "n_weeks": 308,
            "temporal_coverage": "2021-01-04/2026-11-29",
            "zenodo_record_url": "https://zenodo.org/records/24855725",
            "doi_url": "https://doi.org/10.5281/zenodo.24855725",
            "frozen_weekly_csv": f"{portal_url}downloads/VN_DARU_v23_Weekly_308wks.csv",
            "frozen_monthly_csv": f"{portal_url}downloads/VN_DARU_v23_Monthly_2021_2026.csv",
            "frozen_ledger_csv": f"{portal_url}downloads/VN_DARU_v23_Statutory_Ledger_19_Frozen.csv",
        },
        "rolling_live_series": {
            "n_weeks": int(len(wk)),
            "n_provisional_weeks": int((vtab["is_provisional"] == 1).sum()),
            "live_weekly_csv": f"{portal_url}downloads/VN_DARU_Weekly_Index.csv",
        },
        "n_zero_daru_weeks": int((vtab["active_daru"] == 0.0).sum()),
        "baseline_308wk_10outlet_sitemap_items": 3573983,
        "baseline_308wk_bq_vn_articles": 13772017,
        "selected_panel_note": "Selected panel of 10 national Vietnamese outlets (BaoChinhPhu, NhanDan, CafeF, VnEconomy, TinNhanhCK, TuoiTre, ThanhNien, DanTri, VietNamNet, VTV)",
        "validation_summary": cv_meta,
        "sha256_checksums": checksums,
        "files": files_arr,
    }
    with open(os.path.join(dl_dir, "VN_DARU_Metadata.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(meta_out, f, indent=2, ensure_ascii=False)
        f.write("\n")

    wk_dt = pd.to_datetime(wk["week"])
    wk_q = wk.copy()
    wk_q["active_daru"] = vtab["active_daru"].values
    wk_q["yq"] = wk_dt.dt.year.astype(str) + "Q" + wk_dt.dt.quarter.astype(str)
    lic_col = "SUB_licensing_Exo"
    q_grp = (
        wk_q.groupby("yq", as_index=False)
        .agg(
            n_weeks=("week", "count"),
            bbd=("active_daru", "mean"),
            dara=("VN_DARA", "mean"),
            sub_lic=(lic_col, "mean"),
            sub_aml=("SUB_aml_fatf", "mean"),
            sub_tax=("SUB_tax_accounting", "mean"),
            sub_prop=("SUB_property_payment", "mean"),
        )
        .round(2)
    )
    gdelt_clean = [None if pd.isna(x) else round(float(x), 2) for x in wk["GDELT_Excl10_DARU"]]

    def _clean_num_list(s: pd.Series, ndig: int = 2) -> list:
        return [None if pd.isna(v) else round(float(v), ndig) for v in s]

    act_ci_lo, act_ci_hi = [], []
    for (_, r_w), (_, vr_w) in zip(wk.iterrows(), vtab.iterrows()):
        if not vr_w["is_realtime_onesided"] and pd.notna(r_w.get("VN_DARU_ci95_lo", np.nan)) and pd.notna(r_w.get("VN_DARU_ci95_hi", np.nan)):
            act_ci_lo.append(round(float(r_w["VN_DARU_ci95_lo"]), 2))
            act_ci_hi.append(round(float(r_w["VN_DARU_ci95_hi"]), 2))
        else:
            lo_q, hi_q = jeffreys_bounds_scaled(int(vr_w["n_daru_stories"]), float(vr_w["active_denom"]), mu_u_cfg)
            act_ci_lo.append(lo_q)
            act_ci_hi.append(hi_q)

    def _read_dl_records(fn_csv: str, keep_cols: list[str] | None = None) -> list[dict]:
        p_c = os.path.join(dl_dir, fn_csv)
        if not os.path.isfile(p_c):
            return []
        df_c = pd.read_csv(p_c)
        if keep_cols:
            df_c = df_c[[c for c in keep_cols if c in df_c.columns]]
        df_c = df_c.where(pd.notna(df_c), "")
        return df_c.to_dict(orient="records")

    asean_wk_p = os.path.join(dl_dir, "asean_daru_weekly_backlog_308w.csv")
    asean_weekly_obj: dict[str, list] = {}
    if os.path.isfile(asean_wk_p):
        df_aw = pd.read_csv(asean_wk_p)
        df_aw_m = pd.DataFrame({"week": wk["week"]}).merge(df_aw, on="week", how="left")
        for col_aw in ["open_q_VN", "open_q_SG", "open_q_TH", "open_q_PH", "open_q_ID", "open_q_MY", "ASEAN6_Backlog_Index"]:
            if col_aw in df_aw_m.columns:
                asean_weekly_obj[col_aw] = _clean_num_list(df_aw_m[col_aw], 2)

    firms_85_records = _read_dl_records(
        "tab_b3_v22_firm_consortium_dossiers_85.csv",
        [
            "ticker",
            "sector_group",
            "exchange",
            "name_en",
            "public_date_2024q3",
            "eq_2024q3_bn",
            "charter_2024q3_bn",
            "assets_2024q3_bn",
            "trailing_profit_2024q3_bn",
            "Expected_Exposure",
            "Charter_10T_Direct",
            "raw_dae_pre2025_strict",
            "verified_pilot_consortium_note",
            "financial_data_source",
        ],
    )
    firms_85_en_map = {
        r["ticker"]: r.get("verified_pilot_consortium_note", "")
        for r in _read_dl_records("tab_b3_v22_firm_consortium_dossiers_85_EN.csv", ["ticker", "verified_pilot_consortium_note"])
    }
    for fr in firms_85_records:
        fr["verified_pilot_consortium_note_en"] = firms_85_en_map.get(fr["ticker"], "")

    ledger_19_raw = _read_dl_records(
        "tab_licensing_open_questions_ledger.csv",
        [
            "question_id",
            "sub_question",
            "pillar",
            "affected_actor",
            "open_date",
            "open_source",
            "resolved_date",
            "resolved_doc_clause",
            "effective_date",
            "scope_note",
            "adjudicated_status",
        ],
    )
    ledger_19_records = enrich_ledger_records_vi(ledger_19_raw, editorial_doc)
    if legal_watch:
        enrich_rows_with_watch_vi(ledger_19_records, legal_watch["instruments"], legal_watch["checked_on_vi"])

    asean_cap_7_records = _read_dl_records("tab_asean_eu_capital_and_custody_comparison.csv")
    cap_vi_map = editorial_doc.get("asean_capital_7_vi", {})
    for ac_row in asean_cap_7_records:
        j_code = str(ac_row.get("jurisdiction_code", "")).strip()
        j_vi = cap_vi_map.get(j_code, {})
        for k_vi, v_vi in j_vi.items():
            ac_row[k_vi] = v_vi

    asean_led_36_records = _read_dl_records("tab_asean_daru_harmonized_ledger_36.csv")
    asean_enf_records = _read_dl_records("tab_asean_verified_enforcement_events.csv")
    enf_vi_map = editorial_doc.get("asean_enforcement_vi", {})
    for ef_row in asean_enf_records:
        ev_id = str(ef_row.get("event_id", "")).strip()
        ev_vi = enf_vi_map.get(ev_id, {})
        for k_vi, v_vi in ev_vi.items():
            ef_row[k_vi] = v_vi

    cap_thresh_records = _read_dl_records("tab_b3_v23_crossborder_capacity_thresholds.csv")

    p10_panel_p = os.path.join(dl_dir, "VN_DARU_10Papers_Panel.csv")
    outlets_10_cube: dict[str, dict[str, list[int]]] = {}
    if os.path.isfile(p10_panel_p):
        df_p10 = pd.read_csv(p10_panel_p)
        df_p10_m = pd.DataFrame({"week": wk["week"]}).merge(df_p10, on="week", how="left")
        for p_code in ["BaoChinhPhu", "NhanDan", "CafeF", "VnEconomy", "TinNhanhCK", "TuoiTre", "ThanhNien", "DanTri", "VietNamNet", "VTV"]:
            outlets_10_cube[p_code] = {
                "tot": [int(x) if pd.notna(x) else 0 for x in df_p10_m.get(f"tot_raw_{p_code}", pd.Series([0] * len(wk)))],
                "dara": [int(x) if pd.notna(x) else 0 for x in df_p10_m.get(f"dara_{p_code}", pd.Series([0] * len(wk)))],
                "daru": [int(x) if pd.notna(x) else 0 for x in df_p10_m.get(f"daru_{p_code}", pd.Series([0] * len(wk)))],
            }

    s13 = compute_13w_summary(wk, mu_u_cfg, n_frozen=308)
    pk_idx = int(vtab["active_daru"].idxmax())
    pk_week = str(vtab.loc[pk_idx, "week"])
    pk_val = round(float(vtab.loc[pk_idx, "active_daru"]), 2)
    pk_n_daru = int(vtab.loc[pk_idx, "n_daru_stories"])
    pk_ci_lo = act_ci_lo[pk_idx]
    pk_ci_hi = act_ci_hi[pk_idx]

    events_list = [
        {"week": "2024-08-19", "code": "Tọa đàm 8/24", "code_en": "Aug-24 Symp.", "short_vi": "Tọa đàm Cổng TTĐT Chính phủ ngày 21/8/2024", "short_en": "Gov. Portal Symposium 2024-08-21", "vi": "Ngày tổ chức 21/8/2024: Tọa đàm Cổng TTĐT Chính phủ về thuế tài sản số và Dự thảo Luật Công nghiệp công nghệ số", "en": "Event date 2024-08-21: Gov. Portal symposium on digital-asset taxation & Draft DTI Law"},
        {"week": "2024-11-18", "code": "QH 11/24", "code_en": "Nov-24 NA", "short_vi": "Kỳ họp thứ 8 Quốc hội khóa XV (18–25/11/2024)", "short_en": "8th NA Session debate (2024-11-18..25)", "vi": "Ngày thảo luận 18–25/11/2024: Kỳ họp thứ 8 Quốc hội khóa XV thảo luận Dự thảo Luật Công nghiệp công nghệ số", "en": "Session dates 2024-11-18 to 11-25: 8th NA Session plenary debate on Draft DTI Law"},
        {"week": "2025-03-03", "code": "CT 05", "code_en": "Dir. 05", "short_vi": "Chỉ thị 05/CT-TTg ký ngày 1/3/2025", "short_en": "Directive 05/CT-TTg signed 2025-03-01", "vi": "Ngày ban hành 1/3/2025: Chỉ thị 05/CT-TTg giao Bộ Tài chính và Ngân hàng Nhà nước trình khung pháp lý tài sản số", "en": "Signing date 2025-03-01 (ISO week 2025-03-03): PM Directive 05/CT-TTg"},
        {"week": "2025-06-09", "code": "Luật 71", "code_en": "Law 71", "short_vi": "Luật 71/2025/QH15 thông qua ngày 14/6/2025", "short_en": "Law 71/2025/QH15 passed 2025-06-14", "vi": "Ngày thông qua 14/6/2025 (hiệu lực 1/1/2026): Luật Công nghiệp công nghệ số số 71/2025/QH15", "en": "Passage date 2025-06-14 (effective 2026-01-01): Law No. 71/2025/QH15"},
        {"week": "2025-09-08", "code": "NQ 05", "code_en": "Res. 05", "short_vi": "Nghị quyết 05/2025/NQ-CP ký ngày 9/9/2025", "short_en": "Resolution 05/2025/NQ-CP signed 2025-09-09", "vi": "Ngày ban hành và hiệu lực 9/9/2025: Nghị quyết 05/2025/NQ-CP thí điểm thị trường tài sản mã hóa", "en": "Signing & effective date 2025-09-09: Resolution 05/2025/NQ-CP"},
        {"week": "2026-03-02", "code": "TT 15", "code_en": "Circ. 15", "short_vi": "Thông tư 15/2026/TT-BTC ký ngày 4/3/2026", "short_en": "Circular 15/2026/TT-BTC signed 2026-03-04", "vi": "Ngày ban hành 4/3/2026: Thông tư 15/2026/TT-BTC hướng dẫn kế toán và tách riêng tài sản lưu ký", "en": "Signing date 2026-03-04: Circular 15/2026/TT-BTC on custody accounting"},
        {"week": "2026-03-23", "code": "TT 32", "code_en": "Circ. 32", "short_vi": "Thông tư 32/2026/TT-BTC ký ngày 27/3/2026", "short_en": "Circular 32/2026/TT-BTC signed 2026-03-27", "vi": "Ngày ban hành 27/3/2026: Thông tư 32/2026/TT-BTC hướng dẫn thuế đối với giao dịch tài sản mã hóa", "en": "Signing date 2026-03-27: Circular 32/2026/TT-BTC on crypto tax rules"},
        {"week": "2026-07-13", "code": "NĐ 284", "code_en": "Dec. 284", "short_vi": "Nghị định 284/2026/NĐ-CP ký ngày 16/7/2026", "short_en": "Decree 284/2026/ND-CP signed 2026-07-16", "vi": "Ngày ban hành 16/7/2026 (hiệu lực 1/9/2026): Nghị định 284/2026/NĐ-CP quy định xử phạt vi phạm hành chính", "en": "Signing date 2026-07-16 (effective 2026-09-01): Decree 284/2026/ND-CP"},
    ]
    matched_pk_ev = next((ev for ev in events_list if ev["week"] == pk_week), None)
    pk_event_vi = matched_pk_ev["short_vi"] if matched_pk_ev else ""
    pk_event_en = matched_pk_ev["short_en"] if matched_pk_ev else ""

    def _derive_monday_cycle(rng_str: str) -> str:
        parts = str(rng_str or "").split("to")
        if len(parts) == 2:
            try:
                sun_d = dt.date.fromisoformat(parts[1].strip())
                return (sun_d + dt.timedelta(days=1)).isoformat()
            except ValueError:
                pass
        return ""

    run_log_path = os.path.join(data_dir, "monday_run_log.json")
    existing_runs: list[dict[str, Any]] = []
    if os.path.isfile(run_log_path):
        try:
            existing_runs = json.load(open(run_log_path, "r", encoding="utf-8"))
        except Exception:
            existing_runs = []
    for er in existing_runs:
        if not er.get("monday_cycle"):
            er["monday_cycle"] = _derive_monday_cycle(er.get("latest_week_range", ""))

    wk_sha = checksums.get("VN_DARU_Weekly_Index.csv", "")
    latest_rng = f"{meta_out['period_end_monday']} to {meta_out['period_end_sunday']}"
    if not (args.preserve_timestamps and existing_runs and existing_runs[0].get("weekly_csv_sha256") == wk_sha):
        today_iso = dt.datetime.now(dt.timezone(dt.timedelta(hours=7))).strftime("%Y-%m-%d")
        new_entry = {
            "run_date": today_iso,
            "monday_cycle": _derive_monday_cycle(latest_rng),
            "dataset_version": "2.3.5",
            "n_frozen_weeks": 308,
            "n_provisional_weeks": int(meta_out["n_provisional_weeks"]),
            "n_appended_weeks": int(meta_out["n_appended_realtime_weeks"]),
            "latest_week_range": latest_rng,
            "weekly_csv_sha256": wk_sha,
        }
        if not existing_runs:
            existing_runs = [new_entry]
        elif existing_runs[0].get("weekly_csv_sha256") != wk_sha:
            existing_runs.insert(0, new_entry)
            existing_runs = existing_runs[:24]
    with open(run_log_path, "w", encoding="utf-8", newline="\n") as f_rl:
        json.dump(existing_runs, f_rl, indent=2, ensure_ascii=False)
        f_rl.write("\n")

    monthly_csv_p = os.path.join(dl_dir, "VN_DARU_v23_Monthly_2021_2026.csv")
    monthly_records = []
    if os.path.isfile(monthly_csv_p):
        df_m_base = pd.read_csv(monthly_csv_p)
        for _, rm in df_m_base.iterrows():
            ym_s = str(rm["ym"])
            monthly_records.append(
                {
                    "ym": ym_s,
                    "daru": round(float(rm["VN_DARU"]), 2),
                    "dara": round(float(rm["VN_DARA"]), 2),
                    "n_daru": int(round(float(rm["daru_stories"]))),
                    "n_dara": int(round(float(rm["dara_stories"]))),
                    "is_provisional": 1 if ym_s >= "2026-11" else 0,
                }
            )
    if len(wk) > 308:
        wk_ext = wk_q.iloc[308:].copy()
        wk_ext["ym"] = (pd.to_datetime(wk_ext["week"]) + pd.Timedelta(days=3)).dt.strftime("%Y-%m")
        known_yms = {r["ym"] for r in monthly_records}
        for ym_e, g_e in wk_ext.groupby("ym", sort=True):
            if ym_e not in known_yms:
                monthly_records.append(
                    {
                        "ym": str(ym_e),
                        "daru": round(float(g_e["active_daru"].mean()), 2),
                        "dara": round(float(g_e["VN_DARA"].mean()), 2) if g_e["VN_DARA"].notna().any() else 0.0,
                        "n_daru": int(g_e["n_daru_stories"].fillna(0).sum()),
                        "n_dara": int(g_e["n_dara_stories"].fillna(0).sum()),
                        "is_provisional": 1,
                    }
                )

    bars_13w = []
    for _, vr13 in vtab.iloc[-13:].iterrows():
        wm = str(vr13["week"])
        ws = (dt.date.fromisoformat(wm) + dt.timedelta(days=6)).isoformat()
        bars_13w.append(
            {
                "week_start": wm,
                "week_end": ws,
                "n_daru": int(vr13["n_daru_stories"]),
                "n_dara": int(vr13["n_dara_stories"]),
                "vn_daru": round(float(vr13["active_daru"]), 2),
                "vn_dara": round(float(vr13["vn_dara"]), 2),
                "is_provisional": int(vr13["is_provisional"]),
            }
        )

    bundle_path = os.path.join(data_dir, "vndaru_portal_data.json")
    prev_gen_utc = None
    if args.preserve_timestamps and os.path.isfile(bundle_path):
        try:
            prev_gen_utc = json.load(open(bundle_path, "r", encoding="utf-8")).get("meta", {}).get("generated_utc")
        except Exception:
            prev_gen_utc = None

    rep_script = os.path.join(repo_root, "scripts", "generate_weekly_report.py")
    if os.path.isfile(rep_script):
        rep_cmd = [sys.executable, rep_script]
        if args.preserve_timestamps:
            rep_cmd.append("--preserve-timestamp")
        subprocess.check_call(rep_cmd)

    notes_cat = load_notes_catalog(repo_root)
    authors_reg = load_authors_registry(repo_root)

    portal_bundle: dict[str, Any] = {
        "meta": {
            **meta_out,
            "generated_utc": prev_gen_utc or dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "latest_13w_mean": s13["ma13_daru"],
            "latest_13w_pooled": s13["pooled13_daru"],
            "latest_13w_n_daru": s13["n_daru_13w"],
            "latest_13w_n_dara": s13["n_dara_13w"],
            "latest_13w_ci_lo": s13["ci13_lo"],
            "latest_13w_ci_hi": s13["ci13_hi"],
            "latest_13w_provisional_weeks": s13["n_provisional_13w"],
            "latest_bbd": round(float(vtab["active_daru"].iloc[-1]), 2),
            "latest_dara": round(float(vtab["vn_dara"].iloc[-1]), 2),
            "latest_n_daru": int(vtab["n_daru_stories"].iloc[-1]),
            "latest_n_dara": int(vtab["n_dara_stories"].iloc[-1]),
            "latest_ci_lo": act_ci_lo[-1],
            "latest_ci_hi": act_ci_hi[-1],
            "latest_bbd_4w_ma": round(float(vtab["active_daru"].iloc[-4:].sum() / 4.0), 2),
            "peak_week": pk_week,
            "peak_bbd": pk_val,
            "peak_n_daru": pk_n_daru,
            "peak_ci_lo": pk_ci_lo,
            "peak_ci_hi": pk_ci_hi,
            "peak_event_vi": pk_event_vi,
            "peak_event_en": pk_event_en,
            "open_questions_now": led_info["open_questions"],
            "resolved_questions_now": led_info["resolved_questions"],
            "other_questions_now": led_info["other_questions"],
            "total_questions_now": led_info["total_questions"],
            "open_question_ids_now": led_info["open_question_ids"],
            "post_law71_mean": round(float(wk[wk["week"] >= "2025-06-09"]["VN_DARU"].dropna().mean()), 2),
            "pre_law71_mean": round(float(wk[wk["week"] < "2025-06-09"]["VN_DARU"].dropna().mean()), 2),
            "mu_rate_daru_per10k": float(mu_u_cfg),
            "mu_rate_dara_per10k": float(mu_a_cfg),
            "analytics_enabled": bool((site_cfg.get("analytics") or {}).get("enabled", False)),
        },
        "editorial_vi": editorial_doc,
        "authors_profiles": authors_reg,
        "approved_notes": notes_cat["approved_notes"],
        "bars_13w": bars_13w,
        "weekly": {
            "week": wk["week"].tolist(),
            "bbd": _clean_num_list(wk["VN_DARU"], 2),
            "active_daru": [round(float(x), 2) for x in vtab["active_daru"]],
            "me_experimental": _clean_num_list(wk["VN_DARU_ME_experimental"], 2) if "VN_DARU_ME_experimental" in wk.columns else [],
            "ci_lo": act_ci_lo,
            "ci_hi": act_ci_hi,
            "realtime_onesided": _clean_num_list(wk["VN_DARU_Realtime_OneSided"], 2),
            "dara": [round(float(x), 2) for x in vtab["vn_dara"]],
            "nonfin7": _clean_num_list(wk["VN_DARU_NonFin7"], 2),
            "gdelt_excl10": gdelt_clean,
            "daai": _clean_num_list(wk["VN_DAAI"], 2),
            "sub_lic": _clean_num_list(wk[lic_col], 2),
            "sub_aml": wk["SUB_aml_fatf"].round(2).tolist(),
            "sub_tax": wk["SUB_tax_accounting"].round(2).tolist(),
            "sub_prop": wk["SUB_property_payment"].round(2).tolist(),
            "open_q": wk["open_questions_total"].astype(int).tolist(),
            "is_provisional": vtab["is_provisional"].astype(int).tolist(),
            "n_daru": vtab["n_daru_stories"].astype(int).tolist(),
            "n_dara": vtab["n_dara_stories"].astype(int).tolist(),
            "n_fgn": [int(round(float(x if pd.notna(x) else 0.0))) for x in wk.get("n_foreign_stories", pd.Series([0] * len(wk)))],
            "denom": [round(float(x), 2) for x in vtab["active_denom"]],
            "asean_backlog": asean_weekly_obj,
        },
        "quarterly": q_grp.to_dict(orient="records"),
        "monthly": monthly_records,
        "events": events_list,
        "spillovers": _load_portal_spillovers(repo_root),
        "firms_85": firms_85_records,
        "ledger_19": ledger_19_records,
        "asean_capital_7": asean_cap_7_records,
        "asean_ledger_36": asean_led_36_records,
        "asean_enforcement": asean_enf_records,
        "capacity_thresholds": cap_thresh_records,
        "outlets_10_cube": outlets_10_cube,
        "revision_log": existing_runs,
        "asean_daru": [
            {"iso": "VN", "name_vi": "Việt Nam (VN-DARU v2.3.5)", "name_en": "Vietnam (VN-DARU v2.3.5)", "regime": "Luật 71/2025/QH15, Nghị quyết 05/2025/NQ-CP, Thông tư 15, 32, 41/2026/TT-BTC và Nghị định 284/2026/NĐ-CP", "regime_en": "Law 71/2025, Res. 05/2025, Circ. 15/32/41 & Dec. 284/2026", "status": f"Chỉ số tin tức {len(wk)} tuần và bảng theo dõi {led_info['total_questions']} câu hỏi pháp lý", "status_en": f"{len(wk)}-week news index + {led_info['total_questions']}-question legal tracker"},
            {"iso": "SG", "name_vi": "Singapore", "name_en": "Singapore", "regime": "Đạo luật Dịch vụ Thanh toán 2019 (PSA 2019, vốn 250.000 SGD), chế độ ủy thác lưu ký và án lệ [2023] SGHC 199", "regime_en": "PSA 2019 (SGD 250k MPI), statutory custody trust & [2023] SGHC 199", "status": "Bảng so sánh quy định (kiểm tra ngày 5/12/2026)", "status_en": "Pilot statutory comparison (checked 2026-12-05)"},
            {"iso": "TH", "name_vi": "Thái Lan", "name_en": "Thailand", "regime": "Sắc lệnh khẩn cấp về kinh doanh tài sản số B.E. 2561 (vốn sàn 100 triệu THB) và các thông báo của SEC Thái Lan", "regime_en": "Emergency Decree B.E. 2561 (THB 100M DAX) & SEC Notifications", "status": "Bảng so sánh quy định (kiểm tra ngày 5/12/2026)", "status_en": "Pilot statutory comparison (checked 2026-12-05)"},
            {"iso": "PH", "name_vi": "Philippines", "name_en": "Philippines", "regime": "Thông tư BSP 1108 (vốn 50 triệu PHP) và Bản ghi nhớ M-2025-031 gia hạn tạm dừng cấp phép mới", "regime_en": "BSP Circ. 1108 (PHP 50M), Memo M-2025-031 licensing moratorium", "status": "Bảng so sánh quy định (kiểm tra ngày 5/12/2026)", "status_en": "Pilot statutory comparison (checked 2026-12-05)"},
            {"iso": "ID", "name_vi": "Indonesia", "name_en": "Indonesia", "regime": "Luật 4/2023 UU P2SK (chuyển giám sát sang OJK, vốn 100 tỷ IDR) và Quy định Bộ Tài chính PMK 50/2025 (thuế PPh 22 mức 0,21%, miễn thuế GTGT chuyển nhượng)", "regime_en": "Law 4/2023 UU P2SK (OJK transition, IDR 100B, CFX) & PMK 50/2025 (0.21% PPh 22, crypto transfer VAT-exempt)", "status": "Bảng so sánh quy định (đính chính PMK 50/2025 ngày 11/12/2026)", "status_en": "Pilot statutory comparison (dated erratum on PMK 50/2025: 2026-12-11)"},
            {"iso": "MY", "name_vi": "Malaysia", "name_en": "Malaysia", "regime": "Đạo luật Thị trường vốn và Dịch vụ 2007 (CMSA 2007) và Hướng dẫn thị trường được công nhận của SC Malaysia (Chương 15 DAX)", "regime_en": "CMSA 2007 & SC Guidelines on Recognized Markets (Ch. 15 DAX)", "status": "Bảng so sánh quy định (kiểm tra ngày 5/12/2026)", "status_en": "Pilot statutory comparison (checked 2026-12-05)"},
            {"iso": "EU", "name_vi": "Liên minh châu Âu — quy định về thị trường tài sản mã hóa (MiCA)", "name_en": "European Union (MiCA)", "regime": "Quy định (EU) 2023/1114 về thị trường tài sản mã hóa (Điều 67, 70, 75 và Phụ lục IV)", "regime_en": "Reg. (EU) 2023/1114 (Arts. 67, 70, 75 & Annex IV)", "status": "Khung tham chiếu pháp lý (kiểm tra ngày 5/12/2026)", "status_en": "Reference statutory benchmark (checked 2026-12-05)"},
        ],
        "changelog": [
            {
                "version": "v2.5.1-web",
                "date": "2026-12-20",
                "title_vi": "Đính chính câu hỏi Q14b, bổ sung văn bản mới và thêm cổng chặn bài về nước ngoài",
                "title_en": "Correction to Q14b, newly tracked instruments and a foreign-article guard",
                "details_vi": "Giữ nguyên bản cố định v2.3.5 (308 tuần). (1) Câu Q14b từng ghi tội danh riêng về tài sản mã hóa còn bỏ ngỏ, trong khi Bộ luật Hình sự số 36/2026/QH16 đã được thông qua ngày 20/11/2026 và có Điều 190 về nội dung này. Câu hỏi chuyển sang trạng thái chờ hai tác giả xác nhận. (2) Bổ sung căn cứ mới cho Q10a, Q10b và Q11. (3) Từ tuần 14–20/12/2026, bài chỉ nói về quy định nước ngoài không được tính vào VN-DARA và VN-DARU; trang chủ công bố thêm mức trung bình khi bỏ các bài xếp nhầm đã kiểm tra. (4) Nói rõ mức trùng giữa nhãn cuối và gợi ý của AI trên mẫu 150 bài. (5) Thêm tệp CSV rút gọn có một cột điểm duy nhất, khớp với số trên trang chủ.",
                "details_en": "Frozen v2.3.5 release (308 weeks) untouched. (1) Q14b wrongly stated that a dedicated crypto-asset offence was still missing although Penal Code No. 36/2026/QH16 (Art. 190) passed on 2026-11-20; the item now awaits co-author confirmation. (2) New legal bases for Q10a, Q10b and Q11. (3) From week 2026-12-14, articles covering only foreign rules are excluded from VN-DARA and VN-DARU, and the homepage reports the mean without confirmed misclassified articles. (4) Disclosed the overlap between final labels and the AI pre-fill on the N = 150 sample. (5) Added a reader CSV with one score column that matches the homepage.",
            },
            {
                "version": "v2.5.0-web",
                "date": "2026-12-20",
                "title_vi": "Biên tập toàn bộ giao diện tiếng Việt, tách bản tin tự động khỏi Ghi chú thứ Hai có chữ ký tác giả và chuẩn hóa đường dẫn từng tuần",
                "title_en": "Full Vietnamese editorial overhaul, separated automated bulletin from signed Monday Notes, fixed dynamic open-question IDs & 13-week estimators, and added static period permalinks",
                "details_vi": "Cập nhật đồng bộ giao diện tiếng Việt, mã nguồn sinh bản tin tuần tự động và các trang chuyên mục (giữ nguyên toàn vẹn bản nghiên cứu cố định VN-DARU v2.3.5 · 308 tuần trên Zenodo DOI 10.5281/zenodo.24855725): (1) Trình bày rõ hai đại lượng 13 tuần gồm điểm trung bình mỗi tuần (41,01) và điểm gộp cả kỳ (40,36; khoảng hậu nghiệm 95% từ 19,97 đến 73,66), cập nhật đủ 19 câu hỏi pháp lý tiếng Việt (Q03, Q07, Q10b, Q11, Q12, Q14b, Q14c cần làm rõ ở đợt rà soát ngày 29/11/2026) và gắn thông báo đính chính ngày 20/12/2026 cho các bản lưu trữ cũ; (2) Bổ sung kiểm tra dữ liệu độc lập qua thư mục tạm trước khi cập nhật; (3) Tách bản tin tự động khỏi Ghi chú thứ Hai của tác giả, cập nhật hồ sơ Huỳnh Tấn Tới, trang bản tin theo tuần (/ban-tin/YYYY-MM-DD/), sitemap.xml và feed.xml.",
                "details_en": "Portal & release pipeline upgrade (preserving 100% byte-for-byte immutability of the frozen VN-DARU v2.3.5 308-week dataset on Zenodo DOI 10.5281/zenodo.24855725): (1) Separated the 13-week weekly-score mean (41.01) from the 13-week pooled rate index (40.36; 95% Jeffreys posterior interval [19.97, 73.66]), added full Vietnamese 19-question catalog, and issued a dated bidirectional erratum (2026-12-20) on historical archived Markdown reports; (2) Added fail-closed staged crawl validation and independent frozen-v2.3.5 checksum gate; (3) Separated automated bulletins from author-signed Monday Notes and refreshed all static pages, OG cards, sitemap.xml, and feed.xml.",
            },
            {
                "version": "v2.4.3-portal",
                "date": "2026-12-19",
                "title_vi": "Cải thiện trích xuất nội dung bài viết cho kỳ cập nhật sáng thứ Hai và gắn mã phiên bản chống lưu đệm",
                "title_en": "Monday full-body HTML extraction fix, subresource cache-busting, and explicit ISO-week Monday cutoff banner",
                "details_vi": "Cập nhật luồng thu thập tuần mới (giữ nguyên bộ dữ liệu cố định VN-DARU v2.3.5 · 308 tuần trên Zenodo DOI 10.5281/zenodo.24855725): nâng cấp bộ chọn vùng thân bài HTML trong weekly_incremental_update.py, tính lại 2 tuần bổ sung sau phát hành (#309 và #310) và gắn tham số phiên bản theo mã SHA-256 cho tệp dữ liệu trên web.",
                "details_en": "Portal & provisional post-release pipeline update (zero modification to frozen VN-DARU v2.3.5 308-week dataset): upgraded HTML body-container selection in weekly_incremental_update.py, added SHA-based ?v= cache-busting, and displayed explicit Monday schedule cycle status.",
            },
            {
                "version": "v2.4.2-portal",
                "date": "2026-12-11",
                "title_vi": "Đính chính dòng thuế Indonesia (PMK 50/2025) trên bảng so sánh khu vực và tách hai lựa chọn tải dữ liệu",
                "title_en": "Dated erratum to pilot Comparative ASEAN Legal Table (Indonesia PMK 50/2025 tax rule) & portal updates",
                "details_vi": "Đính chính có ngày tại dòng Indonesia theo Quy định Bộ Tài chính Indonesia PMK 50/2025 (hiệu lực 1/8/2025: thuế PPh 22 mức 0,21% trên nền tảng trong nước, chuyển nhượng tài sản mã hóa được miễn thuế GTGT) và tách rõ nút tải bản nghiên cứu cố định v2.3.5 với tệp CSV cập nhật.",
                "details_en": "Dated erratum updating Indonesia row to MoF Regulation PMK 50/2025 (effective 2025-08-01: 0.21% final PPh Art. 22 on domestic platforms, crypto-asset transfers VAT-exempt) and splitting fixed v2.3.5 vs. rolling CSV downloads.",
            },
            {
                "version": "v2.4.1-portal",
                "date": "2026-12-05",
                "title_vi": "Đưa mức trung bình 13 tuần lên màn hình đầu và bổ sung Concept DOI",
                "title_en": "Portal methodological & factual corrections (v2.4.1)",
                "details_vi": "Hiển thị điểm trung bình 13 tuần ở đầu trang, đối chiếu mức cao nhất 950,48 vào đúng tuần 3–9/3/2025 (Chỉ thị 05/CT-TTg), cập nhật thông tin đăng ký doanh nghiệp LPEX/SCEX đến ngày 29/11/2026 và bổ sung Concept DOI 10.5281/zenodo.24855724.",
                "details_en": "Switched primary KPI to 13-week average, matched historical peak 950.48 to week 2025-03-03 (Directive 05/CT-TTg), clarified LPEX/SCEX corporate registry records through 2026-11-29, and added Concept DOI 10.5281/zenodo.24855724.",
            },
            {
                "version": "v2.3.5-dataset",
                "date": "2026-12-04",
                "title_vi": "Công bố bản nghiên cứu cố định VN-DARU v2.3.5 trên Zenodo",
                "title_en": "Fixed research dataset release VN-DARU v2.3.5 on Zenodo",
                "details_vi": "Công bố 308 tuần (4/1/2021 – 29/11/2026; DOI 10.5281/zenodo.24855725) với chuỗi tỷ lệ bài quan sát làm chuỗi chính (mức trung bình gốc = 100), hoàn tất rà soát mẫu 150 bài của hai tác giả và bảng 19 câu hỏi pháp lý qua 16 văn bản.",
                "details_en": "Archived 308 ISO weeks (2021-01-04 to 2026-11-29; DOI 10.5281/zenodo.24855725) with observed article rates as primary series (Mean = 100.00), co-author-reviewed N = 150 validation sample, and 19-question legal tracker across 16 instruments.",
            },
        ],
    }

    js_bundle_path = os.path.join(data_dir, "vndaru_portal_data.js")
    raw_json = json.dumps(portal_bundle, separators=(",", ":"), ensure_ascii=False)
    with open(bundle_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(raw_json + "\n")
    with open(js_bundle_path, "w", encoding="utf-8", newline="\n") as f:
        f.write("window.VNDARU_DATA = " + raw_json + ";\n")

    og_script = os.path.join(repo_root, "scripts", "generate_og_preview.py")
    if os.path.isfile(og_script):
        subprocess.check_call([sys.executable, og_script])

    # Synchronize static HTML values in docs/index.html so zero-JS view matches editorial spec
    idx_html_p = os.path.join(repo_root, "docs", "index.html")
    if os.path.isfile(idx_html_p):
        html_txt = open(idx_html_p, "r", encoding="utf-8").read()
        pm = portal_bundle["meta"]
        for hid, fn_k in [
            ("hashWeekly", "VN_DARU_Weekly_Index.csv"),
            ("hashPanel", "VN_DARU_10Papers_Panel.csv"),
            ("hashManifest", "VN_DARU_Article_Manifest_Public.csv"),
            ("hashLedger19", "tab_licensing_open_questions_ledger.csv"),
            ("hashLedgerFrozen", "VN_DARU_v23_Statutory_Ledger_19_Frozen.csv"),
            ("hashFirms", "tab_b3_v22_firm_consortium_dossiers_85.csv"),
            ("hashAsean", "tab_asean_eu_capital_and_custody_comparison.csv"),
        ]:
            if fn_k in checksums:
                full_h = checksums[fn_k]
                html_txt = _re.sub(
                    rf'(<div class="hash-tag" id="{hid}">)(.*?)(</div>)',
                    rf"\g<1>SHA-256: {full_h}\g<3>",
                    html_txt,
                )

        gsc_token = str(site_cfg.get("google_site_verification") or "").strip()
        gsc_block = (
            f'<!-- GSC_SLOT_START --><meta name="google-site-verification" content="{_html_lib.escape(gsc_token, quote=True)}" /><!-- GSC_SLOT_END -->'
            if gsc_token
            else "<!-- GSC_SLOT_START --><!-- Google Search Console URL-prefix slot: configure google_site_verification in models/site_config.json --><!-- GSC_SLOT_END -->"
        )
        html_txt = _re.sub(r"<!-- GSC_SLOT_START -->.*?<!-- GSC_SLOT_END -->", gsc_block, html_txt, flags=_re.S)

        end_sun_dt = dt.date.fromisoformat(pm["period_end_sunday"])
        w13_mon_dt = dt.date.fromisoformat(pm["period_13w_start_monday"])
        close_mon_dt = end_sun_dt + dt.timedelta(days=1)

        n_w_tot = int(pm["n_weeks"])
        n_w_app = int(pm["n_appended_realtime_weeks"])
        n_tot_prov = int(pm["n_provisional_weeks"])
        n_13w_prov = int(pm.get("latest_13w_provisional_weeks", n_tot_prov))
        tot_q = int(pm["total_questions_now"])
        open_q = int(pm["open_questions_now"])
        res_q = int(pm["resolved_questions_now"])
        rev_vi_s = fmt_date_natural_vi(pm["legal_ledger_vn_reviewed_date"]) if pm["legal_ledger_vn_verified"] else "chưa xác minh"
        other_q = int(pm["other_questions_now"])
        lw = pm.get("legal_watch") or {}
        if lw:
            rev_vi_s = f"{rev_vi_s}, cập nhật ngày {lw['checked_on_vi']}"
        queue_vi = (
            f" Có {pm['legal_press_queue_n']} bài báo mới nhắc tới văn bản vừa ban hành, đang chờ đối chiếu."
            if pm["legal_press_queue_n"]
            else ""
        )

        end_sun_vi = fmt_date_natural_vi(pm["period_end_sunday"])
        close_mon_vi = fmt_date_natural_vi(close_mon_dt.isoformat())
        wk_win_vi = fmt_week_natural_vi(pm["period_end_monday"], pm["period_end_sunday"], include_year=True)
        w13_from_to_vi = fmt_span_from_to_vi(w13_mon_dt.isoformat(), pm["period_end_sunday"], include_from_word=True)

        rep_json_p = os.path.join(data_dir, "vndaru_weekly_report.json")
        rep_obj = json.load(open(rep_json_p, "r", encoding="utf-8")) if os.path.isfile(rep_json_p) else {}
        rep_vi = (rep_obj.get("narrative", {}) or {}).get("vi", {}) or {}
        rep_hl_s = rep_vi.get("headline", "")

        kpi1_val_s = fmt_num_vi(pm["latest_13w_mean"])
        _, baseline_explain_vi = compare_score_to_baseline_100_vi(pm["latest_13w_mean"])
        hero_span_line_vi = w13_from_to_vi[:1].upper() + w13_from_to_vi[1:] if w13_from_to_vi else ""
        if n_13w_prov > 0:
            hero_caveat_vi = "Số liệu tạm tính có thể thay đổi. Mô hình có thể bỏ sót hoặc xếp nhầm bài. Điểm số phản ánh cách báo chí đưa tin, không cho biết xác suất gặp rủi ro pháp lý."
        else:
            hero_caveat_vi = "Mô hình có thể bỏ sót hoặc xếp nhầm bài. Điểm số phản ánh cách báo chí đưa tin, không cho biết xác suất gặp rủi ro pháp lý."

        kpi1_sub_s = (
            f"Điểm gộp 13 tuần: {fmt_num_vi(pm['latest_13w_pooled'])} điểm "
            f"(khoảng hậu nghiệm 95% của điểm gộp: từ {fmt_num_vi(pm['latest_13w_ci_lo'])} đến {fmt_num_vi(pm['latest_13w_ci_hi'])} điểm · "
            f"{pm['latest_13w_n_daru']} bài nêu điểm chưa rõ trong {pm['latest_13w_n_dara']} bài về chính sách)"
        )
        pk_end_iso = (dt.date.fromisoformat(pm["peak_week"]) + dt.timedelta(days=6)).isoformat()
        pk_ev_clause = f" ({pm['peak_event_vi']})" if pm["peak_event_vi"] else ""
        kpi_pk_val_s = fmt_num_vi(pm["peak_bbd"])
        kpi_pk_sub_s = (
            f"Tuần {fmt_week_natural_vi(pm['peak_week'], pk_end_iso)}{pk_ev_clause} · "
            f"{pm['peak_n_daru']} bài nêu điểm chưa rõ · Khoảng hậu nghiệm 95%: {fmt_num_vi(pm['peak_ci_lo'])} – {fmt_num_vi(pm['peak_ci_hi'])}"
        )
        kpi_open_sub_s = (
            f"Lần rà soát ngày {rev_vi_s}: {open_q} câu cần làm rõ, "
            + (f"{other_q} câu vừa có quy định mới đang chờ xác nhận, " if other_q else "")
            + f"{res_q} câu đã có quy định "
            "(lịch rà soát văn bản tách riêng với tuần báo chí)"
        )

        if open_q > 0:
            aside_p1_vi = (
                f"Ở lần rà soát văn bản ngày <strong>{_html_lib.escape(rev_vi_s)}</strong> "
                f"(tách riêng với tuần báo chí {_html_lib.escape(wk_win_vi)}), có {res_q} câu hỏi đã có quy định và "
                f"<strong>{open_q}</strong> câu hỏi còn cần làm rõ "
                f"(<code>{_html_lib.escape(', '.join(pm['open_question_ids_now']))}</code>)."
                + _html_lib.escape((f" {lw['line_vi']}" if lw.get("line_vi") else "") + queue_vi)
            )
        else:
            aside_p1_vi = (
                f"Ở lần rà soát văn bản ngày <strong>{_html_lib.escape(rev_vi_s)}</strong> "
                f"(tách riêng với tuần báo chí {_html_lib.escape(wk_win_vi)}), cả {tot_q} câu hỏi trong phạm vi theo dõi đều đã có quy định."
            )

        def _set_by_id(src_html: str, elem_id: str, val_html: str) -> str:
            pat = rf'(<([a-zA-Z0-9]+)\b[^>]*\bid="{_re.escape(elem_id)}"[^>]*>)(.*?)(</\2>)'
            return _re.sub(pat, lambda m: f"{m.group(1)}{val_html}{m.group(4)}", src_html, flags=_re.S)

        def _set_hidden_by_id(src_html: str, elem_id: str, is_hidden: bool) -> str:
            def _repl(m: _re.Match[str]) -> str:
                tag_open = _re.sub(r"\s+\bhidden\b(?:=\"[^\"]*\")?", "", m.group(1))
                if is_hidden:
                    tag_open = tag_open[:-1] + " hidden>"
                return tag_open

            return _re.sub(rf'(<[a-zA-Z0-9]+\b[^>]*\bid="{_re.escape(elem_id)}"[^>]*>)', _repl, src_html, count=1)

        html_txt = _set_by_id(html_txt, "heroBigScore", kpi1_val_s)
        html_txt = _set_by_id(html_txt, "kpi13wMean", kpi1_val_s)
        html_txt = _set_by_id(html_txt, "hero13wSpan", _html_lib.escape(hero_span_line_vi))
        html_txt = _set_by_id(html_txt, "heroBaselineExplain", _html_lib.escape(baseline_explain_vi))
        html_txt = _set_by_id(html_txt, "heroInlineCaveat", _html_lib.escape(hero_caveat_vi))
        html_txt = _set_by_id(html_txt, "kpi13wSub", _html_lib.escape(kpi1_sub_s))
        scope_line_vi = (pm.get("scope_check_13w") or {}).get("line_vi", "")
        html_txt = _set_by_id(html_txt, "heroScopeNote", _html_lib.escape(scope_line_vi))
        html_txt = _set_hidden_by_id(html_txt, "heroScopeNote", not scope_line_vi)
        lp = pm["label_provenance_150"]
        html_txt = _set_by_id(
            html_txt,
            "labelProvenanceNote",
            f"Sau khi phân xử, nhãn cuối cùng trùng với gợi ý ban đầu của AI ở {fmt_int_vi(lp['n_cells_equal_ai'])}/{fmt_int_vi(lp['n_cells'])} ô nhãn. "
            "Vì vậy hai tỷ lệ trên cũng phụ thuộc vào chất lượng gợi ý của AI.",
        )

        # 13-week change explanation static synchronization (zero-JS parity)
        chg_ok = bool(rep_vi.get("change_available") and rep_vi.get("change_math"))
        html_txt = _set_hidden_by_id(html_txt, "heroDelta13w", not chg_ok)
        html_txt = _set_hidden_by_id(html_txt, "heroReasonWrap", not chg_ok)
        html_txt = _set_hidden_by_id(html_txt, "changeDetails", not chg_ok)
        if chg_ok:
            cm_vi = rep_vi["change_math"]
            r_out_v, r_in_v = cm_vi["rows"][0], cm_vi["rows"][1]
            html_txt = _set_by_id(html_txt, "heroDelta13w", _html_lib.escape(rep_vi.get("change_line", "")))
            html_txt = _set_by_id(html_txt, "heroReason13w", _html_lib.escape(rep_vi.get("change_short_reason", "")))
            html_txt = _set_by_id(html_txt, "btnHeroWhyChange", _html_lib.escape(rep_vi.get("change_cta_label", "Xem cách tính")))
            html_txt = _set_by_id(html_txt, "changeDetailsTitle", _html_lib.escape(rep_vi.get("change_title", "")))
            html_txt = _set_by_id(html_txt, "changeDetailsToggleLbl", _html_lib.escape(cm_vi.get("toggle_label", "Xem cách tính")))
            html_txt = _set_by_id(html_txt, "changeDetailsReason", _html_lib.escape(rep_vi.get("change_reason", "")))
            html_txt = _set_by_id(html_txt, "changeDetailsMeaningHead", _html_lib.escape(rep_vi.get("change_meaning_heading", "Điều này có ý nghĩa gì?")))
            html_txt = _set_by_id(html_txt, "changeDetailsMeaning", _html_lib.escape(rep_vi.get("change_meaning", "")))
            html_txt = _set_by_id(html_txt, "changeMathIntro", _html_lib.escape(cm_vi.get("intro", "")))
            html_txt = _set_by_id(html_txt, "changeOutRole", _html_lib.escape(r_out_v["role"]))
            html_txt = _set_by_id(html_txt, "changeOutWeek", _html_lib.escape(r_out_v["week_label"]))
            html_txt = _set_by_id(html_txt, "changeOutScore", _html_lib.escape(r_out_v["score_fmt"]))
            html_txt = _set_by_id(html_txt, "changeOutDaru", str(r_out_v["daru"]))
            html_txt = _set_by_id(html_txt, "changeInRole", _html_lib.escape(r_in_v["role"]))
            html_txt = _set_by_id(html_txt, "changeInWeek", _html_lib.escape(r_in_v["week_label"]))
            html_txt = _set_by_id(html_txt, "changeInScore", _html_lib.escape(r_in_v["score_fmt"]))
            html_txt = _set_by_id(html_txt, "changeInDaru", str(r_in_v["daru"]))
            html_txt = _set_by_id(html_txt, "changeMathFormula", _html_lib.escape(cm_vi.get("formula", "")))
            extra_math_note = " ".join(x for x in (cm_vi.get("rounding_note", ""), cm_vi.get("revision_note", "")) if x).strip()
            html_txt = _set_hidden_by_id(html_txt, "changeMathNote", not bool(extra_math_note))
            html_txt = _set_by_id(html_txt, "changeMathNote", _html_lib.escape(extra_math_note))
        else:
            html_txt = _set_by_id(html_txt, "heroDelta13w", "")
            html_txt = _set_by_id(html_txt, "heroReason13w", "")

        # Previous-week followup & next-week question static synchronization
        fu_vi = rep_vi.get("followup")
        html_txt = _set_hidden_by_id(html_txt, "lastQuestionAnswer", not bool(fu_vi))
        if fu_vi:
            html_txt = _set_by_id(html_txt, "lastQEyebrow", _html_lib.escape(fu_vi.get("eyebrow", "Từ số liệu tuần")))
            html_txt = _set_by_id(html_txt, "lastQHeading", _html_lib.escape(fu_vi.get("heading", "Nhìn lại câu hỏi kỳ trước")))
            html_txt = _set_by_id(html_txt, "lastQBody", _html_lib.escape(fu_vi.get("answer_text", "")))
            html_txt = _set_by_id(html_txt, "lastQLink", _html_lib.escape(fu_vi.get("link_label", "Xem câu hỏi tuần trước")))
            html_txt = _re.sub(
                r'(<a\b[^>]*\bid="lastQLink"[^>]*\bhref=")([^"]*)(")',
                rf"\g<1>{_html_lib.escape(fu_vi.get('previous_rel_href', 'ban-tin/'), quote=True)}\g<3>",
                html_txt,
            )
        else:
            html_txt = _set_by_id(html_txt, "lastQBody", "")

        nq_vi = rep_vi.get("next_question")
        html_txt = _set_hidden_by_id(html_txt, "nextWeekQuestion", not bool(nq_vi))
        if nq_vi:
            html_txt = _set_by_id(html_txt, "nextQEyebrow", _html_lib.escape(nq_vi.get("eyebrow", "Từ số liệu tuần")))
            html_txt = _set_by_id(html_txt, "nextQHeading", _html_lib.escape(nq_vi.get("heading", "Điều đáng xem vào thứ Hai tới")))
            has_q_body = bool(nq_vi.get("question_text"))
            html_txt = _set_hidden_by_id(html_txt, "nextQBody", not has_q_body)
            html_txt = _set_by_id(html_txt, "nextQBody", _html_lib.escape(nq_vi.get("question_text", "")))
            html_txt = _set_by_id(html_txt, "nextQSchedule", _html_lib.escape(nq_vi.get("schedule_line", "")))
            html_txt = _set_by_id(html_txt, "nextQTryZeroToggle", _html_lib.escape(nq_vi.get("try_zero_toggle", "Thử tính nếu tuần tới vẫn 0 điểm")))
            html_txt = _set_by_id(html_txt, "nextQTryZeroBody", _html_lib.escape(nq_vi.get("try_zero_body", "")))

        # Dynamic cross-check CTA & static article cross-check table for no-JS readers
        if rep_vi.get("articles_cta_label"):
            html_txt = _set_by_id(html_txt, "btnRepArticlesCta", _html_lib.escape(rep_vi["articles_cta_label"]))
        if rep_vi.get("legal_cta_label"):
            html_txt = _set_by_id(html_txt, "btnRepOpenExampleQ", _html_lib.escape(rep_vi["legal_cta_label"]))

        static_sig_cap = max(16, int((rep_obj.get("metrics") or {}).get("n_dara_stories", 0)))
        wk_sigs_static = (rep_obj.get("week_signals") or [])[:static_sig_cap]
        tot_wk_reg_static = int((rep_obj.get("week_signals_meta") or {}).get("total_week_reg_candidates", len(wk_sigs_static)))
        if wk_sigs_static and "<!-- REP_SIGNALS_START -->" in html_txt and "<!-- REP_SIGNALS_END -->" in html_txt:
            shown_dara_st = sum(1 for s in wk_sigs_static if int(s.get("is_vn_reg", 0)) == 1)
            has_non_dara_st = any(int(s.get("is_vn_reg", 0)) != 1 for s in wk_sigs_static)
            sig_head_st = (
                f"Một số bài để đối chiếu (tuần {wk_win_vi} · hiển thị {len(wk_sigs_static)}/{tot_wk_reg_static})"
                if len(wk_sigs_static) < tot_wk_reg_static
                else f"Bài báo để đối chiếu (tuần {wk_win_vi})"
            )
            extra_st_note = (
                f" — {shown_dara_st} bài đầu thuộc nhóm chính sách (VN-DARA), {len(wk_sigs_static) - shown_dara_st} dòng còn lại nằm ngoài nhóm chính sách trong nước"
                if (has_non_dara_st and shown_dara_st > 0)
                else ""
            )
            rows_st_html = "".join(
                f'<tr><td style="white-space:nowrap;"><strong>{_html_lib.escape(s["outlet_vi"])}</strong> · {_html_lib.escape(fmt_date_natural_vi(s["pub_date"]))}</td>'
                f'<td class="num"><span class="{"badge-pass" if int(s.get("is_vn_reg", 0)) == 1 else "badge-neutral"}">{_html_lib.escape(s.get("in_dara_vi", "Có" if int(s.get("is_vn_reg", 0)) == 1 else "Không"))}</span></td>'
                f'<td class="num"><span class="{"badge-orange" if int(s.get("is_daru", 0)) == 1 else "badge-neutral"}">{_html_lib.escape(s.get("in_daru_vi", "Có" if int(s.get("is_daru", 0)) == 1 else "Không"))}</span></td>'
                f'<td>{_html_lib.escape(s.get("index_status_vi", s.get("category_vi", "")))}<br/><span style="font-size:11.8px;color:var(--ink-muted);">{_html_lib.escape(s.get("topic_hint_vi", s.get("headline_vi", "")))} · <a href="{_html_lib.escape(s["url"], quote=True)}" target="_blank" rel="noopener">Mở bài báo ↗</a></span></td></tr>'
                for s in wk_sigs_static
            )
            static_sigs_block = (
                f'<div class="rep-sig-head"><span>{_html_lib.escape(sig_head_st)}</span>'
                f'<span style="font-weight:500;color:var(--ink-muted);">Hai cột chỉ số phản ánh đúng nhãn của mô hình; gợi ý chủ đề lấy từ đường dẫn{_html_lib.escape(extra_st_note)}</span></div>'
                f'<div class="table-scroll" style="margin-top:8px;"><table class="data-table"><thead><tr><th>Báo và ngày</th><th class="num">Nhóm chính sách (VN-DARA)</th><th class="num">Nhóm nêu điểm chưa rõ (VN-DARU)</th><th>Kết quả phân loại và đường dẫn</th></tr></thead><tbody>{rows_st_html}</tbody></table></div>'
            )
            html_txt = _re.sub(
                r"(<!-- REP_SIGNALS_START -->)(.*?)(<!-- REP_SIGNALS_END -->)",
                lambda m: f"{m.group(1)}{static_sigs_block}{m.group(3)}",
                html_txt,
                count=1,
                flags=_re.S,
            )

        # Follow feed URL & Monday Notes two-mode static HTML synchronization
        feed_full_u = f"{portal_url}feed.xml"
        html_txt = _set_by_id(html_txt, "weeklyFeedUrlText", _html_lib.escape(feed_full_u))
        html_txt = _re.sub(
            r'(<input\b[^>]*\bid="feedCopyFallbackInput"[^>]*\bvalue=")([^"]*)(")',
            rf"\g<1>{_html_lib.escape(feed_full_u, quote=True)}\g<3>",
            html_txt,
        )

        def _replace_marker_slot(src_html: str, start_mk: str, end_mk: str, inner_html: str) -> str:
            if start_mk not in src_html or end_mk not in src_html:
                raise RuntimeError(f"docs/index.html is missing {start_mk} / {end_mk} markers")
            return _re.sub(
                rf"({_re.escape(start_mk)})(.*?)({_re.escape(end_mk)})",
                lambda m: f"{m.group(1)}{inner_html}{m.group(3)}",
                src_html,
                count=1,
                flags=_re.S,
            )

        app_notes_all = notes_cat["approved_notes"]
        cur_note_vi = next(
            (n for n in app_notes_all if n["week_start"] == pm["period_end_monday"] and n["language"] == "vi"),
            None,
        )
        older_note_vi = next(
            (
                n
                for n in app_notes_all
                if n["week_start"] < pm["period_end_monday"] and n["language"] == "vi" and n["author"]["id"] == "huynh-tan-toi"
            ),
            None,
        )
        if cur_note_vi is not None:
            html_txt = _re.sub(
                r'(<article\b[^>]*\bclass=")([^"]*)("[^>]*\bid="monday-notes")',
                r"\g<1>editorial-split panel\g<3>",
                html_txt,
                count=1,
            )
            html_txt = _set_hidden_by_id(html_txt, "mondayNoteCol", False)
            html_txt = _set_hidden_by_id(html_txt, "mondayNoteTeaser", False)
            pub_vi_lbl = fmt_date_natural_vi(cur_note_vi["published_on"])
            wk_note_lbl = fmt_week_natural_vi(cur_note_vi["week_start"], cur_note_vi["week_end"])
            note_href = f"ban-tin/{_html_lib.escape(cur_note_vi['week_start'], quote=True)}/#ghi-chu-thu-hai"
            teaser_html = (
                f'<div class="editorial-eyebrow">Ghi chú thứ Hai · {_html_lib.escape(cur_note_vi["author"]["name_vi"])} · Ngày {_html_lib.escape(pub_vi_lbl)}</div>'
                f'<h3>{_html_lib.escape(cur_note_vi["title"])}</h3>'
                f'<p>{_html_lib.escape(cur_note_vi["excerpt"])}</p>'
                f'<a href="{note_href}" class="btn btn-outline btn-sm">Đọc ghi chú →</a>'
            )
            html_txt = _replace_marker_slot(html_txt, "<!-- MONDAY_NOTE_TEASER_START -->", "<!-- MONDAY_NOTE_TEASER_END -->", teaser_html)
            full_note_static = (
                f'<h2 class="editorial-h2">{_html_lib.escape(cur_note_vi["title"])}</h2>'
                f'<div class="editorial-note-body">{cur_note_vi["body_html"]}</div>'
                f'<div class="monday-byline"><span class="monday-avatar">{_html_lib.escape(cur_note_vi["author"].get("initials", "TT"))}</span>'
                f'<div><a href="{_html_lib.escape(cur_note_vi["author"]["profile_path"], quote=True)}" class="author-link">{_html_lib.escape(cur_note_vi["author"]["name_vi"])}</a>'
                f' · Ngày {_html_lib.escape(pub_vi_lbl)} (tuần {_html_lib.escape(wk_note_lbl)})</div></div>'
            )
            html_txt = _re.sub(
                r'(<div\b[^>]*\bid="mondayNoteContainer")([^>]*>)',
                lambda m: m.group(1) + _re.sub(r'\s+data-signed-note="true"', "", m.group(2)[:-1]) + ' data-signed-note="true">',
                html_txt,
                count=1,
            )
            html_txt = _replace_marker_slot(html_txt, "<!-- MONDAY_NOTE_BODY_START -->", "<!-- MONDAY_NOTE_BODY_END -->", full_note_static)
            html_txt = _set_hidden_by_id(html_txt, "latestOlderNoteWrap", True)
            html_txt = _set_by_id(html_txt, "latestOlderNoteWrap", "")
        else:
            html_txt = _re.sub(
                r'(<article\b[^>]*\bclass=")([^"]*)("[^>]*\bid="monday-notes")',
                r"\g<1>editorial-split panel single-col\g<3>",
                html_txt,
                count=1,
            )
            html_txt = _set_hidden_by_id(html_txt, "mondayNoteCol", True)
            html_txt = _set_hidden_by_id(html_txt, "mondayNoteTeaser", True)
            html_txt = _replace_marker_slot(html_txt, "<!-- MONDAY_NOTE_TEASER_START -->", "<!-- MONDAY_NOTE_TEASER_END -->", "")
            html_txt = _re.sub(
                r'(<div\b[^>]*\bid="mondayNoteContainer"[^>]*?)\s+data-signed-note="true"([^>]*>)',
                r"\1\2",
                html_txt,
                count=1,
            )
            html_txt = _replace_marker_slot(html_txt, "<!-- MONDAY_NOTE_BODY_START -->", "<!-- MONDAY_NOTE_BODY_END -->", "")
            if older_note_vi is not None:
                old_pub_vi = fmt_date_natural_vi(older_note_vi["published_on"])
                old_wk_vi = fmt_week_natural_vi(older_note_vi["week_start"], older_note_vi["week_end"])
                older_lnk_html = (
                    f'<a href="ban-tin/{_html_lib.escape(older_note_vi["week_start"], quote=True)}/#ghi-chu-thu-hai" class="author-link">'
                    f'<strong>Đọc ghi chú gần nhất của Huỳnh Tấn Tới</strong></a> '
                    f'(ngày {_html_lib.escape(old_pub_vi)}, tuần {_html_lib.escape(old_wk_vi)}).'
                )
                html_txt = _set_hidden_by_id(html_txt, "latestOlderNoteWrap", False)
                html_txt = _set_by_id(html_txt, "latestOlderNoteWrap", older_lnk_html)
            else:
                html_txt = _set_hidden_by_id(html_txt, "latestOlderNoteWrap", True)
                html_txt = _set_by_id(html_txt, "latestOlderNoteWrap", "")
        html_txt = _set_by_id(html_txt, "kpiPeak", kpi_pk_val_s)
        html_txt = _set_by_id(html_txt, "kpiPeakSub", _html_lib.escape(kpi_pk_sub_s))
        html_txt = _set_by_id(html_txt, "kpiOpenQ", f"{open_q} / {tot_q}")
        html_txt = _set_by_id(html_txt, "kpiOpenQSub", _html_lib.escape(kpi_open_sub_s))
        html_txt = _set_by_id(html_txt, "heroLegalRevDate", _html_lib.escape(rev_vi_s))
        html_txt = _set_by_id(html_txt, "vsepLegalDate", _html_lib.escape(rev_vi_s))
        html_txt = _set_by_id(html_txt, "vsepPortalVer", _html_lib.escape(portal_version))
        html_txt = _set_by_id(html_txt, "footerPortalVer", _html_lib.escape(portal_version))
        html_txt = _set_by_id(html_txt, "asideOpenBody", aside_p1_vi)
        html_txt = _set_by_id(html_txt, "sharePeriodUrlText", _html_lib.escape(f"{portal_url}ban-tin/{pm['period_end_monday']}/"))
        html_txt = _re.sub(
            r'(<a\b[^>]*\bid="(?:btnHeroPeriodLink|btnRepPermalink)"[^>]*\bhref=")([^"]*)(")',
            rf"\g<1>ban-tin/{pm['period_end_monday']}/\g<3>",
            html_txt,
        )
        if rep_hl_s:
            html_txt = _set_by_id(html_txt, "repHeadline", _html_lib.escape(rep_hl_s))
        rep_eyebrow_s = rep_vi.get("eyebrow_line") or rep_vi.get("date_status_line")
        if rep_eyebrow_s:
            html_txt = _set_by_id(html_txt, "repDateStatus", _html_lib.escape(rep_eyebrow_s))
        html_txt = _set_by_id(html_txt, "repCycleInfo", _html_lib.escape(f"Kỳ công bố: {close_mon_vi}"))
        if rep_vi.get("week_story_para"):
            html_txt = _set_by_id(html_txt, "repWeekStoryStatic", _html_lib.escape(rep_vi["week_story_para"]))
        if rep_vi.get("four_week_para"):
            html_txt = _set_by_id(html_txt, "repFourWeekStatic", _html_lib.escape(rep_vi["four_week_para"]))
        if rep_vi.get("legal_why_heading"):
            html_txt = _set_by_id(html_txt, "repLegalWhyHeadingStatic", _html_lib.escape(rep_vi["legal_why_heading"]))
        if rep_vi.get("legal_why_para"):
            html_txt = _set_by_id(html_txt, "repLegalWhyParaStatic", _html_lib.escape(rep_vi["legal_why_para"]))
        html_txt = _set_by_id(html_txt, "repLegalExampleStatic", _html_lib.escape(rep_vi.get("legal_example_para", "")))

        max_bar_n = max([b["n_daru"] for b in bars_13w] + [1])
        bars_static_html = "".join(
            (
                f'<div class="hbar" tabindex="0" role="listitem" '
                f'title="Tuần {fmt_week_natural_vi(b["week_start"], b["week_end"], include_year=True)} · VN-DARU {fmt_num_vi(b["vn_daru"])} điểm · {b["n_daru"]} bài nêu điểm chưa rõ trong {b["n_dara"]} bài về chính sách." '
                f'aria-label="Tuần {fmt_week_natural_vi(b["week_start"], b["week_end"], include_year=False)}: {b["n_daru"]} bài nêu điểm chưa rõ trong {b["n_dara"]} bài về chính sách">'
                f'<b>{b["n_daru"]}</b>'
                f'<i class="{"hbar-peak" if (b["n_daru"] == max_bar_n and b["n_daru"] > 0) else ""}" '
                f'style="height:{max(3, round(96 * b["n_daru"] / max_bar_n))}px"></i></div>'
            )
            for b in bars_13w
        )
        if "<!-- HERO_13W_BARS_START -->" not in html_txt or "<!-- HERO_13W_BARS_END -->" not in html_txt:
            raise RuntimeError("docs/index.html is missing <!-- HERO_13W_BARS_START --> / <!-- HERO_13W_BARS_END --> markers")
        html_txt = _re.sub(
            r"(<!-- HERO_13W_BARS_START -->)(.*?)(<!-- HERO_13W_BARS_END -->)",
            lambda m: f"{m.group(1)}{bars_static_html}{m.group(3)}",
            html_txt,
            count=1,
            flags=_re.S,
        )

        def _set_i18n_tag(src_html: str, key: str, val_html: str) -> str:
            pat = rf'(<([a-zA-Z0-9]+)\b[^>]*\bdata-i18n="{_re.escape(key)}"[^>]*>)(.*?)(</\2>)'
            return _re.sub(pat, lambda m: f"{m.group(1)}{val_html}{m.group(4)}", src_html, flags=_re.S)

        prov_note_vi = " · Có số liệu tạm tính" if n_tot_prov > 0 else ""
        hero_sched_vi = f"Tuần {wk_win_vi} · Kỳ {close_mon_vi}{prov_note_vi}"
        m_b4_vi = (
            "Nếu muốn kiểm tra lại kết quả nghiên cứu, hãy tải bản <strong>v2.3.5</strong> trên Zenodo. "
            "Bản này gồm <strong>308 tuần</strong> từ 4/1/2021 đến 29/11/2026 và được giữ nguyên như khi công bố "
            "(trong đó 4 tuần cuối còn tạm tính). "
            f"Nếu muốn xem các tuần sau đó, hãy tải tệp cập nhật (hiện có <strong>{n_w_tot} tuần</strong> đến ngày {end_sun_vi}, "
            f"gồm {n_w_app} tuần bổ sung và tổng cộng {n_tot_prov} tuần còn tạm tính)."
        )
        dl1_vi = (
            f"Gồm {n_w_tot} tuần từ 4/1/2021 đến {end_sun_vi} (308 tuần trong bản nghiên cứu v2.3.5 và {n_w_app} tuần bổ sung; "
            f"tổng cộng {n_tot_prov} tuần còn tạm tính): điểm VN-DARU, khoảng hậu nghiệm 95%, VN-DARA, 4 nhóm chủ đề, chuỗi GDELT và số câu hỏi pháp lý còn mở."
            if n_w_app > 0
            else "Gồm 308 tuần từ 4/1/2021 đến 29/11/2026 (4 tuần cuối còn tạm tính): điểm VN-DARU, khoảng hậu nghiệm 95%, VN-DARA, 4 nhóm chủ đề, chuỗi GDELT và số câu hỏi pháp lý còn mở."
        )
        dl2_vi = f"Số liệu theo tuần của 10 báo trong nước trong {n_w_tot} tuần, gồm số đường dẫn trong sơ đồ trang, tổng lượng tin đã điều chỉnh, số bài về chính sách và số bài nêu điểm chưa rõ."
        dl3_vi = (
            f"{fmt_int_vi(manifest_live_rows)} đường dẫn bài báo đưa vào phân loại (bản v2.3.5 có {fmt_int_vi(manifest_frozen_rows)} dòng), "
            "kèm kết quả và xác suất của mô hình. Tệp không lưu tiêu đề hay toàn văn bài báo; số dòng của tệp này không phải số bài được tính vào VN-DARU."
        )

        html_txt = _set_i18n_tag(html_txt, "site_sub", "Dự kiến cập nhật vào sáng thứ Hai")
        html_txt = _set_i18n_tag(html_txt, "hero_sched_strip", _html_lib.escape(hero_sched_vi))
        html_txt = _set_i18n_tag(html_txt, "btn_dl_v235", "Tải bản nghiên cứu v2.3.5 · 308 tuần")
        html_txt = _set_i18n_tag(html_txt, "btn_dl_live_csv", "Tải số liệu cập nhật (CSV)")
        html_txt = _set_i18n_tag(html_txt, "m_b4_p", m_b4_vi)
        html_txt = _set_i18n_tag(html_txt, "doi_cov_lbl", _html_lib.escape(pm["period_human_vi"]))
        html_txt = _set_i18n_tag(html_txt, "kpi1_lbl", "VN-DARU trung bình 13 tuần")
        html_txt = _set_i18n_tag(html_txt, "kpi2_lbl", "Mức cao nhất kể từ 2021")
        html_txt = _set_i18n_tag(html_txt, "kpi3_lbl", f"Câu hỏi pháp lý cần làm rõ (rà soát ngày {rev_vi_s})")
        html_txt = _set_i18n_tag(html_txt, "led_sec_title", "Các câu hỏi pháp lý đang theo dõi")
        html_txt = _set_i18n_tag(html_txt, "nav_ledger", "Câu hỏi pháp lý")
        html_txt = _set_i18n_tag(html_txt, "aside_open_heading", f"{open_q} trong {tot_q} câu hỏi còn cần làm rõ")
        html_txt = _set_i18n_tag(html_txt, "rng_all", f"Toàn bộ {n_w_tot} tuần")
        html_txt = _set_i18n_tag(html_txt, "ver_p_all", "Tất cả các tuần")
        html_txt = _set_i18n_tag(html_txt, "dl1_desc", _html_lib.escape(dl1_vi))
        html_txt = _set_i18n_tag(html_txt, "dl2_desc", _html_lib.escape(dl2_vi))
        html_txt = _set_i18n_tag(html_txt, "dl3_desc", _html_lib.escape(dl3_vi))
        html_txt = _set_i18n_tag(html_txt, "led_date_legal_badge", f"Lần rà soát gần nhất · {rev_vi_s}")
        html_txt = _set_i18n_tag(html_txt, "led_date_news_badge", f"Tuần báo chí mới nhất · {wk_win_vi}")
        html_txt = _set_i18n_tag(html_txt, "rep_outlets_toggle", "Xem số bài của từng báo")
        html_txt = _set_i18n_tag(html_txt, "lf_all", f"Tất cả ({tot_q})")
        html_txt = _set_i18n_tag(html_txt, "lf_open", f"Cần làm rõ ({open_q})")
        html_txt = _set_i18n_tag(html_txt, "lf_res", f"Đã có quy định ({res_q})")
        html_txt = _set_by_id(html_txt, "btnLfPending", f"Chờ xác nhận ({other_q})")
        html_txt = _set_hidden_by_id(html_txt, "btnLfPending", other_q == 0)
        html_txt = _set_i18n_tag(html_txt, "hero_13w_legend_start", fmt_date_natural_vi(w13_mon_dt.isoformat()))
        html_txt = _set_i18n_tag(html_txt, "hero_13w_legend_mid", f"13 tuần · {pm['latest_13w_n_daru']} bài nêu điểm chưa rõ")
        html_txt = _set_i18n_tag(html_txt, "hero_13w_legend_end", end_sun_vi)

        html_txt = _re.sub(
            r'(<canvas id="mainChart" role="img" aria-label=")([^"]*)(")',
            rf'\g<1>Biểu đồ chỉ số bất định pháp lý về tài sản số tại Việt Nam VN-DARU từ 4/1/2021 đến {end_sun_vi} ({n_w_tot} tuần), mức gốc bằng 100, cao nhất {kpi_pk_val_s} điểm vào tuần {fmt_date_natural_vi(pm["peak_week"])}. Bảng số liệu theo quý nằm ngay bên dưới.\g<3>',
            html_txt,
        )

        rep_sha_short = (
            hashlib.sha256(open(os.path.join(data_dir, "vndaru_weekly_report.js"), "rb").read()).hexdigest()[:8]
            if os.path.isfile(os.path.join(data_dir, "vndaru_weekly_report.js"))
            else "0"
        )
        app_sha_short = (
            hashlib.sha256(open(os.path.join(repo_root, "docs", "assets", "app.js"), "rb").read()).hexdigest()[:8]
            if os.path.isfile(os.path.join(repo_root, "docs", "assets", "app.js"))
            else "0"
        )
        css_sha_short = (
            hashlib.sha256(open(os.path.join(repo_root, "docs", "assets", "style.css"), "rb").read()).hexdigest()[:8]
            if os.path.isfile(os.path.join(repo_root, "docs", "assets", "style.css"))
            else "0"
        )
        cache_ver = f"{wk_sha[:8]}_{rep_sha_short}_{n_w_tot}"
        html_txt = _re.sub(r'href="assets/style\.css(?:\?v=[^"]*)?"', f'href="assets/style.css?v={css_sha_short}_{n_w_tot}"', html_txt)
        html_txt = _re.sub(r'src="data/vndaru_portal_data\.js(?:\?v=[^"]*)?"', f'src="data/vndaru_portal_data.js?v={cache_ver}"', html_txt)
        html_txt = _re.sub(r'src="data/vndaru_weekly_report\.js(?:\?v=[^"]*)?"', f'src="data/vndaru_weekly_report.js?v={cache_ver}"', html_txt)
        html_txt = _re.sub(r'src="assets/app\.js(?:\?v=[^"]*)?"', f'src="assets/app.js?v={app_sha_short}_{n_w_tot}"', html_txt)
        html_txt = _re.sub(r'assets/og-preview\.png(?:\?v=[^"]*)?', f"assets/og-preview.png?v={cache_ver}", html_txt)

        rev_rows_html = "\n".join(
            f"              <tr><td><strong>{r.get('monday_cycle') or _derive_monday_cycle(r.get('latest_week_range', '')) or r['run_date']}</strong></td>"
            f"<td>{r['run_date']}</td><td><strong>v{r['dataset_version']}</strong></td>"
            f"<td class=\"num\">{r['n_frozen_weeks']}</td><td class=\"num\">{r['n_provisional_weeks']}</td>"
            f"<td class=\"num\">{r.get('n_appended_weeks', 0)}</td><td>{r['latest_week_range']}</td>"
            f"<td><code>{r['weekly_csv_sha256']}</code></td></tr>"
            for r in existing_runs
        )
        html_txt = _re.sub(
            r'(<table class="data-table" id="revisionLogTable">.*?<tbody>)(.*?)(</tbody>)',
            rf"\g<1>\n{rev_rows_html}\n            \g<3>",
            html_txt,
            flags=_re.S,
        )

        cl_items_html = "\n".join(
            f"          <div class=\"cl-item\"><div class=\"cl-head\">{_html_lib.escape(c['version'])} — {_html_lib.escape(c['title_vi'])} "
            f"<span class=\"cl-date\">({_html_lib.escape(c['date'])})</span></div><div class=\"cl-body\">{_html_lib.escape(c['details_vi'])}</div></div>"
            for c in portal_bundle["changelog"]
        )
        html_txt = _re.sub(
            r'(<div id="portalChangelogList">)(.*?)(</div>\s*</details>)',
            rf"\g<1>\n{cl_items_html}\n        \g<3>",
            html_txt,
            flags=_re.S,
        )
        open(idx_html_p, "w", encoding="utf-8", newline="\n").write(html_txt)

    static_gen = os.path.join(repo_root, "scripts", "generate_static_pages.py")
    if os.path.isfile(static_gen):
        subprocess.check_call([sys.executable, static_gen])

    verify_downloads_integrity(dl_dir, repo_root=repo_root)
    print(f"[OK] Self-contained VN-DARU bundle ({portal_version} / dataset v2.3.5) built & verified: {bundle_path} ({len(dl_files)} checksummed files).")


if __name__ == "__main__":
    main()
