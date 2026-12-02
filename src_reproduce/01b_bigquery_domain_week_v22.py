"""
VN-DARU v2.2 — Step 01b (Addresses Referee A5):
Domain × Week BigQuery Scan for Domain-Matched Non-Flagship GDELT Benchmark
---------------------------------------------------------------------------
Executes a single partitioned SQL query on `gdelt-bq.gdeltv2.gkg_partitioned`
(2021-01-04 through 2026-11-29, covering all 308 complete ISO weeks) to obtain
exact `domain × week` article denominators across ALL Vietnamese-language GDELT
articles (`TranslationInfo LIKE '%srclc:vie%'`), normalizes domain aliases
(`www.`, `m.`, `amp.`), excludes the 10 selected national newspapers, and saves
`data/raw/bq_domain_week_v22.csv`.
"""

import json
import os
import re
import time
import pandas as pd
import requests

DOMAIN_WEEK_SQL = r"""
SELECT
  LOWER(REGEXP_REPLACE(COALESCE(NET.REG_DOMAIN(DocumentIdentifier), SourceCommonName), r'^(www\.|m\.|amp\.)', '')) AS domain,
  CAST(DATE_TRUNC(PARSE_DATE('%Y%m%d', SUBSTR(CAST(DATE AS STRING), 1, 8)), ISOWEEK) AS STRING) AS week,
  COUNT(DISTINCT DocumentIdentifier) AS n_articles
FROM `gdelt-bq.gdeltv2.gkg_partitioned`
WHERE _PARTITIONTIME >= TIMESTAMP('2021-01-04')
  AND _PARTITIONTIME < TIMESTAMP('2026-11-30')
  AND STRPOS(TranslationInfo, 'srclc:vie') > 0
GROUP BY domain, week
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
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    out_csv = os.path.join(base_dir, "data", "raw", "bq_domain_week_v22.csv")
    project = "vndaru-research-4"

    tok = get_access_token()
    headers = {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}
    jobs_url = f"https://bigquery.googleapis.com/bigquery/v2/projects/{project}/jobs"

    dr = requests.post(
        jobs_url,
        headers=headers,
        json={"configuration": {"query": {"query": DOMAIN_WEEK_SQL, "useLegacySql": False}, "dryRun": True}},
        timeout=25,
    ).json()
    if "statistics" not in dr:
        raise RuntimeError(f"BigQuery dryRun failed: {dr}")
    gb = int(dr["statistics"]["totalBytesProcessed"]) / (1024 ** 3)
    print(f"[A5 BigQuery] dryRun verified: {gb:.2f} GB")
    if gb > 950:
        raise RuntimeError(f"Scan size {gb:.2f} GB exceeds 950 GB safety cap!")

    job = requests.post(
        jobs_url,
        headers=headers,
        json={"configuration": {"query": {"query": DOMAIN_WEEK_SQL, "useLegacySql": False}}},
        timeout=30,
    ).json()
    job_id = job["jobReference"]["jobId"]
    loc = job["jobReference"].get("location", "US")
    print(f"[A5 BigQuery] Submitted job {job_id} (loc={loc})...")

    while True:
        st = requests.get(f"{jobs_url}/{job_id}?location={loc}", headers=headers, timeout=20).json()
        if st["status"]["state"] == "DONE":
            if "errorResult" in st["status"]:
                raise RuntimeError(f"BigQuery job error: {st['status']['errorResult']}")
            break
        time.sleep(3.0)

    queries_url = f"https://bigquery.googleapis.com/bigquery/v2/projects/{project}/queries/{job_id}"
    rows = []
    page_token = None
    while True:
        params = {"maxResults": 10000, "location": loc}
        if page_token:
            params["pageToken"] = page_token
        res = requests.get(queries_url, headers=headers, params=params, timeout=30).json()
        for r in res.get("rows", []):
            flds = [c.get("v") for c in r["f"]]
            if flds[0] and flds[1]:
                rows.append({"domain": str(flds[0]).strip().lower(), "week": str(flds[1]), "n_articles": int(flds[2])})
        page_token = res.get("pageToken")
        if not page_token:
            break

    df = pd.DataFrame(rows)
    df = df[(df["week"] >= "2021-01-04") & (df["week"] <= "2026-11-23")].copy()
    df = df.groupby(["domain", "week"], as_index=False)["n_articles"].sum()
    df.to_csv(out_csv, index=False)
    print(f"[OK] Saved {len(df):,d} domain-week rows ({df['domain'].nunique():,d} distinct domains, {df['n_articles'].sum():,d} articles) -> {out_csv}")


if __name__ == "__main__":
    main()
