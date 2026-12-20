#!/usr/bin/env python3
"""
Content guards that keep the portal honest between two co-author reviews.

  1. Legal instrument watch  — instruments issued after (or missed by) the latest approved ledger review.
     The watch NEVER signs for the authors: an OPEN question answered by a new instrument becomes
     `PENDING_CONFIRMATION` until both co-authors approve a new snapshot in `review_registry.json`.
  2. Press scan              — flags newspaper URLs that announce new instruments and are not triaged yet.
  3. Foreign-only scope guard — keeps articles about another country's rules out of the domestic index
     (applied to live weeks from `SCOPE_GUARD_FROM_WEEK`; the frozen 308-week release is never edited).
  4. Label provenance        — how often the final N = 150 reference labels equal the AI pre-fill.
  5. Reader CSV              — one score column that reproduces the 13-week mean shown on the homepage.
"""
from __future__ import annotations

import csv
import datetime as dt
import io
import json
import re
import unicodedata
from pathlib import Path
from typing import Any

PENDING_STATUS = "PENDING_CONFIRMATION"
WATCH_REL = "content/legal_reviews/instrument_watch.json"
SCOPE_REVIEW_REL = "content/scope_reviews.json"
QUEUE_REL = "docs/data/legal_watch_queue.json"
READER_CSV = "VN_DARU_Weekly_Simple.csv"
SCOPE_GUARD_FROM_WEEK = "2026-12-14"
LIVE_METHOD_VERSION = "v2.3.5-realtime-obs-only"
LIVE_METHOD_VERSION_SCOPED = "v2.3.5-realtime-obs-only+scope1"


def _slugify(txt: str) -> str:
    s = unicodedata.normalize("NFD", str(txt or "").lower().replace("đ", "d"))
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    return "-" + re.sub(r"[^a-z0-9]+", "-", s).strip("-") + "-"


def _url_slug(url: str) -> str:
    path = re.sub(r"^https?://[^/]+/", "", str(url or "").split("?")[0])
    return _slugify(path.rstrip("/").split("/")[-1])


# ---------------------------------------------------------------- 1. Legal instrument watch
def load_legal_watch(repo_root: str | Path) -> dict[str, Any]:
    p = Path(repo_root) / WATCH_REL
    if not p.is_file():
        return {}
    doc = json.loads(p.read_text(encoding="utf-8"))
    seen: set[str] = set()
    for ins in doc.get("instruments", []):
        iid = str(ins.get("id") or "")
        if not iid or iid in seen:
            raise ValueError(f"{WATCH_REL}: missing or duplicate instrument id {iid!r}")
        seen.add(iid)
        dt.date.fromisoformat(str(ins["issued_date"]))
        if ins.get("effective_date"):
            dt.date.fromisoformat(str(ins["effective_date"]))
        if not str(ins.get("source_url", "")).startswith("https://"):
            raise ValueError(f"{WATCH_REL}: {iid} needs an https source_url")
        for af in ins.get("affects", []):
            if af.get("effect") not in ("answers_question", "updates_basis"):
                raise ValueError(f"{WATCH_REL}: {iid} has unknown effect {af.get('effect')!r}")
            if not af.get("note_vi") or not af.get("note_en"):
                raise ValueError(f"{WATCH_REL}: {iid}/{af.get('question_id')} needs note_vi and note_en")
    return doc


def active_instruments(watch: dict[str, Any], review: dict[str, Any] | None, week_start: str, week_end: str) -> list[dict[str, Any]]:
    """Instruments that the approved review has not considered, for weeks from `applies_from_week`."""
    if not watch or str(week_start) < str(watch.get("applies_from_week", "9999")):
        return []
    considered = set((review or {}).get("instruments_considered") or [])
    return [i for i in watch.get("instruments", []) if i["id"] not in considered and str(i["issued_date"]) <= str(week_end)]


def apply_watch_to_rows(rows: list[dict[str, Any]], instruments: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Returns new ledger rows. Coder columns stay untouched: they record what each author decided."""
    out = [dict(r) for r in rows]
    by_id = {r["question_id"]: r for r in out}
    for ins in instruments:
        for af in ins.get("affects", []):
            r = by_id.get(af["question_id"])
            if r is None:
                raise ValueError(f"{WATCH_REL}: {ins['id']} points to unknown question {af['question_id']!r}")
            if af["effect"] == "answers_question" and r["adjudicated_status"] == "OPEN":
                r["adjudicated_status"] = PENDING_STATUS
                r["resolved_date"] = ins["issued_date"]
                r["resolved_doc_clause"] = af.get("clause_en") or ins["title_en"]
                r["effective_date"] = ins.get("effective_date") or ""
                r["scope_note"] = af["note_en"]
            elif af.get("replaces_note"):
                r["scope_note"] = af["note_en"]
            else:
                r["scope_note"] = f"{str(r.get('scope_note') or '').strip()} Update: {af['note_en']}".strip()
    return out


def effective_ledger_csv(snapshot_csv: str | Path, instruments: list[dict[str, Any]]) -> bytes:
    raw = Path(snapshot_csv).read_bytes().replace(b"\r\n", b"\n")
    if not instruments:
        return raw
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    fields = list(reader.fieldnames or [])
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=fields, lineterminator="\n")
    w.writeheader()
    w.writerows(apply_watch_to_rows(list(reader), instruments))
    return buf.getvalue().encode("utf-8")


def watch_summary(watch: dict[str, Any], instruments: list[dict[str, Any]], rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Display payload shared by the homepage, bulletins and verification page."""
    if not instruments:
        return {}
    pend = [r["question_id"] for r in rows if r["adjudicated_status"] == PENDING_STATUS]
    upd = sorted({a["question_id"] for i in instruments for a in i.get("affects", []) if a["effect"] == "updates_basis"})
    chk = str(watch["checked_on"])
    d = dt.date.fromisoformat(chk)
    chk_vi = f"{d.day}/{d.month}/{d.year}"
    s_vi, s_en = [], []
    if pend:
        s_vi.append(f"{len(pend)} câu vừa có quy định mới, đang chờ hai tác giả xác nhận ({', '.join(pend)})")
        s_en.append(f"{len(pend)} newly answered by an enacted instrument, awaiting co-author confirmation ({', '.join(pend)})")
    if upd:
        s_vi.append(f"{len(upd)} câu có thêm căn cứ mới ({', '.join(upd)})")
        s_en.append(f"{len(upd)} with an updated legal basis ({', '.join(upd)})")
    return {
        "checked_on": chk,
        "checked_on_vi": chk_vi,
        "pending_question_ids": pend,
        "updated_question_ids": upd,
        "line_vi": f"Cập nhật văn bản ngày {chk_vi}: {'; '.join(s_vi)}." if s_vi else "",
        "line_en": f"Instrument update {chk}: {'; '.join(s_en)}." if s_en else "",
        "instruments": instruments,
    }


def enrich_rows_with_watch_vi(rows: list[dict[str, Any]], instruments: list[dict[str, Any]], checked_vi: str) -> None:
    """In-place Vietnamese notes for the portal table, after `enrich_ledger_records_vi`."""
    by_id = {r["question_id"]: r for r in rows}
    for ins in instruments:
        for af in ins.get("affects", []):
            r = by_id[af["question_id"]]
            if af["effect"] == "answers_question" and r["adjudicated_status"] == PENDING_STATUS:
                r["resolved_doc_clause_vi"] = af.get("clause_vi") or ins["title_vi"]
                r["scope_note_vi"] = af["note_vi"]
            elif af.get("replaces_note"):
                r["scope_note_vi"] = af["note_vi"]
            else:
                r["scope_note_vi"] = f"{r['scope_note_vi']} Cập nhật {checked_vi}: {af['note_vi']}"
            r.setdefault("watch_sources", []).append({"title_vi": ins["title_vi"], "title_en": ins["title_en"], "url": ins["source_url"]})


# ---------------------------------------------------------------- 2. Press scan for new instruments
_DOC = re.compile(r"-(nghi-dinh|thong-tu|nghi-quyet|bo-luat|luat|quyet-dinh|quy-dinh-moi|chinh-sach-moi|tu-ngay|tu-hom-nay|tu-nay)-")
_NEW = re.compile(
    r"-(thong-qua|ban-hanh|hieu-luc|chinh-thuc|sua-doi|bo-sung-toi|bo-sung-quy-dinh|quy-dinh-moi|chinh-sach-moi|tu-ngay|tu-hom-nay|tu-nay|tu-\d{1,2}-\d{1,2}|tu-thang-\d{1,2})-"
)
_DRAFT = re.compile(r"-(de-xuat|du-thao|gop-y|lay-y-kien|kien-nghi|de-nghi)-")


def announces_new_instrument(url: str) -> bool:
    s = _url_slug(url)
    return bool(_DOC.search(s) and _NEW.search(s) and not _DRAFT.search(s))


def scan_press_for_instruments(manifest_rows: list[dict[str, Any]], triaged_through: str) -> list[dict[str, str]]:
    out, seen = [], set()
    for r in manifest_rows:
        if str(r.get("pub_date", "")) <= triaged_through or str(r.get("in_sitemap_10", "")).lower() not in ("true", "1"):
            continue
        u = str(r["url"])
        if u not in seen and announces_new_instrument(u) and not is_foreign_only(u):
            seen.add(u)
            out.append({"pub_date": str(r["pub_date"]), "outlet": str(r["sitemap_paper"]), "url": u})
    return sorted(out, key=lambda x: (x["pub_date"], x["url"]))


# ---------------------------------------------------------------- 3. Foreign-only scope guard
_FOREIGN = re.compile(
    r"-(han-quoc|nhat-ban|trung-quoc|hong-kong|hongkong|dai-loan|singapore|thai-lan|malaysia|indonesia|philippines|campuchia|"
    r"an-do|pakistan|australia|anh-quoc|nuoc-anh|chau-au|lien-minh-chau-au|eu|phap-quoc|italia|tay-ban-nha|thuy-si|nuoc-nga|"
    r"tho-nhi-ky|dubai|uae|brazil|argentina|el-salvador|canada|nigeria|kazakhstan|ukraine|ha-vien-my|thuong-vien-my|bo-tu-phap-my|"
    r"quoc-hoi-my|tong-thong-my|sec-my|bo-tai-chinh-my|bo-tai-chinh-nga|bo-truong-nga)-"
)
_VIETNAM = re.compile(
    r"-(viet-nam|vietnam|viet|vietcap|vn|tp-hcm|tphcm|ho-chi-minh|ha-noi|da-nang|vifc|ngan-hang-nha-nuoc|nhnn|uy-ban-chung-khoan-nha-nuoc|"
    r"ubcknn|vietcombank|agribank|bidv|vietinbank|techcombank|sacombank)-"
)
_VN_DOC_IN_HEADLINE = re.compile(r"-(nghi-dinh|thong-tu|nghi-quyet)-")  # in body text these words also describe foreign rules


def is_foreign_only(url: str, title: str = "", lead: str = "", body: str = "") -> bool:
    """True only if URL/title name a foreign jurisdiction and no available text ties the story to Vietnam."""
    head = _url_slug(url) + _slugify(title)
    if not _FOREIGN.search(head) or _VN_DOC_IN_HEADLINE.search(head):
        return False
    return not _VIETNAM.search(head + _slugify(lead) + _slugify(str(body)[:2200]))


def load_scope_reviews(repo_root: str | Path) -> dict[str, dict[str, Any]]:
    p = Path(repo_root) / SCOPE_REVIEW_REL
    return {r["url"]: r for r in json.loads(p.read_text(encoding="utf-8"))["reviews"]} if p.is_file() else {}


def scope_sensitivity(
    repo_root: str | Path, manifest_rows: list[dict[str, Any]], weeks13: list[dict[str, Any]], mu_per10k: float
) -> dict[str, Any]:
    """Re-computes the 13-week mean without confirmed foreign-only stories. `weeks13`: week, score, n_daru, denom."""
    reviews = load_scope_reviews(repo_root)
    wk_set = {w["week"] for w in weeks13}
    pos = [
        r for r in manifest_rows
        if r["week"] in wk_set and int(float(r["pred_3_is_vn_strict_u"])) == 1
        and int(float(r["is_unique_paper_story_week"])) == 1 and str(r["in_sitemap_10"]).lower() in ("true", "1")
    ]
    confirmed = [r for r in pos if reviews.get(r["url"], {}).get("verdict") == "foreign_only"]
    unreviewed = [r["url"] for r in pos if r["url"] not in reviews and is_foreign_only(r["url"])]
    res: dict[str, Any] = {"n_positive_13w": len(pos), "n_foreign_confirmed": len(confirmed), "unreviewed_urls": unreviewed}
    if not confirmed:
        return res
    drop: dict[str, int] = {}
    for r in confirmed:
        drop[r["week"]] = drop.get(r["week"], 0) + 1
    adj = [1e6 * (w["n_daru"] - drop[w["week"]]) / w["denom"] / mu_per10k if w["week"] in drop else w["score"] for w in weeks13]
    mean_adj = round(sum(adj) / len(adj), 2)
    places_vi = sorted({reviews[r["url"]]["place_vi"] for r in confirmed})
    places_en = sorted({reviews[r["url"]]["place_en"] for r in confirmed})
    vi_num = f"{mean_adj:.2f}".replace(".", ",")
    res.update(
        ma13_without_foreign=mean_adj,
        articles=[{"week": r["week"], "url": r["url"]} for r in confirmed],
        line_vi=(
            f"Trong {len(pos)} bài được tính ở kỳ này, có {len(confirmed)} bài chỉ nói về quy định của {', '.join(places_vi)} mà mô hình xếp nhầm. "
            f"Nếu bỏ các bài đó, trung bình 13 tuần là {vi_num} điểm."
        ),
        line_en=(
            f"Of the {len(pos)} articles counted in this window, {len(confirmed)} cover only {', '.join(places_en)} and were misclassified. "
            f"Without them the 13-week mean would be {mean_adj:.2f}."
        ),
    )
    return res


# ---------------------------------------------------------------- 4. Label provenance (N = 150)
_LABELS = ("2_is_vn_reg", "3_is_vn_strict_u", "4a_sub_lic", "4b_sub_aml", "4c_sub_tax", "4d_sub_prop", "6_crime_only")


def label_provenance(dl_dir: str | Path) -> dict[str, int]:
    def _rows(fn: str) -> list[dict[str, str]]:
        with (Path(dl_dir) / fn).open(encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))

    pre = {r["sample_id"]: r for r in _rows("prefilled_150_ai_suggestions.csv")}
    fin = _rows("completed_human_150_adjudicated.csv")
    same = sum(int(float(r[f"adj_{k}"])) == int(float(pre[r["sample_id"]][f"prefill_{k}"])) for r in fin for k in _LABELS)
    return {
        "n_articles": len(fin),
        "n_cells": len(fin) * len(_LABELS),
        "n_cells_equal_ai": same,
        "n_adjudicated": sum(r["adjudication_status"] == "ADJUDICATED" for r in fin),
    }


# ---------------------------------------------------------------- 5. Reader CSV
def reader_csv_bytes(weeks: list[dict[str, Any]]) -> bytes:
    """`weeks`: week, score, n_dara, n_daru, is_provisional — score is exactly what the site displays."""
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["tuan_bat_dau", "tuan_ket_thuc", "diem_vn_daru", "trung_binh_13_tuan", "so_bai_chinh_sach", "so_bai_neu_diem_chua_ro", "tam_tinh"])
    sc = [float(x["score"]) for x in weeks]
    for i, x in enumerate(weeks):
        end = (dt.date.fromisoformat(x["week"]) + dt.timedelta(days=6)).isoformat()
        ma = f"{sum(sc[i - 12 : i + 1]) / 13:.2f}" if i >= 12 else ""
        w.writerow([x["week"], end, f"{sc[i]:.3f}", ma, int(x["n_dara"]), int(x["n_daru"]), int(x["is_provisional"])])
    return buf.getvalue().encode("utf-8")
