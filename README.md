# VN-DARU / ASEAN-DARU — Open Data Observatory & Pre-Registered Bayesian Pipeline (v2.3.3)

[![License: CC BY 4.0](https://img.shields.io/badge/License-CC_BY_4.0-blue.svg)](https://creativecommons.org/licenses/by/4.0/)
[![Update Workflow](https://img.shields.io/badge/Updates-Manual_Observed_Append_%2B_Periodic_Release-0f766e.svg)](.github/workflows/weekly_update.yml)
[![Coverage](https://img.shields.io/badge/Coverage-2021--2026_(308_Complete_Weeks)-1d4ed8.svg)](docs/downloads/VN_DARU_Weekly_Index.csv)

**VN-DARU (Vietnam Digital-Asset Regulatory Uncertainty Index, Release v2.3.3)** is an open, construct-validated weekly and monthly dataset measuring domestic digital-asset policy uncertainty (`VN_DARU`, the primary observed 10-outlet pooled physical rate normalized to exact `Mean = 100.00` with exact Poisson-rate 95% credible bounds, accompanied by `VN_DARU_ME_experimental` for research on classifier measurement-error propagation), domestic regulatory attention (`VN_DARA`), licensing news excluding articles naming sample firms (`SUB_licensing_Exo`), and statutory sub-indices across Vietnam's 2021–2026 legal transition (`N = 308` complete ISO weeks; `N = 71` calendar months).

- **Authors:** **Huynh Tan Toi** (*Agribank, Ho Chi Minh City*) & **Tran Thi My Huong** (*Faculty of Economic Law, Banking University of Ho Chi Minh City* — Corresponding Author: `Huongttm@hub.edu.vn`)
- **Pre-Registered Bayesian Analysis Plan:** [`ANALYSIS_PLAN_v23_Bayes.md`](ANALYSIS_PLAN_v23_Bayes.md)
- **Live Interactive Observatory (VI / EN):** [`https://vhm43564h.github.io/VN-DARU-2/`](https://vhm43564h.github.io/VN-DARU-2/)
- **Bilingual Policy Brief (Issue No. 01 — v2.3.3, 2-Page PDF):** [`docs/downloads/VN_DARU_Policy_Brief_Issue01_2026H2.pdf`](docs/downloads/VN_DARU_Policy_Brief_Issue01_2026H2.pdf)
- **Formal Annotation Codebook (v2.2/v2.3):** [`prompts/CODEBOOK_VN_DARU_v2_2.md`](prompts/CODEBOOK_VN_DARU_v2_2.md)
- **Posterior NetCDF Archive (`InferenceData`):** [`outputs/posteriors/`](outputs/posteriors/)
- **Full Pipeline Replication Guide:** [`README_REPRODUCE.md`](README_REPRODUCE.md)

---

## Key Methodological Features (Release v2.3.3)

| Component | Specification & Validation Result |
|---|---|
| **Dual-Archive Infrastructure** | `3,573,983` XML sitemap entries across a selected panel of 10 national Vietnamese outlets (`2021-01-04` to `2026-11-23`, 308 complete weeks; `13,324` candidate URLs / `12,898` deduplicated candidate stories) + `13,772,017` Vietnamese GDELT v2 GKG records (`24,765` supplemental candidate URLs). |
| **Construct Separation & Beta-Binomial Share** | Enforces strict hierarchy `DARU ⊆ DARA \ CrimeOnly` (`0` violations across `38,089` URLs), separating unresolved domestic policy uncertainty (`VN_DARU`, `463` stories) from regulatory attention (`VN_DARA`, `2,943` stories `D_t`; `r = 0.642`). A Bayesian Beta-Binomial model on `Y_t | D_t` confirms conditional uncertainty share `π_t` nearly doubles during 2024–Aug 2025 drafting (`22.8%` vs. `12.6%` pre-2024) and drops back after 2026 clarification circulars (`11.7%`), invariant to constant classifier error. |
| **Classifier Evaluation & Non-Identification Guard** | Evaluated out-of-fold against held-out LLM codebook labels (`Precision = 0.605`, `Se = 0.405`, `g = 0.0621` per `DARA` story), with a two-phase `N = 150` blind human coding protocol prepared prior to journal submission. Because `g` is unidentified from aggregate `(Y_t, D_t)` counts without external human labels, `VN_DARU` is set strictly to the observed pooled rate (`Mean = 100.00`), while free-`g` latent estimates are quarantined in `VN_DARU_ME_experimental`. |
| **Unified Observed-Series Bayesian Suite** | Runs H1 (`3.61`-fold step across `2024`, `95% ETI [2.68, 4.89]`; `3.53`-fold excluding `BaoChinhPhu`), H2 (stacked Student-`t` Bitcoin regressions), and H3 (VN-Index equivalence & brokerage–control spreads) consistently on observed series, alongside simultaneous 16-instrument statutory steps, PSIS-LOO Pareto-`k` diagnostics, and `.nc` posterior archives (`outputs/posteriors/*.nc`). |
| **Recall Audits & Sitemap Completeness** | Direct HTML audits report `7.8% [2.0%, 39.5%]` primary-topic recall across `30,550` general URLs (`600` pages) and `62.5% [12.9%, 99.3%]` across uncapped `23,351` Economics/Law/Tech URLs (`640` pages, `0/411` out-of-filter primary-topic misses). Separate 10-domain comparison against slug-matched GDELT articles (`80.4%` `DARA`, `80.7%` `DARU`; `91/91` and `14/14` non-matches pass 26-slug) measures XML sitemap archive completeness. Correlates with domain-matched disjoint GDELT (`r = 0.702` weekly, `r = 0.885` monthly) and a **19-question statutory ledger** (`r = 0.716` monthly). |

---

## How to Cite the Open Dataset

> Huynh, T. T., & Tran, T. M. H. (2026). *VN-DARU: Vietnam Digital-Asset Regulatory Uncertainty Index and Statutory Sub-Indices (Open Dataset v2.3.3)* [Data set]. GitHub / VN-DARU Open Data Observatory. https://github.com/VHM43564H/VN-DARU-2
