"""Scenario tests. Run from the project root:  python -m unittest discover -s tests -v

Covers: report shapes (one bug, many, empty, junk input, legacy files), every kind of image
reference (assets, WebP, absolute path, quoted path, file:// URI, data URI, EXIF rotation, huge,
corrupt, missing, unreachable URL, SVG), both PDF engines, Word output, RTL text, settings and the
editor API.
"""
import base64
import copy
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from docx import Document  # noqa: E402
from PIL import Image  # noqa: E402

import exporters.pdf_export as pdf_export  # noqa: E402
from app.model import normalize, validate  # noqa: E402
from app.render import render_html  # noqa: E402
from exporters.pdf_export import build_pdf, find_browser  # noqa: E402
from exporters.word_export import build_docx  # noqa: E402

EXAMPLE = json.loads((ROOT / "reports" / "example_report.json").read_text(encoding="utf-8"))
HAS_PDFIMAGES = shutil.which("pdfimages") is not None
HAS_PDFINFO = shutil.which("pdfinfo") is not None


def one_bug(**changes):
    d = copy.deepcopy(EXAMPLE)
    d["bugs"] = d["bugs"][:1]
    d["bugs"][0].update(changes)
    return d


def pdf_image_count(pdf: bytes) -> int:
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
        f.write(pdf)
    try:
        out = subprocess.run(["pdfimages", "-list", f.name], capture_output=True, text=True).stdout
        return max(0, len(out.strip().splitlines()) - 2)
    finally:
        os.unlink(f.name)


def pdf_info(pdf: bytes) -> str:
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
        f.write(pdf)
    try:
        return subprocess.run(["pdfinfo", f.name], capture_output=True, text=True).stdout
    finally:
        os.unlink(f.name)


def docx_image_count(docx: bytes) -> int:
    return len(Document(io.BytesIO(docx)).inline_shapes)


class Engines:
    """Run a PDF export with WeasyPrint or forced to the Chrome/Edge fallback."""

    @staticmethod
    def browser(data):
        os.environ["PDF_ENGINE"] = "browser"
        try:
            return build_pdf(data)
        finally:
            os.environ.pop("PDF_ENGINE", None)

    @staticmethod
    def weasy(data):
        os.environ["PDF_ENGINE"] = "weasyprint"
        try:
            return build_pdf(data)
        finally:
            os.environ.pop("PDF_ENGINE", None)


class ImageScenarios(unittest.TestCase):
    """The bug that started this: images must show up in every PDF engine and in Word."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="bugreport test ünï "))  # spaces + non-ASCII on purpose
        Image.new("RGB", (640, 360), (200, 40, 40)).save(cls.tmp / "outside project.png")
        rotated = Image.new("RGB", (400, 200), (30, 120, 200))
        exif = rotated.getexif()
        exif[0x0112] = 6  # rotate 90 on display
        rotated.save(cls.tmp / "phone.jpg", exif=exif)
        Image.effect_noise((5000, 3000), 40).convert("RGB").save(cls.tmp / "huge.png")
        (cls.tmp / "corrupt.png").write_bytes(b"\x89PNG not really")
        (cls.tmp / "diagram.svg").write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" width="200" height="100"><rect width="200" height="100" fill="#1d4ed8"/></svg>')
        buf = io.BytesIO()
        Image.new("RGB", (120, 80), (20, 160, 90)).save(buf, "PNG")
        cls.data_uri = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def report_with(self, paths):
        return one_bug(evidence=[{"type": "image", "caption": f"img {i}", "path": p} for i, p in enumerate(paths)])

    def good_paths(self):
        return [
            "assets/screenshots/sample_missing_texture.png",       # project asset
            "assets/screenshots/sample_inventory_tall.webp",        # WebP -> converted
            str(self.tmp / "outside project.png"),                  # absolute path with spaces
            f'"{self.tmp / "outside project.png"}"',                # Windows "Copy as path" quotes
            (self.tmp / "phone.jpg").as_uri(),                      # file:// URI, EXIF rotated JPEG
            str(self.tmp / "huge.png"),                             # 5000 px -> downscaled
            self.data_uri,                                          # pasted data URI
        ]

    def test_pdf_html_is_self_contained(self):
        html = render_html(self.report_with(self.good_paths()), mode="chrome")
        srcs = re.findall(r'<img[^>]+src="([^"]+)"', html)
        img_srcs = [s for s in srcs if "branding" not in s]
        self.assertTrue(img_srcs)
        for src in srcs:
            self.assertTrue(src.startswith("data:image/"), src[:60])

    def test_images_in_weasyprint_pdf(self):
        if not HAS_PDFIMAGES:
            self.skipTest("pdfimages not installed")
        pdf = Engines.weasy(self.report_with(self.good_paths()))
        self.assertGreaterEqual(pdf_image_count(pdf), len(self.good_paths()))

    def test_images_in_browser_pdf(self):
        if not find_browser():
            self.skipTest("no Chrome/Edge installed")
        if not HAS_PDFIMAGES:
            self.skipTest("pdfimages not installed")
        pdf = Engines.browser(self.report_with(self.good_paths()))
        self.assertGreaterEqual(pdf_image_count(pdf), len(self.good_paths()))

    def test_images_in_docx(self):
        docx = build_docx(self.report_with(self.good_paths()))
        # +1 for the logo in the title band
        self.assertEqual(docx_image_count(docx), len(self.good_paths()) + 1)

    def test_huge_image_is_downscaled(self):
        docx = build_docx(self.report_with([str(self.tmp / "huge.png")]))
        self.assertLess(len(docx), 8_000_000)

    def test_exif_rotation_applied(self):
        n = normalize(self.report_with([str(self.tmp / "phone.jpg")]), mode="docx")
        f = n["bugs"][0]["evidence"][0]["file"]
        with Image.open(f) as im:
            self.assertGreater(im.height, im.width)  # 400x200 rotated to portrait

    def test_bad_images_degrade_gracefully(self):
        bad = [str(self.tmp / "corrupt.png"), "assets/screenshots/nope.png", "http://127.0.0.1:9/unreachable.png",
               str(self.tmp / "diagram.svg")]
        d = self.report_with(bad)
        self.assertTrue(build_docx(d).startswith(b"PK"))
        self.assertTrue(Engines.weasy(d).startswith(b"%PDF"))
        checks = [c["message"] for c in validate(d)]
        self.assertTrue(any("not found" in m for m in checks))
        html = render_html(d, mode="pdf")
        self.assertIn("file not found", html)


class ReportShapes(unittest.TestCase):
    def test_one_bug_has_no_overview(self):
        html = render_html(one_bug())
        self.assertNotIn("Issues at a Glance", html)
        self.assertIn("Bug Details", html)

    def test_many_bugs(self):
        html = render_html(EXAMPLE)
        self.assertIn("Issues at a Glance", html)
        docx = build_docx(EXAMPLE)
        doc = Document(io.BytesIO(docx))
        text = "\n".join(p.text for p in doc.paragraphs) + "\n".join(
            c.text for t in doc.tables for r in t.rows for c in r.cells)
        for b in EXAMPLE["bugs"]:
            self.assertIn(b["title"], text)

    def test_empty_and_junk_input(self):
        for data in ({}, None, [], {"report": "x", "bugs": "y", "settings": 5}, {"bugs": [None, 3, {}]},
                     {"bugs": [{"steps": "a\nb", "evidence": [None, "x", {"path": None}]}]}):
            self.assertTrue(build_docx(data).startswith(b"PK"))
            self.assertTrue(render_html(data))
        self.assertTrue(Engines.weasy({}).startswith(b"%PDF"))

    def test_legacy_v1_file(self):
        legacy = {"report": {"game_title": "Old"}, "bugs": [{"title": "t", "status": "Open", "steps": "one\ntwo"}]}
        n = normalize(legacy)
        self.assertEqual(n["bugs"][0]["steps"], ["one", "two"])
        self.assertNotIn("status", n["bugs"][0])

    def test_long_steps_paginate(self):
        from weasyprint import HTML

        d = one_bug(steps=[f"Step {i}: " + "do the thing " * 14 for i in range(1, 45)])
        pages = HTML(string=render_html(d, mode="pdf")).render().pages
        self.assertGreaterEqual(len(pages), 3)

    def test_html_escaping(self):
        html = render_html(one_bug(title="<script>alert(1)</script>"))
        self.assertNotIn("<script>alert(1)</script>", html)


class SettingsAndLanguages(unittest.TestCase):
    def test_letter_paper(self):
        d = one_bug()
        d["settings"]["paper"] = "Letter"
        sec = Document(io.BytesIO(build_docx(d))).sections[0]
        self.assertAlmostEqual(sec.page_width.mm, 215.9, delta=0.5)
        if HAS_PDFINFO:
            self.assertIn("612 x 792", pdf_info(Engines.weasy(d)))

    def test_page_break_per_bug(self):
        from weasyprint import HTML

        d = copy.deepcopy(EXAMPLE)
        before = len(HTML(string=render_html(d, mode="pdf")).render().pages)
        d["settings"]["page_break_per_bug"] = True
        after = len(HTML(string=render_html(d, mode="pdf")).render().pages)
        self.assertGreaterEqual(after, before)
        self.assertIn(".bug + .bug { break-before: page; }", render_html(d, mode="pdf"))

    def test_theme_and_confidential(self):
        d = one_bug()
        d["settings"].update(theme="teal", confidential="Under NDA")
        html = render_html(d, mode="pdf")
        self.assertIn("#0F766E", html)
        self.assertIn("Under NDA", html)
        docx = build_docx(d)
        footer = Document(io.BytesIO(docx)).sections[0].footer.paragraphs[0].text
        self.assertIn("Under NDA", footer)

    def test_unknown_settings_fall_back(self):
        d = one_bug()
        d["settings"] = {"paper": "A0", "theme": "rainbow", "logo": "missing.png"}
        n = normalize(d)
        self.assertEqual(n["settings"]["paper"], "A4")
        self.assertEqual(n["settings"]["theme"], "navy")
        self.assertTrue(build_docx(d).startswith(b"PK"))

    def test_persian_rtl(self):
        d = one_bug(title="بازی هنگام بارگذاری مرحله کرش می‌کند",
                    steps=["بازی را اجرا کنید", "به مرحله سوم بروید"],
                    expected="مرحله باید بدون خطا بارگذاری شود")
        html = render_html(d, mode="pdf")
        self.assertIn('dir="rtl"', html)
        docx = build_docx(d)
        xml = Document(io.BytesIO(docx)).element.xml
        self.assertIn("w:bidi", xml)
        self.assertIn("w:rtl", xml)
        self.assertTrue(Engines.weasy(d).startswith(b"%PDF"))


class PdfFallback(unittest.TestCase):
    def test_falls_back_when_weasyprint_breaks(self):
        if not find_browser():
            self.skipTest("no Chrome/Edge installed")
        original = pdf_export._weasyprint_pdf

        def boom(*_a, **_k):
            raise OSError("cannot load library 'C:\\Program Files\\Tesseract-OCR\\libgobject-2.0-0.dll': error 0x7e")

        pdf_export._weasyprint_pdf = boom
        try:
            pdf = build_pdf(EXAMPLE)
            self.assertTrue(pdf.startswith(b"%PDF"))
            if HAS_PDFIMAGES:
                self.assertGreaterEqual(pdf_image_count(pdf), 4)  # logo + 3 screenshots
        finally:
            pdf_export._weasyprint_pdf = original


class EditorApi(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from main import create_app

        cls.client = create_app().test_client()
        cls.created = []

    @classmethod
    def tearDownClass(cls):
        for p in cls.created:
            Path(ROOT / p).unlink(missing_ok=True)

    def test_pages_and_schema(self):
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get("/api/schema").get_json()["schema_version"], 3)
        self.assertEqual(self.client.get("/api/example").status_code, 200)

    def test_preview_returns_structured_checks(self):
        res = self.client.post("/api/preview", json={"bugs": [{}]}).get_json()
        self.assertIn("html", res)
        self.assertTrue(all({"message", "bug", "field"} <= set(c) for c in res["checks"]))

    def test_upload_and_import_path(self):
        buf = io.BytesIO()
        Image.new("RGB", (50, 50)).save(buf, "PNG")
        buf.seek(0)
        res = self.client.post("/api/upload", data={"files": (buf, "اسکرین شات.png")}, content_type="multipart/form-data")
        item = res.get_json()["files"][0]
        self.created.append(item["path"])
        self.assertEqual(item["type"], "image")
        self.assertEqual(self.client.get("/" + item["path"]).status_code, 200)

        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "crash.log"
            src.write_text("FATAL boom", encoding="utf-8")
            res = self.client.post("/api/import-path", json={"path": f'"{src}"'}).get_json()
            self.created.append(res["path"])
            self.assertEqual(res["type"], "log")
            self.assertIn("FATAL", res["text"])
        self.assertEqual(self.client.post("/api/import-path", json={"path": "/nope/x.png"}).status_code, 404)

    def test_local_file_is_restricted(self):
        self.assertEqual(self.client.get("/local-file", query_string={"path": str(ROOT / "main.py")}).status_code, 404)
        self.assertEqual(self.client.get("/assets/../main.py").status_code, 404)

    def test_draft_roundtrip(self):
        from app.model import REPORTS_DIR

        draft = REPORTS_DIR / "_draft.json"
        backup = draft.read_bytes() if draft.exists() else None
        try:
            self.assertEqual(self.client.put("/api/draft", json={"report": {"game_title": "X"}, "bugs": []}).status_code, 200)
            self.assertEqual(self.client.get("/api/draft").get_json()["report"]["game_title"], "X")
        finally:
            if backup is None:
                draft.unlink(missing_ok=True)
            else:
                draft.write_bytes(backup)

    def test_exports_with_unicode_filename(self):
        d = one_bug()
        d["report"]["game_title"] = "ستاره دنباله‌دار"
        res = self.client.post("/export/docx", json=d)
        self.assertEqual(res.status_code, 200)
        self.assertIn("filename*=UTF-8''", res.headers["Content-Disposition"])
        res = self.client.post("/export/pdf", json=d)
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.data.startswith(b"%PDF"))


if __name__ == "__main__":
    unittest.main()
