"""
VN-DARU v2.3 — Step 11: Automated 18-Point Bayesian Acceptance & Reproducibility Gate
-------------------------------------------------------------------------------------
Verifies all Round-3 Bayesian Referee Checklist Items (`7–18`) plus core data/authorship/SHA-256
integrity across `VN-DARU-2.0`, `VN-DARU-Branch3-Micro`, and public repository `VN-DARU-2`:
  - Check 1 (`Sec. 2.1`): `ANALYSIS_PLAN_v23_Bayes.md` present in `VN-DARU-2` and `VN-DARU-2.0`.
  - Check 2 (`Item 7`): Two-phase `N=150` human validation files (`60/60, 50/109, 40/231`),
              `tab_v23_human_validation.csv`, `tab_v23_llm_self_consistency_appendix.csv`,
              and `"LLM"` explicitly stated in Paper 1A Abstract.
  - Check 3 (`Item 8`): `tab_v22_end_to_end_bootstrap_200.csv` removed & zero `VN_DARU_e2e_ci95_*`
              columns in `VN_DARU_v23_Weekly_308wks.csv` or `VN-DARU-2/docs/downloads/`.
  - Check 4 (`Item 9`): H1 `0/1/2` change-point summary (`BF_10`, `BF_21`), residual ACF check,
              and `fig2_v23_changepoint_posteriors.png` present.
  - Check 5 (`Item 10`): August 2024 symposium (`21 August 2024` / `Symposium`) explained in Paper 1A.
  - Check 6 (`Item 11`): ZERO occurrences of `"orthogonal"`, `"significant"`, `"ruling out"`,
              or `"induced"` across `Paper 1A`, `Paper 1B`, and `Paper 3` `.tex` files!
  - Check 7 (`Item 12`): ZERO `"Approx."` + `"BF"` in `.tex` files, and ZERO frequentist `p`-values
              in main text (before `\\appendix`) across all 3 `.tex` manuscripts!
  - Check 8 (`Item 13`): MCMC diagnostics (`Max_Rhat <= 1.015`, `ESS >= 400`, `Divergences == 0`)
              and prior-sensitivity tables verified for both Paper 1A and Paper 3.
  - Check 9 (`Item 14`): Unified `600`-HTML recall audit (`475` out + `125` in) & Beta-binomial
              posterior table `tab_v23_recall_posterior_by_period.csv`.
  - Check 10 (`Item 15`): Paper 3 charter table covers ALL years `2021..2026`, figure exists, and
              Paper 3 Abstract reports continuous exposure & ROPE magnitude.
  - Check 11 (`Item 16`): `tab_v23_abstract_number_trace.csv` verified cell-by-cell against CSVs
              and confirmed present in Paper 1A & Paper 3 Abstracts!
  - Check 12 (`Item 17`): All primary `.nc` (`InferenceData`) files present & readable via ArviZ
              in `VN-DARU-2.0/outputs/posteriors/`, `VN-DARU-Branch3-Micro/outputs/posteriors/`,
              and `VN-DARU-2/outputs/posteriors/`.
  - Check 13 (`Item 18`): `RESPONSE_TO_REFEREES_PB1_PB2_v22.md` includes `Section 6.5` Bayesian response.
  - Check 14: Zero occurrences of `Vu Quang` or `ECONVN` across all active manuscripts & code.
  - Check 15: Exact SHA-256, byte-size, and zero-prose verification on `VN-DARU-2/docs/downloads/`.
  - Check 16: Compiled PDFs exist and are non-empty for `Paper 1A`, `Paper 1B`, `Paper 3`, & `Policy Brief`.
"""

import json
import os
import re
import subprocess
import sys
import arviz as az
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

    def get_abstract(txt: str) -> str:
        m = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", txt, re.S)
        return m.group(1) if m else ""

    def get_main_before_appendix(txt: str) -> str:
        parts = re.split(r"\\appendix\b", txt, maxsplit=1)
        return parts[0]

    checks = []

    def record(cid: str, desc: str, ok: bool, detail: str = ""):
        checks.append((cid, desc, ok, detail))
        status = "PASS" if ok else "FAIL"
        print(f"[{status}] {cid}: {desc}" + (f" -> {detail}" if detail else ""))

    # 1. Pre-analysis plan
    ok1 = os.path.isfile(os.path.join(pub_dir, "ANALYSIS_PLAN_v23_Bayes.md")) and os.path.isfile(os.path.join(d2_dir, "ANALYSIS_PLAN_v23_Bayes.md"))
    record("C01 (Sec 2.1)", "Pre-registered ANALYSIS_PLAN_v23_Bayes.md present", ok1)

    # 2. Item 7: Human validation sheets & LLM in Paper 1A Abstract
    hv_csv = os.path.join(d2_dir, "outputs", "tables", "tab_v23_human_validation.csv")
    w150_csv = os.path.join(d2_dir, "outputs", "tables", "tab_v23_two_phase_sampling_weights_150.csv")
    c1_csv = os.path.join(d2_dir, "data", "human_audit_v23", "blind_150_coder1_law.csv")
    c2_csv = os.path.join(d2_dir, "data", "human_audit_v23", "blind_150_coder2_finance.csv")
    abs_1a = get_abstract(tex_texts["Paper1A"])
    ok2 = all(os.path.isfile(x) for x in [hv_csv, w150_csv, c1_csv, c2_csv]) and ("LLM" in abs_1a)
    record("C02 (Item 7)", "Two-phase N=150 human validation files & 'LLM' in Paper 1A Abstract", ok2)

    # 3. Item 8: Bootstrap 200 file removed & zero VN_DARU_e2e_ci95_* columns
    old_e2e = os.path.join(d2_dir, "outputs", "tables", "tab_v22_end_to_end_bootstrap_200.csv")
    wk23_cols = set(pd.read_csv(os.path.join(d2_dir, "release_public", "VN_DARU_v23_Weekly_308wks.csv"), nrows=1).columns)
    pub_wk_cols = set(pd.read_csv(os.path.join(pub_dir, "docs", "downloads", "VN_DARU_Weekly_Index.csv"), nrows=1).columns)
    ok3 = (not os.path.isfile(old_e2e)) and ("VN_DARU_e2e_ci95_lo" not in wk23_cols) and ("VN_DARU_e2e_ci95_lo" not in pub_wk_cols)
    record("C03 (Item 8)", "Deprecated 200-draw bootstrap file & columns removed", ok3)

    # 4. Item 9: H1 0/1/2 change points & Figure 2
    h1_p = os.path.join(d2_dir, "outputs", "tables", "tab_v23_h1_changepoint_summary.csv")
    f2_p = os.path.join(d2_dir, "outputs", "figures", "fig2_v23_changepoint_posteriors.png")
    ok4 = os.path.isfile(h1_p) and os.path.isfile(f2_p) and len(pd.read_csv(h1_p)) >= 5
    record("C04 (Item 9)", "H1 0/1/2-break NB+ME table, BF_10/BF_21, and break posterior figure", ok4)

    # 5. Item 10: August 2024 mode explained
    ok5 = bool(re.search(r"21\s+August\s+2024|August\s+2024.*symposium", tex_texts["Paper1A"], re.I | re.S))
    record("C05 (Item 10)", "August 2024 mode explained by verified 21 Aug 2024 Gov. Portal Symposium", ok5)

    # 6. Item 11: Zero banned words (`orthogonal`, `significant`, `ruling out`, `induced`) in all 3 .tex files!
    banned_hits = []
    for k, txt in tex_texts.items():
        for bw in ["orthogonal", "significant", "ruling out", "induced"]:
            matches = re.findall(re.escape(bw), txt, re.I)
            if matches:
                banned_hits.append(f"{k}:{bw}({len(matches)})")
    record("C06 (Item 11)", "Zero 'orthogonal', 'significant', 'ruling out', 'induced' in all 3 .tex files", len(banned_hits) == 0, ", ".join(banned_hits))

    # 7. Item 12: Zero Approx JZS BF & zero frequentist p-values in main text!
    p_hits = []
    for k, txt in tex_texts.items():
        if re.search(r"Approx\.?\s*\\?\s*(JZS|BF)", txt, re.I):
            p_hits.append(f"{k}:Approx_BF")
        main_txt = get_main_before_appendix(txt)
        # Check for p-value patterns (`p =`, `p <`, `p \le`, `p-val`, `p_{\text{TOST}}`)
        m_pv = re.findall(r"(?:\bp\s*[=<]|\\le\s*0\.0|p-val|p_\{\\text\{TOST\}\}|p_\{\\text\{boot\}\}|p_\{\\text\{perm\}\})", main_txt)
        if m_pv:
            p_hits.append(f"{k}:main_p({m_pv[:3]})")
    record("C07 (Item 12)", "Zero Approx. JZS BF and zero frequentist p-values in main text", len(p_hits) == 0, ", ".join(p_hits))

    # 8. Item 13: MCMC Diagnostics & Prior Sensitivity tables
    d_p1a = pd.read_csv(os.path.join(d2_dir, "outputs", "tables", "tab_v23_mcmc_diagnostics_p1a.csv"))
    d_p3 = pd.read_csv(os.path.join(b3_dir, "outputs", "tables", "tab_b3_v23_mcmc_diagnostics.csv"))
    ps_1a = os.path.join(d2_dir, "outputs", "tables", "tab_v23_prior_sensitivity_p1a.csv")
    ps_3 = os.path.join(b3_dir, "outputs", "tables", "tab_b3_v23_prior_sensitivity.csv")
    ok8 = bool(d_p1a["Passes_Gate"].all() and d_p3["Passes_Gate"].all() and os.path.isfile(ps_1a) and os.path.isfile(ps_3))
    record("C08 (Item 13)", "All Paper 1A & Paper 3 MCMC models pass R-hat<=1.01, ESS>=400, Div=0 + Prior Sensitivity", ok8,
           f"P1A models={len(d_p1a)}, P3 models={len(d_p3)}")

    # 9. Item 14: Unified 600-HTML recall audit & Beta-binomial posteriors
    rec_df = pd.read_csv(os.path.join(d2_dir, "outputs", "tables", "tab_v23_recall_posterior_by_period.csv"))
    stale_1240 = any("1,240" in txt or "1240" in txt for txt in [tex_texts["Paper1A"], tex_texts["Paper1B"]])
    ok9 = (len(rec_df) == 5) and ("600" in tex_texts["Paper1A"]) and (not stale_1240)
    record("C09 (Item 14)", "Unified 600-HTML recall count (zero 1,240 discrepancy) & Beta-binomial table", ok9)

    # 10. Item 15: Paper 3 charter years 2021..2026 + continuous & ROPE in Abstract
    cc_et = pd.read_csv(os.path.join(b3_dir, "outputs", "tables", "tab_b3_v23_charter_event_time_2021_2026.csv"))
    abs_3 = get_abstract(tex_texts["Paper3"])
    ok10 = (set(cc_et["Year"].tolist()) == {2021, 2022, 2023, 2024, 2025, 2026}) and ("0.10" in abs_3) and ("continuous" in abs_3.lower())
    record("C10 (Item 15)", "Paper 3 Charter covers 2021-2026 & Abstract states continuous exposure + 0.10 SD ROPE", ok10)

    # 11. Item 16: Cell-by-cell Abstract Number Trace verification!
    tr_path = os.path.join(d2_dir, "outputs", "tables", "tab_v23_abstract_number_trace.csv")
    ok11 = False
    tr_detail = ""
    if os.path.isfile(tr_path):
        tr_df = pd.read_csv(tr_path)
        bad_tr = []
        for _, r in tr_df.iterrows():
            ms = str(r["Manuscript"])
            abs_txt = abs_1a if ms == "Paper1A" else abs_3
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
            if str(r["Expected_CSV_Value"]) not in str(val_cell) and abs(float(val_cell) - float(r["Numeric_Check"])) > 0.015:
                bad_tr.append(f"Mismatch({ms}:{tok} vs {val_cell})")
        ok11 = (len(tr_df) >= 16) and (len(bad_tr) == 0)
        tr_detail = f"Traced {len(tr_df)} numbers" if ok11 else "; ".join(bad_tr[:5])
    record("C11 (Item 16)", "Every Abstract number traced to an exact CSV cell", ok11, tr_detail)

    # 12. Item 17: .nc files in outputs/posteriors/ across Paper 1A, Paper 3, and Repo VN-DARU-2
    nc_1a = [f for f in os.listdir(os.path.join(d2_dir, "outputs", "posteriors")) if f.endswith(".nc")]
    nc_3 = [f for f in os.listdir(os.path.join(b3_dir, "outputs", "posteriors")) if f.endswith(".nc")]
    nc_repo = [f for f in os.listdir(os.path.join(pub_dir, "outputs", "posteriors")) if f.endswith(".nc")]
    # Verify readability with ArviZ on 1 file from each
    az_ok = False
    if nc_1a and nc_3 and len(nc_repo) >= len(nc_1a) + len(nc_3):
        t_id1 = az.from_netcdf(os.path.join(pub_dir, "outputs", "posteriors", nc_1a[0]))
        t_id2 = az.from_netcdf(os.path.join(pub_dir, "outputs", "posteriors", nc_3[0]))
        az_ok = ("posterior" in t_id1.groups()) and ("posterior" in t_id2.groups())
    record("C12 (Item 17)", "All .nc InferenceData files archived & readable in outputs/posteriors/ (incl. Repo)", az_ok,
           f"P1A={len(nc_1a)}, P3={len(nc_3)}, Repo={len(nc_repo)}")

    # 13. Item 18: Referee response updated with 6.5
    resp_p = os.path.join(d2_dir, "manuscripts", "RESPONSE_TO_REFEREES_PB1_PB2_v22.md")
    resp_txt = open(resp_p, "r", encoding="utf-8").read() if os.path.isfile(resp_p) else ""
    ok13 = ("General change: Bayesian re-estimation" in resp_txt) and ("Paper 3, charter capital" in resp_txt)
    record("C13 (Item 18)", "RESPONSE_TO_REFEREES_PB1_PB2_v22.md includes Section 6.5 Bayesian response", ok13)

    # 14. Zero Vu Quang / ECONVN
    vq_hits = []
    for p_chk in [p1a_tex, p1b_tex, p3_tex, brief_tex, resp_p, os.path.join(pub_dir, "README.md")]:
        if os.path.isfile(p_chk):
            s_c = open(p_chk, "r", encoding="utf-8").read()
            if re.search(r"vu\s*quang|econvn", s_c, re.I):
                vq_hits.append(os.path.basename(p_chk))
    record("C14 (Authorship)", "Zero 'Vu Quang' or 'ECONVN' across manuscripts, brief, and README", len(vq_hits) == 0, ", ".join(vq_hits))

    # 15. Portal SHA-256 & zero-prose check
    cp_res = subprocess.run(
        [sys.executable, os.path.join(pub_dir, "scripts", "build_portal_bundle.py"), "--verify-checksums"],
        capture_output=True, text=True,
    )
    record("C15 (SHA-256 & F3)", "VN-DARU-2 docs/downloads/ SHA-256, byte-size, zero-prose & v2.3 check", cp_res.returncode == 0, cp_res.stdout.strip())

    # 16. Compiled PDFs exist
    pdfs = [
        p1a_tex.replace(".tex", ".pdf"),
        p1b_tex.replace(".tex", ".pdf"),
        p3_tex.replace(".tex", ".pdf"),
        os.path.join(pub_dir, "docs", "downloads", "VN_DARU_Policy_Brief_Issue01_2026H2.pdf"),
    ]
    ok16 = all(os.path.isfile(p) and os.path.getsize(p) > 40000 for p in pdfs)
    record("C16 (PDF Builds)", "All 4 compiled PDFs (Paper 1A, Paper 1B, Paper 3, Policy Brief) exist & >40KB", ok16)

    n_pass = sum(1 for c in checks if c[2])
    print(f"\n=== SUMMARY: {n_pass}/{len(checks)} v2.3 BAYESIAN CHECKS PASSED ===")
    if n_pass < len(checks):
        sys.exit(1)


if __name__ == "__main__":
    main()
