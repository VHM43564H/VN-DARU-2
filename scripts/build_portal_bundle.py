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

from notes_engine import load_authors_registry, load_notes_catalog
from vndaru_stats import (
    compute_13w_summary,
    extract_validated_weekly_table,
    fmt_date_vi,
    fmt_num_vi,
    fmt_week_range_vi,
    jeffreys_bounds_scaled,
    read_and_validate_ledger,
    resolve_approved_legal_review,
)


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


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

    # Verify first 308 rows of live Weekly Index and 10-Papers Panel preserve v2.3.5 baseline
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

    site_cfg_p = os.path.join(models_dir, "site_config.json")
    site_cfg = json.load(open(site_cfg_p, "r", encoding="utf-8")) if os.path.isfile(site_cfg_p) else {}
    portal_version = str(site_cfg.get("portal_version", "2.5.0-web"))
    site_origin = str(site_cfg.get("site_origin", "https://vhm43564h.github.io")).rstrip("/")
    base_path = "/" + str(site_cfg.get("base_path", "/VN-DARU-2/")).strip("/") + "/"
    portal_url = site_origin + base_path

    # Keep CITATION.cff mirrored inside docs/ and docs/downloads/ with LF line endings
    root_cff = os.path.join(repo_root, "CITATION.cff")
    if os.path.isfile(root_cff):
        cff_bytes = open(root_cff, "rb").read().replace(b"\r\n", b"\n")
        open(os.path.join(repo_root, "docs", "CITATION.cff"), "wb").write(cff_bytes)
        open(os.path.join(dl_dir, "CITATION.cff"), "wb").write(cff_bytes)

    # Sync active public statutory ledger CSV from the latest approved snapshot in review_registry.json
    wk = pd.read_csv(os.path.join(dl_dir, "VN_DARU_Weekly_Index.csv"))
    sc_cfg_p = os.path.join(models_dir, "v22_scaling_constants.json")
    mu_u_cfg = float(json.load(open(sc_cfg_p, "r", encoding="utf-8"))["mu_rate_daru_per10k"])
    vtab = extract_validated_weekly_table(wk, mu_per10k=mu_u_cfg, n_frozen=308)

    period_end_monday = str(vtab["week"].iloc[-1])
    period_end_sunday = (dt.date.fromisoformat(period_end_monday) + dt.timedelta(days=6)).isoformat()

    legal_rev = resolve_approved_legal_review(repo_root, as_of_date=period_end_sunday)
    live_ledger_p = Path(dl_dir) / "tab_licensing_open_questions_ledger.csv"
    if legal_rev["verified"] and legal_rev["csv_path"] and Path(legal_rev["csv_path"]).resolve() != live_ledger_p.resolve():
        snap_bytes = Path(legal_rev["csv_path"]).read_bytes().replace(b"\r\n", b"\n")
        if not live_ledger_p.is_file() or live_ledger_p.read_bytes() != snap_bytes:
            live_ledger_p.write_bytes(snap_bytes)
    led_info = read_and_validate_ledger(live_ledger_p)
    legal_rev_date = legal_rev["reviewed_date"] if legal_rev["verified"] else None

    # Read validation summary directly from local `docs/downloads/tab_v23_human_validation.csv` (works in clean clones!)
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
            f"{len(wk)} tuần ISO, tuần đầu 04/01/2021, tuần cuối {fmt_week_range_vi(period_end_monday, period_end_sunday)}"
            + (f" (308 tuần bản nghiên cứu cố định v2.3.5 + {len(wk) - 308} tuần cập nhật tạm tính)" if len(wk) > 308 else "")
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
        "closing_monday_cycle": (dt.date.fromisoformat(period_end_sunday) + dt.timedelta(days=1)).isoformat(),
        "ongoing_week_monday": (dt.date.fromisoformat(period_end_sunday) + dt.timedelta(days=1)).isoformat(),
        "ongoing_week_sunday": (dt.date.fromisoformat(period_end_sunday) + dt.timedelta(days=7)).isoformat(),
        "next_scheduled_monday": (dt.date.fromisoformat(period_end_sunday) + dt.timedelta(days=8)).isoformat(),
        "legal_ledger_vn_reviewed_date": legal_rev_date,
        "legal_ledger_vn_verified": bool(legal_rev["verified"]),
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

    ledger_19_records = _read_dl_records(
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
    asean_cap_7_records = _read_dl_records("tab_asean_eu_capital_and_custody_comparison.csv")
    asean_led_36_records = _read_dl_records("tab_asean_daru_harmonized_ledger_36.csv")
    asean_enf_records = _read_dl_records("tab_asean_verified_enforcement_events.csv")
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
        {"week": "2024-08-19", "code": "Tọa đàm 08/24", "code_en": "Aug-24 Symp.", "short_vi": "Tọa đàm Cổng TTĐT Chính phủ ngày 21/08/2024", "short_en": "Gov. Portal Symposium 2024-08-21", "vi": "Ngày tổ chức 21/08/2024: Tọa đàm Cổng TTĐT Chính phủ về thuế tài sản số & Dự thảo Luật CNCNS", "en": "Event date 2024-08-21: Gov. Portal symposium on digital-asset taxation & Draft DTI Law"},
        {"week": "2024-11-18", "code": "QH 11/24", "code_en": "Nov-24 NA", "short_vi": "Kỳ họp thứ 8 Quốc hội khóa XV (18–25/11/2024)", "short_en": "8th NA Session debate (2024-11-18..25)", "vi": "Ngày thảo luận 18–25/11/2024: Kỳ họp thứ 8 Quốc hội khóa XV thảo luận Dự thảo Luật Công nghiệp Công nghệ số", "en": "Session dates 2024-11-18 to 11-25: 8th NA Session plenary debate on Draft DTI Law"},
        {"week": "2025-03-03", "code": "CT 05", "code_en": "Dir. 05", "short_vi": "Chỉ thị 05/CT-TTg ký ngày 01/03/2025", "short_en": "Directive 05/CT-TTg signed 2025-03-01", "vi": "Ngày ký ban hành 01/03/2025 (tuần ISO 03/03/2025): Chỉ thị 05/CT-TTg giao BTC & NHNN trình khung pháp lý tài sản số", "en": "Signing date 2025-03-01 (ISO week 2025-03-03): PM Directive 05/CT-TTg"},
        {"week": "2025-06-09", "code": "Luật 71", "code_en": "Law 71", "short_vi": "Luật 71/2025/QH15 thông qua ngày 14/06/2025", "short_en": "Law 71/2025/QH15 passed 2025-06-14", "vi": "Ngày Quốc hội thông qua 14/06/2025 (hiệu lực 01/01/2026): Luật Công nghiệp Công nghệ số 71/2025/QH15", "en": "Passage date 2025-06-14 (effective 2026-01-01): Law No. 71/2025/QH15"},
        {"week": "2025-09-08", "code": "NQ 05", "code_en": "Res. 05", "short_vi": "Nghị quyết 05/2025/NQ-CP ký ngày 09/09/2025", "short_en": "Resolution 05/2025/NQ-CP signed 2025-09-09", "vi": "Ngày ký ban hành & hiệu lực 09/09/2025: Nghị quyết 05/2025/NQ-CP thí điểm thị trường tài sản mã hóa", "en": "Signing & effective date 2025-09-09: Resolution 05/2025/NQ-CP"},
        {"week": "2026-03-02", "code": "TT 15", "code_en": "Circ. 15", "short_vi": "Thông tư 15/2026/TT-BTC ký ngày 04/03/2026", "short_en": "Circular 15/2026/TT-BTC signed 2026-03-04", "vi": "Ngày ký ban hành 04/03/2026: Thông tư 15/2026/TT-BTC hướng dẫn chế độ kế toán tách biệt tài sản lưu ký", "en": "Signing date 2026-03-04: Circular 15/2026/TT-BTC on custody accounting"},
        {"week": "2026-03-23", "code": "TT 32", "code_en": "Circ. 32", "short_vi": "Thông tư 32/2026/TT-BTC ký ngày 27/03/2026", "short_en": "Circular 32/2026/TT-BTC signed 2026-03-27", "vi": "Ngày ký ban hành 27/03/2026: Thông tư 32/2026/TT-BTC hướng dẫn thuế đối với giao dịch tài sản mã hóa", "en": "Signing date 2026-03-27: Circular 32/2026/TT-BTC on crypto tax rules"},
        {"week": "2026-07-13", "code": "NĐ 284", "code_en": "Dec. 284", "short_vi": "Nghị định 284/2026/NĐ-CP ký ngày 16/07/2026", "short_en": "Decree 284/2026/ND-CP signed 2026-07-16", "vi": "Ngày ký ban hành 16/07/2026 (hiệu lực 01/09/2026): Nghị định 284/2026/NĐ-CP quy định xử phạt vi phạm hành chính", "en": "Signing date 2026-07-16 (effective 2026-09-01): Decree 284/2026/ND-CP"},
    ]
    matched_pk_ev = next((ev for ev in events_list if ev["week"] == pk_week), None)
    pk_event_vi = matched_pk_ev["short_vi"] if matched_pk_ev else ""
    pk_event_en = matched_pk_ev["short_en"] if matched_pk_ev else ""

    # Revision log management (preserves timestamps on non-crawl rebuilds!)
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

    # Monthly series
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

    # 13-week labeled-article bar chart array for homepage hero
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

    # First generate weekly report & period snapshots so notes_engine can verify post-approval data hashes!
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
            "mu_rate_daru_per10k": round(float(mu_u_cfg), 8),
            "analytics_enabled": bool((site_cfg.get("analytics") or {}).get("enabled", False)),
        },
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
            {"iso": "VN", "name_vi": "Việt Nam (VN-DARU v2.3.5)", "name_en": "Vietnam (VN-DARU v2.3.5)", "regime": "Luật 71/2025, NQ 05/2025, TT 15/32/41 & NĐ 284/2026", "regime_en": "Law 71/2025, Res. 05/2025, Circ. 15/32/41 & Dec. 284/2026", "status": f"Chỉ số tin tức {len(wk)} tuần + {led_info['total_questions']} câu hỏi pháp lý", "status_en": f"{len(wk)}-week news index + {led_info['total_questions']}-question legal tracker"},
            {"iso": "SG", "name_vi": "Singapore", "name_en": "Singapore", "regime": "PSA 2019 (SGD 250k MPI), tín thác lưu ký & [2023] SGHC 199", "regime_en": "PSA 2019 (SGD 250k MPI), statutory custody trust & [2023] SGHC 199", "status": "Bảng đối chiếu pháp lý thí điểm (kiểm tra 05/12/2026)", "status_en": "Pilot statutory comparison (checked 2026-12-05)"},
            {"iso": "TH", "name_vi": "Thái Lan", "name_en": "Thailand", "regime": "Sắc lệnh B.E. 2561 (THB 100M DAX) & SEC Notifications", "regime_en": "Emergency Decree B.E. 2561 (THB 100M DAX) & SEC Notifications", "status": "Bảng đối chiếu pháp lý thí điểm (kiểm tra 05/12/2026)", "status_en": "Pilot statutory comparison (checked 2026-12-05)"},
            {"iso": "PH", "name_vi": "Philippines", "name_en": "Philippines", "regime": "BSP Circ. 1108 (PHP 50M), Memo M-2025-031 tạm dừng cấp mới", "regime_en": "BSP Circ. 1108 (PHP 50M), Memo M-2025-031 licensing moratorium", "status": "Bảng đối chiếu pháp lý thí điểm (kiểm tra 05/12/2026)", "status_en": "Pilot statutory comparison (checked 2026-12-05)"},
            {"iso": "ID", "name_vi": "Indonesia", "name_en": "Indonesia", "regime": "Luật 4/2023 UU P2SK (chuyển sang OJK, IDR 100B, CFX) & PMK 50/2025 (PPh 22 0,21%, miễn PPN chuyển nhượng tài sản)", "regime_en": "Law 4/2023 UU P2SK (OJK transition, IDR 100B, CFX) & PMK 50/2025 (0.21% PPh 22, crypto transfer VAT-exempt)", "status": "Bảng đối chiếu pháp lý thí điểm (đính chính PMK 50/2025 ngày 11/12/2026)", "status_en": "Pilot statutory comparison (dated erratum on PMK 50/2025: 2026-12-11)"},
            {"iso": "MY", "name_vi": "Malaysia", "name_en": "Malaysia", "regime": "CMSA 2007 & SC Guidelines on Recognized Markets (Ch. 15 DAX)", "regime_en": "CMSA 2007 & SC Guidelines on Recognized Markets (Ch. 15 DAX)", "status": "Bảng đối chiếu pháp lý thí điểm (kiểm tra 05/12/2026)", "status_en": "Pilot statutory comparison (checked 2026-12-05)"},
            {"iso": "EU", "name_vi": "Liên minh Châu Âu (MiCA)", "name_en": "European Union (MiCA)", "regime": "Reg. (EU) 2023/1114 (Điều 67, 70, 75 & Phụ lục IV)", "regime_en": "Reg. (EU) 2023/1114 (Arts. 67, 70, 75 & Annex IV)", "status": "Khung tham chiếu pháp lý (kiểm tra 05/12/2026)", "status_en": "Reference statutory benchmark (checked 2026-12-05)"},
        ],
        "changelog": [
            {
                "version": "v2.5.0-web",
                "date": "2026-12-20",
                "title_vi": "Tách bản tin số tự động khỏi Ghi chú thứ Hai có chữ ký, đính chính danh sách mã câu hỏi mở, bảo vệ luồng thu thập và chuẩn hóa đường dẫn tĩnh từng kỳ",
                "title_en": "Separated automated data bulletin from signed Monday Notes, fixed dynamic open-question IDs & 13-week estimators, added fail-closed crawl guards & static period permalinks",
                "details_vi": "Nâng cấp tầng cổng dữ liệu và quy trình phát hành (bảo toàn bất biến 100% bản nghiên cứu cố định VN-DARU v2.3.5 · 308 tuần trên Zenodo DOI 10.5281/zenodo.24855725): (1) Sửa tận nguồn scripts/generate_weekly_report.py và scripts/vndaru_stats.py để tách bình quân điểm tuần 13 tuần (41,01) với chỉ số tỷ suất gộp 13 tuần (40,36; khoảng hậu nghiệm Jeffreys 95% [19,97; 73,66]), bỏ phép so sánh 4 tuần với khoảng gộp 13 tuần, đọc động mã câu hỏi pháp lý còn mở từ sổ đăng ký rà soát đã duyệt (Q03, Q07, Q10b, Q11, Q12, Q14b, Q14c) và ban hành thông báo đính chính hai chiều ngày 20/12/2026 cho 6 bản lưu trữ Markdown; (2) Bổ sung cơ chế thu thập fail-closed qua thư mục tạm, cô lập hoàn toàn truy cập thư mục cha và tách kiểm tra bất biến v2.3.5 độc lập; (3) Tách Bản tin dữ liệu tự động khỏi Ghi chú thứ Hai có chữ ký tác giả, bổ sung trang hồ sơ học thuật Huỳnh Tấn Tới, đường dẫn tĩnh từng kỳ (/ban-tin/YYYY-MM-DD/), sitemap.xml và feed.xml.",
                "details_en": "Portal & release pipeline upgrade (preserving 100% byte-for-byte immutability of the frozen VN-DARU v2.3.5 308-week dataset on Zenodo DOI 10.5281/zenodo.24855725): (1) Fixed scripts/generate_weekly_report.py and scripts/vndaru_stats.py at source to separate the 13-week weekly-score mean (41.01) from the 13-week pooled rate index (40.36; 95% Jeffreys posterior interval [19.97, 73.66]), removed the 4-week vs. 13-week interval comparison, read open legal question IDs dynamically from the versioned legal-review registry (Q03, Q07, Q10b, Q11, Q12, Q14b, Q14c), and issued a dated bidirectional erratum (2026-12-20) on the 6 historical archived Markdown reports; (2) Added fail-closed staged crawl validation, isolated parent-directory access, and added an independent frozen-v2.3.5 checksum gate; (3) Separated automated bulletins from author-signed Monday Notes and added static period permalinks, author pages, sitemap.xml, and feed.xml.",
            },
            {
                "version": "v2.4.3-portal",
                "date": "2026-12-19",
                "title_vi": "Chuẩn hóa bóc tách toàn văn HTML kỳ Thứ Hai, chống lưu đệm (cache-busting) và hiển thị rõ chu kỳ khóa sổ tuần ISO",
                "title_en": "Monday full-body HTML extraction fix, subresource cache-busting, and explicit ISO-week Monday cutoff banner",
                "details_vi": "Bản vá tầng cổng dữ liệu & luồng nối tiếp tạm tính (giữ nguyên bất biến 100% bộ dữ liệu đóng băng VN-DARU v2.3.5 · 308 tuần trên Zenodo DOI 10.5281/zenodo.24855725): nâng cấp bộ chọn vùng thân bài HTML trong weekly_incremental_update.py và chấm lại 2 tuần tạm tính sau phát hành (#309 và #310), gắn tham số ?v= theo mã băm SHA-256 và hiển thị rõ kỳ lịch Thứ Hai đã khóa sổ.",
                "details_en": "Portal & provisional post-release pipeline update (zero modification to frozen VN-DARU v2.3.5 308-week dataset): upgraded HTML body-container selection in weekly_incremental_update.py, added SHA-based ?v= cache-busting, and displayed explicit Monday schedule cycle status.",
            },
            {
                "version": "v2.4.2-portal",
                "date": "2026-12-11",
                "title_vi": "Đính chính có ngày cho bảng đối chiếu pháp lý ASEAN (mục thuế Indonesia PMK 50/2025) & nâng cấp cổng dữ liệu",
                "title_en": "Dated erratum to pilot Comparative ASEAN Legal Table (Indonesia PMK 50/2025 tax rule) & portal updates",
                "details_vi": "Đính chính có ngày tại dòng Indonesia theo Quy định Bộ Tài chính Indonesia PMK 50/2025 (hiệu lực 01/08/2025: PPh 22 mức 0,21% trên nền tảng nội địa, chuyển nhượng bản thân tài sản mã hóa không chịu thuế GTGT) và tách hai nút tải bản nghiên cứu cố định v2.3.5 với CSV cập nhật.",
                "details_en": "Dated erratum updating Indonesia row to MoF Regulation PMK 50/2025 (effective 2025-08-01: 0.21% final PPh Art. 22 on domestic platforms, crypto-asset transfers VAT-exempt) and splitting fixed v2.3.5 vs. rolling CSV downloads.",
            },
            {
                "version": "v2.4.1-portal",
                "date": "2026-12-05",
                "title_vi": "Đính chính & chuẩn hóa học thuật cổng dữ liệu (v2.4.1)",
                "title_en": "Portal methodological & factual corrections (v2.4.1)",
                "details_vi": "Đổi chỉ tiêu đầu trang sang bình quân 13 tuần, sửa nhãn đỉnh lịch sử 950,48 về đúng tuần 03/03/2025 (Chỉ thị 05/CT-TTg), làm rõ thông tin đăng ký doanh nghiệp LPEX/SCEX đến 29/11/2026 và bổ sung Concept DOI 10.5281/zenodo.24855724.",
                "details_en": "Switched primary KPI to 13-week average, matched historical peak 950.48 to week 2025-03-03 (Directive 05/CT-TTg), clarified LPEX/SCEX corporate registry records through 2026-11-29, and added Concept DOI 10.5281/zenodo.24855724.",
            },
            {
                "version": "v2.3.5-dataset",
                "date": "2026-12-04",
                "title_vi": "Phát hành bản nghiên cứu cố định VN-DARU v2.3.5 trên Zenodo",
                "title_en": "Fixed research dataset release VN-DARU v2.3.5 on Zenodo",
                "details_vi": "Công bố 308 tuần ISO (04/01/2021 – 29/11/2026; DOI 10.5281/zenodo.24855725) với chuỗi tỷ lệ bài quan sát làm chuỗi chính (Mean = 100,00), hoàn tất rà soát N = 150 bài của hai đồng tác giả và bảng 19 câu hỏi pháp lý qua 16 văn bản quy phạm.",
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

    # Synchronize static HTML values in docs/index.html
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

        # Update Google Search Console verification slot if configured in models/site_config.json
        gsc_token = str(site_cfg.get("google_site_verification") or "").strip()
        gsc_block = (
            f'<!-- GSC_SLOT_START --><meta name="google-site-verification" content="{_html_lib.escape(gsc_token, quote=True)}" /><!-- GSC_SLOT_END -->'
            if gsc_token
            else "<!-- GSC_SLOT_START --><!-- Google Search Console URL-prefix slot: configure google_site_verification in models/site_config.json --><!-- GSC_SLOT_END -->"
        )
        html_txt = _re.sub(r"<!-- GSC_SLOT_START -->.*?<!-- GSC_SLOT_END -->", gsc_block, html_txt, flags=_re.S)

        end_mon_dt = dt.date.fromisoformat(pm["period_end_monday"])
        end_sun_dt = dt.date.fromisoformat(pm["period_end_sunday"])
        w13_mon_dt = dt.date.fromisoformat(pm["period_13w_start_monday"])
        close_mon_dt = end_sun_dt + dt.timedelta(days=1)
        ongoing_sun_dt = close_mon_dt + dt.timedelta(days=6)
        next_cron_dt = close_mon_dt + dt.timedelta(days=7)

        n_w_tot = int(pm["n_weeks"])
        n_w_app = int(pm["n_appended_realtime_weeks"])
        n_frz_nonprov = int(pm["n_frozen_nonprov_weeks"])
        n_frz_prov = int(pm["n_right_edge_provisional_weeks"])
        n_tot_prov = int(pm["n_provisional_weeks"])
        tot_q = int(pm["total_questions_now"])
        open_q = int(pm["open_questions_now"])
        res_q = int(pm["resolved_questions_now"])
        rev_vi_s = fmt_date_vi(pm["legal_ledger_vn_reviewed_date"]) if pm["legal_ledger_vn_verified"] else "chưa xác minh"

        end_sun_vi = fmt_date_vi(pm["period_end_sunday"])
        close_mon_vi = fmt_date_vi(close_mon_dt.isoformat())
        next_cron_vi = fmt_date_vi(next_cron_dt.isoformat())
        wk_win_vi = fmt_week_range_vi(pm["period_end_monday"], pm["period_end_sunday"])
        ongoing_win_vi = fmt_week_range_vi(close_mon_dt.isoformat(), ongoing_sun_dt.isoformat())
        w13_win_vi = fmt_week_range_vi(w13_mon_dt.isoformat(), pm["period_end_sunday"])

        rep_json_p = os.path.join(data_dir, "vndaru_weekly_report.json")
        rep_obj = json.load(open(rep_json_p, "r", encoding="utf-8")) if os.path.isfile(rep_json_p) else {}
        rep_hl_s = (rep_obj.get("narrative", {}).get("vi", {}) or {}).get("headline", "")
        lead_brief_s = (rep_obj.get("narrative", {}).get("vi", {}) or {}).get("lead_brief", "")

        kpi1_val_s = fmt_num_vi(pm["latest_13w_mean"])
        kpi1_sub_s = (
            f"Thấp hơn mức gốc 100 điểm • Chỉ số tỷ suất gộp 13 tuần: {fmt_num_vi(pm['latest_13w_pooled'])} điểm "
            f"(n = {pm['latest_13w_n_daru']} bài được gắn nhãn nêu bất định / {pm['latest_13w_n_dara']} bài viết về chính sách; "
            f"khoảng hậu nghiệm Jeffreys 95%: [{fmt_num_vi(pm['latest_13w_ci_lo'])}; {fmt_num_vi(pm['latest_13w_ci_hi'])}])"
        )
        pk_end_iso = (dt.date.fromisoformat(pm["peak_week"]) + dt.timedelta(days=6)).isoformat()
        pk_ev_clause = f" ({pm['peak_event_vi']})" if pm["peak_event_vi"] else ""
        kpi_pk_val_s = fmt_num_vi(pm["peak_bbd"])
        kpi_pk_sub_s = (
            f"Tuần {fmt_week_range_vi(pm['peak_week'], pk_end_iso)}{pk_ev_clause} • "
            f"n = {pm['peak_n_daru']} bài • Khoảng Jeffreys 95%: [{fmt_num_vi(pm['peak_ci_lo'])}; {fmt_num_vi(pm['peak_ci_hi'])}]"
        )

        def _set_by_id(src_html: str, elem_id: str, val_html: str) -> str:
            pat = rf'(<([a-zA-Z0-9]+)\b[^>]*\bid="{_re.escape(elem_id)}"[^>]*>)(.*?)(</\2>)'
            return _re.sub(pat, lambda m: f"{m.group(1)}{val_html}{m.group(4)}", src_html, flags=_re.S)

        html_txt = _set_by_id(html_txt, "heroBigScore", kpi1_val_s)
        html_txt = _set_by_id(html_txt, "kpi13wMean", kpi1_val_s)
        html_txt = _set_by_id(html_txt, "kpi13wSub", kpi1_sub_s)
        html_txt = _set_by_id(html_txt, "kpiPeak", kpi_pk_val_s)
        html_txt = _set_by_id(html_txt, "kpiPeakSub", kpi_pk_sub_s)
        html_txt = _set_by_id(html_txt, "kpiOpenQ", f"{open_q} / {tot_q}")
        html_txt = _set_by_id(html_txt, "heroLegalRevDate", rev_vi_s)
        html_txt = _set_by_id(html_txt, "vsepLegalDate", rev_vi_s)
        html_txt = _set_by_id(html_txt, "vsepPortalVer", _html_lib.escape(portal_version))
        html_txt = _set_by_id(html_txt, "footerPortalVer", _html_lib.escape(portal_version))
        html_txt = _set_by_id(html_txt, "sharePeriodUrlText", _html_lib.escape(f"{portal_url}ban-tin/{pm['period_end_monday']}/"))
        html_txt = _re.sub(
            r'(<a\b[^>]*\bid="(?:btnHeroPeriodLink|btnRepPermalink)"[^>]*\bhref=")([^"]*)(")',
            rf"\g<1>ban-tin/{pm['period_end_monday']}/\g<3>",
            html_txt,
        )
        if rep_hl_s:
            html_txt = _set_by_id(html_txt, "repHeadline", _html_lib.escape(rep_hl_s))
        if lead_brief_s:
            html_txt = _set_by_id(html_txt, "heroWeekReadout", _html_lib.escape(lead_brief_s))

        # Render static 13-week bar chart HTML inside `#hero13wBars` so it works even with JS disabled!
        max_bar_n = max([b["n_daru"] for b in bars_13w] + [1])
        bars_static_html = "".join(
            (
                f'<div class="hbar" tabindex="0" role="listitem" '
                f'title="{fmt_week_range_vi(b["week_start"], b["week_end"], include_year=False)} · {b["n_daru"]} bài nêu bất định / {b["n_dara"]} bài chính sách" '
                f'aria-label="{fmt_week_range_vi(b["week_start"], b["week_end"], include_year=False)}: {b["n_daru"]} bài được gắn nhãn nêu bất định">'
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

        site_sub_vi = (
            f"Dự kiến cập nhật sáng thứ Hai • Kỳ {close_mon_vi} ({n_w_tot} tuần: 04/01/2021 – {end_sun_vi}) • Rà soát pháp lý: {rev_vi_s}"
        )
        hero_sched_vi = (
            f"<span class=\"sched-pill-ok\">✓ Kỳ {close_mon_vi}</span> "
            f"Tuần dữ liệu <strong>{wk_win_vi}</strong> (Tuần #{n_w_tot}, {'có dữ liệu tạm tính' if pm['n_provisional_weeks'] > 0 else 'bản cố định'}) • "
            f"<span class=\"sched-pill-next\">Dự kiến cập nhật sáng thứ Hai {next_cron_vi}</span> (khi tuần {ongoing_win_vi} kết thúc đủ 7 ngày)"
        )
        btn_live_vi = (
            f"↓ CSV cập nhật ({n_w_tot} tuần · có dữ liệu tạm tính)"
            if n_tot_prov > 0
            else f"↓ CSV cập nhật ({n_w_tot} tuần)"
        )
        m_b4_vi = (
            f"Dữ liệu tách thành hai lớp: <strong>(1) Bản nghiên cứu cố định <code>v2.3.5</code></strong> "
            f"(<code>308</code> tuần ISO từ <code>04/01/2021</code> đến <code>29/11/2026</code>, lưu trữ bất biến trên Zenodo tại DOI <code>10.5281/zenodo.24855725</code>; "
            f"gồm <code>{n_frz_nonprov}</code> tuần có đủ cửa sổ mẫu số trung vị hai phía <code>±6</code> tuần và <code>{n_frz_prov}</code> tuần biên phải mang cờ <code>is_provisional = 1</code>) "
            f"và <strong>(2) Dữ liệu tạm tính nối tiếp sau ngày <code>29/11/2026</code></strong> dự kiến cập nhật sáng thứ Hai hàng tuần cho các tuần ISO đã hoàn tất đủ 7 ngày vào cột một phía <code>VN_DARU_Realtime_OneSided</code> "
            f"(hiện có <code>{n_w_app}</code> tuần nối tiếp đến hết Chủ Nhật <code>{end_sun_vi}</code>, tổng <code>{n_tot_prov}</code> dòng mang cờ <code>is_provisional = 1</code> trong tệp <code>{n_w_tot}</code> tuần). "
            f"Phiên bản website hiện tại: <code>{_html_lib.escape(portal_version)}</code> • Phiên bản dữ liệu gốc: <code>v2.3.5</code> • Ngày rà soát pháp lý: <code>{rev_vi_s}</code>."
        )
        dl1_vi = (
            f"{n_w_tot} tuần ISO (04/01/2021 – {end_sun_vi}; gồm 308 tuần bản nghiên cứu cố định v2.3.5 + {n_w_app} tuần dữ liệu tạm tính nối tiếp, tổng {n_tot_prov} dòng có is_provisional = 1): chuỗi quan sát chính VN-DARU (Gốc = 100), khoảng hậu nghiệm Jeffreys 95%, VN-DARA, 4 chỉ số con, GDELT và {tot_q} câu hỏi pháp lý."
            if n_w_app > 0
            else f"308 tuần ISO đầy đủ (04/01/2021 – 29/11/2026; {n_frz_prov} tuần biên phải có is_provisional = 1): chuỗi quan sát chính VN-DARU (Gốc = 100), khoảng hậu nghiệm Jeffreys 95%, VN-DARA, 4 chỉ số con, GDELT và {tot_q} câu hỏi pháp lý."
        )
        dl2_vi = f"Bảng số đếm cấp đầu báo (10 báo trong nước × {n_w_tot} tuần): tổng mục XML Sitemap, mẫu số trung vị 13 tuần hai phía &amp; một phía, số bài viết về chính sách (DARA) và bài được gắn nhãn nêu bất định (DARU)."

        html_txt = _set_i18n_tag(html_txt, "site_sub", site_sub_vi)
        html_txt = _set_i18n_tag(html_txt, "hero_sched_strip", hero_sched_vi)
        html_txt = _set_i18n_tag(html_txt, "btn_dl_live_csv", btn_live_vi)
        html_txt = _set_i18n_tag(html_txt, "m_b4_p", m_b4_vi)
        html_txt = _set_i18n_tag(html_txt, "doi_cov_lbl", pm["period_human_vi"])
        html_txt = _set_i18n_tag(html_txt, "kpi1_lbl", f"VN-DARU / Trung bình 13 tuần ({w13_win_vi})")
        html_txt = _set_i18n_tag(html_txt, "kpi3_lbl", f"{tot_q} câu hỏi pháp lý cần theo dõi (rà soát: {rev_vi_s})")
        html_txt = _set_i18n_tag(html_txt, "led_sec_title", f"{tot_q} câu hỏi pháp lý cần theo dõi")
        html_txt = _set_i18n_tag(html_txt, "nav_ledger", f"{tot_q} câu hỏi pháp lý")
        html_txt = _set_i18n_tag(html_txt, "aside_open_heading", f"{open_q} trong {tot_q} câu hỏi còn mở")
        html_txt = _set_i18n_tag(html_txt, "rng_all", f"Toàn bộ {n_w_tot} tuần (2021–2026)")
        html_txt = _set_i18n_tag(html_txt, "ver_p_all", f"Toàn bộ chuỗi ({n_w_tot} tuần)")
        html_txt = _set_i18n_tag(html_txt, "dl1_desc", dl1_vi)
        html_txt = _set_i18n_tag(html_txt, "dl2_desc", dl2_vi)
        html_txt = _set_i18n_tag(html_txt, "led_date_legal_badge", f"Ngày rà soát pháp lý thủ công: {rev_vi_s}")
        html_txt = _set_i18n_tag(html_txt, "led_date_news_badge", f"Tuần dữ liệu tin tức mới nhất: {wk_win_vi} (Tuần #{n_w_tot} • kỳ {close_mon_vi})")
        html_txt = _set_i18n_tag(html_txt, "rep_outlets_toggle", f"Xem bảng số đếm trên 10 báo trong nước trong tuần {wk_win_vi}")
        html_txt = _set_i18n_tag(html_txt, "lf_all", f"Tất cả ({tot_q})")
        html_txt = _set_i18n_tag(html_txt, "lf_open", f"Còn mở — OPEN ({open_q})")
        html_txt = _set_i18n_tag(html_txt, "lf_res", f"Đã có quy định — RESOLVED ({res_q})")
        html_txt = _set_i18n_tag(html_txt, "hero_13w_legend_start", fmt_date_vi(w13_mon_dt.isoformat()))
        html_txt = _set_i18n_tag(html_txt, "hero_13w_legend_mid", f"13 tuần · {pm['latest_13w_n_daru']} bài")
        html_txt = _set_i18n_tag(html_txt, "hero_13w_legend_end", end_sun_vi)

        html_txt = _re.sub(
            r'(<canvas id="mainChart" role="img" aria-label=")([^"]*)(")',
            rf'\g<1>Biểu đồ chuỗi thời gian chỉ số bất định pháp lý về tài sản số tại Việt Nam VN-DARU từ 04/01/2021 đến {end_sun_vi} ({n_w_tot} tuần ISO), chuẩn hóa mức gốc bằng 100, đỉnh {kpi_pk_val_s} vào tuần {fmt_date_vi(pm["peak_week"])}. Bảng số liệu tương đương theo quý nằm ngay bên dưới.\g<3>',
            html_txt,
        )

        # Deterministic cache-busting query string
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

    # Generate static permalinks, author pages, sitemap.xml, and feed.xml when generator is present
    static_gen = os.path.join(repo_root, "scripts", "generate_static_pages.py")
    if os.path.isfile(static_gen):
        subprocess.check_call([sys.executable, static_gen])

    verify_downloads_integrity(dl_dir, repo_root=repo_root)
    print(f"[OK] Self-contained VN-DARU bundle ({portal_version} / dataset v2.3.5) built & verified: {bundle_path} ({len(dl_files)} checksummed files).")


if __name__ == "__main__":
    main()
