# VN-DARU 2 (Big Data Edition) — Brand, Citation & Dissemination Guide

> **Authors & Curators:**
> 1. **Huynh Tan Toi** — Agribank, Ho Chi Minh City, Vietnam (`Huynhtantoi.law@gmail.com`)
> 2. **Tran Thi My Huong** *(Corresponding Author)* — Faculty of Economic Law, Banking University of Ho Chi Minh City, Vietnam (`Huongttm@hub.edu.vn`)

---

## 1. Official Live Endpoints

- **GitHub Repository (`VN-DARU 2`):** `https://github.com/VHM43564H/VN-DARU-2`
- **Live Interactive Bilingual Web Observatory:** `https://vhm43564h.github.io/VN-DARU-2/`
- **Automated Weekly Bilingual PDF Report (Updated Mondays 08:00 ICT):** `https://vhm43564h.github.io/VN-DARU-2/downloads/VN_DARU_2_Policy_Brief_Latest.pdf`
- **Baseline Semi-Annual PDF Issue (`Issue No. 01 — H2 2026`):** `https://vhm43564h.github.io/VN-DARU-2/downloads/VN_DARU_Policy_Brief_Issue01_2026H2.pdf`

---

## 2. Positioning Note: How `VN-DARU 2` Big Data Overcomes Version 1

When sharing `VN-DARU 2` on LinkedIn, SSRN, Zenodo, or with journalists/regulators, highlight four concrete Big Data upgrades over Version 1:
1. **Zero Archive Blackouts & Exact Outlet Scaling:** Replaces single-archive GDELT metadata counts (which lost 5 weeks during the June 2025 outage and suffered `-12.5%` `.vn` domain churn) with **3,578,216 published articles** from complete XML sitemaps across 10 flagship national newspapers + **14,257,610 nationwide GDELT records** across 165 domains (`309+` continuous weeks, `0` NaNs).
2. **Sidebar Price-Ticker De-Contamination:** Extracts clean `<article>` bodies, eliminating false positives caused by *"Bitcoin Price Today"* sidebar widgets on general business portals.
3. **Supervised Full-Text ML Purging (`36.4%` Foreign Leakage Removed):** Word/character TF-IDF + structural lexicon ensemble audited on `N = 240` blind gold articles (`ROC-AUC = 0.9354`, `Cohen's κ = 0.644`) removes imported U.S. SEC / EU MiCA translations.
4. **Four Statutory Sub-Indices + Automated Weekly PDF Briefs:** Disaggregates `Licensing & Sandbox`, `Tax & Accounting`, `AML/FATF & KYC`, and `Property & Payment`, plus crime-free `PolicyPure`, updated automatically every Monday morning via GitHub Actions.
