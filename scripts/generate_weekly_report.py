"""
VN-DARU Automated Monday Weekly Intelligence & Monitoring Report Generator (v2.4)
---------------------------------------------------------------------------------
Runs automatically every Monday (08:00 ICT) after `weekly_incremental_update.py`
to generate vivid, news-responsive bilingual (VI / EN) weekly briefings grounded
directly in:
  1. Weekly index & sub-index dynamics (`VN_DARU_Weekly_Index.csv`, `VN_DARU_10Papers_Panel.csv`)
  2. Live week-specific newspaper URLs & ML topic signals (`VN_DARU_Article_Manifest_Public.csv`
     — 100% copyright-safe URL slug decoding + direct links to original national outlets)
  3. Active implementation bottlenecks in the 19-question statutory ledger (`tab_licensing_open_questions_ledger.csv`)

Outputs generated in `VN-DARU-2/`:
  - `docs/data/vndaru_weekly_report.json` & `docs/data/vndaru_weekly_report.js`
  - `docs/reports/VN_DARU_Weekly_Report_Latest.html`
  - `docs/reports/VN_DARU_Weekly_Report_Latest.pdf` (2-page 300-DPI vector PDF)
  - `docs/reports/VN_DARU_Weekly_Report_Latest.md` + `docs/reports/archive/VN_DARU_Report_<week>.md`
"""

import datetime as dt
import json
import os
import re
import textwrap
from urllib.parse import urlparse
import urllib.request

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
import numpy as np
import pandas as pd
from scipy.stats import gamma as sp_gamma

OUTLET_META = [
    ("BaoChinhPhu", "Bao Chinh phu", "Báo Chính phủ"),
    ("NhanDan", "Nhan Dan", "Nhân Dân"),
    ("CafeF", "CafeF", "CafeF"),
    ("VnEconomy", "VnEconomy", "VnEconomy"),
    ("TinNhanhCK", "Tin Nhanh Chung Khoan", "Tin Nhanh Chứng Khoán"),
    ("TuoiTre", "Tuoi Tre", "Tuổi Trẻ"),
    ("ThanhNien", "Thanh Nien", "Thanh Niên"),
    ("DanTri", "Dan Tri", "Dân Trí"),
    ("VietNamNet", "VietNamNet", "VietNamNet"),
    ("VTV", "VTV News", "VTV News"),
]
OUTLET_VI_MAP = {c: vi for c, _, vi in OUTLET_META}
OUTLET_EN_MAP = {c: en for c, en, _ in OUTLET_META}

# Longest-phrase-first Vietnamese financial & legal slug restoration dictionary
SLUG_PHRASE_DICT = [
    ("ap-luc-lai-suat-tu-fed-de-nang-len-gia", "Áp lực lãi suất từ Fed đè nặng lên giá"),
    ("tang-an-phat-tu-voi-toi-lam-nhuc-nguoi-khac", "Tăng án phạt tù với tội làm nhục người khác,"),
    ("luat-cong-nghiep-cong-nghe-so", "Luật Công nghiệp Công nghệ số"),
    ("thi-truong-thi-diem", "thị trường thí điểm"),
    ("san-giao-dich-tai-san-ma-hoa", "sàn giao dịch tài sản mã hóa"),
    ("san-giao-dich-tien-so", "sàn giao dịch tiền số"),
    ("tai-san-ma-hoa", "tài sản mã hóa"),
    ("tien-ma-hoa", "tiền mã hóa"),
    ("tien-ky-thuat-so", "tiền kỹ thuật số"),
    ("dong-tien-so", "đồng tiền số"),
    ("san-tien-so", "sàn tiền số"),
    ("tai-san-so-huu-tri-tue", "tài sản sở hữu trí tuệ"),
    ("tai-san-so", "tài sản số"),
    ("tai-san-ao", "tài sản ảo"),
    ("tien-so", "tiền số"),
    ("tien-ao", "tiền ảo"),
    ("bo-luat-hinh-su", "Bộ luật Hình sự"),
    ("phap-nhan-thuong-mai", "pháp nhân thương mại"),
    ("bo-tai-chinh", "Bộ Tài chính"),
    ("ngan-hang-nha-nuoc", "Ngân hàng Nhà nước"),
    ("uy-ban-chung-khoan", "Ủy ban Chứng khoán"),
    ("chinh-phu", "Chính phủ"),
    ("quoc-hoi", "Quốc hội"),
    ("thu-tuong", "Thủ tướng"),
    ("nghi-quyet-05", "Nghị quyết 05"),
    ("nghi-dinh", "Nghị định"),
    ("thong-tu", "Thông tư"),
    ("du-thao", "dự thảo"),
    ("sua-doi", "sửa đổi"),
    ("bo-sung-toi-danh", "bổ sung tội danh"),
    ("toi-danh", "tội danh"),
    ("khuon-kho-phap-ly", "khuôn khổ pháp lý"),
    ("hanh-lang-phap-ly", "hành lang pháp lý"),
    ("khung-phap-ly", "khung pháp lý"),
    ("phap-ly", "pháp lý"),
    ("chong-rua-tien", "chống rửa tiền"),
    ("rua-tien", "rửa tiền"),
    ("kiem-soat", "kiểm soát"),
    ("giao-dich", "giao dịch"),
    ("san-nuoc-ngoai", "sàn nước ngoài"),
    ("vi-ca-nhan", "ví cá nhân"),
    ("nha-dau-tu", "nhà đầu tư"),
    ("co-kip-khoi-dong", "có kịp khởi động"),
    ("khoi-dong", "khởi động"),
    ("thang-cuoi-nam", "tháng cuối năm"),
    ("cuoi-nam", "cuối năm"),
    ("trong-thang", "trong tháng"),
    ("co-the-bi-phat-toi", "có thể bị phạt tới"),
    ("bi-phat-toi", "bị phạt tới"),
    ("xu-phat", "xử phạt"),
    ("vi-pham-ve", "vi phạm về"),
    ("vi-pham", "vi phạm"),
    ("lap-khuon-kho", "lập khuôn khổ"),
    ("cho-tai-san", "cho tài sản"),
    ("siet-kiem-soat", "siết kiểm soát"),
    ("voi-giao-dich", "với giao dịch"),
    ("qua-san", "qua sàn"),
    ("va-vi", "và ví"),
    ("mot-san", "một sàn"),
    ("doi-mat", "đối mặt"),
    ("hang-trieu-usd", "hàng triệu USD"),
    ("ty-dong", "tỷ đồng"),
    ("trieu-usd", "triệu USD"),
    ("cap-phep", "cấp phép"),
    ("thi-diem", "thí điểm"),
    ("trung-tam-tai-chinh", "Trung tâm Tài chính"),
    ("han-quoc", "Hàn Quốc"),
    ("hoa-ky", "Hoa Kỳ"),
    ("trung-quoc", "Trung Quốc"),
    ("hong-kong", "Hồng Kông"),
    ("nhat-ban", "Nhật Bản"),
    ("chau-au", "Châu Âu"),
    ("singapore", "Singapore"),
    ("thai-lan", "Thái Lan"),
    ("viet-nam", "Việt Nam"),
    ("bitcoin", "Bitcoin"),
    ("ethereum", "Ethereum"),
    ("blockchain", "Blockchain"),
    ("stablecoin", "Stablecoin"),
    ("dogecoin", "Dogecoin"),
    ("nvidia", "Nvidia"),
    ("lai-suat", "lãi suất"),
    ("ap-luc", "áp lực"),
    ("thi-truong", "thị trường"),
    ("lua-dao", "lừa đảo"),
    ("bat-tam-giam", "bắt tạm giam"),
    ("khoi-to", "khởi tố"),
    ("sup-do", "sụp đổ"),
    ("mat-trang", "mất trắng"),
    ("nguy-co", "nguy cơ"),
    ("chinh-sach", "chính sách"),
    ("thue", "thuế"),
    ("ke-toan", "kế toán"),
    ("ngan-hang", "ngân hàng"),
    ("chung-khoan", "chứng khoán"),
    ("doanh-nghiep", "doanh nghiệp"),
]


def decode_slug_to_headline_vi(url: str) -> str:
    path = urlparse(str(url)).path.strip("/")
    seg = path.split("/")[-1] if path else ""
    seg = re.sub(r"\.(chn|htm|html|aspx)$", "", seg, flags=re.I)
    seg = re.sub(r"-(?:post)?\d{6,20}$", "", seg, flags=re.I)
    seg = re.sub(r"-\d{5,}$", "", seg)
    s = f"-{seg.lower()}-"
    for k_slug, vi_phrase in SLUG_PHRASE_DICT:
        s = s.replace(f"-{k_slug}-", f" {vi_phrase} ")
        s = s.replace(f"-{k_slug}", f" {vi_phrase}")
        s = s.replace(f"{k_slug}-", f"{vi_phrase} ")
    s = re.sub(r"[-_]+", " ", s).strip()
    s = re.sub(r"\s+", " ", s)
    if not s:
        return url
    return s[0].upper() + s[1:]


def classify_story_theme(url: str, row: pd.Series) -> tuple[str, str, str, str]:
    """Returns `(category_vi, category_en, clean_digest_vi, clean_digest_en)` with 100% natural diacritics."""
    u = str(url).lower()
    is_vn = int(row.get("pred_2_is_vn_reg", 0)) == 1
    is_crime = int(row.get("pred_6_crime_only", 0)) == 1 or any(x in u for x in ("lua-dao", "bat-tam-giam", "chiem-doat", "shark-binh"))
    is_fgn_geo = any(x in u for x in ("han-quoc", "hoa-ky", "sec-", "fed-", "-fed-", "mica", "chau-au", "singapore", "hong-kong", "nhat-ban", "trung-quoc"))

    if is_crime:
        return (
            "Thực thi Hình sự & Cảnh báo Gian lận",
            "Fraud & Enforcement Blotter",
            "Điều tra, xử lý hành vi lừa đảo chiếm đoạt tài sản qua dự án và sàn tiền ảo không phép",
            "investigation and prosecution of unlicensed crypto investment fraud schemes",
        )
    if is_fgn_geo or not is_vn:
        if "han-quoc" in u and ("rua-tien" in u or "san-nuoc-ngoai" in u):
            return (
                "Pháp lý Quốc tế (Hàn Quốc / AML)",
                "International Regulation (South Korea AML)",
                "Hàn Quốc siết kiểm soát chống rửa tiền đối với giao dịch tiền mã hóa qua sàn nước ngoài và ví cá nhân",
                "South Korea tightening AML controls on cross-border crypto exchanges and self-hosted wallets",
            )
        if "han-quoc" in u:
            return (
                "Pháp lý Quốc tế (Hàn Quốc)",
                "International Regulation (South Korea)",
                "Hàn Quốc thiết lập và hoàn thiện khuôn khổ pháp lý quản lý thị trường tài sản mã hóa",
                "South Korea advancing its institutional regulatory framework for digital assets",
            )
        if "fed" in u or "lai-suat" in u:
            return (
                "Vĩ mô Quốc tế & Thanh khoản Crypto",
                "Global Macro & Crypto Liquidity",
                "Áp lực lãi suất từ Cục Dự trữ Liên bang Mỹ (Fed) tác động lên thanh khoản và giá Bitcoin",
                "Federal Reserve interest-rate expectations pressuring global Bitcoin liquidity and valuation",
            )
        if "sup-do" in u or "mat-trang" in u:
            return (
                "Rủi ro Sàn Quốc tế & Bảo vệ Nhà đầu tư",
                "Offshore Platform Solvency Risk",
                "Cảnh báo rủi ro mất thanh khoản tại sàn giao dịch tiền số quốc tế và nguy cơ thiệt hại cho nhà đầu tư",
                "insolvency warning on an offshore crypto platform highlighting retail custody vulnerability",
            )
        if "bitcoin" in u or "dogecoin" in u or "tien-so" in u or "tien-ma-hoa" in u:
            return (
                "Diễn biến Thị trường Tài sản Số Toàn cầu",
                "Global Crypto Market Dynamics",
                "Biến động giá, dòng vốn quốc tế và tâm lý thận trọng trên thị trường tài sản mã hóa toàn cầu",
                "global crypto-asset price volatility, capital flows, and shifting investor sentiment",
            )
        return (
            "Chuyển động Chính sách Quốc tế",
            "Global Regulatory Developments",
            "Cập nhật xu hướng giám sát pháp lý và quản trị rủi ro tài sản số tại các thị trường quốc tế",
            "foreign digital-asset supervisory and cross-border regulatory developments",
        )
    if any(x in u for x in ("phap-nhan-thuong-mai", "20-ty-dong")):
        return (
            "Dự thảo Hình sự hóa & Chế tài Pháp nhân",
            "Corporate Criminal Liability Proposals",
            "Đề xuất phạt tiền tới 20 tỷ đồng đối với pháp nhân thương mại vi phạm quy định về tài sản mã hóa",
            "proposals imposing corporate criminal fines up to 20 billion VND for digital-asset offenses",
        )
    if any(x in u for x in ("bo-luat-hinh-su", "bo-sung-toi-danh", "toi-danh")):
        return (
            "Sửa đổi Bộ luật Hình sự về Tài sản Mã hóa",
            "Penal Code Crypto-Offense Amendments",
            "Đề xuất bổ sung các tội danh chuyên biệt về tài sản mã hóa trong dự thảo Bộ luật Hình sự sửa đổi",
            "draft Penal Code amendments introducing dedicated criminal offenses for crypto-asset violations",
        )
    if any(x in u for x in ("co-kip-khoi-dong", "khoi-dong", "thang-cuoi-nam")):
        return (
            "Tiến độ Vận hành Sàn Thí điểm",
            "Pilot Exchange Launch Timeline",
            "Thảo luận về tiến độ thẩm định hồ sơ và khả năng vận hành thị trường thí điểm tài sản mã hóa vào cuối năm",
            "market assessment of whether Vietnam's pilot crypto-asset trading venue will launch before year-end",
        )
    if any(x in u for x in ("thi-diem", "cap-phep", "nghi-quyet-05", "san-giao-dich", "96-qd")):
        return (
            "Cấp phép & Chuẩn bị Liên danh Sàn VASP",
            "Pilot Licensing & Consortium Readiness",
            "Tiến trình chuẩn bị vốn, hạ tầng công nghệ và hồ sơ xin cấp phép sàn giao dịch tài sản mã hóa thí điểm",
            "institutional consortium capital and infrastructure preparation under Resolution 05 pilot rules",
        )
    if any(x in u for x in ("thue", "ke-toan", "32-2026", "41-2026", "15-2026")):
        return (
            "Chính sách Thuế & Kế toán Lưu ký",
            "Taxation & Custody Accounting",
            "Hướng dẫn thực thi thuế chuyển nhượng 0,1% và nguyên tắc kế toán tách biệt tài sản lưu ký khách hàng",
            "implementation of 0.1% transfer withholding tax and off-balance-sheet client custody accounting",
        )
    if any(x in u for x in ("rua-tien", "fatf", "kyc", "vi-ca-nhan")):
        return (
            "Phòng chống Rửa tiền (AML / Travel Rule)",
            "AML/CFT & Travel Rule",
            "Siết chặt định danh khách hàng (e-KYC), truy vết dòng tiền và tuân thủ chuẩn chống rửa tiền FATF",
            "strengthening e-KYC verification, on-chain tracing, and FATF anti-money-laundering compliance",
        )
    return (
        "Chính sách Tài sản Số & Kinh tế Số Nội địa",
        "Domestic Digital-Asset Policy",
        "Hoàn thiện hành lang pháp lý và quản trị tài sản số trong tiến trình phát triển kinh tế số quốc gia",
        "ongoing refinement of domestic digital-asset governance and institutional rules",
    )


def _jeffreys_bounds_scaled(y_cnt: float, denom: float, mu_per10k: float) -> tuple[float, float]:
    y = max(0.0, float(y_cnt))
    lo_c = 0.0 if y == 0.0 else float(sp_gamma.ppf(0.025, y + 0.5, scale=1.0))
    hi_c = float(sp_gamma.ppf(0.975, y + 0.5, scale=1.0))
    mult = 100.0 * (10000.0 / max(float(denom), 1.0)) / max(float(mu_per10k), 1e-6)
    return round(lo_c * mult, 2), round(hi_c * mult, 2)


def _active_series_vec(wk: pd.DataFrame) -> np.ndarray:
    obs = wk["VN_DARU"].values.astype(float)
    rt = wk["VN_DARU_Realtime_OneSided"].values.astype(float) if "VN_DARU_Realtime_OneSided" in wk.columns else obs
    return np.where(np.isnan(obs), rt, obs)


def extract_recent_media_signals(dl_dir: str, target_week: str, recent_weeks: list[str]) -> tuple[list[dict], list[dict]]:
    """Extracts week-specific & trailing 4-week media signals directly from prose-free public manifest."""
    man_p = os.path.join(dl_dir, "VN_DARU_Article_Manifest_Public.csv")
    if not os.path.isfile(man_p):
        return [], []
    df_m = pd.read_csv(man_p, low_memory=False)
    df_m = df_m[df_m["in_sitemap_10"] == True].copy()
    if "is_unique_paper_story_week" in df_m.columns:
        df_m = df_m[df_m["is_unique_paper_story_week"] == 1]

    def _rows_to_signals(sub_df: pd.DataFrame, limit: int = 16) -> list[dict]:
        if sub_df.empty:
            return []
        sub_df = sub_df.copy()
        sub_df["u_low"] = sub_df["url"].astype(str).str.lower()
        sub_df["intl_policy_boost"] = sub_df["u_low"].apply(
            lambda u: 1.35 if any(k in u for k in ("han-quoc", "mica", "chau-au", "singapore", "sec-", "luat", "khuon-kho", "rua-tien")) else 0.0
        )
        sub_df["rank_score"] = (
            sub_df["pred_3_is_vn_strict_u"] * 3.0
            + sub_df["pred_2_is_vn_reg"] * 1.8
            + sub_df["intl_policy_boost"]
            + sub_df["pred_1_is_reg"] * 0.9
            + sub_df["prob_3_is_vn_strict_u"]
        )
        sub_df = sub_df.sort_values(["pub_date", "rank_score"], ascending=[False, False]).head(limit)
        out = []
        for _, r in sub_df.iterrows():
            cat_vi, cat_en, dig_vi, sum_en = classify_story_theme(r["url"], r)
            paper_c = str(r.get("sitemap_paper", ""))
            u_low = str(r.get("url", "")).lower()
            is_fgn_url = any(x in u_low for x in ("han-quoc", "hoa-ky", "chau-au", "singapore", "hong-kong", "nhat-ban", "trung-quoc", "fed-"))
            eff_vn_reg = 0 if is_fgn_url else int(r.get("pred_2_is_vn_reg", 0))
            out.append({
                "pub_date": str(r.get("pub_date", "")),
                "week": str(r.get("week", "")),
                "outlet_code": paper_c,
                "outlet_vi": OUTLET_VI_MAP.get(paper_c, paper_c),
                "outlet_en": OUTLET_EN_MAP.get(paper_c, paper_c),
                "headline_vi": dig_vi,
                "theme_en": sum_en,
                "category_vi": cat_vi,
                "category_en": cat_en,
                "is_vn_reg": eff_vn_reg,
                "is_daru": int(r.get("pred_3_is_vn_strict_u", 0)),
                "is_crime_only": int(r.get("pred_6_crime_only", 0)),
                "mentions_firm": int(r.get("mentions_sample_firm", 0)),
                "prob_u": round(float(r.get("prob_3_is_vn_strict_u", 0.0)), 2),
                "url": str(r.get("url", "")),
            })
        return out

    wk_signals = _rows_to_signals(df_m[(df_m["week"] == target_week) & (df_m["pred_1_is_reg"] == 1)], limit=12)
    recent_signals = _rows_to_signals(df_m[(df_m["week"].isin(recent_weeks)) & (df_m["pred_1_is_reg"] == 1)], limit=18)
    return wk_signals, recent_signals


def build_report_payload(repo_root: str) -> dict:
    dl_dir = os.path.join(repo_root, "docs", "downloads")
    cfg_path = os.path.join(repo_root, "models", "v22_scaling_constants.json")
    wk = pd.read_csv(os.path.join(dl_dir, "VN_DARU_Weekly_Index.csv"))
    p10 = pd.read_csv(os.path.join(dl_dir, "VN_DARU_10Papers_Panel.csv"))
    led = pd.read_csv(os.path.join(dl_dir, "tab_licensing_open_questions_ledger.csv"))
    sc_cfg = json.load(open(cfg_path, "r", encoding="utf-8"))

    u_vec = _active_series_vec(wk)
    dara_vec = wk["VN_DARA"].astype(float).values
    idx_last = len(wk) - 1
    row_last = wk.iloc[idx_last]
    p10_last = p10.iloc[idx_last]

    wk_start = str(row_last["week"])
    wk_end = (dt.date.fromisoformat(wk_start) + dt.timedelta(days=6)).isoformat()
    is_realtime_row = bool(pd.isna(row_last.get("VN_DARU", np.nan)))
    mode_tag = "realtime_onesided" if is_realtime_row else "historical_centered"

    val_u = round(float(u_vec[idx_last]), 2)
    val_prev = round(float(u_vec[idx_last - 1]), 2) if idx_last >= 1 else val_u
    delta_wow = round(val_u - val_prev, 2)
    ma4_u = round(float(np.nanmean(u_vec[max(0, idx_last - 3):idx_last + 1])), 2)
    ma13_u = round(float(np.nanmean(u_vec[max(0, idx_last - 12):idx_last + 1])), 2)
    pct_rank = round(100.0 * float(np.nanmean(u_vec <= val_u)), 1)

    n_daru = int(round(float(row_last.get("n_daru_stories", 0))))
    n_dara = int(round(float(row_last.get("n_dara_stories", 0))))
    n_fgn = int(round(float(row_last.get("n_foreign_stories", 0))))
    fgn_rate = round(float(row_last.get("RATE_foreign_reg_per10k", 0.0)), 2)
    fgn_rate_ma13 = round(float(wk["RATE_foreign_reg_per10k"].iloc[max(0, idx_last - 12):idx_last + 1].mean()), 2)

    denom_used = (
        float(row_last["tot_10papers_stab"])
        if pd.notna(row_last.get("tot_10papers_stab", np.nan))
        else float(row_last["tot_10papers_onesided"])
    )

    if pd.notna(row_last.get("VN_DARU_ci95_lo", np.nan)) and pd.notna(row_last.get("VN_DARU_ci95_hi", np.nan)):
        ci_lo = round(float(row_last["VN_DARU_ci95_lo"]), 2)
        ci_hi = round(float(row_last["VN_DARU_ci95_hi"]), 2)
    else:
        ci_lo, ci_hi = _jeffreys_bounds_scaled(n_daru, denom_used, float(sc_cfg["mu_rate_daru_per10k"]))

    val_dara = round(float(dara_vec[idx_last]), 2)
    ma4_dara = round(float(np.nanmean(dara_vec[max(0, idx_last - 3):idx_last + 1])), 2)
    cond_share_pct = round(100.0 * n_daru / n_dara, 1) if n_dara > 0 else 0.0

    sub_lic_exo = round(float(row_last.get("SUB_licensing_Exo", 0.0)), 2)
    sub_aml = round(float(row_last.get("SUB_aml_fatf", 0.0)), 2)
    sub_tax = round(float(row_last.get("SUB_tax_accounting", 0.0)), 2)
    sub_prop = round(float(row_last.get("SUB_property_payment", 0.0)), 2)

    ma4_lic = round(float(wk["SUB_licensing_Exo"].iloc[max(0, idx_last - 3):idx_last + 1].mean()), 2)
    ma4_aml = round(float(wk["SUB_aml_fatf"].iloc[max(0, idx_last - 3):idx_last + 1].mean()), 2)
    ma4_tax = round(float(wk["SUB_tax_accounting"].iloc[max(0, idx_last - 3):idx_last + 1].mean()), 2)

    open_rows = led[led["adjudicated_status"] == "OPEN"]
    open_q_now = int(len(open_rows))
    total_q = int(len(led))
    resolved_q = total_q - open_q_now

    recent_4_weeks = wk["week"].iloc[max(0, idx_last - 3):idx_last + 1].astype(str).tolist()
    wk_signals, recent_signals = extract_recent_media_signals(dl_dir, wk_start, recent_4_weeks)

    outlets_breakdown = []
    active_daru_vi, active_daru_en = [], []
    active_dara_vi, active_dara_en = [], []
    for code, name_en, name_vi in OUTLET_META:
        tot_r = int(p10_last.get(f"tot_raw_{code}", 0))
        c_r = int(p10_last.get(f"dara_{code}", 0))
        c_u = int(p10_last.get(f"daru_{code}", 0))
        outlets_breakdown.append({
            "code": code, "name_en": name_en, "name_vi": name_vi,
            "tot_raw": tot_r, "dara": c_r, "daru": c_u,
        })
        if c_u > 0:
            active_daru_vi.append(f"{name_vi} ({c_u} bài)")
            active_daru_en.append(f"{name_en} ({c_u})")
        if c_r > 0:
            active_dara_vi.append(f"{name_vi} ({c_r})")
            active_dara_en.append(f"{name_en} ({c_r})")

    # Dynamic Regime & Momentum Characterization (Academic Register)
    if val_u == 0.0:
        regime_vi = "mức 0,00 điểm (thấp hơn chuẩn lịch sử 2021–2026 là 100,00)"
        regime_en = "0.00 index points (below the 2021–2026 historical baseline of 100.00)"
    elif val_u < 75.0:
        regime_vi = f"mức thấp hơn trung bình lịch sử ({val_u:.2f} điểm so với mốc chuẩn 100,00; phân vị thứ {pct_rank:.0f}% toàn chuỗi)"
        regime_en = f"a below-baseline level ({val_u:.2f} vs. Mean = 100.00; {pct_rank:.0f}th historical percentile)"
    elif val_u <= 130.0:
        regime_vi = f"vùng cân bằng quanh trung bình lịch sử ({val_u:.2f} điểm; phân vị thứ {pct_rank:.0f}%)"
        regime_en = f"an equilibrium band near the historical mean ({val_u:.2f}; {pct_rank:.0f}th percentile)"
    else:
        regime_vi = f"vùng bất định cao vượt trung bình lịch sử ({val_u:.2f} điểm so với mốc chuẩn 100,00; phân vị thứ {pct_rank:.0f}%)"
        regime_en = f"an elevated policy-uncertainty regime ({val_u:.2f}, above Mean = 100.00; {pct_rank:.0f}th percentile)"

    sign_s = "+" if delta_wow >= 0 else ""

    # Extract concrete domestic & foreign headlines from this week's manifest
    dom_sigs = [s for s in wk_signals if s["is_vn_reg"] == 1 and s["is_crime_only"] == 0]
    fgn_sigs = [s for s in wk_signals if s["is_vn_reg"] == 0]
    crime_sigs = [s for s in wk_signals if s["is_crime_only"] == 1]

    def _format_grouped_signals(sigs: list[dict], max_groups: int = 3, lang: str = "vi") -> str:
        grouped: dict[str, list[str]] = {}
        dates_map: dict[str, str] = {}
        for s in sigs:
            key = s["headline_vi"] if lang == "vi" else s["theme_en"]
            out_nm = s["outlet_vi"] if lang == "vi" else s["outlet_en"]
            if key not in grouped:
                grouped[key] = []
                dates_map[key] = s["pub_date"]
            if out_nm not in grouped[key]:
                grouped[key].append(out_nm)
        parts = []
        for idx_g, (k_txt, outs) in enumerate(grouped.items()):
            if idx_g >= max_groups:
                break
            out_str = ", ".join(outs)
            if lang == "vi":
                parts.append(f"“{k_txt}” ({out_str}, {dates_map[k_txt]})")
            else:
                parts.append(f"{k_txt} ({out_str}, {dates_map[k_txt]})")
        return "; ".join(parts)

    if dom_sigs:
        top_dom_vi = _format_grouped_signals(dom_sigs, max_groups=3, lang="vi")
        news_pulse_vi = f"Trọng tâm thảo luận chính sách nội địa trong tuần tập trung vào các nội dung: {top_dom_vi}."
        top_dom_en = _format_grouped_signals(dom_sigs, max_groups=3, lang="en")
        news_pulse_en = f"Domestic policy coverage during the week centered on concrete legislative and operational developments, notably {top_dom_en}."
    else:
        news_pulse_vi = (
            f"Tần suất bài viết chính sách nội địa duy trì ở mức thấp ({', '.join(active_dara_vi) if active_dara_vi else 'không phát sinh vướng mắc quy định mới'}), "
            "phản ánh giai đoạn chờ văn bản hướng dẫn thực thi hơn là tranh luận khung luật nền tảng."
        )
        news_pulse_en = (
            f"Domestic regulatory coverage remained subdued ({', '.join(active_dara_en) if active_dara_en else 'no new statutory friction recorded'}), "
            "reflecting an implementation-waiting phase ahead of operational licensing milestones."
        )

    # Dynamic Pillar Dominance for Section 2
    pillar_scores = [
        (sub_lic_exo, ma4_lic, "Cấp phép & Vận hành sàn thí điểm", "Pilot Exchange Licensing & Sandbox"),
        (sub_aml, ma4_aml, "Phòng chống rửa tiền (AML/FATF) & Giám sát", "AML/FATF & Supervisory Enforcement"),
        (sub_tax, ma4_tax, "Chính sách Thuế & Chuẩn mực Kế toán lưu ký", "Taxation & Custody Accounting"),
        (sub_prop, 0.0, "Quy chế tài sản dân sự & Thanh toán", "Civil Property & Payment Rules"),
    ]
    pillar_scores.sort(key=lambda x: (x[0], x[1]), reverse=True)
    lead_val, lead_ma4, lead_vi, lead_en = pillar_scores[0]

    if lead_val > 0:
        pillar_dyn_vi = (
            f"Xét theo cấu trúc trụ cột pháp lý, nhóm **{lead_vi}** ghi nhận mức đóng góp cao nhất trong tuần với {lead_val:.2f} điểm (trung bình trượt 4 tuần: {lead_ma4:.2f}), "
            f"trong khi các trụ cột còn lại giữ mức ổn định (AML/FATF: {sub_aml:.2f}; Thuế & Kế toán: {sub_tax:.2f}; "
            f"Tài sản & Thanh toán: {sub_prop:.2f}). Việc chỉ số con về thuế và kế toán duy trì ở mức thấp phản ánh hiệu ứng làm rõ quy định "
            f"từ các Thông tư 15, 32 và 41/2026/TT-BTC (miễn thuế GTGT, áp mức thuế chuyển nhượng 0,1% và quy định hạch toán ngoại bảng tài sản lưu ký của khách hàng), "
            f"qua đó chuyển trọng tâm chuẩn bị của khối ngân hàng thương mại và công ty chứng khoán sang hồ sơ cấp phép liên danh vận hành sàn giao dịch."
        )
        pillar_dyn_en = (
            f"Disaggregated by statutory pillar, **{lead_en}** accounted for the primary component reading at {lead_val:.2f} (4-week moving average: {lead_ma4:.2f}), "
            f"whereas adjacent pillars remained stable (AML/FATF: {sub_aml:.2f}; Tax & Accounting: {sub_tax:.2f}; "
            f"Property & Payment: {sub_prop:.2f}). Sustained stability in tax and accounting reflects regulatory clarification following "
            f"Circulars No. 15, 32, and 41/2026/TT-BTC (0.1% transfer withholding, VAT exemption, and mandatory off-balance-sheet client asset accounting), "
            f"shifting institutional preparation among commercial banks and securities brokerages toward joint-venture licensing dossiers."
        )
    else:
        pillar_dyn_vi = (
            f"Cả 4 chỉ số thành phần theo trụ cột pháp lý đều không ghi nhận biến động tăng đột biến trong tuần (trung bình trượt 4 tuần của nhóm Cấp phép đạt {ma4_lic:.2f}; "
            f"AML/FATF đạt {ma4_aml:.2f}; Thuế & Kế toán đạt {ma4_tax:.2f}), phản ánh mức độ ổn định của khung quy phạm "
            f"sau khi Luật 71/2025/QH15, Nghị quyết 05/2025/NQ-CP và các thông tư hướng dẫn năm 2026 có hiệu lực."
        )
        pillar_dyn_en = (
            f"All four statutory sub-indices recorded zero acute spikes during the week (4-week averages: Licensing {ma4_lic:.2f}; "
            f"AML/FATF {ma4_aml:.2f}; Tax & Accounting {ma4_tax:.2f}), consistent with post-enactment absorption of Law No. 71/2025/QH15, "
            f"Resolution No. 05/2025/NQ-CP, and the Spring 2026 accounting and tax circulars."
        )

    # Dynamic Global & Regional Context for Section 3
    if fgn_sigs:
        fgn_hl_vi = _format_grouped_signals(fgn_sigs, max_groups=2, lang="vi")
        fgn_clause_vi = f"Các nội dung quốc tế đáng chú ý được báo chí trong nước phản ánh gồm: {fgn_hl_vi}."
        fgn_hl_en = _format_grouped_signals(fgn_sigs, max_groups=2, lang="en")
        fgn_clause_en = f"Notable international developments covered by domestic outlets included {fgn_hl_en}."
    else:
        fgn_clause_vi = "Tin tức quốc tế trong tuần chủ yếu đề cập diễn biến chính sách tiền tệ toàn cầu và thanh khoản thị trường tài sản số khu vực."
        fgn_clause_en = "International coverage during the week primarily reflected global monetary conditions and regional digital-asset supervision."

    fgn_trend_vi = "cao hơn" if fgn_rate > fgn_rate_ma13 else "thấp hơn"
    fgn_trend_en = "above" if fgn_rate > fgn_rate_ma13 else "below"

    sec3_vi = (
        f"Hệ thống ghi nhận {n_fgn} bài viết đề cập chính sách và thị trường tài sản số quốc tế trong tuần "
        f"(tỷ suất {fgn_rate:.2f}/10.000 bài, {fgn_trend_vi} mức trung bình 13 tuần là {fgn_rate_ma13:.2f}). {fgn_clause_vi} "
        f"Đặt trong tương quan pháp lý so sánh với ASEAN và Liên minh Châu Âu (MiCA), trong khi EU và Singapore áp dụng ngưỡng vốn pháp định độc lập thấp "
        f"(€150.000 – S$250.000) kết hợp cơ chế tín thác lưu ký tách biệt tài sản khách hàng, Việt Nam thiết lập cơ chế sàng lọc qua ngưỡng vốn điều lệ tối thiểu cao "
        f"(10.000 tỷ VND theo Điều 8 Nghị quyết 05/2025/NQ-CP, gấp 2.469 lần chuẩn Class 3 của MiCA) nhằm định hướng hoạt động thí điểm "
        f"vào các định chế tài chính có năng lực vốn và quản trị rủi ro lớn."
    )
    sec3_en = (
        f"National outlets published {n_fgn} foreign digital-asset regulatory and market articles this week "
        f"({fgn_rate:.2f} per 10,000 articles, {fgn_trend_en} the 13-week average of {fgn_rate_ma13:.2f}). {fgn_clause_en} "
        f"From a comparative legal perspective across ASEAN and EU MiCA, whereas the EU and Singapore pair low standalone capital floors "
        f"(EUR 150k – SGD 250k) with statutory trust and custody segregation rules, Vietnam relies on a high ex-ante paid-in capital threshold "
        f"(VND 10,000 billion under Article 8 of Resolution 05/2025/NQ-CP — 2,469x EU MiCA Class 3) channeling pilot participation into large domestic banks and brokerages."
    )

    # Dynamic Implementation Outlook for Section 4
    crime_note_vi = (
        f" Đồng thời, bộ lọc phân cấp đã tách riêng {len(crime_sigs)} tin bài phản ánh vụ việc vi phạm hình sự/gian lận trên nền tảng không phép nhằm tránh gây nhiễu cho thước đo bất định chính sách."
        if crime_sigs else ""
    )
    crime_note_en = (
        f" Concurrently, {len(crime_sigs)} criminal fraud/enforcement item(s) involving unlicensed schemes were isolated by the hierarchical filter so law-enforcement reporting does not confound regulatory-uncertainty measurement."
        if crime_sigs else ""
    )

    sec4_vi = (
        f"Trên Sổ cái 19 câu hỏi pháp lý, {resolved_q}/19 nội dung đã được quy định cụ thể qua hệ thống văn bản hiện hành, còn lại **{open_q_now} vấn đề pháp lý thực thi đang mở** "
        f"cần tiếp tục theo dõi trong giai đoạn tới: (i) Quyết định cấp phép vận hành sàn giao dịch thí điểm đầu tiên của Bộ Tài chính – UBCKNN (mã Q07), "
        f"văn bản có hiệu lực kích hoạt thời hạn chuyển tiếp 6 tháng đối với hoạt động giao dịch cá nhân qua nền tảng nước ngoài (mã Q14c); "
        f"(ii) Quy định về các tội danh chuyên biệt liên quan đến tài sản mã hóa và trách nhiệm hình sự của pháp nhân thương mại trong dự thảo Bộ luật Hình sự sửa đổi (mã Q14b); "
        f"và (iii) Nghị định hướng dẫn cơ chế thử nghiệm (sandbox) tại Trung tâm Tài chính Quốc tế TP.HCM – Đà Nẵng (mã Q11) cùng tiêu chuẩn kỹ thuật Travel Rule (mã Q10b).{crime_note_vi}"
    )
    sec4_en = (
        f"Across the 19-question statutory ledger, {resolved_q}/19 items are now codified in enacted instruments, leaving **{open_q_now} unresolved implementation questions** "
        f"shaping the regulatory outlook: (i) Issuance of the first pilot exchange operating license by the Ministry of Finance and SSC (item Q07), which legally initiates "
        f"the 6-month transition period for retail trading on offshore platforms (item Q14c); (ii) Dedicated Penal Code provisions governing crypto-asset offenses "
        f"and corporate criminal liability (item Q14b); and (iii) Implementing decrees for the HCMC and Da Nang International Financial Center sandboxes (item Q11) "
        f"alongside technical Travel Rule interoperability standards (item Q10b).{crime_note_en}"
    )

    narrative_vi = {
        "headline": (
            f"Báo Cáo Định Kỳ Tuần {wk_start} – {wk_end}: Chỉ số VN-DARU đạt {val_u:.2f} điểm "
            f"({sign_s}{delta_wow:.2f} điểm so với tuần trước • Trung bình 4 tuần: {ma4_u:.2f} • Chỉ số chú ý VN-DARA: {val_dara:.2f})"
        ),
        "p1_exec": (
            f"Trong tuần ISO hoàn chỉnh từ {wk_start} đến {wk_end}, chỉ số bất định pháp lý tài sản số Việt Nam (VN-DARU) "
            f"ghi nhận {regime_vi}, với khoảng tin cậy đều Jeffreys 95% đạt [{ci_lo:.2f}; {ci_hi:.2f}] ({sign_s}{delta_wow:.2f} điểm so với tuần liền trước {val_prev:.2f}; "
            f"trung bình trượt 4 tuần đạt {ma4_u:.2f}; trung bình 13 tuần đạt {ma13_u:.2f}). Trên mẫu {int(round(denom_used)):,d} bài báo chuẩn hóa từ 10 đầu báo quốc gia, "
            f"hệ thống xác định {n_dara} câu chuyện chú ý chính sách nội địa đã khử trùng lặp (VN-DARA = {val_dara:.2f}) và {n_daru} bài phản ánh bất định pháp lý nội địa "
            f"({', '.join(active_daru_vi) if active_daru_vi else '0 bài bất định phát sinh'}). {news_pulse_vi}"
        ),
        "p2_sub_and_ledger": pillar_dyn_vi,
        "p3_regime_context": sec3_vi,
        "p4_method_guard": sec4_vi,
    }

    narrative_en = {
        "headline": (
            f"Weekly Intelligence ({wk_start} to {wk_end}): VN-DARU at {val_u:.2f} "
            f"({sign_s}{delta_wow:.2f} WoW • 4-Week Avg: {ma4_u:.2f} • VN-DARA Attention: {val_dara:.2f})"
        ),
        "p1_exec": (
            f"For the completed ISO week from {wk_start} to {wk_end}, Vietnam's digital-asset regulatory uncertainty index (VN-DARU) "
            f"registered {regime_en}, with a 95% credible band of [{ci_lo:.2f}, {ci_hi:.2f}] ({sign_s}{delta_wow:.2f} points vs. prior week {val_prev:.2f}; "
            f"4-week moving average {ma4_u:.2f} vs. 13-week average {ma13_u:.2f}). Across {int(round(denom_used)):,d} standardized articles from 10 flagship national outlets, "
            f"the pipeline detected {n_dara} domestic policy-attention stories (VN-DARA = {val_dara:.2f}) and {n_daru} unresolved regulatory-uncertainty item(s) "
            f"({', '.join(active_daru_en) if active_daru_en else 'zero acute uncertainty items'}). {news_pulse_en}"
        ),
        "p2_sub_and_ledger": pillar_dyn_en,
        "p3_regime_context": sec3_en,
        "p4_method_guard": sec4_en,
    }

    # Trailing 52 weeks for report chart
    tail_n = min(52, len(wk))
    wk_tail = wk.iloc[-tail_n:].copy()
    u_tail = u_vec[-tail_n:]
    dara_tail = dara_vec[-tail_n:]
    lo_tail, hi_tail = [], []
    mu_u = float(sc_cfg["mu_rate_daru_per10k"])
    for _, r_t in wk_tail.iterrows():
        if pd.notna(r_t.get("VN_DARU_ci95_lo", np.nan)) and pd.notna(r_t.get("VN_DARU_ci95_hi", np.nan)):
            lo_tail.append(round(float(r_t["VN_DARU_ci95_lo"]), 2))
            hi_tail.append(round(float(r_t["VN_DARU_ci95_hi"]), 2))
        else:
            dm_t = float(r_t["tot_10papers_stab"]) if pd.notna(r_t.get("tot_10papers_stab", np.nan)) else float(r_t["tot_10papers_onesided"])
            l_i, h_i = _jeffreys_bounds_scaled(float(r_t.get("n_daru_stories", 0)), dm_t, mu_u)
            lo_tail.append(l_i)
            hi_tail.append(h_i)

    generated_ict = dt.datetime.now(dt.timezone(dt.timedelta(hours=7))).strftime("%Y-%m-%d %H:%M ICT")
    return {
        "report_version": "v2.4.0-dynamic-intelligence",
        "schedule_cron_utc": "0 1 * * 1",
        "schedule_human": "Every Monday at 08:00 ICT (01:00 UTC)",
        "generated_at_ict": generated_ict,
        "n_total_weeks": int(len(wk)),
        "n_baseline_weeks": 308,
        "week_start": wk_start,
        "week_end": wk_end,
        "denominator_mode": mode_tag,
        "metrics": {
            "vn_daru": val_u,
            "vn_daru_prev": val_prev,
            "delta_wow": delta_wow,
            "percentile_rank": pct_rank,
            "ci95_lo": ci_lo,
            "ci95_hi": ci_hi,
            "ma4_daru": ma4_u,
            "ma13_daru": ma13_u,
            "vn_dara": val_dara,
            "ma4_dara": ma4_dara,
            "n_daru_stories": n_daru,
            "n_dara_stories": n_dara,
            "n_foreign_stories": n_fgn,
            "cond_share_pct": cond_share_pct,
            "tot_articles_stab": round(denom_used, 1),
            "sub_licensing_exo": sub_lic_exo,
            "sub_aml_fatf": sub_aml,
            "sub_tax_accounting": sub_tax,
            "sub_property_payment": sub_prop,
            "open_questions": open_q_now,
            "resolved_questions": resolved_q,
            "total_questions": total_q,
        },
        "outlets": outlets_breakdown,
        "week_signals": wk_signals,
        "recent_signals": recent_signals,
        "tail52": {
            "weeks": wk_tail["week"].astype(str).tolist(),
            "daru": [round(float(x), 2) for x in u_tail],
            "dara": [round(float(x), 2) for x in dara_tail],
            "ci_lo": lo_tail,
            "ci_hi": hi_tail,
        },
        "narrative": {
            "vi": narrative_vi,
            "en": narrative_en,
        },
    }


def _strip_md_bold(s: str) -> str:
    return s.replace("**", "")


def write_markdown_report(payload: dict, out_md: str):
    m = payload["metrics"]
    n_vi = payload["narrative"]["vi"]
    n_en = payload["narrative"]["en"]
    sign_s = "+" if m["delta_wow"] >= 0 else ""

    outlet_lines = "\n".join(
        f"| {o['name_vi']} (`{o['code']}`) | {o['tot_raw']:,} | {o['dara']} | **{o['daru']}** |"
        for o in payload["outlets"]
    )
    sig_lines = "\n".join(
        f"- `{s['pub_date']}` • **{s['outlet_vi']}** (*{s['category_vi']}*): [{s['headline_vi']}]({s['url']})"
        for s in payload.get("week_signals", [])[:8]
    ) or "- Không phát sinh tin tức chuyên biệt mới trong tuần."

    md = f"""# VN-DARU Weekly Policy & Market Intelligence / Bản Tin Giám Sát Chính Sách Tài Sản Số Hàng Tuần

- **Kỳ giám sát / Monitoring Window:** `{payload['week_start']}` to `{payload['week_end']}` (`N = {payload['n_total_weeks']}` ISO weeks)
- **Thời điểm phát hành / Published:** `{payload['generated_at_ict']}` (`{payload['schedule_human']}`)
- **Nhóm tác giả / Authors:** **Huynh Tan Toi** (*Agribank, HCMC*; ORCID `0009-0008-2542-6645`) & **Tran Thi My Huong\\*** (*Banking University of HCMC*; ORCID `0009-0000-8579-680X`; `Huongttm@hub.edu.vn`)
- **Kho dữ liệu mở (CC-BY 4.0):** `https://doi.org/10.5281/zenodo.24855725` | **Observatory:** `https://vhm43564h.github.io/VN-DARU-2/`

---

## Chỉ Báo Trọng Tâm Tuần `{payload['week_start']}` / Key Weekly Readout

| Chỉ báo / Indicator | Giá trị / Value | Ngữ cảnh / Benchmark |
|---|---|---|
| **Chỉ số Bất định `VN-DARU` (Chuẩn = 100)** | **`{m['vn_daru']:.2f}`** (`{sign_s}{m['delta_wow']:.2f}` WoW) | Dải tin cậy 95%: `[ {m['ci95_lo']:.2f}, {m['ci95_hi']:.2f} ]` (Phân vị `{m['percentile_rank']:.0f}%`) |
| **Xu hướng 4 Tuần / 13 Tuần (`MA4 / MA13`)** | `{m['ma4_daru']:.2f}` / `{m['ma13_daru']:.2f}` | Trung bình lịch sử 2021–2026 = `100.00` |
| **Chỉ số Chú ý Chính sách `VN-DARA`** | `{m['vn_dara']:.2f}` (4W-MA: `{m['ma4_dara']:.2f}`) | `{m['n_daru_stories']}` bài bất định / `{m['n_dara_stories']}` bài chính sách nội địa |
| **Chỉ số Trụ cột (`Cấp phép / AML / Thuế / Tài sản`)** | `{m['sub_licensing_exo']:.1f}` / `{m['sub_aml_fatf']:.1f}` / `{m['sub_tax_accounting']:.1f}` / `{m['sub_property_payment']:.1f}` | Phân tách theo 4 trụ cột pháp lý chuyên ngành |
| **Sổ cái 19 Câu hỏi Thực thi Pháp lý** | **`{m['open_questions']}` đang mở** / `{m['resolved_questions']}` đã luật hóa | Theo dõi trên 16 văn bản quy phạm chính thức |

---

## I. Phân Tích Định Kỳ & Tổng Hợp Chính Sách (Tiếng Việt)

**1. Diễn biến chỉ số & tiêu điểm chính sách trong tuần:** {n_vi['p1_exec']}

**2. Phân rã theo trụ cột pháp lý & thích ứng định chế:** {n_vi['p2_sub_and_ledger']}

**3. Liên thông chính sách quốc tế & đối sánh khu vực:** {n_vi['p3_regime_context']}

**4. Triển vọng thực thi & các vấn đề pháp lý đang mở:** {n_vi['p4_method_guard']}

### Danh mục bài viết chính sách tiêu biểu ghi nhận trong tuần
{sig_lines}

---

## II. Weekly Regulatory & Institutional Analysis (English)

**1. Weekly Index Dynamics & Domestic Policy Developments:** {n_en['p1_exec']}

**2. Statutory Pillar Disaggregation & Institutional Implications:** {n_en['p2_sub_and_ledger']}

**3. International Regulatory Spillovers & Comparative Context:** {n_en['p3_regime_context']}

**4. Implementation Outlook & Unresolved Statutory Questions:** {n_en['p4_method_guard']}

---

## III. Hoạt Động Chi Tiết Trên 10 Đầu Báo Quốc Gia (`{payload['week_start']}` – `{payload['week_end']}`)

| Đầu báo Quốc gia / National Outlet | Tổng URL Sitemap | Số tin Chú ý (`VN-DARA`) | Số tin Bất định (`VN-DARU`) |
|---|---:|---:|---:|
{outlet_lines}
"""
    with open(out_md, "w", encoding="utf-8", newline="\n") as f:
        f.write(md)


def _replace_md_bold_html(s: str) -> str:
    return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)


def write_html_report(payload: dict, out_html: str):
    m = payload["metrics"]
    n_vi = {k: _replace_md_bold_html(v) for k, v in payload["narrative"]["vi"].items()}
    n_en = {k: _replace_md_bold_html(v) for k, v in payload["narrative"]["en"].items()}
    sign_s = "+" if m["delta_wow"] >= 0 else ""

    rows_html = "".join(
        f"<tr><td><strong>{o['name_vi']}</strong> <span style='color:#64748b;font-size:12px;'>({o['name_en']})</span></td>"
        f"<td style='text-align:right'>{o['tot_raw']:,}</td>"
        f"<td style='text-align:right'>{o['dara']}</td>"
        f"<td style='text-align:right;font-weight:700;color:{'#b91c1c' if o['daru']>0 else '#475569'}'>{o['daru']}</td></tr>"
        for o in payload["outlets"]
    )
    sig_html = "".join(
        f"<li><span style='color:#64748b;font-size:12px;'>[{s['pub_date']} • {s['outlet_vi']}]</span> "
        f"<strong>{s['category_vi']}:</strong> <a href='{s['url']}' target='_blank' rel='noopener' style='color:#1d4ed8;text-decoration:none;'>{s['headline_vi']} ↗</a></li>"
        for s in payload.get("week_signals", [])[:6]
    )

    html = f"""<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>VN-DARU Weekly Policy Intelligence — {payload['week_start']} to {payload['week_end']}</title>
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif; background:#f1f5f9; color:#0f172a; margin:0; padding:24px; line-height:1.58; }}
    .sheet {{ max-width:980px; margin:0 auto; background:#ffffff; border-radius:10px; box-shadow:0 4px 18px rgba(15,23,42,0.08); overflow:hidden; border:1px solid #cbd5e1; }}
    .banner {{ background:#0b2545; color:#ffffff; padding:20px 26px; border-bottom:4px solid #38bdf8; }}
    .eyebrow {{ color:#7dd3fc; font-size:11.5px; font-weight:700; letter-spacing:0.06em; text-transform:uppercase; }}
    .banner h1 {{ font-size:20px; margin:6px 0 4px; line-height:1.3; }}
    .banner .sub {{ color:#cbd5e1; font-size:13.5px; margin-bottom:8px; }}
    .banner .meta {{ font-size:12px; color:#e2e8f0; border-top:1px solid rgba(255,255,255,0.16); padding-top:8px; display:flex; justify-content:space-between; flex-wrap:wrap; gap:8px; }}
    .toolbar {{ background:#f8fafc; padding:10px 26px; border-bottom:1px solid #e2e8f0; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; }}
    .btn {{ display:inline-block; padding:6px 13px; border-radius:6px; font-size:12.5px; font-weight:600; text-decoration:none; cursor:pointer; border:1px solid #cbd5e1; background:#fff; color:#0f172a; }}
    .btn-primary {{ background:#1d4ed8; color:#fff; border-color:#1d4ed8; }}
    .content {{ padding:22px 26px; }}
    .kpis {{ display:grid; grid-template-columns:repeat(4,1fr); gap:12px; margin-bottom:20px; }}
    @media (max-width:760px) {{ .kpis {{ grid-template-columns:repeat(2,1fr); }} }}
    .kpi {{ background:#f8fafc; border:1px solid #e2e8f0; border-top:3px solid #0b2545; border-radius:8px; padding:12px 14px; }}
    .kpi .lbl {{ font-size:11px; font-weight:700; text-transform:uppercase; color:#64748b; }}
    .kpi .val {{ font-size:22px; font-weight:800; color:#0b2545; margin:3px 0; }}
    .kpi .sub {{ font-size:11.5px; color:#475569; }}
    .sec-head {{ background:#0b2545; color:#fff; padding:7px 12px; border-radius:5px; font-size:13px; font-weight:700; margin:18px 0 10px; display:flex; justify-content:space-between; }}
    .bilingual {{ display:grid; grid-template-columns:1fr 1fr; gap:18px; font-size:13.5px; }}
    @media (max-width:800px) {{ .bilingual {{ grid-template-columns:1fr; }} }}
    .bilingual p {{ margin:0 0 10px; text-align:justify; }}
    .sig-box {{ background:#f8fafc; border:1px solid #e2e8f0; border-left:4px solid #f59e0b; border-radius:7px; padding:12px 16px; margin-top:14px; font-size:13px; }}
    .sig-box ul {{ margin:6px 0 0 18px; padding:0; }}
    .sig-box li {{ margin-bottom:5px; }}
    table {{ width:100%; border-collapse:collapse; font-size:12.8px; margin-top:8px; }}
    th, td {{ border-bottom:1px solid #e2e8f0; padding:7px 9px; text-align:left; }}
    th {{ background:#f1f5f9; font-weight:700; color:#334155; }}
    @media print {{ body {{ background:#fff; padding:0; }} .toolbar {{ display:none; }} .sheet {{ box-shadow:none; border:none; }} }}
  </style>
</head>
<body>
  <div class="sheet">
    <div class="banner">
      <div class="eyebrow">VN-DARU / ASEAN-DARU OPEN DATA OBSERVATORY • WEEKLY POLICY INTELLIGENCE</div>
      <h1>Bản Tin Giám Sát Chính Sách &amp; Thị Trường Tài Sản Số Việt Nam: Tuần {payload['week_start']} – {payload['week_end']}</h1>
      <div class="sub">Vietnam Digital-Asset Regulatory Uncertainty &amp; Institutional Intelligence Brief</div>
      <div class="meta">
        <span><strong>Authors:</strong> Huynh Tan Toi (<em>Agribank</em> • 0009-0008-2542-6645) &amp; Tran Thi My Huong* (<em>Banking University of HCMC</em> • 0009-0000-8579-680X)</span>
        <span><strong>DOI:</strong> 10.5281/zenodo.24855725 • <strong>Published:</strong> {payload['generated_at_ict']}</span>
      </div>
    </div>
    <div class="toolbar">
      <div style="font-size:12.5px;color:#475569;"><strong>Cập nhật tự động 08:00 Thứ Hai</strong> • Phân tích thời sự trực tiếp từ 10 đầu báo quốc gia &amp; Sổ cái pháp lý</div>
      <div>
        <a class="btn" href="../index.html">← Quay lại Đài Quan Sát</a>
        <a class="btn btn-primary" href="VN_DARU_Weekly_Report_Latest.pdf" download>↓ Tải PDF (2 Trang)</a>
        <button class="btn" onclick="window.print()">In / Lưu PDF</button>
      </div>
    </div>
    <div class="content">
      <div class="kpis">
        <div class="kpi">
          <div class="lbl">Chỉ số VN-DARU ({payload['week_start']})</div>
          <div class="val">{m['vn_daru']:.2f}</div>
          <div class="sub">95% CI: [{m['ci95_lo']:.2f}, {m['ci95_hi']:.2f}] ({sign_s}{m['delta_wow']:.2f} WoW)</div>
        </div>
        <div class="kpi" style="border-top-color:#1d4ed8;">
          <div class="lbl">Xu hướng 4 Tuần / 13 Tuần</div>
          <div class="val" style="color:#1d4ed8;">{m['ma4_daru']:.2f}</div>
          <div class="sub">13W Avg: {m['ma13_daru']:.2f} • Chuẩn lịch sử = 100.00</div>
        </div>
        <div class="kpi" style="border-top-color:#0f766e;">
          <div class="lbl">Chú ý Chính sách (VN-DARA)</div>
          <div class="val" style="color:#0f766e;">{m['vn_dara']:.2f}</div>
          <div class="sub">{m['n_daru_stories']} tin bất định / {m['n_dara_stories']} tin nội địa ({m['cond_share_pct']:.1f}%)</div>
        </div>
        <div class="kpi" style="border-top-color:#b91c1c;">
          <div class="lbl">Sổ cái 19 Câu hỏi Pháp lý</div>
          <div class="val" style="color:#b91c1c;">{m['open_questions']} / {m['total_questions']} Đang mở</div>
          <div class="sub">{m['resolved_questions']} nội dung đã ban hành văn bản</div>
        </div>
      </div>

      <div class="sec-head">
        <span>1. DIỄN BIẾN CHỈ SỐ &amp; PHÂN RÃ TRỤ CỘT PHÁP LÝ (VI)</span>
        <span>1. INDEX DYNAMICS &amp; STATUTORY PILLARS (EN)</span>
      </div>
      <div class="bilingual">
        <div>
          <p>{n_vi['p1_exec']}</p>
          <p>{n_vi['p2_sub_and_ledger']}</p>
        </div>
        <div>
          <p>{n_en['p1_exec']}</p>
          <p>{n_en['p2_sub_and_ledger']}</p>
        </div>
      </div>

      {f"<div class='sig-box'><strong>Danh mục bài viết chính sách tiêu biểu ghi nhận trong tuần ({payload['week_start']} – {payload['week_end']}):</strong><ul>{sig_html}</ul></div>" if sig_html else ""}

      <div class="sec-head">
        <span>2. ĐỐI SÁNH QUỐC TẾ &amp; CÁC VẤN ĐỀ PHÁP LÝ ĐANG MỞ (VI)</span>
        <span>2. COMPARATIVE CONTEXT &amp; UNRESOLVED ISSUES (EN)</span>
      </div>
      <div class="bilingual">
        <div>
          <p>{n_vi['p3_regime_context']}</p>
          <p>{n_vi['p4_method_guard']}</p>
        </div>
        <div>
          <p>{n_en['p3_regime_context']}</p>
          <p>{n_en['p4_method_guard']}</p>
        </div>
      </div>

      <div class="sec-head">
        <span>3. THỐNG KÊ HOẠT ĐỘNG 10 ĐẦU BÁO QUỐC GIA ({payload['week_start']} – {payload['week_end']})</span>
        <span>3. 10-OUTLET MONITORING BREAKDOWN</span>
      </div>
      <table>
        <thead>
          <tr>
            <th>Đầu báo Quốc gia / National Outlet</th>
            <th style="text-align:right">Tổng URL Sitemap</th>
            <th style="text-align:right">Tin Chú ý Chính sách (VN-DARA)</th>
            <th style="text-align:right">Tin Bất định Pháp lý (VN-DARU)</th>
          </tr>
        </thead>
        <tbody>
          {rows_html}
        </tbody>
      </table>
    </div>
  </div>
</body>
</html>
"""
    with open(out_html, "w", encoding="utf-8", newline="\n") as f:
        f.write(html)


def write_pdf_report(payload: dict, out_pdf: str):
    """Renders a crisp 2-page bilingual intelligence PDF using DejaVu Sans."""
    plt.rcParams["font.sans-serif"] = ["DejaVu Sans", "Arial", "Liberation Sans"]
    plt.rcParams["axes.unicode_minus"] = False

    m = payload["metrics"]
    t52 = payload["tail52"]
    n_vi = {k: _strip_md_bold(v) for k, v in payload["narrative"]["vi"].items()}
    n_en = {k: _strip_md_bold(v) for k, v in payload["narrative"]["en"].items()}
    sign_s = "+" if m["delta_wow"] >= 0 else ""

    def _wrap(s: str, width: int = 116) -> str:
        return "\n".join(textwrap.wrap(s, width=width))

    with PdfPages(out_pdf) as pdf:
        # ---------------- PAGE 1 ----------------
        fig1 = plt.figure(figsize=(8.27, 11.69), dpi=300)
        fig1.patch.set_facecolor("white")

        ax_ban = fig1.add_axes([0.04, 0.895, 0.92, 0.082])
        ax_ban.set_facecolor("#0b2545")
        ax_ban.set_xticks([])
        ax_ban.set_yticks([])
        for sp in ax_ban.spines.values():
            sp.set_visible(False)
        ax_ban.text(
            0.02, 0.79,
            f"VN-DARU / ASEAN-DARU WEEKLY POLICY INTELLIGENCE  •  {payload['week_start']} TO {payload['week_end']}",
            color="#7dd3fc", fontsize=7.8, fontweight="bold", transform=ax_ban.transAxes,
        )
        ax_ban.text(
            0.02, 0.45,
            "Bản Tin Giám Sát Bất Định Pháp Lý & Thị Trường Tài Sản Số Hàng Tuần",
            color="white", fontsize=10.8, fontweight="bold", transform=ax_ban.transAxes,
        )
        ax_ban.text(
            0.02, 0.14,
            f"Huynh Tan Toi (Agribank) & Tran Thi My Huong* (Banking Univ. HCMC)  •  DOI: 10.5281/zenodo.24855725  •  {payload['generated_at_ict']}",
            color="#cbd5e1", fontsize=6.6, transform=ax_ban.transAxes,
        )

        kpi_specs = [
            ("VN-DARU INDEX", f"{m['vn_daru']:.2f}", f"95% CI [{m['ci95_lo']:.1f}, {m['ci95_hi']:.1f}] ({sign_s}{m['delta_wow']:.1f})", "#0b2545"),
            ("4W / 13W TREND", f"{m['ma4_daru']:.2f}", f"13W Avg: {m['ma13_daru']:.2f} (Base = 100.0)", "#1d4ed8"),
            ("VN-DARA ATTENTION", f"{m['vn_dara']:.2f}", f"{m['n_daru_stories']} DARU / {m['n_dara_stories']} DARA ({m['cond_share_pct']:.1f}%)", "#0f766e"),
            ("STATUTORY LEDGER", f"{m['open_questions']} / {m['total_questions']} Open", f"{m['resolved_questions']} codified across 16 texts", "#b91c1c"),
        ]
        for idx_k, (klbl, kval, ksub, kcol) in enumerate(kpi_specs):
            x0 = 0.04 + idx_k * 0.233
            ax_k = fig1.add_axes([x0, 0.818, 0.221, 0.065])
            ax_k.set_facecolor("#f8fafc")
            ax_k.set_xticks([])
            ax_k.set_yticks([])
            for side, sp in ax_k.spines.items():
                sp.set_color(kcol if side == "top" else "#cbd5e1")
                sp.set_linewidth(2.2 if side == "top" else 0.7)
            ax_k.text(0.05, 0.76, klbl, color="#64748b", fontsize=6.6, fontweight="bold", transform=ax_k.transAxes)
            ax_k.text(0.05, 0.36, kval, color=kcol, fontsize=12.5, fontweight="bold", transform=ax_k.transAxes)
            ax_k.text(0.05, 0.09, ksub, color="#334155", fontsize=6.4, transform=ax_k.transAxes)

        ax_ts = fig1.add_axes([0.075, 0.565, 0.875, 0.220])
        x_idx = np.arange(len(t52["weeks"]))
        daru_arr = np.array(t52["daru"], dtype=float)
        dara_arr = np.array(t52["dara"], dtype=float)
        ma4_arr = pd.Series(daru_arr).rolling(4, min_periods=1).mean().values
        ax_ts.fill_between(x_idx, t52["ci_lo"], t52["ci_hi"], color="#93c5fd", alpha=0.30, label="95% Credible Band")
        ax_ts.bar(x_idx, daru_arr, color="#93c5fd", alpha=0.60, width=0.72, label="Weekly VN-DARU")
        ax_ts.plot(x_idx, ma4_arr, color="#0b2545", lw=1.85, label="VN-DARU (4W-MA)")
        ax_ts.plot(x_idx, pd.Series(dara_arr).rolling(4, min_periods=1).mean().values, color="#d97706", lw=1.4, ls="--", label="VN-DARA Attention (4W-MA)")
        ax_ts.axhline(100.0, color="#dc2626", lw=0.9, ls=":")
        step_x = max(1, len(x_idx) // 8)
        ax_ts.set_xticks(x_idx[::step_x])
        ax_ts.set_xticklabels([t52["weeks"][i] for i in x_idx[::step_x]], fontsize=6.9)
        ax_ts.tick_params(axis="y", labelsize=7.1)
        ax_ts.set_ylabel("Index (Mean = 100)", fontsize=7.5)
        ax_ts.set_title("A. Trailing 52-Week Regulatory Uncertainty (VN-DARU) vs. Policy Attention (VN-DARA)", loc="left", fontsize=8.5, fontweight="bold")
        ax_ts.legend(loc="upper right", fontsize=6.6, frameon=True, ncol=2)
        ax_ts.spines["top"].set_visible(False)
        ax_ts.spines["right"].set_visible(False)

        ax_txt1 = fig1.add_axes([0.04, 0.055, 0.92, 0.468])
        ax_txt1.axis("off")
        y_cur = 0.985
        for sec_t, body_s in [
            ("1. DIỄN BIẾN CHỈ SỐ & TIÊU ĐIỂM CHÍNH SÁCH TRONG TUẦN (VI)", n_vi["p1_exec"]),
            ("2. PHÂN RÃ THEO TRỤ CỘT PHÁP LÝ & THÍCH ỨNG ĐỊNH CHẾ (VI)", n_vi["p2_sub_and_ledger"]),
            ("3. WEEKLY INDEX DYNAMICS & DOMESTIC POLICY DEVELOPMENTS (EN)", n_en["p1_exec"]),
        ]:
            ax_txt1.text(0.0, y_cur, sec_t, color="#0b2545", fontsize=8.0, fontweight="bold", va="top", transform=ax_txt1.transAxes)
            y_cur -= 0.038
            wrapped = _wrap(body_s, 116)
            ax_txt1.text(0.0, y_cur, wrapped, color="#1e293b", fontsize=7.15, va="top", linespacing=1.24, transform=ax_txt1.transAxes)
            y_cur -= 0.0335 * (wrapped.count("\n") + 1.9)

        fig1.text(0.5, 0.022, "Page 1 / 2  •  VN-DARU / ASEAN-DARU Open Data Observatory (CC-BY 4.0)  •  https://vhm43564h.github.io/VN-DARU-2/", ha="center", color="#64748b", fontsize=6.9)
        pdf.savefig(fig1)
        plt.close(fig1)

        # ---------------- PAGE 2 ----------------
        fig2 = plt.figure(figsize=(8.27, 11.69), dpi=300)
        fig2.patch.set_facecolor("white")

        ax_p2 = fig2.add_axes([0.04, 0.055, 0.92, 0.905])
        ax_p2.axis("off")
        ax_p2.text(
            0.0, 0.992,
            f"4. HOẠT ĐỘNG CHI TIẾT TRÊN 10 ĐẦU BÁO QUỐC GIA ({payload['week_start']} – {payload['week_end']})",
            color="#0b2545", fontsize=8.5, fontweight="bold", va="top", transform=ax_p2.transAxes,
        )

        tbl_data = [["Mã báo", "Đầu báo Quốc gia / National Newspaper", "Tổng URL Sitemap", "Tin Chú ý (DARA)", "Tin Bất định (DARU)"]]
        for o in payload["outlets"]:
            tbl_data.append([o["code"], f"{o['name_vi']} ({o['name_en']})", f"{o['tot_raw']:,}", str(o["dara"]), str(o["daru"])])

        tbl = ax_p2.table(
            cellText=tbl_data[1:],
            colLabels=tbl_data[0],
            colWidths=[0.14, 0.42, 0.16, 0.14, 0.14],
            bbox=[0.0, 0.728, 1.0, 0.242],
            cellLoc="center",
        )
        tbl.auto_set_font_size(False)
        tbl.set_fontsize(7.1)
        for (r_i, c_i), cell in tbl.get_celld().items():
            cell.set_edgecolor("#cbd5e1")
            if r_i == 0:
                cell.set_facecolor("#0b2545")
                cell.get_text().set_color("white")
                cell.get_text().set_weight("bold")
            else:
                cell.set_facecolor("#f8fafc" if r_i % 2 == 1 else "white")
                if c_i == 1:
                    cell.get_text().set_ha("left")
                    cell.PAD = 0.03

        y2 = 0.695
        for sec_t, body_s in [
            ("5. LIÊN THÔNG CHÍNH SÁCH QUỐC TẾ & ĐỐI SÁNH KHU VỰC (VI)", n_vi["p3_regime_context"]),
            ("6. TRIỂN VỌNG THỰC THI & CÁC VẤN ĐỀ PHÁP LÝ ĐANG MỞ (VI)", n_vi["p4_method_guard"]),
            ("7. INTERNATIONAL SPILLOVERS & COMPARATIVE CONTEXT (EN)", n_en["p3_regime_context"]),
            ("8. IMPLEMENTATION OUTLOOK & UNRESOLVED STATUTORY QUESTIONS (EN)", n_en["p4_method_guard"]),
        ]:
            ax_p2.text(0.0, y2, sec_t, color="#0b2545", fontsize=7.9, fontweight="bold", va="top", transform=ax_p2.transAxes)
            y2 -= 0.023
            wrapped2 = _wrap(body_s, 118)
            ax_p2.text(0.0, y2, wrapped2, color="#1e293b", fontsize=7.0, va="top", linespacing=1.22, transform=ax_p2.transAxes)
            y2 -= 0.0180 * (wrapped2.count("\n") + 1.9)

        fig2.text(0.5, 0.022, "Page 2 / 2  •  https://vhm43564h.github.io/VN-DARU-2/  •  DOI: 10.5281/zenodo.24855725", ha="center", color="#64748b", fontsize=6.9)
        pdf.savefig(fig2)
        plt.close(fig2)


def main():
    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    data_dir = os.path.join(repo_root, "docs", "data")
    rep_dir = os.path.join(repo_root, "docs", "reports")
    arch_dir = os.path.join(rep_dir, "archive")
    os.makedirs(data_dir, exist_ok=True)
    os.makedirs(rep_dir, exist_ok=True)
    os.makedirs(arch_dir, exist_ok=True)

    payload = build_report_payload(repo_root)

    json_p = os.path.join(data_dir, "vndaru_weekly_report.json")
    js_p = os.path.join(data_dir, "vndaru_weekly_report.js")
    with open(json_p, "w", encoding="utf-8", newline="\n") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    with open(js_p, "w", encoding="utf-8", newline="\n") as f:
        f.write("window.VNDARU_WEEKLY_REPORT = ")
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
        f.write(";\n")

    md_latest = os.path.join(rep_dir, "VN_DARU_Weekly_Report_Latest.md")
    md_arch = os.path.join(arch_dir, f"VN_DARU_Report_{payload['week_start']}.md")
    html_latest = os.path.join(rep_dir, "VN_DARU_Weekly_Report_Latest.html")
    pdf_latest = os.path.join(rep_dir, "VN_DARU_Weekly_Report_Latest.pdf")

    write_markdown_report(payload, md_latest)
    write_markdown_report(payload, md_arch)
    write_html_report(payload, html_latest)
    write_pdf_report(payload, pdf_latest)

    m = payload["metrics"]
    print(
        f"[OK] Generated Dynamic Weekly Intelligence ({payload['week_start']} to {payload['week_end']}): "
        f"VN-DARU={m['vn_daru']:.2f} [{m['ci95_lo']:.2f}, {m['ci95_hi']:.2f}], {len(payload['week_signals'])} media signals -> {html_latest} & {pdf_latest}"
    )


if __name__ == "__main__":
    main()
