# VN-DARU / ASEAN-DARU — Open Data Observatory & Pre-Registered Bayesian Pipeline (v2.3.0)

[![License: CC BY 4.0](https://img.shields.io/badge/License-CC_BY_4.0-blue.svg)](https://creativecommons.org/licenses/by/4.0/)
[![Update Schedule](https://img.shields.io/badge/Auto--Update-Every_Monday_08%3A00_ICT-0f766e.svg)](.github/workflows/weekly_update.yml)
[![Coverage](https://img.shields.io/badge/Coverage-2021--2026_(308_Complete_Weeks)-1d4ed8.svg)](docs/downloads/VN_DARU_Weekly_Index.csv)

**VN-DARU (Vietnam Digital-Asset Regulatory Uncertainty Index, Release v2.3.0)** is an open, construct-validated weekly and monthly dataset measuring domestic digital-asset policy uncertainty (`VN_DARU`, Bayesian measurement-error-adjusted latent story rate `Mean = 100` with 95% equal-tailed credible intervals), domestic regulatory attention (`VN_DARA`), licensing news excluding articles naming sample firms (`SUB_licensing_Exo_ME` / `SUB_licensing_Exo`), and statutory sub-indices across Vietnam's 2021–2026 legal transition (`N = 308` complete ISO weeks; `N = 71` calendar months).

- **Authors:** **Huynh Tan Toi** (*Agribank, Ho Chi Minh City*) & **Tran Thi My Huong** (*Faculty of Economic Law, Banking University of Ho Chi Minh City* — Corresponding Author: `Huongttm@hub.edu.vn`)
- **Pre-Registered Bayesian Analysis Plan:** [`ANALYSIS_PLAN_v23_Bayes.md`](ANALYSIS_PLAN_v23_Bayes.md)
- **Live Interactive Observatory (VI / EN):** [`https://vhm43564h.github.io/VN-DARU-2/`](https://vhm43564h.github.io/VN-DARU-2/)
- **Bilingual Policy Brief (Issue No. 01 — v2.3, 2-Page PDF):** [`docs/downloads/VN_DARU_Policy_Brief_Issue01_2026H2.pdf`](docs/downloads/VN_DARU_Policy_Brief_Issue01_2026H2.pdf)
- **Formal Annotation Codebook (v2.2/v2.3):** [`prompts/CODEBOOK_VN_DARU_v2_2.md`](prompts/CODEBOOK_VN_DARU_v2_2.md)
- **Posterior NetCDF Archive (`InferenceData`):** [`outputs/posteriors/`](outputs/posteriors/)
- **Full Pipeline Replication Guide:** [`README_REPRODUCE.md`](README_REPRODUCE.md)

---

## Key Methodological Features (Release v2.3.0)

| Component | Specification & Validation Result |
|---|---|
| **Dual-Archive Infrastructure** | `3,573,983` XML sitemap entries across a selected panel of 10 national Vietnamese outlets (`2021-01-04` to `2026-11-23`, 308 complete weeks) + `13,772,017` Vietnamese GDELT v2 GKG records (`24,765` supplemental candidate URLs). |
| **Construct Separation & Hierarchy** | Enforces strict post-prediction hierarchy `DARU ⊆ DARA \ CrimeOnly` (`0` violations across `38,089` candidate URLs), separating unresolved domestic policy uncertainty (`VN_DARU`) from regulatory attention (`VN_DARA`) and general media attention (`VN_DAAI`). |
| **LLM Training + Two-Phase Human Validation** | Trained on `N = 400` codebook-guided LLM labels (`240` representative + `160` rare-class oversample) under leak-free nested story-grouped CV and Platt calibration, paired with a two-phase stratified `N = 150` validation design (`60/60`, `50/109`, `40/231`) producing Beta priors on sensitivity (`Se`) and false-positive rate (`fpr`). |
| **Bayesian Measurement-Error Propagation** | Models weekly counts in a Negative-Binomial / AR(1) measurement-error framework (`E[Y_t] = Se · λ_t + fpr · C_t`), propagating classifier error directly into latent `VN_DARU` (`Mean = 100`), 95% equal-tailed credible intervals, Bayesian 0/1/2-break dating, PSIS-LOO Pareto-`k` diagnostics, and 85-firm Mundlak/partial-pooling models (`outputs/posteriors/*.nc`). |
| **Domain-Matched External & Legal Benchmarks** | Validated against a strictly domain-matched disjoint non-10-outlet GDELT panel (`r = 0.70` weekly, `0.89` monthly), Beta-binomial recall posteriors across `600` audited HTML pages, and a media-independent **19-question official statutory ledger** across `16` legal instruments through November 2026. |

---

## How to Cite the Open Dataset

> Huynh, T. T., & Tran, T. M. H. (2026). *VN-DARU: Vietnam Digital-Asset Regulatory Uncertainty Index and Statutory Sub-Indices (Open Dataset v2.3.0)* [Data set]. GitHub / VN-DARU Open Data Observatory. https://github.com/VHM43564H/VN-DARU-2
