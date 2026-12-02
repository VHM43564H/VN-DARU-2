# VN-DARU v2.2 — End-to-End Replication Guide (`src_reproduce/`)

This folder archives the complete, exact Python pipeline used to produce all datasets, audit tables, bootstrap intervals, and econometric estimates across **VN-DARU Release v2.2** (*Paper 1A*, *Paper 1B*, *Paper 3*, and *Policy Brief Issue No. 01*).

## 1. Environment & Pinned Dependencies

- **Python:** `3.11.9`
- **Install pinned packages:**
  ```bash
  pip install -r requirements.txt
  ```
- **Line-Ending Lock:** `.gitattributes` enforces `*.csv -text` so SHA-256 digests in `docs/downloads/VN_DARU_Metadata.json` are bit-identical across Windows, macOS, and Linux.

## 2. Script Execution Order (`src_reproduce/`)

### Stage I — Archive Audits & Statutory Ledger (`Paper 1A` & `Paper 1B`)
1. `01b_bigquery_domain_week_v22.py` — Queries `gdelt-bq.gdeltv2.gkg_partitioned` (`2021-01-04` to `2026-11-23`) to extract normalized `domain × week` Vietnamese article denominators (`bq_domain_week_v22.csv`, `13,772,017` articles across `1,589` domains).
2. `02c_statutory_open_questions_ledger.py` — Builds the 19-question atomic legal ledger (`tab_licensing_open_questions_ledger.csv`) and 16-instrument official statutory calendar (`tab_statutory_calendar_official.csv`, including 2026 Circulars `15`, `32`, `41/2026/TT-BTC` and Decree `284/2026/ND-CP`).
3. `02d_date_source_recall_1200_and_2026_recrawl.py` — Audits URL date sources across all 10 selected national outlets, executes the 4-period stratified 1,240-URL out-of-filter recall audit (`tab_v22_recall_by_period_1200.csv`), and performs polite `robots.txt`-compliant re-crawling of 2026 flagship URLs (`tab_v22_2026_recrawl_recovery.csv`).

### Stage II — Leak-Free Multi-Task Classification & Pooled-Rate Index Construction
4. `03b_build_400_reference_pool.py` & `03c_extract_dual_pass_labels.py` — Constructs the `N = 400` calibration pool (`240` representative + `160` rare-class oversample) and compiles dual isolated Codebook v2.2 annotations (`prompts/CODEBOOK_VN_DARU_v2_2.md`).
5. `04_06_calibrated_multitask_ml_v22.py` — Computes Krippendorff's $\alpha$, runs leak-free nested story-grouped CV (`GroupKFold` outer 5-fold and inner 4-fold with TF-IDF fit strictly inside each fold) + Platt sigmoid calibration + leak-free 2021–2024 $\to$ 2025–2026 out-of-time validation, enforces `DARU ⊆ DARA \ CrimeOnly` post-prediction (`0` violations), and exports copyright-safe `workbook_400_public_sanitized.csv` and `v22_multitask_models.pkl`.
6. `05_build_v22_indices.py` — Builds the `v2.2` pooled-rate headline indices (`VN_DARU`, `VN_DARA`, `Mean = 100`), real-time one-sided 13-week rolling median series, capped/shrunk BBD sensitivity series, domain-matched `GDELT_Excl10_DARU`, calendar-month panel (`N = 71` months from `pub_date`), 1,000-draw weekly bootstrap CIs, and the 200-iteration full end-to-end story-cluster classifier-refit bootstrap.

### Stage III — Macro, Portfolio & Firm-Level Econometrics (`Paper 1A` & `Paper 3`)
7. `08_09_paper1a_macro_econometrics_v22.py` — Runs Andrews unknown-break `sup-Wald` with Circular Block Bootstrap ($L \in \{8, 13, 26\}$ weeks), Bai–Perron with 90% CIs, pre-specified statutory regime tests, stacked 3-way Bitcoin decoupling (`N = 616`), 97-week portfolio-spread sensitivity, and multi-bound `VN-Index` TOST equivalence (`±0.10, ±0.15, ±0.20 SD`).
8. `07_paper3_v22_complete_suite.py` — Runs the complete 85-firm corporate-finance and intermediary panel suite (`Expected_Exposure` from pre-event `2024Q3` balance sheets, point-in-time `merge_asof(public_date)`, sector-stratified 1,000-draw permutation test, identical-sample Charter Capital `2×2` + pre-trends + within-brokerage margin/turnover controls, quarterly intangible/CapEx flows, banking Wild Cluster Bootstrap, 125,054-row daily HAR-RV-X event study, 48-model specification curve, and Romano–Wolf stepdown FWER $p$-values).

### Stage IV — Live Observatory Bundle, Monday Updater Backtest & Checksum Verification
9. `python scripts/build_portal_bundle.py` — Synchronizes `docs/downloads/`, computes SHA-256 digests, and verifies zero copyrighted prose.
10. `python scripts/weekly_incremental_update.py --backtest-week 2026-11-16` — Verifies `< 1%` discrepancy between incremental Monday scoring and the full historical pipeline.
11. `python scripts/build_portal_bundle.py --verify-checksums` — Verifies every file byte count and SHA-256 hash against `docs/downloads/VN_DARU_Metadata.json`.
