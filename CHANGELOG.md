# Changelog — VN-DARU / ASEAN-DARU Open Data Ecosystem

All notable data releases, methodological upgrades, and automated weekly updates to the **VN-DARU** (Vietnam Digital-Asset Regulatory Uncertainty Index) dataset and portal (`https://vndaru.org`) are documented in this file.

---

## [v2.0.0] — 2026-12-02 (Multi-Archive Big Data Baseline Freeze)
- **Authors:** Huynh Tan Toi (Agribank) & Tran Thi My Huong (Banking University of Ho Chi Minh City).
- **Coverage:** `309` continuous ISO Monday–Sunday weeks (`2021-01-04` to `2026-11-30`), `0` missing (`NaN`) cells across all public files.
- **Dual-Archive Infrastructure:**
  - **10 Flagship National Newspaper XML Sitemaps:** `3,578,216` total published articles indexed across *Báo Chính phủ*, *Nhân Dân*, *CafeF*, *VnEconomy*, *Tin Nhanh Chứng Khoán*, *Tuổi Trẻ*, *Thanh Niên*, *Dân Trí*, *VietNamNet*, and *VTV News* (eliminating the 5-week June 2025 GDELT outage).
  - **Nationwide GDELT BigQuery Ecosystem:** `14,257,610` Vietnamese-language articles across `165` distinct news domains.
- **Full-Text ML & Jurisdictional Calibration:**
  - Extracted clean `<article>` bodies stripping HTML sidebar price tickers; calibrated supervised TF-IDF + structural-lexicon logistic ensemble against `N = 240` strictly blind gold annotations (`5-fold ROC-AUC = 0.9354`, `Cohen's kappa = 0.6436`), removing `36.4%` imported foreign-news leakage (`SEC`, `MiCA`, foreign ETFs).
- **Published Series (`29` Weekly Columns):**
  - Headline indices: `VN_DARU_BBD` (`Mean = 100`), `VN_DARU_BBD_ucry` (`100 ± 1 SD`), `VN_DARU_PolicyPure` (excluding standalone criminal scam reports), `VN_DARU_Nationwide` (165-domain ecosystem), and `VN_DAAI_attention` (media attention).
  - Four statutory sub-indices: `SUB_licensing_sandbox`, `SUB_aml_fatf`, `SUB_tax_accounting`, `SUB_property_payment`.
- **Automated Monday Cron Pipeline Enabled:** Configured `.github/workflows/weekly_update.yml` to harvest incremental weekly sitemaps every Monday at `08:00 ICT` (`01:00 UTC`), score new articles with frozen BBD scaling constants, verify SHA-256 checksums, and redeploy GitHub Pages.
- **Policy Brief Released:** *VN-DARU Policy Brief — Issue No. 01 (H2 2026, Bilingual VI–EN)* published in `briefs/Issue01_2026H2/` and `docs/downloads/`.
