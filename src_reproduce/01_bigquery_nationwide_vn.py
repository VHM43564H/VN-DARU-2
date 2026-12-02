"""
VN-DARU 2.0 Big Data — Pillar 1: GDELT 2.0 BigQuery Nationwide Vietnamese Press Universe
----------------------------------------------------------------------------------------
Executes a SINGLE-PASS BigQuery scan over `gdelt-bq.gdeltv2.gkg_partitioned` (2021-01-04 to
2026-12-01) covering the ENTIRE Vietnamese-language (`srclc:vie`) and `.vn` news ecosystem:
  1. Weekly Nationwide Denominator (`data/raw/bq_vn_weekly_macro.csv`):
     - Exact total weekly Vietnamese articles (`total_vn_articles`, millions of records)
     - Active Vietnamese source domain count (`n_vn_domains`, tests post-Jun2025 stability)
     - Nationwide Layer A (digital asset) and Layer A+B (regulatory) raw GDELT counts
  2. Nationwide Candidate Article URLs (`data/raw/bq_vn_candidates.csv`):
     - Every distinct Vietnamese digital-asset / regulatory article URL across hundreds of
       Vietnamese news domains (not restricted to 11 URL slugs!).

Safety: Runs a BigQuery `dryRun` check first and aborts if bytes > 950 GB (fits 1 TB free tier).
"""

import argparse
import json
import os
import time
import pandas as pd
import requests

SINGLE_PASS_SQL = r"""
WITH vn_universe AS (
  SELECT
    DATE(_PARTITIONTIME) AS pub_date,
    DATE_TRUNC(DATE(_PARTITIONTIME), WEEK(MONDAY)) AS week,
    LOWER(SourceCommonName) AS domain,
    DocumentIdentifier AS url,
    REGEXP_CONTAINS(Themes, r'(CRYPTO|BITCOIN|BLOCKCHAIN|DEFI|WEB3)') AS has_layer_a,
    (
      STRPOS(Themes, 'EPU_') > 0
      OR STRPOS(Themes, 'WB_678_TAXATION') > 0
      OR STRPOS(Themes, 'LEGISLATION') > 0
      OR REGEXP_CONTAINS(Themes, r'(^|;)ECON_(REGULATION|BANKRUPTCY|CENTRALBANK)')
    ) AS has_layer_b,
    REGEXP_CONTAINS(
      LOWER(REGEXP_EXTRACT(DocumentIdentifier, r'^([^?]+)')),
      r'(tai-san-so|tai-san-ma-hoa|tai-san-ao|tien-ma-hoa|tien-ao|tien-ky-thuat-so|tien-so|tien-dien-tu|dong-tien-so|bitcoin|ethereum|blockchain|chuoi-khoi|crypto|stablecoin|usdt|cbdc|luat-cong-nghiep-cong-nghe-so)'
    ) AS has_da_slug
  FROM `gdelt-bq.gdeltv2.gkg_partitioned`
  WHERE _PARTITIONTIME >= TIMESTAMP('2021-01-04')
    AND _PARTITIONTIME < TIMESTAMP('2026-12-01')
    AND (STRPOS(TranslationInfo, 'srclc:vie') > 0 OR ENDS_WITH(LOWER(SourceCommonName), '.vn'))
),
weekly_macro AS (
  SELECT
    'MACRO' AS rec_type,
    CAST(week AS STRING) AS col1,
    CAST(COUNT(DISTINCT url) AS STRING) AS col2,
    CAST(COUNT(DISTINCT domain) AS STRING) AS col3,
    CAST(COUNT(DISTINCT IF(has_layer_a OR has_da_slug, url, NULL)) AS STRING) AS col4,
    CAST(COUNT(DISTINCT IF((has_layer_a OR has_da_slug) AND has_layer_b, url, NULL)) AS STRING) AS col5,
    '' AS col6
  FROM vn_universe
  GROUP BY week
),
candidates AS (
  SELECT
    'CAND' AS rec_type,
    CAST(MIN(pub_date) AS STRING) AS col1,
    CAST(MIN(week) AS STRING) AS col2,
    ANY_VALUE(domain) AS col3,
    url AS col4,
    CAST(LOGICAL_OR(has_layer_a) AS STRING) AS col5,
    CAST(LOGICAL_OR(has_layer_b) AS STRING) AS col6
  FROM vn_universe
  WHERE (has_layer_a AND has_layer_b) OR has_da_slug
  GROUP BY url
)
SELECT * FROM weekly_macro
UNION ALL
SELECT * FROM candidates
"""


def get_access_token() -> str:
    adc = os.environ.get("GOOGLE_APPLICATION_CREDENTIALS") or os.path.expanduser(
        r"~\AppData\Roaming\gcloud\application_default_credentials.json"
    )
    with open(adc, "r", encoding="utf-8") as f:
        cred = json.load(f)
    r = requests.post(
        "https://oauth2.googleapis.com/token",
        data={
            "client_id": cred["client_id"],
            "client_secret": cred["client_secret"],
            "refresh_token": cred["refresh_token"],
            "grant_type": "refresh_token",
        },
        timeout=15,
    )
    r.raise_for_status()
    return r.json()["access_token"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", default="vndaru-research-4")
    parser.add_argument("--out-macro", default="data/raw/bq_vn_weekly_macro.csv")
    parser.add_argument("--out-cand", default="data/raw/bq_vn_candidates.csv")
    args = parser.parse_args()

    os.makedirs(os.path.dirname(args.out_macro), exist_ok=True)
    tok = get_access_token()
    headers = {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}
    jobs_url = f"https://bigquery.googleapis.com/bigquery/v2/projects/{args.project}/jobs"

    # 1. Dry run
    dr = requests.post(
        jobs_url,
        headers=headers,
        json={"configuration": {"query": {"query": SINGLE_PASS_SQL, "useLegacySql": False}, "dryRun": True}},
        timeout=20,
    ).json()
    if "statistics" not in dr:
        raise RuntimeError(f"BigQuery dryRun failed: {dr}")
    gb = int(dr["statistics"]["totalBytesProcessed"]) / (1024 ** 3)
    print(f"[BigQuery] dryRun verified: {gb:.2f} GB (within 1 TB free tier)")
    if gb > 950:
        raise RuntimeError(f"Scan size {gb:.2f} GB exceeds safety cap of 950 GB!")

    # 2. Submit async job
    job = requests.post(
        jobs_url,
        headers=headers,
        json={"configuration": {"query": {"query": SINGLE_PASS_SQL, "useLegacySql": False}}},
        timeout=30,
    ).json()
    job_id = job["jobReference"]["jobId"]
    loc = job["jobReference"].get("location", "US")
    print(f"[BigQuery] Submitted job {job_id} (location={loc})...")

    # 3. Poll until DONE
    while True:
        st = requests.get(f"{jobs_url}/{job_id}?location={loc}", headers=headers, timeout=20).json()
        state = st["status"]["state"]
        if state == "DONE":
            if "errorResult" in st["status"]:
                raise RuntimeError(f"BigQuery job error: {st['status']['errorResult']}")
            break
        time.sleep(3.0)
    print("[BigQuery] Job DONE! Downloading paginated results...")

    # 4. Paginate through query results
    macro_rows, cand_rows = [], []
    page_token = None
    while True:
        params = {"maxResults": 10000, "location": loc}
        if page_token:
            params["pageToken"] = page_token
        res = requests.get(
            f"https://bigquery.googleapis.com/bigquery/v2/projects/{args.project}/queries/{job_id}",
            headers=headers,
            params=params,
            timeout=30,
        ).json()
        for row in res.get("rows", []):
            vals = [f.get("v") for f in row["f"]]
            if vals[0] == "MACRO":
                macro_rows.append({
                    "week": vals[1],
                    "bq_total_vn_articles": int(vals[2]),
                    "bq_n_vn_domains": int(vals[3]),
                    "bq_n_da_all": int(vals[4]),
                    "bq_n_da_reg": int(vals[5]),
                })
            else:
                cand_rows.append({
                    "pub_date": vals[1],
                    "week": vals[2],
                    "domain": vals[3],
                    "url": vals[4],
                    "bq_layer_a": vals[5] == "true",
                    "bq_layer_b": vals[6] == "true",
                })
        page_token = res.get("pageToken")
        if not page_token:
            break

    df_macro = pd.DataFrame(macro_rows).sort_values("week").reset_index(drop=True)
    df_cand = pd.DataFrame(cand_rows).sort_values("pub_date").reset_index(drop=True)
    df_macro.to_csv(args.out_macro, index=False, encoding="utf-8-sig")
    df_cand.to_csv(args.out_cand, index=False, encoding="utf-8-sig")

    print(f"[BigQuery] Saved {len(df_macro)} weekly macro rows -> {args.out_macro}")
    print(f"           Total Vietnamese articles counted: {df_macro['bq_total_vn_articles'].sum():,}")
    print(f"           Peak weekly domains: {df_macro['bq_n_vn_domains'].max():,}")
    print(f"[BigQuery] Saved {len(df_cand):,} candidate digital-asset URLs across {df_cand['domain'].nunique():,} domains -> {args.out_cand}")


if __name__ == "__main__":
    main()
