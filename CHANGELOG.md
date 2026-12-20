# Changelog — VN-DARU / ASEAN-DARU Open Data Ecosystem

All notable data releases, methodological audits, and automated weekly updates to the **VN-DARU** (Vietnam Digital-Asset Regulatory Uncertainty Index) dataset and observatory (`https://vhm43564h.github.io/VN-DARU-2/`) are documented here.

---

## [v2.5.1-web] — 2026-12-20 (Q14b correction & content guards)
- Frozen `v2.3.5` release files and all 308 baseline rows unchanged.
- **Legal table:** `content/legal_reviews/instrument_watch.json` lists instruments a review has not considered. `Q14b` moves to `PENDING_CONFIRMATION` (Penal Code 36/2026/QH16, Art. 190). `Q10a`, `Q10b` and `Q11` gain new legal bases. `open_questions_total` for live week `2026-12-07` corrected from 7 to 6.
- **Scope guard:** from week `2026-12-14`, articles covering only foreign rules no longer count in `VN_DARA` / `VN_DARU` (`method_version = v2.3.5-realtime-obs-only+scope1`). The homepage reports the 13-week mean without confirmed misclassified articles.
- **Disclosure:** method page states that final labels equal the AI pre-fill in 1,050 of 1,050 cells of the N = 150 sample.
- **Reader CSV:** `VN_DARU_Weekly_Simple.csv` has one score column that reproduces the homepage mean.
- **Gates:** `verify_site_build.py` and `audit_vndaru.py` block publication when any of the above drifts.

## [v2.4.3-portal] — 2026-12-19 (Monday Cron Full-Body HTML Fix, Subresource Cache-Busting & Explicit Monday Cycle Indicator)
- **Authors:** Huynh Tan Toi (*Agribank, Ho Chi Minh City*) & Tran Thi My Huong (*Banking University of Ho Chi Minh City*).
- **Monday Pipeline & Portal Fixes (Portal & Provisional Post-`2026-11-29` Layer Only; Zero Modification to Frozen `VN-DARU v2.3.5` 308-Week Dataset on Zenodo DOI `10.5281/zenodo.24855725`):**
  - Fixed `fetch_article_and_true_pubdate()` in `scripts/weekly_incremental_update.py` to select the longest verified article-body container (preventing short related-story `<article>` cards in page headers/sidebars from truncating `full_body` extraction on `CafeF`, `NhanDan`, `VnEconomy`, `TinNhanhCK`, and `TuoiTre`) and re-scored provisional post-release weeks `#309` (`2026-11-30`) and `#310` (`2026-12-07`).
  - Added deterministic SHA-based `?v=` cache-busting query strings to `vndaru_portal_data.js`, `vndaru_weekly_report.js`, `app.js`, `style.css`, and `og-preview.png` in `docs/index.html` so returning browsers never serve cached pre-Monday bundles.
  - Replaced non-tag-matched `data-i18n` regexes in `scripts/build_portal_bundle.py` with outer-tag backreference matching (`</\2>`), fixed provisional one-sided series continuity on the main time-series canvas, distinguished GitHub Actions `schedule` vs `workflow_dispatch` origins in `generate_weekly_report.py`, and added a live Monday schedule status banner showing both the closed Monday cycle (`2026-12-14` → ISO Week `#310: 2026-12-07 to 2026-12-13`) and the next Monday `08:00 ICT` cutoff for the ongoing ISO week (`#311: 2026-12-14 to 2026-12-20` → `2026-12-21`).

## [v2.4.2-portal] — 2026-12-11 (Dated Erratum on Comparative ASEAN Ledger — Indonesia PMK 50/2025 Tax Rule & Portal Sharing Overhaul)
- **Authors:** Huynh Tan Toi (*Agribank, Ho Chi Minh City*) & Tran Thi My Huong (*Banking University of Ho Chi Minh City*).
- **Dated Erratum on Pilot Comparative ASEAN Table (Portal Layer Only; Zero Modification to Frozen `VN-DARU v2.3.5` 308-Week Dataset on Zenodo DOI `10.5281/zenodo.24855725`):**
  - Updated the `Indonesia` (`ID`) tax entry in `docs/downloads/tab_asean_eu_capital_and_custody_comparison.csv` and `tab_asean_daru_harmonized_ledger_36.csv` (`AQ5`) from the superseded `PMK 68/PMK.03/2022` (`0.1% PPh 22 + 0.11% VAT`) rule to **Ministry of Finance Regulation `PMK Nomor 50 Tahun 2025` (effective `1 August 2025`**, official Kemenkeu JDIH record: `https://jdih.kemenkeu.go.id/dok/pmk-50-tahun-2025`): transactions executed via domestic platforms incur **`0.21%` final `PPh Pasal 22`** withholding tax (`1%` via non-appointed foreign platforms); **transfers of crypto-assets themselves are exempt from VAT (`PPN`)**, whereas platform/mining service fees remain assessed separately under VAT rules (`last_checked_date = 2026-12-11`).
- **Pre-Outreach Portal & Metadata Upgrades:**
  - Split top hero download buttons into frozen research release `v2.3.5` (`308` weeks → Zenodo `https://zenodo.org/records/24855725`) vs. rolling live CSV (`VN_DARU_Weekly_Index.csv`, `is_provisional` counted dynamically from data flags), restricted Schema.org `Dataset` `v2.3.5` distributions strictly to immutable 308-week assets, added an upfront 1-minute primer with concrete 2025 week contrast and interactive monthly trend chart before Methodology, standardized Vietnamese validation phrasing, added a `1200×630` Open Graph preview card (`docs/assets/og-preview.png`), moved *How to Cite* next to top downloads (removing unverified SSRN placeholders), and explicitly separated manual legal-ledger review dates (`2026-11-29` VN; `2026-12-11` ASEAN erratum) from automated weekly news timestamps.

## [v2.4.1-portal] — 2026-12-05 (Open Data Portal Peer-Review Audit & Public Errata)
- **Authors:** Huynh Tan Toi (*Agribank, Ho Chi Minh City*) & Tran Thi My Huong (*Banking University of Ho Chi Minh City*).
- **Data-Table Alignment & Public Corrections (Portal Layer Only; Archived `v2.3.5` CSVs Unchanged Except Curated Disclosure Notes):**
  - Corrected historical peak label from Resolution `05/2025/NQ-CP` to **Directive `05/CT-TTg` (`2025-03-03`, `VN_DARU = 950.48`)**; aligned the non-financial high-beta placebo row in the secondary 85-firm chart strictly with row 6 of `tab_v23_paper3_panel_bayes.csv` (`-0.0083`, `95% ETI [-0.0221, +0.0060]`, `P(β > 0) = 0.1273`); separated denominator statements in the 85-firm paid-in capital filter (`24/67 = 35.8%` across 3 sectors, including `3/28 = 10.7%` securities brokerages).
  - Verified primary corporate registration and media disclosures for `LPEX` and `SCEX`: *CTCP Sàn Giao dịch Tài sản mã hóa Lộc Phát Việt Nam (`LPEX`)* changed its registered name to *CTCP Sàn Giao dịch Tài sản mã hóa Sacom (`SCEX`)* on `2026-04-28`; clarified `LPB` and `STB` rows in `tab_b3_v22_firm_consortium_dossiers_85.csv` so neither listed bank is attributed direct parent/subsidiary equity ownership in `LPEX`/`SCEX` through `2026-11-29`.
  - Unified the 13-week pooled Jeffreys 95% credible interval (`[37.04, 105.54]` for `13W Mean = 68.42`, `n = 14`) via shared `scripts/vndaru_stats.py` across `build_portal_bundle.py`, `generate_weekly_report.py`, and static `docs/index.html`; synchronized static HTML `#revisionLogTable` (`4` right-edge centered-denominator weeks `is_provisional = 1`, `0` post-release appended weeks, exact SHA-256 `965a992b...`).
  - Added Zenodo Concept DOI (`10.5281/zenodo.24855724`) alongside Release `v2.3.5` DOI (`10.5281/zenodo.24855725`), aligned `@techreport`/APA citations with the submitted Paper 1A title (*"Measuring Digital-Asset Regulatory Uncertainty in Vietnam (VN-DARU): A News-Based Index and Evidence on Measurement Error"*), labeled USD parity conversions as illustrative conventional FX rates, removed legacy subjective ASEAN `1–25` risk scores / `2,469x` MiCA multiples, and added `CITATION.cff`, `DATA_DICTIONARY.md`, AI disclosure, and institutional disclaimers.

## [v2.3.5] — 2026-12-04 (Observed-Primary Series, Uniform Jeffreys 95% Bounds, AI-Assisted Review Provenance & Deviations Log)
- **Authors:** Huynh Tan Toi (*Agribank, Ho Chi Minh City*) & Tran Thi My Huong (*Banking University of Ho Chi Minh City*).
- **Observed-Primary `VN_DARU` (`Mean = 100.00`) & Uniform Jeffreys `Gamma(Y + 0.5)` 95% Credible Bounds:**
  - Sets primary `VN_DARU` strictly to the observed 10-outlet classified article rate (`Mean = 100.00`, `0.00` on zero-story weeks) with uniform Jeffreys `Gamma(Y + 0.5)` 95% credible bounds (`VN_DARU_ci95_lo`, `VN_DARU_ci95_hi`), while quarantining weakly identified free-`g` latent estimates in `VN_DARU_ME_experimental`.
- **Full Provenance of `N = 150` AI-Assisted Co-Author Review (`data/human_audit_v23/`, `docs/downloads/`):**
  - Archives `prefilled_150_ai_suggestions.csv`, `completed_human_150_adjudicated.csv`, itemized 19-row adjudication log `tab_v23_coauthor_19_adjudications.csv`, and 150-iteration leave-one-article-out `Se` table `tab_v23_loao_sensitivity_150.csv` (`Se = 0.213 [0.093, 0.427]`, `LOAO Se: 0.204–0.258`, `Precision = 0.555`, `g = 0.0700`; `N = 400` training-label reference in `tab_v23_oof_vs_llm_reference_400.csv`).
- **Sequential Pre-MCMC Deviations Log, Recall Sensitivity Matrix, Sitemap Completeness & Post-April 2026 Decomposition:**
  - Publishes `tab_v23_pre_analysis_deviations.csv` (`D1–D6`), `tab_v23_recall_prior_pooling_sensitivity.csv` (`[1.5%, 99.6%]` general; `[4.2%, 99.3%]` Econ/Law/Tech), `tab_v23_sitemap_coverage_vs_gdelt.csv` (`80.4%` `DARA`, `80.7%` `DARU`), `tab_v23_conditional_share_by_tier.csv`, and `tab_v23_post_apr2026_divergence.csv` (`1.95x` 10-outlet vs. `0.94x` disjoint GDELT across `N = 301` valid weeks).

## [v2.3.0] — 2026-12-03 (Pre-Registered Bayesian Measurement-Error & Hierarchical Partial-Pooling Release)
- **Authors:** Huynh Tan Toi (*Agribank, Ho Chi Minh City*) & Tran Thi My Huong (*Banking University of Ho Chi Minh City*).
- **Pre-Registered Bayesian Analysis Plan (`ANALYSIS_PLAN_v23_Bayes.md`):**
  - Committed all likelihoods, weakly informative priors, ROPE bounds (`±0.10 SD` primary, `±0.05 / ±0.20 SD` sensitivity; `[0.91, 1.10]` rate-ratio ROPE), decision wording rules, and MCMC convergence gates (`R-hat <= 1.01`, `ESS >= 400`, `0` divergences) prior to model estimation, archiving all NetCDF `InferenceData` posteriors in `outputs/posteriors/*.nc`.
- **Two-Phase `N = 150` Human Validation Protocol & Measurement-Error Count Index (`04b`, `08b`):**
  - Exported stratified two-phase blind coding workbooks (`60/60` `LLM DARU=1`, `50/109` `LLM DARA=1 & DARU=0`, `40/231` `LLM DARA=0`), removed the deprecated 200-iteration refit bootstrap (`tab_v22_end_to_end_bootstrap_200.csv` & `VN_DARU_e2e_ci95_*`), and propagated Beta posteriors on classifier sensitivity `Se` and false-positive rate `f` directly into weekly latent rates (`E[Y_t] = Se * lambda_t + f * C_t`, `method_version = "v2.3-bayes-me"`).
- **Beta-Binomial Recall Posteriors, Bayesian Change-Points & PSIS-LOO Diagnostics (`Paper 1A`):**
  - Unified the four-period recall audit at `600` live HTML pages (`475` out-of-filter + `125` in-filter across `30,550` child-sitemap URLs) with Jeffreys Beta-binomial posteriors (`P(Recall_2025H1 > Recall_2021) = 0.142`).
  - Estimated 0/1/2-break Negative-Binomial measurement-error change-point models (`BF_10 = 5.1e8`, June–November 2024 break interval explained by the 21 August 2024 Government Portal Tax/Digital-Asset Symposium and November 2024 NA session), simultaneous 16-instrument statutory step models, stacked Student-`t` Bitcoin models, and Student-`t` AR(1) portfolio models with PSIS-LOO Pareto-`k` diagnostics.
- **Bayesian Mundlak Panels, 2021–2026 Firm-Trend Charter Event Study & Eight-Schools Pooling (`Paper 3`):**
  - Re-estimated the 85-firm panel via crossed random-effects `(1|ticker) + (1|week)` Student-`t` Mundlak models (`lic_x_exp` and continuous `lic_x_cont_eq`), firm-specific linear-trend `(1 + t | ticker)` charter-capital event studies across all years `2021–2026`, exploratory 27-bank hierarchical models, Eight-Schools partial pooling, a 48-specification Laplace/NUTS curve, and hierarchical daily HAR-RV-X event models.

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

## [Automated Monday Observed Append v2.3.5] — 2026-12-19
- Appended `2` completed ISO week(s) (`2026-11-30` to `2026-12-07`) into one-sided observed columns only (`VN_DARU` centered historical and `VN_DARU_ME_experimental` left `NaN` pending periodic full-sample re-estimation).
- Latest `VN_DARU_Realtime_OneSided` = `0.00` (100 prose-free candidate URLs added to live manifest).
