# VN-DARU v2.1 — Written Annotation Codebook & Classification Protocol

## 1. Purpose and Conceptual Distinction (`VN-DARA` vs. `VN-DARU`)

Following Baker, Bloom, and Davis (2016), Gentzkow, Kelly, and Taddy (2019), and Lucey et al. (2022), this codebook separates **regulatory media intensity** from **policy uncertainty**:

1. **`VN-DARA` (Vietnam Digital-Asset Regulatory Attention / Intensity):**
   - **Inclusion Rule (`is_vn_reg = 1`):** Article discusses (i) digital/crypto/virtual assets, stablecoins, blockchain tokens, CBDCs, or crypto trading venues (**Layer D**, excluding non-financial "digital heritage", gaming items, or telecom tolling), AND (ii) legal, statutory, regulatory, supervisory, tax, accounting, or AML/enforcement rules (**Layer R**, excluding pure market price commentary), WITH (iii) substantive domestic relevance to Vietnam's laws, regulators, market participants, or policy debates (`DOMESTIC` or `MIXED` jurisdiction; excluding purely `FOREIGN` SEC/MiCA/ETF translations).
2. **`VN-DARU` (Vietnam Digital-Asset Regulatory Uncertainty — Strict `D × R × U` Triple-Intersection):**
   - **Inclusion Rule (`is_vn_strict_u = 1`):** Satisfies `is_vn_reg = 1`, **is NOT a standalone individual retail scam/arrest blotter** (`is_crime_only = 0`), AND **explicitly expresses unresolved legal/regulatory uncertainty, ambiguity, pending rulemaking, unclarified operational criteria, or policy debate (`Layer U`)**, evidenced by explicit Vietnamese uncertainty markers (e.g., *bất định, chưa rõ, mơ hồ, vùng xám, khoảng trống pháp lý, bỏ ngỏ, chờ hướng dẫn, chưa có quy định, dự thảo, lấy ý kiến, đề xuất, kiến nghị, băn khoăn, lo ngại, vướng mắc, tranh luận, rủi ro pháp lý*). Purely educational explainers (*"Stablecoin là gì?"*) or settled procedural announcements without open policy questions are coded `0`.

## 2. Four Statutory Sub-Topic Definitions (Mutually Non-Exclusive, Specific Mechanism Required)

- **`licensing_sandbox`:** Pilot exchange licensing, regulatory sandbox design, minimum paid-in charter capital (10,000B VND), institutional shareholding ratios (Art. 8 Resolution 05/2025/NQ-CP), administrative licensing procedures (Decision 96/QD-BTC), SSC dossier intake, or IFC sandbox rules (Resolution 222/2025/QH15). *Generic mentions of "khung pháp lý" without market-entry, sandbox, or VASP licensing content are coded `0`.*
- **`aml_fatf`:** Anti-money laundering (Law 14/2022/QH15), FATF grey-list action plan (Decision 194/QD-TTg), e-KYC/biometric customer identification, Travel Rule traceability, cross-border illicit-flow monitoring, or regulatory warnings against unlicensed offshore platforms. *Standalone local fraud arrests without policy/AML supervisory content are coded `is_crime_only = 1`.*
- **`tax_accounting`:** Personal/corporate income tax, VAT exemption, securities-style gross transfer levy (`0.1%`), tax administration/withholding, or Vietnamese Accounting Standards (VAS) custody/balance-sheet recognition for digital assets.
- **`property_payment`:** Civil property recognition under Civil Code Art. 105 and Law 71/2025/QH15, ownership/inheritance protection, SBV prohibition on using crypto-assets as domestic payment means (Directive 02/CT-NHNN), CBDC, or fiat-referenced stablecoin monetary rules.

## 3. Edge-Case Decision Rules

| Case | Coding Rule |
|---|---|
| Retail scam / police arrest blotter | `is_crime_only = 1`; excluded from `PolicyPure` and `VN-DARU` unless paired with substantive statutory/AML rulemaking. |
| Foreign SEC / EU MiCA / US ETF news | `jurisdiction = FOREIGN` (`is_vn_reg = 0`) unless the article explicitly analyzes implications for Vietnamese legislation or regulators (`MIXED`). |
| Enactment + Remaining Open Questions | Coded `has_clarifying = 1` for the enacted clause AND `has_uncertainty = 1` if the text explicitly identifies unresolved implementing circulars (e.g., tax or accounting rules still pending). |
| Domestic Listed Firm / Stock News | Flagged `mentions_sample_firm = 1` and **excluded from `SUB_licensing_Exo`** in equity-market regressions to prevent mechanical reverse causality. |
| Missing Body Text (`Title + Lead` or `Slug Only`) | Content tier recorded explicitly (`Tier 1: Body >=200c`, `Tier 2: Title/Lead`, `Tier 3: Slug Only`); uniform Title+Slug sensitivity series computed in parallel. |

## 4. Reference Set Provenance (`N = 240` Stratified Audit Corpus)

The 240-article reference corpus (`data/processed/gold_pool_240_internal.csv` + `gold_240_labels.json`) was stratified across publication years (`40` articles/year, `2021–2026`) from live-HTML candidates and annotated zero-shot (`temperature = 0.0`) using the structured schema in `prompts/vn_daru_classifier_prompt.md` blind to baseline regex outputs. Because LLM annotations are silver-standard reference labels rather than human dual-coded ground truth (Gilardi et al., 2023; Egami et al., 2023), we: (i) report agreement (`κ`) as *model–LLM* and *rule–LLM* concordance rather than human inter-rater reliability, (ii) reweight evaluation metrics to candidate-corpus prevalence via Inverse Probability Weighting (IPW), (iii) propagate classification uncertainty via calibrated probabilities and 1,000-draw article-level bootstrap bands, and (iv) provide `dual_coder_verification_workbook_240.csv` for human dual-coding replication.
