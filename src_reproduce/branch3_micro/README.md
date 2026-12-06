# Paper 3 (`v2.3.6`) Replication Archive — Listed Financial Intermediaries & High-Barrier Crypto-Asset Licensing

**Companion Micro-Econometric Replication Package**  
**Authors:** Huynh Tan Toi (*Agribank, Ho Chi Minh City*) and Tran Thi My Huong* (*Banking University of Ho Chi Minh City*)  
**Upstream Frozen Macro Index Release (`v2.3.5`):** [https://doi.org/10.5281/zenodo.24855725](https://doi.org/10.5281/zenodo.24855725) (superseding `10.5281/zenodo.21359642`)

---

## 1. Scope & Contents

This directory archives the complete Python replication scripts, pre-MCMC deviations log, processed licensing series, 85-firm point-in-time capacity & VASP consortium validation tables, and posterior summary CSVs for **Paper 3** (*"Crypto-Asset Licensing News and Listed Financial Intermediaries: Evidence from Vietnam's High-Barrier Pilot"*):

- **Scripts (`09`, `10a`–`10c`, & `10f`):**
  - `09_paper3_institutional_and_manuscript_audit.py`: Cross-border statutory VASP capital counterfactuals (EU MiCA, Singapore, Philippines, Thailand, Malaysia, Indonesia vs. Vietnam Resolution No. 05/2025/NQ-CP Article 8) and numerical audit.
  - `10a_paper3_data_lock_and_audits.py`: Point-in-time 2024Q3 capacity audit (28 high-capacity firms), `TP.HCM` city vs. `HCM` ticker disambiguation, 150-article random audit + 590-story census (`VN_DARU_b3_cleaned_licensing_308wks.csv`), VASP consortium validation, and 17-milestone schedule (including Circular No. 165/2026/TT-BTC).
  - `10b_paper3_bayes_volatility_hierarchy.py`: Full 4-chain PyMC NUTS weekly volatility models (`N = 25,479` firm-weeks), sector-hierarchical Helmert decomposition, firm random slopes, AR(1), 4-week Dirichlet block Bayesian bootstrap, PSIS-LOO binary-vs-continuous comparison, 9+2 threshold grid, and `N = 124,200` firm-day HAR-RV-X direct event-minus-placebo contrasts.
  - `10c_paper3_bayes_balance_sheet_and_tables.py`: Quarterly parent VAS balance-sheet NUTS models (`N = 1,949` firm-quarters across 2021Q1–2026Q3): sector-hierarchical cash-to-assets with `sector x quarter` random effects and `(t-1, t, t+1)` lead/lag timing, `4 x 2,000` paid-in charter capital with firm linear trends, intangible and CapEx flows, exploratory 27-bank provisioning, 4-prior sensitivity (`N(0, 0.25^2)` to `N(0, 10^2)`), and publication figures.
  - `10f_paper3_round2_refinements.py`: Exact posterior contrasts (`gamma_s + beta_s` vs. controls and `beta_brokerage - beta_bank`), leave-one-out high-capacity technology firm checks (`FPT`, `FOX`, `VGI`), updated `LPB/SCEX` & `TCB/TCEX` consortium ownership audit, and cash rights-issue vs. stock-dividend charter-capital decomposition.

- **Tables & Processed Series (`tables/`):**
  - `VN_DARU_b3_cleaned_licensing_308wks.csv`: Dictionary-repaired 308-week licensing series (`588` stories kept; `r = 0.991` with Release `v2.3.5`).
  - `firm_exposure_v22_85.csv` & `tab_b3_v23_high_capacity_28_firms.csv`: Pre-event 2024Q3 capacity classifications across all 85 listed firms.
  - `tab_b3_v23_*.csv`: All posterior summary tables, MCMC diagnostics (`Max R-hat <= 1.010`, `Min ESS >= 400`, `0` divergences across all 30 sampled models), PSIS-LOO comparisons, prior sensitivity, VASP consortium validation, charter decomposition, and SHA-256 manifest (`SHA256SUMS_Paper3_v236.txt`).

- **Sampled ArviZ NetCDF Posteriors (`../../outputs/posteriors/p3_*.nc`):**
  - All **30** sampled PyMC NUTS `InferenceData` `.nc` archives (27 primary/robustness models + 3 leave-one-out high-capacity technology firm models `p3_b2_tech_drop_fpt.nc`, `p3_b2_tech_drop_fox.nc`, `p3_b2_tech_drop_vgi.nc`) with embedded input SHA-256 checksums inside `idata.attrs`.

---

## 2. Quick Verification (No Re-Sampling Required)

To inspect the sampled NetCDF posteriors and verify exact cross-sector contrasts directly from `../../outputs/posteriors/p3_b2_sector_hier.nc`:

```bash
python -c "import arviz as az, numpy as np; idata = az.from_netcdf('../../outputs/posteriors/p3_b2_sector_hier.nc'); ps = idata.posterior; d = (ps['beta'].sel(sec3='brokerage') - ps['beta'].sel(sec3='bank')).values.ravel(); print('beta_brok - beta_bank median:', round(float(np.median(d)), 4), 'P(>0):', round(float((d > 0).mean()), 4))"
```
