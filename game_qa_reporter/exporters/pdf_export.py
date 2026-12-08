"""PDF export with two engines.

1. WeasyPrint: best typography, needs Pango/GTK system libraries.
2. Headless Microsoft Edge or Google Chrome: used automatically when WeasyPrint can't load
   or fails. Every Windows PC has Edge, so PDF export works there with no extra install.

Both engines get the same self-contained HTML: images are embedded as data URIs, so they
never depend on file:// access, path quoting, OneDrive folders or the browser's sandbox.

Environment overrides:
  PDF_ENGINE=browser | weasyprint   force one engine
  BROWSER_PATH=C:\\path\\to\\msedge.exe   use a specific browser
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from app.render import render_html

BROWSER_NAMES = [
    "msedge", "chrome", "google-chrome", "google-chrome-stable", "chromium", "chromium-browser",
    "microsoft-edge", "microsoft-edge-stable", "brave-browser", "chrome-headless-shell",
]


def _browser_paths() -> list[Path]:
    paths = []
    for env in ("PROGRAMFILES(X86)", "PROGRAMFILES", "LOCALAPPDATA"):
        base = os.environ.get(env)
        if base:
            paths += [
                Path(base) / "Microsoft" / "Edge" / "Application" / "msedge.exe",
                Path(base) / "Google" / "Chrome" / "Application" / "chrome.exe",
                Path(base) / "BraveSoftware" / "Brave-Browser" / "Application" / "brave.exe",
            ]
    paths += [
        Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
        Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
        Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
        Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
        Path("/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"),
        Path("/Applications/Chromium.app/Contents/MacOS/Chromium"),
        Path("/Applications/Brave Browser.app/Contents/MacOS/Brave Browser"),
    ]
    return paths


def find_browser() -> str | None:
    """Path to Edge/Chrome/Chromium/Brave, or None."""
    override = os.environ.get("BROWSER_PATH", "").strip().strip('"')
    if override and Path(override).is_file():
        return override
    for path in _browser_paths():
        try:
            if path.is_file():
                return str(path)
        except OSError:
            continue
    for name in BROWSER_NAMES:
        found = shutil.which(name)
        if found:
            return found
    return None


def _weasyprint_pdf(data: dict, base_dir=None) -> bytes:
    from weasyprint import HTML  # ImportError/OSError when the GTK libraries can't load

    html = render_html(data, mode="pdf", base_dir=base_dir)
    return HTML(string=html).write_pdf()


def _browser_pdf(data: dict, browser: str, base_dir=None) -> bytes:
    html = render_html(data, mode="chrome", base_dir=base_dir)
    work = Path(tempfile.mkdtemp(prefix="bugreport_pdf_"))
    src, out, profile = work / "report.html", work / "report.pdf", work / "profile"
    src.write_text(html, encoding="utf-8")
    cmd = [
        browser, "--headless=new", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
        "--no-first-run", "--no-default-browser-check", "--disable-extensions",
        "--disable-background-networking", "--disable-sync",
        "--no-pdf-header-footer", "--print-to-pdf-no-header",
        f"--user-data-dir={profile}",          # own profile: works while Edge/Chrome is already open
        "--virtual-time-budget=10000",          # let every image decode before printing
        f"--print-to-pdf={out}",
        src.as_uri(),
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, timeout=120, check=False)
        # Some Windows launchers return before the file is flushed: wait briefly for it.
        deadline = time.time() + 15
        last = -1
        while time.time() < deadline:
            size = out.stat().st_size if out.is_file() else -1
            if size > 500 and size == last:
                break
            last = size
            time.sleep(0.3)
        if not out.is_file() or out.stat().st_size < 500:
            detail = (proc.stderr or b"").decode("utf-8", "replace").strip().splitlines()[-1:] or [""]
            raise RuntimeError(f"{Path(browser).name} did not produce a PDF. {detail[0]}")
        return out.read_bytes()
    finally:
        shutil.rmtree(work, ignore_errors=True)


def build_pdf(data: dict, out_path: str | Path | None = None, base_dir=None) -> bytes:
    """Render a report dict to PDF bytes; also writes to out_path when given."""
    engine = os.environ.get("PDF_ENGINE", "").strip().lower()
    pdf = None
    weasy_error: Exception | None = None

    if engine != "browser":
        try:
            pdf = _weasyprint_pdf(data, base_dir)
        except Exception as exc:  # missing DLLs, bad fonts, anything: fall back to the browser
            weasy_error = exc
            if engine == "weasyprint":
                raise RuntimeError(f"WeasyPrint failed: {exc}") from exc

    if pdf is None:
        browser = find_browser()
        if not browser:
            hint = f" (WeasyPrint said: {weasy_error})" if weasy_error else ""
            raise RuntimeError(
                "PDF export needs Microsoft Edge, Google Chrome or WeasyPrint. None could be used. "
                "Install Chrome or Edge, or set BROWSER_PATH to the browser's .exe." + hint
            )
        if weasy_error:
            print(f"[pdf] WeasyPrint unavailable ({type(weasy_error).__name__}); using {Path(browser).name}", file=sys.stderr)
        pdf = _browser_pdf(data, browser, base_dir)

    if out_path:
        Path(out_path).write_bytes(pdf)
    return pdf
