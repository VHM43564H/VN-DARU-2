# VN-DARU / ASEAN-DARU — Open Data Observatory & Sequential Bayesian Pipeline (v2.3.5)

[![License: CC BY 4.0](https://img.shields.io/badge/License-CC_BY_4.0-blue.svg)](https://creativecommons.org/licenses/by/4.0/)
[![Update Workflow](https://img.shields.io/badge/Updates-Manual_Observed_Append_%2B_Periodic_Release-0f766e.svg)](.github/workflows/weekly_update.yml)
[![Coverage](https://img.shields.io/badge/Coverage-2021--2026_(308_Complete_Weeks)-1d4ed8.svg)](docs/downloads/VN_DARU_Weekly_Index.csv)

**VN-DARU (Vietnam Digital-Asset Regulatory Uncertainty Index, Release v2.3.5)** is an open, construct-validated weekly and monthly dataset measuring domestic digital-asset policy uncertainty (`VN_DARU`, the primary observed 10-outlet pooled physical rate normalized to exact `Mean = 100.00` with exact Poisson-rate 95% credible bounds, accompanied by `VN_DARU_ME_experimental` for research on classifier measurement-error propagation), domestic regulatory attention (`VN_DARA`), licensing news excluding articles naming sample firms (`SUB_licensing_Exo`), and statutory sub-indices across Vietnam's 2021–2026 legal transition (`N = 308` complete ISO weeks; `N = 71` calendar months).

- **Authors:** **Huynh Tan Toi** (*Agribank, Ho Chi Minh City*) & **Tran Thi My Huong** (*Faculty of Economic Law, Banking University of Ho Chi Minh City* — Corresponding Author: `Huongttm@hub.edu.vn`)
- **Sequential Bayesian Analysis Plan & Deviations Log:** [`ANALYSIS_PLAN_v23_Bayes.md`](ANALYSIS_PLAN_v23_Bayes.md) (committed prior to Bayesian MCMC sampling after frequentist `v2.1–v2.2` baselines; all specification deviations logged in [`docs/downloads/tab_v23_pre_analysis_deviations.csv`](docs/downloads/tab_v23_pre_analysis_deviations.csv))
- **Live Interactive Observatory (VI / EN):** [`https://vhm43564h.github.io/VN-DARU-2/`](https://vhm43564h.github.io/VN-DARU-2/)
- **Bilingual Policy Brief (Issue No. 01 — v2.3.5, 2-Page PDF):** [`docs/downloads/VN_DARU_Policy_Brief_Issue01_2026H2.pdf`](docs/downloads/VN_DARU_Policy_Brief_Issue01_2026H2.pdf)
- **Formal Annotation Codebook (v2.2/v2.3):** [`prompts/CODEBOOK_VN_DARU_v2_2.md`](prompts/CODEBOOK_VN_DARU_v2_2.md)
- **Posterior NetCDF Archive (`InferenceData`):** [`outputs/posteriors/`](outputs/posteriors/)
- **Full Pipeline Replication Guide:** [`README_REPRODUCE.md`](README_REPRODUCE.md)

---

## Key Methodological Features (Release v2.3.5)

| Component | Specification & Validation Result |
|---|---|
| **Dual-Archive Infrastructure** | `3,573,983` XML sitemap entries across a selected panel of 10 national Vietnamese outlets (`2021-01-04` to `2026-11-23`, 308 complete weeks; `13,324` candidate URLs / `12,898` deduplicated candidate stories) + `13,772,017` Vietnamese GDELT v2 GKG records (`24,765` supplemental candidate URLs). |
| **Construct Separation & Exploratory Tier-Stratified Share** | Enforces strict hierarchy `DARU ⊆ DARA \ CrimeOnly` (`0` violations across `38,089` URLs), separating unresolved domestic policy uncertainty (`VN_DARU`, `463` stories) from regulatory attention (`VN_DARA`, `2,943` stories `D_t`; `r = 0.642`). In a post-hoc exploratory Beta-Binomial check (`tab_v23_conditional_share_pi_bayes.csv`, identifying `Δp_t` under time-constant within-tier error rates), conditional uncertainty share `π_t` rises during 2024–Aug 2025 drafting (`21.69%` vs. `12.56%` pre-2024) and drops after 2026 clarification circulars (`11.86%`; within uniform `full_body` stories alone: `18.0% → 30.4% → 15.9%`; `tab_v23_conditional_share_by_tier.csv`). |
| **AI-Assisted Co-Author Review & Weak Identification Guard** | Evaluated out-of-fold against AI-assisted co-author review and adjudication on the two-phase `N = 150` stratified sample (`completed_human_150_adjudicated.csv`, `131` concordant + `19` adjudicated rows in `tab_v23_coauthor_19_adjudications.csv`; pre-adjudication Krippendorff's `α = 0.811–0.949`, `0.928` for `VN-DARU`, overstating inter-coder reliability because both co-authors started from the same AI suggestions: 10-outlet `Precision = 0.555`, `Se = 0.213 [0.093, 0.427]` with leave-one-article-out check in `tab_v23_loao_sensitivity_150.csv`, `g = 0.0700 [0.0325, 0.1110]` per `DARA` story, alongside the `N = 400` held-out training labels in `tab_v23_oof_vs_llm_reference_400.csv`). Because aggregate `(Y_t, D_t)` counts identify `g` only through functional form, `VN_DARU` is set strictly to the observed pooled rate (`Mean = 100.00`), while weakly identified free-`g` latent estimates are quarantined in `VN_DARU_ME_experimental`. |
| **Unified Observed-Series Bayesian Suite** | Runs H1 (`3.61`-fold step across `2024`, `95% ETI [2.68, 4.89]`; `3.53`-fold excluding `BaoChinhPhu`), H2 (stacked Student-`t` Bitcoin regressions), and H3 (VN-Index equivalence & brokerage–control spreads) consistently on observed series, alongside a simultaneous 13-step-window model covering all 16 statutory instruments, dynamic 19-question legal ledger validation (`+0.497`, `95% ETI [+0.055, +1.015]`; `tab_v23_ledger_dynamic_bayes.csv`), PSIS-LOO Pareto-`k` diagnostics, and `.nc` posterior archives (`outputs/posteriors/*.nc`). |
| **Recall Sensitivity, Sitemap Completeness & Benchmarks** | Direct HTML audits (`0/475` general and `0/411` targeted out-of-filter primary-topic misses across `600` and `640` pages) cannot bound recall tightly because zero-miss posteriors depend on pooling and prior pseudo-counts (`95% ETI` spanning `[1.5%, 99.6%]` on `30,550` general URLs and `[4.2%, 99.3%]` on `23,351` Econ/Law/Tech URLs; `tab_v23_recall_prior_pooling_sensitivity.csv`). Separate 10-domain comparison against slug-matched GDELT articles (`80.4%` `DARA`, `80.7%` `DARU`; `91/91` and `14/14` non-matches pass 26-slug) measures XML sitemap archive completeness. Correlates with domain-matched disjoint GDELT (`r = 0.702` weekly across `N = 301` non-missing weeks, `7` `NaN` GDELT drop weeks; `r = 0.885` monthly across `N = 71` months; post-April 2026 cross-archive level decomposition in `tab_v23_post_apr2026_divergence.csv`) and a **19-question statutory ledger** (`r = 0.716` monthly). |

---

## How to Cite the Open Dataset

> Huynh, T. T., & Tran, T. M. H. (2026). *VN-DARU: Vietnam Digital-Asset Regulatory Uncertainty Index and Statutory Sub-Indices (Open Dataset v2.3.5)* [Data set]. GitHub / VN-DARU Open Data Observatory. https://github.com/VHM43564H/VN-DARU-2
