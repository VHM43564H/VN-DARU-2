# Pre-Registered Bayesian Analysis Plan — VN-DARU Release v2.3 (`ANALYSIS_PLAN_v23_Bayes.md`)

**Timestamped Pre-Estimation Specification (Committed Prior to Running Any v2.3 Models in Parts 3–5)**  
**Authors:** Huynh Tan Toi (*Agribank, Ho Chi Minh City*) & Tran Thi My Huong (*Faculty of Economic Law, Banking University of Ho Chi Minh City* — `Huongttm@hub.edu.vn`)  
**Scope:** Companion Methodology & Macro Study (*Paper 1A*), Companion Dataset Article (*Paper 1B*), and Companion 85-Firm Corporate-Finance Study (*Paper 3*).

---

## 1. Rationale for Full Bayesian Estimation & Governance Against Specification Search

This pre-analysis plan fixes all likelihood families, outcome definitions, focal explanatory variables, weakly informative priors, regions of practical equivalence (ROPE), decision/interpretation wording rules, MCMC convergence gates, and prior-sensitivity checks **prior to executing any `v2.3` model estimation** (`src/08b_paper1a_bayes_v23.py` and `src/08_paper3_bayes_v23.py`).

We adopt a unified Bayesian modeling framework across the project for four structural reasons:
1. **Zero-Inflated / Sparse Weekly Counts:** Weekly strict domestic policy uncertainty (`VN-DARU`) equals zero in roughly half of all 308 ISO weeks (`152 / 308` weeks), making Negative-Binomial count likelihoods with log-denominator offsets strictly more appropriate than Gaussian OLS with asymptotic HAC standard errors.
2. **Small Event and Cluster Counts:** Key statutory tests rest on 16 official instruments (8 opening weeks, 9 clarifying weeks), 97 post-2025 trading weeks, 27 commercial banks, or 28 securities brokerages, where hierarchical partial pooling outperforms asymptotic cluster-robust approximations without fabricating precision.
3. **Direct Propagation of Text-Classifier Measurement Error:** Modeling observed machine counts via sensitivity ($Se$) and false-positive rate ($f$) priors (`E[Y_t] = Se · λ_t + f · C_t`) carries classification uncertainty directly into the posterior distribution of latent policy uncertainty $\lambda_t$ and downstream parameters.
4. **Direct Posterior Quantification of Practically Negligible Effects:** Posterior probabilities within pre-committed ROPEs (`P(|β| < ROPE | data)`) quantify substantive equivalence directly without asymptotic two-one-sided $t$-tests (TOST).

---

## 2. Reporting Standard & Pre-Committed Linguistic Thresholds (Zero Frequentist `p`-Values in Main Text)

### 2.1 Four Mandatory Posterior Summaries per Parameter
Every focal parameter in main-text tables reports four exact posterior quantities:
1. **Posterior Median** (replacing frequentist $\hat{\beta}$ and asymptotic SE);
2. **95% Equal-Tailed Credible Interval (`95% ETI`: 2.5th to 97.5th posterior percentiles)**, stated both on the standardized/log-rate scale and in physical economic units;
3. **Posterior Probability of Direction**: $P(\beta > 0 \mid \text{data})$ or $P(\beta < 0 \mid \text{data})$ according to the pre-specified hypothesis direction;
4. **Posterior Probability Inside ROPE**: $P(|\beta| < \text{ROPE} \mid \text{data})$.

Exact model-comparison **Bayes Factors (`BF`)** are reported **only** when comparing discrete structural hypotheses estimated via marginal likelihoods or Savage–Dickey density ratios from full Bayesian models (specifically 0 vs. 1 vs. 2 change points in H1), accompanied by prior-sensitivity checks. Test-statistic approximations (`Approx. JZS BF10` from $t$-ratios) and frequentist $p$-values are excluded from the main text (a concise frequentist benchmark table is provided solely in the Online Appendix for reader cross-reference).

### 2.2 Fixed Linguistic Mapping (No Use of "Significant", "Orthogonal", "Ruling Out", or "Induced")
All prose interpretations strictly follow these pre-committed posterior thresholds:
- **$P(\text{direction} \mid \text{data}) \ge 0.975$:** *"strong evidence of a positive (negative) effect"*
- **$0.900 \le P(\text{direction} \mid \text{data}) < 0.975$:** *"moderate evidence of a positive (negative) effect"*
- **$P(\text{direction} \mid \text{data}) < 0.900$:** *"inconclusive"*
- **$P(|\beta| < \text{ROPE} \mid \text{data}) \ge 0.950$:** *"practically negligible"*
- **Majority of posterior mass outside ROPE and same-signed ($P(\beta > \text{ROPE}) > 0.50$ or $P(\beta < -\text{ROPE}) > 0.50$ with $P(\text{direction}) \ge 0.90$):** *"economically meaningful"*
- **High directional certainty ($P(\text{direction}) \ge 0.975$) combined with majority/entirety of posterior mass inside ROPE ($P(|\beta| < \text{ROPE}) \ge 0.95$):** *"strong evidence of a positive (negative) association whose magnitude is small / practically modest"* (e.g., firm-week volatility differentials below `0.10 SD`).

The terms *"significant"*, *"statistically significant"*, *"orthogonal"*, *"ruling out"*, and causal over-claims such as *"induced"* are barred across all three manuscripts.

---

## 3. Pre-Committed Regions of Practical Equivalence (ROPE)

1. **Standardized Continuous Regressions (Macro Volatility, Portfolio Spreads, Firm-Week Volatility/Volume, Firm-Quarter Flows & Banking):**
   - **Primary ROPE:** **`[-0.10, +0.10] SD`** of the outcome variable.
   - **Mandatory ROPE Sensitivity Bounds:** **`[-0.05, +0.05] SD`** (strict) and **`[-0.20, +0.20] SD`** (wider benchmark).
   - **Economic Justification & Physical-Unit Translation:**
     - For weekly `VN-Index` realized volatility ($1\text{ SD} \approx 0.396\text{ pp}$), `0.10 SD` equals **`±0.040 percentage points`** per week (`0.20 SD` = `±0.079 pp`), far smaller than routine single-session bid-ask/intraday noise on HOSE.
     - For firm-week stock realized volatility ($1\text{ SD} \approx 1.220\text{ pp}$), `0.10 SD` equals **`±0.122 percentage points`** per week—well below HOSE's `±7%` daily price-limit band. We explicitly pre-commit to `±0.10 SD` knowing that a `~0.04 SD` (`~0.05 pp`) firm-week effect lies inside `±0.10 SD` and must therefore be interpreted honestly as directionally positive yet small in economic magnitude.
     - For log paid-in charter capital, we evaluate a **`±5%` (`[-0.0488, +0.0488]` log points)** practical threshold alongside `±0.10 SD`.
2. **Count / Negative-Binomial Models (Weekly Story Rates & Statutory Step Models):**
   - **Primary ROPE on Rate Ratios (`RR = exp(δ)`):** **`[0.91, 1.10]`** (`|\delta| < \ln(1.10) \approx 0.0953`, i.e., less than a `±10%` shift in story arrival rate per `10,000` articles).

---

## 4. Pre-Committed Priors, Prior Predictive Checks & Sensitivity Grid

1. **Standardized Continuous Models (`z`-scored outcomes & predictors):**
   - Slopes: $\beta_k \sim \mathcal{N}(0, 0.5^2)$
   - Intercept: $\alpha \sim \mathcal{N}(0, 2.0^2)$
   - Residual scale: $\sigma \sim \text{HalfNormal}(1.0)$; Student-$t$ degrees of freedom: $\nu \sim \text{Gamma}(2, 0.1)$ (truncated $\nu \ge 2$)
   - Group-level random-effect standard deviations (firm, week, quarter, industry, event): $\sigma_g \sim \text{HalfNormal}(0.5)$
   - Time-series `AR(1)` persistence: $\rho \sim \text{Uniform}(-0.95, 0.95)$ (or $\text{Normal}(0, 0.4)$ truncated to $(-0.99, 0.99)$)
2. **Negative-Binomial Count & Change-Point Models (`offset = log(denom / 10,000)`):**
   - Baseline log rate per `10,000` articles: $a \sim \mathcal{N}(0, 2.0^2)$
   - Log rate-ratio jump / step parameters: $d \sim \mathcal{N}(0, 1.0^2)$ in H1 change-point models; shrinking $\delta_j \sim \mathcal{N}(0, 0.5^2)$ across the multi-milestone step vector in Section 3.2
   - Inverse overdispersion (`1 / alpha` in PyMC `NegativeBinomial(mu, alpha)`): $\phi^{-1} \sim \text{HalfNormal}(1.0)$
   - Change-point locations: discrete uniform over interior `15%–85%` weeks ($\tau_1$) and over $(\tau_1, \tau_2)$ with minimum regime separation $\tau_2 \ge \tau_1 + 13$ weeks.
3. **Classifier Measurement-Error Parameters (`Section 4.2–4.3`):**
   - Sensitivity $Se \sim \text{Beta}(a_{Se}, b_{Se})$ and false-positive rate per non-DARU candidate $f \sim \text{Beta}(a_f, b_f)$ moment-matched from the two-phase stratified validation posterior (`60/60`, `50/109`, `40/231`), plus a mandatory conservative high-false-positive sensitivity specification.
4. **Mandatory Prior Predictive & Prior Sensitivity Protocol:**
   - **Prior Predictive Check:** Simulate weekly story counts from priors before conditioning on data and verify plausible support (median simulated count `< 50` stories/week; `< 5%` tail mass above total weekly newspaper volume).
   - **Prior Sensitivity Table (Online Appendix):** Re-estimate all headline parameters under **Skeptical Priors** ($\beta \sim \mathcal{N}(0, 0.25^2)$; count $d \sim \mathcal{N}(0, 0.5^2)$) and **Diffuse Priors** ($\beta \sim \mathcal{N}(0, 1.0^2)$; count $d \sim \mathcal{N}(0, 1.5^2)$).

---

## 5. Pre-Specified Model Inventory & MCMC Diagnostics Gate

Every primary model is sampled using `4` chains × `1,000` post-warmup draws (`1,000` tuning steps, fixed random seed `20261202`), saved as NetCDF `InferenceData` (`.nc`) in `outputs/posteriors/`, and required to satisfy:
- Split $\hat{R} \le 1.01$ for all focal parameters;
- Bulk and Tail Effective Sample Size ($\text{ESS}_{\text{bulk}}, \text{ESS}_{\text{tail}}$) $\ge 400$;
- `0` divergent NUTS transitions (increasing `target_accept` to `0.95–0.99` with non-centered parameterizations if needed).

### Paper 1A (`VN-DARU-2.0/src/08b_paper1a_bayes_v23.py`)
- **`M1A_Recall` (Sec. 3.6):** Jeffreys $\text{Beta}(0.5, 0.5)$ posterior for out-of-filter missed positives and period-specific recall across `2021, 2023, 2025H1, 2026`, testing $P(\text{Recall}_{2025\text{H1}} > \text{Recall}_{2021})$.
- **`M1A_H1_CP0 / CP1 / CP2` (Sec. 3.1, 4.3, 4.4):** Negative-Binomial Measurement-Error (`E[Y_t] = Se · λ_t + f · C_t`) 0-, 1-, and 2-change-point models with exact marginalized log-likelihoods for `BF_10` & `BF_21`, residual ACF/AR(1) check, and parallel break posteriors on `Title+Slug`, `NonFin7`, and `VN-DARA`.
- **`M1A_Steps16` (Sec. 3.2):** Simultaneous Negative-Binomial cumulative-step model across the official statutory calendar (`t0` weeks, merging milestones `< 4` weeks apart).
- **`M1A_H2_BTC` (Sec. 3.3):** Stacked Student-$t$ regression (`N = 616` series-weeks) with week random intercepts `(1 | week)` testing domestic slope change `btc_rv:post` and 3-way contrast `btc_rv:post:foreign`.
- **`M1A_H3_VNI` & `M1A_H3_Spread` (Sec. 3.4):** Student-$t$ + `AR(1)` time-series regressions on `VN-Index` volatility and the 97-week brokerage–control spread (using latent $\lambda_t$ and `SUB_licensing_Exo`), with pointwise PSIS-LOO Pareto-$k$ influential-week diagnostics and leave-out-`2025-09-08` check.
- **`M1A_Ledger_DL` (Sec. 3.5 — Exploratory):** Joint Negative-Binomial distributed-lag (`0..2` weeks) model on `DARU` and `DARA` testing $P(\sum_{l=1}^2 \beta^{\text{DARU}}_{\text{clar},l} < 0 \;\land\; \sum_{l=1}^2 \beta^{\text{DARA}}_{\text{clar},l} > \sum_{l=1}^2 \beta^{\text{DARU}}_{\text{clar},l})$.

### Paper 3 (`VN-DARU-Branch3-Micro/src/08_paper3_bayes_v23.py`)
- **`M3_PanelA_Week` (Sec. 5.1):** Student-$t$ Mundlak crossed random-effects model (`N = 25,479`, `(1 | ticker) + (1 | week)`) simultaneously including binary `lic_x_exp` and continuous `lic_x_cont_eq`, plus placebo, volume, and 200-draw sector-stratified Laplace permutation distribution.
- **`M3_Charter_Trends` (Sec. 5.2):** Firm-specific linear-trend event-study model (`ln_charter ~ C(year):exposed_brok + controls + (1 + t | ticker) + (1 | yq)`) across all years `2021–2026`, evaluating $\Delta = \overline{\beta}_{2025\text{--}2026} - \overline{\beta}_{2023\text{--}2024}$, plus Mundlak investment-flow models (`QoQ Intangibles`, `CapEx`, `Cash`).
- **`M3_Banking_27` (Sec. 5.3 — Exploratory):** Hierarchical bank-quarter model (`N = 621`, `G = 27`, `(1 | ticker) + (1 | yq)`) with lagged loan growth and lagged LLR controls.
- **`M3_PartialPool_8` (Sec. 5.4):** Hierarchical partial-pooling ("Eight Schools") shrinkage model across the 8 standardized focal corporate-finance effects.
- **`M3_SpecCurve_48` (Sec. 5.5):** 48-specification Bayesian curve (`Laplace` + primary `NUTS` benchmark) summarized by counts of $P(\beta > 0) \ge 0.975$ and $P(|\beta| < 0.10\text{ SD}) \ge 0.95$ within each exposure family.
- **`M3_Daily_HAR` (Sec. 5.6):** Hierarchical partial-pooling event-window HAR-RV-X model (`N = 124,200` firm-days) across official promulgation windows.
