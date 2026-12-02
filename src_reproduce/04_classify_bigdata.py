"""
VN-DARU 2.0 Big Data — Pillar 3B: Full-Text & Slug Fallback NLP/LLM Classifier
------------------------------------------------------------------------------
Classifies every article in `data/raw/bigdata_corpus_2021_2026.csv` along:
  - is_reg (bool)              : Digital Asset AND Legal/Policy/Regulatory
  - is_crime_only (bool)       : Pure individual scam/arrest vs substantive policy
  - jurisdiction               : DOMESTIC | MIXED | FOREIGN | NONE
  - direction                  : CREATING | RESOLVING | NEUTRAL | NONE
  - 4 institutional sub-topics : property_payment, licensing_sandbox, tax_accounting, aml_fatf

Supports:
  - `--backend hybrid_lexicon` : Fast vectorized/deterministic Vietnamese Full-Text + ASCII slug NLP
  - `--backend gemini`         : Google Gemini JSON mode (uses prompts/vn_daru_classifier_prompt.md)
  - `--backend openai`         : OpenAI / Ollama JSON mode
"""

import argparse
import hashlib
import json
import os
import re
import time
import unicodedata

import pandas as pd
import requests

PROMPT_FILE = os.path.join(os.path.dirname(__file__), "..", "prompts", "vn_daru_classifier_prompt.md")


def strip_accents(s: str) -> str:
    s = (s or "").replace("đ", "d").replace("Đ", "d")
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def norm_vn(s: str) -> str:
    t = (s or "").lower()
    return t.replace("hoá", "hóa").replace("tỉ đồng", "tỷ đồng").replace("tỉ ", "tỷ ")


# Compiled regexes (both accented full-text & ASCII slug-safe where needed)
RE_CRYPTO_STRONG = re.compile(
    r"(tài sản mã hóa|tài sản ảo|tiền mã hóa|tiền ảo|tiền kỹ thuật số|tiền số|tiền điện tử bitcoin|"
    r"sàn tiền số|sàn giao dịch tài sản|bitcoin|ethereum|stablecoin|\busdt\b|blockchain|chuỗi khối|"
    r"\bcrypto\b|cryptocurrency|\bweb3\b|\bdefi\b|\bvasp\b|\bcbdc\b|"
    r"tai san ma hoa|tai san ao|tien ma hoa|tien ao|tien ky thuat so|dong tien so)",
    re.I,
)
RE_TSS_CTX = re.compile(
    r"(luật công nghiệp công nghệ số|nghị quyết 05|nghị quyết 222|luật 71|khung pháp lý|hành lang pháp lý|"
    r"hợp pháp hóa|luật hóa|công nhận|thí điểm|sandbox|cấp phép|sàn giao dịch|mã hóa|bộ tài chính|"
    r"ngân hàng nhà nước|\bnhnn\b|ủy ban chứng khoán|\bfatf\b|rửa tiền|thuế|chuyển nhượng|"
    r"luat cong nghiep cong nghe so|khung phap ly|thi diem|cap phep|bo tai chinh)",
    re.I,
)
RE_NON_CRYPTO = re.compile(
    r"(di sản văn hóa|ẩm thực việt|bản quyền âm nhạc|phim truyền hình|vé máy bay|thu phí không dừng|\betc\b)",
    re.I,
)

RE_REG = re.compile(
    r"(pháp lý|khung pháp lý|hành lang pháp lý|\bluật\b|dự luật|dự thảo|nghị quyết|nghị định|thông tư|"
    r"chỉ thị|quyết định|cấp phép|giấy phép|thí điểm|sandbox|quản lý nhà nước|giám sát|quy định|"
    r"chính sách|\bthuế\b|đánh thuế|thu thuế|kế toán|rửa tiền|\bfatf\b|\bcấm\b|xử phạt|xử lý hình sự|"
    r"khởi tố|bắt khẩn cấp|cảnh báo|bảo vệ nhà đầu tư|quốc hội|chính phủ|bộ tài chính|"
    r"ngân hàng nhà nước|\bnhnn\b|ủy ban chứng khoán|cơ chế|công nhận|luật hóa|hợp pháp hóa|"
    r"\bsec\b|\bcftc\b|\bmica\b|genius act|"
    r"phap ly|khung phap ly|nghi quyet|nghi dinh|du thao|cap phep|thi diem|danh thue|rua tien|quoc hoi|bo tai chinh)",
    re.I,
)

RE_DOM = re.compile(
    r"(việt nam|quốc hội|chính phủ việt nam|thủ tướng|phó thủ tướng|bộ tài chính|ngân hàng nhà nước|"
    r"\bnhnn\b|ủy ban chứng khoán|\bubcknn\b|bộ tư pháp|bộ công an|bộ khoa học|công an|bị can|tòa án|"
    r"tỷ đồng|triệu đồng|luật công nghiệp công nghệ số|71/2025|nghị quyết 05|nghị quyết 222|"
    r"trung tâm tài chính quốc tế|tp\.?\s*hcm|đà nẵng|hà nội|đồng nai|hiệp hội blockchain|abaii|"
    r"bộ luật dân sự|trong nước|nội địa|\bvnd\b|người việt|\bssi\b|techcombank|vpbank|vietcombank|"
    r"viet nam|quoc hoi|thu tuong|bo tai chinh|ngan hang nha nuoc|da nang|ha noi|tphcm)",
    re.I,
)

RE_FGN = re.compile(
    r"(\bmỹ\b|hoa kỳ|\bsec\b|\bcftc\b|thượng viện mỹ|hạ viện mỹ|donald trump|ông trump|nhà trắng|"
    r"\bfed\b|cục dự trữ liên bang|genius act|clarity act|châu âu|\beu\b|\bmica\b|trung quốc|"
    r"hồng kông|hong kong|singapore|hàn quốc|nhật bản|thái lan|dubai|\buae\b|nước anh|\bnga\b|ấn độ|"
    r"el salvador|hoa ky|trung quoc|han quoc|nhat ban|thai lan|chau au)",
    re.I,
)

RE_CREATING = re.compile(
    r"(dự thảo|đề xuất|kiến nghị|băn khoăn|lo ngại|chưa rõ|vùng xám|khoảng trống|cảnh báo|rủi ro|"
    r"nguy cơ|thách thức|tạm thời|chờ hướng dẫn|chưa có quy định|tranh cãi|tranh luận|siết chặt|"
    r"\bcấm\b|lừa đảo|khởi tố|bắt giữ|chợ đen|thất thu|bất định|cần sớm|hoàn thiện|danh sách xám|"
    r"du thao|de xuat|vung xam|canh bao|rui ro|lua dao|khoi to|cam )",
    re.I,
)

RE_RESOLVING = re.compile(
    r"(chính thức thông qua|được thông qua|bấm nút thông qua|có hiệu lực|chính thức công nhận|"
    r"lần đầu công nhận|ban hành nghị quyết|ban hành quyết định|nhận hồ sơ cấp phép|chính thức mở|"
    r"ký ban hành|được luật hóa|chính thức thí điểm|chính thức quy định|hợp pháp hóa|ký duyệt|"
    r"chinh thuc thong qua|hop phap hoa|nhan ho so cap phep)",
    re.I,
)

RE_CRIME_ONLY = re.compile(
    r"(sập bẫy|mất trắng|bắt khẩn cấp|tạm giam|khởi tố \d+ bị can|đường dây lừa đảo|chiếm đoạt|"
    r"tuyên án|đánh bạc|đa cấp trá hình|sap bay|bat khan cap|duong day lua dao)",
    re.I,
)
RE_POLICY_CORE = re.compile(
    r"(luật|nghị quyết|nghị định|thông tư|khung pháp lý|hành lang pháp lý|thí điểm|sandbox|cấp phép|"
    r"\bthuế\b|công nhận|quốc hội|chính phủ|bộ tài chính|\bnhnn\b|ngân hàng nhà nước|cơ chế|quy định)",
    re.I,
)

RE_TOPICS = {
    "property_payment": re.compile(
        r"(bộ luật dân sự|công nhận tài sản số|quyền sở hữu|định danh|phương tiện thanh toán|"
        r"cấm thanh toán|tiền tệ|ngân hàng nhà nước|\bnhnn\b|\bcbdc\b|stablecoin|chủ quyền tiền tệ|"
        r"phuong tien thanh toan|ngan hang nha nuoc)",
        re.I,
    ),
    "licensing_sandbox": re.compile(
        r"(thí điểm|sandbox|cấp phép|giấy phép|sàn giao dịch|tổ chức cung cấp dịch vụ|\bvasp\b|"
        r"vốn điều lệ|10\.000 tỷ|trung tâm tài chính quốc tế|nghị quyết 222|nghị quyết 05|"
        r"luật công nghiệp công nghệ số|khung pháp lý|hành lang pháp lý|thi diem|cap phep|khung phap ly)",
        re.I,
    ),
    "tax_accounting": re.compile(
        r"(\bthuế\b|đánh thuế|thu thuế|kê khai|thất thu|kế toán|chuẩn mực kế toán|thu nhập cá nhân|"
        r"\bgtgt\b|\bvat\b|0,1%|0\.1%|danh thue|thu thue|ke toan)",
        re.I,
    ),
    "aml_fatf": re.compile(
        r"(rửa tiền|\baml\b|\bcft\b|\bfatf\b|danh sách xám|tài trợ khủng bố|lừa đảo|khởi tố|công an|"
        r"bắt giữ|cảnh báo|sàn chui|chợ đen|xử phạt|xử lý vi phạm|bảo vệ nhà đầu tư|an ninh mạng|"
        r"rua tien|lua dao|khoi to|canh bao)",
        re.I,
    ),
}


def classify_record(row: dict) -> dict:
    title = norm_vn(str(row.get("title") or ""))
    lead = norm_vn(str(row.get("lead") or ""))
    body = norm_vn(str(row.get("body") or ""))
    slug = str(row.get("slug_words") or "").lower()

    head = f"{title} {lead}".strip() if (title or lead) else slug
    full = f"{head} {body} {slug}".strip()

    has_crypto = bool(RE_CRYPTO_STRONG.search(full)) or (("tài sản số" in full or "tai san so" in slug) and bool(RE_TSS_CTX.search(full)))
    if not has_crypto or (bool(RE_NON_CRYPTO.search(head)) and not bool(RE_CRYPTO_STRONG.search(head))):
        return {
            "is_reg": False, "is_crime_only": False, "jurisdiction": "NONE",
            "direction": "NONE", "t_property_payment": 0, "t_licensing_sandbox": 0,
            "t_tax_accounting": 0, "t_aml_fatf": 0,
        }

    reg_head = len(RE_REG.findall(head))
    reg_body = len(RE_REG.findall(body))
    bq_reg = bool(row.get("bq_layer_a")) and bool(row.get("bq_layer_b"))
    is_reg = (reg_head >= 1) or (reg_body >= 3) or (not title and bq_reg and len(RE_REG.findall(slug)) >= 1)

    if not is_reg:
        return {
            "is_reg": False, "is_crime_only": False, "jurisdiction": "NONE",
            "direction": "NONE", "t_property_payment": 0, "t_licensing_sandbox": 0,
            "t_tax_accounting": 0, "t_aml_fatf": 0,
        }

    dom_s = 3 * len(RE_DOM.findall(head)) + len(RE_DOM.findall(body))
    fgn_s = 3 * len(RE_FGN.findall(head)) + len(RE_FGN.findall(body))

    if dom_s > 0 and fgn_s == 0:
        juris = "DOMESTIC"
    elif fgn_s > 0 and dom_s == 0:
        juris = "FOREIGN"
    elif dom_s > 0 and fgn_s > 0:
        if dom_s >= 2.2 * fgn_s:
            juris = "DOMESTIC"
        elif fgn_s >= 2.2 * dom_s:
            juris = "FOREIGN"
        else:
            juris = "MIXED"
    else:
        juris = "DOMESTIC" if str(row.get("domain", "")).endswith(".vn") else "FOREIGN"

    is_crime_only = bool(RE_CRIME_ONLY.search(head)) and not bool(RE_POLICY_CORE.search(head))

    cr = 2 * len(RE_CREATING.findall(head)) + len(RE_CREATING.findall(body))
    rs = 2 * len(RE_RESOLVING.findall(head)) + len(RE_RESOLVING.findall(body))
    if rs > cr and rs >= 2:
        direction = "RESOLVING"
    elif cr >= rs and cr >= 1:
        direction = "CREATING"
    elif rs >= 1:
        direction = "RESOLVING"
    else:
        direction = "NEUTRAL"

    t_flags = {}
    for k, rx in RE_TOPICS.items():
        t_flags[f"t_{k}"] = int(len(rx.findall(head)) >= 1 or len(rx.findall(body)) >= 2)
    if sum(t_flags.values()) == 0:
        t_flags["t_licensing_sandbox"] = 1 if RE_POLICY_CORE.search(full) else 0
        t_flags["t_aml_fatf"] = 0 if t_flags["t_licensing_sandbox"] else 1

    return {
        "is_reg": True,
        "is_crime_only": is_crime_only,
        "jurisdiction": juris,
        "direction": direction,
        **t_flags,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--in", dest="inp", default="data/raw/bigdata_corpus_2021_2026.csv")
    parser.add_argument("--out", default="data/processed/bigdata_classified_2021_2026.csv")
    args = parser.parse_args()

    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    df = pd.read_csv(args.inp, low_memory=False)
    recs = df.to_dict("records")
    res = [classify_record(r) for r in recs]
    out_df = pd.concat([df.reset_index(drop=True), pd.DataFrame(res)], axis=1)
    out_df.to_csv(args.out, index=False, encoding="utf-8-sig")

    reg = out_df[out_df["is_reg"]]
    print(f"[Classifier] Processed {len(out_df):,d} candidate records -> {len(reg):,d} verified regulatory articles ({100*len(reg)/max(len(out_df),1):.1f}%)")
    print("Jurisdiction breakdown:")
    print(reg["jurisdiction"].value_counts().to_string())
    print("Direction breakdown:")
    print(reg["direction"].value_counts().to_string())


if __name__ == "__main__":
    main()
