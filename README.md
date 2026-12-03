# VN-DARU / ASEAN-DARU — Open Data Observatory & Pre-Registered Bayesian Pipeline (v2.3.1)

[![License: CC BY 4.0](https://img.shields.io/badge/License-CC_BY_4.0-blue.svg)](https://creativecommons.org/licenses/by/4.0/)
[![Update Schedule](https://img.shields.io/badge/Auto--Update-Every_Monday_08%3A00_ICT-0f766e.svg)](.github/workflows/weekly_update.yml)
[![Coverage](https://img.shields.io/badge/Coverage-2021--2026_(308_Complete_Weeks)-1d4ed8.svg)](docs/downloads/VN_DARU_Weekly_Index.csv)

**VN-DARU (Vietnam Digital-Asset Regulatory Uncertainty Index, Release v2.3.1)** is an open, construct-validated weekly and monthly dataset measuring domestic digital-asset policy uncertainty (`VN_DARU`, Bayesian posterior median normalized to exact `Mean = 100.00` alongside `VN_DARU_raw_pooled` observed pooled physical rates and 95% equal-tailed credible intervals), domestic regulatory attention (`VN_DARA`), licensing news excluding articles naming sample firms (`SUB_licensing_Exo` / `SUB_licensing_Exo_ME`), and statutory sub-indices across Vietnam's 2021–2026 legal transition (`N = 308` complete ISO weeks; `N = 71` calendar months).

- **Authors:** **Huynh Tan Toi** (*Agribank, Ho Chi Minh City*) & **Tran Thi My Huong** (*Faculty of Economic Law, Banking University of Ho Chi Minh City* — Corresponding Author: `Huongttm@hub.edu.vn`)
- **Pre-Registered Bayesian Analysis Plan:** [`ANALYSIS_PLAN_v23_Bayes.md`](ANALYSIS_PLAN_v23_Bayes.md)
- **Live Interactive Observatory (VI / EN):** [`https://vhm43564h.github.io/VN-DARU-2/`](https://vhm43564h.github.io/VN-DARU-2/)
- **Bilingual Policy Brief (Issue No. 01 — v2.3.1, 2-Page PDF):** [`docs/downloads/VN_DARU_Policy_Brief_Issue01_2026H2.pdf`](docs/downloads/VN_DARU_Policy_Brief_Issue01_2026H2.pdf)
- **Formal Annotation Codebook (v2.2/v2.3):** [`prompts/CODEBOOK_VN_DARU_v2_2.md`](prompts/CODEBOOK_VN_DARU_v2_2.md)
- **Posterior NetCDF Archive (`InferenceData`):** [`outputs/posteriors/`](outputs/posteriors/)
- **Full Pipeline Replication Guide:** [`README_REPRODUCE.md`](README_REPRODUCE.md)

---

## Key Methodological Features (Release v2.3.1)

| Component | Specification & Validation Result |
|---|---|
| **Dual-Archive Infrastructure** | `3,573,983` XML sitemap entries across a selected panel of 10 national Vietnamese outlets (`2021-01-04` to `2026-11-23`, 308 complete weeks; `13,324` candidate URLs / `12,898` deduplicated candidate stories `C_t`) + `13,772,017` Vietnamese GDELT v2 GKG records (`24,765` supplemental candidate URLs). |
| **Construct Separation & Hierarchy** | Enforces strict post-prediction hierarchy `DARU ⊆ DARA \ CrimeOnly` (`0` violations across `38,089` candidate URLs), separating unresolved domestic policy uncertainty (`VN_DARU`, `463` stories) from regulatory attention (`VN_DARA`, `2,943` stories; `r = 0.642`) and general media attention (`VN_DAAI`). |
| **Classifier Evaluation & Human Protocol** | Trained on `N = 400` codebook-guided LLM labels under leak-free nested story-grouped CV and Platt calibration; evaluated out-of-fold against held-out LLM codebook labels on the 10-outlet stream (`Precision = 0.605`, `Se = 0.405`, `f = 0.0142` per candidate, `E[FP] = 183.8 < 463` with zero rescaling), with a two-phase stratified `N = 150` blind human coding protocol prepared prior to journal submission. |
| **Bayesian Count & MESensitivity Suite** | Uses observed-count Negative-Binomial change-point models (`3.61`-fold step across `2024`, `95% ETI [2.68, 4.89]`) alongside a 20% / 40% / 60% false-positive share sensitivity grid (`E[Y_t] = Se · λ_t + f · C_t`), 9-outlet leave-out `BaoChinhPhu` sensitivity, simultaneous 16-instrument statutory steps, PSIS-LOO Pareto-`k` diagnostics, and full `.nc` posterior archives (`outputs/posteriors/*.nc`). |
| **Recall Audits & External Benchmarks** | Validated via targeted Economics/Law/Tech section recall (`54.9%` Jeffreys primary-topic median; `0/300` out-of-filter primary-topic misses across `438` pages), 10-outlet GDELT capture–recapture (`80.4%` `VN-DARA`, `80.7%` `VN-DARU`), domain-matched disjoint GDELT (`r = 0.702` weekly, `r = 0.885` monthly), and a media-independent **19-question statutory ledger** (`r = 0.716` monthly). |

---

## How to Cite the Open Dataset

> Huynh, T. T., & Tran, T. M. H. (2026). *VN-DARU: Vietnam Digital-Asset Regulatory Uncertainty Index and Statutory Sub-Indices (Open Dataset v2.3.1)* [Data set]. GitHub / VN-DARU Open Data Observatory. https://github.com/VHM43564H/VN-DARU-2
