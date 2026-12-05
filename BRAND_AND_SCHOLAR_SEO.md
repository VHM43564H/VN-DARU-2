# VN-DARU / ASEAN-DARU — Repository Citation, Persistent Identifiers & Metadata Standard

**Authors:**
1. **Huynh Tan Toi** — Agribank, Ho Chi Minh City, Vietnam (`Huynhtantoi.law@gmail.com`; ORCID: `https://orcid.org/0009-0008-2542-6645`)
2. **Tran Thi My Huong** *(Corresponding Author)* — Faculty of Economic Law, Banking University of Ho Chi Minh City, Vietnam (`Huongttm@hub.edu.vn`; ORCID: `https://orcid.org/0009-0000-8579-680X`)

---

## 1. Persistent Identifier & Naming Convention

To maintain consistent bibliographic indexing across Zenodo, OpenAlex, and public repositories, all dataset releases (`v2.3.5+`) and replication scripts adhere to a uniform identifier convention:

| Resource | Canonical Title / Identifier |
|---|---|
| **Zenodo Archive DOI (`v2.3.5`)** | `https://doi.org/10.5281/zenodo.24855725` (Concept DOI: `10.5281/zenodo.24855724`) |
| **Fixed Dataset Release Tag** | `https://github.com/VHM43564H/VN-DARU-2/releases/tag/v2.3.5` |
| **Source & Replication Repository** | `https://github.com/VHM43564H/VN-DARU-2` |
| **Public Data Observatory** | `https://vhm43564h.github.io/VN-DARU-2/` |
| **Dataset Archive Title** | `VN-DARU and VN-DARA: Weekly and Monthly Indices of Digital-Asset Regulatory Uncertainty and Regulatory Attention in Vietnam, 2021–2026 (Release v2.3.5)` |
| **Technical Policy Brief Series** | `VN-DARU Policy Brief — Issue No. 01 (2026 H2, v2.3.5): Vietnam Digital-Asset Regulatory Uncertainty Monitor` |

---

## 2. Standard Bibliographic Metadata (`v2.3.5`)

- **Temporal Coverage:** `2021-01-04` through `2026-11-29` (`308` complete ISO Monday–Sunday weeks, week-start dates `2021-01-04` to `2026-11-23`; `71` calendar months).
- **Archive Scope:** `3,573,983` XML sitemap entries across a selected panel of `10` Vietnamese national outlets, supplemented by `13,772,017` Vietnamese-language GDELT v2 Global Knowledge Graph records (`24,765` non-flagship candidate URLs).
- **License:** Creative Commons Attribution 4.0 International (`CC-BY-4.0`). Copyrighted full-text newspaper prose is excluded from all public files; public verification files distribute URLs, timestamps, outlet identifiers, SHA-256 text hashes, and classification probabilities.
- **JEL Classifications:** `G14, G18, G21, G24, G28, K22, C55`.

---

## 3. Replication & Checksum Verification

1. **Line-Ending Immutability:** `.gitattributes` enforces binary byte-preservation (`*.csv -text`) across Windows, macOS, and Linux so SHA-256 checksums in `docs/downloads/VN_DARU_Metadata.json` remain identical across operating systems.
2. **Automated Verification:** Run `python scripts/build_portal_bundle.py --verify-checksums` to verify every downloadable CSV and PDF against its recorded byte length and SHA-256 digest.
3. **Full Pipeline Reproduction:** All data-construction, multi-task classification, index-aggregation, and econometric scripts are archived in `src_reproduce/` with pinned package versions in `requirements.txt`.
