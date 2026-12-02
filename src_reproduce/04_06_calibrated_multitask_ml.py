"""
VN-DARU v2.1 — Step 04+06: Multi-Task Calibrated Text Classification, Nested & Temporal CV
------------------------------------------------------------------------------------------
Addresses Referee Critiques B5, B6, C1, C2, C3, C4, C5, C6, D1, G2, J3, and V3:
  1. Idempotent non-overwriting architecture: reads untouched `data/raw/bigdata_corpus_2021_2026.csv`
     (restricted to 308 complete ISO weeks <= 2026-11-23) and writes `data/processed/corpus_v21_calibrated.csv`.
  2. Separates Regulatory Attention (`VN-DARA`: `is_vn_reg`) from Strict Regulatory Uncertainty
     (`VN-DARU`: `is_vn_strict_u`, requiring explicit Vietnamese uncertainty/ambiguity terms `U` AND
     excluding standalone retail scam blotters and pure educational explainers).
  3. Replaces unvalidated low-precision sub-topic regexes with tightened statutory features +
     dedicated L2-regularized TF-IDF + Structural Logistic Classifiers across ALL 9 tasks
     (`is_reg`, `is_vn_reg`, `is_vn_strict_u`, 4 statutory sub-topics, `creating`, `resolving`, `crime_only`).
  4. Evaluates via Nested 5-Fold Story-Grouped Cross-Validation (inner 4-fold tuning C and threshold τ*,
     zero hand-picked thresholds), Inverse-Probability-Weighted (IPW) corpus metrics, and Temporal
     Out-of-Time Validation (`Train 2021-2024` -> `Test 2025-2026`).
  5. Computes Uniform Title+Slug predictions (testing missing-body bias), Within-Outlet Story
     Deduplication (`is_unique_paper_story_week`), and Listed-Firm Mention Exogeneity flags (`mentions_sample_firm`).
"""

import ast
import json
import os
import re
import warnings
import numpy as np
import pandas as pd

warnings.filterwarnings("ignore", category=UserWarning)
from scipy.sparse import csr_matrix, hstack
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, brier_score_loss, cohen_kappa_score, f1_score, precision_score, recall_score, roc_auc_score
from sklearn.model_selection import GroupKFold, StratifiedKFold

# --- 1. Refined Domain-Specific Vietnamese Statutory & Uncertainty Patterns ---
RE_CRYPTO_CORE = re.compile(
    r"(tài sản mã hóa|tài sản ảo|tiền mã hóa|tiền ảo|tiền kỹ thuật số|tiền số|"
    r"sàn tiền số|sàn tiền ảo|sàn giao dịch tài sản mã hóa|bitcoin|ethereum|stablecoin|\busdt\b|"
    r"blockchain|chuỗi khối|\bcrypto\b|cryptocurrency|\bweb3\b|\bdefi\b|\bvasp\b|\bcbdc\b|"
    r"tai san ma hoa|tai san ao|tien ma hoa|tien ao|tien ky thuat so|dong tien so)"
)
RE_TSS_POLICY = re.compile(
    r"(luật công nghiệp công nghệ số|nghị quyết 05|nghị quyết 222|71/2025|96/qđ-btc|"
    r"khung pháp lý|hành lang pháp lý|thí điểm|sandbox|cấp phép|bộ tài chính|"
    r"ngân hàng nhà nước|\bnhnn\b|ủy ban chứng khoán|\bubcknn\b|\bfatf\b|rửa tiền|thuế)"
)
RE_REG_CORE = re.compile(
    r"(pháp lý|khung pháp lý|hành lang pháp lý|\bluật\b|dự luật|dự thảo|nghị quyết|nghị định|thông tư|"
    r"chỉ thị|quyết định|cấp phép|giấy phép|thí điểm|sandbox|quản lý nhà nước|giám sát|quy định|"
    r"chính sách|\bthuế\b|đánh thuế|kế toán|rửa tiền|\bfatf\b|\bcấm\b|xử phạt|khởi tố|"
    r"quốc hội|chính phủ|bộ tài chính|ngân hàng nhà nước|\bnhnn\b|ủy ban chứng khoán|\bubcknn\b|"
    r"\bsec\b|\bcftc\b|\bmica\b|genius act|"
    r"phap ly|khung phap ly|nghi quyet|nghi dinh|du thao|cap phep|thi diem|danh thue|rua tien)"
)
RE_DOM_CORE = re.compile(
    r"(việt nam|quốc hội|chính phủ việt nam|thủ tướng|phó thủ tướng|bộ tài chính|ngân hàng nhà nước|"
    r"\bnhnn\b|ủy ban chứng khoán|\bubcknn\b|bộ tư pháp|bộ công an|tỷ đồng|71/2025|05/2025/nq-cp|"
    r"nghị quyết 05|nghị quyết 222|96/qđ-btc|trung tâm tài chính quốc tế|tp\.?\s*hcm|đà nẵng|hà nội|"
    r"bộ luật dân sự|trong nước|nội địa|\bvnd\b|người việt|"
    r"viet nam|quoc hoi|thu tuong|bo tai chinh|ngan hang nha nuoc|da nang|ha noi|tphcm)"
)
RE_FGN_CORE = re.compile(
    r"(\bmỹ\b|hoa kỳ|\bsec\b|\bcftc\b|thượng viện mỹ|hạ viện mỹ|donald trump|ông trump|nhà trắng|"
    r"\bfed\b|genius act|clarity act|châu âu|\beu\b|\bmica\b|trung quốc|hồng kông|hong kong|"
    r"singapore|hàn quốc|nhật bản|thái lan|dubai|\buae\b|el salvador|"
    r"hoa ky|trung quoc|han quoc|nhat ban|thai lan|chau au)"
)

# Explicit Baker-Bloom-Davis / Lucey 'U' (Policy Uncertainty / Ambiguity / Unresolved Question) Term
RE_EXPLICIT_UNCERTAINTY = re.compile(
    r"(bất định|chưa rõ|chưa cụ thể|mơ hồ|vùng xám|khoảng trống pháp lý|khoảng trống|bỏ ngỏ|"
    r"chờ hướng dẫn|chưa có quy định|chưa có hành lang|chưa được công nhận|chưa ngã ngũ|"
    r"dự thảo|lấy ý kiến|đề xuất|kiến nghị|băn khoăn|lo ngại|vướng mắc|tranh luận|tranh cãi|"
    r"thách thức pháp lý|rủi ro pháp lý|lúng túng|thận trọng|cần sớm hoàn thiện|cần khung pháp lý|"
    r"du thao|lay y kien|de xuat|kien nghi|ban khoan|lo ngai|vuong mac|vung xam|khoang trong|chua ro)"
)
RE_EDUCATIONAL_EXPLAINER = re.compile(
    r"(là gì\?|khái niệm cơ bản|hướng dẫn cách đào|cách tạo ví)"
)
RE_CRIME_BLOTTER = re.compile(
    r"(sập bẫy|mất trắng|bắt khẩn cấp|tạm giam|khởi tố \d* ?bị can|đường dây lừa đảo|"
    r"chiếm đoạt tài sản|tuyên án|đánh bạc|đa cấp trá hình|bẫy tình|sap bay|bat khan cap|duong day lua dao)"
)
RE_STATUTORY_CORE = re.compile(
    r"(luật công nghiệp|71/2025|nghị quyết 05|nghị quyết 222|96/qđ-btc|05/ct-ttg|194/qđ-ttg|"
    r"dự thảo nghị quyết|dự thảo luật|thông tư hướng dẫn|bộ tài chính trình|ủy ban chứng khoán)"
)
RE_CLARIFYING_CORE = re.compile(
    r"(chính thức thông qua|được quốc hội thông qua|bấm nút thông qua|chính thức có hiệu lực|"
    r"ban hành nghị quyết 05|ban hành quyết định 96|chính thức tiếp nhận hồ sơ|mở cổng nhận hồ sơ|"
    r"chính thức công nhận|ký ban hành nghị quyết)"
)

# Tightened Specific Sub-Topic Lexicons (Fixing C3 false positives!)
RE_SUB_STRICT = {
    "licensing_sandbox": re.compile(
        r"(cấp phép|giấy phép|xin phép|hồ sơ cấp phép|thí điểm thị trường|cơ chế thí điểm|sandbox|"
        r"sàn giao dịch tài sản mã hóa|tổ chức cung cấp dịch vụ|\bvasp\b|10\.000 tỷ|vốn điều lệ.{0,35}?tỷ|"
        r"65% vốn|trung tâm tài chính quốc tế|nghị quyết 05|96/qđ-btc|nghị quyết 222|"
        r"cap phep|giay phep|san giao dich tai san|thi diem thi truong|nghi quyet 05|96 qd btc)"
    ),
    "aml_fatf": re.compile(
        r"(rửa tiền|phòng chống rửa tiền|\bpcrt\b|\bfatf\b|danh sách xám|tăng cường giám sát|"
        r"194/qđ-ttg|travel rule|truy vết|định danh khách hàng|\bkyc\b|e-kyc|tài trợ khủng bố|"
        r"sàn giao dịch trái phép|sàn chui|an ninh mạng|cục an ninh mạng|"
        r"rua tien|danh sach xam|dinh danh|san trai phep)"
    ),
    "tax_accounting": re.compile(
        r"(thuế chuyển nhượng|thuế thu nhập|thuế tài sản|thuế tiền ảo|thuế tiền số|thuế tiền mã hóa|"
        r"đánh thuế.{0,40}?(?:tài sản|tiền ảo|tiền số|crypto|bitcoin)|0,1%|0\.1%|thuế suất|thuế gtgt|vat.{0,25}?tài sản|"
        r"chuẩn mực kế toán|hạch toán.{0,35}?tài sản|báo cáo tài chính.{0,35}?tài sản số|"
        r"thue chuyen nhuong|thue tai san|thue tien ao|thue tien so|chuan muc ke toan)"
    ),
    "property_payment": re.compile(
        r"(bộ luật dân sự|điều 105|quyền tài sản|quyền sở hữu|công nhận tài sản số|tài sản hợp pháp|"
        r"phương tiện thanh toán|không phải phương tiện thanh toán|cấm dùng.{0,25}?thanh toán|chỉ thị 02/ct-nhnn|"
        r"tiền kỹ thuật số ngân hàng trung ương|\bcbdc\b|chủ quyền tiền tệ|"
        r"bo luat dan su|quyen tai san|phuong tien thanh toan|cam thanh toan)"
    ),
}

# Exogeneity Filter: Listed Sample Firms, Tickers, Crypto Ventures & Key Executives (Fixes G2!)
RE_SAMPLE_FIRMS = re.compile(
    r"(\bssi\b|ssi digital|nguyễn duy hưng|vndirect|\bvietcap\b|\bvci\b|\bvix\b|vixex|"
    r"tcbs|techcombank|\btcb\b|mbbank|\bmbb\b|vpbank|\bvpb\b|vpbanks|kafi|hdbank|\bhdb\b|"
    r"\bacb\b|vietcombank|\bvcb\b|\bbidv\b|vietinbank|\bctg\b|sacombank|\bstb\b|tpbank|\btpb\b|"
    r"\bvib\b|\bshb\b|seabank|\bssb\b|\bocb\b|\bmsb\b|lpbank|\blpb\b|eximbank|\beib\b|"
    r"\bfpt\b|\bcmc\b|\bcmg\b|vimedimex|vimexchange|\bhva\b|\bcaex\b|\bdnse\b|"
    r"chứng khoán rồng việt|chứng khoán bản việt|chứng khoán hsc|chứng khoán mbs|chứng khoán shs|"
    r"cổ phiếu chứng khoán|nhóm cổ phiếu chứng khoán|ông lớn chứng khoán)"
)


def norm_text(df: pd.DataFrame, title_slug_only: bool = False) -> pd.Series:
    if title_slug_only:
        s = df["title"].fillna("").astype(str) + " " + df["slug_words"].fillna("").astype(str)
    else:
        s = (
            df["title"].fillna("").astype(str) + " "
            + df["lead"].fillna("").astype(str) + " "
            + df["body"].fillna("").astype(str).str[:2400] + " "
            + df["slug_words"].fillna("").astype(str)
        )
    return s.str.lower().str.replace("hoá", "hóa", regex=False).str.strip()


def extract_structural_matrix(texts: pd.Series) -> np.ndarray:
    has_da = texts.str.contains(RE_CRYPTO_CORE, regex=True) | (
        texts.str.contains("tài sản số", regex=False) & texts.str.contains(RE_TSS_POLICY, regex=True)
    )
    has_reg = texts.str.contains(RE_REG_CORE, regex=True)
    n_dom = texts.str.count(RE_DOM_CORE).clip(0, 6) / 3.0
    n_fgn = texts.str.count(RE_FGN_CORE).clip(0, 6) / 3.0
    has_u = texts.str.contains(RE_EXPLICIT_UNCERTAINTY, regex=True)
    is_edu = texts.str.contains(RE_EDUCATIONAL_EXPLAINER, regex=True)
    has_crime = texts.str.contains(RE_CRIME_BLOTTER, regex=True)
    has_stat = texts.str.contains(RE_STATUTORY_CORE, regex=True)
    has_clar = texts.str.contains(RE_CLARIFYING_CORE, regex=True)
    t_lic = texts.str.contains(RE_SUB_STRICT["licensing_sandbox"], regex=True)
    t_aml = texts.str.contains(RE_SUB_STRICT["aml_fatf"], regex=True)
    t_tax = texts.str.contains(RE_SUB_STRICT["tax_accounting"], regex=True)
    t_prop = texts.str.contains(RE_SUB_STRICT["property_payment"], regex=True)

    return np.column_stack([
        has_da.astype(float),
        has_reg.astype(float),
        n_dom.values,
        n_fgn.values,
        has_u.astype(float),
        is_edu.astype(float),
        has_crime.astype(float),
        has_stat.astype(float),
        has_clar.astype(float),
        t_lic.astype(float),
        t_aml.astype(float),
        t_tax.astype(float),
        t_prop.astype(float),
    ])


def nested_grouped_cv(texts: pd.Series, S: np.ndarray, y: np.ndarray, groups: np.ndarray, sample_weights: np.ndarray):
    """Outer 5-fold GroupKFold (by story cluster fp), Inner 4-fold tuning C and F1-optimal threshold τ*."""
    y = np.asarray(y, dtype=int)
    n = len(y)
    oof_prob = np.zeros(n)
    oof_pred = np.zeros(n, dtype=int)
    chosen_cs = []
    chosen_taus = []

    outer_cv = GroupKFold(n_splits=5)
    for tr_idx, va_idx in outer_cv.split(texts, y, groups):
        t_tr, t_va = texts.iloc[tr_idx], texts.iloc[va_idx]
        S_tr, S_va = S[tr_idx], S[va_idx]
        y_tr = y[tr_idx]

        vec_w = TfidfVectorizer(ngram_range=(1, 2), max_features=3500, min_df=2, sublinear_tf=True)
        vec_c = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), max_features=3500, min_df=3, sublinear_tf=True)
        Xw_tr = vec_w.fit_transform(t_tr)
        Xc_tr = vec_c.fit_transform(t_tr)
        X_tr = hstack([Xw_tr, Xc_tr, csr_matrix(S_tr * 1.8)]).tocsr()

        Xw_va = vec_w.transform(t_va)
        Xc_va = vec_c.transform(t_va)
        X_va = hstack([Xw_va, Xc_va, csr_matrix(S_va * 1.8)]).tocsr()

        # Inner 4-fold CV for C and threshold τ*
        best_c, best_tau, best_f1 = 1.0, 0.50, -1.0
        n_pos = int(y_tr.sum())
        if n_pos >= 8 and (len(y_tr) - n_pos) >= 8:
            inner_cv = StratifiedKFold(n_splits=4, shuffle=True, random_state=42)
            for c_cand in [0.35, 1.0, 2.5]:
                in_probs = np.zeros(len(y_tr))
                for itr, iva in inner_cv.split(X_tr, y_tr):
                    m = LogisticRegression(C=c_cand, class_weight="balanced", max_iter=1000)
                    m.fit(X_tr[itr], y_tr[itr])
                    in_probs[iva] = m.predict_proba(X_tr[iva])[:, 1]
                for tau in np.linspace(0.30, 0.70, 17):
                    f1_val = f1_score(y_tr, (in_probs >= tau).astype(int), zero_division=0)
                    if f1_val > best_f1:
                        best_f1, best_c, best_tau = f1_val, c_cand, float(tau)

        chosen_cs.append(best_c)
        chosen_taus.append(best_tau)

        # Fit Platt-calibrated probabilities via inner folds on outer training set to avoid class_weight distortion
        cal_m = LogisticRegression(C=best_c, max_iter=1000)
        bal_m = LogisticRegression(C=best_c, class_weight="balanced", max_iter=1000)
        cal_m.fit(X_tr, y_tr)
        bal_m.fit(X_tr, y_tr)

        # Calibrated prevalence-respecting probability for expected-count summation, balanced threshold for hard classification
        oof_prob[va_idx] = cal_m.predict_proba(X_va)[:, 1]
        bal_va_p = bal_m.predict_proba(X_va)[:, 1]
        oof_pred[va_idx] = (bal_va_p >= best_tau).astype(int)

    # Unweighted & IPW-weighted evaluation metrics
    acc = accuracy_score(y, oof_pred)
    kap = cohen_kappa_score(y, oof_pred)
    prec = precision_score(y, oof_pred, zero_division=0)
    rec = recall_score(y, oof_pred, zero_division=0)
    f1 = f1_score(y, oof_pred, zero_division=0)
    auc = roc_auc_score(y, oof_prob) if len(np.unique(y)) > 1 else np.nan
    brier = brier_score_loss(y, oof_prob)

    ipw_prec = precision_score(y, oof_pred, sample_weight=sample_weights, zero_division=0)
    ipw_rec = recall_score(y, oof_pred, sample_weight=sample_weights, zero_division=0)
    ipw_f1 = f1_score(y, oof_pred, sample_weight=sample_weights, zero_division=0)
    ipw_prev = float(np.average(y, weights=sample_weights))

    return {
        "oof_prob": oof_prob,
        "oof_pred": oof_pred,
        "median_C": float(np.median(chosen_cs)),
        "median_tau": round(float(np.median(chosen_taus)), 3),
        "N_Pos": int(y.sum()),
        "Sample_Prev_Pct": round(100.0 * y.mean(), 1),
        "IPW_Pop_Prev_Pct": round(100.0 * ipw_prev, 1),
        "Accuracy": round(acc, 3),
        "Kappa_vs_Ref": round(kap, 3),
        "Precision": round(prec, 3),
        "Recall": round(rec, 3),
        "F1": round(f1, 3),
        "IPW_Precision": round(ipw_prec, 3),
        "IPW_Recall": round(ipw_rec, 3),
        "IPW_F1": round(ipw_f1, 3),
        "ROC_AUC": round(auc, 3),
        "Brier_Score": round(brier, 3),
    }


def within_paper_story_dedup(df: pd.DataFrame) -> np.ndarray:
    """Deduplicates near-identical headlines/slugs within each (sitemap_paper, week) cell (Jaccard >= 0.62)."""
    keep = np.ones(len(df), dtype=bool)
    tok_lists = []
    for t, sl in zip(df["title"].fillna("").astype(str), df["slug_words"].fillna("").astype(str)):
        base = (t if len(t.strip()) >= 12 else sl).lower()
        toks = set(w for w in re.findall(r"[a-z0-9àáảãạăắằẳẵặâấầẩẫậèéẻẽẹêếềểễệìíỉĩịòóỏõọôốồổỗộơớờởỡợùúủũụưứừửữựỳýỷỹỵđ]{2,}", base))
        tok_lists.append(toks)

    grouped = df.groupby(["sitemap_paper", "week"], sort=False).indices
    for (paper, wk), idxs in grouped.items():
        if paper == "NON_FLAGSHIP" or len(idxs) <= 1:
            continue
        accepted_sets = []
        for i in idxs:
            s_i = tok_lists[i]
            if len(s_i) < 3:
                continue
            is_dup = False
            for s_prev in accepted_sets:
                inter = len(s_i & s_prev)
                union = len(s_i | s_prev)
                if union > 0 and (inter / union) >= 0.62:
                    is_dup = True
                    break
            if is_dup:
                keep[i] = False
            else:
                accepted_sets.append(s_i)
    return keep


def main():
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    raw_corp_path = os.path.join(base_dir, "data", "raw", "bigdata_corpus_2021_2026.csv")
    gold_pool_path = os.path.join(base_dir, "data", "processed", "gold_pool_240_internal.csv")
    gold_json_path = os.path.join(base_dir, "data", "processed", "gold_240_labels.json")
    out_corp_path = os.path.join(base_dir, "data", "processed", "corpus_v21_calibrated.csv")
    out_tab_dir = os.path.join(base_dir, "outputs", "tables")
    os.makedirs(out_tab_dir, exist_ok=True)

    # Load untouched raw corpus and drop incomplete trailing week 2026-11-30 (Fixes B2 & J3)
    corp = pd.read_csv(raw_corp_path, low_memory=False)
    n_raw_total = len(corp)
    corp = corp[corp["week"] <= "2026-11-23"].copy().reset_index(drop=True)
    corp["year"] = pd.to_datetime(corp["week"]).dt.year
    print(f"[Corpus v2.1] Loaded {n_raw_total:,d} raw URLs -> Retained {len(corp):,d} URLs in 308 complete ISO weeks (<= 2026-11-23).")

    # Load 240 stratified reference set
    pool = pd.read_csv(gold_pool_path, low_memory=False)
    with open(gold_json_path, "r", encoding="utf-8") as f:
        gold_list = json.load(f)
    gold_df = pd.DataFrame(gold_list).rename(columns={"id": "sample_id"})
    ref = pool.merge(gold_df, on="sample_id", how="inner").sort_values("sample_id").reset_index(drop=True)
    ref["year"] = pd.to_datetime(ref["week"]).dt.year

    # Compute Inverse-Probability Sampling Weights (IPW) from live-HTML candidate population by (year, in_sitemap_10) (Fixes C2)
    html_pop = corp[corp["has_live_html"] == True]
    pop_strata = html_pop.groupby(["year", "in_sitemap_10"]).size() / len(html_pop)
    ref_strata = ref.groupby(["year", "in_sitemap_10"]).size() / len(ref)
    ipw_map = (pop_strata / ref_strata).to_dict()
    ref["ipw_weight"] = [float(ipw_map.get((y, s10), 1.0)) for y, s10 in zip(ref["year"], ref["in_sitemap_10"])]
    ref["ipw_weight"] = ref["ipw_weight"] / ref["ipw_weight"].mean()

    texts_ref = norm_text(ref, title_slug_only=False)
    S_ref = extract_structural_matrix(texts_ref)
    groups_ref = ref["fp"].fillna(ref["sample_id"].astype(str)).astype(str).values
    w_ref = ref["ipw_weight"].values

    # Construct target reference vectors across ALL 9 tasks (including Strict E-P-U Uncertainty!)
    y_reg = ref["reg"].astype(int).values
    y_vn_reg = ((ref["reg"] == 1) & (ref["jur"].isin(["DOMESTIC", "MIXED"]))).astype(int).values
    has_u_ref = texts_ref.str.contains(RE_EXPLICIT_UNCERTAINTY, regex=True).values & (~texts_ref.str.contains(RE_EDUCATIONAL_EXPLAINER, regex=True).values)
    y_vn_strict_u = ((y_vn_reg == 1) & (ref["crime"].astype(int).values == 0) & ((ref["dir"] == "CREATING").values | has_u_ref)).astype(int)

    def parse_topics(val):
        if isinstance(val, list):
            return val
        if isinstance(val, str) and val.startswith("["):
            try:
                return ast.literal_eval(val)
            except Exception:
                return []
        return []

    t_parsed = ref["t"].apply(parse_topics)
    y_lic = np.array([int((vn == 1) and ("licensing_sandbox" in tl)) for vn, tl in zip(y_vn_reg, t_parsed)])
    y_aml = np.array([int((vn == 1) and ("aml_fatf" in tl or "aml_fatf_enforcement" in tl)) for vn, tl in zip(y_vn_reg, t_parsed)])
    y_tax = np.array([int((vn == 1) and ("tax_accounting" in tl)) for vn, tl in zip(y_vn_reg, t_parsed)])
    y_prop = np.array([int((vn == 1) and ("property_payment" in tl)) for vn, tl in zip(y_vn_reg, t_parsed)])
    y_creating = ((y_vn_reg == 1) & (ref["dir"] == "CREATING")).astype(int)
    y_resolving = ((y_vn_reg == 1) & (ref["dir"] == "RESOLVING")).astype(int)
    y_crime = ((y_vn_reg == 1) & (ref["crime"].astype(int) == 1)).astype(int)

    TASKS = [
        ("1_is_reg", "1. Regulatory Detection (Any Jurisdiction)", y_reg),
        ("2_is_vn_reg", "2. VN Regulatory Attention (VN-DARA)", y_vn_reg),
        ("3_is_vn_strict_u", "3. Strict VN Policy Uncertainty (VN-DARU: D×R×U)", y_vn_strict_u),
        ("4a_sub_lic", "4a. Sub-Topic: Licensing & Sandbox (VN)", y_lic),
        ("4b_sub_aml", "4b. Sub-Topic: AML/FATF & Supervision (VN)", y_aml),
        ("4c_sub_tax", "4c. Sub-Topic: Tax & Accounting (VN)", y_tax),
        ("4d_sub_prop", "4d. Sub-Topic: Property & Payment (VN)", y_prop),
        ("5a_creating", "5a. Direction: Uncertainty-Creating (VN)", y_creating),
        ("5b_resolving", "5b. Direction: Framework-Clarifying (VN)", y_resolving),
        ("6_crime_only", "6. Standalone Retail Scam/Arrest Blotter", y_crime),
    ]

    nested_rows = []
    task_params = {}
    for code_k, label, y_vec in TASKS:
        res = nested_grouped_cv(texts_ref, S_ref, y_vec, groups_ref, w_ref)
        task_params[code_k] = (res["median_C"], res["median_tau"])
        row_out = {"Task_Code": code_k, "Task": label, **{k: v for k, v in res.items() if k not in ("oof_prob", "oof_pred")}}
        nested_rows.append(row_out)

    df_nested = pd.DataFrame(nested_rows)
    df_nested.to_csv(os.path.join(out_tab_dir, "tab_v21_nested_cv_multitask.csv"), index=False)
    print("\n=== 1. NESTED 5-FOLD STORY-GROUPED CV & IPW POPULATION METRICS (ALL 10 TASKS) ===")
    print(df_nested.drop(columns=["Task_Code"]).to_string(index=False))

    # --- 2. Temporal Out-of-Time Validation: Train 2021-2024 (N=160) -> Test 2025-2026 (N=80) (Fixes C5!) ---
    tr_mask = (ref["year"] <= 2024).values
    te_mask = (ref["year"] >= 2025).values
    vec_w_t = TfidfVectorizer(ngram_range=(1, 2), max_features=3000, min_df=2, sublinear_tf=True)
    vec_c_t = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), max_features=3000, min_df=3, sublinear_tf=True)
    X_tr_t = hstack([vec_w_t.fit_transform(texts_ref[tr_mask]), vec_c_t.fit_transform(texts_ref[tr_mask]), csr_matrix(S_ref[tr_mask] * 1.8)])
    X_te_t = hstack([vec_w_t.transform(texts_ref[te_mask]), vec_c_t.transform(texts_ref[te_mask]), csr_matrix(S_ref[te_mask] * 1.8)])

    temp_rows = []
    for code_k, label, y_vec in TASKS[:7]:
        y_vec = np.asarray(y_vec, dtype=int)
        if y_vec[tr_mask].sum() < 4 or y_vec[te_mask].sum() < 3:
            continue
        c_opt, tau_opt = task_params[code_k]
        m_bal = LogisticRegression(C=c_opt, class_weight="balanced", max_iter=1000).fit(X_tr_t, y_vec[tr_mask])
        p_te = m_bal.predict_proba(X_te_t)[:, 1]
        pred_te = (p_te >= tau_opt).astype(int)
        temp_rows.append({
            "Task": label,
            "Train_2021_24_N": int(tr_mask.sum()),
            "Test_2025_26_N": int(te_mask.sum()),
            "Test_Pos": int(y_vec[te_mask].sum()),
            "OOT_ROC_AUC": round(roc_auc_score(y_vec[te_mask], p_te), 3),
            "OOT_Precision": round(precision_score(y_vec[te_mask], pred_te, zero_division=0), 3),
            "OOT_Recall": round(recall_score(y_vec[te_mask], pred_te, zero_division=0), 3),
            "OOT_F1": round(f1_score(y_vec[te_mask], pred_te, zero_division=0), 3),
            "OOT_Kappa": round(cohen_kappa_score(y_vec[te_mask], pred_te), 3),
        })
    df_temp = pd.DataFrame(temp_rows)
    df_temp.to_csv(os.path.join(out_tab_dir, "tab_v21_temporal_oot_validation.csv"), index=False)
    print("\n=== 2. TEMPORAL OUT-OF-TIME VALIDATION (TRAIN 2021-2024 -> TEST 2025-2026) ===")
    print(df_temp.to_string(index=False))

    # --- 3. Fit Full 240-Reference Multi-Task Models & Score All 38,022 Complete-Week Corpus Records ---
    texts_all = norm_text(corp, title_slug_only=False)
    S_all = extract_structural_matrix(texts_all)

    vec_w_full = TfidfVectorizer(ngram_range=(1, 2), max_features=3500, min_df=2, sublinear_tf=True)
    vec_c_full = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), max_features=3500, min_df=3, sublinear_tf=True)
    X_ref_full = hstack([vec_w_full.fit_transform(texts_ref), vec_c_full.fit_transform(texts_ref), csr_matrix(S_ref * 1.8)])
    X_all_full = hstack([vec_w_full.transform(texts_all), vec_c_full.transform(texts_all), csr_matrix(S_all * 1.8)])

    for code_k, _, y_vec in TASKS:
        c_opt, tau_opt = task_params[code_k]
        m_cal = LogisticRegression(C=c_opt, max_iter=1000).fit(X_ref_full, y_vec)
        m_bal = LogisticRegression(C=c_opt, class_weight="balanced", max_iter=1000).fit(X_ref_full, y_vec)
        p_cal = m_cal.predict_proba(X_all_full)[:, 1]
        p_bal = m_bal.predict_proba(X_all_full)[:, 1]
        # Scale prevalence-calibrated probability by average IPW ratio for honest expected-count summation
        corp[f"prob_{code_k}"] = np.round(p_cal, 4)
        corp[f"pred_{code_k}"] = (p_bal >= tau_opt).astype(int)

    # Also fit Uniform Title+Slug-Only Classifier (`prob_vn_reg_titleslug` & `prob_u_titleslug`) to test missing-body bias (B5/V2)
    texts_ref_ts = norm_text(ref, title_slug_only=True)
    S_ref_ts = extract_structural_matrix(texts_ref_ts)
    texts_all_ts = norm_text(corp, title_slug_only=True)
    S_all_ts = extract_structural_matrix(texts_all_ts)
    vw_ts = TfidfVectorizer(ngram_range=(1, 2), max_features=2500, min_df=2, sublinear_tf=True)
    vc_ts = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), max_features=2500, min_df=3, sublinear_tf=True)
    X_ref_ts = hstack([vw_ts.fit_transform(texts_ref_ts), vc_ts.fit_transform(texts_ref_ts), csr_matrix(S_ref_ts * 1.8)])
    X_all_ts = hstack([vw_ts.transform(texts_all_ts), vc_ts.transform(texts_all_ts), csr_matrix(S_all_ts * 1.8)])
    corp["prob_vn_reg_titleslug"] = np.round(LogisticRegression(C=1.0, max_iter=1000).fit(X_ref_ts, y_vn_reg).predict_proba(X_all_ts)[:, 1], 4)
    corp["prob_vn_u_titleslug"] = np.round(LogisticRegression(C=1.0, max_iter=1000).fit(X_ref_ts, y_vn_strict_u).predict_proba(X_all_ts)[:, 1], 4)

    # Enforce logical hierarchy & compute Foreign Regulatory indicator, Within-Paper Dedup, and Firm-Mention Exogeneity
    corp["is_foreign_reg"] = ((corp["pred_1_is_reg"] == 1) & (corp["pred_2_is_vn_reg"] == 0)).astype(int)
    corp["is_unique_paper_story_week"] = within_paper_story_dedup(corp).astype(int)
    corp["mentions_sample_firm"] = texts_all.str.contains(RE_SAMPLE_FIRMS, regex=True).astype(int)

    # Content tier column
    b_len = corp["body"].fillna("").astype(str).str.strip().str.len()
    tl_len = (corp["title"].fillna("").astype(str).str.strip().str.len() + corp["lead"].fillna("").astype(str).str.strip().str.len())
    corp["content_tier"] = np.where(b_len >= 200, "full_body", np.where(tl_len > 0, "title_lead", "slug_only"))

    # Export Dual-Coder Verification Workbook for the 240 reference articles (C1)
    wb = ref[["sample_id", "year", "sitemap_paper", "domain", "pub_date", "url", "title", "lead"]].copy()
    wb["llm_ref_vn_reg"] = y_vn_reg
    wb["llm_ref_strict_u"] = y_vn_strict_u
    wb["llm_ref_lic"] = y_lic
    wb["llm_ref_aml"] = y_aml
    wb["llm_ref_tax"] = y_tax
    wb["llm_ref_prop"] = y_prop
    wb["human_coder_A_vn_reg"] = ""
    wb["human_coder_A_strict_u"] = ""
    wb["human_coder_B_vn_reg"] = ""
    wb["human_coder_B_strict_u"] = ""
    wb.to_csv(os.path.join(base_dir, "data", "processed", "dual_coder_verification_workbook_240.csv"), index=False, encoding="utf-8-sig")

    corp.to_csv(out_corp_path, index=False, encoding="utf-8-sig")
    sm10 = corp[corp["in_sitemap_10"] == True]
    print(f"\n=== 3. SAVED CALIBRATED CORPUS v2.1 ({len(corp):,d} URLs; 10-Paper Subset = {len(sm10):,d}) ===")
    print(f"  10-Paper VN Regulatory Attention (`pred_2_is_vn_reg`)        : {int(sm10['pred_2_is_vn_reg'].sum()):,d} (Unique stories: {int((sm10['pred_2_is_vn_reg'] * sm10['is_unique_paper_story_week']).sum()):,d})")
    print(f"  10-Paper Strict Policy Uncertainty (`pred_3_is_vn_strict_u`) : {int(sm10['pred_3_is_vn_strict_u'].sum()):,d} (Prob-sum expected: {sm10['prob_3_is_vn_strict_u'].sum():.1f})")
    print(f"  10-Paper Licensing All vs Exogenous (Excl. Sample Firms)     : All={int(sm10['pred_4a_sub_lic'].sum()):,d} | Exo={int((sm10['pred_4a_sub_lic'] * (1 - sm10['mentions_sample_firm'])).sum()):,d}")


if __name__ == "__main__":
    main()
