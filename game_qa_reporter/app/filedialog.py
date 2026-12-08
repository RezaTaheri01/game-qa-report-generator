"""Native Save As / Open dialogs for the local editor.

The browser can't ask the OS where to save, so the editor asks this server, which shows the
operating system's own dialog on the same machine. Each dialog runs in a short-lived child
process, so it never touches Flask's threads (Tk must own the main thread on macOS).

Order tried per system, moving on only when a method isn't available:
    Windows  tkinter (native Explorer dialog)  ->  PowerShell / WinForms
    macOS    AppleScript (Finder panel)        ->  tkinter
    Linux    zenity (GTK)  ->  kdialog (KDE)   ->  tkinter

Result: {"status": "ok", "path": "..."} | {"status": "cancelled"} | {"status": "unavailable", "reason": "..."}

Tests and headless setups can set BUGREPORT_DIALOG_STUB to a folder: every Save dialog then
answers <folder>/<suggested name> and every Open dialog answers BUGREPORT_DIALOG_STUB_OPEN.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import threading
from pathlib import Path

KINDS = {
    "pdf": (".pdf", "PDF document"),
    "docx": (".docx", "Word document"),
    "json": (".json", "Bug report (JSON)"),
}

DIALOG_TIMEOUT = 60 * 30  # someone may leave the dialog open for a while
_lock = threading.Lock()


def default_dir() -> Path:
    home = Path.home()
    for name in ("Documents", "My Documents"):
        if (home / name).is_dir():
            return home / name
    return home


def _usable_dir(value) -> str:
    try:
        p = Path(str(value or "")).expanduser()
        if p.is_file():
            p = p.parent
        if str(value or "").strip() and p.is_dir():
            return str(p.resolve())
    except OSError:
        pass
    return str(default_dir())


def _run(cmd, env=None, timeout=DIALOG_TIMEOUT):
    flags = 0
    if sys.platform == "win32":
        flags = 0x08000000  # CREATE_NO_WINDOW: no console flash
    return subprocess.run(cmd, capture_output=True, env=env, timeout=timeout, creationflags=flags)


def _decode(raw: bytes) -> str:
    for enc in ("utf-8", sys.getfilesystemencoding() or "utf-8", "mbcs" if sys.platform == "win32" else "latin-1"):
        try:
            return raw.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
    return raw.decode("utf-8", errors="replace")


# --------------------------------------------------------------------------- tkinter
_TK_SCRIPT = r"""
import json, sys
a = json.loads(sys.argv[1])
def out(d):
    sys.stdout.write(json.dumps(d, ensure_ascii=True)); sys.stdout.flush()
try:
    import tkinter as tk
    from tkinter import filedialog
except Exception as e:
    out({"status": "unavailable", "reason": "tkinter is not installed (%s)" % e}); sys.exit(0)
if sys.platform == "win32":
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
try:
    root = tk.Tk()
except Exception as e:
    out({"status": "unavailable", "reason": "no desktop session (%s)" % e}); sys.exit(0)
root.withdraw()
try:
    root.attributes("-topmost", True)
except Exception:
    pass
root.update()
try:
    root.focus_force()
except Exception:
    pass
types = [(a["label"], "*" + a["ext"]), ("All files", "*.*")]
opts = dict(parent=root, title=a["title"], initialdir=a["dir"], filetypes=types)
if a["mode"] == "save":
    p = filedialog.asksaveasfilename(initialfile=a["name"], defaultextension=a["ext"], confirmoverwrite=True, **opts)
else:
    p = filedialog.askopenfilename(**opts)
root.destroy()
out({"status": "ok", "path": p} if p else {"status": "cancelled"})
"""


def _tk(args: dict) -> dict:
    r = _run([sys.executable, "-c", _TK_SCRIPT, json.dumps(args)])
    text = _decode(r.stdout).strip()
    try:
        return json.loads(text.splitlines()[-1])
    except (ValueError, IndexError):
        err = _decode(r.stderr).strip().splitlines()
        return {"status": "unavailable", "reason": "tkinter dialog failed: " + (err[-1] if err else "no output")}


# --------------------------------------------------------------------------- Windows PowerShell
_PS_SCRIPT = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
Add-Type -AssemblyName System.Windows.Forms
[System.Windows.Forms.Application]::EnableVisualStyles()
if ($env:DLG_MODE -eq 'save') {
  $d = New-Object System.Windows.Forms.SaveFileDialog
  $d.FileName = $env:DLG_NAME
  $d.OverwritePrompt = $true
  $d.AddExtension = $true
  $d.DefaultExt = $env:DLG_EXT.TrimStart('.')
} else {
  $d = New-Object System.Windows.Forms.OpenFileDialog
  $d.Multiselect = $false
}
$d.Title = $env:DLG_TITLE
$d.InitialDirectory = $env:DLG_DIR
$d.Filter = $env:DLG_LABEL + ' (*' + $env:DLG_EXT + ')|*' + $env:DLG_EXT + '|All files (*.*)|*.*'
$owner = New-Object System.Windows.Forms.Form -Property @{ TopMost = $true; ShowInTaskbar = $false }
if ($d.ShowDialog($owner) -eq [System.Windows.Forms.DialogResult]::OK) { [Console]::Out.Write($d.FileName) }
"""


def _powershell(args: dict) -> dict:
    exe = shutil.which("powershell") or shutil.which("pwsh")
    if not exe:
        return {"status": "unavailable", "reason": "PowerShell not found"}
    env = dict(os.environ, DLG_MODE=args["mode"], DLG_NAME=args["name"], DLG_EXT=args["ext"],
               DLG_TITLE=args["title"], DLG_DIR=args["dir"], DLG_LABEL=args["label"])
    r = _run([exe, "-NoProfile", "-STA", "-ExecutionPolicy", "Bypass", "-Command", _PS_SCRIPT], env=env)
    if r.returncode != 0:
        return {"status": "unavailable", "reason": "PowerShell dialog failed: " + _decode(r.stderr).strip()[:300]}
    path = _decode(r.stdout).strip()
    return {"status": "ok", "path": path} if path else {"status": "cancelled"}


# --------------------------------------------------------------------------- macOS AppleScript
_OSA_SCRIPT = r"""
on run argv
  set theMode to item 1 of argv
  set thePrompt to item 2 of argv
  set theName to item 3 of argv
  set theDir to (POSIX file (item 4 of argv)) as alias
  set theExt to item 5 of argv
  tell application (path to frontmost application as text)
    activate
    if theMode is "save" then
      set f to choose file name with prompt thePrompt default name theName default location theDir
    else
      set f to choose file with prompt thePrompt of type {theExt, "public.json"} default location theDir
    end if
  end tell
  return POSIX path of f
end run
"""


def _osascript(args: dict) -> dict:
    exe = shutil.which("osascript")
    if not exe:
        return {"status": "unavailable", "reason": "osascript not found"}
    r = _run([exe, "-e", _OSA_SCRIPT, args["mode"], args["title"], args["name"], args["dir"], args["ext"].lstrip(".")])
    if r.returncode != 0:
        err = _decode(r.stderr)
        if "-128" in err or "canceled" in err.lower() or "cancelled" in err.lower():
            return {"status": "cancelled"}
        return {"status": "unavailable", "reason": "AppleScript dialog failed: " + err.strip()[:300]}
    path = _decode(r.stdout).strip()
    return {"status": "ok", "path": path} if path else {"status": "cancelled"}


# --------------------------------------------------------------------------- Linux
def _has_display() -> bool:
    return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


def _zenity(args: dict) -> dict:
    exe = shutil.which("zenity")
    if not exe or not _has_display():
        return {"status": "unavailable", "reason": "zenity not available"}
    start = os.path.join(args["dir"], args["name"]) if args["mode"] == "save" else args["dir"] + os.sep
    cmd = [exe, "--file-selection", "--title", args["title"], "--filename", start,
           "--file-filter", f"{args['label']} | *{args['ext']}", "--file-filter", "All files | *"]
    if args["mode"] == "save":
        cmd[2:2] = ["--save", "--confirm-overwrite"]
    r = _run(cmd)
    if r.returncode == 1:
        return {"status": "cancelled"}
    if r.returncode != 0:
        return {"status": "unavailable", "reason": "zenity failed"}
    path = _decode(r.stdout).strip()
    return {"status": "ok", "path": path} if path else {"status": "cancelled"}


def _kdialog(args: dict) -> dict:
    exe = shutil.which("kdialog")
    if not exe or not _has_display():
        return {"status": "unavailable", "reason": "kdialog not available"}
    flag = "--getsavefilename" if args["mode"] == "save" else "--getopenfilename"
    start = os.path.join(args["dir"], args["name"]) if args["mode"] == "save" else args["dir"]
    r = _run([exe, "--title", args["title"], flag, start, f"*{args['ext']}|{args['label']}"])
    if r.returncode == 1:
        return {"status": "cancelled"}
    if r.returncode != 0:
        return {"status": "unavailable", "reason": "kdialog failed"}
    path = _decode(r.stdout).strip()
    return {"status": "ok", "path": path} if path else {"status": "cancelled"}


def _methods():
    if sys.platform == "win32":
        return [_tk, _powershell]
    if sys.platform == "darwin":
        return [_osascript, _tk]
    return [_zenity, _kdialog, _tk]


# --------------------------------------------------------------------------- public
def ask(mode: str, kind: str, suggested_name: str = "", initial_dir: str = "") -> dict:
    """Show a native Save (mode='save') or Open (mode='open') dialog and return the chosen path."""
    ext, label = KINDS[kind]
    name = suggested_name or ("report" + ext)
    if not name.lower().endswith(ext):
        name += ext
    folder = _usable_dir(initial_dir)

    stub = os.environ.get("BUGREPORT_DIALOG_STUB")
    if stub:
        if mode == "save":
            return {"status": "ok", "path": str(Path(stub) / name)}
        opened = os.environ.get("BUGREPORT_DIALOG_STUB_OPEN", "")
        return {"status": "ok", "path": opened} if opened else {"status": "cancelled"}

    verb = "Save" if mode == "save" else "Open"
    args = {"mode": mode, "ext": ext, "label": label, "name": name, "dir": folder,
            "title": f"{verb} {label}" if mode == "save" else "Open bug report"}

    if not _lock.acquire(blocking=False):
        return {"status": "busy", "reason": "A Save or Open dialog is already open. It may be behind the browser window."}
    try:
        reasons = []
        for method in _methods():
            try:
                result = method(args)
            except (OSError, subprocess.SubprocessError) as exc:
                result = {"status": "unavailable", "reason": f"{method.__name__}: {exc}"}
            if result["status"] != "unavailable":
                return result
            reasons.append(result.get("reason", ""))
        return {"status": "unavailable", "reason": "; ".join(r for r in reasons if r)}
    finally:
        _lock.release()


def fix_extension(path: str, kind: str) -> Path:
    """Make sure the chosen path ends with the right extension (users often type just a name)."""
    ext = KINDS[kind][0]
    p = Path(path).expanduser()
    if p.suffix.lower() != ext:
        p = p.with_name(p.name + ext)
    return p


def reveal(path: str, select: bool = True) -> None:
    """Open the file's folder in Explorer / Finder / the file manager (select=True), or open the file itself."""
    p = Path(path)
    if sys.platform == "win32":
        if select:
            subprocess.Popen(["explorer", "/select,", str(p)])
        else:
            os.startfile(str(p))  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.Popen(["open", "-R", str(p)] if select else ["open", str(p)])
    else:
        subprocess.Popen(["xdg-open", str(p.parent if select else p)])
