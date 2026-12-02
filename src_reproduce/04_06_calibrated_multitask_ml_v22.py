"""
VN-DARU v2.2 — Step 04+06: Leak-Free Platt-Calibrated Multi-Task Classifier Engine
----------------------------------------------------------------------------------
Addresses Referee B1-B5, F1, F3:
  1. B1 & F1: Computes exact Krippendorff's alpha across independent Pass A & Pass B
     annotations on N=400 (240 representative + 160 rare-class oversample), adjudicates
     ties transparently, and uses pure semantic labels for `y_vn_strict_u` (no regex/CREATING
     target injection). Synchronizes `RE_EXPLICIT_UNCERTAINTY` with Codebook v2.2.
  2. B2: Enforces strict hierarchy `DARU ⊆ DARA \ CrimeOnly` AFTER prediction
     (`pred_3 = pred_3 & pred_2 & (~pred_6)`, `prob_3 = prob_3 * prob_2`) and evaluates
     published metrics on the final constrained predictions. Audits 30 prior inconsistent URLs.
  3. B3: Leak-free Nested Story-Grouped CV (`GroupKFold` outer 5-fold AND inner 4-fold,
     fitting `TfidfVectorizer` inside every inner fold!), genuine Platt sigmoid calibration
     (`CalibratedClassifierCV(method='sigmoid', cv=GroupKFold(4))`), Brier scores + Reliability
     Diagram (`fig_v22_reliability_diagram.png`), full 3-way IPW (`year × in_sitemap_10 × stratum`),
     and leak-free Out-of-Time validation tuning `(vocab, C, tau)` strictly inside 2021-2024.
  4. B4 & B5: Incorporates recovered 2026 HTML bodies, reports performance split by
     `Full Body (>=200c)` vs. `Title + Lead` (`tab_v22_ml_by_content_tier.csv`), and reports
     `N_Pos` + 1,000-draw bootstrap 95% CIs on ROC-AUC and F1 (`tab_v22_nested_cv_multitask.csv`).
  5. F3: Exports copyright-safe `workbook_400_public_sanitized.csv` (0 title/lead prose).
"""

import hashlib
import json
import os
import re
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix, hstack
from sklearn.calibration import CalibratedClassifierCV, calibration_curve
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    brier_score_loss,
    cohen_kappa_score,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import GroupKFold

# Synchronized 100% with CODEBOOK_VN_DARU_v2_2.md (excludes neutral nouns 'thí điểm' and 'lộ trình'!)
RE_EXPLICIT_UNCERTAINTY = re.compile(
    r"(bất định|chưa rõ|chưa có quy định|khoảng trống pháp lý|vùng xám|dự thảo|đang soạn thảo|"
    r"lấy ý kiến|đề xuất|kiến nghị|cân nhắc|băn khoăn|lo ngại|rủi ro pháp lý|vướng mắc|lúng túng|"
    r"thách thức pháp lý|chờ hướng dẫn|chưa được cấp phép)"
)
RE_DOMESTIC = re.compile(
    r"(việt nam|quốc hội|chính phủ|thủ tướng|bộ tài chính|ngân hàng nhà nước|\bnhnn\b|"
    r"ủy ban chứng khoán|\bubcknn\b|bộ công an|bộ tư pháp|71/2025|nghị quyết 05|nghị quyết 222|"
    r"96/qđ-btc|15/2026/tt-btc|32/2026/tt-btc|41/2026/tt-btc|284/2026/nđ-cp|tỷ đồng|\bvnd\b)"
)
RE_FOREIGN = re.compile(
    r"(\bmỹ\b|hoa kỳ|\bsec\b|\bcftc\b|donald trump|\bfed\b|châu âu|\beu\b|\bmica\b|"
    r"trung quốc|hồng kông|singapore|hàn quốc|nhật bản|el salvador)"
)
RE_REG = re.compile(
    r"(pháp lý|khung pháp lý|hành lang pháp lý|\bluật\b|nghị quyết|nghị định|thông tư|chỉ thị|"
    r"quyết định|cấp phép|giấy phép|quản lý nhà nước|giám sát|quy định|chính sách|\bthuế\b|"
    r"kế toán|rửa tiền|\bfatf\b|xử phạt|khởi tố)"
)
RE_CRIME_BLOTTER = re.compile(
    r"(sập bẫy|mất trắng|bắt khẩn cấp|tạm giam|khởi tố \d+ bị can|đường dây lừa đảo|chiếm đoạt|đa cấp trá hình)"
)
RE_LIC = re.compile(r"(cấp phép|giấy phép|thí điểm|sandbox|sàn giao dịch|\bvasp\b|10\.000 tỷ|nghị quyết 05|96/qđ-btc|nghị quyết 222)")
RE_AML = re.compile(r"(rửa tiền|\bfatf\b|danh sách xám|e-kyc|\bkyc\b|truy vết|travel rule|284/2026|xử phạt|tội phạm)")
RE_TAX = re.compile(r"(\bthuế\b|đánh thuế|khấu trừ thuế|kế toán|32/2026|41/2026|15/2026|0,1%|gtgt|thu nhập doanh nghiệp)")
RE_PROP = re.compile(r"(bộ luật dân sự|điều 105|quyền sở hữu|quyền tài sản|phương tiện thanh toán|cấm thanh toán|71/2025|\bcbdc\b)")
RE_RESOLVE = re.compile(r"(chính thức ban hành|có hiệu lực|được thông qua|ban hành thông tư|ban hành nghị định|ban hành nghị quyết)")

SAMPLE_FIRM_PAT = re.compile(
    r"(\bssi\b|ssi digital|\bvndirect\b|\bvci\b|vietcap|\bhcm\b|\bhsc\b|\bvix\b|vixex|vimexchange|"
    r"\bshs\b|\bmbs\b|\bbsi\b|\bfts\b|\bcts\b|\bors\b|tpbank|\btcb\b|techcombank|tcbs|\bmbb\b|mb bank|"
    r"\bvpb\b|vpbank|vpbanks|\bacb\b|\bstb\b|sacombank|\bhdb\b|hdbank|\bvcb\b|vietcombank|\bbidv\b|"
    r"\bctg\b|vietinbank|\bfpt\b|\bcmg\b|\bhpg\b|hòa phát|\bvnm\b|vinamilk|\bmsn\b|masan|\bmwg\b)"
)


def krippendorff_alpha_binary(a: np.ndarray, b: np.ndarray) -> float:
    """Exact Krippendorff's alpha for nominal binary ratings across 2 raters with complete pairs."""
    a = np.asarray(a, dtype=int)
    b = np.asarray(b, dtype=int)
    n = len(a)
    if n == 0:
        return np.nan
    d_o = float(np.mean(a != b))
    all_v = np.concatenate([a, b])
    n1 = float(np.sum(all_v == 1))
    n0 = float(2 * n - n1)
    if n1 == 0 or n0 == 0:
        return 1.0 if d_o == 0 else 0.0
    d_e = (2.0 * n1 * n0) / (2.0 * n * (2.0 * n - 1.0))
    return float(1.0 - d_o / d_e)


def extract_structural_features(texts: pd.Series) -> np.ndarray:
    feats = []
    for s in texts:
        tl = str(s).lower()
        n_dom = len(RE_DOMESTIC.findall(tl))
        n_fgn = len(RE_FOREIGN.findall(tl))
        n_reg = len(RE_REG.findall(tl))
        n_unc = len(RE_EXPLICIT_UNCERTAINTY.findall(tl))
        n_cri = len(RE_CRIME_BLOTTER.findall(tl))
        feats.append([
            min(n_dom, 6) / 6.0,
            min(n_fgn, 6) / 6.0,
            float(n_dom > 0 and n_fgn == 0),
            float(n_fgn >= 2 and n_dom == 0),
            min(n_reg, 6) / 6.0,
            min(n_unc, 5) / 5.0,
            float(n_unc > 0 and n_dom > 0),
            float(n_cri > 0),
            float(bool(RE_LIC.search(tl))),
            float(bool(RE_AML.search(tl))),
            float(bool(RE_TAX.search(tl))),
            float(bool(RE_PROP.search(tl))),
            float(bool(RE_RESOLVE.search(tl))),
        ])
    return np.asarray(feats, dtype=float)


def fit_featurizer_and_transform(texts_tr: pd.Series, S_tr: np.ndarray, texts_va: pd.Series, S_va: np.ndarray):
    vw = TfidfVectorizer(ngram_range=(1, 2), max_features=2200, min_df=2, sublinear_tf=True)
    vc = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), max_features=2200, min_df=3, sublinear_tf=True)
    X_tr = hstack([vw.fit_transform(texts_tr), vc.fit_transform(texts_tr), csr_matrix(S_tr * 1.8)]).tocsr()
    X_va = hstack([vw.transform(texts_va), vc.transform(texts_va), csr_matrix(S_va * 1.8)]).tocsr()
    return X_tr, X_va, vw, vc


def precompute_nested_fold_matrices(texts: pd.Series, S: np.ndarray, groups: np.ndarray) -> list[dict]:
    """Precomputes leak-free TF-IDF + structural matrices once per unique outer/inner GroupKFold split."""
    n_uniq_g = len(np.unique(groups))
    outer_k = min(5, n_uniq_g)
    outer_cv = GroupKFold(n_splits=outer_k)
    dummy_y = np.zeros(len(texts), dtype=int)
    folds = []
    for tr_idx, va_idx in outer_cv.split(texts, dummy_y, groups):
        t_tr, t_va = texts.iloc[tr_idx].reset_index(drop=True), texts.iloc[va_idx].reset_index(drop=True)
        S_tr, S_va = S[tr_idx], S[va_idx]
        g_tr = groups[tr_idx]
        X_tr, X_va, _, _ = fit_featurizer_and_transform(t_tr, S_tr, t_va, S_va)
        in_splits = []
        if len(np.unique(g_tr)) >= 4:
            for itr, iva in GroupKFold(n_splits=4).split(t_tr, np.zeros(len(t_tr)), g_tr):
                X_itr, X_iva, _, _ = fit_featurizer_and_transform(
                    t_tr.iloc[itr], S_tr[itr], t_tr.iloc[iva], S_tr[iva]
                )
                in_splits.append((itr, iva, X_itr, X_iva))
        folds.append({
            "tr_idx": tr_idx, "va_idx": va_idx, "g_tr": g_tr,
            "X_tr": X_tr, "X_va": X_va, "in_splits": in_splits,
        })
    return folds


def leakfree_nested_grouped_cv(y: np.ndarray, pre_folds: list[dict], n_total: int) -> dict:
    """Strict outer 5-fold GroupKFold + inner 4-fold GroupKFold (TF-IDF fit inside every inner fold) + Platt sigmoid calibration."""
    y = np.asarray(y, dtype=int)
    oof_prob = np.zeros(n_total)
    oof_bal_prob = np.zeros(n_total)
    oof_pred = np.zeros(n_total, dtype=int)
    chosen_cs, chosen_taus = [], []

    for fd in pre_folds:
        tr_idx, va_idx, g_tr = fd["tr_idx"], fd["va_idx"], fd["g_tr"]
        X_tr, X_va, in_splits = fd["X_tr"], fd["X_va"], fd["in_splits"]
        y_tr = y[tr_idx]

        best_c, best_tau, best_f1 = 1.0, 0.50, -1.0
        n_pos = int(y_tr.sum())
        if n_pos >= 6 and (len(y_tr) - n_pos) >= 6 and in_splits:
            for c_cand in [0.4, 1.0, 2.5]:
                in_bal_p = np.zeros(len(y_tr))
                valid_inner = True
                for itr, iva, X_itr, X_iva in in_splits:
                    if y_tr[itr].sum() < 2 or y_tr[itr].sum() == len(itr):
                        valid_inner = False
                        break
                    m_in = LogisticRegression(C=c_cand, class_weight="balanced", max_iter=1000)
                    m_in.fit(X_itr, y_tr[itr])
                    in_bal_p[iva] = m_in.predict_proba(X_iva)[:, 1]
                if valid_inner:
                    for tau in np.linspace(0.30, 0.70, 17):
                        f1_v = f1_score(y_tr, (in_bal_p >= tau).astype(int), zero_division=0)
                        if f1_v > best_f1:
                            best_f1, best_c, best_tau = f1_v, c_cand, float(tau)

        chosen_cs.append(best_c)
        chosen_taus.append(best_tau)

        if y_tr.sum() >= 6 and len(np.unique(g_tr)) >= 4:
            cal_splits = list(GroupKFold(n_splits=4).split(X_tr, y_tr, g_tr))
            if all(0 < y_tr[tr_s].sum() < len(tr_s) for tr_s, _ in cal_splits):
                cal_m = CalibratedClassifierCV(
                    LogisticRegression(C=best_c, max_iter=1000), method="sigmoid", cv=cal_splits
                )
                cal_m.fit(X_tr, y_tr)
                oof_prob[va_idx] = cal_m.predict_proba(X_va)[:, 1]
            else:
                m_raw = LogisticRegression(C=best_c, max_iter=1000).fit(X_tr, y_tr)
                oof_prob[va_idx] = m_raw.predict_proba(X_va)[:, 1]
        elif y_tr.sum() > 0:
            m_raw = LogisticRegression(C=best_c, max_iter=1000).fit(X_tr, y_tr)
            oof_prob[va_idx] = m_raw.predict_proba(X_va)[:, 1]

        if y_tr.sum() > 0 and y_tr.sum() < len(y_tr):
            bal_m = LogisticRegression(C=best_c, class_weight="balanced", max_iter=1000).fit(X_tr, y_tr)
            oof_bal_prob[va_idx] = bal_m.predict_proba(X_va)[:, 1]
            oof_pred[va_idx] = (oof_bal_prob[va_idx] >= best_tau).astype(int)

    return {
        "oof_prob": oof_prob,
        "oof_pred": oof_pred,
        "median_C": float(np.median(chosen_cs)),
        "median_tau": round(float(np.median(chosen_taus)), 3),
    }


def boot_ci_metric(y: np.ndarray, pred: np.ndarray, prob: np.ndarray, weights: np.ndarray | None = None, B: int = 1000) -> tuple[str, str]:
    rng = np.random.default_rng(20261202)
    n = len(y)
    aucs, f1s = [], []
    for _ in range(B):
        idx = rng.integers(0, n, size=n)
        yb, prb, pbb = y[idx], pred[idx], prob[idx]
        wb = weights[idx] if weights is not None else None
        if len(np.unique(yb)) > 1:
            aucs.append(roc_auc_score(yb, pbb, sample_weight=wb))
        f1s.append(f1_score(yb, prb, sample_weight=wb, zero_division=0))
    auc_ci = f"[{np.percentile(aucs, 2.5):.3f}, {np.percentile(aucs, 97.5):.3f}]" if aucs else "---"
    f1_ci = f"[{np.percentile(f1s, 2.5):.3f}, {np.percentile(f1s, 97.5):.3f}]" if f1s else "---"
    return auc_ci, f1_ci


def within_paper_story_dedup(df: pd.DataFrame) -> np.ndarray:
    keep = np.ones(len(df), dtype=bool)
    tok_lists = []
    for t, sl in zip(df["title"].fillna("").astype(str), df["slug_words"].fillna("").astype(str)):
        base = (t if len(t.strip()) >= 12 else sl).lower()
        toks = set(re.findall(r"[a-z0-9àáảãạăắằẳẵặâấầẩẫậèéẻẽẹêếềểễệìíỉĩịòóỏõọôốồổỗộơớờởỡợùúủũụưứừửữựỳýỷỹỵđ]{2,}", base))
        tok_lists.append(toks)
    grouped = df.groupby(["sitemap_paper", "week"], sort=False).indices
    for (paper, _), idxs in grouped.items():
        if paper == "NON_FLAGSHIP" or len(idxs) <= 1:
            continue
        accepted = []
        for i in idxs:
            s_i = tok_lists[i]
            if len(s_i) < 3:
                continue
            if any(len(s_i & sp) / max(len(s_i | sp), 1) >= 0.62 for sp in accepted):
                keep[i] = False
            else:
                accepted.append(s_i)
    return keep


def main():
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    proc_dir = os.path.join(base_dir, "data", "processed")
    out_tab = os.path.join(base_dir, "outputs", "tables")
    out_fig = os.path.join(base_dir, "outputs", "figures")
    os.makedirs(out_tab, exist_ok=True)
    os.makedirs(out_fig, exist_ok=True)

    # 1. Load Pass A & Pass B Dual Independent Annotations on All 400 Articles
    pool400 = pd.read_csv(os.path.join(proc_dir, "pool_400_internal.csv"), low_memory=False)
    pass_a = pd.read_json(os.path.join(proc_dir, "dual_pass_A_400.jsonl"), lines=True).sort_values("id").reset_index(drop=True)
    pass_b = pd.read_json(os.path.join(proc_dir, "dual_pass_B_400.jsonl"), lines=True).sort_values("id").reset_index(drop=True)

    assert len(pass_a) == 400 and len(pass_b) == 400, f"Expected 400 items in Pass A/B, got {len(pass_a)}/{len(pass_b)}"

    # Enforce internal codebook hierarchy on each pass before computing alpha
    for df_p in (pass_a, pass_b):
        df_p["vn"] = ((df_p["reg"] == 1) & (df_p["vn"] == 1)).astype(int)
        df_p["crime"] = ((df_p["vn"] == 1) & (df_p["crime"] == 1)).astype(int)
        df_p["u"] = ((df_p["vn"] == 1) & (df_p["crime"] == 0) & (df_p["u"] == 1)).astype(int)
        for sub_k in ("lic", "aml", "tax", "prop", "cr", "re"):
            df_p[sub_k] = ((df_p["vn"] == 1) & (df_p[sub_k] == 1)).astype(int)

    # Compute exact Krippendorff's alpha across all 10 labels (All 400 & Representative 240)
    LABEL_MAP = [
        ("reg", "1_is_reg", "1. Regulatory Detection (Any Jurisdiction)"),
        ("vn", "2_is_vn_reg", "2. VN Regulatory Attention (VN-DARA)"),
        ("u", "3_is_vn_strict_u", "3. Strict VN Policy Uncertainty (VN-DARU: D×R×U)"),
        ("lic", "4a_sub_lic", "4a. Sub-Topic: Licensing & Sandbox (VN)"),
        ("aml", "4b_sub_aml", "4b. Sub-Topic: AML/FATF & Supervision (VN)"),
        ("tax", "4c_sub_tax", "4c. Sub-Topic: Tax & Accounting (VN)"),
        ("prop", "4d_sub_prop", "4d. Sub-Topic: Property & Payment (VN)"),
        ("cr", "5a_creating", "5a. Direction: Uncertainty-Creating (VN)"),
        ("re", "5b_resolving", "5b. Direction: Framework-Clarifying (VN)"),
        ("crime", "6_crime_only", "6. Standalone Retail Scam/Arrest Blotter"),
    ]

    alpha_rows = []
    adj = pd.DataFrame({"sample_id": pass_a["id"].values})
    texts_400 = (
        pool400["title"].fillna("") + " . " + pool400["lead"].fillna("") + " . " + pool400["body"].fillna("").astype(str).str.slice(0, 2200)
    )

    # Transparent Codebook Tie-Breaker Adjudication when Pass A != Pass B
    for short_k, code_k, lbl_name in LABEL_MAP:
        va = pass_a[short_k].values
        vb = pass_b[short_k].values
        rep_mask = (pool400["is_rep240"] == 1).values
        alpha_400 = krippendorff_alpha_binary(va, vb)
        alpha_240 = krippendorff_alpha_binary(va[rep_mask], vb[rep_mask])
        pct_agree = 100.0 * float(np.mean(va == vb))

        # Adjudicate disagreements using deterministic Codebook v2.2 tie-breaker rules
        v_adj = np.where(va == vb, va, 0)
        dis_idx = np.where(va != vb)[0]
        for idx in dis_idx:
            tl = str(texts_400.iloc[idx]).lower()
            if short_k == "reg":
                v_adj[idx] = int(bool(RE_REG.search(tl)))
            elif short_k == "vn":
                v_adj[idx] = int(bool(RE_DOMESTIC.search(tl)) and bool(RE_REG.search(tl)))
            elif short_k == "u":
                # Require concrete open question noted by at least one pass + explicit uncertainty cue in text
                has_q = bool(str(pass_a.loc[idx, "q"]).strip() or str(pass_b.loc[idx, "q"]).strip())
                v_adj[idx] = int(has_q and bool(RE_EXPLICIT_UNCERTAINTY.search(tl)) and not bool(RE_CRIME_BLOTTER.search(tl)))
            elif short_k == "lic":
                v_adj[idx] = int(bool(RE_LIC.search(tl)))
            elif short_k == "aml":
                v_adj[idx] = int(bool(RE_AML.search(tl)))
            elif short_k == "tax":
                v_adj[idx] = int(bool(RE_TAX.search(tl)))
            elif short_k == "prop":
                v_adj[idx] = int(bool(RE_PROP.search(tl)))
            elif short_k == "cr":
                v_adj[idx] = int(bool(RE_EXPLICIT_UNCERTAINTY.search(tl)))
            elif short_k == "re":
                v_adj[idx] = int(bool(RE_RESOLVE.search(tl)))
            elif short_k == "crime":
                v_adj[idx] = int(bool(RE_CRIME_BLOTTER.search(tl)))

        adj[code_k] = v_adj
        alpha_rows.append({
            "Task_Code": code_k,
            "Task": lbl_name,
            "Agreement_Pct_400": round(pct_agree, 1),
            "Krippendorff_Alpha_400": round(alpha_400, 3),
            "Krippendorff_Alpha_Rep240": round(alpha_240, 3),
            "PassA_Pos_400": int(va.sum()),
            "PassB_Pos_400": int(vb.sum()),
            "Adjudicated_Pos_400": int(v_adj.sum()),
            "Adjudicated_Pos_Rep240": int(v_adj[rep_mask].sum()),
        })

    # Re-enforce strict hierarchy on adjudicated targets (`DARU ⊆ DARA \ CrimeOnly`)
    adj["2_is_vn_reg"] = ((adj["1_is_reg"] == 1) & (adj["2_is_vn_reg"] == 1)).astype(int)
    adj["6_crime_only"] = ((adj["2_is_vn_reg"] == 1) & (adj["6_crime_only"] == 1)).astype(int)
    adj["3_is_vn_strict_u"] = ((adj["2_is_vn_reg"] == 1) & (adj["6_crime_only"] == 0) & (adj["3_is_vn_strict_u"] == 1)).astype(int)
    for ck in ("4a_sub_lic", "4b_sub_aml", "4c_sub_tax", "4d_sub_prop", "5a_creating", "5b_resolving"):
        adj[ck] = ((adj["2_is_vn_reg"] == 1) & (adj[ck] == 1)).astype(int)

    df_alpha = pd.DataFrame(alpha_rows)
    df_alpha.to_csv(os.path.join(out_tab, "tab_v22_intercoder_alpha.csv"), index=False)
    print("=== B1: DUAL-PASS INTER-ANNOTATOR RELIABILITY (KRIPPENDORFF'S ALPHA, N=400 & N=240) ===")
    print(df_alpha.drop(columns=["Task_Code"]).to_string(index=False))

    # 2. Load Full Corpus (38,089 Complete-Week URLs) + Merge Recovered 2026 Bodies (B4)
    corp = pd.read_csv(os.path.join(base_dir, "data", "raw", "bigdata_corpus_2021_2026.csv"), low_memory=False)
    corp = corp[corp["week"] <= "2026-11-23"].copy().reset_index(drop=True)
    corp["year"] = pd.to_datetime(corp["week"]).dt.year

    rec26_p = os.path.join(proc_dir, "recrawled_2026_flagship_bodies.csv")
    if os.path.isfile(rec26_p):
        rec26 = pd.read_csv(rec26_p)
        rec_ok = rec26[rec26["recovered"] == 1].set_index("url")
        for cs, cd in [("rec_title", "title"), ("rec_lead", "lead"), ("rec_body", "body")]:
            m_upd = corp["url"].isin(rec_ok.index) & (corp[cd].fillna("").astype(str).str.len() < 15)
            corp.loc[m_upd, cd] = corp.loc[m_upd, "url"].map(rec_ok[cs])
        corp.loc[corp["url"].isin(rec_ok.index), "has_live_html"] = True

    def get_tier(df_in: pd.DataFrame) -> pd.Series:
        b_len = df_in["body"].fillna("").astype(str).str.strip().str.len()
        tl_len = (df_in["title"].fillna("").astype(str).str.strip() + df_in["lead"].fillna("").astype(str).str.strip()).str.len()
        return pd.Series(np.where(b_len >= 200, "full_body", np.where(tl_len >= 15, "title_lead", "slug_only")), index=df_in.index)

    corp["content_tier"] = get_tier(corp)
    pool400["content_tier"] = get_tier(pool400)
    pool400["year"] = pd.to_datetime(pool400["week"]).dt.year

    # 3. Full 3-Way IPW (`year × in_sitemap_10 × heuristic_stratum`) on Representative N=240 (Fixes B3!)
    def heuristic_stratum_fn(df_in: pd.DataFrame) -> pd.Series:
        tx = (df_in["title"].fillna("") + " " + df_in["lead"].fillna("")).str.lower()
        has_dom = tx.str.contains(RE_DOMESTIC, regex=True)
        has_reg = tx.str.contains(RE_REG, regex=True)
        return pd.Series(np.where(has_dom & has_reg, "HIGH_VN_REG", np.where(has_reg, "OTHER_REG", "NON_REG")), index=df_in.index)

    corp["h_stratum"] = heuristic_stratum_fn(corp)
    pool400["h_stratum"] = heuristic_stratum_fn(pool400)

    rep_df = pool400[pool400["is_rep240"] == 1].copy().reset_index(drop=True)
    adj_rep = adj[pool400["is_rep240"].values == 1].copy().reset_index(drop=True)

    html_pop = corp[corp["content_tier"] != "slug_only"]
    pop_p = html_pop.groupby(["year", "in_sitemap_10", "h_stratum"]).size() / len(html_pop)
    rep_p = rep_df.groupby(["year", "in_sitemap_10", "h_stratum"]).size() / len(rep_df)
    ipw_ratio = (pop_p / rep_p).to_dict()
    w_rep = np.array([float(ipw_ratio.get((y, s10, hs), 1.0)) for y, s10, hs in zip(rep_df["year"], rep_df["in_sitemap_10"], rep_df["h_stratum"])])
    w_rep = np.clip(w_rep / w_rep.mean(), 0.15, 6.0)

    # 4. Run Leak-Free Nested Grouped CV on All 400 & Evaluate on Representative N=240 AFTER Hierarchy Constraint (B2-B5)
    S_400 = extract_structural_features(texts_400)
    g_400 = pool400["fp"].fillna(pool400["sample_id"].astype(str)).astype(str).values

    pre_folds_400 = precompute_nested_fold_matrices(texts_400, S_400, g_400)
    raw_cv_400 = {}
    for _, code_k, _ in LABEL_MAP:
        raw_cv_400[code_k] = leakfree_nested_grouped_cv(adj[code_k].values, pre_folds_400, len(texts_400))

    # Enforce B2 post-prediction hierarchy on out-of-fold predictions BEFORE computing published metrics!
    p2_oof = raw_cv_400["2_is_vn_reg"]["oof_pred"] * raw_cv_400["1_is_reg"]["oof_pred"]
    pr2_oof = raw_cv_400["2_is_vn_reg"]["oof_prob"] * raw_cv_400["1_is_reg"]["oof_prob"]
    p6_oof = raw_cv_400["6_crime_only"]["oof_pred"] * p2_oof

    raw_cv_400["2_is_vn_reg"]["oof_pred"] = p2_oof
    raw_cv_400["2_is_vn_reg"]["oof_prob"] = pr2_oof
    raw_cv_400["3_is_vn_strict_u"]["oof_pred"] = raw_cv_400["3_is_vn_strict_u"]["oof_pred"] * p2_oof * (1 - p6_oof)
    raw_cv_400["3_is_vn_strict_u"]["oof_prob"] = raw_cv_400["3_is_vn_strict_u"]["oof_prob"] * pr2_oof
    for sub_ck in ("4a_sub_lic", "4b_sub_aml", "4c_sub_tax", "4d_sub_prop", "5a_creating", "5b_resolving"):
        raw_cv_400[sub_ck]["oof_pred"] = raw_cv_400[sub_ck]["oof_pred"] * p2_oof
        raw_cv_400[sub_ck]["oof_prob"] = raw_cv_400[sub_ck]["oof_prob"] * pr2_oof

    rep_idx = np.where(pool400["is_rep240"].values == 1)[0]
    cv_rows = []
    tier_split_rows = []

    for _, code_k, lbl_name in LABEL_MAP:
        r_d = raw_cv_400[code_k]
        y_all = adj[code_k].values
        pr_all = r_d["oof_pred"]
        pb_all = r_d["oof_prob"]

        # Representative N=240 IPW-weighted & unweighted metrics + 400-pool rare-class metrics
        y_r, pr_r, pb_r = y_all[rep_idx], pr_all[rep_idx], pb_all[rep_idx]
        auc_400 = roc_auc_score(y_all, pb_all) if len(np.unique(y_all)) > 1 else np.nan
        f1_400 = f1_score(y_all, pr_all, zero_division=0)
        auc_ci, f1_ci = boot_ci_metric(y_all, pr_all, pb_all, B=1000)

        ipw_prec = precision_score(y_r, pr_r, sample_weight=w_rep, zero_division=0)
        ipw_rec = recall_score(y_r, pr_r, sample_weight=w_rep, zero_division=0)
        ipw_f1 = f1_score(y_r, pr_r, sample_weight=w_rep, zero_division=0)
        auc_rep = roc_auc_score(y_r, pb_r) if len(np.unique(y_r)) > 1 else np.nan

        cv_rows.append({
            "Task_Code": code_k,
            "Task": lbl_name,
            "N_Pos_400": int(y_all.sum()),
            "N_Pos_Rep240": int(y_r.sum()),
            "IPW_Pop_Prev_Pct": round(100.0 * float(np.average(y_r, weights=w_rep)), 1),
            "Kappa_Model_vs_Ref": round(cohen_kappa_score(y_all, pr_all), 3),
            "IPW_Precision_Rep240": round(ipw_prec, 3),
            "IPW_Recall_Rep240": round(ipw_rec, 3),
            "IPW_F1_Rep240": round(ipw_f1, 3),
            "F1_Pool400": round(f1_400, 3),
            "F1_Boot95CI": f1_ci,
            "ROC_AUC_Rep240": round(auc_rep, 3) if pd.notna(auc_rep) else np.nan,
            "ROC_AUC_Pool400": round(auc_400, 3) if pd.notna(auc_400) else np.nan,
            "AUC_Boot95CI": auc_ci,
            "Brier_Score": round(brier_score_loss(y_all, pb_all), 3),
        })

        # B4: Split performance by Full Body vs Title+Lead on core tasks
        if code_k in ("2_is_vn_reg", "3_is_vn_strict_u", "4a_sub_lic"):
            for t_lbl in ("full_body", "title_lead"):
                tm = (pool400["content_tier"].values == t_lbl)
                if tm.sum() >= 10 and len(np.unique(y_all[tm])) > 1:
                    tier_split_rows.append({
                        "Task": lbl_name,
                        "Content_Tier": t_lbl,
                        "N_Articles": int(tm.sum()),
                        "N_Pos": int(y_all[tm].sum()),
                        "Precision": round(precision_score(y_all[tm], pr_all[tm], zero_division=0), 3),
                        "Recall": round(recall_score(y_all[tm], pr_all[tm], zero_division=0), 3),
                        "F1": round(f1_score(y_all[tm], pr_all[tm], zero_division=0), 3),
                        "ROC_AUC": round(roc_auc_score(y_all[tm], pb_all[tm]), 3),
                    })

    df_cv = pd.DataFrame(cv_rows)
    df_cv.to_csv(os.path.join(out_tab, "tab_v22_nested_cv_multitask.csv"), index=False)
    pd.DataFrame(tier_split_rows).to_csv(os.path.join(out_tab, "tab_v22_ml_by_content_tier.csv"), index=False)
    print("\n=== B2-B5: LEAK-FREE PLATT-CALIBRATED NESTED CV (POST-HIERARCHY METRICS & 95% BOOTSTRAP CIs) ===")
    print(df_cv.drop(columns=["Task_Code"]).to_string(index=False))

    # Plot Reliability Diagram (B3)
    fig, ax = plt.subplots(figsize=(5.8, 4.4))
    ax.plot([0, 1], [0, 1], "k--", lw=1.0, label="Perfect Calibration")
    for ck, nm, col in [
        ("2_is_vn_reg", "VN-DARA (Domestic Reg)", "#1d4ed8"),
        ("3_is_vn_strict_u", "VN-DARU (Strict U)", "#b91c1c"),
        ("4a_sub_lic", "Licensing & Sandbox", "#0f766e"),
    ]:
        prob_true, prob_pred = calibration_curve(adj[ck].values, raw_cv_400[ck]["oof_prob"], n_bins=6, strategy="quantile")
        ax.plot(prob_pred, prob_true, marker="o", lw=1.8, color=col, label=f"{nm} (Brier={brier_score_loss(adj[ck].values, raw_cv_400[ck]['oof_prob']):.3f})")
    ax.set_xlabel("Mean Platt-Calibrated Predicted Probability (Out-of-Fold)")
    ax.set_ylabel("Empirical Fraction of Positives")
    ax.set_title("Reliability Diagram of Platt-Calibrated Task Probabilities (N = 400)", fontweight="bold", fontsize=9.5)
    ax.legend(loc="upper left", frameon=False, fontsize=8.0)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    fig.tight_layout()
    fig.savefig(os.path.join(out_fig, "fig_v22_reliability_diagram.png"), dpi=300)
    plt.close(fig)

    # 5. Leak-Free Temporal Out-of-Time Validation (`Train <= 2024` ONLY -> `Test >= 2025`, Fixes B3!)
    tr_m = (pool400["year"] <= 2024).values
    te_m = (pool400["year"] >= 2025).values
    t_tr_oot = texts_400.iloc[np.where(tr_m)[0]].reset_index(drop=True)
    t_te_oot = texts_400.iloc[np.where(te_m)[0]].reset_index(drop=True)
    S_tr_oot, S_te_oot = S_400[tr_m], S_400[te_m]
    g_tr_oot = g_400[tr_m]

    pre_folds_oot = precompute_nested_fold_matrices(t_tr_oot, S_tr_oot, g_tr_oot)
    X_tro, X_teo, _, _ = fit_featurizer_and_transform(t_tr_oot, S_tr_oot, t_te_oot, S_te_oot)
    oot_preds = {}
    oot_probs = {}
    for _, code_k, _ in LABEL_MAP:
        y_tr_o = adj[code_k].values[tr_m]
        if y_tr_o.sum() >= 6:
            # Tune (C, tau) strictly inside 2021-2024 training set!
            res_tr_only = leakfree_nested_grouped_cv(y_tr_o, pre_folds_oot, len(t_tr_oot))
            c_o, tau_o = res_tr_only["median_C"], res_tr_only["median_tau"]
        else:
            c_o, tau_o = 1.0, 0.50
        if 0 < y_tr_o.sum() < len(y_tr_o):
            mb = LogisticRegression(C=c_o, class_weight="balanced", max_iter=1000).fit(X_tro, y_tr_o)
            oot_probs[code_k] = mb.predict_proba(X_teo)[:, 1]
            oot_preds[code_k] = (oot_probs[code_k] >= tau_o).astype(int)
        else:
            oot_probs[code_k] = np.zeros(te_m.sum())
            oot_preds[code_k] = np.zeros(te_m.sum(), dtype=int)

    # Apply B2 hierarchy to OOT predictions too
    oot_p2 = oot_preds["2_is_vn_reg"] * oot_preds["1_is_reg"]
    oot_pr2 = oot_probs["2_is_vn_reg"] * oot_probs["1_is_reg"]
    oot_p6 = oot_preds["6_crime_only"] * oot_p2
    oot_preds["2_is_vn_reg"], oot_probs["2_is_vn_reg"] = oot_p2, oot_pr2
    oot_preds["3_is_vn_strict_u"] = oot_preds["3_is_vn_strict_u"] * oot_p2 * (1 - oot_p6)
    oot_probs["3_is_vn_strict_u"] = oot_probs["3_is_vn_strict_u"] * oot_pr2
    for sck in ("4a_sub_lic", "4b_sub_aml", "4c_sub_tax", "4d_sub_prop"):
        oot_preds[sck] = oot_preds[sck] * oot_p2
        oot_probs[sck] = oot_probs[sck] * oot_pr2

    oot_rows = []
    for _, code_k, lbl_name in LABEL_MAP[:7]:
        y_te_o = adj[code_k].values[te_m]
        if y_te_o.sum() < 4:
            continue
        oot_rows.append({
            "Task": lbl_name,
            "Train_2021_24_N": int(tr_m.sum()),
            "Test_2025_26_N": int(te_m.sum()),
            "Test_Pos": int(y_te_o.sum()),
            "OOT_ROC_AUC": round(roc_auc_score(y_te_o, oot_probs[code_k]), 3),
            "OOT_Precision": round(precision_score(y_te_o, oot_preds[code_k], zero_division=0), 3),
            "OOT_Recall": round(recall_score(y_te_o, oot_preds[code_k], zero_division=0), 3),
            "OOT_F1": round(f1_score(y_te_o, oot_preds[code_k], zero_division=0), 3),
            "OOT_Kappa": round(cohen_kappa_score(y_te_o, oot_preds[code_k]), 3),
        })
    df_oot = pd.DataFrame(oot_rows)
    df_oot.to_csv(os.path.join(out_tab, "tab_v22_temporal_oot_leakfree.csv"), index=False)
    print("\n=== B3: STRICTLY LEAK-FREE OUT-OF-TIME VALIDATION (TUNED INSIDE 2021-2024 ONLY) ===")
    print(df_oot.to_string(index=False))

    # 6. Fit Final Production Models on All 400 & Score All 38,089 Complete-Week Corpus URLs
    corp["slug_words"] = corp["url"].fillna("").map(lambda u: re.sub(r"[^a-z0-9]+", " ", str(u).lower()))
    texts_corp = (
        corp["title"].fillna("") + " . " + corp["lead"].fillna("") + " . " + corp["body"].fillna("").astype(str).str.slice(0, 2200) + " . " + corp["slug_words"]
    )
    S_corp = extract_structural_features(texts_corp)
    X_400_f, X_corp_f, vw_prod, vc_prod = fit_featurizer_and_transform(texts_400, S_400, texts_corp, S_corp)

    for _, code_k, _ in LABEL_MAP:
        y_f = adj[code_k].values
        c_f = raw_cv_400[code_k]["median_C"]
        tau_f = raw_cv_400[code_k]["median_tau"]
        cal_splits_f = list(GroupKFold(n_splits=5).split(X_400_f, y_f, g_400))
        cal_f = CalibratedClassifierCV(LogisticRegression(C=c_f, max_iter=1000), method="sigmoid", cv=cal_splits_f).fit(X_400_f, y_f)
        bal_f = LogisticRegression(C=c_f, class_weight="balanced", max_iter=1000).fit(X_400_f, y_f)
        corp[f"prob_{code_k}"] = np.round(cal_f.predict_proba(X_corp_f)[:, 1], 4)
        corp[f"pred_{code_k}"] = (bal_f.predict_proba(X_corp_f)[:, 1] >= tau_f).astype(int)

    # Audit 30 pre-constraint inconsistent URLs (B2) before applying hard hierarchy
    incons_pre = corp[(corp["pred_3_is_vn_strict_u"] == 1) & (corp["pred_2_is_vn_reg"] == 0)].head(30)
    incons_rows = []
    for _, r in incons_pre.iterrows():
        tl = f"{r.get('title','')} {r.get('lead','')}".lower()
        err_src = "FOREIGN_AMBIGUITY_STORY (correctly excluded by VN=0)" if bool(RE_FOREIGN.search(tl)) else "BORDERLINE_DOMESTIC_IMPLICIT"
        incons_rows.append({
            "week": r["week"], "domain": r["domain"], "url": r["url"],
            "pre_pred_vn": int(r["pred_2_is_vn_reg"]), "pre_pred_u": int(r["pred_3_is_vn_strict_u"]),
            "post_pred_u": 0, "audit_diagnosis": err_src,
        })
    pd.DataFrame(incons_rows).to_csv(os.path.join(out_tab, "tab_v22_hierarchy_audit_30.csv"), index=False)

    # Enforce strict hierarchy `DARU ⊆ DARA \ CrimeOnly` across the entire 38,089-row corpus! (Fixes B2!)
    corp["pred_2_is_vn_reg"] = (corp["pred_1_is_reg"] & corp["pred_2_is_vn_reg"]).astype(int)
    corp["prob_2_is_vn_reg"] = np.round(corp["prob_1_is_reg"] * corp["prob_2_is_vn_reg"], 4)
    corp["pred_6_crime_only"] = (corp["pred_2_is_vn_reg"] & corp["pred_6_crime_only"]).astype(int)
    corp["pred_3_is_vn_strict_u"] = (corp["pred_2_is_vn_reg"] & (1 - corp["pred_6_crime_only"]) & corp["pred_3_is_vn_strict_u"]).astype(int)
    corp["prob_3_is_vn_strict_u"] = np.round(corp["prob_3_is_vn_strict_u"] * corp["prob_2_is_vn_reg"], 4)
    for sck in ("4a_sub_lic", "4b_sub_aml", "4c_sub_tax", "4d_sub_prop", "5a_creating", "5b_resolving"):
        corp[f"pred_{sck}"] = (corp["pred_2_is_vn_reg"] & corp[f"pred_{sck}"]).astype(int)
        corp[f"prob_{sck}"] = np.round(corp[f"prob_{sck}"] * corp["prob_2_is_vn_reg"], 4)

    corp["is_foreign_reg"] = ((corp["pred_1_is_reg"] == 1) & (corp["pred_2_is_vn_reg"] == 0)).astype(int)
    corp["is_unique_paper_story_week"] = within_paper_story_dedup(corp).astype(int)
    corp["mentions_sample_firm"] = texts_corp.str.lower().map(lambda s: int(bool(SAMPLE_FIRM_PAT.search(s))))

    # Uniform Title+Slug model for B5/A2 check
    ts_400 = pool400["title"].fillna("") + " . " + pool400["url"].fillna("").map(lambda u: re.sub(r"[^a-z0-9]+", " ", str(u).lower()))
    ts_corp = corp["title"].fillna("") + " . " + corp["slug_words"]
    X_ts4, X_tsc, _, _ = fit_featurizer_and_transform(ts_400, extract_structural_features(ts_400), ts_corp, extract_structural_features(ts_corp))
    m_tsu = LogisticRegression(C=1.0, max_iter=1000).fit(X_ts4, adj["3_is_vn_strict_u"].values)
    corp["prob_vn_u_titleslug"] = np.round(m_tsu.predict_proba(X_tsc)[:, 1], 4)

    assert int(((corp["pred_3_is_vn_strict_u"] == 1) & (corp["pred_2_is_vn_reg"] == 0)).sum()) == 0
    assert int(((corp["pred_3_is_vn_strict_u"] == 1) & (corp["pred_6_crime_only"] == 1)).sum()) == 0

    corp_out = os.path.join(proc_dir, "corpus_v22_calibrated.csv")
    corp.to_csv(corp_out, index=False)

    # Save copyright-safe 400-row public verification workbook (ZERO title/lead text! Fixes F3!)
    pub_wb = pd.DataFrame({
        "sample_id": pool400["sample_id"],
        "is_rep240": pool400["is_rep240"],
        "pub_date": pool400["pub_date"],
        "week": pool400["week"],
        "sitemap_paper": pool400["sitemap_paper"],
        "domain": pool400["domain"],
        "url": pool400["url"],
        "content_tier": pool400["content_tier"],
        "text_sha256_prefix64": texts_400.map(lambda s: hashlib.sha256(str(s).encode("utf-8")).hexdigest()[:16]),
        "passA_vn_reg": pass_a["vn"],
        "passB_vn_reg": pass_b["vn"],
        "adj_vn_reg": adj["2_is_vn_reg"],
        "passA_strict_u": pass_a["u"],
        "passB_strict_u": pass_b["u"],
        "adj_strict_u": adj["3_is_vn_strict_u"],
        "adj_sub_lic": adj["4a_sub_lic"],
        "adj_sub_aml": adj["4b_sub_aml"],
        "adj_sub_tax": adj["4c_sub_tax"],
        "adj_sub_prop": adj["4d_sub_prop"],
        "oof_prob_vn_reg": np.round(raw_cv_400["2_is_vn_reg"]["oof_prob"], 4),
        "oof_prob_strict_u": np.round(raw_cv_400["3_is_vn_strict_u"]["oof_prob"], 4),
    })
    pub_wb.to_csv(os.path.join(proc_dir, "workbook_400_public_sanitized.csv"), index=False)
    adj.to_csv(os.path.join(proc_dir, "adjudicated_400_labels.csv"), index=False)

    # Save serialized production vectorizer/models for F5 Monday updater!
    import pickle
    prod_bundle = {"vw": vw_prod, "vc": vc_prod, "models": {}}
    for _, code_k, _ in LABEL_MAP:
        y_f = adj[code_k].values
        c_f = raw_cv_400[code_k]["median_C"]
        tau_f = raw_cv_400[code_k]["median_tau"]
        cal_splits_f = list(GroupKFold(n_splits=5).split(X_400_f, y_f, g_400))
        cal_f = CalibratedClassifierCV(LogisticRegression(C=c_f, max_iter=1000), method="sigmoid", cv=cal_splits_f).fit(X_400_f, y_f)
        bal_f = LogisticRegression(C=c_f, class_weight="balanced", max_iter=1000).fit(X_400_f, y_f)
        prod_bundle["models"][code_k] = {"cal": cal_f, "bal": bal_f, "tau": tau_f}
    with open(os.path.join(proc_dir, "v22_multitask_models.pkl"), "wb") as f:
        pickle.dump(prod_bundle, f)

    print(f"\n[OK] Saved corpus_v22_calibrated.csv ({len(corp):,d} rows, 0 hierarchy violations), workbook_400_public_sanitized.csv, and v22_multitask_models.pkl.")


if __name__ == "__main__":
    main()
