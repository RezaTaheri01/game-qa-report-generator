#!/usr/bin/env python3
"""Game Bug Report Generator.

    python main.py                              open the editor in your browser
    python main.py serve --port 9000 --no-browser
    python main.py export report.json [--docx] [--pdf] [--out DIR]
    python main.py validate report.json
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import socket
import sys
import threading
import urllib.parse
import uuid
import webbrowser
from pathlib import Path

from flask import Flask, Response, abort, jsonify, render_template, request, send_file, send_from_directory

from app.model import (
    ALLOWED_EXT, ASSETS_DIR, IMAGE_EXT, REPORTS_DIR, SCHEMA, TEXT_EXT, VIDEO_EXT,
    clean_path, normalize, resolve_local, validate,
)
from app import filedialog
from app.render import render_html
from exporters.pdf_export import build_pdf
from exporters.word_export import build_docx

MAX_UPLOAD_MB = 500
DRAFT_PATH = REPORTS_DIR / "_draft.json"
PREFS_PATH = REPORTS_DIR / "_prefs.json"
EXAMPLE_PATH = REPORTS_DIR / "example_report.json"
_prefs_lock = threading.Lock()


# --------------------------------------------------------------------------- prefs (last folders, open file)

def load_prefs() -> dict:
    try:
        data = json.loads(PREFS_PATH.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def update_prefs(**changes) -> dict:
    with _prefs_lock:
        prefs = load_prefs()
        for key, value in changes.items():
            if key == "last_dir":
                prefs.setdefault("last_dir", {}).update(value)
            elif value is None:
                prefs.pop(key, None)
            else:
                prefs[key] = value
        try:
            atomic_write_json(PREFS_PATH, prefs)
        except OSError:
            pass
        return prefs


def current_file() -> Path | None:
    value = load_prefs().get("current_file")
    if value and Path(value).is_file():
        return Path(value)
    return None


def report_base_dir() -> Path | None:
    """Folder of the open report file, so relative evidence paths resolve next to it."""
    f = current_file()
    return f.parent if f else None


def file_info(path: Path) -> dict:
    return {"path": str(path), "name": path.name, "folder": str(path.parent),
            "size": path.stat().st_size if path.exists() else 0}


# --------------------------------------------------------------------------- helpers

def safe_name(value: str, fallback: str = "file") -> str:
    """File-system safe name. Keeps letters of any script (Persian, Chinese...), digits, . _ -"""
    cleaned = re.sub(r"[^\w.-]+", "_", value, flags=re.UNICODE)
    cleaned = re.sub(r"_+", "_", cleaned).strip("._")
    return cleaned[:80] or fallback


def safe_filename(value: str) -> str:
    """Suggested name for a Save dialog: any script allowed, characters Windows forbids removed."""
    name = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', "_", str(value or "")).strip(" ._")
    name = re.sub(r"\s+", "_", name)
    if re.match(r"^(con|prn|aux|nul|com\d|lpt\d)(\.|$)", name, re.I):
        name = "_" + name
    return name[:150]


def ascii_name(value: str, fallback: str = "Bug_Report") -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", value)
    return re.sub(r"_+", "_", cleaned).strip("._") or fallback


def export_basename(data: dict) -> str:
    r = normalize(data)["report"]
    parts = [r["game_title"] or "Bug_Report", r["build_version"], r["test_date"]]
    return "_".join(p for p in parts if p)


def folder_for(ext: str) -> tuple[str, str]:
    if ext in IMAGE_EXT:
        return "image", "screenshots"
    if ext in VIDEO_EXT:
        return "video", "videos"
    return "log", "logs"


def store_file(src_name: str, write, folder: str | None = None) -> dict:
    """Save an incoming file into assets/<folder>/ and describe it for the editor."""
    ext = Path(src_name).suffix.lower()
    kind, default_folder = folder_for(ext)
    folder = folder or default_folder
    name = f"{uuid.uuid4().hex[:8]}_{safe_name(Path(src_name).stem)}{ext}"
    target = ASSETS_DIR / folder / name
    target.parent.mkdir(parents=True, exist_ok=True)
    write(target)
    item = {"path": f"assets/{folder}/{name}", "type": kind, "name": src_name, "text": ""}
    if kind == "log" and ext in TEXT_EXT:
        try:
            item["text"] = target.read_text(encoding="utf-8", errors="replace")[-4000:]
        except OSError:
            pass
    return item


def atomic_write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


def write_user_file(path: Path, body: bytes) -> None:
    """Write next to the target first, then swap it in, so a failed export never leaves half a file."""
    tmp = path.with_name(f".{path.name}.{uuid.uuid4().hex[:6]}.tmp")
    try:
        tmp.write_bytes(body)
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass


def friendly_os_error(exc: OSError, path: Path) -> str:
    if isinstance(exc, PermissionError):
        return (f"Couldn't write {path.name}. It may be open in Word or a PDF viewer, or the folder is read-only. "
                "Close the file and save again, or pick another folder.")
    if isinstance(exc, FileNotFoundError):
        return f"The folder {path.parent} doesn't exist anymore. Pick another folder."
    if getattr(exc, "errno", None) == 28:
        return "The disk is full. Free some space or pick another drive."
    return f"Couldn't save {path.name}: {exc.strerror or exc}"


def is_local_request() -> bool:
    return request.remote_addr in ("127.0.0.1", "::1", "::ffff:127.0.0.1")


def same_origin() -> bool:
    """Block other websites from driving these endpoints through the user's browser."""
    origin = request.headers.get("Origin")
    if not origin:
        return True
    return urllib.parse.urlparse(origin).netloc == request.host


def download(body: bytes, filename: str, mimetype: str) -> Response:
    quoted = urllib.parse.quote(filename)
    disposition = f"attachment; filename=\"{ascii_name(filename)}\"; filename*=UTF-8''{quoted}"
    return Response(body, mimetype=mimetype, headers={"Content-Disposition": disposition, "Cache-Control": "no-store"})


# --------------------------------------------------------------------------- app

def create_app() -> Flask:
    app = Flask(__name__, template_folder="app/templates", static_folder="app/static", static_url_path="/static")
    app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_MB * 1024 * 1024
    app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0
    app.json.ensure_ascii = False
    REPORTS_DIR.mkdir(exist_ok=True)

    @app.errorhandler(413)
    def too_large(_):
        return jsonify({"error": f"File is larger than {MAX_UPLOAD_MB} MB."}), 413

    @app.get("/")
    def editor():
        return render_template("editor.html")

    @app.get("/assets/<path:filename>")
    def assets(filename):
        return send_from_directory(ASSETS_DIR, filename)

    @app.get("/local-file")
    def local_file():
        path = resolve_local(request.args.get("path", ""), report_base_dir())
        if not path or path.suffix.lower() not in ALLOWED_EXT:
            abort(404)
        return send_file(path)

    @app.get("/api/schema")
    def schema():
        return jsonify(SCHEMA)

    @app.get("/api/example")
    def example():
        return jsonify(json.loads(EXAMPLE_PATH.read_text(encoding="utf-8")))

    # ---- draft autosave (survives browser restarts and cleared storage) ----
    @app.get("/api/draft")
    def get_draft():
        if not DRAFT_PATH.is_file():
            return jsonify(None)
        try:
            return jsonify(json.loads(DRAFT_PATH.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            return jsonify(None)

    @app.put("/api/draft")
    def put_draft():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify({"error": "Expected a report object"}), 400
        atomic_write_json(DRAFT_PATH, data)
        return jsonify({"ok": True})

    # ---- preview + checks ----
    @app.post("/api/preview")
    def preview():
        data = request.get_json(silent=True) or {}
        base = report_base_dir()
        return jsonify({"html": render_html(data, mode="preview", base_dir=base), "checks": validate(data, base_dir=base)})

    # ---- attachments ----
    @app.post("/api/upload")
    def upload():
        folder = request.form.get("folder") or None
        if folder and folder not in ("branding", "screenshots", "videos", "logs"):
            folder = None
        saved = []
        for f in request.files.getlist("files"):
            if not f or not f.filename:
                continue
            name = f.filename
            if not Path(name).suffix:
                guessed = {"image/png": ".png", "image/jpeg": ".jpg", "image/gif": ".gif", "image/webp": ".webp"}
                name += guessed.get(f.mimetype, ".bin")
            saved.append(store_file(name, f.save, folder))
        return jsonify({"files": saved})

    @app.post("/api/import-path")
    def import_path():
        """Copy a file the user typed or pasted as a local path into assets/ (keeps the report portable)."""
        body = request.get_json(silent=True) or {}
        src = resolve_local(clean_path(body.get("path", "")), report_base_dir())
        if not src:
            return jsonify({"error": "File not found, or its type isn't supported."}), 404
        return jsonify(store_file(src.name, lambda target: shutil.copy2(src, target), body.get("folder")))

    # ---- exports as browser downloads (fallback when no Save dialog is available) ----
    def build(kind: str, data: dict) -> bytes:
        if kind == "pdf":
            return build_pdf(data, base_dir=report_base_dir())
        if kind == "docx":
            return build_docx(data, base_dir=report_base_dir())
        return (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode("utf-8")

    LABEL = {"pdf": "PDF", "docx": "Word", "json": "JSON"}
    MIME = {"pdf": "application/pdf", "json": "application/json",
            "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"}

    @app.post("/export/<kind>")
    def export_download(kind):
        if kind not in MIME:
            abort(404)
        data = request.get_json(silent=True) or {}
        try:
            body = build(kind, data)
        except Exception as exc:
            app.logger.exception("%s export failed", kind)
            return jsonify({"error": f"{LABEL[kind]} export failed: {exc}"}), 500
        return download(body, f"{export_basename(data)}.{kind}", MIME[kind])

    # ---- Save As / Open on this computer, with the operating system's own dialogs ----
    @app.before_request
    def guard_file_api():
        if request.path.startswith("/api/files/") and not same_origin():
            return jsonify({"error": "Cross-site request blocked."}), 403

    @app.get("/api/files/state")
    def files_state():
        f = current_file()
        return jsonify({"current": file_info(f) if f else None, "dialogs": is_local_request(),
                        "last_dir": load_prefs().get("last_dir", {})})

    @app.post("/api/files/pick")
    def files_pick():
        body = request.get_json(silent=True) or {}
        mode = "open" if body.get("mode") == "open" else "save"
        kind = body.get("kind") if body.get("kind") in filedialog.KINDS else "json"
        if not is_local_request():
            return jsonify({"status": "unavailable", "reason": "Dialogs open on the computer running the server only."})
        prefs = load_prefs()
        f = current_file()
        start = prefs.get("last_dir", {}).get(kind) or (str(f.parent) if f else "") or prefs.get("last_dir", {}).get("json", "")
        result = filedialog.ask(mode, kind, safe_filename(body.get("name", "")), start)
        if result.get("status") == "ok" and mode == "save":
            result["path"] = str(filedialog.fix_extension(result["path"], kind))
        return jsonify(result)

    @app.post("/api/files/save")
    def files_save():
        if not is_local_request():
            return jsonify({"error": "Saving to a folder works on the computer running the server only."}), 403
        body = request.get_json(silent=True) or {}
        kind, raw_path, data = body.get("kind"), str(body.get("path") or "").strip(), body.get("data")
        if kind not in filedialog.KINDS or not raw_path or not isinstance(data, dict):
            return jsonify({"error": "Missing file type, path or report."}), 400
        path = filedialog.fix_extension(clean_path(raw_path), kind)
        if not path.is_absolute():
            return jsonify({"error": "Choose a full path, for example C:\\Reports\\bug_report.pdf."}), 400
        if not path.parent.is_dir():
            return jsonify({"error": f"The folder {path.parent} doesn't exist. Pick another folder."}), 400
        try:
            payload = build(kind, data)
        except Exception as exc:
            app.logger.exception("%s export failed", kind)
            return jsonify({"error": f"{LABEL[kind]} export failed: {exc}"}), 500
        try:
            write_user_file(path, payload)
        except OSError as exc:
            return jsonify({"error": friendly_os_error(exc, path)}), 500
        changes = {"last_dir": {kind: str(path.parent)}}
        if kind == "json":
            changes["current_file"] = str(path)
        update_prefs(**changes)
        return jsonify({"ok": True, "file": file_info(path)})

    @app.post("/api/files/open")
    def files_open():
        if not is_local_request():
            return jsonify({"error": "Opening by path works on the computer running the server only."}), 403
        body = request.get_json(silent=True) or {}
        path = Path(clean_path(str(body.get("path") or ""))).expanduser()
        if not path.is_file():
            return jsonify({"error": f"File not found: {path}"}), 404
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as exc:
            return jsonify({"error": f"{path.name} isn't a readable report: {exc}"}), 400
        if not isinstance(data, dict) or not ("report" in data or "bugs" in data):
            return jsonify({"error": f"{path.name} isn't a bug report file."}), 400
        update_prefs(current_file=str(path.resolve()), last_dir={"json": str(path.resolve().parent)})
        return jsonify({"data": data, "file": file_info(path.resolve())})

    @app.post("/api/files/close")
    def files_close():
        update_prefs(current_file=None)
        return jsonify({"ok": True})

    @app.post("/api/files/reveal")
    def files_reveal():
        if not is_local_request():
            return jsonify({"error": "Not available from another computer."}), 403
        body = request.get_json(silent=True) or {}
        path = Path(str(body.get("path") or ""))
        if not path.is_file() or path.suffix.lower() not in (".pdf", ".docx", ".json"):
            return jsonify({"error": "That file isn't there anymore."}), 404
        try:
            filedialog.reveal(str(path), select=not body.get("open"))
        except OSError as exc:
            return jsonify({"error": f"Couldn't open it: {exc}"}), 500
        return jsonify({"ok": True})

    return app


# Vercel Flask entrypoint
app = create_app()

# --------------------------------------------------------------------------- CLI

def load_json(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def cmd_export(args) -> int:
    data = load_json(args.file)
    base_dir = Path(args.file).resolve().parent
    for check in validate(data, base_dir=base_dir):
        print(f"note: {check['message']}", file=sys.stderr)
    out = Path(args.out) if args.out else REPORTS_DIR
    out.mkdir(parents=True, exist_ok=True)
    stem = Path(args.file).stem
    want_docx = args.docx or not args.pdf
    want_pdf = args.pdf or not args.docx
    if want_docx:
        build_docx(data, out / f"{stem}.docx", base_dir=base_dir)
        print(f"wrote {out / (stem + '.docx')}")
    if want_pdf:
        build_pdf(data, out / f"{stem}.pdf", base_dir=base_dir)
        print(f"wrote {out / (stem + '.pdf')}")
    return 0


def cmd_validate(args) -> int:
    data = load_json(args.file)
    checks = validate(data, base_dir=Path(args.file).resolve().parent)
    for c in checks:
        print(f"- {c['message']}")
    print("Report is complete." if not checks else f"{len(checks)} thing(s) to check.")
    return 1 if checks else 0


def free_port(preferred: int) -> int:
    for port in range(preferred, preferred + 50):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    return 0


def cmd_serve(args) -> int:
    port = free_port(args.port)
    if not port:
        print("No free port found. Try: python main.py serve --port 9100", file=sys.stderr)
        return 1
    url = f"http://{args.host}:{port}"
    print(f"\n  Game Bug Report Generator is running at {url}\n  Press Ctrl+C to stop.\n")
    if not args.no_browser:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    create_app().run(host=args.host, port=port, debug=False, threaded=True)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Game Bug Report Generator")
    sub = parser.add_subparsers(dest="cmd")

    serve = sub.add_parser("serve", help="start the editor (default)")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8765)
    serve.add_argument("--no-browser", action="store_true", help="don't open the browser automatically")

    exp = sub.add_parser("export", help="export a report JSON to DOCX and/or PDF")
    exp.add_argument("file")
    exp.add_argument("--docx", action="store_true")
    exp.add_argument("--pdf", action="store_true")
    exp.add_argument("--out", help="output folder (default: reports/)")

    val = sub.add_parser("validate", help="check a report JSON for missing information")
    val.add_argument("file")

    args = parser.parse_args()
    if args.cmd == "export":
        return cmd_export(args)
    if args.cmd == "validate":
        return cmd_validate(args)
    if args.cmd is None:
        args = parser.parse_args(["serve"])
    return cmd_serve(args)


if __name__ == "__main__":
    sys.exit(main())
