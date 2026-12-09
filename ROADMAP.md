# Game QA Report Generator - Project Roadmap & Specification

A professional, block-based Game QA reporting tool designed to create structured bug reports and export them to Microsoft Word (DOCX) and print-ready PDF.

The tool makes game testing reports fast to write, clean to read, and consistent across testing sessions and platforms.

---

## Project Status: Completed (v3.0)

All planned core phases (Phases 1–6) are complete, along with Phase 7 enhancements (native Save As dialogs, Chromium/Edge headless fallback engine, base64 PDF image embedding, Persian/Arabic RTL support, and multi-theme branding).

---

## Project Goals

- [x] Create professional and colorful Game QA reports with executive summary tables.
- [x] Use reusable blocks for individual bug reports.
- [x] Add, duplicate, delete (with undo), and reorder bug blocks.
- [x] Attach screenshots (PNG, JPG, WebP, GIF, BMP, TIFF, SVG), videos, and log files.
- [x] Live interactive preview updating as you type.
- [x] Export reports to styled, editable Word (.docx) documents.
- [x] Export reports to print-ready PDF files (A4 and US Letter).
- [x] Maintain consistent formatting across HTML preview, PDF, and DOCX exports.
- [x] Native OS Save As / Open file dialogs across Windows, macOS, and Linux.

---

## Implemented Features

### Report Information
- **Game & Build:** Game title, studio or project name, report ID, build version, branch / changelist.
- **Test Environment:** Target platform (prefilled dropdown or custom), operating system, hardware / device specs.
- **Test Session:** Tester name, test date, test type (Functional, Regression, Smoke, Sanity, Performance, Compliance, Localization, Exploratory), test session summary.

### Bug Report Blocks
Each bug block contains:
- **Identification:** Bug ID (auto-generated sequence, editable), Title.
- **Classification:** Severity (Critical, High, Medium, Low) with custom color tagging; Priority (Urgent, High, Normal, Low); Category (Crash, Gameplay, Visual, Audio, UI, Physics, Networking, Performance, Save/Load, Quest, AI, Localization); Affected Area.
- **Reproduction:** Reproducibility rate (Always 10/10, Often 7/10, Sometimes 5/10, Rare 1/10, Once); Regression indicator (Yes, No, Not checked) and Last good build.
- **Description & Context:** Description, preconditions, specific environment overrides.
- **Reproduction Steps:** Dynamic step editor (Enter adds step, Backspace removes empty step, Alt+↑/↓ reorders, paste numbered list to auto-split).
- **Results:** Distinct Expected Result (green) and Actual Result (red) callout boxes.
- **Resolution Aid:** Workaround instructions.
- **Evidence & Attachments:** Screenshots with figure captions and lightbox preview, video references, log snippets with syntax preview. Drag-and-drop, clipboard paste (Ctrl/Cmd+V), and local path import.
- **Additional Notes:** Freeform QA notes or developer hints.

### Report Editor UI/UX
- **Sidebar:** Visual bug list with severity dots, ID, title, completeness indicators (n/5 required fields or checkmark), drag-and-drop reordering, and quick-add button.
- **Real-Time Validation:** "Checks" panel highlighting missing mandatory fields (title, description, steps, expected, actual); clicking any check jumps directly to the field.
- **Document Operations:** Native OS Save As, Save, and Open dialogs, automatic draft recovery, and File menu actions.
- **Branding & Layout:** 6 color themes (Navy, Crimson, Forest, Purple, Slate, Teal), custom studio logo upload, confidentiality presets (Confidential, Internal use only, Under NDA, Do not distribute), and optional "Start each bug on a new page" pagination.

---

## Technology Stack

| Technology | Purpose |
|---|---|
| **Python 3.8+ / Flask** | Lightweight local server, CLI commands, and export orchestration |
| **Jinja2** | Server-side templating for HTML preview and PDF generation |
| **Vanilla JS (ES6+)** | Zero-dependency reactive editor, drag-and-drop, keyboard navigation, autosave |
| **Modern CSS** | Clean responsive UI, print stylesheets (`@page`, page-break rules, CSS variables) |
| **JSON** | Portable single-file report storage matching strict schema (v3) |
| **python-docx** | Low-level OpenXML Word document generation with custom tables, callout boxes, and headers/footers |
| **WeasyPrint** | Primary standards-compliant CSS Paged Media PDF generation engine |
| **Chromium / Edge Headless** | Automatic zero-configuration PDF fallback engine when GTK/WeasyPrint is unavailable (especially on Windows) |
| **Pillow (PIL)** | Image normalization, EXIF rotation fix, downscaling, and format conversion |
| **Native Dialog Handlers** | `tkinter`, PowerShell/WinForms (Windows), AppleScript (macOS), `zenity`/`kdialog` (Linux) |

---

## Project Roadmap Status

### Phase 1: Report Structure
- [x] Define report-level fields schema
- [x] Define bug-level fields schema
- [x] Create comprehensive sample bug report (`example_report.json`)
- [x] Define severity, priority, category, and reproducibility enums

### Phase 2: HTML/CSS Template
- [x] Create report layout with hero cover band
- [x] Design report information summary grid
- [x] Design bug report blocks with color-coded severity/priority
- [x] Add executive "Issues at a Glance" table for multi-bug reports
- [x] Create print stylesheets with page break rules and running footers
- [x] Implement responsive split-screen live preview

### Phase 3: Block Editor
- [x] Add, duplicate, delete (with undo), and reorder bug blocks
- [x] Fast step editor with keyboard navigation and list splitting
- [x] Screenshot and evidence dropzone, file browser, and clipboard paste
- [x] Autosave to `_draft.json` and `localStorage`
- [x] Structured validation and real-time checks list
- [x] JSON serialization and deserialization

### Phase 4: Word Export (.docx)
- [x] Generate formatted DOCX documents from report JSON
- [x] Add branded header, title band, studio logo, and page numbering
- [x] Format colored bug blocks, fact tables, and numbered step lists
- [x] Embed evidence screenshots with captions
- [x] Complex script and RTL text support for Persian/Arabic

### Phase 5: PDF Export
- [x] Dual-engine PDF export (WeasyPrint + Headless Edge/Chrome fallback)
- [x] Base64 data URI image embedding (fixes broken image links across all OS environments)
- [x] A4 and US Letter page geometry support
- [x] Dynamic page numbering ("Page X of Y") and confidentiality footers
- [x] Page break controls and evidence block orphan prevention

### Phase 6: Testing and Polish
- [x] Automated test suite (34 scenario tests covering single/multi-bug, corrupt images, fallback engines, and CLI)
- [x] Cross-platform launchers (`run.bat`, `run.command`, `run.sh`) with auto-venv setup
- [x] Unicode filename and non-ASCII path support
- [x] Visual polish and responsive layout verification across mobile and desktop

### Phase 7: Save As System & Native Integration (Added)
- [x] Native OS Save As / Open file dialogs
- [x] Remember last-used directories per file type (PDF, DOCX, JSON)
- [x] Unsaved changes tracking (indicator dot, window title update, dirty warnings)
- [x] "Open" and "Show in folder" actions upon successful export
- [x] Web fallback when operating without desktop dialog capability

---

## Project Structure

```text
game_qa_reporter/
├── app/
│   ├── data/
│   │   └── report_schema.json    # Schema definitions, enums, themes, defaults
│   ├── static/
│   │   ├── css/
│   │   │   ├── editor.css        # Editor layout, sidebar, forms, toasts, dialogs
│   │   │   ├── report.css        # Report visual theme, callout styling, badges
│   │   │   └── print.css         # Paged media rules, page breaks, running headers
│   │   └── js/
│   │       └── editor.js         # Reactive UI, drag/drop, validation, Save As flow
│   ├── templates/
│   │   ├── editor.html           # Main application shell and top navigation
│   │   ├── report.html           # Top-level report template
│   │   └── bug_block.html        # Individual bug block layout
│   ├── filedialog.py             # OS-native Save As and Open dialog abstractions
│   ├── model.py                  # Normalization, image pipeline, path resolver, validation
│   └── render.py                 # Jinja2 rendering pipeline and dynamic CSS injection
│
├── exporters/
│   ├── pdf_export.py             # WeasyPrint + headless Chromium/Edge PDF exporter
│   └── word_export.py            # python-docx exporter with custom styling and RTL
│
├── assets/
│   ├── branding/                 # Studio logos
│   ├── logs/                     # Attached error logs
│   ├── screenshots/              # Evidence images
│   └── videos/                   # Video reference attachments
│
├── reports/
│   ├── example_report.json       # Reference multi-issue report
│   ├── example_report.pdf        # Pre-rendered sample PDF
│   └── example_report.docx       # Pre-rendered sample Word document
│
├── tests/
│   └── test_exports.py           # 34 automated unit and integration tests
│
├── main.py                       # Flask server and CLI command runner
├── requirements.txt              # Core dependencies
├── run.bat                       # Windows one-click launcher
├── run.command                   # macOS double-click launcher
├── run.sh                        # Linux launcher
├── ROADMAP.md                    # Project roadmap and technical specification
└── README.md                     # User documentation and quick start guide
```

---

## Future Improvements (Post-v3 Backlog)

- [ ] Direct export/sync integration with Jira, GitHub Issues, and Linear
- [ ] In-browser image annotation (crop, draw arrows, highlight callouts)
- [ ] Video clip trimming and animated GIF conversion
- [ ] Performance profiling graph blocks (FPS, frametime, memory charts)
- [ ] Crash dump (.dmp) stack trace parser
- [ ] Multi-language report localization (exporting report UI labels to German, Japanese, etc.)
