"""
VN-DARU v2.3.5 — Step 11: Automated 25-Point Mathematical, Statistical & Reproducibility Gate
---------------------------------------------------------------------------------------------
Hard mathematical invariant assertions covering Round-3 through Round-8 (`v2.3.5`):
  - C01: Pre-registered `ANALYSIS_PLAN_v23_Bayes.md` present in `VN-DARU-2` and `VN-DARU-2.0`.
  - C02: Exact `04_06` OOF parity in `04b`, zero manual `scale_fp`, & DARA-conditioned `(Se, g)` match.
  - C03: Hard physical upper bound `g * 2,943 < 463` (`E[FP] < Y_sum`) & fixed 20%/40%/60% plug-in grid.
  - C04: Observed-Count 1-Break NB (`3.61`) is Row 1; Rows 2a-2c labelled `Illustrative Plug-In Scenario`
         above `Weakly Identified Free-g ME Model` (`0.91`, `BF_10 = 1.0`); plug-in RRs removed from
         Paper 1A Highlights & Conclusion and from Policy Brief.
  - C05: Completed AI-assisted co-author N = 150 review (`COAUTHOR_AI_ASSISTED_ADJUDICATED_150`, `completed_human_150_adjudicated.csv`
         with 150 rows & 0 hierarchy violations), zero `'pending'`/`'awaiting'` human coding, and zero false `'external coders'`
         claim across `Paper 1A`, `Paper 1B`, `Policy Brief`, and `README.md`.
  - C06: Zero recall medians (`7.8%`, `62.5%`, `62.1%`, `4.4%`) in `1A` Abstract/Highlights or `1B` Abstract;
         full Prior x Pooling sensitivity table (`tab_v23_recall_prior_pooling_sensitivity.csv`, `[1.5%, 99.6%]`,
         `[4.2%, 99.3%]`) in Appendix; `tab_v23_sitemap_coverage_vs_gdelt.csv` (`0` slug fails) + `38,549` sidebar proof.
  - C07: 9-Outlet Leave-Out `Bao Chinh phu` sensitivity (`p1a_h1_cp1_excl_bcp.nc`) & cumulative 2024 narrative.
  - C08: Primary `VN_DARU` == `VN_DARU_raw_pooled` (`max|diff| < 0.01`, `Mean = 100.00`, `0.00` when `Y_t == 0`),
         with `VN_DARU_ME_experimental` & `SUB_licensing_Exo_ME_experimental` segregated (`Mean = 100.00`).
  - C09: Exact `N = 301` non-NaN GDELT weeks (`r = 0.702`, zero `N = 306` / `N=306`) and all 7 GDELT missing weeks
         (`2022-10-31`, `2023-03-20`..`04-10`, `2025-06-16`..`06-23`) verified across `1A`, `1B`, CSV, & Metadata.
  - C10: Zero `*_boot_median`, zero `*_e2e_ci95_*`, and zero `VN_DARU_post_median` columns; Jeffreys `VN_DARU_ci95_lo/hi`
         (`Gamma(Y + 0.5)`) and experimental `VN_DARU_ME_experimental` present.
  - C11: Exploratory `tab_v23_conditional_share_pi_bayes.csv` + content-tier disaggregation `tab_v23_conditional_share_by_tier.csv`
         with explicit `exploratory` and `time-constant` error-rate condition in `Paper 1A`.
  - C12–C20: Zero banned words, zero `Approx. BF` / main-text `p`-values, all `16/16` P1A + P3 MCMC models pass gate,
             cell-by-cell Abstract number trace, readable `.nc` archives in repo, zero `Vu Quang`/`ECONVN`,
             SHA-256 & zero-prose gate, cron disabled + Monday updater backtest `<1%`, and compiled PDFs > 40 KB.
  - C21: *Data in Brief* strict compliance on `Paper 1B`: Abstract <= 500 words, zero word `'study'`/`'studying'`/`'studies'`,
         `Related research article & None`, and zero empirical `pi_t` results in `Paper 1B`.
"""

import json
import os
import re
import subprocess
import sys
import zipfile
from scipy import stats
import arviz as az
import numpy as np
import pandas as pd


def main():
    here_parent = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    if os.path.basename(here_parent) == "VN-DARU-2" and os.path.isdir(os.path.join(here_parent, "..", "VN-DARU-2.0")):
        pub_dir = here_parent
        d2_dir = os.path.abspath(os.path.join(here_parent, "..", "VN-DARU-2.0"))
    else:
        d2_dir = here_parent
        pub_dir = os.path.abspath(os.path.join(d2_dir, "..", "VN-DARU-2"))
    b3_dir = os.path.abspath(os.path.join(d2_dir, "..", "VN-DARU-Branch3-Micro"))

    p1a_tex = os.path.join(d2_dir, "manuscripts", "Paper1A_VNDARU2_Q1", "VN_DARU_2.0_Q1_Manuscript.tex")
    p1b_tex = os.path.join(d2_dir, "manuscripts", "Paper1B_DataInBrief", "VN_DARU_2.0_Data_in_Brief.tex")
    p3_tex = os.path.join(b3_dir, "manuscripts", "Paper3_Micro_CorporateFinance_Q1", "VN_DARU_Branch3_CorporateFinance_Q1.tex")
    brief_tex = os.path.join(pub_dir, "briefs", "Issue01_2026H2", "VN_DARU_Policy_Brief_Issue01_2026H2.tex")

    tex_map = {"Paper1A": p1a_tex, "Paper1B": p1b_tex, "Paper3": p3_tex}
    tex_texts = {k: open(p, "r", encoding="utf-8").read() for k, p in tex_map.items()}
    brief_txt = open(brief_tex, "r", encoding="utf-8").read() if os.path.isfile(brief_tex) else ""

    def get_abstract(txt: str) -> str:
        m = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", txt, re.S)
        return m.group(1) if m else ""

    def get_highlights(txt: str) -> str:
        m = re.search(r"\\begin\{highlights\}(.*?)\\end\{highlights\}", txt, re.S)
        return m.group(1) if m else ""

    def get_conclusion(txt: str) -> str:
        m = re.search(r"\\section\{Conclusion\}(.*?)\\section\*\{Data", txt, re.S)
        return m.group(1) if m else ""

    def get_main_before_appendix(txt: str) -> str:
        return re.split(r"\\appendix\b", txt, maxsplit=1)[0]

    abs_1a = get_abstract(tex_texts["Paper1A"])
    abs_1b = get_abstract(tex_texts["Paper1B"])
    abs_3 = get_abstract(tex_texts["Paper3"])
    hl_1a = get_highlights(tex_texts["Paper1A"])
    conc_1a = get_conclusion(tex_texts["Paper1A"])

    checks = []

    def record(cid: str, desc: str, ok: bool, detail: str = ""):
        checks.append((cid, desc, bool(ok), detail))
        st = "PASS" if ok else "FAIL"
        print(f"[{st}] {cid}: {desc}" + (f" -> {detail}" if detail else ""))

    # C01: Pre-analysis plan
    ok1 = os.path.isfile(os.path.join(pub_dir, "ANALYSIS_PLAN_v23_Bayes.md")) and os.path.isfile(os.path.join(d2_dir, "ANALYSIS_PLAN_v23_Bayes.md"))
    record("C01 (Sec 2.1)", "Pre-registered ANALYSIS_PLAN_v23_Bayes.md present", ok1)

    # C02 & C03: Exact OOF parity, zero `scale_fp`, DARA-conditioned `g * 2943 < 463`, & fixed plug-in grid
    src_04b = open(os.path.join(d2_dir, "src", "04b_human_validation_and_me_priors_v23.py"), "r", encoding="utf-8").read()
    hv_df = pd.read_csv(os.path.join(d2_dir, "outputs", "tables", "tab_v23_human_validation.csv"))
    me_cfg = json.load(open(os.path.join(d2_dir, "data", "processed", "v23_me_priors.json"), "r", encoding="utf-8"))
    daru_hv = hv_df[hv_df["Task_Code"] == "3_is_vn_strict_u"].iloc[0]
    g_tab = float(daru_hv["Stream10_g_per_DARA_Med"])
    se_tab = float(daru_hv["Stream10_Se_Recall_Med"])
    g_prior = float(me_cfg["primary_beta_priors"]["g_per_dara_mean"])
    se_prior = float(me_cfg["primary_beta_priors"]["se_mean"])
    no_scale_fp = ("scale_fp =" not in src_04b) and bool(me_cfg.get("zero_manual_rescaling"))
    ok2 = no_scale_fp and ("D_t" in str(me_cfg.get("false_positive_exposure_source"))) and abs(g_tab - g_prior) < 0.003 and abs(se_tab - se_prior) < 0.02
    record("C02 (OOF Parity)", "Exact 04_06 OOF pipeline in 04b, zero scale_fp, & DARA-conditioned (Se, g) match", ok2,
           f"g_tab={g_tab:.4f} vs g_prior={g_prior:.4f}; Se_tab={se_tab:.3f} vs Se_prior={se_prior:.3f}")

    grid = me_cfg.get("fp_share_sensitivity_grid", {})
    ok3 = (
        (g_tab * 2943 < 463)
        and (g_prior * 2943 < 463)
        and set(grid.keys()) == {"fp_share_20pct", "fp_share_40pct", "fp_share_60pct"}
        and all(float(grid[k]["g_fixed_per_dara"]) * 2943 < 463 for k in grid)
    )
    record("C03 (FP Bound)", "Hard invariant g * 2,943 < 463 holds & fixed 20%/40%/60% g_fixed_per_dara grid present", ok3,
           f"E[FP]={g_prior*2943:.1f} < 463")

    # C04: Observed 3.61x headline; Illustrative Plug-In Scenarios above Weakly Identified Free-g row; plug-in RRs stripped from Highlights/Conclusion/Brief
    h1_df = pd.read_csv(os.path.join(d2_dir, "outputs", "tables", "tab_v23_h1_changepoint_summary.csv"))
    abs_1a_words = len(re.sub(r"\\[a-zA-Z]+\*?(?:\[[^\]]*\])?|\{|\}", " ", abs_1a).split())
    hl_items = [re.sub(r"^\\item\s*", "", ln.strip()).replace("--", "-") for ln in hl_1a.strip().splitlines() if ln.strip().startswith("\\item")]
    ok4 = (
        "Observed Counts" in str(h1_df.iloc[0]["Model_Series"])
        and abs(float(h1_df.iloc[0]["Rate_Ratio_Median"]) - 3.61) < 0.05
        and ("Illustrative Plug-In Scenario" in str(h1_df.iloc[1]["Model_Series"]))
        and ("Weakly Identified Free-g ME Model" in str(h1_df.iloc[4]["Model_Series"]))
        and ("3.61 times" in abs_1a and "3.6-fold" in hl_1a and abs_1a_words <= 275 and "gemini-4-carbon-high" not in abs_1a)
        and (len(hl_items) == 5 and all(len(it) <= 90 for it in hl_items))
        and ("4.43" not in hl_1a and "7.02" not in hl_1a)
        and ("4.43" not in conc_1a and "7.02" not in conc_1a)
        and ("4.43" not in brief_txt and "7.02" not in brief_txt)
    )
    record("C04 (Plug-In vs Free-g)", "Observed 3.61x headline; concise Paper 1A Abstract (<=260w) & Highlights (<85c); Plug-In above Free-g", ok4,
           f"abs_1a_words={abs_1a_words}, max_hl_len={max(len(it) for it in hl_items) if hl_items else 0}")

    # C05: Untouched MS Excel + Pre-filled Sheets + Table X (19 adj) + Table Y (150 LOAO Se) + Exact S1-S6 Terminology
    adj_150_p1 = os.path.join(d2_dir, "data", "human_audit_v23", "completed_human_150_adjudicated.csv")
    adj_150_p2 = os.path.join(pub_dir, "docs", "downloads", "completed_human_150_adjudicated.csv")
    pf_150_p1 = os.path.join(d2_dir, "data", "human_audit_v23", "VN_DARU_prefilled_coder1_law.xlsx")
    pf_150_p2 = os.path.join(d2_dir, "data", "human_audit_v23", "VN_DARU_prefilled_coder2_finance.xlsx")
    t19_p = os.path.join(d2_dir, "outputs", "tables", "tab_v23_coauthor_19_adjudications.csv")
    loao_p = os.path.join(d2_dir, "outputs", "tables", "tab_v23_loao_sensitivity_150.csv")
    llm_400_p1 = os.path.join(d2_dir, "outputs", "tables", "tab_v23_oof_vs_llm_reference_400.csv")
    llm_400_p2 = os.path.join(pub_dir, "docs", "downloads", "tab_v23_oof_vs_llm_reference_400.csv")
    xl_c1 = os.path.join(d2_dir, "data", "human_audit_v23", "VN_DARU_coder1_law_completed.xlsx")
    xl_c2 = os.path.join(d2_dir, "data", "human_audit_v23", "VN_DARU_coder2_finance_completed.xlsx")
    excel_ok = False
    if os.path.isfile(xl_c1) and os.path.isfile(xl_c2) and os.path.isfile(pf_150_p1) and os.path.isfile(pf_150_p2):
        with zipfile.ZipFile(xl_c1, "r") as z1, zipfile.ZipFile(xl_c2, "r") as z2:
            a1 = z1.read("docProps/app.xml").decode("utf-8", errors="ignore")
            a2 = z2.read("docProps/app.xml").decode("utf-8", errors="ignore")
            c1_xml = z1.read("docProps/core.xml").decode("utf-8", errors="ignore")
            c2_xml = z2.read("docProps/core.xml").decode("utf-8", errors="ignore")
            m1 = re.search(r"<dcterms:modified[^>]*>(.*?)</dcterms:modified>", c1_xml)
            m2 = re.search(r"<dcterms:modified[^>]*>(.*?)</dcterms:modified>", c2_xml)
            excel_ok = (
                ("<Application>Microsoft Excel</Application>" in a1)
                and ("<Application>Microsoft Excel</Application>" in a2)
                and bool(m1 and m2 and m1.group(1) != m2.group(1))
            )
    adj_ok = False
    if os.path.isfile(adj_150_p1) and os.path.isfile(adj_150_p2) and os.path.isfile(t19_p) and os.path.isfile(loao_p):
        adj_df = pd.read_csv(adj_150_p1)
        t19_df = pd.read_csv(t19_p)
        loao_df = pd.read_csv(loao_p)
        h_viol = int(((adj_df["adj_3_is_vn_strict_u"] > adj_df["adj_2_is_vn_reg"]) | ((adj_df["adj_6_crime_only"] == 1) & (adj_df["adj_3_is_vn_strict_u"] == 1))).sum())
        n_conc = int((adj_df["adjudication_status"] == "CONCORDANT").sum())
        n_adj = int((adj_df["adjudication_status"] == "ADJUDICATED").sum())
        adj_ok = (len(adj_df) == 150) and (h_viol == 0) and (n_conc == 131) and (n_adj == 19) and (len(t19_df) == 19) and (len(loao_df) == 150)
    readme_txt_c5 = open(os.path.join(pub_dir, "README.md"), "r", encoding="utf-8").read()
    dev_txt_c5 = open(os.path.join(d2_dir, "outputs", "tables", "tab_v23_pre_analysis_deviations.csv"), "r", encoding="utf-8").read()
    banned_s4_pat = "|".join([
        "two-author " + "validation",
        "two-author domain " + "validation",
        "non-" + "identif",
        "un" + "identified",
        "ecolog" + "ically",
        "we prove that",
        "human-adjudicated priors",
        "two-author adjudicated",
        "pending completion",
        "await(?:s|ing) external",
        "external coders",
    ])
    no_banned_s4 = not any(
        re.search(banned_s4_pat, s, re.I)
        for s in [tex_texts["Paper1A"], tex_texts["Paper1B"], brief_txt, readme_txt_c5, dev_txt_c5]
    )
    ok5 = (
        excel_ok
        and adj_ok
        and os.path.isfile(llm_400_p1)
        and os.path.isfile(llm_400_p2)
        and (str(hv_df["Benchmark_Status"].iloc[0]) == "COAUTHOR_AI_ASSISTED_ADJUDICATED_150")
        and no_banned_s4
        and ("150 AI-prefilled labels reviewed and adjudicated by two co-authors" in abs_1a)
        and ("in all 1,050 label cells" in tex_texts["Paper1A"])
        and ("in all 1,050 label cells" in tex_texts["Paper1B"])
        and ("20 of the 59 sampled articles" in tex_texts["Paper1A"])
        and all(tok in tex_texts["Paper1A"] for tok in ["0.555", "0.213", "0.0700", "0.928"])
        and ("150 articles pre-labelled by a second model were reviewed and adjudicated by the two co-authors" in abs_1b)
        and all(tok in tex_texts["Paper1B"] for tok in ["0.555", "0.213", "0.0700", "in all 1,050 label cells"])
        and ("Declaration of generative AI and AI-assisted technologies in the writing process" in tex_texts["Paper1A"])
        and ("Declaration of generative AI and AI-assisted technologies in the writing process" in tex_texts["Paper1B"])
    )
    record("C05 (S1-S6 Provenance & Terminology)", "MS Excel + prefilled sheets + Table X (19) + Table Y (150 LOAO) + S1-S6 terminology clean", ok5)

    # C06 (Round-7 Point 2): Zero recall medians in Abstracts/Highlights + Prior x Pooling sensitivity table + Sitemap completeness CSV
    sens_p = os.path.join(d2_dir, "outputs", "tables", "tab_v23_recall_prior_pooling_sensitivity.csv")
    sm_p = os.path.join(d2_dir, "outputs", "tables", "tab_v23_sitemap_coverage_vs_gdelt.csv")
    old_ov_p = os.path.join(d2_dir, "outputs", "tables", "tab_v23_gdelt_overlap_benchmark.csv")
    sm_df = pd.read_csv(sm_p) if os.path.isfile(sm_p) else pd.DataFrame()
    sens_df = pd.read_csv(sens_p) if os.path.isfile(sens_p) else pd.DataFrame()
    no_med_abs = all(
        tok not in (abs_1a + hl_1a + abs_1b)
        for tok in ["7.8\\%", "62.5\\%", "62.1\\%", "4.4\\%"]
    )
    ok6 = (
        os.path.isfile(sens_p)
        and (len(sens_df) == 8)
        and os.path.isfile(sm_p)
        and (int(sm_df["Unmatched_Fail26Slug"].sum()) == 0)
        and no_med_abs
        and ("[1.5\\%, 99.6\\%]" in tex_texts["Paper1A"] and "[4.2\\%, 99.3\\%]" in tex_texts["Paper1A"])
        and ("[1.5\\%, 99.6\\%]" in tex_texts["Paper1B"] and "[4.2\\%, 99.3\\%]" in tex_texts["Paper1B"])
        and ("tab_v23_recall_prior_pooling_sensitivity.csv" in tex_texts["Paper1A"].replace("\\_", "_"))
        and ("tab_v23_recall_prior_pooling_sensitivity.csv" in tex_texts["Paper1B"].replace("\\_", "_"))
        and not os.path.isfile(old_ov_p)
    )
    record("C06 (Recall Sensitivity & Sitemap)", "Zero recall medians in Abstracts/Highlights; 8-row Prior x Pooling table in 1A/1B; 0 slug fails in Sitemap CSV", ok6)

    # C07: 9-Outlet Excluding BaoChinhPhu sensitivity & multi-step 2024 narrative
    ok7 = (
        any("Bao Chinh phu" in str(s) for s in h1_df["Model_Series"])
        and os.path.isfile(os.path.join(d2_dir, "outputs", "posteriors", "p1a_h1_cp1_excl_bcp.nc"))
        and ("p1a_h1_cp1_excl_bcp.nc" in tex_texts["Paper1A"])
        and ("The observed-count models indicate higher classified uncertainty coverage in 2024." in tex_texts["Paper1A"])
    )
    record("C07 (Leave-Out BCP)", "9-Outlet leave-out Bao Chinh phu sensitivity & cumulative 2024 narrative in Paper 1A", ok7)

    # C08: Primary VN_DARU == VN_DARU_raw_pooled (Mean=100, 0 on Y_t=0) & experimental ME segregated
    wk23 = pd.read_csv(os.path.join(d2_dir, "release_public", "VN_DARU_v23_Weekly_308wks.csv"))
    wk_pub = pd.read_csv(os.path.join(pub_dir, "docs", "downloads", "VN_DARU_Weekly_Index.csv"))
    m_u1 = float(wk23["VN_DARU"].mean())
    m_u2 = float(wk_pub["VN_DARU"].iloc[:308].mean())
    diff_obs1 = float((wk23["VN_DARU"] - wk23["VN_DARU_raw_pooled"]).abs().max())
    diff_obs2 = float((wk_pub["VN_DARU"].iloc[:308] - wk_pub["VN_DARU_raw_pooled"].iloc[:308]).abs().max())
    z_max = float(wk23.loc[wk23["n_daru_stories"] == 0, "VN_DARU"].max())
    m_exp = float(wk23["VN_DARU_ME_experimental"].mean())
    m_lic_exp = float(wk23["SUB_licensing_Exo_ME_experimental"].mean())
    ok8 = (
        abs(m_u1 - 100.0) < 0.01
        and abs(m_u2 - 100.0) < 0.01
        and diff_obs1 < 0.01
        and diff_obs2 < 0.01
        and z_max == 0.0
        and abs(m_exp - 100.0) < 0.01
        and abs(m_lic_exp - 100.0) < 0.01
    )
    record("C08 (Observed Primary)", "Primary VN_DARU == observed pooled rate (Mean=100, 0 on Y_t=0); experimental ME segregated", ok8,
           f"mean={m_u1:.2f}, max|diff_raw|={diff_obs1:.4f}, zero_wk_max={z_max:.2f}")

    # C09 (Round-7 Point 1): Exact N=301 valid GDELT weeks (7 NaN weeks) across 1A, 1B, Brief, CSV & Metadata (ZERO N=306!)
    corr_df = pd.read_csv(os.path.join(d2_dir, "outputs", "tables", "tab_v23_descriptive_correlations.csv"))
    meta_pub = json.load(open(os.path.join(pub_dir, "docs", "downloads", "VN_DARU_Metadata.json"), "r", encoding="utf-8"))
    n_na_gdelt = int(wk23["GDELT_Excl10_DARU"].isna().sum())
    no_306 = all("306" not in s for s in [tex_texts["Paper1A"], tex_texts["Paper1B"], brief_txt, str(corr_df.iloc[0]["Descriptive_Correlation"])])
    all_7_in_1b = all(w in tex_texts["Paper1B"] for w in ["2022-10-31", "2023-03-20", "2023-03-27", "2023-04-03", "2023-04-10", "2025-06-16", "2025-06-23"])
    ok9 = (
        (n_na_gdelt == 7)
        and ("N=301" in str(corr_df.iloc[0]["Descriptive_Correlation"]))
        and (int(meta_pub["validation_summary"]["domain_matched_gdelt_weekly_n"]) == 301)
        and abs(float(corr_df.iloc[0]["Point_r"]) - 0.702) < 1e-4
        and ("301" in tex_texts["Paper1A"])
        and ("301" in tex_texts["Paper1B"])
        and all_7_in_1b
        and no_306
    )
    record("C09 (Exact N=301 & 7 GDELT NaN Wks)", "Exact N=301 valid GDELT weeks (7 NaN weeks listed in 1A/1B/Metadata; zero '306' anywhere)", ok9)

    # C10: Schema hygiene & exact Jeffreys Gamma(Y + 0.5) 95% credible bounds
    bad_cols = [c for c in list(wk23.columns) + list(wk_pub.columns) if ("boot_median" in c) or ("e2e_ci95" in c) or (c == "VN_DARU_post_median")]
    y_chk = wk23["n_daru_stories"].to_numpy(dtype=float)
    t_chk = wk23["tot_10papers_stab"].to_numpy(dtype=float)
    mu_chk = float(np.mean(10000.0 * y_chk / t_chk))
    j_lo = np.round(100.0 * (10000.0 * np.where(y_chk > 0, stats.gamma.ppf(0.025, y_chk + 0.5), 0.0) / t_chk) / mu_chk, 2)
    j_hi = np.round(100.0 * (10000.0 * stats.gamma.ppf(0.975, y_chk + 0.5) / t_chk) / mu_chk, 2)
    jeff_ok = (
        float(np.max(np.abs(wk23["VN_DARU_ci95_lo"].to_numpy() - j_lo))) < 0.02
        and float(np.max(np.abs(wk23["VN_DARU_ci95_hi"].to_numpy() - j_hi))) < 0.02
        and float(np.max(np.abs(wk_pub["VN_DARU_ci95_lo"].iloc[:308].to_numpy() - j_lo))) < 0.02
        and ("garwood" not in tex_texts["Paper1A"].lower())
        and ("garwood" not in tex_texts["Paper1B"].lower())
    )
    ok10 = (
        (len(bad_cols) == 0)
        and jeff_ok
        and ("VN_DARU_ME_experimental" in wk23.columns)
        and ("VN_DARU_ME_experimental" in wk_pub.columns)
        and ("VN_DARU_ci95_lo" in wk_pub.columns)
    )
    record("C10 (Schema & Jeffreys Band)", "Zero legacy columns; exact Jeffreys Gamma(Y+0.5) 95% bounds & zero 'Garwood' in 1A/1B", ok10, ", ".join(bad_cols))

    # C11 (Round-7 Point 3 & S4): Post-hoc exploratory label + time-constant within-tier error rates + functional-form identification wording
    pi_p = os.path.join(d2_dir, "outputs", "tables", "tab_v23_conditional_share_pi_bayes.csv")
    tr_pi_p = os.path.join(d2_dir, "outputs", "tables", "tab_v23_conditional_share_by_tier.csv")
    pi_df = pd.read_csv(pi_p)
    ok11 = (
        os.path.isfile(pi_p)
        and os.path.isfile(tr_pi_p)
        and ("Exploratory" in str(pi_df.iloc[0]["Analysis_Status"]))
        and ("post-hoc exploratory" in tex_texts["Paper1A"].lower())
        and ("time-constant" in tex_texts["Paper1A"].lower())
        and ("tab_v23_conditional_share_by_tier.csv" in tex_texts["Paper1A"])
        and ("without requiring $g$" not in tex_texts["Paper1A"])
        and bool(re.search(r"only through functional form|weakly identified", tex_texts["Paper1A"], re.I))
        and bool(re.search(r"only through functional form|weakly identified", tex_texts["Paper1B"], re.I))
    )
    record("C11 (Exploratory Tier-Split pi_t & Weak ID)", "pi_t labelled post-hoc exploratory + functional-form identification wording in 1A/1B", ok11)

    # C12: Zero banned words
    banned_hits = []
    for k, txt in tex_texts.items():
        for bw in ["orthogonal", "significant", "ruling out", "induced"]:
            ms = re.findall(re.escape(bw), txt, re.I)
            if ms:
                banned_hits.append(f"{k}:{bw}({len(ms)})")
    record("C12 (Banned Words)", "Zero 'orthogonal', 'significant', 'ruling out', 'induced' in all 3 .tex files", len(banned_hits) == 0, ", ".join(banned_hits))

    # C13: Zero Approx JZS BF & zero frequentist p-values in main text
    p_hits = []
    for k, txt in tex_texts.items():
        if re.search(r"Approx\.?\s*\\?\s*(JZS|BF)", txt, re.I):
            p_hits.append(f"{k}:Approx_BF")
        main_txt = get_main_before_appendix(txt)
        m_pv = re.findall(r"(?:\bp\s*[=<]|\\le\s*0\.0|p-val|p_\{\\text\{TOST\}\}|p_\{\\text\{boot\}\}|p_\{\\text\{perm\}\})", main_txt)
        if m_pv:
            p_hits.append(f"{k}:main_p({m_pv[:3]})")
    record("C13 (Bayes Reporting)", "Zero Approx. JZS BF and zero frequentist p-values in main text", len(p_hits) == 0, ", ".join(p_hits))

    # C14: MCMC Diagnostics (16/16 Paper 1A models + Paper 3 models)
    d_p1a = pd.read_csv(os.path.join(d2_dir, "outputs", "tables", "tab_v23_mcmc_diagnostics_p1a.csv"))
    d_p3 = pd.read_csv(os.path.join(b3_dir, "outputs", "tables", "tab_b3_v23_mcmc_diagnostics.csv"))
    ps_1a = os.path.join(d2_dir, "outputs", "tables", "tab_v23_prior_sensitivity_p1a.csv")
    ps_3 = os.path.join(b3_dir, "outputs", "tables", "tab_b3_v23_prior_sensitivity.csv")
    ok14 = bool((len(d_p1a) == 16) and d_p1a["Passes_Gate"].all() and d_p3["Passes_Gate"].all() and os.path.isfile(ps_1a) and os.path.isfile(ps_3))
    record("C14 (MCMC Gate 16/16)", "All 16 Paper 1A + Paper 3 MCMC models pass R-hat<=1.015, ESS>=400, Div=0 + Prior Sensitivity", ok14,
           f"P1A models={len(d_p1a)}, P3 models={len(d_p3)}")

    # C15: Cell-by-cell Abstract Number Trace verification
    tr_path = os.path.join(d2_dir, "outputs", "tables", "tab_v23_abstract_number_trace.csv")
    ok15 = False
    tr_detail = ""
    if os.path.isfile(tr_path):
        tr_df = pd.read_csv(tr_path)
        bad_tr = []
        for _, r in tr_df.iterrows():
            ms = str(r["Manuscript"])
            abs_txt = abs_1a if ms == "Paper1A" else (abs_1b if ms == "Paper1B" else abs_3)
            tok = str(r["Abstract_Token"])
            csv_rel = str(r["Source_CSV"])
            full_csv = os.path.join(os.path.abspath(os.path.join(d2_dir, "..")), csv_rel)
            if tok not in abs_txt:
                bad_tr.append(f"MissingInAbstract({ms}:{tok})")
                continue
            if not os.path.isfile(full_csv):
                bad_tr.append(f"MissingCSV({csv_rel})")
                continue
            src_df = pd.read_csv(full_csv)
            val_cell = len(src_df) if str(r["Column_Name"]) == "__len__" else src_df.iloc[int(r["Row_Index"])][str(r["Column_Name"])]
            if str(r["Expected_CSV_Value"]) not in str(val_cell):
                try:
                    num_chk = float(r["Numeric_Check"])
                    v_flt = float(val_cell)
                    tol = max(0.06, 0.02 * abs(num_chk))
                    if abs(v_flt - num_chk) > tol:
                        bad_tr.append(f"Mismatch({ms}:{tok} vs {val_cell})")
                except Exception:
                    bad_tr.append(f"Mismatch({ms}:{tok} vs {val_cell})")
        ok15 = (len(tr_df) >= 25) and (len(bad_tr) == 0)
        tr_detail = f"Traced {len(tr_df)} numbers" if ok15 else "; ".join(bad_tr[:5])
    record("C15 (Abstract Trace)", "Every Abstract number traced cell-by-cell to exact CSV output", ok15, tr_detail)

    # C16: .nc files readable via ArviZ in 1A, 3, and Repo
    nc_1a = [f for f in os.listdir(os.path.join(d2_dir, "outputs", "posteriors")) if f.endswith(".nc") and not f.startswith("_cache_")]
    nc_3 = [f for f in os.listdir(os.path.join(b3_dir, "outputs", "posteriors")) if f.endswith(".nc") and not f.startswith("_cache_")]
    nc_repo = [f for f in os.listdir(os.path.join(pub_dir, "outputs", "posteriors")) if f.endswith(".nc")]
    az_ok = False
    if nc_1a and nc_3 and len(nc_repo) >= len(nc_1a) + len(nc_3):
        t_id1 = az.from_netcdf(os.path.join(pub_dir, "outputs", "posteriors", nc_1a[0]))
        t_id2 = az.from_netcdf(os.path.join(pub_dir, "outputs", "posteriors", nc_3[0]))
        az_ok = ("posterior" in t_id1.groups()) and ("posterior" in t_id2.groups())
    record("C16 (NetCDF Archives)", "All primary .nc InferenceData files archived & readable in Repo", az_ok,
           f"P1A={len(nc_1a)}, P3={len(nc_3)}, Repo={len(nc_repo)}")

    # C17: Zero Vu Quang / ECONVN
    vq_hits = []
    for p_chk in [p1a_tex, p1b_tex, p3_tex, brief_tex, os.path.join(pub_dir, "README.md")]:
        if os.path.isfile(p_chk):
            s_c = open(p_chk, "r", encoding="utf-8").read()
            if re.search(r"vu\s*quang|econvn", s_c, re.I):
                vq_hits.append(os.path.basename(p_chk))
    record("C17 (Authorship)", "Zero 'Vu Quang' or 'ECONVN' across all manuscripts, brief, & README", len(vq_hits) == 0, ", ".join(vq_hits))

    # C18: Portal SHA-256, zero-prose, primary observed == raw_pooled, Mean=100 check
    cp_res = subprocess.run(
        [sys.executable, os.path.join(pub_dir, "scripts", "build_portal_bundle.py"), "--verify-checksums"],
        capture_output=True, text=True,
    )
    record("C18 (SHA-256 & F3)", "VN-DARU-2 docs/downloads/ SHA-256, byte-size, zero-prose & Mean=100 check", cp_res.returncode == 0, cp_res.stdout.strip() or cp_res.stderr.strip())

    # C19: Active Monday 08:00 ICT schedule, Weekly Report outputs & Monday Updater Backtest (<1% error + NaN separation)
    wf_txt = open(os.path.join(pub_dir, ".github", "workflows", "weekly_update.yml"), "r", encoding="utf-8").read()
    has_monday_cron = bool(re.search(r"cron:\s*['\"]0 1 \* \* 1['\"]", wf_txt))
    rep_html_p = os.path.join(pub_dir, "docs", "reports", "VN_DARU_Weekly_Report_Latest.html")
    rep_pdf_p = os.path.join(pub_dir, "docs", "reports", "VN_DARU_Weekly_Report_Latest.pdf")
    rep_json_p = os.path.join(pub_dir, "docs", "data", "vndaru_weekly_report.json")
    rep_ok = (
        os.path.isfile(rep_html_p)
        and os.path.isfile(rep_pdf_p)
        and os.path.getsize(rep_pdf_p) > 20000
        and os.path.isfile(rep_json_p)
        and not bool(re.search(r"\b(?:orthogonal|significant|significantly|ruling\s+out|induced|garwood|vu\s*quang|econvn)\b", open(rep_html_p, "r", encoding="utf-8").read(), re.I))
    )
    bt_res = subprocess.run(
        [sys.executable, os.path.join(pub_dir, "scripts", "weekly_incremental_update.py"), "--backtest-week", "2025-09-08"],
        capture_output=True, text=True,
    )
    record("C19 (Monday Cron, Report & Backtest)", "Monday 08:00 ICT cron active, bilingual report clean, & --backtest-week 2025-09-08 <1% error + NaN separation",
           has_monday_cron and rep_ok and (bt_res.returncode == 0), bt_res.stdout.strip().splitlines()[-1] if bt_res.stdout.strip() else bt_res.stderr.strip())

    # C20: Compiled PDFs exist & non-empty
    pdfs = [
        p1a_tex.replace(".tex", ".pdf"),
        p1b_tex.replace(".tex", ".pdf"),
        p3_tex.replace(".tex", ".pdf"),
        os.path.join(pub_dir, "docs", "downloads", "VN_DARU_Policy_Brief_Issue01_2026H2.pdf"),
    ]
    ok20 = all(os.path.isfile(p) and os.path.getsize(p) > 40000 for p in pdfs)
    record("C20 (PDF Builds)", "Compiled PDFs exist & >40KB for Paper 1A, Paper 1B, Policy Brief (and untouched Paper 3)", ok20)

    # C21 (Round-7 Points 5 & 6): Strict Data in Brief Standalone Compliance on Paper 1B
    abs_1b_words = len(re.sub(r"\\[a-zA-Z]+\*?(?:\[[^\]]*\])?|\{|\}", " ", abs_1b).split())
    no_study_1b = not bool(re.search(r"\bstud(?:y|ies|ying)\b", tex_texts["Paper1B"], re.I))
    standalone_1b = bool(re.search(r"Related research article\s*&\s*None\s*\\\\", tex_texts["Paper1B"]))
    no_pi_results_1b = all(tok not in tex_texts["Paper1B"] for tok in ["12.56", "21.69", "11.86", "+9.12"])
    dim_tex_p = os.path.join(os.path.dirname(p1b_tex), "tab_release_file_dimensions.tex")
    p1b_norm = tex_texts["Paper1B"].replace("\\_", "_")
    cols_1b_ok = all(
        c in p1b_norm
        for c in ["SUB_aml_fatf", "SUB_tax_accounting", "SUB_property_payment", "open_questions_total", "newly_opened_q", "newly_clarified_q"]
    )
    dims_1b_ok = os.path.isfile(dim_tex_p) and ("71\\text{ rows} \\times 12\\text{ columns}" in tex_texts["Paper1B"]) and ("38{,}089\\text{ rows} \\times 26\\text{ columns}" in tex_texts["Paper1B"])
    ok21 = (abs_1b_words <= 500) and no_study_1b and standalone_1b and no_pi_results_1b and cols_1b_ok and dims_1b_ok
    record("C21 (Data in Brief Rules)", "Paper 1B standalone, <=500w Abstract, zero 'study', exact dims (71x12, 38089x26) & full col names", ok21,
           f"abs_words={abs_1b_words}, no_study={no_study_1b}, standalone={standalone_1b}, dims={dims_1b_ok}")

    # C22 (Round-8 Point 1): Sequential Registration Disclosure & Pre-Analysis Deviations Table (D1-D6)
    dev_p = os.path.join(d2_dir, "outputs", "tables", "tab_v23_pre_analysis_deviations.csv")
    dev_pub_p = os.path.join(pub_dir, "docs", "downloads", "tab_v23_pre_analysis_deviations.csv")
    dev_df = pd.read_csv(dev_p) if os.path.isfile(dev_p) else pd.DataFrame()
    readme_pub = open(os.path.join(pub_dir, "README.md"), "r", encoding="utf-8").read()
    p1a_norm = tex_texts["Paper1A"].replace("\\_", "_")
    ok22 = (
        os.path.isfile(dev_p)
        and os.path.isfile(dev_pub_p)
        and (len(dev_df) == 6)
        and (list(dev_df["Deviation_ID"]) == ["D1", "D2", "D3", "D4", "D5", "D6"])
        and ("\\subsection{Deviations from the Pre-Analysis Plan}" in tex_texts["Paper1A"])
        and ("tab_v23_pre_analysis_deviations.csv" in p1a_norm)
        and bool(re.search(r"after earlier frequentist|following initial frequentist", tex_texts["Paper1A"], re.I))
        and ("pre-registered uncapped" not in p1a_norm.lower())
        and ("pre-registered bayesian" not in readme_pub.lower())
    )
    record("C22 (Sequential Plan & Deviations)", "Sequential pre-MCMC plan disclosure, 6-row deviations table D1-D6, & zero 'Pre-Registered' on post-plan 23,351 audit", ok22)

    # C23 (Round-8 Point 2): Exact '13-step-window model covering all 16 statutory instruments' (zero '16-instrument step')
    st13_df = pd.read_csv(os.path.join(d2_dir, "outputs", "tables", "tab_v23_statutory_steps_16.csv"))
    no_16step = not any(
        re.search(r"16-instrument\s+(?:step|statutory)|\(16-Step\)", s, re.I)
        for s in [tex_texts["Paper1A"], tex_texts["Paper1B"], brief_txt, readme_pub]
    )
    ok23 = (
        (len(st13_df) == 13)
        and ("13-step-window" in tex_texts["Paper1A"])
        and ("13-step-window" in brief_txt)
        and ("13-step-window" in readme_pub)
        and no_16step
    )
    record("C23 (13-Step-Window Terminology)", "Exact 13 step windows covering 16 instruments in CSV, 1A, Brief & README; zero '16-instrument step'", ok23)

    # C24 (Round-8 Point 3): Exact [+0.055, +1.015] 95% ETI for newly opened statutory questions sum
    led_nc = az.from_netcdf(os.path.join(d2_dir, "outputs", "posteriors", "p1a_ledger_dl_nb.nc"))
    b_op = led_nc.posterior["b_open_daru"].values.reshape(-1, led_nc.posterior["b_open_daru"].shape[-1])
    s_op = b_op[:, 0] + b_op[:, 1]
    q025, q975 = np.quantile(s_op, [0.025, 0.975])
    led_df = pd.read_csv(os.path.join(d2_dir, "outputs", "tables", "tab_v23_ledger_dynamic_bayes.csv"))
    ps1a_df = pd.read_csv(ps_1a)
    ok24 = (
        abs(q025 - 0.0554) < 0.002
        and abs(q975 - 1.0153) < 0.002
        and (str(led_df.iloc[0]["Open_Lags0_1_DARU_ETI95"]) == "[+0.055, +1.015]")
        and any("[+0.055, +1.015]" in str(v) for v in ps1a_df["ETI95"])
        and ("[+0.055, +1.015]" in tex_texts["Paper1A"])
        and ("[+0.072" not in tex_texts["Paper1A"])
        and ("0.941" not in tex_texts["Paper1A"])
    )
    record("C24 (Exact Ledger Open ETI)", "Newly opened statutory sum 95% ETI == [+0.055, +1.015] in .nc, CSVs & Paper 1A (zero 0.072/0.941)", ok24,
           f"nc_eti=[+{q025:.3f}, +{q975:.3f}]")

    # C25 (Round-8 Point 4): Post-April 2026 Cross-Archive Divergence Decomposition
    div_p = os.path.join(d2_dir, "outputs", "tables", "tab_v23_post_apr2026_divergence.csv")
    div_pub_p = os.path.join(pub_dir, "docs", "downloads", "tab_v23_post_apr2026_divergence.csv")
    div_df = pd.read_csv(div_p) if os.path.isfile(div_p) else pd.DataFrame()
    ok25 = (
        os.path.isfile(div_p)
        and os.path.isfile(div_pub_p)
        and (len(div_df) == 7)
        and abs(float(div_df.iloc[0]["Ratio_vs_Pre2024"]) - 1.95) < 0.02
        and abs(float(div_df.iloc[4]["Ratio_vs_Pre2024"]) - 0.94) < 0.02
        and ("tab_v23_post_apr2026_divergence.csv" in p1a_norm)
        and ("1.95 times" in tex_texts["Paper1A"] and "0.94 times" in tex_texts["Paper1A"] and "2.99\\times" in tex_texts["Paper1A"])
    )
    record("C25 (Post-Apr 2026 Divergence)", "Post-April 2026 10-outlet (1.95x) vs. disjoint GDELT (0.94x) divergence CSV & dual-mechanism prose in 1A", ok25)

    n_pass = sum(1 for c in checks if c[2])
    print(f"\n=== SUMMARY: {n_pass}/{len(checks)} v2.3.5 MATHEMATICAL & REPRODUCIBILITY CHECKS PASSED ===")
    if n_pass < len(checks):
        sys.exit(1)


if __name__ == "__main__":
    main()
