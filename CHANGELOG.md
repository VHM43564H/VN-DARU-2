# Changelog — VN-DARU / ASEAN-DARU Open Data Ecosystem

All notable data releases, methodological audits, and automated weekly updates to the **VN-DARU** (Vietnam Digital-Asset Regulatory Uncertainty Index) dataset and observatory (`https://vhm43564h.github.io/VN-DARU-2/`) are documented here.

---

## [v2.1.0] — 2026-12-02 (Calibrated Multi-Archive & Construct-Validated Edition)
- **Authors:** Huynh Tan Toi (*Agribank, Ho Chi Minh City*) & Tran Thi My Huong (*Banking University of Ho Chi Minh City*).
- **Complete-Week Sample Hygiene:** Standardized to **`N = 308` complete Monday–Sunday ISO weeks** (`2021-01-04` to `2026-11-23`; `N = 71` calendar months), excluding partial week `2026-11-30` (`38,089` complete-week candidate URLs).
- **Construct Separation (`D × R × U` vs. `D × R`):**
  - Separated **`VN_DARU`** (strict domestic policy uncertainty requiring explicit Vietnamese uncertainty markers and excluding standalone retail crime blotters) from **`VN_DARA`** (all unique domestic regulatory coverage) and **`VN_DAAI`** (general digital-asset media attention).
  - Added firm-purged exogenous licensing series (**`SUB_licensing_Exo`**, **`SUB_licensing_U_Exo`**) removing all 249 stories mentioning any of the 85 sample corporations to prevent reverse-causality press bias.
- **Archive, Recall & Calibration Audits:**
  - Documented 3-tier HTML text availability (`Full Body >=200c`, `Title + Lead Only`, `Slug Metadata Only`), sequential CMS `postID` checks, 13-week rolling-median sitemap denominator stabilization, and a 397-URL stratified child-sitemap out-of-filter recall audit.
  - Evaluated all 10 multi-task classifiers via **5-fold story-grouped nested CV** (`GroupKFold`), IPW population weighting, and **2025–2026 out-of-time validation** (`VN-DARA OOT AUC = 0.912`, `VN-DARU OOT AUC = 0.817`, `Licensing OOT AUC = 0.918`).
  - Applied **Empirical-Bayes outlet variance shrinkage (`κ₀ = 50`)** and **1,000-draw Poisson × Bernoulli probability bootstrap 95% confidence bands** (`VN_DARU_ci95_lo`, `VN_DARU_ci95_hi`).
- **Disjoint External & Legal Ledger Validation:**
  - Added unspliced, strictly disjoint non-10-paper balanced GDELT benchmark (`GDELT_Excl10_DARU`, leaving June 2025 outage weeks `2025-06-16` & `2025-06-23` as `NaN`; weekly `r = 0.812`, monthly `r = 0.901`), 126 split-half Spearman–Brown partitions (`0.756`), non-financial 7-paper index (`r = 0.918`), and the 14-question official statutory ledger (`r = 0.673` monthly).

## [v2.0.0] — 2026-12-02 (Initial Dual-Archive Harvest & Monday Workflow Setup)
- Initial dual-archive crawl across 10 national newspaper XML sitemaps (`3,578,216` URLs) and GDELT BigQuery (`14,257,610` Vietnamese records) with automated Monday GitHub Actions workflow.
