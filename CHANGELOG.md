# Changelog — VN-DARU / ASEAN-DARU Open Data Ecosystem

All notable data releases, methodological audits, and automated weekly updates to the **VN-DARU** (Vietnam Digital-Asset Regulatory Uncertainty Index) dataset and observatory (`https://vhm43564h.github.io/VN-DARU-2/`) are documented here.

---

## [v2.2.0] — 2026-12-02 (Pooled-Rate Headline, Leak-Free Calibration, 19-Item Legal Ledger & Live Monday Backtest)
- **Authors:** Huynh Tan Toi (*Agribank, Ho Chi Minh City*) & Tran Thi My Huong (*Banking University of Ho Chi Minh City*).
- **Exact 308-Week Data Flow & Date-Source Hygiene (`A1, A2, A6`):**
  - Unified all baseline counts to **`3,573,983` XML sitemap entries** across a **selected panel of 10 national outlets** (`308` complete Monday–Sunday ISO weeks, `2021-01-04` to `2026-11-23`; `13,324` candidate URLs passing the 26-slug filter) and **`13,772,017` Vietnamese GDELT articles** across `1,589` domains (`24,765` supplemental candidates; `38,089` total candidate URLs).
  - Recorded URL-level `date_source` (`url_path`, `news_publication_date`, `lastmod`, `sitemap_file`), added real-time operational one-sided 13-week rolling-median denominators (`VN_DARU_Realtime_OneSided`, `r = 0.9999`), and constructed true calendar-month indices (`N = 71` months) directly from article `pub_date`.
- **Expanded Out-of-Filter Recall Audit & 2026 Live HTML Recovery (`A3, B4`):**
  - Audited `30,550` child-sitemap URLs across 8 outlets and 4 periods (`2021, 2023, 2025H1, 2026`), screening `1,240` non-matching URLs and fetching `600` live HTML pages (`475` out-of-filter + `125` in-filter) plus `50` manually verified negatives, confirming recall did not jump upward in 2025.
  - Re-crawled 2026 `slug_only` flagship URLs (`robots.txt`-compliant), recovering `350 / 503` pages and reducing 2026 `slug_only` share from **`25.7%` down to `7.8%`**.
- **Dual-Pass Calibration (`N = 400`), Zero Hierarchy Violations & End-to-End Bootstrap (`B1–B5, A7, F1`):**
  - Expanded the codebook-annotated calibration pool to **`N = 400`** (`240` representative + `160` rare-class oversample), evaluated Krippendorff's $\alpha$ across two independent semantic passes (`VN-DARA α = 1.000`, `VN-DARU α = 0.952`, `Licensing α = 0.848`, `Tax α = 0.961`, `Property α = 0.910`), fit `TfidfVectorizer` and thresholds strictly inside outer 5-fold / inner 4-fold `GroupKFold` and 2021–2024 OOT splits with Platt sigmoid calibration, and enforced post-prediction hierarchical consistency (`DARU ⊆ DARA \ CrimeOnly`, **zero** corpus violations).
  - Propagated both sampling error (`1,000`-draw article bootstrap) and annotation/classifier error (`200`-iteration story-cluster classifier-refit bootstrap).
- **Pooled-Rate Headline Series, Domain-Matched GDELT & 19-Question Statutory Ledger (`A4, A5, C1–C3`):**
  - Adopted the pooled physical story rate per `10,000` stabilized articles (`Mean = 100`) as primary headline `VN_DARU` (zero sparse-outlet leverage inflation; retaining Capped BBD `w_i <= 3 * median` and variance-shrunk BBD `κ₀ ∈ {0..200}` in dataset columns).
  - Built strictly domain-matched `GDELT_Excl10_DARU` from `bq_domain_week_v22.csv` (using identical balanced non-10-outlet domains in numerator and denominator) and expanded the official statutory ledger to **19 atomic questions** across **16 official legal instruments** through November 2026 (including `Circulars 15, 32, and 41/2026/TT-BTC` and `Decree 284/2026/ND-CP`).
- **Live Monday Pipeline, Byte-Locked SHA-256 CI Gate & Zero-Prose Copyright Guard (`F2, F3, F5, F6`):**
  - Upgraded `scripts/weekly_incremental_update.py` to extract true HTML `article:published_time`, score with serialized `v2.2` Platt models, run 1,000-draw bootstrap CIs (`method_version = "v2.2"`, `is_provisional`), and pass `< 1%` historical backtest verification; added `.gitattributes` byte locking and automated SHA-256 + zero-prose CI verification (`scripts/build_portal_bundle.py --verify-checksums`).

## [v2.1.0] — 2026-12-02 (Prior Calibrated Multi-Archive Release)
- Standardized to `N = 308` complete Monday–Sunday ISO weeks (`2021-01-04` to `2026-11-23`), separating `VN_DARU` (`D × R × U`) from `VN_DARA` (`D × R`) and adding firm-excluded licensing series (`SUB_licensing_Exo`).

## [v2.0.0] — 2026-12-02 (Initial Dual-Archive Harvest & Monday Workflow Setup)
- Initial dual-archive crawl across the selected panel of 10 national newspaper XML sitemaps (`3,573,983` complete-week URLs) and GDELT BigQuery (`13,772,017` complete-week Vietnamese articles) with automated Monday GitHub Actions workflow.
