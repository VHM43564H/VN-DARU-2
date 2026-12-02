# VN-DARU / ASEAN-DARU — Open Data Observatory & Reproducible Pipeline (v2.2.0)

[![License: CC BY 4.0](https://img.shields.io/badge/License-CC_BY_4.0-blue.svg)](https://creativecommons.org/licenses/by/4.0/)
[![Update Schedule](https://img.shields.io/badge/Auto--Update-Every_Monday_08%3A00_ICT-0f766e.svg)](.github/workflows/weekly_update.yml)
[![Coverage](https://img.shields.io/badge/Coverage-2021--2026_(308_Complete_Weeks)-1d4ed8.svg)](docs/downloads/VN_DARU_Weekly_Index.csv)

**VN-DARU (Vietnam Digital-Asset Regulatory Uncertainty Index, Release v2.2.0)** is an open, construct-validated weekly and monthly dataset measuring domestic digital-asset policy uncertainty (`VN_DARU`, strict `D × R × U` with 95% bootstrap confidence intervals), domestic regulatory attention (`VN_DARA`), licensing news excluding articles naming sample firms (`SUB_licensing_Exo`), and statutory sub-indices across Vietnam's 2021–2026 legal transition (`N = 308` complete ISO weeks; `N = 71` calendar months).

- **Authors:** **Huynh Tan Toi** (*Agribank, Ho Chi Minh City*) & **Tran Thi My Huong** (*Faculty of Economic Law, Banking University of Ho Chi Minh City* — Corresponding Author: `Huongttm@hub.edu.vn`)
- **Live Interactive Observatory (VI / EN):** [`https://vhm43564h.github.io/VN-DARU-2/`](https://vhm43564h.github.io/VN-DARU-2/)
- **Bilingual Policy Brief (Issue No. 01 — v2.2, 2-Page PDF):** [`docs/downloads/VN_DARU_Policy_Brief_Issue01_2026H2.pdf`](docs/downloads/VN_DARU_Policy_Brief_Issue01_2026H2.pdf)
- **Formal Annotation Codebook (v2.2):** [`prompts/CODEBOOK_VN_DARU_v2_2.md`](prompts/CODEBOOK_VN_DARU_v2_2.md)
- **Full Pipeline Replication Guide:** [`README_REPRODUCE.md`](README_REPRODUCE.md)

---

## Key Methodological Features (Release v2.2.0)

| Component | Specification & Validation Result |
|---|---|
| **Dual-Archive Infrastructure** | `3,573,983` XML sitemap entries across a selected panel of 10 national Vietnamese outlets (`2021-01-04` to `2026-11-23`, 308 complete weeks) + `13,772,017` Vietnamese GDELT v2 GKG records (`24,765` supplemental candidate URLs). |
| **Construct Separation & Hierarchy** | Enforces strict post-prediction hierarchy `DARU ⊆ DARA \ CrimeOnly` (`0` violations across `38,089` candidate URLs), separating unresolved domestic policy uncertainty (`VN_DARU`) from regulatory attention (`VN_DARA`) and general media attention (`VN_DAAI`). |
| **Leak-Free Calibrated Multi-Task ML** | Evaluated on an `N = 400` codebook-annotated pool (`240` representative + `160` rare-class oversample) via nested story-grouped `GroupKFold` CV (TF-IDF fit inside every fold), Platt sigmoid calibration, and leak-free `2021–2024 → 2025–2026` out-of-time validation. |
| **Pooled-Rate Headline & Live One-Sided Rule** | Primary `VN_DARU` (`Mean = 100`) uses pooled physical story rates per `10,000` stabilized articles (avoiding sparse-outlet weight inflation), paired with an operational one-sided 13-week rolling median (`shift(1)`), `is_provisional` flags on the trailing 4 weeks, `1,000`-draw weekly bootstrap CIs, and a `200`-iteration full end-to-end story-cluster classifier-refit bootstrap. |
| **Domain-Matched External & Legal Benchmarks** | Validated against a strictly domain-matched disjoint non-10-outlet GDELT panel (using identical balanced domains in numerator and denominator), all `126` 5-vs-5 split-half partitions, non-financial 7-outlet subsets, and a media-independent **19-question official statutory ledger** across `16` legal instruments through November 2026 (including Circulars `15`, `32`, `41/2026/TT-BTC` and Decree `284/2026/ND-CP`). |

---

## Public Files in `docs/downloads/`

- `VN_DARU_Weekly_Index.csv` / `VN_DARU_v22_Weekly_308wks.csv` (`308` complete ISO weeks)
- `VN_DARU_v22_Monthly_2021_2026.csv` (`71` calendar months aggregated directly from article `pub_date`)
- `VN_DARU_10Papers_Panel.csv` / `VN_DARU_v22_10Papers_Panel_308wks.csv` (`308` weeks across all 10 selected national outlets)
- `VN_DARU_Article_Manifest_Public.csv` / `VN_DARU_v22_Article_Manifest_Public.csv` (`38,089` candidate URLs; zero copyrighted newspaper prose)
- `workbook_400_public_sanitized.csv` (`400`-article verification workbook; zero copyrighted prose)
- `tab_licensing_open_questions_ledger.csv` (`19`-question official statutory ledger) & `tab_statutory_calendar_official.csv` (`16` official instruments)
- `tab_b3_v22_firm_consortium_dossiers_85.csv` (`85`-firm pre-event `2024Q3` exposure & consortium dossiers)
- `VN_DARU_Metadata.json` (automated byte-length and SHA-256 digests enforced by `.gitattributes` and GitHub Actions CI)

---

## How to Cite the Open Dataset

> Huynh, T. T., & Tran, T. M. H. (2026). *VN-DARU: Vietnam Digital-Asset Regulatory Uncertainty Index and Statutory Sub-Indices (Open Dataset v2.2.0)* [Data set]. GitHub / VN-DARU Open Data Observatory. https://github.com/VHM43564H/VN-DARU-2
