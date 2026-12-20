"""
VN-DARU Signed Editorial "Monday Notes" (`Ghi chú thứ Hai`) Governance & Safe Renderer
--------------------------------------------------------------------------------------
Enforces strict separation between automated numerical readouts and human-authored commentary:
  1. Uses `yaml.safe_load` ONLY on YAML frontmatter (`content/notes/YYYY-MM-DD.<lang>.md`).
  2. Strips HTML comments, escapes raw HTML tags (zero `<script>`, `<iframe>`, event handlers),
     and allowlists safe URL protocols (`https://`, `http://`, relative site/download paths).
  3. Never publishes drafts, templates (`_*.md`), unsigned notes, unknown `author_id`s, or notes
     missing `published_on`, `approved_by`, or `sources`. Unpublished notes are completely
     excluded from `docs/`, public JSON bundles, `sitemap.xml`, `feed.xml`, and OG images.
  4. Post-approval data-drift guard: compares each approved note's `report_id`, `ledger_as_of`,
     and optional `data_fingerprint_sha256` against `docs/data/period_snapshots/<report_id>.json`.
     If period data changed after approval, flags the note `needs_reapproval` and withholds
     automatic signed display until re-approved by the author.
"""

from __future__ import annotations

import datetime as dt
import html
import json
import re
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import yaml

ALLOWED_LANGUAGES = {"vi", "en"}
ALLOWED_STATUSES = {"draft", "review", "approved", "needs_reapproval", "archived"}
SAFE_URL_SCHEMES = {"https", "http"}
RE_FRONTMATTER = re.compile(r"\A---\s*\r?\n(.*?)\r?\n---\s*(?:\r?\n(.*))?\Z", re.S)
RE_HTML_COMMENT = re.compile(r"<!--.*?-->", re.S)
RE_MD_LINK = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")
RE_RAW_HTML_TAG = re.compile(r"</?[a-zA-Z][^>]*>")


def sanitize_url(raw_url: str, base_path: str = "/VN-DARU-2/") -> str:
    """Allowlists https/http URLs and clean site-relative paths; blocks javascript:/data:/file:."""
    u = str(raw_url or "").strip()
    if not u:
        raise ValueError("Empty URL in note")
    if any(ch in u for ch in ("\r", "\n", "\t", "\x00")):
        raise ValueError(f"Control characters in URL: {u!r}")
    parsed = urlparse(u)
    if parsed.scheme:
        scheme_low = parsed.scheme.lower()
        if scheme_low not in SAFE_URL_SCHEMES or not parsed.netloc:
            raise ValueError(f"Disallowed URL protocol in note: {u!r}")
        return u
    if u.startswith("//") or "\\" in u or ".." in Path(u).parts:
        raise ValueError(f"Unsafe relative URL in note: {u!r}")
    if u.startswith("/") and not u.startswith(base_path):
        return base_path.rstrip("/") + u
    return u


def render_safe_markdown_to_html(md_text: str, base_path: str = "/VN-DARU-2/") -> tuple[str, str, int]:
    """
    Converts safe Markdown subset (paragraphs, ##/### headings, lists, blockquotes, bold/italic/code,
    and protocol-validated links) into sanitized HTML. Raw HTML tags in input are rejected or escaped.
    Returns `(html_str, plain_excerpt, word_count)`.
    """
    cleaned = RE_HTML_COMMENT.sub("", str(md_text or "")).strip()
    if RE_RAW_HTML_TAG.search(cleaned):
        raise ValueError("Raw HTML tags are prohibited in editorial Markdown notes for XSS safety")

    def _format_inline(seg: str) -> str:
        # Extract markdown links first, validate URLs, then escape text
        tokens: list[tuple[str, str]] = []

        def _repl_link(m: re.Match[str]) -> str:
            lbl_raw, url_raw = m.group(1).strip(), m.group(2).strip()
            safe_u = sanitize_url(url_raw, base_path=base_path)
            idx = len(tokens)
            tokens.append((html.escape(lbl_raw, quote=True), html.escape(safe_u, quote=True)))
            return f"\x00MDLINK{idx}\x00"

        staged = RE_MD_LINK.sub(_repl_link, seg)
        esc = html.escape(staged, quote=True)
        esc = re.sub(r"`([^`]+)`", r"<code>\1</code>", esc)
        esc = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", esc)
        esc = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", esc)
        for idx, (lbl_esc, url_esc) in enumerate(tokens):
            ext_attrs = ' target="_blank" rel="noopener noreferrer"' if url_esc.startswith(("http://", "https://")) else ""
            esc = esc.replace(f"\x00MDLINK{idx}\x00", f'<a href="{url_esc}"{ext_attrs}>{lbl_esc}</a>')
        return esc

    blocks_out: list[str] = []
    plain_chunks: list[str] = []
    lines = cleaned.splitlines()
    para_buf: list[str] = []
    list_buf: list[str] = []

    def _flush_para() -> None:
        if para_buf:
            joined = " ".join(para_buf)
            plain_chunks.append(RE_MD_LINK.sub(r"\1", joined))
            blocks_out.append(f"<p>{_format_inline(joined)}</p>")
            para_buf.clear()

    def _flush_list() -> None:
        if list_buf:
            items_html = "".join(f"<li>{_format_inline(it)}</li>" for it in list_buf)
            for it in list_buf:
                plain_chunks.append(RE_MD_LINK.sub(r"\1", it))
            blocks_out.append(f"<ul>{items_html}</ul>")
            list_buf.clear()

    for raw_ln in lines:
        ln = raw_ln.strip()
        if not ln:
            _flush_para()
            _flush_list()
            continue
        if ln.startswith("### "):
            _flush_para()
            _flush_list()
            h_txt = ln[4:].strip()
            plain_chunks.append(h_txt)
            blocks_out.append(f"<h3>{_format_inline(h_txt)}</h3>")
        elif ln.startswith("## "):
            _flush_para()
            _flush_list()
            h_txt = ln[3:].strip()
            plain_chunks.append(h_txt)
            blocks_out.append(f"<h2>{_format_inline(h_txt)}</h2>")
        elif ln.startswith("- ") or ln.startswith("* "):
            _flush_para()
            list_buf.append(ln[2:].strip())
        elif ln.startswith("> "):
            _flush_para()
            _flush_list()
            q_txt = ln[2:].strip()
            plain_chunks.append(RE_MD_LINK.sub(r"\1", q_txt))
            blocks_out.append(f"<blockquote>{_format_inline(q_txt)}</blockquote>")
        else:
            _flush_list()
            para_buf.append(ln)

    _flush_para()
    _flush_list()

    plain_all = re.sub(r"\s+", " ", " ".join(plain_chunks)).strip()
    words = [w for w in plain_all.split(" ") if w]
    excerpt = plain_all[:240].rsplit(" ", 1)[0] + "…" if len(plain_all) > 245 else plain_all
    return "\n".join(blocks_out), excerpt, len(words)


def load_authors_registry(repo_root: str | Path) -> dict[str, dict[str, Any]]:
    p = Path(repo_root) / "content" / "authors.json"
    if not p.is_file():
        return {}
    data = json.loads(p.read_text(encoding="utf-8"))
    return dict(data.get("authors", {}))


def inspect_note_file(
    note_path: Path,
    repo_root: Path,
    authors_map: dict[str, dict[str, Any]],
    base_path: str = "/VN-DARU-2/",
) -> dict[str, Any]:
    """
    Parses and validates a single Markdown note file, returning its full governance status.
    Never throws silently on malformed approved notes: raises ValueError on schema/security errors.
    """
    raw = note_path.read_text(encoding="utf-8")
    m = RE_FRONTMATTER.match(raw)
    if not m:
        raise ValueError(f"Note {note_path.name} missing valid YAML frontmatter block (`--- ... ---`)")

    fm_raw, body_raw = m.group(1), m.group(2) or ""
    meta = yaml.safe_load(fm_raw)
    if not isinstance(meta, dict):
        raise ValueError(f"Note {note_path.name}: frontmatter must parse to a mapping")

    week_start = str(meta.get("week_start") or "").strip()
    d_wk = dt.date.fromisoformat(week_start)
    if d_wk.weekday() != 0:
        raise ValueError(f"Note {note_path.name}: week_start {week_start!r} must be an ISO Monday")

    lang = str(meta.get("language") or "").strip().lower()
    if lang not in ALLOWED_LANGUAGES:
        raise ValueError(f"Note {note_path.name}: invalid language {lang!r}")

    expected_name = f"{week_start}.{lang}.md"
    if not note_path.name.startswith("_") and note_path.name != expected_name:
        raise ValueError(f"Note filename {note_path.name!r} must match '{expected_name}'")

    status = str(meta.get("status") or "draft").strip().lower()
    if status not in ALLOWED_STATUSES:
        raise ValueError(f"Note {note_path.name}: invalid status {status!r}")

    author_id = str(meta.get("author_id") or "").strip()
    if author_id not in authors_map:
        raise ValueError(f"Note {note_path.name}: unknown author_id {author_id!r}")

    title = str(meta.get("title") or "").strip()
    if not title or RE_RAW_HTML_TAG.search(title):
        raise ValueError(f"Note {note_path.name}: missing or HTML-contaminated title")

    report_id = str(meta.get("report_id") or week_start).strip()
    dt.date.fromisoformat(report_id)
    ledger_as_of = str(meta.get("ledger_as_of") or "").strip()
    if ledger_as_of:
        dt.date.fromisoformat(ledger_as_of)

    sources_raw = meta.get("sources")
    if not isinstance(sources_raw, list) or len(sources_raw) == 0:
        raise ValueError(f"Note {note_path.name}: 'sources' must be a non-empty list")
    safe_sources = [sanitize_url(str(s), base_path=base_path) for s in sources_raw]

    body_html, excerpt, word_count = render_safe_markdown_to_html(body_raw, base_path=base_path)

    published_on_raw = meta.get("published_on")
    published_on = str(published_on_raw).strip() if published_on_raw else None
    if published_on:
        dt.date.fromisoformat(published_on)

    approved_by_raw = meta.get("approved_by")
    approved_by = str(approved_by_raw).strip() if approved_by_raw else None
    if approved_by and approved_by not in authors_map:
        raise ValueError(f"Note {note_path.name}: unknown approved_by {approved_by!r}")

    note_data_sha = str(meta.get("data_fingerprint_sha256") or "").strip() or None

    # Governance & data-drift evaluation
    is_publishable = False
    hold_reason = None
    effective_status = status

    if note_path.name.startswith("_"):
        effective_status = "template"
        hold_reason = "Template file"
    elif status != "approved":
        hold_reason = f"Status is {status!r} (not approved)"
    elif not published_on:
        effective_status = "unsigned"
        hold_reason = "Missing published_on sign-off date"
    elif not approved_by:
        effective_status = "unsigned"
        hold_reason = "Missing approved_by sign-off author ID"
    elif not body_html or word_count < 15:
        effective_status = "incomplete"
        hold_reason = "Note body is empty or below minimum editorial length"
    else:
        # Check period snapshot binding & post-approval data drift
        snap_p = repo_root / "docs" / "data" / "period_snapshots" / f"{report_id}.json"
        if not snap_p.is_file():
            effective_status = "needs_reapproval"
            hold_reason = f"Missing period snapshot docs/data/period_snapshots/{report_id}.json"
        else:
            snap = json.loads(snap_p.read_text(encoding="utf-8"))
            snap_sha = snap.get("data_fingerprint_sha256")
            snap_led_date = (snap.get("legal_review") or {}).get("reviewed_date")
            if note_data_sha and snap_sha and note_data_sha != snap_sha:
                effective_status = "needs_reapproval"
                hold_reason = (
                    f"Underlying period data changed after approval (note sha={note_data_sha[:12]} != snapshot sha={snap_sha[:12]})"
                )
            elif ledger_as_of and snap_led_date and ledger_as_of != snap_led_date:
                effective_status = "needs_reapproval"
                hold_reason = f"Legal review date changed ({ledger_as_of} != {snap_led_date}); requires author re-check"
            else:
                is_publishable = True

    author_obj = authors_map[author_id]
    approver_obj = authors_map.get(approved_by) if approved_by else None

    return {
        "file_name": note_path.name,
        "week_start": week_start,
        "week_end": (d_wk + dt.timedelta(days=6)).isoformat(),
        "report_id": report_id,
        "language": lang,
        "status_declared": status,
        "status_effective": effective_status,
        "is_publishable": is_publishable,
        "hold_reason": hold_reason,
        "published_on": published_on,
        "ledger_as_of": ledger_as_of or None,
        "data_fingerprint_sha256": note_data_sha,
        "title": title,
        "excerpt": excerpt,
        "word_count": word_count,
        "body_html": body_html,
        "sources": safe_sources,
        "author": {
            "id": author_obj["id"],
            "name_vi": author_obj["name_vi"],
            "name_en": author_obj["name_en"],
            "initials": author_obj.get("initials", "VN"),
            "orcid": author_obj["orcid"],
            "orcid_url": author_obj["orcid_url"],
            "profile_path": author_obj["profile_path"],
            "affiliation_vi": author_obj["affiliation_vi"],
            "affiliation_en": author_obj["affiliation_en"],
        },
        "approved_by": (
            {
                "id": approver_obj["id"],
                "name_vi": approver_obj["name_vi"],
                "name_en": approver_obj["name_en"],
                "orcid": approver_obj["orcid"],
            }
            if approver_obj
            else None
        ),
    }


def load_notes_catalog(repo_root: str | Path) -> dict[str, Any]:
    """
    Scans `content/notes/*.md`, validates every file, and separates publishable approved notes
    from withheld drafts / needs_reapproval items. Only `approved` items may enter `docs/` or public JSON!
    """
    root = Path(repo_root)
    cfg_p = root / "models" / "site_config.json"
    base_path = "/VN-DARU-2/"
    if cfg_p.is_file():
        base_path = "/" + str(json.loads(cfg_p.read_text(encoding="utf-8")).get("base_path", "/VN-DARU-2/")).strip("/") + "/"

    authors_map = load_authors_registry(root)
    notes_dir = root / "content" / "notes"
    approved_public: list[dict[str, Any]] = []
    internal_audit: list[dict[str, Any]] = []

    if not notes_dir.is_dir():
        return {"approved_notes": [], "audit_summary": []}

    for md_p in sorted(notes_dir.glob("*.md")):
        info = inspect_note_file(md_p, root, authors_map, base_path=base_path)
        internal_audit.append(
            {
                "file_name": info["file_name"],
                "week_start": info["week_start"],
                "language": info["language"],
                "status_declared": info["status_declared"],
                "status_effective": info["status_effective"],
                "is_publishable": info["is_publishable"],
                "hold_reason": info["hold_reason"],
            }
        )
        if info["is_publishable"]:
            # Strip internal audit-only fields before public export
            pub_item = {
                k: v
                for k, v in info.items()
                if k not in ("file_name", "status_declared", "is_publishable", "hold_reason")
            }
            approved_public.append(pub_item)

    approved_public.sort(key=lambda x: (x["week_start"], x["language"]), reverse=True)
    return {
        "approved_notes": approved_public,
        "audit_summary": internal_audit,
    }
