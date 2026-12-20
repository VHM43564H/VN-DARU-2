# VN-DARU v2.3.5 — Column Data Dictionary & Third-Party Provenance (English Edition)

- **Dataset Title:** *VN-DARU and VN-DARA: Weekly and Monthly Indices of Digital-Asset Regulatory Uncertainty and Regulatory Attention in Vietnam, 2021–2026*
- **Frozen Release Version:** `2.3.5` (`308` complete ISO weeks, first week starting `2021-01-04`, final week `2026-11-23` to `2026-11-29`)
- **Release DOI (`v2.3.5`):** `https://doi.org/10.5281/zenodo.24855725`
- **Concept DOI (resolves to latest version):** `https://doi.org/10.5281/zenodo.24855724`
- **Authors:** Huynh Tan Toi (*Agribank, Ho Chi Minh City*; ORCID: `0009-0008-2542-6645`) & Tran Thi My Huong (*Faculty of Economic Law, Banking University of Ho Chi Minh City*; ORCID: `0009-0000-8579-680X`)

---

## 0. `VN_DARU_Weekly_Simple.csv` (reader file)
One row per week, one score column, no blank scores. The plain average of the last 13 `diem_vn_daru` values equals the homepage figure.

| Column | Meaning |
|---|---|
| `tuan_bat_dau`, `tuan_ket_thuc` | Week start (Monday) and end (Sunday) |
| `diem_vn_daru` | Weekly score (100 = mean of the 308 baseline weeks); baseline weeks use `VN_DARU`, later weeks `VN_DARU_Realtime_OneSided` |
| `trung_binh_13_tuan` | Trailing 13-week mean; blank for the first 12 weeks |
| `so_bai_chinh_sach`, `so_bai_neu_diem_chua_ro` | Policy articles and articles raising unresolved points, as classified by the model |
| `tam_tinh` | 1 if provisional |

## 1. `VN_DARU_Weekly_Index.csv` (Release Alias: `VN_DARU_v23_Weekly_308wks.csv`)
Weekly ISO time series (Monday through Sunday), covering `308` frozen historical weeks (`2021-01-04` to `2026-11-29`) plus any post-release Monday real-time extensions. Missing values are encoded as `NaN` (empty cells in CSV).

| Column Name | Unit / Scale | Definition & Formula | Missing Values |
|---|---|---|---|
| `week` | `YYYY-MM-DD` | ISO week start date (Monday; e.g., `2026-11-23` covers `2026-11-23` through `2026-11-29`). | None |
| `VN_DARU` | Index (`Mean = 100`) | **Primary series (observed):** Rate of deduplicated domestic articles classified as reflecting regulatory uncertainty (`n_daru_stories / tot_10papers_stab`), scaled so the 308-week baseline mean equals `100.00`. | `NaN` on appended weeks beyond week 308 |
| `VN_DARU_ci95_lo`, `VN_DARU_ci95_hi` | Index (`Mean = 100`) | Lower and upper bounds of the **95% Jeffreys posterior interval** (`Gamma(Y + 0.5, scale = 1)` posterior derived under the improper Jeffreys prior `Gamma(0.5, 0)` on observed weekly Poisson counts; zero-clipped lower-bound convention `lo = 0.00` when `Y = 0`). | `NaN` on appended weeks |
| `VN_DARU_Realtime_OneSided` | Index (`Mean = 100` historical scale) | Observed uncertainty rate computed over the backward-looking one-sided 13-week rolling-median denominator (`tot_10papers_onesided`), used for provisional Monday extensions so frozen weeks never shift. | None |
| `VN_DARA` | Index (`Mean = 100`) | Domestic digital-asset regulatory-attention index (rate of domestic policy/legal coverage `n_dara_stories` regardless of uncertainty, normalized to `Mean = 100.00`). | `NaN` on appended weeks |
| `n_daru_stories` | Article count (`n`) | Weekly count of deduplicated candidate stories across the 10 national newspapers classified as domestic regulatory uncertainty (`DARU`). | None |
| `n_dara_stories` | Article count (`n`) | Weekly count of deduplicated candidate stories across the 10 national newspapers classified as domestic regulatory attention (`DARA`). | None |
| `n_foreign_stories` | Article count (`n`) | Weekly count of stories covering foreign digital-asset regulation or markets across the 10 national newspapers (excluded by construction from `VN_DARU`). | None |
| `tot_10papers_stab` | Article count | Centered stabilized denominator: sum across the 10 national newspapers of each outlet's centered 13-week rolling median (`±6` weeks) of raw XML sitemap entries. | `NaN` on appended weeks |
| `tot_10papers_onesided` | Article count | One-sided stabilized denominator: sum across the 10 national newspapers of each outlet's trailing 13-week rolling median of raw XML sitemap entries. | None |
| `SUB_licensing_Exo` | Index (`Mean = 100`) | Licensing and sandbox regulatory uncertainty sub-index (`Lic-Excl`), excluding any article naming one or more of the 85 sample listed firms. | None |
| `SUB_aml_fatf` | Index (`Mean = 100`) | Anti-money laundering (AML/FATF), compliance, and supervisory enforcement sub-index. | None |
| `SUB_tax_accounting` | Index (`Mean = 100`) | Digital-asset taxation and accounting sub-index (monthly or quarterly aggregation recommended due to weekly sparsity). | None |
| `SUB_property_payment` | Index (`Mean = 100`) | Civil property-rights status and payment-prohibition sub-index (monthly or quarterly aggregation recommended). | None |
| `GDELT_Excl10_DARU` | Index (`Mean = 100`) | Domain-matched external archive series across 47 non-panel Vietnamese news domains in GDELT, scored using the **same text classifier** (evaluates archive coverage, not independent classifier accuracy). | `NaN` in 7 GDELT drop weeks |
| `open_questions_total` | Count (`0–19`) | Number of unresolved (`OPEN`) legal questions active during the week in the 19-question statutory ledger (`tab_licensing_open_questions_ledger.csv`). | None |
| `VN_DARU_ME_experimental` | Auxiliary index | Experimental measurement-error-adjusted series under weakly identified free-`g` aggregate count priors (**quarantined for methodological research; do not use as primary series**). | `NaN` on appended weeks |
| `is_provisional` | Binary flag `0/1` | `0` = weeks with complete symmetric `±6`-week centered denominators (`304` weeks from `2021-01-04` to `2026-10-26`); `1` = right-edge boundary weeks (`4` weeks in November 2026) or Monday real-time extensions. | None |

---

## 2. `VN_DARU_10Papers_Panel.csv`
Outlet-by-week count panel (`308` ISO weeks × `10` national Vietnamese newspapers: `BaoChinhPhu`, `NhanDan`, `CafeF`, `VnEconomy`, `TinNhanhCK`, `TuoiTre`, `ThanhNien`, `DanTri`, `VietNamNet`, `VTV`):
- `tot_raw_<Code>`: Weekly count of raw XML sitemap article URLs for outlet `<Code>`.
- `dara_<Code>`: Weekly count of classified domestic regulatory-attention stories (`VN-DARA`).
- `daru_<Code>`: Weekly count of classified domestic regulatory-uncertainty stories (`VN-DARU`).

---

## 3. `VN_DARU_Article_Manifest_Public.csv`
Copyright-safe manifest of `38,089` candidate URLs (`26` columns) containing **zero copyrighted newspaper headlines, leads, or article body text** (`title`, `lead`, and `body` columns are stripped prior to export):
- `pub_date`, `week`, `in_sitemap_10`, `sitemap_paper`, `domain`, `url`, `content_tier` (`full_body` or `title_lead`), `is_unique_paper_story_week`, `mentions_sample_firm`.
- `prob_1_is_reg` .. `pred_6_crime_only`: Out-of-fold Platt-calibrated probabilities (`0–1`) and hierarchical binary predictions (`0/1`) across all multi-task classification heads.

---

## 4. `tab_licensing_open_questions_ledger.csv` & `VN_DARU_v23_Statutory_Ledger_19_Frozen.csv`
Media-independent tracker of `19` atomic digital-asset legal questions across `16` official Vietnamese statutory instruments (`2021–2026`). The immutable DOI-linked `v2.3.5` release snapshot (`2026-11-29`) is preserved in `VN_DARU_v23_Statutory_Ledger_19_Frozen.csv`, separated from the ongoing approved tracking file `tab_licensing_open_questions_ledger.csv`:
- `question_id`, `sub_question`, `pillar`, `affected_actor`, `open_date`, `open_source`, `resolved_date`, `resolved_doc_clause`, `effective_date`, `scope_note`, `adjudicated_status` (`RESOLVED` = 12 codified items; `OPEN` = 7 operational items as of `2026-11-29`).

---

## 5. Ongoing Research & Pilot Comparative Tables (Separate from Core `VN-DARU` Release)
1. **`tab_b3_v22_firm_consortium_dossiers_85_EN.csv`** (English edition; Vietnamese edition: `tab_b3_v22_firm_consortium_dossiers_85.csv`):
   - Reports summary pre-event `2024Q3` Vietnamese Accounting Standards (VAS) balance-sheet indicators (`eq_2024q3_bn`, `charter_2024q3_bn`, `assets_2024q3_bn`, `trailing_profit_2024q3_bn`, in billion VND, with statutory filing dates `public_date_2024q3`) and dated public disclosures (`verified_pilot_consortium_note`) for 85 listed Vietnamese corporations (`27` commercial banks, `28` securities brokerages, `12` ICT/tech firms, and `18` matched non-financial controls).
   - **Third-Party Data Provenance & Licensing Boundary:** Summary `2024Q3` VAS financial figures were retrieved from public corporate financial filings via the public interfaces of *Vietcap IQ-Insight* and *Simplize* on `2026-12-01`. These summary variables are provided strictly for academic replication; underlying third-party financial statement data remain subject to original provider terms and are **excluded from CC-BY 4.0 relicensing**.
2. **`tab_asean_eu_capital_and_custody_comparison.csv`, `tab_asean_daru_harmonized_ledger_36.csv`, `tab_asean_verified_enforcement_events.csv`, `asean_daru_weekly_backlog_308w.csv`** (Pilot Comparative ASEAN Legal Ledger):
   - Manually compiled by Huynh Tan Toi and Tran Thi My Huong from primary statutes, regulatory circulars, and public enforcement or judicial records across 6 ASEAN jurisdictions and EU MiCA (last checked `2026-12-05`). These files constitute a descriptive legal ledger, **not** a news-based uncertainty index. USD parity figures use illustrative conventional FX rates (`1 USD = 25,000 VND; 1 EUR = 1.08 USD; 1 SGD = 0.745 USD; 1 THB = 0.029 USD; 1 PHP = 0.0172 USD; 1 IDR = 0.000063 USD; 1 MYR = 0.226 USD`) rather than official market spot rates.
3. **`VN_DARU_b3_cleaned_licensing_308wks.csv` & `tab_b3_v23_pre_analysis_deviations.csv`** (Dictionary-Repaired 308-Week Licensing Series & Micro-Branch Pre-Analysis Deviations Log `v2.3.6`):
   - `VN_DARU_b3_cleaned_licensing_308wks.csv`: 308-week licensing coverage series disambiguating Ho Chi Minh City (`TP.HCM`) and HOSE references from brokerage ticker `HCM` while excluding full-body mentions of all 85 sample firms and affiliated exchange SPVs (`588` stories retained; `r = 0.991` with `SUB_licensing_Exo`).
   - `tab_b3_v23_pre_analysis_deviations.csv`: Itemized log of post-plan refinements relative to the pre-MCMC Bayesian analysis plan (`c37f078`) for the 85-firm micro-econometric branch (replication scripts in `src_reproduce/branch3_micro/`).

---

## 6. GDELT Project Attribution
Cross-archive comparison variables (`GDELT_Excl10_DARU`) use URL metadata from **The GDELT Project** (*Global Knowledge Graph*, BigQuery table `gdelt-bq.gdeltv2.gkg_partitioned`, queried for Vietnamese news domains covering `2021-01-04` through `2026-11-29`, last retrieved `2026-12-02`):
> Leetaru, K., & Schrodt, P. A. (2013). GDELT: Global data on events, location, and tone, 1979–2012. *ISA Annual Convention*, 2(4), 1–49. https://www.gdeltproject.org/

---

## 7. Disclaimer
The views expressed in this documentation and portal are the authors' own and do not represent Agribank or the Banking University of Ho Chi Minh City. Nothing in this repository constitutes investment or legal advice or a recommendation to buy or sell any security. Data and automated reports are provided as is and may contain errors. Company information is compiled strictly from public disclosures as of the dates stated.
