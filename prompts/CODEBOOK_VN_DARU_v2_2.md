# VN-DARU Codebook v2.2 — Hierarchical Annotation Protocol for Vietnamese Digital-Asset News

**Version:** `v2.2` (2026-12-02)  
**Authors:** Huynh Tan Toi (Agribank) & Tran Thi My Huong (Banking University of Ho Chi Minh City)  
**Input Unit:** Exact normalized text observed by the text classifier (`Title + Lead + Clean <article> Body` when `content_tier == full_body`; `Title + Lead/Slug` otherwise). Annotators must judge strictly from the provided text without external knowledge.

---

## 1. Hierarchical Structure (`DARU ⊆ DARA ⊆ REG`)

Every article $a$ is evaluated across six hierarchical levels. Hard logical constraints apply:
- If `1_is_reg == 0`, then `2_is_vn_reg = 0`, `3_is_vn_strict_u = 0`, all `4a..4d = 0`, `5a..5b = 0`.
- If `2_is_vn_reg == 0` (foreign-only regulatory story), then `3_is_vn_strict_u = 0` and all domestic sub-topics `4a..4d = 0`.
- If `6_crime_only == 1` (standalone retail scam/arrest police blotter with no policy/rulemaking content), then `3_is_vn_strict_u = 0` (`DARU ⊆ DARA \ CrimeOnly`).

---

## 2. Label Definitions, Edge-Case Rules, and 3 Examples per Core Label

### Label `1_is_reg` — Any Digital-Asset Regulatory / Legal / Policy Content (`{0, 1}`)
- **Definition:** Equals `1` if the article substantively discusses laws, decrees, circulars, government directives, parliamentary debates, central-bank/securities supervision, licensing, taxation, accounting standards, AML/KYC rules, or law-enforcement actions concerning digital assets, crypto-assets, virtual currencies, stablecoins, CBDCs, or VASPs (in any country). Equals `0` for pure market price commentary, technical blockchain tutorials, corporate IT awards, or unrelated articles that merely contain a crypto word in passing.
- **Edge Cases:**
  1. *Market price recap mentioning "Fed interest rates":* `0` unless crypto regulation (e.g., SEC ETF approval, MiCA, Vietnam MoF) is discussed.
  2. *Omnibus law article (e.g., Law on Digital Technology Industry):* `1` only if digital/crypto-assets are mentioned in the text; `0` if purely about semiconductors/AI.
- **Examples:**
  - `1`: *"Bộ Tài chính lấy ý kiến dự thảo thông tư thuế đối với giao dịch tài sản mã hóa"*
  - `1`: *"SEC chính thức phê duyệt 11 quỹ ETF Bitcoin giao ngay tại Mỹ"*
  - `0`: *"Giá Bitcoin vượt 95.000 USD nhờ dòng vốn tổ chức tăng mạnh trong tuần qua"*

### Label `2_is_vn_reg` (`VN-DARA`) — Domestic Vietnam Digital-Asset Regulatory Attention (`{0, 1}`)
- **Definition:** Equals `1` if `1_is_reg == 1` AND the regulatory action, debate, compliance obligation, or enforcement directly involves **Vietnamese state authorities** (National Assembly, Government, Prime Minister, MoF, SBV, SSC/UBCKNN, Ministry of Public Security, courts), **Vietnamese legal instruments** (Decision 1255, Directive 02/CT-NHNN, Directive 05/CT-TTg, Law 71/2025/QH15, Resolution 222, Resolution 05/2025/NQ-CP, Decision 96/QD-BTC, Circulars 15/32/41/2026/TT-BTC, Decree 284/2026/ND-CP), or **domestic regulatory compliance in Vietnam**.
- **Edge Cases:**
  1. *Translated foreign news (U.S. SEC vs. Binance/Ripple, EU MiCA, China ban, El Salvador):* `0` unless the article explicitly analyzes legal/policy implications for Vietnam or quotes Vietnamese officials/lawyers on domestic rulemaking (`MIXED` $\to$ `1`).
  2. *Foreign VASP (e.g., Binance, Tether) mentioned solely in global context:* `0`; if discussed regarding licensing/tax/KYC compliance in Vietnam: `1`.
- **Examples:**
  - `1`: *"Chính phủ ban hành Nghị quyết 05/2025/NQ-CP thí điểm thị trường tài sản mã hóa"*
  - `1`: *"Thông tư 32/2026/TT-BTC ấn định mức thuế TNCN 0,1% với chuyển nhượng tài sản mã hóa"*
  - `0`: *"Châu Âu chính thức áp dụng đạo luật MiCA siết chặt quản lý stablecoin"*

### Label `3_is_vn_strict_u` (`VN-DARU`) — Strict Domestic Policy Uncertainty ($D \times R \times U$, `{0, 1}`)
- **Definition:** Equals `1` ONLY IF `2_is_vn_reg == 1`, `6_crime_only == 0`, AND the text expresses **genuine, unresolved policy/regulatory uncertainty, legal ambiguity, open rule-making debate, pending licensing outcomes, or compliance indeterminacy** in Vietnam.
- **Mandatory Requirement for Annotators:** Whenever `3_is_vn_strict_u == 1`, the annotator MUST identify: (a) **what concrete legal/regulatory question remains unresolved**, and (b) **which economic actor is affected** (e.g., applicant VASP consortia, retail traders, commercial banks), supported by an explicit textual cue.
- **Synchronized Uncertainty Lexicon Note (Aligned with `RE_EXPLICIT_UNCERTAINTY` in Code):** Explicit Vietnamese uncertainty cues include *bất định, chưa rõ, chưa có quy định, khoảng trống pháp lý, vùng xám, dự thảo, đang soạn thảo, lấy ý kiến, đề xuất, kiến nghị, cân nhắc, băn khoăn, lo ngại, rủi ro pháp lý, vướng mắc, lúng túng, thách thức pháp lý, chờ hướng dẫn, chưa được cấp phép*. Note that neutral administrative nouns such as *"thí điểm"* (pilot) or *"lộ trình"* (roadmap) **do NOT by themselves trigger `strict_u = 1`** when an article merely summarizes settled rules or explains an already-enacted circular without open ambiguity.
- **Edge Cases:**
  1. *Pure factual explainer of a newly enacted rule (e.g., "Chi tiết mức thuế 0,1% theo Thông tư 32/2026/TT-BTC có hiệu lực từ 27/3"):* `2_is_vn_reg = 1`, **`3_is_vn_strict_u = 0`** (the rule clarifies obligations; no unresolved ambiguity is raised).
  2. *Article reporting an enacted framework while highlighting unresolved implementation gaps (e.g., "Nghị quyết 05 mở đường nhưng doanh nghiệp vẫn chờ hướng dẫn thuế và kế toán"):* `3_is_vn_strict_u = 1` (open tax/accounting question affecting VASPs).
  3. *Police arrest of a Ponzi crypto ring with no regulatory rulemaking discussion:* `6_crime_only = 1`, `3_is_vn_strict_u = 0`.
- **Examples:**
  - `1`: *"Dự thảo khung thuế tài sản số: Nên áp mức 0,1% trên giá trị giao dịch hay 20% lợi nhuận ròng?"* (Open question: tax base/rate; Actor: traders & VASPs).
  - `1`: *"Nhiều công ty chứng khoán tăng vốn chờ tiêu chí xét duyệt 5 giấy phép sàn tài sản mã hóa đầu tiên"* (Open question: license quota selection; Actor: applicant brokerages).
  - `0`: *"Bộ Tài chính ban hành Thông tư 15/2026/TT-BTC hướng dẫn chế độ kế toán tài sản mã hóa từ ngày 4/3/2026"* (Routine factual promulgation summary; zero ambiguity expressed).

---

## 3. Domestic Statutory Sub-Topics (`4a..4d`, Non-Exclusive When `2_is_vn_reg == 1`)
- **`4a_sub_lic` (Licensing & Sandbox):** Pilot exchange licensing, VASP entry conditions (`10,000B VND` capital, institutional shareholders), IFC sandboxes (Res 222, Res 05, Dec 96), custody/issuance market structure.
- **`4b_sub_aml` (AML/FATF & Supervision):** Anti-money laundering, FATF grey list, e-KYC/biometrics, Travel Rule, unlicensed platform enforcement, Decree 284/2026 administrative sanctions.
- **`4c_sub_tax` (Tax & Accounting):** PIT/CIT/VAT treatment of crypto transfers (Circulars 32 & 41/2026/TT-BTC) and VAS accounting/custody segregation (Circular 15/2026/TT-BTC).
- **`4d_sub_prop` (Property & Payment):** Civil Code Art. 105 property recognition (Law 71/2025/QH15), civil ownership disputes, SBV payment-instrument ban (Directive 02/CT-NHNN), CBDC/monetary sovereignty.

---

## 4. Announcement Direction (`5a_creating`, `5b_resolving`) & Crime Blotter (`6_crime_only`)
- **`5a_creating = 1`:** Domestic regulatory coverage raising new policy questions, unfinalized drafts, compliance hurdles, or tightening uncertainty.
- **`5b_resolving = 1`:** Domestic regulatory coverage announcing formal enactment, promulgation, effective entry into force, or clear procedural guidance resolving prior ambiguity.
- **`6_crime_only = 1`:** Standalone police/court blotter on retail crypto fraud, scam rings, gambling, or arrests lacking substantive regulatory rulemaking discussion.
