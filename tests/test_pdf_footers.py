from pathlib import Path
import tempfile
import unittest

import pymupdf

from tools.verify_site_build import verify_pdf_file


class TestBulletinFooters(unittest.TestCase):
    def test_footer_is_present_and_separate_from_the_body(self):
        with tempfile.TemporaryDirectory() as tmp:
            for label, y, expected in [
                ("Page", 710, None),
                ("Trang", 797, "overlaps footer"),
                ("", 710, "missing or duplicate footer"),
            ]:
                with self.subTest(label=label, y=y):
                    path = Path(tmp) / f"bulletin-{y}-{label}.pdf"
                    with pymupdf.open() as pdf:
                        for n in (1, 2):
                            page = pdf.new_page()
                            page.insert_text((40, y), "Body text")
                            if label:
                                page.insert_text((40, 800), f"{label} {n} / 2")
                        pdf.save(path)
                    errors = verify_pdf_file(path)
                    if expected:
                        self.assertTrue(any(expected in e for e in errors), errors)
                    else:
                        self.assertFalse(any("footer" in e for e in errors), errors)
