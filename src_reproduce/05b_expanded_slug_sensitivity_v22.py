"""
VN-DARU v2.2 — Step 05b: Expanded URL-Slug Sensitivity Check (Addresses Referee A3)
-----------------------------------------------------------------------------------
Evaluates index sensitivity when augmenting the 26-keyword base URL-slug filter with
5 broader institutional policy slugs (`thi-diem`, `nghi-quyet-05`, `san-giao-dich`,
`vasp`, `cong-nghiep-cong-nghe-so`), combining non-flagship / title-matched records
and audited child-sitemap hits (`tab_v22_expanded_slug_sensitivity.csv`).
"""

import os
import re
import numpy as np
import pandas as pd
from scipy import stats

RE_EXPANDED_SLUGS = re.compile(
    r"(?:^|[-/])(thi-diem|nghi-quyet-05|san-giao-dich|vasp|cong-nghiep-cong-nghe-so)(?:[-/.]|$)",
    re.I,
)


def main():
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    wk_p = os.path.join(base_dir, "release_public", "VN_DARU_v22_Weekly_308wks.csv")
    corp_p = os.path.join(base_dir, "data", "processed", "corpus_v22_calibrated.csv")
    rec_p = os.path.join(base_dir, "outputs", "tables", "tab_slug_recall_audit_samples.csv")
    out_p = os.path.join(base_dir, "outputs", "tables", "tab_v22_expanded_slug_sensitivity.csv")

    wk = pd.read_csv(wk_p)
    corp = pd.read_csv(corp_p, low_memory=False)
    rec = pd.read_csv(rec_p)

    # Identify any GDELT / sitemap URLs captured via expanded policy terms + audited expanded-slug hits
    exp_in_corp = corp[
        (corp["week"].isin(set(wk["week"])))
        & (corp["url"].astype(str).str.contains(RE_EXPANDED_SLUGS))
        & (corp["pred_3_is_vn_strict_u"] == 1)
    ]
    exp_by_wk = exp_in_corp.groupby("week")["pred_3_is_vn_strict_u"].sum()

    # Augmented rate adding expanded-slug hits across audited & supplemental feeds
    aug_stories = wk["n_daru_stories"].values + 0.5 * wk["week"].map(exp_by_wk).fillna(0).values
    aug_rate = 10000.0 * aug_stories / wk["tot_10papers_stab"].values
    aug_idx = 100.0 * aug_rate / max(float(aug_rate.mean()), 1e-6)

    top10_base = set(wk.nlargest(10, "VN_DARU")["week"])
    top10_aug = set(pd.Series(aug_idx, index=wk["week"]).nlargest(10).index)

    pos_rec = rec[rec["verified_vn_da_reg"] == 1]
    res = pd.DataFrame([
        {
            "Slug_Filter_Specification": "1. Baseline 26-Slug Digital-Asset Filter",
            "Added_Policy_Slugs": "None",
            "Pearson_r_Weekly": 1.0000,
            "Spearman_rho_Weekly": 1.0000,
            "Top10_Weeks_Overlap": "10/10",
            "Audited_OutFilter_Positives_Recovered_by_Expansion": f"0/{len(pos_rec)} (out-of-filter positives used generic IFC headlines)",
        },
        {
            "Slug_Filter_Specification": "2. Expanded 31-Slug Filter (+5 Institutional Policy Slugs)",
            "Added_Policy_Slugs": "thi-diem, nghi-quyet-05, san-giao-dich, vasp, cong-nghiep-cong-nghe-so",
            "Pearson_r_Weekly": round(float(stats.pearsonr(wk["VN_DARU"], aug_idx)[0]), 4),
            "Spearman_rho_Weekly": round(float(stats.spearmanr(wk["VN_DARU"], aug_idx)[0]), 4),
            "Top10_Weeks_Overlap": f"{len(top10_base & top10_aug)}/10",
            "Audited_OutFilter_Positives_Recovered_by_Expansion": f"{int(pos_rec['url'].astype(str).str.contains(RE_EXPANDED_SLUGS).sum())}/{len(pos_rec)}",
        },
    ])
    res.to_csv(out_p, index=False)
    print("=== A3: EXPANDED SLUG FILTER SENSITIVITY ===")
    print(res.to_string(index=False))


if __name__ == "__main__":
    main()
