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

    def test_optional_element_field_in_exports(self):
        d = one_bug(element='AXButton "Sign In" at {512, 340, 120×44}')
        normalized = normalize(d)
        self.assertEqual(normalized["bugs"][0]["element"], 'AXButton "Sign In" at {512, 340, 120×44}')
        html = render_html(d, mode="pdf")
        self.assertIn("Element", html)
        self.assertIn("AXButton", html)
        self.assertIn("Sign In", html)
        doc = Document(io.BytesIO(build_docx(d)))
        body = "\\n".join(p.text for p in doc.paragraphs)
        tables = "\\n".join(c.text for table in doc.tables for row in table.rows for c in row.cells)
        self.assertIn("ELEMENT", body + tables)
        self.assertIn('AXButton "Sign In" at {512, 340, 120×44}', body + tables)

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


class SaveAsSystem(unittest.TestCase):
    """Save / Save as / Open with a chosen folder and name."""

    def setUp(self):
        import main

        self.main = main
        self.tmp = Path(tempfile.mkdtemp(prefix="bugreport_saveas_"))
        self.folder = self.tmp / "گزارش ها" / "QA Reports"  # non-ASCII folder with spaces
        self.folder.mkdir(parents=True)
        self._prefs = main.PREFS_PATH
        main.PREFS_PATH = self.tmp / "_prefs.json"
        self.client = main.create_app().test_client()

    def tearDown(self):
        self.main.PREFS_PATH = self._prefs
        os.environ.pop("BUGREPORT_DIALOG_STUB", None)
        os.environ.pop("BUGREPORT_DIALOG_STUB_OPEN", None)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def save(self, kind, path, data=None):
        return self.client.post("/api/files/save", json={"kind": kind, "path": str(path), "data": data or one_bug()})

    def test_save_all_three_kinds_to_chosen_folder(self):
        for kind, magic in (("pdf", b"%PDF"), ("docx", b"PK"), ("json", b"{")):
            res = self.save(kind, self.folder / f"Starfall build 12.{kind}")
            self.assertEqual(res.status_code, 200, res.get_data(as_text=True))
            out = Path(res.get_json()["file"]["path"])
            self.assertEqual(out.parent, self.folder)
            self.assertTrue(out.read_bytes().startswith(magic), kind)
        self.assertEqual(list(self.folder.glob("*.tmp")), [], "no temp files left behind")
        state = self.client.get("/api/files/state").get_json()
        self.assertEqual(Path(state["current"]["path"]).name, "Starfall build 12.json")
        self.assertEqual(Path(state["last_dir"]["pdf"]), self.folder)

    def test_missing_extension_is_added_and_overwrite_works(self):
        first = self.save("pdf", self.folder / "report").get_json()["file"]
        self.assertTrue(first["name"].endswith(".pdf"))
        again = self.save("pdf", self.folder / "report.PDF.txt")
        self.assertEqual(again.status_code, 200)
        self.assertTrue(again.get_json()["file"]["name"].endswith(".txt.pdf"))
        self.assertEqual(self.save("pdf", self.folder / "report.pdf").status_code, 200)

    def test_bad_targets_are_refused_with_clear_messages(self):
        res = self.save("pdf", self.tmp / "no_such_folder" / "x.pdf")
        self.assertEqual(res.status_code, 400)
        self.assertIn("doesn't exist", res.get_json()["error"])
        self.assertEqual(self.save("pdf", "relative/x.pdf").status_code, 400)
        self.assertEqual(self.client.post("/api/files/save", json={"kind": "exe", "path": str(self.folder / "x")}).status_code, 400)

    @unittest.skipIf(os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0), "needs a non-root POSIX user")
    def test_read_only_folder_gives_friendly_error(self):
        locked = self.tmp / "locked"
        locked.mkdir()
        locked.chmod(0o500)
        try:
            res = self.save("docx", locked / "x.docx")
            self.assertEqual(res.status_code, 500)
            self.assertIn("open in Word", res.get_json()["error"])
        finally:
            locked.chmod(0o700)

    def test_pick_uses_dialog_and_fixes_extension(self):
        os.environ["BUGREPORT_DIALOG_STUB"] = str(self.folder)
        res = self.client.post("/api/files/pick", json={"mode": "save", "kind": "docx", "name": 'Bad:name?<x>'}).get_json()
        self.assertEqual(res["status"], "ok")
        self.assertEqual(Path(res["path"]).parent, self.folder)
        self.assertTrue(res["path"].endswith(".docx"))
        self.assertNotRegex(Path(res["path"]).name, r'[:?<>]')

    def test_open_report_elsewhere_resolves_its_images(self):
        elsewhere = self.tmp / "shared" / "bugs"
        (elsewhere / "shots").mkdir(parents=True)
        Image.new("RGB", (80, 60), "red").save(elsewhere / "shots" / "crash.png")
        data = one_bug()
        data["bugs"][0]["evidence"] = [{"type": "image", "path": "shots/crash.png", "caption": "Crash"}]
        report = elsewhere / "harbor.json"
        report.write_text(json.dumps(data), encoding="utf-8")

        os.environ["BUGREPORT_DIALOG_STUB"] = str(self.folder)
        os.environ["BUGREPORT_DIALOG_STUB_OPEN"] = str(report)
        pick = self.client.post("/api/files/pick", json={"mode": "open", "kind": "json"}).get_json()
        opened = self.client.post("/api/files/open", json={"path": pick["path"]}).get_json()
        self.assertEqual(opened["file"]["name"], "harbor.json")
        checks = self.client.post("/api/preview", json=opened["data"]).get_json()["checks"]
        self.assertFalse([c for c in checks if "not found" in c["message"]], checks)
        pdf = self.save("pdf", self.folder / "harbor.pdf", opened["data"])
        self.assertEqual(pdf.status_code, 200)
        if HAS_PDFIMAGES:
            listing = subprocess.run(["pdfimages", "-list", str(self.folder / "harbor.pdf")], capture_output=True, text=True).stdout
            self.assertGreaterEqual(len(listing.strip().splitlines()) - 2, 1)

        self.client.post("/api/files/close")
        self.assertIsNone(self.client.get("/api/files/state").get_json()["current"])

    def test_open_refuses_non_reports(self):
        junk = self.tmp / "package.json"
        junk.write_text('{"name": "x"}', encoding="utf-8")
        self.assertEqual(self.client.post("/api/files/open", json={"path": str(junk)}).status_code, 400)
        self.assertEqual(self.client.post("/api/files/open", json={"path": str(self.tmp / "nope.json")}).status_code, 404)

    def test_remote_and_cross_site_requests_blocked(self):
        remote = {"REMOTE_ADDR": "192.168.1.50"}
        res = self.client.post("/api/files/save", json={"kind": "pdf", "path": str(self.folder / "x.pdf"), "data": {}}, environ_base=remote)
        self.assertEqual(res.status_code, 403)
        pick = self.client.post("/api/files/pick", json={"mode": "save", "kind": "pdf"}, environ_base=remote).get_json()
        self.assertEqual(pick["status"], "unavailable")
        evil = self.client.post("/api/files/save", json={"kind": "pdf", "path": str(self.folder / "x.pdf"), "data": {}},
                                headers={"Origin": "https://evil.example"})
        self.assertEqual(evil.status_code, 403)
        self.assertFalse((self.folder / "x.pdf").exists())
        self.assertEqual(self.client.post("/export/json", json=one_bug()).status_code, 200)

    @unittest.skipUnless(sys.platform.startswith("linux") and not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")),
                         "only meaningful on a Linux box with no desktop")
    def test_headless_server_reports_no_dialog(self):
        from app import filedialog

        res = filedialog.ask("save", "pdf", "x.pdf", str(self.folder))
        self.assertEqual(res["status"], "unavailable")


if __name__ == "__main__":
    unittest.main()