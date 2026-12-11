"""
Curates comparative ASEAN statutory tables and 85-firm public disclosure records in `docs/downloads/`
to strictly enforce academic neutrality, clause-level source transparency, explicit FX reference dates,
removal of subjective 1-25 risk scores and `2,469x` ratios, and dated source-attributed firm disclosures.
"""

import os
import pandas as pd

FX_REF_NOTE = (
    "Illustrative conventional FX rates (not official market rates): 1 USD = 25,000 VND; "
    "1 EUR = 1.08 USD; 1 SGD = 0.745 USD; 1 THB = 0.029 USD; 1 PHP = 0.0172 USD; "
    "1 IDR = 0.000063 USD; 1 MYR = 0.226 USD"
)

COMPARATIVE_ROWS = [
    {
        "jurisdiction_code": "VN",
        "jurisdiction_name": "Vietnam (5-Year Pilot)",
        "primary_regulator": "Ministry of Finance (MoF) / State Securities Commission (SSC) & SBV",
        "min_capital_rule": "VND 10,000,000,000,000 paid-in charter capital (~USD 400.0M at 25,000 VND/USD); separate legal entity required",
        "ownership_and_prudential_rule": "At least 65% institutional equity (over 35% from >=2 commercial banks, brokerages, fund managers, insurers, or tech firms with 2 consecutive profitable years); foreign cap <=49% (Res. 05/2025/NQ-CP, Art. 8)",
        "client_custody_segregation": "Mandatory off-balance-sheet accounting segregation of client crypto-assets and fiat from VASP own assets (Circular 15/2026/TT-BTC); domestic commercial-bank VND settlement",
        "tax_and_travel_rule": "VAT-exempt; 0.1% PIT withholding per transfer value on licensed pilot venues; 20% corporate CIT (Circulars 32 & 41/2026/TT-BTC). Law 14/2022/QH15 CDD; Travel Rule technical standard pending (Q10b)",
        "unlicensed_sanctions": "Administrative fines up to VND 200M for organizations / VND 100M for individuals (Decree 284/2026/ND-CP); 6-month transition period starts after first VASP license grant",
        "source_clause_citation": "Law 71/2025/QH15 (Arts. 46-47); Resolution 05/2025/NQ-CP (Art. 8); Circular 15/2026/TT-BTC; Circulars 32 & 41/2026/TT-BTC; Decree 284/2026/ND-CP",
        "primary_source_url": "https://congbao.chinhphu.vn/van-ban/nghi-quyet-so-05-2025-nq-cp-46208.htm",
        "custody_source_url": "https://vanban.chinhphu.vn/?pageid=27160&docid=217123&classid=1",
        "verification_status": "Direct official gazette link (Res. 05 & Circ. 15); Circulars 32/41 & Decree 284 indexed in statutory corpus (clause URL unverified)",
        "fx_reference": FX_REF_NOTE,
        "last_checked_date": "2026-12-05",
        "compiled_by": "Manual statutory coding by Huynh Tan Toi & Tran Thi My Huong",
    },
    {
        "jurisdiction_code": "EU",
        "jurisdiction_name": "European Union (MiCA)",
        "primary_regulator": "National Competent Authorities (NCAs), ESMA & EBA",
        "min_capital_rule": "Higher of permanent minimum capital (EUR 150,000 Class 3 trading platform; EUR 125,000 Class 2 custody/exchange; EUR 50,000 Class 1, ~USD 162k Class 3) OR 25% of preceding-year fixed overheads (MiCA Art. 67 & Annex IV)",
        "ownership_and_prudential_rule": "Standalone CASP authorization with EU passporting (Art. 65); authorized credit institutions and MiFID investment firms may provide CASP services via 40-working-day notification (Art. 60)",
        "client_custody_segregation": "Art. 70 safeguarding of client funds (T+1 credit-institution placement, no own-account use); Art. 75 operational & DLT wallet segregation, insolvency ring-fencing, and liability for loss",
        "tax_and_travel_rule": "VAT exemption on fiat-to-payment-token exchange per CJEU Hedqvist (C-264/14); member-state CGT/CIT & DAC8 reporting. Reg. (EU) 2023/1113 EUR 0 Travel Rule floor + >EUR 1,000 self-hosted wallet check",
        "unlicensed_sanctions": "Art. 111 NCA administrative fines up to at least EUR 5M or 5% of annual turnover for Title V CASP infringements (up to 12.5% for ART/EMT; EUR 15M / 15% for Title VI market abuse)",
        "source_clause_citation": "Regulation (EU) 2023/1114 (MiCA), Arts. 60, 67, 70, 75, 111 & Annex IV; Regulation (EU) 2023/1113; CJEU Case C-264/14",
        "primary_source_url": "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32023R1114",
        "custody_source_url": "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32023R1114",
        "verification_status": "Verified direct EUR-Lex CELEX text to article level",
        "fx_reference": FX_REF_NOTE,
        "last_checked_date": "2026-12-05",
        "compiled_by": "Manual statutory coding by Huynh Tan Toi & Tran Thi My Huong",
    },
    {
        "jurisdiction_code": "SG",
        "jurisdiction_name": "Singapore",
        "primary_regulator": "Monetary Authority of Singapore (MAS)",
        "min_capital_rule": "SGD 250,000 base capital for Major Payment Institution (MPI, ~USD 186k); SGD 100,000 for Standard Payment Institution (PSA s. 13 & Payment Services Regulations reg. 8)",
        "ownership_and_prudential_rule": "Standalone Singapore-incorporated company or registered foreign company permitted; SG resident executive director & fit-and-proper controller approvals at 5%, 12%, 20% thresholds",
        "client_custody_segregation": "Statutory trust segregation of customer DPTs & moneys; >=90% cold-wallet custody; prohibition on retail staking/lending; proprietary status recognized in ByBit [2023] SGHC 199",
        "tax_and_travel_rule": "No general capital gains tax; DPT exchange exempt from 9% GST (IRAS e-Tax Guide); trading income taxed at 17% CIT. MAS Notice PSN02 zero-threshold Travel Rule wire/DPT transfer rules",
        "unlicensed_sanctions": "PSA s. 5 unlicensed payment service: fine up to SGD 250,000 and/or up to 3 years imprisonment for individuals (up to SGD 250,000 + continuing daily fines for entities)",
        "source_clause_citation": "Payment Services Act 2019 (ss. 5, 13); Payment Services Regulations; MAS Notice PSN02; ByBit Fintech Ltd v Ho Kai Xin [2023] SGHC 199",
        "primary_source_url": "https://sso.agc.gov.sg/Act/PSA2019",
        "custody_source_url": "https://www.elitigation.sg/gd/s/2023_SGHC_199",
        "verification_status": "Verified direct Singapore Statutes Online & eLitigation judgment links",
        "fx_reference": FX_REF_NOTE,
        "last_checked_date": "2026-12-05",
        "compiled_by": "Manual statutory coding by Huynh Tan Toi & Tran Thi My Huong",
    },
    {
        "jurisdiction_code": "TH",
        "jurisdiction_name": "Thailand",
        "primary_regulator": "SEC Thailand, Ministry of Finance & Bank of Thailand (BOT)",
        "min_capital_rule": "THB 100,000,000 paid-up registered capital for custodial Digital Asset Exchange (~USD 2.90M; THB 50,000,000 non-custodial DAX, per SEC Notification KorThor. 19/2561 as amended)",
        "ownership_and_prudential_rule": "Thai-incorporated company; Bank of Thailand ring-fences commercial banks from direct crypto dealing (financial groups participate through regulated subsidiaries)",
        "client_custody_segregation": "Emergency Decree B.E. 2561 Sec. 31 statutory segregation protecting client assets from operator insolvency; >=90% cold-wallet threshold for large custody; ban on client-asset lending",
        "tax_and_travel_rule": "15% statutory WHT baseline under Revenue Code Sec. 40(4)(h)-(i), subject to Royal Decrees exempting 7% VAT and qualifying retail trades on SEC-licensed DAXs; AMLO CDD rules",
        "unlicensed_sanctions": "Emergency Decree B.E. 2561 Sec. 66 unauthorized operation: 2-5 years imprisonment and fine of THB 200,000-500,000 (plus daily fine up to THB 10,000/day)",
        "source_clause_citation": "Emergency Decree on Digital Asset Businesses B.E. 2561 (2018), Secs. 31 & 66; SEC Notification KorThor. 19/2561 (capital schedule amended 2024)",
        "primary_source_url": "https://www.sec.or.th/Documents/PHS/Main/848/hearing372565en.pdf",
        "custody_source_url": "",
        "verification_status": "Primary Emergency Decree sections verified; English consolidated PDF of amended SEC capital notification unverified to direct clause URL",
        "fx_reference": FX_REF_NOTE,
        "last_checked_date": "2026-12-05",
        "compiled_by": "Manual statutory coding by Huynh Tan Toi & Tran Thi My Huong",
    },
    {
        "jurisdiction_code": "PH",
        "jurisdiction_name": "Philippines",
        "primary_regulator": "Bangko Sentral ng Pilipinas (BSP) & SEC Philippines",
        "min_capital_rule": "PHP 50,000,000 minimum paid-in capital for custodial VASP (~USD 0.86M; PHP 10,000,000 without custody, per BSP Circular No. 1108, s. 2021 / MORNBFI Sec. 902-N)",
        "ownership_and_prudential_rule": "Standalone corporation registered as MSB/VASP permitted by rule, but new regular VASP applications suspended under BSP Moratorium (Memo M-2022-035, extended by M-2025-031)",
        "client_custody_segregation": "Segregation of client virtual assets & liquid reserves under MORNBFI Sec. 902-N; non-coverage by PDIC deposit insurance codified in R.A. 11840",
        "tax_and_travel_rule": "Ordinary graduated PIT (up to 35%) / 25% corporate CIT on net gains; 12% VAT on VASP service fees. R.A. 9160 (as amended by R.A. 11521) & BSP Memo M-2023-042 Travel Rule (PHP 50,000 threshold)",
        "unlicensed_sanctions": "BSP administrative license revocation (e.g., CL-2026-013) & R.A. 7653 s. 36 sanctions; SEC unregistered securities penalties up to PHP 5M and 7-21 years imprisonment",
        "source_clause_citation": "BSP Circular No. 1108 (s. 2021, MORNBFI Sec. 902-N); BSP Memos M-2023-042 & M-2025-031; Circular Letter CL-2026-013; R.A. 11840",
        "primary_source_url": "https://www.bsp.gov.ph/Regulations/Issuances/2025/M-2025-031.pdf",
        "custody_source_url": "https://lawphil.net/statutes/repacts/ra2022/ra_11840_2022.html",
        "verification_status": "Verified direct BSP issuance PDFs (M-2025-031, M-2023-042, CL-2026-013) & LawPhil R.A. 11840",
        "fx_reference": FX_REF_NOTE,
        "last_checked_date": "2026-12-05",
        "compiled_by": "Manual statutory coding by Huynh Tan Toi & Tran Thi My Huong",
    },
    {
        "jurisdiction_code": "ID",
        "jurisdiction_name": "Indonesia",
        "primary_regulator": "Otoritas Jasa Keuangan (OJK — transferred from Bappebti Jan 2025 under UU P2SK)",
        "min_capital_rule": "IDR 100,000,000,000 paid-up capital (~USD 6.30M) and IDR 50,000,000,000 minimum equity maintenance for Digital Financial Asset Traders (PAKD, per POJK 27/2024)",
        "ownership_and_prudential_rule": "Mandatory membership in national market-infrastructure structure (Licensed Crypto Bourse CFX, Clearing House, and Depository); Bank Indonesia prohibition on crypto as payment means",
        "client_custody_segregation": "Segregated client Rupiah accounts and >=70% cold-wallet custody through OJK-licensed Crypto Asset Depository institution",
        "tax_and_travel_rule": "Under MoF Reg. PMK 50/2025 (effective 1 Aug 2025, replacing PMK 68/2022): 0.21% final PPh Art. 22 withholding on trades via domestic platforms (1% via non-appointed foreign platforms); transfer of crypto-assets itself is not subject to VAT (PPN), while platform/mining service fees are assessed separately. PPATK & POJK 8/2023 Travel Rule",
        "unlicensed_sanctions": "Law No. 4 of 2023 (UU P2SK) Art. 305 unauthorized digital financial asset business: 5-10 years imprisonment and criminal fine from IDR 1B to IDR 1T",
        "source_clause_citation": "Law No. 4 of 2023 (UU P2SK, Arts. 213-216, 305, 312); Gov. Reg. PP 49/2024; OJK Reg. POJK 27/2024; MoF Reg. PMK 50/2025 (eff. 2025-08-01)",
        "primary_source_url": "https://peraturan.bpk.go.id/Details/240203/uu-no-4-tahun-2023",
        "custody_source_url": "https://jdih.kemenkeu.go.id/dok/pmk-50-tahun-2025",
        "verification_status": "Verified direct BPK statute link (UU P2SK) & Kemenkeu JDIH link (PMK 50/2025; dated erratum 2026-12-11); POJK 27/2024 sub-article link unverified",
        "fx_reference": FX_REF_NOTE,
        "last_checked_date": "2026-12-11",
        "compiled_by": "Manual statutory coding by Huynh Tan Toi & Tran Thi My Huong",
    },
    {
        "jurisdiction_code": "MY",
        "jurisdiction_name": "Malaysia",
        "primary_regulator": "Securities Commission Malaysia (SC) & Bank Negara Malaysia (BNM)",
        "min_capital_rule": "MYR 5,000,000 base paid-up capital for RMO-DAX under SC Guidelines on Recognized Markets Ch. 15 (MYR 15,000,000 / ~USD 3.40M under revised DAX capital schedule — clause link unverified)",
        "ownership_and_prudential_rule": "Locally incorporated RMO-DAX operator; Digital Asset Custodian (DAC) registration framework; SC controller & conflict-of-interest governance",
        "client_custody_segregation": "Mandatory trust-account segregation of client moneys and digital assets with registered trustee / DAC (SC Guidelines Ch. 15)",
        "tax_and_travel_rule": "No general capital gains tax on passive retail holdings; active/revenue trading taxed under Income Tax Act 1967 s. 4(a). AMLA 2001 (Act 613) & BNM/SC zero-threshold Travel Rule",
        "unlicensed_sanctions": "Capital Markets and Services Act 2007 (CMSA) ss. 7 & 34 unauthorized market operation: fine up to MYR 10,000,000 and/or imprisonment up to 10 years",
        "source_clause_citation": "CMSA 2007 (ss. 7, 34); CMSA Prescription Order 2019 [P.U.(A) 12/2019]; SC Guidelines on Recognized Markets (Ch. 15)",
        "primary_source_url": "https://www.sc.com.my/api/documentms/download.ashx?id=9e4d86cb-889d-412d-94ec-a19b8ac5f7d7",
        "custody_source_url": "",
        "verification_status": "SC Guidelines document download link included; exact clause-level URL for post-2025 capital revision unverified",
        "fx_reference": FX_REF_NOTE,
        "last_checked_date": "2026-12-05",
        "compiled_by": "Manual statutory coding by Huynh Tan Toi & Tran Thi My Huong",
    },
]

# Strictly factual, dated, source-attributed public disclosures ONLY (all subjective commentary removed)
DATED_FIRM_DISCLOSURES = {
    "VIX": "Theo thông tin công bố ngày 28/08/2025 (CafeF) và 19/03/2026 (VnEconomy): Góp vốn thành lập CTCP Sàn giao dịch Tài sản mã hóa VIX (VIXEX, vốn điều lệ ban đầu 1.000 tỷ đồng); nộp hồ sơ giai đoạn Q1/2026.",
    "VPB": "Theo thông tin công bố ngày 23/02/2026 (TinNhanhCK) và 17/03/2026 (CafeF): Hệ sinh thái VPBankS tham gia thành lập CTCP Sàn giao dịch Tài sản mã hóa Thịnh Vượng (CAEX); nộp hồ sơ giai đoạn Q1/2026.",
    "TCB": "Theo thông tin công bố ngày 04/05/2026 (TinNhanhCK) và 07–11/11/2026 (CafeF, VnEconomy): Hệ sinh thái TCBS tham gia thành lập CTCP Sàn giao dịch Tài sản mã hóa Techcom (TCEX); Nghị quyết HĐQT TCBS ngày 05/11/2026 phê duyệt góp tối đa 1.100 tỷ đồng (11% vốn điều lệ) trong đợt chào bán cổ phần hướng tới 10.000 tỷ đồng; nộp hồ sơ giai đoạn Q1/2026.",
    "LPB": "Theo thông tin đăng ký doanh nghiệp trên CafeF (23/04/2026 & 04/05/2026): CTCP Sàn Giao dịch Tài sản mã hóa Lộc Phát Việt Nam (LPEX, thành lập 30/09/2025 bởi các cổ đông cá nhân, đổi tên thành CTCP Sàn Giao dịch Tài sản mã hóa Sacom – SCEX ngày 28/04/2026) không ghi nhận vốn góp trực tiếp của Ngân hàng TMCP Lộc Phát Việt Nam (LPB) tính đến 29/11/2026.",
    "STB": "Theo thông tin báo chí ngày 04/05/2026, 07/06/2026 và 14/10/2026 (CafeF): CTCP Sàn Giao dịch Tài sản mã hóa Sacom (SCEX, đổi tên từ LPEX ngày 28/04/2026, nâng vốn điều lệ lên 10.000 tỷ đồng tháng 10/2026 từ nguồn vốn tư nhân trong nước) có nhân sự lãnh đạo kiêm nhiệm tại Sacombank; tính đến 29/11/2026 chưa ghi nhận công bố vốn góp sở hữu trực tiếp của STB (ngày 04/12/2026 hai bên ký thỏa thuận hợp tác kết nối thanh toán).",
    "SSI": "Theo thông tin công bố ngày 05/11/2025 (CafeF) và 19/03/2026 (VnEconomy): Nâng vốn đăng ký CTCP Công nghệ số SSI (SSID) lên 1.000 tỷ đồng; nộp hồ sơ xin phép giai đoạn Q1/2026.",
    "MBB": "Theo thông tin công bố tháng 08/2025 (CafeF, VTV News): Ký biên bản ghi nhớ hợp tác kỹ thuật (MOU) với Dunamu (Hàn Quốc); chưa công bố hồ sơ pháp nhân sàn độc lập tính đến 29/11/2026.",
    "HDB": "Theo thông tin báo chí ngày 17/03/2026 (CafeF): Ghi nhận thông tin chuẩn bị dự án sàn tài sản số (HDEX); chưa nằm trong nhóm 5 hồ sơ thẩm định bước 1 công bố tháng 03/2026.",
    "ORS": "Theo công bố thông tin ngày 21/10/2025 (CafeF): Góp vốn tỷ lệ nhỏ vào doanh nghiệp liên kết lĩnh vực tài sản số; chưa nằm trong nhóm 5 hồ sơ thẩm định bước 1 công bố tháng 03/2026.",
    "VCI": "Theo nghị quyết HĐQT công bố ngày 07/11/2025 (CafeF): Chính thức dừng tham gia dự án thành lập sàn giao dịch tài sản mã hóa.",
}

DATED_FIRM_DISCLOSURES_EN = {
    "VIX": "Public disclosures dated 2025-08-28 (CafeF) & 2026-03-19 (VnEconomy): Co-founded VIX Crypto-Asset Exchange JSC (VIXEX, initial charter capital VND 1,000B); submitted Q1/2026 licensing dossier.",
    "VPB": "Public disclosures dated 2026-02-23 (TinNhanhCK) & 2026-03-17 (CafeF): VPBankS ecosystem co-founded Prosperity Crypto-Asset Exchange JSC (CAEX); submitted Q1/2026 licensing dossier.",
    "TCB": "Public disclosures dated 2026-05-04 (TinNhanhCK) & 2026-11-07 to 11-11 (CafeF, VnEconomy): TCBS ecosystem co-founded Techcom Crypto-Asset Exchange JSC (TCEX); TCBS Board Resolution dated 2026-11-05 approved subscribing up to VND 1,100B (11% stake) in TCEX's shareholder offering toward VND 10,000B; submitted Q1/2026 licensing dossier.",
    "LPB": "Corporate-registry reports on CafeF (2026-04-23 & 2026-05-04): Loc Phat Vietnam Crypto-Asset Exchange JSC (LPEX, incorporated 2025-09-30 by individual shareholders and renamed Sacom Crypto-Asset Exchange JSC – SCEX on 2026-04-28) records zero direct equity ownership by listed LPBank (LPB) through 2026-11-29.",
    "STB": "Media reports dated 2026-05-04, 2026-06-07 & 2026-10-14 (CafeF): Sacom Crypto-Asset Exchange JSC (SCEX, renamed from LPEX on 2026-04-28; raised private domestic charter capital to VND 10,000B in Oct 2026) shares overlapping executive personnel with Sacombank; no direct equity stake disclosed by listed STB through 2026-11-29 (payment-integration agreement signed 2026-12-04).",
    "SSI": "Public disclosures dated 2025-11-05 (CafeF) & 2026-03-19 (VnEconomy): Raised registered charter capital of SSI Digital Technology JSC (SSID) to VND 1,000B; submitted Q1/2026 licensing dossier.",
    "MBB": "Public reports in Aug 2025 (CafeF, VTV News): Signed technical cooperation MOU with Dunamu (South Korea); no standalone domestic exchange licensing dossier publicly disclosed through 2026-11-29.",
    "HDB": "Media report dated 2026-03-17 (CafeF): Reported preparatory digital-asset exchange initiative (HDEX); not among the five stage-1 dossiers publicly confirmed in March 2026.",
    "ORS": "Corporate disclosure dated 2025-10-21 (CafeF): Acquired minority stake in a digital-asset affiliate; not among the five stage-1 dossiers publicly confirmed in March 2026.",
    "VCI": "Board resolution disclosed 2025-11-07 (CafeF): Formally terminated participation in establishing a crypto-asset exchange.",
}


def main():
    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    dl_dir = os.path.join(repo_root, "docs", "downloads")

    # 1. Clean comparative 7-jurisdiction table (zero subjective 1-25 risk scores, zero 2,469x multiple)
    df_comp = pd.DataFrame(COMPARATIVE_ROWS)
    out_comp = os.path.join(dl_dir, "tab_asean_eu_capital_and_custody_comparison.csv")
    df_comp.to_csv(out_comp, index=False, encoding="utf-8", lineterminator="\n")

    # 2. Clean 36-item pilot ASEAN legal ledger (apply dated 2026-12-11 erratum on ID AQ5 PMK 50/2025)
    p_led36 = os.path.join(dl_dir, "tab_asean_daru_harmonized_ledger_36.csv")
    if os.path.isfile(p_led36):
        df36 = pd.read_csv(p_led36)
        if "verification_tag" in df36.columns:
            df36 = df36.drop(columns=["verification_tag"])
        mask_id_aq5 = (df36["country"] == "ID") & (df36["question_code"] == "AQ5")
        df36.loc[mask_id_aq5, "harmonized_question"] = "Final withholding tax regime & post-OJK VAT exemption on crypto-asset transfers (PMK 50/2025 replacing PMK 68/2022)"
        df36.loc[mask_id_aq5, "resolved_instrument"] = "PMK 50/2025 eff. 2025-08-01 (0.21% final PPh 22 domestic; crypto transfer exempt from PPN, platform fees separate)"
        df36.loc[mask_id_aq5, "re_resolved_date"] = "2025-08-01"
        df36.loc[mask_id_aq5, "status_nov2026"] = "RESOLVED"
        df36.loc[mask_id_aq5, "verified_url"] = "https://jdih.kemenkeu.go.id/dok/pmk-50-tahun-2025"
        df36["source_verification_status"] = df36["verified_url"].apply(
            lambda u: "Direct document URL provided" if pd.notna(u) and str(u).strip() else "Text coded from corpus/gazette; direct clause URL unverified"
        )
        df36.loc[mask_id_aq5, "source_verification_status"] = "Direct Kemenkeu JDIH URL provided (dated erratum 2026-12-11)"
        df36["last_checked_date"] = "2026-12-05"
        df36.loc[mask_id_aq5, "last_checked_date"] = "2026-12-11"
        df36["compiled_by"] = "Manual coding by Huynh Tan Toi & Tran Thi My Huong"
        df36.to_csv(p_led36, index=False, encoding="utf-8", lineterminator="\n")

    # 3. Clean 11-item enforcement log (replace opaque tags, distinguish index URL vs direct PDF/judgment URL)
    p_enf = os.path.join(dl_dir, "tab_asean_verified_enforcement_events.csv")
    if os.path.isfile(p_enf):
        dfe = pd.read_csv(p_enf)
        for drop_c in ["ldh_source", "verification_tag"]:
            if drop_c in dfe.columns:
                dfe = dfe.drop(columns=[drop_c])

        def _enf_status(u):
            s = str(u).strip() if pd.notna(u) else ""
            if not s:
                return "Official instrument cited; direct clause URL unverified"
            if s.endswith("/Enforce/"):
                return "Regulator enforcement portal index (item-specific permalink unverified)"
            return "Direct official PDF or court judgment URL"

        dfe["source_verification_status"] = dfe["verified_url"].apply(_enf_status)
        dfe["last_checked_date"] = "2026-12-05"
        dfe["compiled_by"] = "Manual coding by Huynh Tan Toi & Tran Thi My Huong"
        dfe.to_csv(p_enf, index=False, encoding="utf-8", lineterminator="\n")

    # 4. Clean 85-firm dossier CSV in docs/downloads/ (strictly dated public disclosures only; VI + pure-EN editions)
    p_f85 = os.path.join(dl_dir, "tab_b3_v22_firm_consortium_dossiers_85.csv")
    p_f85_en = os.path.join(dl_dir, "tab_b3_v22_firm_consortium_dossiers_85_EN.csv")
    if os.path.isfile(p_f85):
        dff = pd.read_csv(p_f85)
        src_str = "Public VAS Q3/2024 financial statements retrieved via Vietcap IQ-Insight & Simplize (accessed 2026-12-01)"
        dff["verified_pilot_consortium_note"] = dff["ticker"].map(lambda t: DATED_FIRM_DISCLOSURES.get(str(t), ""))
        dff["financial_data_source"] = src_str
        dff.to_csv(p_f85, index=False, encoding="utf-8", lineterminator="\n")

        dff_en = dff.copy()
        dff_en["verified_pilot_consortium_note"] = dff_en["ticker"].map(lambda t: DATED_FIRM_DISCLOSURES_EN.get(str(t), ""))
        dff_en.to_csv(p_f85_en, index=False, encoding="utf-8", lineterminator="\n")

    print("[OK] Curated ASEAN comparative tables & 85-firm public disclosure tables (VI + EN) in docs/downloads/.")


if __name__ == "__main__":
    main()
