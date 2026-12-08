# Game Bug Report Generator

Write clean, professional game bug reports in your browser and export them as **PDF** or **Word (.docx)**.
It's a report writer, not a bug tracker: no statuses, no database. One report = one JSON file.

## Quick start

| System | What to do |
| --- | --- |
| Windows | Double-click `run.bat` |
| macOS | Double-click `run.command` (first time: right-click, Open) |
| Linux | `bash run.sh` |

The first run creates a private `.venv` and installs the requirements. After that the editor opens in your browser at `http://127.0.0.1:8765` (the next free port if 8765 is busy).

Manual install, if you prefer:

```
python -m pip install -r requirements.txt
python main.py serve
```

Needs Python 3.8 or newer.

## What a report contains

**Report information**: game title, studio, report ID, build, branch/changelist, platform, OS, hardware, tester, test date, test type, summary.

**Each bug**: ID, title, severity, priority, category, affected area, reproducibility, regression and last good build, description, preconditions, environment, steps to reproduce, expected result, actual result, workaround, evidence (screenshots, videos, logs) and notes.

Required for a complete bug: title, description, steps, expected and actual result. The **Checks** panel lists anything missing; click an item to jump to the field.

With more than one bug the report adds an "Issues at a Glance" section with severity counts and an overview table.

## Editor tips

- **Steps**: Enter adds a step, Backspace on an empty step removes it, Alt+↑/↓ moves it. Paste a numbered list and it splits into steps.
- **Evidence**: drag files onto the drop zone, paste a screenshot (Ctrl/Cmd+V), or paste a link or a file path (including Windows "Copy as path" with quotes). The file is copied into `assets/` so the report stays portable.
- **Bugs**: drag to reorder in the sidebar, Duplicate for similar issues, Delete has Undo.
- **Autosave**: a safety copy is kept in `reports/_draft.json` while you type, so a crash or closed tab loses nothing.
- **Look & export**: A4 or Letter, 6 color themes, studio logo, confidentiality label (header and every page footer), optional "each bug on a new page".
- Persian, Arabic and other right-to-left text is laid out right-to-left in the PDF and Word file.

## Saving and exporting (Save As)

Every save opens your system's own Save dialog, so you choose the folder and the file name:

| Action | What happens |
| --- | --- |
| **Export PDF** / **Word** | Save dialog, then the file is written straight into the folder you picked. The toast offers **Open** and **Show in folder**. |
| **File → Save as…** (Ctrl+Shift+S) | Save the report as `.json` wherever you like. That file becomes the open report. |
| **File → Save** (Ctrl+S) | Writes to the open report file without asking. The first time, it asks like Save as. |
| **File → Open report…** (Ctrl+O) | Open dialog for any `.json` report, in any folder. |

- The top bar shows the open file's name; a dot means unsaved changes. Click it to show the file in its folder.
- Each type remembers the last folder you used. Suggested names come from the open report's name, or from game, build and date.
- Screenshot paths relative to a report you opened are found next to that report.
- Replacing a report with unsaved changes (New, Open, Load example) asks first.
- Dialogs used: Windows Explorer dialog (tkinter, or PowerShell if tkinter is missing), macOS Finder panel, Linux GTK (zenity) or KDE (kdialog). If the dialog doesn't appear, check behind the browser or on the taskbar.
- No dialog possible (for example, the editor opened from another computer): the browser's own save picker is used, or a normal download.

| Shortcut | Action |
| --- | --- |
| Ctrl/Cmd+S | Save the report |
| Ctrl/Cmd+Shift+S | Save as… |
| Ctrl/Cmd+O | Open a report |
| Ctrl/Cmd+P | Export PDF… |
| Ctrl/Cmd+. | Show/hide preview |
| Alt+N | Add a bug |
| Alt+↑ / Alt+↓ | Previous / next bug (moves a step when the cursor is in one) |

## PDF export and images

The PDF is made by one of two engines, picked automatically:

1. **WeasyPrint**, when its system libraries are installed.
2. **Microsoft Edge, Google Chrome, Brave or Chromium** in headless mode, otherwise. On Windows this is the usual path, since Edge is always there and WeasyPrint needs GTK.

Every image is embedded into the document before printing (resized to 1800 px max, EXIF rotation fixed, WebP/BMP/TIFF/GIF converted). So screenshots show up in the PDF whichever engine runs and wherever the file sits.

Supported image sources: files in `assets/`, paths relative to the project or to the report JSON, absolute paths anywhere on disk, quoted Windows paths, `file://` URIs, `http(s)` links (downloaded once and cached in `.cache/`) and pasted data URIs. A missing or unreadable file prints as a clear "file not found" card instead of breaking the export.

Optional environment variables:

```
PDF_ENGINE=browser                   force the browser engine (or: weasyprint)
BROWSER_PATH=C:\path\to\msedge.exe   use a specific browser
```

## Command line

```
python main.py serve [--port 8765] [--host 127.0.0.1] [--no-browser]
python main.py export reports/example_report.json --pdf --docx [--out folder]
python main.py validate reports/example_report.json
```

`export` without `--pdf` or `--docx` writes both.

## Project layout

```
main.py                    Flask server + CLI
run.bat / run.sh / run.command
app/
  model.py                 normalizing, validation, image pipeline
  filedialog.py            native Save As / Open dialogs
  render.py                HTML rendering for preview and PDF
  data/report_schema.json  fields, severities, themes, paper sizes
  templates/               editor.html, report.html, bug_block.html
  static/css, static/js    editor and report styles, editor logic
exporters/
  pdf_export.py            WeasyPrint + headless browser fallback
  word_export.py           python-docx builder
assets/                    screenshots, videos, logs, branding
reports/                   example report, sample exports, your draft
tests/test_exports.py      34 scenario tests
```

Run the tests with `python -m unittest discover -s tests -v`.

## Troubleshooting

- **"cannot load library ... libgobject"** or any other WeasyPrint error: nothing to fix. The browser engine takes over automatically.
- **"No browser found"**: install Chrome or Edge, or set `BROWSER_PATH`.
- **Port already in use**: the server picks the next free port and prints it.
- **Page numbers in Word** show as fields; if one looks stale, select all and press F9.
- **SVG images**: they print in the PDF; Word can't embed them, so the DOCX shows a note instead. Export a PNG for Word.
- **Videos**: listed as attachments with their file name (a document can't play them).
