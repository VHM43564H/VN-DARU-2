# VN-DARU / ASEAN-DARU — Open Data Observatory & Reproducible Pipeline (v2.1.0)

[![License: CC BY 4.0](https://img.shields.io/badge/License-CC_BY_4.0-blue.svg)](https://creativecommons.org/licenses/by/4.0/)
[![Update Schedule](https://img.shields.io/badge/Auto--Update-Every_Monday_08%3A00_ICT-0f766e.svg)](.github/workflows/weekly_update.yml)
[![Coverage](https://img.shields.io/badge/Coverage-2021--2026_(308_Complete_Weeks)-1d4ed8.svg)](docs/downloads/VN_DARU_Weekly_Index.csv)

**VN-DARU (Vietnam Digital-Asset Regulatory Uncertainty Index, Release v2.1.0)** is an open, construct-validated weekly dataset measuring domestic digital-asset policy uncertainty (`VN_DARU`, strict `D × R × U` with 95% bootstrap bands), domestic regulatory attention (`VN_DARA`), firm-purged exogenous licensing indicators (`SUB_licensing_Exo`), and statutory sub-indices across Vietnam's 2021–2026 legal transition (`N = 308` complete ISO weeks; `N = 71` months).

- **Authors:** **Huynh Tan Toi** (*Agribank, Ho Chi Minh City*) & **Tran Thi My Huong** (*Faculty of Economic Law, Banking University of Ho Chi Minh City* — Corresponding Author: `Huongttm@hub.edu.vn`)
- **Live Interactive Observatory (VI / EN):** [`https://vhm43564h.github.io/VN-DARU-2/`](https://vhm43564h.github.io/VN-DARU-2/)
- **Bilingual Executive Policy Brief (Issue No. 01 — v2.1, 2-Page PDF):** [`docs/downloads/VN_DARU_Policy_Brief_Issue01_2026H2.pdf`](docs/downloads/VN_DARU_Policy_Brief_Issue01_2026H2.pdf)
- **Formal Annotation Codebook:** [`prompts/CODEBOOK_VN_DARU_v2_1.md`](prompts/CODEBOOK_VN_DARU_v2_1.md)

---

## Key Methodological Features (Release v2.1.0)

| Component | Specification & Validation Result |
|---|---|
| **Dual-Archive Infrastructure** | `3,578,216` historical XML sitemap URLs across 10 national newspapers (stabilized via 13-week rolling-median denominators) + `14,257,610` Vietnamese GDELT BigQuery records. |
| **Construct Separation** | Separates strict domestic policy uncertainty **`VN_DARU`** (`D × R × U`, excluding retail crime blotters) from regulatory attention **`VN_DARA`** (`D × R`) and general attention **`VN_DAAI`**. |
| **Calibrated Multi-Task ML** | 5-fold story-grouped nested CV (`GroupKFold`) + 2025–2026 temporal out-of-time testing (`VN-DARA OOT AUC = 0.912`; `VN-DARU OOT AUC = 0.817`; `Licensing OOT AUC = 0.918`). |
| **Shrinkage & Bootstrap CIs** | Empirical-Bayes outlet variance shrinkage (`κ₀ = 50`) + `1,000`-draw Poisson × Bernoulli probability bootstrap 95% confidence intervals. |
| **Independent Benchmarks** | Strictly disjoint non-10-paper balanced GDELT (`r = 0.812` weekly, `r = 0.901` monthly; zero shared domains, zero splicing), 126 split-half partitions (`0.756`), and 14-question official statutory ledger (`r = 0.673` monthly). |

---

## Public Files in `docs/downloads/`

- `VN_DARU_Weekly_Index.csv` / `VN_DARU_v21_Weekly_308wks.csv` (`308 rows × 69 cols`)
- `VN_DARU_v21_Monthly_2021_2026.csv` (`71 rows × 10 cols`)
- `VN_DARU_10Papers_Panel.csv` / `VN_DARU_v21_10Papers_Panel_308wks.csv` (`308 rows × 43 cols`)
- `VN_DARU_Article_Manifest_Public.csv` / `VN_DARU_v21_Article_Manifest_Public.csv` (`38,089 rows × 25 cols`, copyright-safe URL manifest with calibrated probabilities and 64-bit SHA-256 title digests)
- `tab_licensing_open_questions_ledger.csv` (14-question media-independent official statutory ledger)
- `VN_DARU_Metadata.json` (SHA-256 file checksums and scaling parameters)

---

## How to Cite the Open Dataset

> Huynh, T. T., & Tran, T. M. H. (2026). *VN-DARU: Vietnam Digital-Asset Regulatory Uncertainty Index and Statutory Sub-Indices (Open Dataset v2.1.0)* [Data set]. GitHub / VN-DARU Open Data Observatory. https://github.com/VHM43564H/VN-DARU-2
