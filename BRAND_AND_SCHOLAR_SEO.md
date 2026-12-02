# VN-DARU / ASEAN-DARU — Repository Citation, Persistent Identifiers & Metadata Standard

**Authors:**
1. **Huynh Tan Toi** — Agribank, Ho Chi Minh City, Vietnam (`Huynhtantoi.law@gmail.com`)
2. **Tran Thi My Huong** *(Corresponding Author)* — Faculty of Economic Law, Banking University of Ho Chi Minh City, Vietnam (`Huongttm@hub.edu.vn`)

---

## 1. Persistent Identifier & Naming Convention

To maintain consistent bibliographic indexing across Zenodo, SSRN, OpenAlex, and journal publications, all dataset releases (`v2.2+`), replication scripts, and companion manuscripts adhere to a uniform identifier convention:

| Resource | Canonical Title / Identifier |
|---|---|
| **Public Data Observatory** | `https://vhm43564h.github.io/VN-DARU-2/` |
| **Source & Replication Repository** | `https://github.com/VHM43564H/VN-DARU-2` (Release Tag: `v2.2`) |
| **Dataset Archive Title (Zenodo)** | `VN-DARU: Vietnam Digital-Asset Regulatory Uncertainty Index and Statutory Sub-Indices (v2.2, 2021–2026)` |
| **Paper 1A (Methodology & Macro/Portfolio Study)** | `VN-DARU: Measuring Domestic Digital-Asset Regulatory Uncertainty via Multi-Archive News Data in Vietnam` |
| **Paper 1B (Dataset Descriptor — *Data in Brief*)** | `VN-DARU: A Weekly Multi-Archive Dataset of Digital-Asset Regulatory Uncertainty and Statutory Sub-Indices in Vietnam (2021–2026)` |
| **Paper 3 (Corporate Finance & Financial Intermediaries)** | `VN-DARU and Financial-Intermediary Adaptation: Regulatory Uncertainty, Pilot Entry Capacity, and Firm-Level Evidence from Vietnam` |
| **Technical Policy Brief Series** | `VN-DARU Policy Brief — Issue No. 01 (2026 H2, v2.2): Vietnam Digital-Asset Regulatory Uncertainty Monitor` |

---

## 2. Standard Bibliographic Metadata (`v2.2`)

- **Temporal Coverage:** `2021-01-04` through `2026-11-23` (`308` complete ISO Monday–Sunday weeks; `71` calendar months).
- **Archive Scope:** `3,573,983` XML sitemap entries across a selected panel of `10` Vietnamese national outlets, supplemented by `13,772,017` Vietnamese-language GDELT v2 Global Knowledge Graph records (`24,765` non-flagship candidate URLs).
- **License:** Creative Commons Attribution 4.0 International (`CC-BY-4.0`). Copyrighted full-text newspaper prose is excluded from all public files; public verification files distribute URLs, timestamps, outlet identifiers, SHA-256 text hashes, and classification probabilities.
- **JEL Classifications:** `G14, G18, G21, G24, G28, K22, C55`.

---

## 3. Replication & Checksum Verification

1. **Line-Ending Immutability:** `.gitattributes` enforces binary byte-preservation (`*.csv -text`) across Windows, macOS, and Linux so SHA-256 checksums in `docs/downloads/VN_DARU_Metadata.json` remain identical across operating systems.
2. **Automated Verification:** Run `python scripts/build_portal_bundle.py --verify-checksums` to verify every downloadable CSV and PDF against its recorded byte length and SHA-256 digest.
3. **Full Pipeline Reproduction:** All data-construction, multi-task classification, index-aggregation, and econometric scripts are archived in `src_reproduce/` with pinned package versions in `requirements.txt`.
