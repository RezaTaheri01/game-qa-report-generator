"""Word (DOCX) export with python-docx.

Mirrors the HTML/PDF report: colored title band (with optional logo), report information,
summary, overview (several bugs), then one block per bug. Honors the report settings:
paper size, color theme, confidentiality label, logo and one-bug-per-page.
Right-to-left text (Persian, Arabic, Hebrew) is written as RTL paragraphs.
"""
from __future__ import annotations

import threading
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace

from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt, RGBColor

from app.model import has_rtl, image_size, normalize

INK, INK2, MUTED, LINE, LIGHT, SOFT = "0F172A", "334155", "64748B", "E2E8F0", "F1F5F9", "F8FAFC"
GREEN, GREEN_BG, GREEN_LINE = "15803D", "F0FDF4", "BBF7D0"
RED, RED_BG, RED_LINE = "B91C1C", "FEF2F2", "FECACA"
FONT, RTL_FONT, MONO = "Calibri", "Tahoma", "Consolas"
MARGIN_LR = 18
IMG_MAX_W, IMG_MAX_H = 150, 120  # mm

T = SimpleNamespace(dark="0B1F3A", accent="1D4ED8", soft="DBEAFE", content_w=174.0)
_build_lock = threading.Lock()

PPR_AFTER_BDR = (
    "w:shd", "w:tabs", "w:suppressAutoHyphens", "w:kinsoku", "w:wordWrap", "w:overflowPunct",
    "w:topLinePunct", "w:autoSpaceDE", "w:autoSpaceDN", "w:bidi", "w:adjustRightInd",
    "w:snapToGrid", "w:spacing", "w:ind", "w:contextualSpacing", "w:mirrorIndents",
    "w:suppressOverlap", "w:jc", "w:textDirection", "w:textAlignment", "w:textboxTightWrap",
    "w:outlineLvl", "w:divId", "w:cnfStyle", "w:rPr", "w:sectPr", "w:pPrChange",
)
PPR_AFTER_BIDI = PPR_AFTER_BDR[PPR_AFTER_BDR.index("w:adjustRightInd"):]


# --------------------------------------------------------------------------- low-level helpers

def rgb(hex_color: str) -> RGBColor:
    return RGBColor.from_string(hex_color.lstrip("#").upper())


def hexval(hex_color: str) -> str:
    return hex_color.lstrip("#").upper()


def set_fonts(rpr_owner, name: str, cs_name: str | None = None) -> None:
    """Force a font on a run or style, removing theme font overrides."""
    rpr = rpr_owner.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    for attr in ("w:ascii", "w:hAnsi", "w:eastAsia"):
        rfonts.set(qn(attr), name)
    rfonts.set(qn("w:cs"), cs_name or name)
    for attr in ("w:asciiTheme", "w:hAnsiTheme", "w:cstheme", "w:eastAsiaTheme"):
        rfonts.attrib.pop(qn(attr), None)


RPR_SEQ = [
    "w:rStyle", "w:rFonts", "w:b", "w:bCs", "w:i", "w:iCs", "w:caps", "w:smallCaps", "w:strike",
    "w:dstrike", "w:outline", "w:shadow", "w:emboss", "w:imprint", "w:noProof", "w:snapToGrid",
    "w:vanish", "w:webHidden", "w:color", "w:spacing", "w:w", "w:kern", "w:position", "w:sz",
    "w:szCs", "w:highlight", "w:u", "w:effect", "w:bdr", "w:shd", "w:fitText", "w:vertAlign",
    "w:rtl", "w:cs", "w:em", "w:lang", "w:eastAsianLayout", "w:specVanish", "w:oMath",
]


def _rpr_flag(rpr, tag: str, val: str | None = None) -> None:
    """Insert a run property in schema order (Word rejects out-of-order run properties)."""
    if rpr.find(qn(tag)) is not None:
        return
    el = OxmlElement(tag)
    if val is not None:
        el.set(qn("w:val"), val)
    rpr.insert_element_before(el, *RPR_SEQ[RPR_SEQ.index(tag) + 1:])


def add_run(par, text, size=10, bold=False, italic=False, color=INK, font=FONT):
    run = par.add_run(text)
    rtl = has_rtl(text)
    set_fonts(run._r, font, RTL_FONT if rtl else None)
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = rgb(color)
    if rtl:
        rpr = run._r.get_or_add_rPr()
        if bold:
            _rpr_flag(rpr, "w:bCs")
        _rpr_flag(rpr, "w:szCs", str(int(round(size * 2))))
        _rpr_flag(rpr, "w:rtl")
    return run


def fmt(par, before=0, after=0, keep_next=False, keep_lines=False, line=None, align=None):
    pf = par.paragraph_format
    pf.space_before, pf.space_after = Pt(before), Pt(after)
    pf.keep_with_next = keep_next
    pf.keep_together = keep_lines
    if line:
        pf.line_spacing = line
    if align is not None:
        par.alignment = align
    return par


def auto_dir(par, text: str) -> None:
    """Mark a paragraph right-to-left when its text starts with an RTL script."""
    from app.model import text_dir

    if text_dir(text) == "rtl":
        ppr = par._p.get_or_add_pPr()
        if ppr.find(qn("w:bidi")) is None:
            ppr.insert_element_before(OxmlElement("w:bidi"), *PPR_AFTER_BIDI)


def p_border(par, side: str, color: str, sz: int = 8, space: int = 1) -> None:
    ppr = par._p.get_or_add_pPr()
    bdr = ppr.find(qn("w:pBdr"))
    if bdr is None:
        bdr = OxmlElement("w:pBdr")
        ppr.insert_element_before(bdr, *PPR_AFTER_BDR)
    el = OxmlElement(f"w:{side}")
    for k, v in (("val", "single"), ("sz", str(sz)), ("space", str(space)), ("color", color)):
        el.set(qn(f"w:{k}"), v)
    bdr.append(el)


def add_field(par, instr: str, **run_kw) -> None:
    def fld(kind):
        r = add_run(par, "", **run_kw)
        c = OxmlElement("w:fldChar")
        c.set(qn("w:fldCharType"), kind)
        r._r.append(c)

    fld("begin")
    r = add_run(par, "", **run_kw)
    it = OxmlElement("w:instrText")
    it.set(qn("xml:space"), "preserve")
    it.text = f" {instr} "
    r._r.append(it)
    fld("separate")
    add_run(par, "1", **run_kw)
    fld("end")


def cell_style(cell, fill=None, borders=None, margins=None, valign=None) -> None:
    """borders: {'top': (color, eighths), ...} (missing sides are 'nil'); margins: twips (t, l, b, r)."""
    tcpr = cell._tc.get_or_add_tcPr()
    if borders is not None:
        b = OxmlElement("w:tcBorders")
        for side in ("top", "left", "bottom", "right"):
            el = OxmlElement(f"w:{side}")
            if side in borders:
                color, sz = borders[side]
                for k, v in (("val", "single"), ("sz", str(sz)), ("space", "0"), ("color", color)):
                    el.set(qn(f"w:{k}"), v)
            else:
                el.set(qn("w:val"), "nil")
            b.append(el)
        tcpr.append(b)
    if fill:
        shd = OxmlElement("w:shd")
        for k, v in (("val", "clear"), ("color", "auto"), ("fill", hexval(fill))):
            shd.set(qn(f"w:{k}"), v)
        tcpr.append(shd)
    if margins:
        mar = OxmlElement("w:tcMar")
        for side, w in zip(("top", "left", "bottom", "right"), margins):
            el = OxmlElement(f"w:{side}")
            el.set(qn("w:w"), str(w))
            el.set(qn("w:type"), "dxa")
            mar.append(el)
        tcpr.append(mar)
    if valign:
        cell.vertical_alignment = valign


def row_flags(row, cant_split=True, header=False) -> None:
    trpr = row._tr.get_or_add_trPr()
    if cant_split:
        trpr.append(OxmlElement("w:cantSplit"))
    if header:
        trpr.append(OxmlElement("w:tblHeader"))


def make_table(container, rows, widths_mm):
    table = container.add_table(rows=rows, cols=len(widths_mm))
    table.autofit = False
    table.alignment = WD_TABLE_ALIGNMENT.LEFT
    for i, w in enumerate(widths_mm):
        table.columns[i].width = Mm(w)
        for cell in table.columns[i].cells:
            cell.width = Mm(w)
    return table


def clear_cell(cell):
    par = cell.paragraphs[0]
    fmt(par)
    return par


def gap(doc, pts=6):
    par = doc.add_paragraph()
    fmt(par, line=Pt(pts))
    add_run(par, "", size=1)
    return par


def text_par(container, text, size=10, color=INK, after=4, italic=False, bold=False, keep_next=False, first_in_cell=False):
    par = clear_cell(container) if first_in_cell else container.add_paragraph()
    fmt(par, after=after, keep_next=keep_next)
    add_run(par, text, size=size, color=color, italic=italic, bold=bold)
    auto_dir(par, text)
    return par


# --------------------------------------------------------------------------- document parts

def setup_document(n: dict) -> Document:
    s = n["settings"]
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Mm(s["paper_size"]["width_mm"]), Mm(s["paper_size"]["height_mm"])
    sec.left_margin = sec.right_margin = Mm(MARGIN_LR)
    sec.top_margin, sec.bottom_margin = Mm(22), Mm(20)
    sec.header_distance, sec.footer_distance = Mm(9), Mm(9)
    sec.different_first_page_header_footer = True

    normal = doc.styles["Normal"]
    set_fonts(normal.element, FONT, RTL_FONT)
    normal.font.size = Pt(10)
    normal.font.color.rgb = rgb(INK)

    h1 = doc.styles["Heading 1"]
    set_fonts(h1.element, FONT, RTL_FONT)
    h1.font.size, h1.font.bold, h1.font.color.rgb = Pt(13), True, rgb(T.dark)
    h1.paragraph_format.space_before, h1.paragraph_format.space_after = Pt(18), Pt(8)
    h1.paragraph_format.keep_with_next = True
    ppr = h1.element.get_or_add_pPr()
    bdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    for k, v in (("val", "single"), ("sz", "12"), ("space", "4"), ("color", T.accent)):
        bottom.set(qn(f"w:{k}"), v)
    bdr.append(bottom)
    ppr.insert_element_before(bdr, *PPR_AFTER_BDR)

    h2 = doc.styles["Heading 2"]
    set_fonts(h2.element, FONT, RTL_FONT)
    h2.font.size, h2.font.bold, h2.font.color.rgb = Pt(13), True, rgb(T.dark)
    h2.paragraph_format.space_before = h2.paragraph_format.space_after = Pt(0)
    h2.paragraph_format.keep_with_next = True

    r = n["report"]
    cp = doc.core_properties
    cp.title = f"{r['game_title'] or 'Game'} - Bug Report"
    cp.author = r["tester"] or "QA"
    cp.subject = r["build_version"]
    cp.keywords = "bug report, QA"

    header_footer(sec, n)
    return doc


def header_footer(sec, n: dict) -> None:
    r, s = n["report"], n["settings"]
    kw = dict(size=7.5, color=MUTED)
    title = r["game_title"] or "Bug Report"
    if r["build_version"]:
        title += f"  \u00b7  {r['build_version']}"
    for part in (sec.header, sec.first_page_header, sec.footer, sec.first_page_footer):
        part.is_linked_to_previous = False

    hp = sec.header.paragraphs[0]
    fmt(hp)
    hp.paragraph_format.tab_stops.add_tab_stop(Mm(T.content_w), WD_TAB_ALIGNMENT.RIGHT)
    add_run(hp, title, **kw)
    add_run(hp, "\tBug Report", size=7.5, color="94A3B8")
    p_border(hp, "bottom", LINE, 4, 4)
    fmt(sec.first_page_header.paragraphs[0])

    for ftr in (sec.footer, sec.first_page_footer):
        fp = ftr.paragraphs[0]
        fmt(fp)
        fp.paragraph_format.tab_stops.add_tab_stop(Mm(T.content_w), WD_TAB_ALIGNMENT.RIGHT)
        add_run(fp, s["confidential"] or "Bug Report", size=7.5, color="94A3B8", bold=bool(s["confidential"]))
        add_run(fp, "\tPage ", **kw)
        add_field(fp, "PAGE", **kw)
        add_run(fp, " of ", **kw)
        add_field(fp, "NUMPAGES", **kw)


def title_band(doc, n: dict) -> None:
    r, s = n["report"], n["settings"]
    band = make_table(doc, 1, [T.content_w])
    cell = band.cell(0, 0)
    cell_style(cell, fill=T.dark, borders={"bottom": (T.accent, 32)}, margins=(220, 320, 240, 320))

    top = clear_cell(cell)
    fmt(top, after=4)
    top.paragraph_format.tab_stops.add_tab_stop(Mm(T.content_w - 11.5), WD_TAB_ALIGNMENT.RIGHT)
    if s["logo_file"]:
        try:
            top.add_run().add_picture(str(s["logo_file"]), height=Mm(9))
            add_run(top, "   ", size=8)
        except Exception:
            pass
    add_run(top, (r["studio"] or "Game QA").upper(), size=8, bold=True, color="CBD5E1")
    kind = "BUG REPORT" + (f"  \u00b7  {len(n['bugs'])} ISSUES" if len(n["bugs"]) > 1 else "")
    if s["confidential"]:
        kind = s["confidential"].upper() + "   \u00b7   " + kind
    add_run(top, "\t" + kind, size=8, color="CBD5E1")

    title = cell.add_paragraph()
    fmt(title, before=8, after=3)
    add_run(title, r["game_title"] or "Untitled Game", size=26, bold=True, color="FFFFFF")
    auto_dir(title, r["game_title"])

    sub = [f"Build {r['build_version']}" if r["build_version"] else "", r["platform"], r["test_date_pretty"]]
    sub = "  \u00b7  ".join(x for x in sub if x)
    if sub:
        sp = cell.add_paragraph()
        fmt(sp)
        add_run(sp, sub, size=10.5, color="CBD5E1")
    row_flags(band.rows[0])


def section_heading(doc, text: str) -> None:
    doc.add_heading(text, level=1)


def info_section(doc, n: dict) -> None:
    info, summary = n["info"], n["report"]["summary"]
    if info:
        section_heading(doc, "Report Information")
        rows = -(-len(info) // 2)
        half = T.content_w / 2
        table = make_table(doc, rows, [half * 0.4, half * 0.6, half * 0.4, half * 0.6])
        line = {"bottom": (LINE, 6)}
        for i in range(rows * 2):
            r_i, side = i // 2, i % 2
            lab_cell, val_cell = table.cell(r_i, side * 2), table.cell(r_i, side * 2 + 1)
            cell_style(lab_cell, borders=line, margins=(80, 0 if side == 0 else 200, 80, 60))
            cell_style(val_cell, borders=line, margins=(80, 60, 80, 120))
            if i < len(info):
                label_text, value = info[i]
                add_run(clear_cell(lab_cell), label_text.upper(), size=7, bold=True, color=MUTED)
                text_par(val_cell, value, size=9.5, bold=True, after=0, first_in_cell=True)
            else:
                clear_cell(lab_cell)
                clear_cell(val_cell)
        for row in table.rows:
            row_flags(row)
    if summary:
        section_heading(doc, "Summary")
        text_par(doc, summary, size=10.5, color=INK2, after=4)


def overview_section(doc, n: dict) -> None:
    if len(n["bugs"]) < 2:
        return
    section_heading(doc, "Issues at a Glance")
    tiles = [(s["value"].upper(), s["count"], hexval(s["color"])) for s in n["severity_counts"] if s["count"]]
    if tiles:
        table = make_table(doc, 1, [27] * len(tiles))
        for i, (lab, count, color) in enumerate(tiles):
            cell = table.cell(0, i)
            cell_style(cell, fill=SOFT, margins=(70, 60, 70, 60),
                       borders={"top": (color, 24), "left": ("FFFFFF", 30), "right": ("FFFFFF", 30), "bottom": (LINE, 4)})
            np_ = clear_cell(cell)
            np_.alignment = WD_ALIGN_PARAGRAPH.CENTER
            add_run(np_, str(count), size=16, bold=True, color=color)
            lp = cell.add_paragraph()
            fmt(lp, align=WD_ALIGN_PARAGRAPH.CENTER)
            add_run(lp, lab, size=7, bold=True, color=MUTED)
        row_flags(table.rows[0])
        gap(doc, 9)

    w = T.content_w
    widths = [w * 0.13, w * 0.42, w * 0.14, w * 0.12, w * 0.19]
    table = make_table(doc, 1 + len(n["bugs"]), widths)
    for i, head in enumerate(("ID", "TITLE", "SEVERITY", "PRIORITY", "CATEGORY")):
        cell = table.cell(0, i)
        cell_style(cell, fill=T.dark, margins=(70, 100, 70, 100), valign=WD_CELL_VERTICAL_ALIGNMENT.CENTER)
        add_run(clear_cell(cell), head, size=7.5, bold=True, color="FFFFFF")
    row_flags(table.rows[0], header=True)
    for r_i, b in enumerate(n["bugs"], 1):
        fill = SOFT if r_i % 2 == 0 else "FFFFFF"
        values = [
            (b["id"], dict(bold=True, color=T.accent)),
            (b["title"], {}),
            (b["severity"].upper(), dict(bold=True, color=hexval(b["color"]))),
            (b["priority"], {}),
            (b["category"] or "-", {}),
        ]
        for c_i, (text, kw) in enumerate(values):
            cell = table.cell(r_i, c_i)
            cell_style(cell, fill=fill, borders={"bottom": (LINE, 4)}, margins=(70, 100, 70, 100),
                       valign=WD_CELL_VERTICAL_ALIGNMENT.CENTER)
            par = clear_cell(cell)
            add_run(par, text, size=9, **kw)
            auto_dir(par, text)
        row_flags(table.rows[r_i])


def label(doc, text: str) -> None:
    par = doc.add_paragraph()
    fmt(par, before=10, after=2, keep_next=True)
    add_run(par, text.upper(), size=7.5, bold=True, color=T.accent)


def bug_header(doc, b: dict) -> None:
    table = make_table(doc, 1, [T.content_w])
    row_flags(table.rows[0])
    cell = table.cell(0, 0)
    cell_style(cell, borders={"top": (hexval(b["color"]), 32), "left": (LINE, 4), "right": (LINE, 4)},
               margins=(140, 200, 60, 200))
    top = clear_cell(cell)
    top.paragraph_format.keep_with_next = True
    add_run(top, b["id"] + "   ", size=8.5, bold=True, color=MUTED)
    add_run(top, b["severity"].upper(), size=7.5, bold=True, color=hexval(b["color"]))
    tp = cell.add_paragraph()
    tp.style = doc.styles["Heading 2"]
    fmt(tp, before=3, after=2, keep_next=True)
    add_run(tp, b["title"], size=13, bold=True, color=T.dark)
    auto_dir(tp, b["title"])


def bug_facts(doc, b: dict) -> None:
    w = T.content_w / 4
    table = make_table(doc, 1, [w] * 4)
    row_flags(table.rows[0])
    cells = [
        ("SEVERITY", b["severity"], hexval(b["color"])),
        ("PRIORITY", b["priority"], hexval(b["priority_color"])),
        ("CATEGORY", b["category"] or "-", INK),
        ("REPRODUCIBILITY", b["reproducibility"] or "-", INK),
    ]
    for i, (lab, val, color) in enumerate(cells):
        cell = table.cell(0, i)
        borders = {"top": (LINE, 6), "bottom": (LINE, 6)}
        borders["left"] = (LINE, 4)
        if i == 3:
            borders["right"] = (LINE, 4)
        cell_style(cell, fill=SOFT, borders=borders, margins=(80, 200 if i == 0 else 140, 80, 100))
        lp = clear_cell(cell)
        lp.paragraph_format.keep_with_next = True
        add_run(lp, lab, size=7, bold=True, color=MUTED)
        vp = cell.add_paragraph()
        fmt(vp, keep_next=True)
        add_run(vp, val, size=9.5, bold=True, color=color)


def details_block(doc, b: dict) -> None:
    rows = [(k, v) for k, v in (("AFFECTED AREA", b["area"]), ("REGRESSION", b["regression_text"]),
                                ("ENVIRONMENT", b["environment"])) if v]
    if not rows:
        return
    gap(doc, 6)
    table = make_table(doc, len(rows), [34, T.content_w - 34])
    for i, (k, v) in enumerate(rows):
        lc, vc = table.cell(i, 0), table.cell(i, 1)
        cell_style(lc, margins=(30, 0, 30, 60))
        cell_style(vc, margins=(30, 60, 30, 60))
        add_run(clear_cell(lc), k, size=7, bold=True, color=MUTED)
        text_par(vc, v, size=9.5, after=0, first_in_cell=True)
        row_flags(table.rows[i])


def steps_block(doc, steps: list[str]) -> None:
    label(doc, "Steps to Reproduce")
    for i, step in enumerate(steps, 1):
        par = doc.add_paragraph()
        fmt(par, after=3, keep_lines=True)
        pf = par.paragraph_format
        pf.left_indent, pf.first_line_indent = Mm(7), Mm(-7)
        pf.tab_stops.add_tab_stop(Mm(7))
        add_run(par, f"{i}.", size=10, bold=True, color=T.dark)
        add_run(par, f"\t{step}", size=10)
        auto_dir(par, step)


def results_block(doc, b: dict) -> None:
    gap(doc, 8)
    half = T.content_w / 2
    table = make_table(doc, 1, [half, half])
    spec = [
        ("EXPECTED RESULT", b["expected"], GREEN_BG, GREEN, GREEN_LINE),
        ("ACTUAL RESULT", b["actual"], RED_BG, RED, RED_LINE),
    ]
    for i, (head, body, bg, color, line) in enumerate(spec):
        cell = table.cell(0, i)
        borders = {k: (line, 6) for k in ("top", "left", "bottom", "right")}
        cell_style(cell, fill=bg, borders=borders, margins=(110, 160, 110, 160))
        hp = clear_cell(cell)
        fmt(hp, after=3)
        add_run(hp, head, size=7.5, bold=True, color=color)
        if body:
            text_par(cell, body, size=10, after=0)
        else:
            text_par(cell, "Not provided", size=10, color=MUTED, italic=True, after=0)
    row_flags(table.rows[0])


def log_block(doc, text: str, truncated: bool) -> None:
    table = make_table(doc, 1, [T.content_w])
    cell = table.cell(0, 0)
    cell_style(cell, fill="0F172A", margins=(90, 140, 90, 140))
    add_run(clear_cell(cell), text + ("\n... (truncated)" if truncated else ""), size=7.5, color="E2E8F0", font=MONO)
    gap(doc, 4)


def image_size_mm(path: Path) -> float:
    size = image_size(path)
    if not size:
        return IMG_MAX_W
    w, h = size
    aspect = h / w if w else 1
    # never upscale tiny images beyond their natural size at ~110 dpi
    natural = w / 110 * 25.4
    return max(20.0, min(IMG_MAX_W, IMG_MAX_H / aspect, natural))


def evidence_block(doc, evidence: list[dict]) -> None:
    label(doc, "Evidence & Attachments")
    for ev in evidence:
        caption = ev["caption"]
        if ev["type"] == "image" and ev.get("file"):
            try:
                width = image_size_mm(ev["file"])
                par = doc.add_paragraph()
                fmt(par, before=4, after=2, keep_next=True, align=WD_ALIGN_PARAGRAPH.CENTER)
                par.add_run().add_picture(str(ev["file"]), width=Mm(width))
                cp = doc.add_paragraph()
                fmt(cp, after=8, align=WD_ALIGN_PARAGRAPH.CENTER)
                add_run(cp, f"Figure {ev.get('figure', '')}", size=8.5, bold=True, color=INK2)
                if caption:
                    add_run(cp, "  " + caption, size=8.5, color=MUTED)
                continue
            except Exception:
                ev = {**ev, "unreadable": True}

        kind = {"image": "IMAGE", "video": "VIDEO", "log": "LOG"}[ev["type"]]
        par = doc.add_paragraph()
        fmt(par, before=3, after=3, keep_next=bool(ev["text"]))
        add_run(par, kind + "   ", size=7.5, bold=True, color=MUTED)
        if caption:
            add_run(par, caption + "   ", size=9.5, bold=True)
        if ev["display_path"]:
            add_run(par, ev["name"] or ev["display_path"], size=8.5,
                    color=T.accent if ev["remote"] else INK2, font=MONO)
            if ev["remote"] and ev["name"] != ev["display_path"]:
                add_run(par, f"  ({ev['display_path']})", size=7.5, color=MUTED, font=MONO)
        if ev["missing"]:
            add_run(par, "   file not found", size=8.5, italic=True, color=RED)
        elif ev["unreadable"]:
            add_run(par, "   image format can't be displayed", size=8.5, italic=True, color=RED)
        if ev["text"]:
            log_block(doc, ev["text"], ev["text_truncated"])


def bug_section(doc, b: dict) -> None:
    bug_header(doc, b)
    bug_facts(doc, b)
    details_block(doc, b)
    if b["description"]:
        label(doc, "Description")
        text_par(doc, b["description"])
    if b["preconditions"]:
        label(doc, "Preconditions")
        text_par(doc, b["preconditions"])
    if b["element"]:
        label(doc, "Element")
        text_par(doc, b["element"])
    if b["steps"]:
        steps_block(doc, b["steps"])
    if b["expected"] or b["actual"]:
        results_block(doc, b)
    if b["workaround"]:
        label(doc, "Workaround")
        text_par(doc, b["workaround"])
    if b["evidence"]:
        evidence_block(doc, b["evidence"])
    if b["notes"]:
        label(doc, "Additional Notes")
        text_par(doc, b["notes"], color=INK2)


# --------------------------------------------------------------------------- entry point

def build_docx(data: dict, out_path: str | Path | None = None, base_dir=None) -> bytes:
    """Render a report dict to DOCX bytes; also writes to out_path when given."""
    n = normalize(data, mode="docx", base_dir=base_dir)
    s = n["settings"]
    with _build_lock:
        c = s["colors"]
        T.dark, T.accent, T.soft = hexval(c["dark"]), hexval(c["accent"]), hexval(c["soft"])
        T.content_w = s["paper_size"]["width_mm"] - 2 * MARGIN_LR

        doc = setup_document(n)
        title_band(doc, n)
        info_section(doc, n)
        overview_section(doc, n)

        if n["bugs"]:
            multi = len(n["bugs"]) > 1
            if multi:
                doc.add_page_break()
            section_heading(doc, "Issue Details" if multi else "Bug Details")
            for i, b in enumerate(n["bugs"]):
                if i:
                    if s["page_break_per_bug"]:
                        doc.add_page_break()
                    else:
                        gap(doc, 16)
                bug_section(doc, b)
        else:
            text_par(doc, "No bug added to this report yet.", color=MUTED, italic=True)

        buf = BytesIO()
        doc.save(buf)
    out = buf.getvalue()
    if out_path:
        Path(out_path).write_bytes(out)
    return out
