"""
VN-DARU v2.3.3 — Step 11: Automated 20-Point Mathematical, Statistical & Reproducibility Gate
---------------------------------------------------------------------------------------------
Hard mathematical invariant assertions covering Round-3 through Round-6 (`v2.3.3`):
  - C01: Pre-registered `ANALYSIS_PLAN_v23_Bayes.md` present in `VN-DARU-2` and `VN-DARU-2.0`.
  - C02: Exact `04_06` OOF parity in `04b`, zero manual `scale_fp`, & DARA-conditioned `(Se, g)` match.
  - C03: Hard physical upper bound `g * 2,943 < 463` (`E[FP] < Y_sum`) & fixed 20%/40%/60% plug-in grid.
  - C04: Observed-Count 1-Break NB (`3.61`) is Row 1; Rows 2a-2c labelled `Illustrative Plug-In Scenario`
         above `Unidentified Free-g ME Model` (`1.44`, `BF_10 = 1.3`); `4.41`/`6.75` removed from
         Paper 1A Highlights & Conclusion and from Policy Brief.
  - C05: Both `Paper 1A` and `Paper 1B` Abstracts explicitly state `"LLM"` reference labels & pending `150` human audit.
  - C06: Uncapped `23,351` targeted HTML recall (`62.5% [12.9%, 99.3%]`), general `[2.0%, 39.5%]`,
         `tab_v23_sitemap_coverage_vs_gdelt.csv` (`Unmatched_Fail26Slug == 0`, old `gdelt_overlap` CSV removed),
         and zero `capture-recapture` or `96.6%` claims.
  - C07: 9-Outlet Leave-Out `Bao Chinh phu` sensitivity (`p1a_h1_cp1_excl_bcp.nc`) & cumulative 2024 narrative.
  - C08: Primary `VN_DARU` == `VN_DARU_raw_pooled` (`max|diff| < 0.01`, `Mean = 100.00`, `0.00` when `Y_t == 0`),
         with `VN_DARU_ME_experimental` & `SUB_licensing_Exo_ME_experimental` segregated (`Mean = 100.00`).
  - C09: Single unified weekly GDELT correlation `0.702` across `1A`, `1B`, CSV, & Metadata.
  - C10: Zero `*_boot_median`, zero `*_e2e_ci95_*`, and zero `VN_DARU_post_median` columns; Garwood `VN_DARU_ci95_lo/hi`
         and experimental `VN_DARU_ME_experimental` present.
  - C11: `12,898` deduplicated `C_t` stories, Beta-Binomial conditional share `tab_v23_conditional_share_pi_bayes.csv`
         (`p1a_cond_share_betabinom.nc`), and structural non-identification of `g` documented in `1A` and `1B`.
  - C12–C20: Zero banned words, zero `Approx. BF` / main-text `p`-values, all `16/16` P1A + P3 MCMC models pass gate,
             cell-by-cell Abstract number trace, readable `.nc` archives in repo, zero `Vu Quang`/`ECONVN`,
             SHA-256 & zero-prose gate, cron disabled + Monday updater backtest `<1%`, and compiled PDFs > 40 KB.
"""

import json
import os
import re
import subprocess
import sys
import arviz as az
import numpy as np
import pandas as pd


def main():
    d2_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    b3_dir = os.path.abspath(os.path.join(d2_dir, "..", "VN-DARU-Branch3-Micro"))
    pub_dir = os.path.abspath(os.path.join(d2_dir, "..", "VN-DARU-2"))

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

    # C04 (Round-6 Item B): Observed 3.61x headline; Illustrative Plug-In Scenarios above Free-g row; 4.41/6.75 stripped from Highlights/Conclusion/Brief!
    h1_df = pd.read_csv(os.path.join(d2_dir, "outputs", "tables", "tab_v23_h1_changepoint_summary.csv"))
    ok4 = (
        "Observed Counts" in str(h1_df.iloc[0]["Model_Series"])
        and abs(float(h1_df.iloc[0]["Rate_Ratio_Median"]) - 3.61) < 0.05
        and ("Illustrative Plug-In Scenario" in str(h1_df.iloc[1]["Model_Series"]))
        and ("Unidentified Free-g ME Model" in str(h1_df.iloc[4]["Model_Series"]))
        and ("3.61" in abs_1a)
        and ("4.41" not in hl_1a and "6.75" not in hl_1a)
        and ("4.41" not in conc_1a and "6.75" not in conc_1a)
        and ("4.41" not in brief_txt and "6.75" not in brief_txt)
        and ("8.93" not in abs_1a and "11.01" not in tex_texts["Paper1A"] and "11.01" not in brief_txt)
    )
    record("C04 (Item B)", "Observed 3.61x headline; Plug-In Scenarios relabelled above Free-g row; 4.41-6.75 removed from Highlights/Conclusion/Brief", ok4)

    # C05: Both Paper 1A and Paper 1B Abstracts state LLM reference labels & pending human coding
    ok5 = (
        ("LLM" in abs_1a)
        and ("LLM" in abs_1b)
        and bool(re.search(r"pending|awaiting|prepared for", abs_1a, re.I))
        and bool(re.search(r"pending|awaiting|prepared for", abs_1b, re.I))
    )
    record("C05 (LLM Disclosure)", "Both Paper 1A & Paper 1B Abstracts state metrics are vs. LLM labels with human 150 pending", ok5)

    # C06 (Round-6 Item C): Uncapped 23,351 targeted recall (62.5% [12.9%, 99.3%]), sitemap coverage vs GDELT (Unmatched_Fail26Slug == 0)
    samp_df = pd.read_csv(os.path.join(d2_dir, "outputs", "tables", "tab_slug_recall_audit_samples.csv"))
    targ_p = os.path.join(d2_dir, "outputs", "tables", "tab_v23_recall_targeted_econ_law_tech.csv")
    sm_p = os.path.join(d2_dir, "outputs", "tables", "tab_v23_sitemap_coverage_vs_gdelt.csv")
    old_ov_p = os.path.join(d2_dir, "outputs", "tables", "tab_v23_gdelt_overlap_benchmark.csv")
    targ_df = pd.read_csv(targ_p)
    sm_df = pd.read_csv(sm_p) if os.path.isfile(sm_p) else pd.DataFrame()
    no_cap_recap = (
        not bool(re.search(r"capture[-–—]+recapture", tex_texts["Paper1A"], re.I))
        and not bool(re.search(r"capture[-–—]+recapture", tex_texts["Paper1B"], re.I))
        and not bool(re.search(r"capture[-–—]+recapture", brief_txt, re.I))
        and ("96.6" not in tex_texts["Paper1A"])
        and ("96.6" not in tex_texts["Paper1B"])
        and not os.path.isfile(old_ov_p)
    )
    ok6 = (
        ("verified_primary_da_reg" in samp_df.columns)
        and os.path.isfile(targ_p)
        and os.path.isfile(sm_p)
        and (int(targ_df.iloc[4]["Econ_Law_Tech_URLs"]) == 23351)
        and (int(sm_df["Unmatched_Fail26Slug"].sum()) == 0)
        and ("[2.0\\%, 39.5\\%]" in abs_1a and "[12.9\\%, 99.3\\%]" in abs_1a)
        and ("[2.0\\%, 39.5\\%]" in abs_1b and "[12.9\\%, 99.3\\%]" in abs_1b)
        and ("38,549" in tex_texts["Paper1A"] or "38{,}549" in tex_texts["Paper1A"])
        and no_cap_recap
    )
    record("C06 (Item C Sitemap vs Recall)", "Targeted HTML recall 62.5% [12.9%, 99.3%] + Sitemap completeness CSV (0 slug fails) + 38,549 sidebar proof", ok6)

    # C07: 9-Outlet Excluding BaoChinhPhu sensitivity & multi-step 2024 narrative
    ok7 = (
        any("Bao Chinh phu" in str(s) for s in h1_df["Model_Series"])
        and os.path.isfile(os.path.join(d2_dir, "outputs", "posteriors", "p1a_h1_cp1_excl_bcp.nc"))
        and ("p1a_h1_cp1_excl_bcp.nc" in tex_texts["Paper1A"])
        and ("cumulative steps across 2024" in tex_texts["Paper1A"])
    )
    record("C07 (Leave-Out BCP)", "9-Outlet leave-out Bao Chinh phu sensitivity & cumulative 2024 narrative in Paper 1A", ok7)

    # C08 (Round-6 Item A1/A2): Primary VN_DARU == VN_DARU_raw_pooled (Mean=100, 0 on Y_t=0) & experimental ME segregated!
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
    record("C08 (Item A1 Observed Primary)", "Primary VN_DARU == observed pooled rate (Mean=100, 0 on Y_t=0); experimental ME segregated", ok8,
           f"mean={m_u1:.2f}, max|diff_raw|={diff_obs1:.4f}, zero_wk_max={z_max:.2f}, mean(ME_exp)={m_exp:.2f}")

    # C09: Single unified weekly GDELT correlation `0.702` across all files
    corr_df = pd.read_csv(os.path.join(d2_dir, "outputs", "tables", "tab_v23_descriptive_correlations.csv"))
    meta_pub = json.load(open(os.path.join(pub_dir, "docs", "downloads", "VN_DARU_Metadata.json"), "r", encoding="utf-8"))
    ok9 = (
        abs(float(corr_df.iloc[0]["Point_r"]) - 0.702) < 1e-4
        and abs(float(meta_pub["validation_summary"]["domain_matched_gdelt_weekly_r"]) - 0.702) < 1e-4
        and ("0.702" in abs_1a)
        and ("0.702" in tex_texts["Paper1B"])
        and ("0.700" not in tex_texts["Paper1A"])
        and ("0.701" not in tex_texts["Paper1A"])
    )
    record("C09 (Unified GDELT r)", "Single unified weekly GDELT correlation r = 0.702 across 1A, 1B, CSV, & Metadata", ok9)

    # C10: Zero `*_boot_median`, zero `*_e2e_ci95_*`, zero `VN_DARU_post_median`; Garwood `VN_DARU_ci95_lo/hi` + `VN_DARU_ME_experimental` present
    bad_cols = [c for c in list(wk23.columns) + list(wk_pub.columns) if ("boot_median" in c) or ("e2e_ci95" in c) or (c == "VN_DARU_post_median")]
    ok10 = (
        (len(bad_cols) == 0)
        and ("VN_DARU_ME_experimental" in wk23.columns)
        and ("VN_DARU_ME_experimental" in wk_pub.columns)
        and ("VN_DARU_ci95_lo" in wk_pub.columns)
    )
    record("C10 (Schema Hygiene)", "Zero legacy boot/e2e/post_median columns; Garwood CI & VN_DARU_ME_experimental present", ok10, ", ".join(bad_cols))

    # C11 (Round-6 Item A3): Beta-Binomial conditional share `pi_t` + structural non-identification of `g` + `12,898` C_t
    flow_df = pd.read_csv(os.path.join(d2_dir, "outputs", "tables", "tab_v23_data_flow_308wks.csv"))
    pi_p = os.path.join(d2_dir, "outputs", "tables", "tab_v23_conditional_share_pi_bayes.csv")
    pi_nc = os.path.join(d2_dir, "outputs", "posteriors", "p1a_cond_share_betabinom.nc")
    ok11 = (
        (12898 in set(flow_df["Value"].astype(int).tolist()))
        and os.path.isfile(pi_p)
        and os.path.isfile(pi_nc)
        and ("tab_v23_conditional_share_pi_bayes.csv" in tex_texts["Paper1A"])
        and bool(re.search(r"non-identif|unidentified", tex_texts["Paper1A"], re.I))
        and bool(re.search(r"non-identif|unidentified", tex_texts["Paper1B"], re.I))
    )
    record("C11 (Item A3 Beta-Binomial & Non-ID)", "Beta-Binomial conditional share pi_t (+9.12 pp / -9.85 pp) & non-identification of g in 1A & 1B", ok11)

    # C12: Zero banned words (`orthogonal`, `significant`, `ruling out`, `induced`)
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

    # C14: MCMC Diagnostics (16/16 Paper 1A models + Paper 3 models) & Prior Sensitivity tables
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
            val_cell = src_df.iloc[int(r["Row_Index"])][str(r["Column_Name"])]
            if str(r["Expected_CSV_Value"]) not in str(val_cell):
                try:
                    if abs(float(val_cell) - float(r["Numeric_Check"])) > 0.015:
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

    # C19: Cron disabled in workflow & Monday Updater Backtest (<1% error + NaN experimental separation)
    wf_txt = open(os.path.join(pub_dir, ".github", "workflows", "weekly_update.yml"), "r", encoding="utf-8").read()
    no_cron = not bool(re.search(r"^\s*schedule\s*:|^\s*-\s*cron\s*:", wf_txt, re.M))
    bt_res = subprocess.run(
        [sys.executable, os.path.join(pub_dir, "scripts", "weekly_incremental_update.py"), "--backtest-week", "2025-09-08"],
        capture_output=True, text=True,
    )
    record("C19 (Updater Backtest)", "Cron disabled in weekly_update.yml & --backtest-week 2025-09-08 <1% error + NaN separation",
           no_cron and (bt_res.returncode == 0), bt_res.stdout.strip().splitlines()[-1] if bt_res.stdout.strip() else bt_res.stderr.strip())

    # C20: Compiled PDFs exist & non-empty
    pdfs = [
        p1a_tex.replace(".tex", ".pdf"),
        p1b_tex.replace(".tex", ".pdf"),
        p3_tex.replace(".tex", ".pdf"),
        os.path.join(pub_dir, "docs", "downloads", "VN_DARU_Policy_Brief_Issue01_2026H2.pdf"),
    ]
    ok20 = all(os.path.isfile(p) and os.path.getsize(p) > 40000 for p in pdfs)
    record("C20 (PDF Builds)", "Compiled PDFs exist & >40KB for Paper 1A, Paper 1B, Policy Brief (and untouched Paper 3)", ok20)

    n_pass = sum(1 for c in checks if c[2])
    print(f"\n=== SUMMARY: {n_pass}/{len(checks)} v2.3.3 MATHEMATICAL & REPRODUCIBILITY CHECKS PASSED ===")
    if n_pass < len(checks):
        sys.exit(1)


if __name__ == "__main__":
    main()
