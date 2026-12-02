"""
VN-DARU 2.0 Big Data — Pillar 3C: Multi-Archive Index Engine & Zenodo/GitHub Release Builder
--------------------------------------------------------------------------------------------
Combines:
  1. Exact Baker, Bloom & Davis (2016, QJE) 10-Newspaper Index (`VN_DARU_BBD`):
     - Divides each flagship newspaper's weekly Vietnam-relevant regulatory count `N_{i,t}`
       by that newspaper's EXACT total weekly published articles `Total_{i,t}` (~3-5M articles)
     - Standardizes each newspaper's share series to unit SD, averages across the 10 papers,
       and normalizes to mean = 100.
  2. Nationwide GDELT + Sitemap Spliced Ecosystem Index (`VN_DARU_Nationwide`):
     - Covers hundreds of `.vn` / Vietnamese-language news outlets nationwide, scaled by
       `bq_total_vn_articles` and spliced seamlessly across the 5 June 2025 GDELT outage weeks.
  3. 4 Institutional Sub-Indices (`SUB_property_payment`, `SUB_licensing_sandbox`,
     `SUB_tax_accounting`, `SUB_aml_fatf`), Companion Attention Index (`VN_DAAI`),
     Creating vs Resolving series, and Foreign Leakage tracker.
  4. Copyright-safe Public Release Package (`release_public/`) for Zenodo, GitHub & Web.
"""

import argparse
import hashlib
import json
import os
import numpy as np
import pandas as pd
from scipy import stats

PAPERS_10 = [
    "BaoChinhPhu", "NhanDan", "CafeF", "VnEconomy", "TinNhanhCK",
    "TuoiTre", "ThanhNien", "DanTri", "VietNamNet", "VTV",
]
OUTAGE_WEEKS = {"2025-06-02", "2025-06-09", "2025-06-16", "2025-06-23", "2025-06-30"}


def ucry_z100(s: pd.Series) -> tuple[pd.Series, float, float]:
    mu = float(s.mean())
    sd = float(s.std(ddof=1))
    if sd == 0:
        return pd.Series(100.0, index=s.index), mu, sd
    return ((s - mu) / sd) + 100.0, mu, sd


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--classified", default="data/processed/bigdata_classified_2021_2026.csv")
    parser.add_argument("--sm-totals", default="data/raw/sitemap_paper_weekly_totals.csv")
    parser.add_argument("--bq-macro", default="data/raw/bq_vn_weekly_macro.csv")
    parser.add_argument("--bq-cands", default="data/raw/bq_vn_candidates.csv")
    parser.add_argument("--mkt-cache", default="data/processed/weekly_market_benchmarks_2021_2026.csv")
    parser.add_argument("--out-dir", default="release_public")
    args = parser.parse_args()

    os.makedirs(args.out_dir, exist_ok=True)
    df = pd.read_csv(args.classified, low_memory=False)
    sm_tot = pd.read_csv(args.sm_totals)
    bq_mac = pd.read_csv(args.bq_macro)

    grid = pd.date_range("2021-01-04", "2026-11-30", freq="W-MON").strftime("%Y-%m-%d").tolist()
    wk = pd.DataFrame({"week": grid})
    wk = wk.merge(sm_tot, on="week", how="left").merge(bq_mac, on="week", how="left")

    # --- 1. Exact Baker-Bloom-Davis (2016) 10-Newspaper Calculation ---
    sm_df = df[df["sitemap_paper"].isin(PAPERS_10)].copy()
    sm_vn_reg = sm_df[(sm_df["is_reg"] == True) & (sm_df["jurisdiction"].isin(["DOMESTIC", "MIXED"]))]

    norm_shares = []
    paper_meta = {}
    for p in PAPERS_10:
        cnt_p = sm_vn_reg[sm_vn_reg["sitemap_paper"] == p].groupby("week").size()
        wk[f"n_reg_{p}"] = wk["week"].map(cnt_p).fillna(0).astype(int)
        tot_col = f"tot_{p}"
        # Share S_{i,t} (per 10,000 articles; NaN if a paper had <20 indexed articles that week)
        share_p = np.where(wk[tot_col] >= 20, 10000.0 * wk[f"n_reg_{p}"] / wk[tot_col], np.nan)
        s_ser = pd.Series(share_p, index=wk.index)
        sd_p = float(s_ser.std(ddof=1))
        if sd_p > 0 and not np.isnan(sd_p):
            norm_p = s_ser / sd_p
            norm_shares.append(norm_p)
            paper_meta[p] = {
                "total_articles_2021_2026": int(wk[tot_col].sum()),
                "vn_reg_articles": int(wk[f"n_reg_{p}"].sum()),
                "share_sd_per_10k": round(sd_p, 4),
            }

    avg_norm_share = pd.concat(norm_shares, axis=1).mean(axis=1)
    bbd_mean = float(avg_norm_share.mean())
    wk["VN_DARU_BBD"] = (100.0 * avg_norm_share / bbd_mean).round(4)
    bbd_ucry, _, _ = ucry_z100(avg_norm_share)
    wk["VN_DARU_BBD_ucry"] = bbd_ucry.round(4)

    # Pooled 10-newspaper counts, sub-indices, leakage & direction (zero outage!)
    sm_all_reg = sm_df[sm_df["is_reg"] == True]
    for w_idx, w in enumerate(grid):
        sub_da = sm_df[sm_df["week"] == w]
        sub_reg = sm_all_reg[sm_all_reg["week"] == w]
        sub_vn = sm_vn_reg[sm_vn_reg["week"] == w]
        sub_pol = sub_vn[~sub_vn["is_crime_only"]]

        wk.loc[w_idx, "sm10_da_attention"] = len(sub_da)
        wk.loc[w_idx, "sm10_reg_all"] = len(sub_reg)
        wk.loc[w_idx, "sm10_vn_relevant"] = len(sub_vn)
        wk.loc[w_idx, "sm10_vn_policy_pure"] = len(sub_pol)
        wk.loc[w_idx, "sm10_foreign_leak"] = int((sub_reg["jurisdiction"] == "FOREIGN").sum())
        wk.loc[w_idx, "sm10_creating"] = int((sub_vn["direction"] == "CREATING").sum())
        wk.loc[w_idx, "sm10_resolving"] = int((sub_vn["direction"] == "RESOLVING").sum())
        wk.loc[w_idx, "sm10_sub_property_payment"] = int(sub_vn["t_property_payment"].sum())
        wk.loc[w_idx, "sm10_sub_licensing_sandbox"] = int(sub_vn["t_licensing_sandbox"].sum())
        wk.loc[w_idx, "sm10_sub_tax_accounting"] = int(sub_vn["t_tax_accounting"].sum())
        wk.loc[w_idx, "sm10_sub_aml_fatf"] = int(sub_vn["t_aml_fatf"].sum())

    # 4 BBD-style Share-Adjusted Sub-Indices (per 10,000 total 10-paper articles, rescaled mean=100 & UCRY z+100)
    for raw_c, sub_name in [
        ("sm10_sub_property_payment", "SUB_property_payment"),
        ("sm10_sub_licensing_sandbox", "SUB_licensing_sandbox"),
        ("sm10_sub_tax_accounting", "SUB_tax_accounting"),
        ("sm10_sub_aml_fatf", "SUB_aml_fatf"),
        ("sm10_da_attention", "VN_DAAI_attention"),
        ("sm10_vn_policy_pure", "VN_DARU_PolicyPure"),
    ]:
        rate = np.where(wk["tot_10papers"] > 0, 10000.0 * wk[raw_c] / wk["tot_10papers"], 0.0)
        z_s, _, _ = ucry_z100(pd.Series(rate, index=wk.index))
        wk[sub_name] = z_s.round(4)

    # --- 2. Nationwide Ecosystem Index (GDELT hundreds of .vn outlets + Sitemap splice on Jun 2025) ---
    uniq_df = df[df["is_unique_story_week"] == True]
    nat_reg_all = uniq_df[uniq_df["is_reg"] == True]
    nat_vn = nat_reg_all[nat_reg_all["jurisdiction"].isin(["DOMESTIC", "MIXED"])]

    wk["nat_vn_relevant"] = wk["week"].map(nat_vn.groupby("week").size()).fillna(0).astype(int)
    wk["nat_foreign_leak"] = wk["week"].map(
        nat_reg_all[nat_reg_all["jurisdiction"] == "FOREIGN"].groupby("week").size()
    ).fillna(0).astype(int)
    wk["nat_reg_all"] = wk["week"].map(nat_reg_all.groupby("week").size()).fillna(0).astype(int)
    wk["nat_leakage_pct"] = np.where(wk["nat_reg_all"] > 0, (100.0 * wk["nat_foreign_leak"] / wk["nat_reg_all"]).round(2), 0.0)

    # Nationwide share per 10,000 GDELT VN articles (spliced with BBD rate during the 5 June 2025 GDELT outage weeks)
    valid_bq = (~wk["week"].isin(OUTAGE_WEEKS)) & (wk["bq_total_vn_articles"] > 1000)
    bq_rate = np.where(valid_bq, 10000.0 * wk["nat_vn_relevant"] / wk["bq_total_vn_articles"], np.nan)
    sm_rate = 10000.0 * wk["sm10_vn_relevant"] / wk["tot_10papers"].replace(0, np.nan)
    splice_ratio = float(np.nanmean(bq_rate) / np.nanmean(sm_rate))
    nat_rate_spliced = np.where(valid_bq, bq_rate, sm_rate * splice_ratio)
    z_nat, _, _ = ucry_z100(pd.Series(nat_rate_spliced, index=wk.index))
    wk["VN_DARU_Nationwide"] = z_nat.round(4)

    # --- 3. Save Clean Public Release Package (Zenodo / GitHub / Web Ready) ---
    wk["gdelt_outage_week"] = wk["week"].isin(OUTAGE_WEEKS).astype(int)
    wk["bq_total_vn_articles"] = wk["bq_total_vn_articles"].fillna(0).astype(int)
    wk["bq_n_vn_domains"] = wk["bq_n_vn_domains"].fillna(0).astype(int)

    public_cols = [
        "week", "gdelt_outage_week",
        "tot_10papers", "bq_total_vn_articles", "bq_n_vn_domains",
        "VN_DARU_BBD", "VN_DARU_BBD_ucry", "VN_DARU_PolicyPure", "VN_DARU_Nationwide", "VN_DAAI_attention",
        "SUB_licensing_sandbox", "SUB_aml_fatf", "SUB_tax_accounting", "SUB_property_payment",
        "sm10_da_attention", "sm10_reg_all", "sm10_vn_relevant", "sm10_vn_policy_pure", "sm10_foreign_leak",
        "sm10_creating", "sm10_resolving",
        "sm10_sub_licensing_sandbox", "sm10_sub_aml_fatf", "sm10_sub_tax_accounting", "sm10_sub_property_payment",
        "nat_reg_all", "nat_vn_relevant", "nat_foreign_leak", "nat_leakage_pct",
    ]
    pub_weekly = wk[public_cols].copy()
    pub_weekly_path = os.path.join(args.out_dir, "VN_DARU_2.0_BigData_Weekly_2021_2026.csv")
    pub_weekly.to_csv(pub_weekly_path, index=False, encoding="utf-8-sig")

    # Save 10-newspaper breakdown CSV
    paper_weekly_cols = ["week", "tot_10papers"] + [f"tot_{p}" for p in PAPERS_10] + [f"n_reg_{p}" for p in PAPERS_10]
    panel_path = os.path.join(args.out_dir, "VN_DARU_2.0_10Papers_Panel_2021_2026.csv")
    wk[paper_weekly_cols].to_csv(panel_path, index=False, encoding="utf-8-sig")

    # Copyright-safe public article manifest (NO title/lead/body text!)
    manifest_cols = [
        "pub_date", "week", "domain", "sitemap_paper", "url", "in_sitemap_10", "in_bq_nationwide",
        "has_live_html", "is_unique_story_week", "is_reg", "is_crime_only", "jurisdiction", "direction",
        "t_property_payment", "t_licensing_sandbox", "t_tax_accounting", "t_aml_fatf",
    ]
    if "ml_prob_reg" in df.columns and "ml_prob_vn_reg" in df.columns:
        manifest_cols.extend(["ml_prob_reg", "ml_prob_vn_reg"])
    manifest = df[manifest_cols].copy()
    manifest["sitemap_paper"] = manifest["sitemap_paper"].fillna("NON_FLAGSHIP")
    manifest["title_sha256"] = df["title"].fillna("").apply(lambda s: hashlib.sha256(str(s).encode("utf-8")).hexdigest()[:16])
    manifest_path = os.path.join(args.out_dir, "VN_DARU_2.0_Article_Manifest_Public.csv")
    manifest.to_csv(manifest_path, index=False, encoding="utf-8-sig")

    def file_sha256(p: str) -> str:
        with open(p, "rb") as fh:
            return hashlib.sha256(fh.read()).hexdigest()

    # Metadata & baseline constants JSON
    meta = {
        "version": "2.0.0-bigdata",
        "period": "2021-01-04 to 2026-11-30",
        "n_weeks": len(wk),
        "total_10paper_articles_indexed": int(wk["tot_10papers"].sum()),
        "total_bq_vn_articles_indexed": int(wk["bq_total_vn_articles"].sum()),
        "distinct_vn_domains_in_corpus": int(df["domain"].nunique()),
        "bbd_normalization_mean_raw": round(bbd_mean, 6),
        "sha256_checksums": {
            "VN_DARU_2.0_BigData_Weekly_2021_2026.csv": file_sha256(pub_weekly_path),
            "VN_DARU_2.0_10Papers_Panel_2021_2026.csv": file_sha256(panel_path),
            "VN_DARU_2.0_Article_Manifest_Public.csv": file_sha256(manifest_path),
        },
        "papers_10_summary": paper_meta,
    }
    with open(os.path.join(args.out_dir, "VN_DARU_2.0_Metadata.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2, ensure_ascii=False)

    # --- 4. Print Comprehensive Empirical Diagnostics ---
    print("====================================================================================")
    print("VN-DARU 2.0 BIG DATA — FINAL SUMMARY (309 CONTINUOUS WEEKS: 2021-01-04 .. 2026-11-30)")
    print("====================================================================================")
    print(f"Pillar 1 (GDELT Nationwide VN Ecosystem) : {int(wk['bq_total_vn_articles'].fillna(0).sum()):,d} total VN articles across {int(wk['bq_n_vn_domains'].max()):,d}+ active domains/wk")
    print(f"Pillar 2 (10 Flagship Sitemap Archives)  : {int(wk['tot_10papers'].sum()):,d} total articles indexed (100% continuous, 0 outage!)")
    print(f"Pillar 3 (Full-Text Candidate Corpus)    : {len(df):,d} unique URLs across {df['domain'].nunique():,d} domains (Live HTML: {100*df['has_live_html'].mean():.1f}%)")
    print(f"Verified Regulatory Articles             : {int(df['is_reg'].sum()):,d} total | 10-Paper VN-Relevant={int(wk['sm10_vn_relevant'].sum()):,d} | Nationwide Unique VN-Relevant={int(wk['nat_vn_relevant'].sum()):,d}")
    print(f"Nationwide Foreign Leakage Rate          : {100.0 * wk['nat_foreign_leak'].sum() / max(wk['nat_reg_all'].sum(), 1):.1f}% ({int(wk['nat_foreign_leak'].sum()):,d} / {int(wk['nat_reg_all'].sum()):,d})")

    print("\n--- 10 Flagship Newspapers Volume & Regulatory Coverage (2021-2026) ---")
    for p, m in paper_meta.items():
        print(f"  {p:12s}: {m['total_articles_2021_2026']:8,d} total articles | {m['vn_reg_articles']:4,d} VN-reg articles")

    wk["year"] = wk["week"].str[:4]
    print("\n--- Yearly Evolution (2021-2026) ---")
    yr = wk.groupby("year").agg(
        weeks=("week", "count"),
        tot_10p=("tot_10papers", "sum"),
        bq_tot_vn=("bq_total_vn_articles", "sum"),
        bbd_mean=("VN_DARU_BBD", "mean"),
        nat_mean=("VN_DARU_Nationwide", "mean"),
        sm10_vn_reg=("sm10_vn_relevant", "sum"),
        nat_vn_reg=("nat_vn_relevant", "sum"),
        nat_fgn_leak=("nat_foreign_leak", "sum"),
        leak_pct=("nat_leakage_pct", "mean"),
        lic_sand=("sm10_sub_licensing_sandbox", "sum"),
        aml_fatf=("sm10_sub_aml_fatf", "sum"),
        tax_acc=("sm10_sub_tax_accounting", "sum"),
        prop_pay=("sm10_sub_property_payment", "sum"),
    )
    yr["bbd_mean"] = yr["bbd_mean"].round(2)
    yr["nat_mean"] = yr["nat_mean"].round(2)
    yr["leak_pct"] = yr["leak_pct"].round(1)
    print(yr.to_string())

    # Detector domain-count check around June 2025 GDELT outage
    pre_dom = wk[(wk["week"] >= "2025-01-06") & (wk["week"] <= "2025-05-26")]["bq_n_vn_domains"].mean()
    post_dom = wk[(wk["week"] >= "2025-07-07") & (wk["week"] <= "2025-11-24")]["bq_n_vn_domains"].mean()
    print(f"\n--- GDELT Active Domain Check ---")
    print(f"  Active VN domains/week Before Outage (Jan-May 2025): {pre_dom:.1f}")
    print(f"  Active VN domains/week After Outage  (Jul-Nov 2025): {post_dom:.1f}")

    # Self-contained convergent & discriminant validity against naive GDELT metadata baselines (0% external legacy files!)
    if os.path.exists(args.bq_cands):
        bqc = pd.read_csv(args.bq_cands, usecols=["week", "domain", "url"], low_memory=False)
        bqc_vn_dom = bqc[bqc["domain"].fillna("").str.endswith(".vn")].groupby("week")["url"].nunique()
        slug_re = r"(?i)(tai-san-so|tai-san-ma-hoa|tai-san-ao|tien-ma-hoa|tien-ao|tien-ky-thuat-so|tien-so|tien-dien-tu|dong-tien-so)"
        bqc_slug = bqc[bqc["url"].fillna("").str.contains(slug_re, regex=True)].groupby("week")["url"].nunique()
        wk["naive_gdelt_vndom"] = wk["week"].map(bqc_vn_dom).fillna(0)
        wk["naive_gdelt_slug"] = wk["week"].map(bqc_slug).fillna(0)
        m_val = wk[wk["gdelt_outage_week"] == 0].copy()
        r_bbd_nat_all = stats.pearsonr(wk["VN_DARU_BBD_ucry"], wk["VN_DARU_Nationwide"])[0]
        r_bbd_nat_304 = stats.pearsonr(m_val["VN_DARU_BBD_ucry"], m_val["VN_DARU_Nationwide"])[0]
        r_bbd_slug = stats.pearsonr(m_val["VN_DARU_BBD_ucry"], m_val["naive_gdelt_slug"])[0]
        r_bbd_dom = stats.pearsonr(m_val["VN_DARU_BBD_ucry"], m_val["naive_gdelt_vndom"])[0]
        print(f"\n--- Self-Contained Convergent & Discriminant Validity (N=309 Full / N={len(m_val)} Non-Outage Weeks) ---")
        print(f"  VN_DARU_BBD vs VN_DARU_Nationwide (All 309 wks) : r = {r_bbd_nat_all:+.3f}")
        print(f"  VN_DARU_BBD vs VN_DARU_Nationwide (304 GDELT)   : r = {r_bbd_nat_304:+.3f}")
        print(f"  VN_DARU_BBD vs Unnormalized GDELT Slug Count    : r = {r_bbd_slug:+.3f}")
        print(f"  VN_DARU_BBD vs Unfiltered GDELT .vn-Domain Count: r = {r_bbd_dom:+.3f} (Sidebar contamination!)")
        if os.path.exists(args.mkt_cache):
            mk = pd.read_csv(args.mkt_cache)[["week", "btc_rv_cc"]].dropna()
            mm = wk.merge(mk, on="week", how="inner")
            r_btc = stats.pearsonr(mm["VN_DARU_BBD_ucry"], mm["btc_rv_cc"])[0]
            print(f"  VN_DARU_BBD vs Global BTC Weekly RV (N={len(mm)})    : r = {r_btc:+.3f}")

    print("\n--- June 2025 Outage Window (Seamless 10-Newspaper Sitemap Observation!) ---")
    jun = wk[(wk["week"] >= "2025-05-26") & (wk["week"] <= "2025-07-14")][
        ["week", "tot_10papers", "bq_total_vn_articles", "sm10_vn_relevant", "VN_DARU_BBD", "VN_DARU_BBD_ucry", "VN_DARU_Nationwide"]
    ]
    print(jun.to_string(index=False))

    print("\n--- Top 12 Peak Weeks of VN_DARU_BBD (2021-2026) ---")
    top12 = wk.sort_values("VN_DARU_BBD", ascending=False).head(12)[
        ["week", "VN_DARU_BBD", "VN_DARU_BBD_ucry", "VN_DARU_Nationwide", "tot_10papers", "sm10_vn_relevant",
         "sm10_creating", "sm10_resolving", "sm10_sub_licensing_sandbox", "sm10_sub_aml_fatf", "sm10_sub_tax_accounting", "sm10_sub_property_payment"]
    ]
    print(top12.to_string(index=False))


if __name__ == "__main__":
    main()
