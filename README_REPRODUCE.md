# VN-DARU v2.3.5 — Observed-Primary & Bayesian Replication Guide (`src_reproduce/`)

This folder archives the complete Python pipeline used to produce all datasets, audit tables, Bayesian MCMC posteriors (`outputs/posteriors/*.nc`), and figures across **VN-DARU Release v2.3.5**, governed by [`ANALYSIS_PLAN_v23_Bayes.md`](ANALYSIS_PLAN_v23_Bayes.md) (sequential pre-MCMC Bayesian plan; deviations logged in `docs/downloads/tab_v23_pre_analysis_deviations.csv`).

## 1. Environment & Pinned Dependencies

- **Python:** `3.11.9`
- **Install pinned packages (including `pymc`, `arviz`, `bambi`, `nutpie`):**
  ```bash
  pip install -r requirements.txt
  ```
- **Line-Ending & Binary Lock:** `.gitattributes` enforces `*.csv -text` and `*.nc binary` so SHA-256 digests in `docs/downloads/VN_DARU_Metadata.json` are bit-identical across Windows, macOS, and Linux.

## 2. Script Execution Order (`src_reproduce/`)

1. `01b_bigquery_domain_week_v22.py` — Extracts normalized `domain × week` Vietnamese GDELT v2 GKG denominators (`13,772,017` articles across `1,589` domains).
2. `02c_statutory_open_questions_ledger.py` — Builds the 19-question atomic legal ledger (`tab_licensing_open_questions_ledger.csv`) and 16-instrument official statutory calendar (`tab_statutory_calendar_official.csv`).
3. `02d_date_source_recall_1200_and_2026_recrawl.py` — Audits URL date sources across all 10 selected national outlets, fetches `600` live HTML pages (`475` out-of-filter + `125` in-filter across `30,550` child-sitemap URLs), and re-crawls 2026 candidate pages (`slug_only` `25.7% -> 7.8%`).
4. `04_06_calibrated_multitask_ml_v22.py` — Runs nested story-grouped out-of-fold CV + Platt sigmoid calibration + 2021–2024 $\to$ 2025–2026 out-of-time evaluation, enforcing `DARU ⊆ DARA \ CrimeOnly` (`0` violations).
5. `04b_human_validation_and_me_priors_v23.py` — Evaluates AI-assisted co-author review and adjudication across the two-phase stratified `N = 150` sample (`60/60`, `50/109`, `40/231`; `completed_human_150_adjudicated.csv`, `tab_v23_coauthor_19_adjudications.csv`, and 150-article leave-one-article-out `Se` check `tab_v23_loao_sensitivity_150.csv`), computes pre-adjudication Krippendorff's $\alpha$ (`0.811–0.949`, `0.928` for `VN-DARU`) and post-stratified OOF posteriors (`tab_v23_human_validation.csv`, alongside the `N = 400` training-label reference in `tab_v23_oof_vs_llm_reference_400.csv`), exports LLM two-prompt self-consistency (`tab_v23_llm_self_consistency_appendix.csv`), and saves DARA-conditioned `Se` and `g` priors (`v23_me_priors.json`).
6. `02e_targeted_section_recall_audit_v23.py` — Audits URL-slug recall across uncapped `23,351` Economics/Law/Tech section URLs (`640` live HTML pages), exports the Prior × Pooling zero-miss recall sensitivity matrix (`tab_v23_recall_prior_pooling_sensitivity.csv`), and evaluates 10-domain XML sitemap archive completeness on slug-matched GDELT URLs (`tab_v23_sitemap_coverage_vs_gdelt.csv`).
7. `05_build_v22_indices.py` — Builds base pooled physical story rates (`Mean = 100.00`), real-time one-sided 13-week rolling median denominators, domain-matched `GDELT_Excl10_DARU` (`N = 301` valid weeks, `7` `NaN` GDELT drop weeks), and calendar-month panel (`71 rows × 12 columns`).
8. `08b_paper1a_bayes_v23.py` — Sets primary `VN_DARU` to observed article rates (`Mean = 100.00`) with uniform Jeffreys `Gamma(Y + 0.5)` 95% credible bounds (segregating `VN_DARU_ME_experimental`), runs all `16` Paper 1A Bayesian models (`4 × 1,000+` NUTS draws, saving `.nc` files in `outputs/posteriors/`), and exports exploratory tier-stratified conditional share tables (`tab_v23_conditional_share_pi_bayes.csv`, `tab_v23_conditional_share_by_tier.csv`), post-April 2026 cross-archive divergence (`tab_v23_post_apr2026_divergence.csv`), and the sequential analysis plan deviations log (`tab_v23_pre_analysis_deviations.csv`).
9. `branch3_micro/08_paper3_bayes_v23.py` — Runs Paper 3 full Bayesian corporate-finance suite (`4 × 1,000` NUTS draws + 48-spec Laplace curve + 200 Laplace permutations, saving `.nc` files in `outputs/posteriors/`).
10. `python scripts/build_portal_bundle.py` & `python scripts/weekly_incremental_update.py --backtest-week 2025-09-08` & `python src_reproduce/11_audit_v23_bayes_18checks.py` — Builds and verifies the public portal bundle (`Exit Code 0`).
