"""Renders a report to the standalone HTML used by the live preview and both PDF engines."""
from __future__ import annotations

from datetime import date

from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup, escape

from .model import APP_DIR, normalize, text_dir

_env = Environment(
    loader=FileSystemLoader(APP_DIR / "templates"),
    autoescape=select_autoescape(["html"]),
    trim_blocks=True,
    lstrip_blocks=True,
)


def _nl2br(value: str) -> Markup:
    return Markup("<br>").join(escape(line) for line in (value or "").split("\n"))


_env.filters["nl2br"] = _nl2br
_env.filters["textdir"] = text_dir


def _css() -> str:
    css_dir = APP_DIR / "static" / "css"
    return "\n".join((css_dir / n).read_text(encoding="utf-8") for n in ("report.css", "print.css"))


def _css_string(value: str) -> str:
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ") + '"'


def _dynamic_css(model: dict, mode: str) -> str:
    s = model["settings"]
    c = s["colors"]
    paper = s["paper_size"]
    rules = [
        f":root {{ --navy: {c['dark']}; --blue: {c['accent']}; --blue-soft: {c['soft']}; }}",
        f"@page {{ size: {paper['width_mm']}mm {paper['height_mm']}mm; }}",
    ]
    footer_left = s["confidential"] or "Bug Report"
    rules.append(f"@page {{ @bottom-left {{ content: {_css_string(footer_left)}; }} }}")
    if mode == "chrome":
        # Chrome has no string-set/string(), so the running header text is written in directly.
        rep = model["report"]
        title = (rep["game_title"] or "Bug Report") + (f"  \u00b7  {rep['build_version']}" if rep["build_version"] else "")
        rules.append(f"@page {{ @top-left {{ content: {_css_string(title)}; }} }}")
        rules.append("@page :first { @top-left { content: none; } }")
    if s["page_break_per_bug"]:
        rules.append("@media print { .bug + .bug { break-before: page; } }")
    return "\n".join(rules)


def render_html(data: dict | None, mode: str = "preview", base_dir=None) -> str:
    """mode: 'preview' (served URLs), 'pdf' (WeasyPrint) or 'chrome' (Edge/Chrome print).

    In the PDF modes every image is inlined as a data URI, so the HTML is fully self-contained.
    """
    model = normalize(data, mode=mode, base_dir=base_dir)
    return _env.get_template("report.html").render(
        css=_css() + "\n" + _dynamic_css(model, mode),
        mode=mode,
        generated=date.today().strftime("%d %b %Y"),
        **model,
    )
