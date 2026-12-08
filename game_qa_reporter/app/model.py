"""Shared report model: normalization, validation, settings and the evidence/image pipeline.

Every consumer (HTML preview, PDF export, DOCX export, editor API, CLI) goes through
`normalize()`, so missing fields, odd paths and unusual images behave the same everywhere.

Evidence paths can be any of:
  * a file inside assets/            assets/screenshots/shot.png
  * a path relative to the project   reports/shots/shot.png
  * a path relative to the report    shots/shot.png   (CLI passes the JSON's folder)
  * an absolute local path           C:\\Users\\me\\Pictures\\shot.png   (quotes are stripped)
  * a file:// URI                    file:///C:/Users/me/shot.png
  * a web URL                        https://example.com/shot.png       (downloaded for exports)
  * a data URI                       data:image/png;base64,....
"""
from __future__ import annotations

import base64
import hashlib
import json
import mimetypes
import re
import threading
import unicodedata
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP_DIR = ROOT / "app"
ASSETS_DIR = ROOT / "assets"
REPORTS_DIR = ROOT / "reports"
CACHE_DIR = ROOT / ".cache"
SCHEMA_PATH = APP_DIR / "data" / "report_schema.json"

SCHEMA = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
ENUMS = SCHEMA["enums"]
DEFAULTS = SCHEMA["defaults"]
THEMES = SCHEMA["themes"]
PAPERS = SCHEMA["papers"]
SETTINGS_DEFAULTS = SCHEMA["settings_defaults"]
REQUIRED_BUG_FIELDS = SCHEMA["required_bug_fields"]

REPORT_KEYS = SCHEMA["report_fields"]
BUG_TEXT_KEYS = [k for k in SCHEMA["bug_fields"] if k not in ("steps", "evidence")]

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".jfif", ".gif", ".webp", ".bmp", ".tif", ".tiff", ".svg", ".ico"}
VIDEO_EXT = {".mp4", ".mov", ".webm", ".mkv", ".avi", ".m4v", ".wmv", ".flv"}
TEXT_EXT = {".log", ".txt", ".json", ".csv", ".xml", ".md", ".ini", ".cfg", ".yaml", ".yml"}
LOG_EXT = TEXT_EXT | {".dmp", ".zip", ".7z", ".rar", ".gz", ".har"}
ALLOWED_EXT = IMAGE_EXT | VIDEO_EXT | LOG_EXT

MAX_IMAGE_PX = 1800          # longest side of images inside exports
MAX_REMOTE_BYTES = 25 * 1024 * 1024
MAX_LOG_CHARS = 4000
FALLBACK_COLOR = "#64748B"
_cache_lock = threading.Lock()


# --------------------------------------------------------------------------- small helpers

def _s(value) -> str:
    return "" if value is None else str(value).strip()


def slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-") or "x"


def _enum_lookup(name: str) -> dict[str, dict]:
    return {item["value"].lower(): item for item in ENUMS[name]}


def canon(name: str, value: str) -> str:
    """Return the schema's casing for a value (case-insensitive), else the value as typed."""
    item = _enum_lookup(name).get(value.lower())
    return item["value"] if item else value


def enum_color(name: str, value: str) -> str:
    item = _enum_lookup(name).get(value.lower())
    return item["color"] if item and "color" in item else FALLBACK_COLOR


def pretty_date(value: str) -> str:
    try:
        d = date.fromisoformat(value)
        return f"{d.day} {d.strftime('%b %Y')}"
    except (ValueError, TypeError):
        return value


def text_dir(text: str) -> str:
    """'rtl' when the first strong character is right-to-left (Persian, Arabic, Hebrew)."""
    for ch in text or "":
        bidi = unicodedata.bidirectional(ch)
        if bidi in ("R", "AL"):
            return "rtl"
        if bidi == "L":
            return "ltr"
    return "ltr"


def has_rtl(text: str) -> bool:
    return any(unicodedata.bidirectional(ch) in ("R", "AL") for ch in text or "")


def is_url(path: str) -> bool:
    return bool(re.match(r"^https?://", path or "", re.I))


def is_data_uri(path: str) -> bool:
    return (path or "").startswith("data:")


def clean_path(path) -> str:
    """Strip whitespace and the quotes Windows 'Copy as path' adds; turn file:// URIs into paths."""
    p = _s(path).strip('"').strip("'").strip()
    if p.lower().startswith("file:"):
        parsed = urllib.parse.urlparse(p)
        p = urllib.request.url2pathname(urllib.parse.unquote(parsed.path))
        if parsed.netloc and parsed.netloc not in ("", "localhost"):
            p = f"//{parsed.netloc}{p}"
    return p


def kind_for(path: str) -> str:
    """Guess evidence type from a path or URL."""
    p = (path or "").lower()
    if p.startswith("data:image"):
        return "image"
    if p.startswith("data:video"):
        return "video"
    ext = Path(urllib.parse.urlparse(p).path if is_url(p) else p.replace("\\", "/")).suffix
    if ext in IMAGE_EXT:
        return "image"
    if ext in VIDEO_EXT:
        return "video"
    if is_url(p):
        return "video" if any(h in p for h in ("youtube.", "youtu.be", "vimeo.", "streamable.", "twitch.")) else "image"
    return "log"


# --------------------------------------------------------------------------- path resolution

def resolve_local(path: str, base_dir: str | Path | None = None) -> Path | None:
    """Find a local evidence file. None for URLs, data URIs, missing or disallowed files."""
    p = clean_path(path)
    if not p or is_url(p) or is_data_uri(p):
        return None
    candidate = Path(p).expanduser()
    if candidate.is_absolute() or re.match(r"^[A-Za-z]:[\\/]", p):
        options = [candidate]
    else:
        rel = p.replace("\\", "/").lstrip("/")
        options = [ROOT / rel, ASSETS_DIR / rel]
        if base_dir:
            options.insert(0, Path(base_dir) / rel)
    for option in options:
        try:
            if option.is_file() and option.suffix.lower() in ALLOWED_EXT:
                return option.resolve()
        except OSError:
            continue
    return None


def assets_relative(path: Path) -> str | None:
    try:
        return path.resolve().relative_to(ASSETS_DIR.resolve()).as_posix()
    except ValueError:
        return None


def preview_url(path: Path) -> str:
    """URL the editor preview can load for a local file."""
    rel = assets_relative(path)
    if rel is not None:
        return "/assets/" + urllib.parse.quote(rel)
    return "/local-file?path=" + urllib.parse.quote(str(path))


# --------------------------------------------------------------------------- image preparation

def _cache_key(*parts) -> str:
    return hashlib.sha1("|".join(str(p) for p in parts).encode("utf-8", "replace")).hexdigest()[:20]


def prepare_image(src: Path | None, max_px: int = MAX_IMAGE_PX) -> Path | None:
    """Return a PNG/JPEG version of an image: EXIF-rotated, downscaled, format-converted.

    Any format Pillow reads (WebP, BMP, TIFF, GIF, ICO...) becomes PNG or JPEG, which every
    PDF engine and Word can show. Returns None for unreadable files (corrupt, HEIC, SVG...).
    """
    if src is None or src.suffix.lower() == ".svg":
        return None
    try:
        from PIL import Image, ImageOps
    except ImportError:
        return src if src.suffix.lower() in (".png", ".jpg", ".jpeg") else None
    try:
        st = src.stat()
        key = _cache_key(src, st.st_mtime_ns, st.st_size, max_px)
        for ext in ("png", "jpg"):
            cached = CACHE_DIR / f"img_{key}.{ext}"
            if cached.exists():
                return cached
        with Image.open(src) as im:
            im.load()
            fmt = (im.format or "").upper()
            orientation = im.getexif().get(0x0112, 1)
            if (fmt in ("PNG", "JPEG") and max(im.size) <= max_px and orientation in (1, None)
                    and im.mode in ("RGB", "RGBA", "L", "P", "LA")):
                return src
            out_im = ImageOps.exif_transpose(im)
            if max(out_im.size) > max_px:
                out_im.thumbnail((max_px, max_px))
            has_alpha = out_im.mode in ("RGBA", "LA") or (out_im.mode == "P" and "transparency" in out_im.info)
            with _cache_lock:
                CACHE_DIR.mkdir(exist_ok=True)
                if fmt == "JPEG" and not has_alpha:
                    out = CACHE_DIR / f"img_{key}.jpg"
                    out_im.convert("RGB").save(out, quality=88, optimize=True)
                else:
                    out = CACHE_DIR / f"img_{key}.png"
                    out_im.convert("RGBA" if has_alpha else "RGB").save(out, optimize=True)
            return out
    except Exception:
        return None


def image_size(path: Path) -> tuple[int, int] | None:
    try:
        from PIL import Image

        with Image.open(path) as im:
            return im.size
    except Exception:
        return None


def fetch_remote(url: str) -> Path | None:
    """Download a web image once (cached). None when offline, blocked or too big."""
    key = _cache_key("remote", url)
    if CACHE_DIR.exists():
        for existing in CACHE_DIR.glob(f"remote_{key}.*"):
            return existing
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (GameBugReportGenerator)"})
        with urllib.request.urlopen(req, timeout=12) as resp:
            data = resp.read(MAX_REMOTE_BYTES + 1)
            ctype = (resp.headers.get("Content-Type") or "").split(";")[0].strip()
        if not data or len(data) > MAX_REMOTE_BYTES:
            return None
        ext = mimetypes.guess_extension(ctype) or Path(urllib.parse.urlparse(url).path).suffix or ".img"
        if ext in (".jpe", ".jfif"):
            ext = ".jpg"
        with _cache_lock:
            CACHE_DIR.mkdir(exist_ok=True)
            out = CACHE_DIR / f"remote_{key}{ext}"
            out.write_bytes(data)
        return out
    except Exception:
        return None


def data_uri_to_file(uri: str) -> Path | None:
    m = re.match(r"^data:([\w/+.-]+)?((?:;[\w=.-]+)*?)(;base64)?,(.*)$", uri, re.S)
    if not m:
        return None
    mime, b64, payload = m.group(1) or "application/octet-stream", m.group(3), m.group(4)
    try:
        data = base64.b64decode(payload) if b64 else urllib.parse.unquote_to_bytes(payload)
    except Exception:
        return None
    ext = mimetypes.guess_extension(mime) or ".bin"
    key = _cache_key("data", hashlib.sha1(data).hexdigest())
    with _cache_lock:
        CACHE_DIR.mkdir(exist_ok=True)
        out = CACHE_DIR / f"data_{key}{ext}"
        if not out.exists():
            out.write_bytes(data)
    return out


def file_data_uri(path: Path) -> str:
    mime = mimetypes.guess_type(path.name)[0]
    if path.suffix.lower() == ".svg":
        mime = "image/svg+xml"
    return f"data:{mime or 'image/png'};base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def resolve_image(path: str, mode: str, base_dir=None) -> dict:
    """Resolve an image reference for a render mode.

    Returns {url, file, missing, unreadable}:
      url   what an <img> loads. Preview: a served URL. PDF modes: a self-contained data URI,
            so images never depend on file:// access, quoting or the browser's sandbox.
      file  a PNG/JPEG on disk for Word (export modes only).
    """
    raw = clean_path(path)
    out = {"url": "", "file": None, "missing": False, "unreadable": False}
    if not raw:
        return out
    export = mode in ("pdf", "chrome", "docx")
    want_uri = mode in ("pdf", "chrome")

    if is_data_uri(raw) or is_url(raw):
        if not export:
            out["url"] = raw
            return out
        f = data_uri_to_file(raw) if is_data_uri(raw) else fetch_remote(raw)
        if f is not None and f.suffix.lower() == ".svg":
            if want_uri:
                out["url"] = file_data_uri(f)
            else:
                out["unreadable"] = True
            return out
        prepared = prepare_image(f) if f else None
        out["file"] = prepared
        if want_uri:
            out["url"] = file_data_uri(prepared) if prepared else (raw if is_url(raw) else "")
        out["unreadable"] = prepared is None and (f is not None or is_data_uri(raw))
        out["missing"] = f is None and is_url(raw) and not want_uri
        return out

    local = resolve_local(raw, base_dir)
    if not local:
        out["missing"] = True
        return out
    if not export:
        out["url"] = preview_url(local)
        return out
    if local.suffix.lower() == ".svg":
        if want_uri:
            out["url"] = file_data_uri(local)
        else:
            out["unreadable"] = True
        return out
    prepared = prepare_image(local)
    if not prepared:
        out["unreadable"] = True
        return out
    out["file"] = prepared
    if want_uri:
        out["url"] = file_data_uri(prepared)
    return out


# --------------------------------------------------------------------------- settings

def normalize_settings(raw: dict | None, mode: str = "preview", base_dir=None) -> dict:
    raw = raw if isinstance(raw, dict) else {}
    s = dict(SETTINGS_DEFAULTS)
    for key in SETTINGS_DEFAULTS:
        if raw.get(key) is not None:
            s[key] = raw[key]
    s["paper"] = s["paper"] if s["paper"] in PAPERS else SETTINGS_DEFAULTS["paper"]
    s["theme"] = s["theme"] if s["theme"] in THEMES else SETTINGS_DEFAULTS["theme"]
    s["page_break_per_bug"] = s["page_break_per_bug"] in (True, "true", "1", 1, "yes", "on")
    s["confidential"] = _s(s["confidential"])
    s["logo"] = clean_path(s["logo"])
    s["paper_size"] = PAPERS[s["paper"]]
    s["colors"] = THEMES[s["theme"]]
    logo = resolve_image(s["logo"], mode, base_dir) if s["logo"] else {"url": "", "file": None}
    s["logo_url"], s["logo_file"] = logo["url"], logo["file"]
    return s


# --------------------------------------------------------------------------- normalize

def _evidence(raw_list, mode: str, base_dir) -> list[dict]:
    evidence = []
    for e in raw_list or []:
        if not isinstance(e, dict):
            continue
        path = clean_path(e.get("path"))
        text = (e.get("text") or "").rstrip() if isinstance(e.get("text"), str) else ""
        if not (path or text):
            continue
        ev_type = _s(e.get("type")).lower() or (kind_for(path) if path else "log")
        if ev_type not in ("image", "video", "log"):
            ev_type = kind_for(path)
        ev = {
            "type": ev_type,
            "caption": _s(e.get("caption")),
            "path": path,
            "text": text[:MAX_LOG_CHARS],
            "text_truncated": len(text) > MAX_LOG_CHARS,
            "remote": is_url(path),
            "url": "", "file": None, "href": "", "missing": False, "unreadable": False,
        }
        if is_data_uri(path):
            ev["name"] = "Pasted image"
        elif is_url(path):
            ev["name"] = urllib.parse.unquote(Path(urllib.parse.urlparse(path).path).name) or path
        else:
            ev["name"] = Path(path.replace("\\", "/")).name if path else ""

        if path and ev_type == "image":
            ev.update(resolve_image(path, mode, base_dir))
        elif path and not ev["remote"] and not is_data_uri(path):
            local = resolve_local(path, base_dir)
            ev["missing"] = local is None
            if local is not None and mode == "preview":
                ev["href"] = preview_url(local)
        if ev["remote"]:
            ev["href"] = path
        ev["display_path"] = "" if is_data_uri(path) else path
        evidence.append(ev)

    n = 0
    for ev in evidence:
        if ev["type"] == "image" and (ev["url"] or ev["file"]):
            n += 1
            ev["figure"] = n
    return evidence


def normalize(data: dict | None, mode: str = "preview", base_dir: str | Path | None = None) -> dict:
    """Turn raw editor JSON into a complete, render-ready dict.

    mode: 'preview' (served URLs), 'pdf' / 'chrome' (self-contained data URIs), 'docx' (files).
    """
    data = data if isinstance(data, dict) else {}
    rep = data.get("report") if isinstance(data.get("report"), dict) else {}
    report = {k: _s(rep.get(k)) for k in REPORT_KEYS}
    report["test_date_pretty"] = pretty_date(report["test_date"])

    bugs = []
    raw_bugs = data.get("bugs") if isinstance(data.get("bugs"), list) else []
    for i, raw in enumerate(raw_bugs, 1):
        raw = raw if isinstance(raw, dict) else {}
        bug = {k: _s(raw.get(k)) for k in BUG_TEXT_KEYS}
        bug["number"] = i
        bug["id"] = bug["id"] or f"BUG-{i:03d}"
        bug["title"] = bug["title"] or "Untitled bug"
        for key in ("severity", "priority"):
            bug[key] = canon(key, bug[key]) if bug[key] else DEFAULTS[key]
        for key in ("category", "regression"):
            if bug[key]:
                bug[key] = canon(key, bug[key])

        steps = raw.get("steps") or []
        if isinstance(steps, str):
            steps = steps.splitlines()
        bug["steps"] = [_s(x) for x in steps if _s(x)]
        bug["evidence"] = _evidence(raw.get("evidence"), mode, base_dir)

        bug["color"] = enum_color("severity", bug["severity"])
        bug["priority_color"] = enum_color("priority", bug["priority"])
        bug["sev_class"] = slug(bug["severity"])
        bug["regression_text"] = ""
        if bug["regression"]:
            bug["regression_text"] = bug["regression"]
            if bug["regression"] == "Yes" and bug["last_good_build"]:
                bug["regression_text"] += f", last good build {bug['last_good_build']}"
        bugs.append(bug)

    settings = normalize_settings(data.get("settings"), mode, base_dir)
    return {
        "report": report,
        "settings": settings,
        "bugs": bugs,
        "info": report_info(report),
        "severity_counts": severity_counts(bugs),
    }


def report_info(report: dict) -> list[tuple[str, str]]:
    """Ordered (label, value) pairs for the report information grid. Empty values are dropped."""
    rows = [
        ("Report ID", report["report_id"]),
        ("Build", report["build_version"]),
        ("Branch / changelist", report["branch"]),
        ("Platform", report["platform"]),
        ("Operating system", report["os"]),
        ("Hardware / device", report["hardware"]),
        ("Test type", report["test_type"]),
        ("Tester", report["tester"]),
        ("Test date", report["test_date_pretty"]),
    ]
    return [(k, v) for k, v in rows if v]


def severity_counts(bugs: list[dict]) -> list[dict]:
    return [
        {"value": s["value"], "color": s["color"], "count": sum(1 for b in bugs if b["severity"] == s["value"])}
        for s in ENUMS["severity"]
    ]


# --------------------------------------------------------------------------- validate

def validate(data: dict | None, base_dir=None) -> list[dict]:
    """Checks shown in the editor. Each is {message, bug (index or None), field}. Never blocks an export."""
    data = data if isinstance(data, dict) else {}
    n = normalize(data, base_dir=base_dir)
    out: list[dict] = []

    def add(message, bug=None, field=None):
        out.append({"message": message, "bug": bug, "field": field})

    r = n["report"]
    if not r["game_title"]:
        add("Add the game title.", field="game_title")
    if not r["build_version"]:
        add("Add the build version.", field="build_version")
    if not r["platform"]:
        add("Add the platform.", field="platform")
    if not r["tester"]:
        add("Add the tester name.", field="tester")
    if not n["bugs"]:
        add("Add at least one bug.")

    seen: dict[str, int] = {}
    for b in n["bugs"]:
        seen[b["id"]] = seen.get(b["id"], 0) + 1

    raw_bugs = data.get("bugs") if isinstance(data.get("bugs"), list) else []
    known = {s["value"] for s in ENUMS["severity"]}
    labels = {"title": "a title", "description": "a description", "steps": "steps to reproduce",
              "expected": "the expected result", "actual": "the actual result"}
    for idx, (raw, b) in enumerate(zip(raw_bugs, n["bugs"])):
        tag = b["id"]
        raw = raw if isinstance(raw, dict) else {}
        for field in REQUIRED_BUG_FIELDS:
            empty = not b["steps"] if field == "steps" else not _s(raw.get(field))
            if empty:
                add(f"{tag}: add {labels.get(field, field)}.", idx, field)
        if seen.get(b["id"], 0) > 1:
            add(f"{tag}: this bug ID is used more than once.", idx, "id")
        if b["severity"] not in known:
            add(f"{tag}: unknown severity '{b['severity']}'.", idx, "severity")
        for ev in b["evidence"]:
            if ev["missing"]:
                add(f"{tag}: attachment not found: {ev['name'] or ev['path']}", idx, "evidence")
            elif ev["unreadable"]:
                add(f"{tag}: image can't be read: {ev['name']}", idx, "evidence")
    return out
