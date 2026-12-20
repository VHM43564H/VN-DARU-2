import csv
import datetime as dt
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

import pandas as pd
import yaml

from reference_period import copy_reference_input, REFERENCE_INDEX

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from generate_review_sample import build_blind_review_package, evaluate_adjudicated_sample  # noqa: E402
from notes_engine import inspect_note_file, load_authors_registry, load_notes_catalog  # noqa: E402
from weekly_incremental_update import (  # noqa: E402
    NEWSPAPER_SITEMAPS,
    PAPERS_10,
    parse_sitemap_url_blocks,
    parse_timestamp_to_ict_date,
    run_incremental_crawl,
    validate_xml_payload,
)


class _MockHTTPResponse:
    def __init__(self, status_code: int, text: str):
        self.status_code = status_code
        self.text = text


class _MockNewspaperSession:
    """Deterministic offline HTTP simulator for all 10 national Vietnamese newspaper sitemaps."""

    def __init__(
        self,
        weeks_to_serve: list[str],
        broken_outlet: str | None = None,
        broken_mode: str = "http_503",
        extra_candidates_by_week: dict[str, list[tuple[str, str, str, str]]] | None = None,
    ):
        self.routes: dict[str, tuple[int, str]] = {}
        extra_candidates_by_week = extra_candidates_by_week or {}

        child_url_templates = {
            "BaoChinhPhu": "https://baochinhphu.vn/StaticSitemaps/sitemaps-{y}-{m}-15-1.xml",
            "NhanDan": "https://nhandan.vn/sitemaps/news-{y}-{m:02d}.xml",
            "CafeF": "https://cafef.vn/sitemaps/sitemaps-{y}-{m}-15-1.xml",
            "VnEconomy": "https://vneconomy.vn/sitemap/news-{y}-{m:02d}.xml",
            "TinNhanhCK": "https://www.tinnhanhchungkhoan.vn/sitemaps/news-{y}-{m:02d}.xml",
            "TuoiTre": "https://tuoitre.vn/StaticSitemaps/sitemaps-{y}-{m}-15-1.xml",
            "ThanhNien": "https://thanhnien.vn/sitemaps/sitemaps-{y}-{m}-15-1.xml",
            "DanTri": "https://dantri.com.vn/sitemaps/article-{y}-{m:02d}-15.xml",
            "VietNamNet": "https://vietnamnet.vn/sitemap-article-{m:02d}-{y}-1.xml",
            "VTV": "https://vtv.vn/sitemaps/sitemaps-{y}-{m}-15-1.xml",
        }

        yms = sorted(
            {
                (dt.date.fromisoformat(w).year, dt.date.fromisoformat(w).month)
                for w in weeks_to_serve
            }
            | {
                ((dt.date.fromisoformat(w) + dt.timedelta(days=6)).year, (dt.date.fromisoformat(w) + dt.timedelta(days=6)).month)
                for w in weeks_to_serve
            }
        )

        # Typical weekly raw URL counts close to each outlet's 13-week historical median
        normal_weekly_counts = {
            "BaoChinhPhu": 760,
            "NhanDan": 1200,
            "CafeF": 1150,
            "VnEconomy": 640,
            "TinNhanhCK": 520,
            "TuoiTre": 1750,
            "ThanhNien": 1850,
            "DanTri": 1950,
            "VietNamNet": 1500,
            "VTV": 1150,
        }

        for paper, root_url in NEWSPAPER_SITEMAPS:
            if paper == broken_outlet and broken_mode == "http_503":
                self.routes[root_url] = (503, "Service Unavailable")
                continue
            if paper == broken_outlet and broken_mode == "html_captcha":
                self.routes[root_url] = (200, "<!DOCTYPE html><html><body>Challenge page</body></html>")
                continue

            child_locs = []
            for y, m in yms:
                ch_u = child_url_templates[paper].format(y=y, m=m)
                child_locs.append(ch_u)

            root_xml = (
                '<?xml version="1.0" encoding="UTF-8"?>'
                "<sitemapindex>"
                + "".join(f"<sitemap><loc>{cu}</loc></sitemap>" for cu in child_locs)
                + "</sitemapindex>"
            )
            self.routes[root_url] = (200, root_xml)

            # Distribute weekly URLs into the matching month child sitemap
            urls_by_child: dict[str, list[str]] = {cu: [] for cu in child_locs}
            for w_s in weeks_to_serve:
                d_mon = dt.date.fromisoformat(w_s)
                d_wed = d_mon + dt.timedelta(days=2)
                target_cu = child_url_templates[paper].format(y=d_wed.year, m=d_wed.month)
                n_urls = 10 if (paper == broken_outlet and broken_mode == "volume_collapse") else normal_weekly_counts[paper]
                dom = root_url.split("/")[2]
                for idx in range(n_urls):
                    u_art = f"https://{dom}/{d_wed.strftime('%Y/%m/%d')}/kinh-te-vi-mo-tin-{idx:04d}.htm"
                    lm_str = (d_wed + dt.timedelta(days=1)).isoformat() if idx == 0 else d_wed.isoformat()
                    urls_by_child[target_cu].append(
                        f"<url><loc>{u_art}</loc><lastmod>{lm_str}</lastmod></url>"
                    )

                for cand_paper, slug_tail, title_txt, body_txt in extra_candidates_by_week.get(w_s, []):
                    if cand_paper == paper:
                        cu_cand = f"https://{dom}/{d_wed.strftime('%Y/%m/%d')}/{slug_tail}.htm"
                        urls_by_child[target_cu].append(
                            f"<url><loc>{cu_cand}</loc><lastmod>{d_wed.isoformat()}</lastmod></url>"
                        )
                        art_html = (
                            f"<!DOCTYPE html><html><head>"
                            f'<meta property="article:published_time" content="{d_wed.isoformat()}T09:30:00+07:00" />'
                            f'<meta name="description" content="{title_txt}" />'
                            f"<title>{title_txt}</title></head><body>"
                            f"<h1>{title_txt}</h1>"
                            f'<article class="fck_detail"><p>{body_txt}</p></article>'
                            f"</body></html>"
                        )
                        self.routes[cu_cand] = (200, art_html)

            for cu, url_entries in urls_by_child.items():
                if not url_entries:
                    # Keep non-target adjacent month sitemap valid XML
                    d_any = dt.date(2026, 11, 20)
                    url_entries = [f"<url><loc>https://example.vn/{d_any.strftime('%Y/%m/%d')}/tin-cu.htm</loc></url>"]
                self.routes[cu] = (
                    200,
                    '<?xml version="1.0" encoding="UTF-8"?><urlset>' + "".join(url_entries) + "</urlset>",
                )

    def get(self, url: str, headers: dict | None = None, timeout: int = 12) -> _MockHTTPResponse:
        if url not in self.routes:
            return _MockHTTPResponse(404, "Not Found")
        st, body = self.routes[url]
        return _MockHTTPResponse(st, body)


class TestP0P1PipelineAndEditorial(unittest.TestCase):
    def test_ict_timestamp_rollover_and_xml_validation(self):
        # UTC evening on Dec 31 rolls into Jan 1 ICT (UTC+7)
        self.assertEqual(parse_timestamp_to_ict_date("2026-12-31T20:30:00Z"), dt.date(2027, 1, 1))
        self.assertEqual(parse_timestamp_to_ict_date("2026-11-30T16:59:59Z"), dt.date(2026, 11, 30))
        self.assertEqual(parse_timestamp_to_ict_date("2026-11-30T17:00:01Z"), dt.date(2026, 12, 1))

        # XML payload validation distinguishes valid XML from HTTP errors, HTML pages, and empty sitemaps
        self.assertEqual(validate_xml_payload("Server Error", 500), (False, "http_500"))
        self.assertEqual(validate_xml_payload("", 200), (False, "empty_body"))
        self.assertEqual(
            validate_xml_payload("<!DOCTYPE html><html><body>Error</body></html>", 200),
            (False, "html_instead_of_xml"),
        )
        self.assertEqual(
            validate_xml_payload('<?xml version="1.0"?><urlset></urlset>', 200),
            (False, "empty_sitemap_zero_locs"),
        )
        self.assertEqual(
            validate_xml_payload('<?xml version="1.0"?><urlset><url><loc>https://a.vn/1.htm</loc></url></urlset>', 200),
            (True, "ok"),
        )

        # URL path publication date takes precedence over later <lastmod> edit date
        sample_xml = """<?xml version="1.0"?>
        <urlset>
          <url>
            <loc>https://cafef.vn/2026/12/13/khung-phap-ly-tai-san-so.htm</loc>
            <lastmod>2026-12-16T08:00:00+07:00</lastmod>
          </url>
        </urlset>"""
        parsed = parse_sitemap_url_blocks(sample_xml)
        self.assertEqual(len(parsed), 1)
        loc, pub_d, src, lm_d = parsed[0]
        self.assertEqual(pub_d, dt.date(2026, 12, 13))
        self.assertEqual(src, "url_path")
        self.assertEqual(lm_d, dt.date(2026, 12, 16))
        self.assertNotEqual(pub_d, lm_d)

    def test_fail_closed_crawl_vs_genuine_zero_and_idempotent_catchup(self):
        with tempfile.TemporaryDirectory() as tmp:
            troot = Path(tmp)
            for sub in ("docs/downloads", "docs/data", "models", "content/legal_reviews/snapshots"):
                (troot / sub).mkdir(parents=True, exist_ok=True)

            # Copy strictly the required files into isolated sandbox
            for dl_fn in (
                "VN_DARU_Weekly_Index.csv",
                "VN_DARU_10Papers_Panel.csv",
                "VN_DARU_Article_Manifest_Public.csv",
                "VN_DARU_v23_Weekly_308wks.csv",
                "tab_licensing_open_questions_ledger.csv",
            ):
                copy_reference_input(REPO_ROOT / "docs" / "downloads" / dl_fn, troot / "docs" / "downloads" / dl_fn)
            for m_fn in ("v22_multitask_models.pkl", "v22_scaling_constants.json", "site_config.json"):
                shutil.copy2(REPO_ROOT / "models" / m_fn, troot / "models" / m_fn)
            shutil.copy2(
                REPO_ROOT / "content" / "legal_reviews" / "review_registry.json",
                troot / "content" / "legal_reviews" / "review_registry.json",
            )
            shutil.copy2(
                REPO_ROOT / "content" / "legal_reviews" / "snapshots" / "2026-11-29.csv",
                troot / "content" / "legal_reviews" / "snapshots" / "2026-11-29.csv",
            )
            (troot / "CHANGELOG.md").write_text("# Changelog\n", encoding="utf-8")

            wk_p = troot / "docs" / "downloads" / "VN_DARU_Weekly_Index.csv"
            p10_p = troot / "docs" / "downloads" / "VN_DARU_10Papers_Panel.csv"
            man_p = troot / "docs" / "downloads" / "VN_DARU_Article_Manifest_Public.csv"
            orig_wk_sha = hashlib.sha256(wk_p.read_bytes()).hexdigest()
            orig_p10_sha = hashlib.sha256(p10_p.read_bytes()).hexdigest()
            orig_man_sha = hashlib.sha256(man_p.read_bytes()).hexdigest()

            # 1. Broken feed (HTTP 503 / HTML / <20% volume collapse) MUST block publication & keep CSVs untouched!
            for mode in ("http_503", "html_captcha", "volume_collapse"):
                bad_sess = _MockNewspaperSession(["2026-12-14"], broken_outlet="VnEconomy", broken_mode=mode)
                with self.assertRaises(RuntimeError):
                    run_incremental_crawl(
                        repo_root=str(troot),
                        now_ict_date=dt.date(2026, 12, 21),
                        session=bad_sess,
                        crawl_only=True,
                    )
                self.assertEqual(hashlib.sha256(wk_p.read_bytes()).hexdigest(), orig_wk_sha)
                self.assertEqual(hashlib.sha256(p10_p.read_bytes()).hexdigest(), orig_p10_sha)
                self.assertEqual(hashlib.sha256(man_p.read_bytes()).hexdigest(), orig_man_sha)

            # 2. Multi-week catch-up (`2026-12-14` genuine zero + `2026-12-21` with 1 domestic uncertainty article)
            daru_body = (
                "Bộ Tài chính và Ủy ban Chứng khoán Nhà nước đang lấy ý kiến dự thảo thông tư hướng dẫn "
                "thí điểm sàn giao dịch tài sản mã hóa tại Việt Nam theo Nghị quyết 05/2025/NQ-CP. "
                "Nhiều doanh nghiệp và ngân hàng còn băn khoăn, lo ngại về khoảng trống pháp lý, vùng xám "
                "và vướng mắc chưa có quy định chi tiết đối với lưu ký tài sản số và tỷ đồng vốn điều lệ."
            )
            good_sess = _MockNewspaperSession(
                ["2026-12-14", "2026-12-21"],
                extra_candidates_by_week={
                    "2026-12-21": [
                        (
                            "VnEconomy",
                            "du-thao-khung-phap-ly-tai-san-ma-hoa-con-nhieu-vuong-mac",
                            "Dự thảo khung pháp lý sàn giao dịch tài sản mã hóa tại Việt Nam còn vướng mắc chưa rõ",
                            daru_body,
                        )
                    ]
                },
            )
            res = run_incremental_crawl(
                repo_root=str(troot),
                now_ict_date=dt.date(2026, 12, 28),
                session=good_sess,
                crawl_only=True,
            )
            self.assertEqual(res["status"], "appended")
            self.assertEqual(res["appended_weeks"], ["2026-12-14", "2026-12-21"])

            wk_after = pd.read_csv(wk_p)
            self.assertEqual(len(wk_after), 312)
            # Genuine zero week `2026-12-14` preserved as 0.00 (not NaN, not blocked)
            r_311 = wk_after[wk_after["week"] == "2026-12-14"].iloc[0]
            self.assertEqual(int(r_311["n_daru_stories"]), 0)
            self.assertEqual(float(r_311["VN_DARU_Realtime_OneSided"]), 0.0)
            self.assertTrue(pd.isna(r_311["VN_DARU"]))
            self.assertEqual(int(r_311["is_provisional"]), 1)

            # Audit JSON recorded with zero prose leaks
            audit_json = json.loads((troot / "docs" / "data" / "crawl_coverage_audit.json").read_text(encoding="utf-8"))
            self.assertTrue(audit_json["all_sources_healthy"])
            self.assertEqual(len(audit_json["weeks"]), 2)
            self.assertEqual(audit_json["weeks"][0]["outlets"][0]["outlet_status"], "ok_zero_candidates")

            sha_after_catchup = hashlib.sha256(wk_p.read_bytes()).hexdigest()

            # 3. Idempotent re-run on same period does NOT append duplicates or alter CSVs
            res_idem = run_incremental_crawl(
                repo_root=str(troot),
                now_ict_date=dt.date(2026, 12, 28),
                session=good_sess,
                crawl_only=True,
            )
            self.assertEqual(res_idem["status"], "up_to_date")
            self.assertEqual(hashlib.sha256(wk_p.read_bytes()).hexdigest(), sha_after_catchup)

            # 4. Late-arriving article check creates pending diff JSON without mutating published CSVs
            late_sess = _MockNewspaperSession(
                ["2026-12-14"],
                extra_candidates_by_week={
                    "2026-12-14": [
                        (
                            "CafeF",
                            "vuong-mac-phap-ly-san-giao-dich-tai-san-so-viet-nam",
                            "Vướng mắc khoảng trống pháp lý thí điểm sàn tài sản số tại Việt Nam",
                            daru_body,
                        )
                    ]
                },
            )
            prop = run_incremental_crawl(
                repo_root=str(troot),
                now_ict_date=dt.date(2026, 12, 28),
                session=late_sess,
                crawl_only=True,
                check_late_arrivals_week="2026-12-14",
            )
            self.assertIn(prop["status"], ("pending_author_review", "no_change"))
            self.assertTrue((troot / "content" / "pending_data_revisions" / "late_arrival_diff_2026-12-14.json").is_file())
            self.assertEqual(hashlib.sha256(wk_p.read_bytes()).hexdigest(), sha_after_catchup)

    def test_workflow_yaml_contract(self):
        wf_p = REPO_ROOT / ".github" / "workflows" / "weekly_update.yml"
        wf = yaml.safe_load(wf_p.read_text(encoding="utf-8"))
        triggers = wf.get("on") or wf.get(True)
        self.assertIn("pull_request", triggers)
        self.assertIn("push", triggers)
        self.assertIn("schedule", triggers)
        self.assertIn("workflow_dispatch", triggers)
        crons = [x["cron"] for x in triggers["schedule"]]
        self.assertIn("0 1 * * 1", crons)
        self.assertIn("17 3 * * 1", crons)
        # Default permissions must be read-only
        self.assertEqual(wf["permissions"], {"contents": "read"})
        # PR job must be read-only and never have pages/contents write
        self.assertEqual(wf["jobs"]["pr-verify"]["permissions"], {"contents": "read"})
        # Deploy job holds pages:write and id-token:write
        self.assertEqual(
            wf["jobs"]["deploy-pages"]["permissions"],
            {"pages": "write", "id-token": "write"},
        )

    def test_notes_governance_draft_unsigned_xss_and_post_approval_drift(self):
        with tempfile.TemporaryDirectory() as tmp:
            troot = Path(tmp)
            (troot / "content" / "notes").mkdir(parents=True)
            (troot / "models").mkdir(parents=True)
            (troot / "docs" / "data" / "period_snapshots").mkdir(parents=True)

            shutil.copy2(REPO_ROOT / "content" / "authors.json", troot / "content" / "authors.json")
            shutil.copy2(REPO_ROOT / "models" / "site_config.json", troot / "models" / "site_config.json")
            snap_src = REPO_ROOT / "docs" / "data" / "period_snapshots" / "2026-12-07.json"
            shutil.copy2(snap_src, troot / "docs" / "data" / "period_snapshots" / "2026-12-07.json")
            snap_obj = json.loads(snap_src.read_text(encoding="utf-8"))
            true_sha = snap_obj["data_fingerprint_sha256"]

            authors_map = load_authors_registry(troot)

            # 1. Draft note -> withheld from public catalog
            draft_p = troot / "content" / "notes" / "2026-12-07.vi.md"
            draft_p.write_text(
                "---\n"
                'week_start: "2026-12-07"\n'
                "published_on: null\n"
                "approved_by: null\n"
                "language: vi\n"
                "author_id: huynh-tan-toi\n"
                "status: draft\n"
                'title: "Bản nháp nội bộ kỳ 07/12 chưa duyệt"\n'
                'report_id: "2026-12-07"\n'
                'ledger_as_of: "2026-11-29"\n'
                "sources:\n"
                '  - "downloads/VN_DARU_Weekly_Index.csv"\n'
                "---\n"
                "Nội dung nháp khoảng hai mươi chữ để kiểm tra hệ thống không bao giờ tự động xuất bản bản nháp lên trang công khai.\n",
                encoding="utf-8",
            )
            cat_draft = load_notes_catalog(troot)
            self.assertEqual(len(cat_draft["approved_notes"]), 0)

            # 2. Declared `approved` without sign-off date/approver -> flagged `unsigned` & withheld
            draft_p.write_text(
                "---\n"
                'week_start: "2026-12-07"\n'
                "published_on: null\n"
                "approved_by: null\n"
                "language: vi\n"
                "author_id: huynh-tan-toi\n"
                "status: approved\n"
                'title: "Bài quên ghi ngày ký duyệt"\n'
                'report_id: "2026-12-07"\n'
                'ledger_as_of: "2026-11-29"\n'
                "sources:\n"
                '  - "downloads/VN_DARU_Weekly_Index.csv"\n'
                "---\n"
                "Nội dung bài viết quá mười lăm từ nhưng thiếu trường ngày ký xuất bản và người duyệt nên phải bị giữ lại.\n",
                encoding="utf-8",
            )
            info_unsigned = inspect_note_file(draft_p, troot, authors_map)
            self.assertFalse(info_unsigned["is_publishable"])
            self.assertEqual(info_unsigned["status_effective"], "unsigned")

            # 3. XSS `<script>` tag or `javascript:` URL -> rejected immediately
            for bad_body in (
                "Đoạn văn có chèn <script>alert(1)</script> nguy hiểm.",
                "Đoạn văn có liên kết [độc hại](javascript:alert(1)) không hợp lệ.",
            ):
                draft_p.write_text(
                    "---\n"
                    'week_start: "2026-12-07"\n'
                    'published_on: "2026-12-14"\n'
                    "approved_by: huynh-tan-toi\n"
                    "language: vi\n"
                    "author_id: huynh-tan-toi\n"
                    "status: approved\n"
                    'title: "Kiểm tra lọc bảo mật"\n'
                    'report_id: "2026-12-07"\n'
                    'ledger_as_of: "2026-11-29"\n'
                    "sources:\n"
                    '  - "downloads/VN_DARU_Weekly_Index.csv"\n'
                    "---\n"
                    + bad_body
                    + "\n",
                    encoding="utf-8",
                )
                with self.assertRaises(ValueError):
                    inspect_note_file(draft_p, troot, authors_map)

            # 4. Properly signed & approved note bound to `data_fingerprint_sha256` -> publishable!
            draft_p.write_text(
                "---\n"
                'week_start: "2026-12-07"\n'
                'published_on: "2026-12-14"\n'
                "approved_by: huynh-tan-toi\n"
                "language: vi\n"
                "author_id: huynh-tan-toi\n"
                "status: approved\n"
                'title: "Năm bài báo giữa tháng 9 phản ánh cùng một dự thảo hay năm vấn đề riêng?"\n'
                'report_id: "2026-12-07"\n'
                'ledger_as_of: "2026-11-29"\n'
                f'data_fingerprint_sha256: "{true_sha}"\n'
                "sources:\n"
                '  - "downloads/VN_DARU_Article_Manifest_Public.csv"\n'
                '  - "downloads/VN_DARU_Weekly_Index.csv"\n'
                "---\n"
                "Trong 13 tuần từ 14/09 đến 13/12/2026, hệ thống ghi nhận **9 bài** gắn nhãn nêu bất định pháp lý, "
                "trong đó 5 bài tập trung vào ngày 16–17/09 trên 4 đầu báo lớn theo [danh mục bài báo](downloads/VN_DARU_Article_Manifest_Public.csv).\n",
                encoding="utf-8",
            )
            # Bind approval to the exact note as well as the dataset.
            before = inspect_note_file(draft_p, troot, authors_map)
            self.assertFalse(before["is_publishable"])
            signed = draft_p.read_text(encoding="utf-8").replace(
                "data_fingerprint_sha256:", f'note_fingerprint_sha256: "{before["computed_note_fingerprint_sha256"]}"\ndata_fingerprint_sha256:'
            )
            for bad in (signed.replace(true_sha, ""), signed.replace('report_id: "2026-12-07"', ''),
                        signed.replace('ledger_as_of: "2026-11-29"', ''), signed + " Edited body."):
                draft_p.write_text(bad, encoding="utf-8")
                self.assertFalse(inspect_note_file(draft_p, troot, authors_map)["is_publishable"])
            draft_p.write_text(signed, encoding="utf-8")
            cat_ok = load_notes_catalog(troot)
            self.assertEqual(len(cat_ok["approved_notes"]), 1)
            pub_note = cat_ok["approved_notes"][0]
            self.assertEqual(pub_note["author"]["name_vi"], "Huỳnh Tấn Tới")
            self.assertIn("<strong>9 bài</strong>", pub_note["body_html"])

            # 5. Post-approval data change (`data_fingerprint_sha256` mutated after sign-off) -> `needs_reapproval`!
            snap_mut = dict(snap_obj)
            snap_mut["data_fingerprint_sha256"] = "f" * 64
            (troot / "docs" / "data" / "period_snapshots" / "2026-12-07.json").write_text(
                json.dumps(snap_mut), encoding="utf-8"
            )
            cat_drift = load_notes_catalog(troot)
            self.assertEqual(len(cat_drift["approved_notes"]), 0)
            self.assertEqual(cat_drift["audit_summary"][0]["status_effective"], "needs_reapproval")

    def test_blind_stratified_review_sampler_and_evaluator(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "review_pkg_3strata"
            key_3 = build_blind_review_package(
                repo_root=REPO_ROOT,
                out_dir=out_dir,
                start_week="2026-09-14",
                end_week="2026-12-07",
                max_daru=50,
                n_dara_non_daru=10,
                n_non_dara=8,
                seed=42,
            )
            self.assertFalse(key_3["out_of_filter_frame_included"])
            # All 9 DARU articles in the 13-week reference window must be included in Stratum 1
            s1_summary = key_3["strata_summary"][0]
            self.assertEqual(s1_summary["N_frame"], 9)
            self.assertEqual(s1_summary["n_sampled"], 9)
            self.assertEqual(s1_summary["inclusion_prob"], 1.0)

            # Blind coder sheets must hide all machine predictions & stratum columns
            coder_a_df = pd.read_csv(out_dir / "coder_A_blind.csv")
            for forbidden_col in ("pred_3_is_vn_strict_u", "prob_3_is_vn_strict_u", "stratum", "_stratum"):
                self.assertNotIn(forbidden_col, coder_a_df.columns)

            # Reading packet groups the 16-17/09 cluster for manual statutory cross-checking
            pkt_txt = (out_dir / "reading_packet.md").read_text(encoding="utf-8")
            self.assertIn("2026-09-16", pkt_txt)
            self.assertIn("2026-09-17", pkt_txt)

            # Also test 4-stratum mode with an unfiltered out-of-keyword sitemap URL frame
            raw_frame_csv = Path(tmp) / "raw_sitemap_frame.csv"
            with raw_frame_csv.open("w", encoding="utf-8", newline="\n") as f_rf:
                w = csv.DictWriter(f_rf, fieldnames=["pub_date", "week", "sitemap_paper", "url"], lineterminator="\n")
                w.writeheader()
                for idx in range(20):
                    w.writerow(
                        {
                            "pub_date": "2026-12-09",
                            "week": "2026-12-07",
                            "sitemap_paper": "TuoiTre",
                            "url": f"https://tuoitre.vn/2026/12/09/tin-ngoai-bo-loc-tu-khoa-{idx}.htm",
                        }
                    )
            out_dir_4 = Path(tmp) / "review_pkg_4strata"
            key_4 = build_blind_review_package(
                repo_root=REPO_ROOT,
                out_dir=out_dir_4,
                start_week="2026-09-14",
                end_week="2026-12-07",
                n_dara_non_daru=6,
                n_non_dara=6,
                n_out_of_filter=5,
                raw_sitemap_frame_csv=raw_frame_csv,
                seed=99,
            )
            self.assertTrue(key_4["out_of_filter_frame_included"])
            self.assertEqual(key_4["strata_summary"][3]["n_sampled"], 5)
            self.assertAlmostEqual(key_4["strata_summary"][3]["inclusion_prob"], 5 / 20)

            # Simulate dual-coder completion + adjudication & evaluate metrics
            ca_df = pd.read_csv(out_dir_4 / "coder_A_blind.csv")
            cb_df = pd.read_csv(out_dir_4 / "coder_B_blind.csv")
            adj_df = pd.read_csv(out_dir_4 / "adjudication_template.csv")
            key_map = {it["sample_id"]: it for it in key_4["items"]}

            for i in range(len(adj_df)):
                sid = adj_df.loc[i, "sample_id"]
                m_pred = key_map[sid]["machine_pred_3_is_vn_strict_u"]
                # Introduce realistic human findings: 2 FPs among machine DARU, 1 FN among non-DARU
                h_val = (0 if i % 4 == 0 else 1) if m_pred == 1 else (1 if i == 3 else 0)
                ca_df.loc[i, "human_3_is_vn_strict_u"] = h_val
                cb_df.loc[i, "human_3_is_vn_strict_u"] = 1 - h_val if i in (0, 1) else h_val
                adj_df.loc[i, "adjudicated_3_is_vn_strict_u"] = h_val

            ca_done = Path(tmp) / "ca_done.csv"
            cb_done = Path(tmp) / "cb_done.csv"
            adj_done = Path(tmp) / "adj_done.csv"
            ca_df.to_csv(ca_done, index=False)
            cb_df.to_csv(cb_done, index=False)
            adj_df.to_csv(adj_done, index=False)

            ev = evaluate_adjudicated_sample(
                out_dir_4 / "sampling_frame_key.json",
                adj_done,
                coder_a_csv=ca_done,
                coder_b_csv=cb_done,
            )
            self.assertEqual(ev["inter_coder_pre_adjudication"]["n_disagreements"], 2)
            self.assertIsNotNone(ev["overall"]["precision_unweighted"])
            self.assertIsNotNone(ev["overall"]["precision_design_weighted"])
            self.assertIsNotNone(ev["overall"]["recall_design_weighted"])
            self.assertIn("out_of_filter_url", ev["by_content_tier"])
            # Tier `out_of_filter_url` has 0 machine positives -> precision must be None (no division by zero!)
            self.assertIsNone(ev["by_content_tier"]["out_of_filter_url"]["precision_unweighted"])


if __name__ == "__main__":
    unittest.main()
