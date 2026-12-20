#!/usr/bin/env python3
"""Read-only VN-DARU v2.3.5 cross-check. Python 3.11 + scipy. Exit 1 on mismatches, 2 on invalid inputs."""
import argparse
import csv
import json
import math
import re
import sys
from collections import Counter
from datetime import date, timedelta
from hashlib import sha256
from pathlib import Path
from statistics import mean
from scipy.stats import gamma

FROZEN_HASH = "965a992bd63db0b654f8cb98d93dfcaad504c33908e7586a8f10561e7bb6bafd"
def rows(p):
    with p.open(encoding="utf-8-sig", newline="") as f:
        yield from csv.DictReader(f)
def js(p):
    return json.loads(p.read_text(encoding="utf-8-sig"))
def num(x):
    v = float(x)
    if not math.isfinite(v):
        raise ValueError(f"Non-finite value {x!r}")
    return v
def count(x):
    v = num(x)
    if v < 0 or not v.is_integer():
        raise ValueError(f"Invalid count {x!r}")
    return int(v)
def main(root):
    dl = root / "docs/downloads"
    frozen = dl / "VN_DARU_v23_Weekly_308wks.csv"
    wk = list(rows(dl / "VN_DARU_Weekly_Index.csv"))
    panel = list(rows(dl / "VN_DARU_10Papers_Panel.csv"))
    ledger = list(rows(dl / "tab_licensing_open_questions_ledger.csv"))
    meta = js(root / "docs/data/vndaru_weekly_report.json")
    cfg = js(root / "models/v22_scaling_constants.json")
    mu = num(cfg["mu_rate_daru_per10k"])
    outlets = list(cfg["outlets_10"])
    errors = []
    def check(ok, msg):
        if not ok:
            errors.append(msg)
    check(sha256(frozen.read_bytes()).hexdigest()==FROZEN_HASH, "Frozen local v2.3.5 reference changed. Review version before proceeding.")
    check(len(wk)>=308 and len(outlets)==10, "Missing weeks or outlets")
    check([r["week"] for r in wk]==[r["week"] for r in panel], "Weekly/panel dates do not match")
    for i, r in enumerate(rows(frozen)):
        for k in ("week","VN_DARU","VN_DARA","n_daru_stories","n_dara_stories","is_provisional"):
            a,b = r[k],wk[i][k]
            check(a==b or (k!="week" and num(a)==num(b)), f"Baseline row {i+1} changed for {k}")
    manifest = Counter()
    for r in rows(dl / "VN_DARU_Article_Manifest_Public.csv"):
        if r["in_sitemap_10"].lower() not in ("true","1") or count(r["is_unique_paper_story_week"])!=1:
            continue
        for s,k in (("daru","pred_3_is_vn_strict_u"), ("dara","pred_2_is_vn_reg")):
            manifest[r["week"],r["sitemap_paper"],s] += count(r[k])
    scores,denoms,counts = [],[],[]
    for i,(w,p) in enumerate(zip(wk,panel,strict=True)):
        t=w["week"]
        check(date.fromisoformat(t)==date(2021,1,4)+timedelta(weeks=i), f"Bad week {t}")
        if i>=308:
            check(w["is_provisional"] in ("1","1.0") and all(w[k]=="" for k in ("VN_DARU","VN_DARU_raw_pooled","VN_DARU_ME_experimental")), f"Live/frozen mix {t}")
        score=num(w["VN_DARU"] or w["VN_DARU_Realtime_OneSided"])
        denom=num(w["tot_10papers_stab"] or w["tot_10papers_onesided"])
        n=count(w["n_daru_stories"])
        if denom<=0 or mu<=0:
            raise ValueError(f"Invalid scaling {t}")
        check(abs(score-1e6*n/denom/mu)<0.001, f"DARU score mismatch {t}")
        check(n<=count(w["n_dara_stories"]), f"DARU count > DARA count {t}")
        scores.append(score)
        denoms.append(denom)
        counts.append(n)
        for s in ("daru","dara"):
            by_paper=[count(p[s+"_"+o]) for o in outlets]
            check(sum(by_paper)==count(w["n_"+s+"_stories"]),f"{t} panel vs weekly {s}")
            for o,v in zip(outlets,by_paper):
                actual=manifest[t,o,s]
                check(actual==v, f"{t} {o} {s} manifest={actual} panel={v}")
        if i>=308:
            for o in outlets:
                check(count(p["tot_raw_"+o])>0,f"Review missing feed or genuine zero {t} {o}")
    t=wk[-1]["week"]
    check(meta["week_start"]==t and meta["week_end"]==(date.fromisoformat(t)+timedelta(days=6)).isoformat() and meta["n_total_weeks"]==len(wk),"Stale report dates or week count")
    u4,u13=mean(scores[-4:]),mean(scores[-13:])
    n4,n13=sum(counts[-4:]),sum(counts[-13:])
    mul=1e6/mu/sum(denoms[-13:])
    pool=n13*mul
    lo=gamma.ppf(.025,n13+.5)*mul if n13 else 0.
    hi=gamma.ppf(.975,n13+.5)*mul
    ids=[r["question_id"] for r in ledger]
    check(len(ids)==len(set(ids)) and all(ids),"Invalid ledger IDs")
    check(all(r["adjudicated_status"] in ("OPEN","RESOLVED","PENDING_CONFIRMATION") for r in ledger),"Review new ledger status")
    open_ids=[r["question_id"] for r in ledger if r["adjudicated_status"]=="OPEN"]
    expected=dict(vn_daru=scores[-1],vn_dara=num(wk[-1]["VN_DARA"]),n_daru_stories=counts[-1],n_dara_stories=count(wk[-1]["n_dara_stories"]),ma4_daru=u4,ma13_daru=u13,n_daru_4w=n4,n_daru_13w=n13,n_dara_13w=sum(count(r["n_dara_stories"]) for r in wk[-13:]),ci13_lo=lo,ci13_hi=hi,open_questions=len(open_ids),total_questions=len(ids),resolved_questions=sum(r["adjudicated_status"]=="RESOLVED" for r in ledger))
    # The reader CSV must reproduce the headline numbers with a plain average of its single score column
    simple = list(rows(dl / "VN_DARU_Weekly_Simple.csv")) if (dl / "VN_DARU_Weekly_Simple.csv").is_file() else []
    if simple:
        check([r["tuan_bat_dau"] for r in simple]==[r["week"] for r in wk], "Reader CSV weeks differ from weekly index")
        check(all(r["diem_vn_daru"] for r in simple), "Reader CSV has a blank score")
        check(abs(mean(num(r["diem_vn_daru"]) for r in simple[-13:])-u13)<=.0011, "Reader CSV does not reproduce the 13-week mean")
    for k,v in expected.items():
        check(abs(num(meta["metrics"][k])-v)<=.005001,f"Report {k} expected {v:.2f}, got {meta['metrics'][k]}")
    for lang in ("vi","en"):
        narrative=meta["narrative"][lang]
        if not lo<=u4<=hi:
            check(not re.search(r"nằm trong khoảng Jeffreys|lies within the 13-week pooled",narrative["p1_exec"],re.I),f"{lang}: false within-interval statement")
        shown=re.findall(r"\bQ\d+[a-z]?\b",narrative["p3_regime_context"])
        if "open_question_ids" in meta["metrics"]:
            check(sorted(meta["metrics"]["open_question_ids"])==sorted(open_ids),"Structured open IDs mismatch")
        if shown or "open_question_ids" not in meta["metrics"]:
            check(sorted(shown)==sorted(open_ids),f"{lang}: wrong ledger list {shown}")
    print(f"week={t} weeks={len(wk)} outlets={len(outlets)}")
    print(f"ma4={u4:.2f} n4={n4} ma13={u13:.2f} n13={n13} pooled13={pool:.2f} pooled95=[{lo:.2f}, {hi:.2f}]")
    print("OPEN:",", ".join(open_ids))
    print(f"mismatches={len(errors)}")
    for msg in errors[:25]:
        print("FAIL", msg)
    return int(bool(errors))
if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo",type=Path,nargs="?",default=Path.cwd())
    try:
        sys.exit(main(parser.parse_args().repo))
    except (OSError,ValueError,KeyError,TypeError,IndexError,csv.Error) as exc:
        print("Input or schema error:",exc,file=sys.stderr)
        sys.exit(2)
