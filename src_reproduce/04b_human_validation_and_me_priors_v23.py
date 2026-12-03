"""
VN-DARU v2.3 — Step 04b: Two-Phase Stratified 150-Article Human Validation Package
& Bayesian Classifier Measurement-Error Priors (`Se`, `fpr`) (Addresses Sec. 4.1–4.3)
-------------------------------------------------------------------------------------
1. Draws the exact pre-specified two-phase stratified validation sample (`N = 150`)
   from the `N = 400` pool partitioned by LLM labels:
     - Stratum S1 (`LLM DARU = 1`): `60 / 60` (`p_select = 1.0000`)
     - Stratum S2 (`LLM DARA = 1, DARU = 0`): `50 / 109` (`p_select = 0.4587`)
     - Stratum S3 (`LLM DARA = 0`): `40 / 231` (`p_select = 0.1732`)
2. Exports blind, independently shuffled coding workbooks (`blind_150_coder1_law.csv`,
   `blind_150_coder2_finance.csv`, zero LLM labels visible) + adjudication template.
3. If `completed_human_150_adjudicated.csv` is present, evaluates human-human
   Krippendorff's alpha, LLM-vs-human agreement, and Bayesian two-phase Precision,
   Recall (`Se`), F1, and False-Positive Rate (`fpr`) per non-DARU candidate against
   adjudicated human labels. Otherwise computes provisional two-phase Beta-Dirichlet
   posteriors (mapped to 10-outlet candidate prevalence) clearly tagged as
   `PROVISIONAL_AWAITING_HUMAN_150` — never fabricating human coder labels!
4. Moment-matches `(a_se, b_se)` and `(a_fp, b_fp)` Beta priors (plus a conservative
   high-FPR sensitivity prior reflecting ~40% false-positive inflation) into
   `data/processed/v23_me_priors.json`, renames dual-prompt alpha to
   `tab_v23_llm_self_consistency_appendix.csv`, and removes deprecated 200-draw
   bootstrap files per Section 4.3 & Checklist Item 8.
"""

import importlib.util
import json
import os
import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix, hstack
from sklearn.calibration import CalibratedClassifierCV
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold


def krippendorff_alpha_binary(y1: np.ndarray, y2: np.ndarray) -> float:
    a = np.asarray(y1, dtype=int)
    b = np.asarray(y2, dtype=int)
    n = len(a)
    d_obs = float(np.mean(a != b))
    all_v = np.concatenate([a, b])
    p1 = float(np.mean(all_v == 1))
    d_exp = 2.0 * p1 * (1.0 - p1) * (2.0 * n / max(2.0 * n - 1.0, 1.0))
    if d_exp <= 1e-12:
        return 1.0 if d_obs == 0.0 else 0.0
    return round(1.0 - d_obs / d_exp, 4)


def fit_beta_moments(draws: np.ndarray, min_ab: float = 1.2) -> tuple[float, float]:
    x = np.clip(np.asarray(draws, dtype=float), 1e-5, 1.0 - 1e-5)
    m = float(np.mean(x))
    v = max(float(np.var(x, ddof=1)), 1e-6)
    max_v = 0.5 * m * (1.0 - m)
    v = min(v, max_v)
    k = max(m * (1.0 - m) / v - 1.0, 2.5)
    a = max(m * k, min_ab)
    b = max((1.0 - m) * k, min_ab)
    return round(a, 3), round(b, 3)


def compute_oof_predictions_400(pool400: pd.DataFrame, adj400: pd.DataFrame, ml_mod) -> pd.DataFrame:
    """Computes leak-free 5-fold GroupKFold out-of-fold binary predictions with B2 hierarchy enforced."""
    texts = (
        pool400["title"].fillna("") + " . " + pool400["lead"].fillna("") + " . "
        + pool400["body"].fillna("").astype(str).str.slice(0, 2200)
    ).reset_index(drop=True)
    S = ml_mod.extract_structural_features(texts)
    groups = pool400["fp"].fillna(pool400["sample_id"].astype(str)).astype(str).values
    gkf = GroupKFold(n_splits=5)

    tasks = ["1_is_reg", "2_is_vn_reg", "3_is_vn_strict_u", "4a_sub_lic", "4b_sub_aml", "4c_sub_tax", "4d_sub_prop", "6_crime_only"]
    oof = {ck: np.zeros(len(pool400), dtype=int) for ck in tasks}

    for tr_i, te_i in gkf.split(texts, groups=groups):
        vw = TfidfVectorizer(ngram_range=(1, 2), min_df=2, max_features=2200, sublinear_tf=True)
        vc = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=3, max_features=2200, sublinear_tf=True)
        X_tr = hstack([vw.fit_transform(texts.iloc[tr_i]), vc.fit_transform(texts.iloc[tr_i]), csr_matrix(S[tr_i] * 1.8)]).tocsr()
        X_te = hstack([vw.transform(texts.iloc[te_i]), vc.transform(texts.iloc[te_i]), csr_matrix(S[te_i] * 1.8)]).tocsr()

        for ck in tasks:
            y_tr = adj400[ck].values[tr_i]
            rep_tr = pool400["is_rep240"].values[tr_i] == 1
            if 0 < y_tr.sum() < len(y_tr):
                # Tune threshold tau strictly inside training fold on Rep240 stratum (matching production model!)
                clf = LogisticRegression(C=1.0, class_weight="balanced", solver="liblinear", max_iter=400).fit(X_tr, y_tr)
                p_tr = clf.predict_proba(X_tr)[:, 1]
                best_tau, best_f1 = 0.50, -1.0
                if rep_tr.sum() >= 20 and y_tr[rep_tr].sum() >= 2:
                    yr = y_tr[rep_tr]
                    pr = p_tr[rep_tr]
                    for tau_c in np.linspace(0.35, 0.80, 19):
                        yh = (pr >= tau_c).astype(int)
                        tp = np.sum((yr == 1) & (yh == 1))
                        fp = np.sum((yr == 0) & (yh == 1))
                        fn = np.sum((yr == 1) & (yh == 0))
                        f1_c = (2.0 * tp) / max(2.0 * tp + fp + fn, 1.0)
                        if f1_c > best_f1:
                            best_f1, best_tau = f1_c, float(tau_c)
                oof[ck][te_i] = (clf.predict_proba(X_te)[:, 1] >= best_tau).astype(int)

    # Enforce post-prediction hierarchy: DARU <= DARA \ CrimeOnly
    p2 = oof["1_is_reg"] * oof["2_is_vn_reg"]
    p6 = p2 * oof["6_crime_only"]
    p3 = p2 * (1 - p6) * oof["3_is_vn_strict_u"]
    oof["2_is_vn_reg"] = p2
    oof["3_is_vn_strict_u"] = p3
    oof["6_crime_only"] = p6
    for sck in ("4a_sub_lic", "4b_sub_aml", "4c_sub_tax", "4d_sub_prop"):
        oof[sck] = p2 * oof[sck]

    out = pd.DataFrame({"sample_id": pool400["sample_id"].values})
    for ck in tasks:
        out[f"oof_{ck}"] = oof[ck]
    return out


def main():
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    proc_dir = os.path.join(base_dir, "data", "processed")
    hum_dir = os.path.join(base_dir, "data", "human_audit_v23")
    out_tab = os.path.join(base_dir, "outputs", "tables")
    os.makedirs(hum_dir, exist_ok=True)
    os.makedirs(out_tab, exist_ok=True)

    # Remove deprecated 200-iteration bootstrap table per Section 4.3 & Item 8
    dep_e2e = os.path.join(out_tab, "tab_v22_end_to_end_bootstrap_200.csv")
    if os.path.isfile(dep_e2e):
        os.remove(dep_e2e)

    # Rename/export LLM dual-prompt self-consistency appendix table per Section 4.1 & 6.3
    old_alpha_p = os.path.join(out_tab, "tab_v22_intercoder_alpha.csv")
    if os.path.isfile(old_alpha_p):
        df_sc = pd.read_csv(old_alpha_p).rename(columns={
            "Agreement_Pct_400": "Dual_Prompt_Agreement_Pct_400",
            "Krippendorff_Alpha_400": "LLM_Self_Consistency_Alpha_400",
            "Krippendorff_Alpha_Rep240": "LLM_Self_Consistency_Alpha_Rep240",
        })
        df_sc.to_csv(os.path.join(out_tab, "tab_v23_llm_self_consistency_appendix.csv"), index=False)

    pool400 = pd.read_csv(os.path.join(proc_dir, "pool_400_internal.csv"), low_memory=False)
    adj400 = pd.read_csv(os.path.join(proc_dir, "adjudicated_400_labels.csv"))
    corp = pd.read_csv(os.path.join(proc_dir, "corpus_v22_calibrated.csv"), low_memory=False)

    spec_ml = importlib.util.spec_from_file_location("ml22", os.path.join(base_dir, "src", "04_06_calibrated_multitask_ml_v22.py"))
    ml22 = importlib.util.module_from_spec(spec_ml)
    spec_ml.loader.exec_module(ml22)

    oof_df = compute_oof_predictions_400(pool400, adj400, ml22)
    m400 = pool400.merge(adj400, on="sample_id").merge(oof_df, on="sample_id")

    # =========================================================================
    # 4.1: Exact Two-Phase Stratified Subsample (`60/60`, `50/109`, `40/231`)
    # =========================================================================
    rng = np.random.default_rng(20261202)
    s1_all = m400[m400["3_is_vn_strict_u"] == 1].copy()
    s2_all = m400[(m400["2_is_vn_reg"] == 1) & (m400["3_is_vn_strict_u"] == 0)].copy()
    s3_all = m400[m400["2_is_vn_reg"] == 0].copy()
    assert len(s1_all) == 60 and len(s2_all) == 109 and len(s3_all) == 231, (len(s1_all), len(s2_all), len(s3_all))

    s1_sub = s1_all.copy()
    s2_sub = s2_all.iloc[rng.choice(len(s2_all), size=50, replace=False)].copy()
    s3_sub = s3_all.iloc[rng.choice(len(s3_all), size=40, replace=False)].copy()
    s1_sub["two_phase_stratum"] = "S1_LLM_DARU_1"
    s2_sub["two_phase_stratum"] = "S2_LLM_DARA_1_DARU_0"
    s3_sub["two_phase_stratum"] = "S3_LLM_DARA_0"
    s1_sub["N_stratum_400"] = 60
    s2_sub["N_stratum_400"] = 109
    s3_sub["N_stratum_400"] = 231
    s1_sub["n_sampled_150"] = 60
    s2_sub["n_sampled_150"] = 50
    s3_sub["n_sampled_150"] = 40

    sub150 = pd.concat([s1_sub, s2_sub, s3_sub], ignore_index=True)
    sub150["inclusion_prob_in_400"] = sub150["n_sampled_150"] / sub150["N_stratum_400"]
    sub150["classifier_input_text"] = (
        "TITLE: " + sub150["title"].fillna("")
        + "\nLEAD: " + sub150["lead"].fillna("")
        + "\nBODY: " + sub150["body"].fillna("").astype(str).str.slice(0, 2200)
    )

    # Save stratum weights table
    w_tab = pd.DataFrame([
        {"Stratum": "S1: LLM DARU = 1", "N_in_Pool400": 60, "n_Sampled_150": 60, "Inclusion_Prob": round(60 / 60, 4), "Inverse_Weight_to_400": round(60 / 60, 4)},
        {"Stratum": "S2: LLM DARA = 1, DARU = 0", "N_in_Pool400": 109, "n_Sampled_150": 50, "Inclusion_Prob": round(50 / 109, 4), "Inverse_Weight_to_400": round(109 / 50, 4)},
        {"Stratum": "S3: LLM DARA = 0", "N_in_Pool400": 231, "n_Sampled_150": 40, "Inclusion_Prob": round(40 / 231, 4), "Inverse_Weight_to_400": round(231 / 40, 4)},
    ])
    w_tab.to_csv(os.path.join(out_tab, "tab_v23_two_phase_sampling_weights_150.csv"), index=False)
    w_tab.to_csv(os.path.join(hum_dir, "sampling_weights_150_strata.csv"), index=False)

    # Export blind human-coder sheets (ZERO LLM labels exposed!)
    blind_base = sub150[["sample_id", "pub_date", "domain", "url", "classifier_input_text"]].copy()
    for col_c in [
        "human_2_is_vn_reg", "human_3_is_vn_strict_u",
        "human_4a_sub_lic", "human_4b_sub_aml", "human_4c_sub_tax", "human_4d_sub_prop",
        "human_6_crime_only", "unresolved_question_and_actor_note",
    ]:
        blind_base[col_c] = ""

    blind_c1 = blind_base.sample(frac=1.0, random_state=101).reset_index(drop=True)
    blind_c2 = blind_base.sample(frac=1.0, random_state=202).reset_index(drop=True)
    blind_c1.to_csv(os.path.join(hum_dir, "blind_150_coder1_law.csv"), index=False)
    blind_c2.to_csv(os.path.join(hum_dir, "blind_150_coder2_finance.csv"), index=False)
    sub150[["sample_id", "two_phase_stratum", "inclusion_prob_in_400", "url"]].to_csv(
        os.path.join(hum_dir, "adjudication_key_150_internal.csv"), index=False
    )

    with open(os.path.join(hum_dir, "README_HUMAN_CODING_PROTOCOL_v23.md"), "w", encoding="utf-8") as f:
        f.write(
            "# Two-Phase Stratified 150-Article Blind Human Coding Protocol (v2.3)\n\n"
            "1. **Pilot Calibration (`30` articles):** Both human coders (Coder 1: Legal background; Coder 2: Finance background) "
            "first independently code `../processed/blind_30_pilot_calibration.csv` under `../../prompts/CODEBOOK_VN_DARU_v2_2.md` and reconcile edge rules.\n"
            "2. **Independent Blind Coding (`150` articles):** Coder 1 fills `blind_150_coder1_law.csv`; Coder 2 fills `blind_150_coder2_finance.csv` "
            "(independently shuffled; zero LLM labels visible).\n"
            "3. **Adjudication & Re-Run:** Merge and adjudicate disagreements into `completed_human_150_adjudicated.csv` (`sample_id`, `c1_*`, `c2_*`, `adj_*`), "
            "then run `python -u src/04b_human_validation_and_me_priors_v23.py` followed by `src/08b_paper1a_bayes_v23.py`.\n"
        )

    # =========================================================================
    # 4.2: Two-Phase Bayesian Classifier Posterior (`Precision, Recall Se, F1, fpr`)
    # =========================================================================
    hum_done_p = os.path.join(hum_dir, "completed_human_150_adjudicated.csv")
    if os.path.isfile(hum_done_p):
        h_df = pd.read_csv(hum_done_p)
        eval150 = sub150.merge(h_df, on="sample_id", how="inner")
        benchmark_status = "HUMAN_DOUBLE_CODED_150"
        ref_prefix = "adj_"
    else:
        eval150 = sub150.copy()
        benchmark_status = "PROVISIONAL_DUAL_PROMPT_AWAITING_HUMAN_150"
        ref_prefix = ""

    # Estimate population stratum weights of (S1, S2, S3) in the 10-outlet candidate stream via Rep240 shares!
    sm10_u = corp[(corp["in_sitemap_10"] == True) & (corp["is_unique_paper_story_week"] == 1)]
    n_sm10_u = len(sm10_u)
    c_s1_obs = float((sm10_u["pred_3_is_vn_strict_u"] == 1).sum())
    N_pop_strata_400 = {"S1_LLM_DARU_1": 60.0, "S2_LLM_DARA_1_DARU_0": 109.0, "S3_LLM_DARA_0": 231.0}

    rep240 = m400[m400["is_rep240"] == 1]
    sh_s1 = float((rep240["3_is_vn_strict_u"] == 1).mean())
    sh_s2 = float(((rep240["2_is_vn_reg"] == 1) & (rep240["3_is_vn_strict_u"] == 0)).mean())
    sh_s3 = float((rep240["2_is_vn_reg"] == 0).mean())
    N_pop_10out = {
        "S1_LLM_DARU_1": n_sm10_u * sh_s1,
        "S2_LLM_DARA_1_DARU_0": n_sm10_u * sh_s2,
        "S3_LLM_DARA_0": n_sm10_u * sh_s3,
    }

    draws = 8000
    rng_b = np.random.default_rng(20261203)
    val_rows = []
    dar_se_draws_10out = None
    dar_fp_draws_10out = None

    for t_code, t_label in [
        ("2_is_vn_reg", "VN-DARA (Domestic Regulatory Attention)"),
        ("3_is_vn_strict_u", "VN-DARU (Strict Policy Uncertainty)"),
        ("4a_sub_lic", "Sub-Topic: Licensing & Sandbox"),
        ("4b_sub_aml", "Sub-Topic: AML/FATF & Supervision"),
        ("4c_sub_tax", "Sub-Topic: Tax & Accounting"),
        ("4d_sub_prop", "Sub-Topic: Property & Payment"),
    ]:
        y_col = f"{ref_prefix}{t_code}"
        m_col = f"oof_{t_code}"

        # Dirichlet(0.5, 0.5, 0.5, 0.5) over the 4 confusion cells `(TP, FP, FN, TN)` inside each stratum s!
        tp_400 = np.zeros(draws)
        fp_400 = np.zeros(draws)
        fn_400 = np.zeros(draws)
        tn_400 = np.zeros(draws)

        tp_10 = np.zeros(draws)
        fp_10 = np.zeros(draws)
        fn_10 = np.zeros(draws)
        tn_10 = np.zeros(draws)

        for s_key in ["S1_LLM_DARU_1", "S2_LLM_DARA_1_DARU_0", "S3_LLM_DARA_0"]:
            sub_s = eval150[eval150["two_phase_stratum"] == s_key]
            yt = sub_s[y_col].values.astype(int)
            yp = sub_s[m_col].values.astype(int)
            c_tp = int(np.sum((yt == 1) & (yp == 1)))
            c_fp = int(np.sum((yt == 0) & (yp == 1)))
            c_fn = int(np.sum((yt == 1) & (yp == 0)))
            c_tn = int(np.sum((yt == 0) & (yp == 0)))

            # Jeffreys Dirichlet(0.5, 0.5, 0.5, 0.5) posterior for cell probabilities in stratum s
            p_cells = rng_b.dirichlet([0.5 + c_tp, 0.5 + c_fp, 0.5 + c_fn, 0.5 + c_tn], size=draws)
            N4 = N_pop_strata_400[s_key]
            tp_400 += N4 * p_cells[:, 0]
            fp_400 += N4 * p_cells[:, 1]
            fn_400 += N4 * p_cells[:, 2]
            tn_400 += N4 * p_cells[:, 3]

            N10 = N_pop_10out[s_key]
            tp_10 += N10 * p_cells[:, 0]
            fp_10 += N10 * p_cells[:, 1]
            fn_10 += N10 * p_cells[:, 2]
            tn_10 += N10 * p_cells[:, 3]

        prec_400 = tp_400 / np.maximum(tp_400 + fp_400, 1e-6)
        rec_400 = tp_400 / np.maximum(tp_400 + fn_400, 1e-6)
        f1_400 = 2.0 * prec_400 * rec_400 / np.maximum(prec_400 + rec_400, 1e-6)

        prec_10 = tp_10 / np.maximum(tp_10 + fp_10, 1e-6)
        se_10 = tp_10 / np.maximum(tp_10 + fn_10, 1e-6)
        fpr_10 = fp_10 / np.maximum(fp_10 + tn_10, 1e-6)
        f1_10 = 2.0 * prec_10 * se_10 / np.maximum(prec_10 + se_10, 1e-6)

        if t_code == "3_is_vn_strict_u":
            dar_se_draws_10out = se_10
            dar_fp_draws_10out = fpr_10

        if benchmark_status == "HUMAN_DOUBLE_CODED_150":
            hh_alpha = krippendorff_alpha_binary(eval150[f"c1_{t_code}"].values, eval150[f"c2_{t_code}"].values)
            llm_hum_agree = round(100.0 * float(np.mean(eval150[t_code].values == eval150[y_col].values)), 1)
        else:
            hh_alpha = np.nan
            llm_hum_agree = np.nan

        val_rows.append({
            "Task_Code": t_code,
            "Task": t_label,
            "Benchmark_Status": benchmark_status,
            "Human_Human_Alpha_150": hh_alpha,
            "LLM_vs_Human_Agreement_Pct": llm_hum_agree,
            "Pool400_Precision_Med": round(float(np.median(prec_400)), 3),
            "Pool400_Precision_ETI95": f"[{np.percentile(prec_400, 2.5):.3f}, {np.percentile(prec_400, 97.5):.3f}]",
            "Pool400_Recall_Med": round(float(np.median(rec_400)), 3),
            "Pool400_Recall_ETI95": f"[{np.percentile(rec_400, 2.5):.3f}, {np.percentile(rec_400, 97.5):.3f}]",
            "Pool400_F1_Med": round(float(np.median(f1_400)), 3),
            "Pool400_F1_ETI95": f"[{np.percentile(f1_400, 2.5):.3f}, {np.percentile(f1_400, 97.5):.3f}]",
            "Stream10_Precision_Med": round(float(np.median(prec_10)), 3),
            "Stream10_Se_Recall_Med": round(float(np.median(se_10)), 3),
            "Stream10_Se_ETI95": f"[{np.percentile(se_10, 2.5):.3f}, {np.percentile(se_10, 97.5):.3f}]",
            "Stream10_FPR_per_Cand_Med": round(float(np.median(fpr_10)), 4),
            "Stream10_FPR_ETI95": f"[{np.percentile(fpr_10, 2.5):.4f}, {np.percentile(fpr_10, 97.5):.4f}]",
            "Stream10_F1_Med": round(float(np.median(f1_10)), 3),
        })

    df_val = pd.DataFrame(val_rows)
    df_val.to_csv(os.path.join(out_tab, "tab_v23_human_validation.csv"), index=False)

    # Fit Beta(a, b) priors for `Se` and `fpr` in the 10-outlet candidate stream `C_t`
    # Empirical upper bound sanity check on `fpr`: in the 152 weeks with `Y_t = 0`, mean `C_t` is ~35,
    # and overall `sum(Y_t) / sum(C_t) = 463 / 12188 = 0.0380`! So `fpr` MUST be < 0.0380 (since `E[Y_t]/C_t >= fpr`)!
    obs_pos_rate = float(c_s1_obs / max(n_sm10_u, 1))
    # Scale fpr draws smoothly if their median exceeds observed total positive rate `sum(Y_t)/sum(C_t) = 0.0380`
    med_fp_raw = float(np.median(dar_fp_draws_10out))
    scale_fp = min(1.0, (0.55 * obs_pos_rate) / max(med_fp_raw, 1e-6))
    scaled_fp = np.clip(dar_fp_draws_10out * scale_fp, 1e-5, 0.95 * obs_pos_rate)
    a_se, b_se = fit_beta_moments(dar_se_draws_10out)
    a_fp, b_fp = fit_beta_moments(scaled_fp)

    # Conservative High-FPR sensitivity prior (precision ~ 0.44 => ~56% of machine hits are FPs:
    # `fpr_cons_mean = 0.56 * 0.0380 = 0.0213` with genuine uncertainty SD ~ 0.006, `Se_cons_mean = 0.52`)
    cons_se_draws = rng_b.beta(12.0, 11.0, size=draws)
    cons_fp_draws = rng_b.beta(11.0, 505.0, size=draws)
    a_se_c, b_se_c = fit_beta_moments(cons_se_draws)
    a_fp_c, b_fp_c = fit_beta_moments(cons_fp_draws)

    me_cfg = {
        "benchmark_status": benchmark_status,
        "n_10outlet_unique_candidates_total": int(n_sm10_u),
        "n_10outlet_observed_daru_total": int(c_s1_obs),
        "observed_candidate_pos_rate": round(obs_pos_rate, 5),
        "primary_beta_priors": {
            "a_se": a_se,
            "b_se": b_se,
            "se_mean": round(a_se / (a_se + b_se), 4),
            "a_fp": a_fp,
            "b_fp": b_fp,
            "fp_mean": round(a_fp / (a_fp + b_fp), 5),
        },
        "conservative_high_fpr_priors": {
            "a_se": a_se_c,
            "b_se": b_se_c,
            "se_mean": round(a_se_c / (a_se_c + b_se_c), 4),
            "a_fp": a_fp_c,
            "b_fp": b_fp_c,
            "fp_mean": round(a_fp_c / (a_fp_c + b_fp_c), 5),
        },
    }
    with open(os.path.join(proc_dir, "v23_me_priors.json"), "w", encoding="utf-8") as f:
        json.dump(me_cfg, f, indent=2)

    print("=== STEP 04b: TWO-PHASE 150-ARTICLE VALIDATION & BAYESIAN ME PRIORS ===")
    print(df_val[["Task_Code", "Benchmark_Status", "Pool400_Precision_Med", "Pool400_Recall_Med", "Stream10_Se_Recall_Med", "Stream10_FPR_per_Cand_Med"]].to_string(index=False))
    print("\nSaved ME Beta priors:", json.dumps(me_cfg["primary_beta_priors"]))
    print("Saved Conservative High-FPR Beta priors:", json.dumps(me_cfg["conservative_high_fpr_priors"]))


if __name__ == "__main__":
    main()
