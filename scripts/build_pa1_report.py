"""Build the PA1 Word report (docs/PA1_StatIQ_Report.docx) for StatIQ.

Generates a clean academic report in A4 portrait/landscape sections using
python-docx with strict palette compliance (Deep Forest #1B4332, Muted
Terracotta #9C4A2D, Warm Charcoal #222624, Muted Stone #5A625D,
Light Sage Tint #F2F5F3, Border #CED4CF) and zero blue colors.
"""

from __future__ import annotations

from pathlib import Path
from typing import Iterable, Sequence

from docx import Document
from docx.enum.section import WD_ORIENT, WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Mm, Pt, RGBColor
from PIL import Image

# ---------------------------------------------------------------------------
# Paths & Palette Constants
# ---------------------------------------------------------------------------
ROOT_DIR = Path(__file__).resolve().parent.parent
OUT_PATH = ROOT_DIR / "docs" / "PA1_StatIQ_Report.docx"

HEX_PRIMARY = "1B4332"    # Deep Forest
HEX_ACCENT = "9C4A2D"     # Muted Terracotta
HEX_BODY = "222624"       # Warm Charcoal
HEX_MUTED = "5A625D"      # Muted Stone
HEX_ZEBRA = "F2F5F3"      # Light Sage Tint / Callout Fill
HEX_BORDER = "CED4CF"     # Soft Neutral Border
HEX_WHITE = "FFFFFF"

RGB_PRIMARY = RGBColor(0x1B, 0x43, 0x32)
RGB_ACCENT = RGBColor(0x9C, 0x4A, 0x2D)
RGB_BODY = RGBColor(0x22, 0x26, 0x24)
RGB_MUTED = RGBColor(0x5A, 0x62, 0x5D)
RGB_WHITE = RGBColor(0xFF, 0xFF, 0xFF)

FONT_BODY = "Calibri"
FONT_MONO = "Consolas"

# A4 dimensions in mm and dxa (1 mm = 56.692913 dxa; 1 inch = 1440 dxa)
MM_TO_DXA = 1440.0 / 25.4
PORTRAIT_WIDTH_MM = 210.0
PORTRAIT_HEIGHT_MM = 297.0
PORTRAIT_MARGIN_MM = 20.0
PORTRAIT_USABLE_MM = PORTRAIT_WIDTH_MM - 2 * PORTRAIT_MARGIN_MM  # 170 mm

LANDSCAPE_WIDTH_MM = 297.0
LANDSCAPE_HEIGHT_MM = 210.0
LANDSCAPE_MARGIN_MM = 18.0
LANDSCAPE_USABLE_MM = LANDSCAPE_WIDTH_MM - 2 * LANDSCAPE_MARGIN_MM  # 261 mm


def mm_to_dxa(mm_val: float) -> int:
    return int(round(mm_val * MM_TO_DXA))


# ---------------------------------------------------------------------------
# Low-level XML & Formatting Helpers
# ---------------------------------------------------------------------------
def strip_theme_colors(element) -> None:
    """Remove w:themeColor / w:themeShade / w:themeTint from an XML subtree."""
    for color_el in element.xpath(".//w:color"):
        for attr in ("w:themeColor", "w:themeShade", "w:themeTint"):
            qattr = qn(attr)
            if qattr in color_el.attrib:
                del color_el.attrib[qattr]


def set_cell_shading(cell, hex_color: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    for existing in tc_pr.findall(qn("w:shd")):
        tc_pr.remove(existing)
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
    tc_pr.append(shd)


def set_cell_margins(cell, top: int = 70, bottom: int = 70, left: int = 100, right: int = 100) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    for existing in tc_pr.findall(qn("w:tcMar")):
        tc_pr.remove(existing)
    tc_mar = parse_xml(
        f'<w:tcMar {nsdecls("w")}>'
        f'<w:top w:w="{top}" w:type="dxa"/>'
        f'<w:bottom w:w="{bottom}" w:type="dxa"/>'
        f'<w:left w:w="{left}" w:type="dxa"/>'
        f'<w:right w:w="{right}" w:type="dxa"/>'
        f'</w:tcMar>'
    )
    tc_pr.append(tc_mar)


def set_cell_width_dxa(cell, width_dxa: int) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    for existing in tc_pr.findall(qn("w:tcW")):
        tc_pr.remove(existing)
    tc_w = parse_xml(f'<w:tcW {nsdecls("w")} w:w="{width_dxa}" w:type="dxa"/>')
    tc_pr.append(tc_w)


def set_cell_borders(cell, **sides: tuple[str, str, str]) -> None:
    """Set explicit cell borders; sides values are (val, sz, color)."""
    tc_pr = cell._tc.get_or_add_tcPr()
    for existing in tc_pr.findall(qn("w:tcBorders")):
        tc_pr.remove(existing)
    parts = [f'<w:tcBorders {nsdecls("w")}>']
    for side in ("top", "left", "bottom", "right"):
        if side in sides:
            val, sz, color = sides[side]
            parts.append(f'<w:{side} w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>')
        else:
            parts.append(f'<w:{side} w:val="none" w:sz="0" w:space="0" w:color="auto"/>')
    parts.append("</w:tcBorders>")
    tc_pr.append(parse_xml("".join(parts)))


def set_paragraph_bottom_border(paragraph, hex_color: str = HEX_ACCENT, sz: str = "6", space: str = "4") -> None:
    p_pr = paragraph._p.get_or_add_pPr()
    for existing in p_pr.findall(qn("w:pBdr")):
        p_pr.remove(existing)
    p_bdr = parse_xml(
        f'<w:pBdr {nsdecls("w")}>'
        f'<w:bottom w:val="single" w:sz="{sz}" w:space="{space}" w:color="{hex_color}"/>'
        f'</w:pBdr>'
    )
    p_pr.append(p_bdr)


def set_paragraph_top_border(paragraph, hex_color: str = HEX_BORDER, sz: str = "4", space: str = "4") -> None:
    p_pr = paragraph._p.get_or_add_pPr()
    for existing in p_pr.findall(qn("w:pBdr")):
        p_pr.remove(existing)
    p_bdr = parse_xml(
        f'<w:pBdr {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="{sz}" w:space="{space}" w:color="{hex_color}"/>'
        f'</w:pBdr>'
    )
    p_pr.append(p_bdr)


def add_field_run(paragraph, field_instr: str, font_size: float = 8.5, color: RGBColor = RGB_MUTED) -> None:
    """Insert a Word XML field (e.g., PAGE, NUMPAGES) into a paragraph."""
    r_begin = paragraph.add_run()
    r_begin.font.name = FONT_BODY
    r_begin.font.size = Pt(font_size)
    r_begin.font.color.rgb = color
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    r_begin._r.append(fld_begin)

    r_instr = paragraph.add_run()
    r_instr.font.name = FONT_BODY
    r_instr.font.size = Pt(font_size)
    r_instr.font.color.rgb = color
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = f" {field_instr} "
    r_instr._r.append(instr)

    r_sep = paragraph.add_run()
    r_sep.font.name = FONT_BODY
    r_sep.font.size = Pt(font_size)
    r_sep.font.color.rgb = color
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    r_sep._r.append(fld_sep)

    r_val = paragraph.add_run("1")
    r_val.font.name = FONT_BODY
    r_val.font.size = Pt(font_size)
    r_val.font.color.rgb = color

    r_end = paragraph.add_run()
    r_end.font.name = FONT_BODY
    r_end.font.size = Pt(font_size)
    r_end.font.color.rgb = color
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    r_end._r.append(fld_end)


def configure_header_footer(section, usable_width_mm: float, first_page_blank: bool = False) -> None:
    """Configure clean non-blue running header & footer for a section."""
    section.different_first_page_header_footer = first_page_blank

    header = section.header
    header.is_linked_to_previous = False
    hp = header.paragraphs[0]
    hp.text = ""
    hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    hp.paragraph_format.space_before = Pt(0)
    hp.paragraph_format.space_after = Pt(4)
    set_paragraph_bottom_border(hp, HEX_BORDER, sz="4", space="3")
    hr = hp.add_run("StatIQ \u2014 PA1 Problem Definition and Related Work")
    hr.font.name = FONT_BODY
    hr.font.size = Pt(8.5)
    hr.font.color.rgb = RGB_MUTED

    footer = section.footer
    footer.is_linked_to_previous = False
    fp = footer.paragraphs[0]
    fp.text = ""
    fp.paragraph_format.space_before = Pt(4)
    fp.paragraph_format.space_after = Pt(0)
    fp.paragraph_format.tab_stops.clear_all()
    fp.paragraph_format.tab_stops.add_tab_stop(Mm(usable_width_mm), WD_TAB_ALIGNMENT.RIGHT)
    set_paragraph_top_border(fp, HEX_BORDER, sz="4", space="3")

    fr_left = fp.add_run("Astana IT University \u2022 Capstone Project CP 2026 (6B06102 Software Engineering)\tPage ")
    fr_left.font.name = FONT_BODY
    fr_left.font.size = Pt(8.5)
    fr_left.font.color.rgb = RGB_MUTED
    add_field_run(fp, "PAGE", 8.5, RGB_MUTED)
    fr_mid = fp.add_run(" of ")
    fr_mid.font.name = FONT_BODY
    fr_mid.font.size = Pt(8.5)
    fr_mid.font.color.rgb = RGB_MUTED
    add_field_run(fp, "NUMPAGES", 8.5, RGB_MUTED)


def configure_styles(doc: Document) -> None:
    """Configure base Word styles strictly using the Deep Forest / Terracotta palette."""
    # Enable automatic field update when opened in Word
    settings = doc.settings.element
    if settings.find(qn("w:updateFields")) is None:
        settings.append(parse_xml(f'<w:updateFields {nsdecls("w")} w:val="true"/>'))

    normal = doc.styles["Normal"]
    normal.font.name = FONT_BODY
    normal.font.size = Pt(10)
    normal.font.color.rgb = RGB_BODY
    normal.paragraph_format.line_spacing = 1.15
    normal.paragraph_format.space_before = Pt(0)
    normal.paragraph_format.space_after = Pt(4)
    strip_theme_colors(normal._element)

    h1 = doc.styles["Heading 1"]
    h1.font.name = FONT_BODY
    h1.font.size = Pt(15)
    h1.font.bold = True
    h1.font.color.rgb = RGB_PRIMARY
    h1.paragraph_format.space_before = Pt(14)
    h1.paragraph_format.space_after = Pt(6)
    h1.paragraph_format.keep_with_next = True
    strip_theme_colors(h1._element)

    h2 = doc.styles["Heading 2"]
    h2.font.name = FONT_BODY
    h2.font.size = Pt(12)
    h2.font.bold = True
    h2.font.color.rgb = RGB_PRIMARY
    h2.paragraph_format.space_before = Pt(10)
    h2.paragraph_format.space_after = Pt(4)
    h2.paragraph_format.keep_with_next = True
    strip_theme_colors(h2._element)

    h3 = doc.styles["Heading 3"]
    h3.font.name = FONT_BODY
    h3.font.size = Pt(10.5)
    h3.font.bold = True
    h3.font.color.rgb = RGB_ACCENT
    h3.paragraph_format.space_before = Pt(7)
    h3.paragraph_format.space_after = Pt(2)
    h3.paragraph_format.keep_with_next = True
    strip_theme_colors(h3._element)

    # Neutralize any default blue colors in remaining built-in styles
    for style in doc.styles:
        strip_theme_colors(style._element)
        for col in style._element.xpath(".//w:color"):
            val = (col.get(qn("w:val")) or "").upper()
            if val in {"0563C1", "2F5496", "4472C4", "1F4E79", "0000FF", "954F72"}:
                col.set(qn("w:val"), HEX_PRIMARY)

    # Pre-define TOC 1, TOC 2, and Hyperlink styles in our non-blue palette
    from docx.enum.style import WD_STYLE_TYPE

    for sname, s_type, sz, is_bold, col in (
        ("TOC 1", WD_STYLE_TYPE.PARAGRAPH, 10.0, True, RGB_PRIMARY),
        ("TOC 2", WD_STYLE_TYPE.PARAGRAPH, 9.5, False, RGB_BODY),
        ("Hyperlink", WD_STYLE_TYPE.CHARACTER, 9.5, False, RGB_BODY),
    ):
        st = doc.styles[sname] if sname in doc.styles else doc.styles.add_style(sname, s_type)
        st.font.name = FONT_BODY
        st.font.size = Pt(sz)
        st.font.bold = is_bold
        st.font.underline = False
        st.font.color.rgb = col
        strip_theme_colors(st._element)


# ---------------------------------------------------------------------------
# Rich Content Builders
# ---------------------------------------------------------------------------
def add_rich_runs(
    paragraph,
    segments: Sequence[str | tuple[str, str]],
    base_size: float = 10.0,
    base_color: RGBColor = RGB_BODY,
) -> None:
    """Add mixed-style runs to a paragraph.

    Each segment may be a plain str or a (text, style_tag) tuple where
    style_tag is a combination of: 'b' (bold), 'i' (italic), 'c' (code/mono),
    'primary', 'accent', 'muted', 'white'.
    """
    for seg in segments:
        if isinstance(seg, str):
            text, tag = seg, ""
        else:
            text, tag = seg
        run = paragraph.add_run(text)
        tags = set(tag.split("+")) if tag else set()
        run.font.name = FONT_MONO if "c" in tags else FONT_BODY
        run.font.size = Pt(base_size - 0.5 if "c" in tags else base_size)
        run.bold = "b" in tags
        run.italic = "i" in tags
        if "primary" in tags:
            run.font.color.rgb = RGB_PRIMARY
        elif "accent" in tags:
            run.font.color.rgb = RGB_ACCENT
        elif "muted" in tags:
            run.font.color.rgb = RGB_MUTED
        elif "white" in tags:
            run.font.color.rgb = RGB_WHITE
        else:
            run.font.color.rgb = base_color


def add_p(
    doc: Document,
    segments: str | Sequence[str | tuple[str, str]],
    space_after: float = 4.0,
    space_before: float = 0.0,
    align: WD_ALIGN_PARAGRAPH = WD_ALIGN_PARAGRAPH.LEFT,
    size: float = 10.0,
    color: RGBColor = RGB_BODY,
):
    p = doc.add_paragraph()
    p.alignment = align
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.15
    if isinstance(segments, str):
        add_rich_runs(p, [segments], base_size=size, base_color=color)
    else:
        add_rich_runs(p, segments, base_size=size, base_color=color)
    return p


def add_bullet(
    doc: Document,
    segments: Sequence[str | tuple[str, str]],
    level: int = 0,
    size: float = 9.8,
) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Mm(6 + level * 5)
    p.paragraph_format.first_line_indent = Mm(-4)
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(2.5)
    p.paragraph_format.line_spacing = 1.13
    bullet_char = "\u2022  " if level == 0 else "\u2013  "
    r_bul = p.add_run(bullet_char)
    r_bul.font.name = FONT_BODY
    r_bul.font.size = Pt(size)
    r_bul.bold = True
    r_bul.font.color.rgb = RGB_ACCENT if level == 0 else RGB_PRIMARY
    add_rich_runs(p, segments, base_size=size, base_color=RGB_BODY)


def add_numbered_item(
    doc: Document,
    num_label: str,
    segments: Sequence[str | tuple[str, str]],
    size: float = 9.8,
) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Mm(7)
    p.paragraph_format.first_line_indent = Mm(-7)
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.13
    r_num = p.add_run(f"{num_label} ")
    r_num.font.name = FONT_BODY
    r_num.font.size = Pt(size)
    r_num.bold = True
    r_num.font.color.rgb = RGB_PRIMARY
    add_rich_runs(p, segments, base_size=size, base_color=RGB_BODY)


def add_h1(doc: Document, text: str) -> None:
    p = doc.add_heading(text, level=1)
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.keep_with_next = True
    for r in p.runs:
        r.font.name = FONT_BODY
        r.font.size = Pt(15)
        r.bold = True
        r.font.color.rgb = RGB_PRIMARY
    set_paragraph_bottom_border(p, HEX_ACCENT, sz="8", space="4")


def add_h2(doc: Document, text: str) -> None:
    p = doc.add_heading(text, level=2)
    p.paragraph_format.space_before = Pt(9)
    p.paragraph_format.space_after = Pt(3.5)
    p.paragraph_format.keep_with_next = True
    for r in p.runs:
        r.font.name = FONT_BODY
        r.font.size = Pt(11.8)
        r.bold = True
        r.font.color.rgb = RGB_PRIMARY


def add_h3(doc: Document, text: str) -> None:
    p = doc.add_heading(text, level=3)
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.keep_with_next = True
    for r in p.runs:
        r.font.name = FONT_BODY
        r.font.size = Pt(10.2)
        r.bold = True
        r.font.color.rgb = RGB_ACCENT


def add_table_caption(doc: Document, label: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(2.5)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(label)
    r.font.name = FONT_BODY
    r.font.size = Pt(9.0)
    r.italic = True
    r.bold = True
    r.font.color.rgb = RGB_MUTED


def add_callout(
    doc: Document,
    title: str,
    body_paragraphs: Sequence[Sequence[str | tuple[str, str]]],
    usable_width_mm: float = PORTRAIT_USABLE_MM,
    border_hex: str = HEX_PRIMARY,
) -> None:
    """Create a sage-tinted callout box with a thick left accent border."""
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    width_dxa = mm_to_dxa(usable_width_mm)

    tbl_pr = tbl._tbl.tblPr
    tbl_pr.append(parse_xml(f'<w:tblLayout {nsdecls("w")} w:type="fixed"/>'))
    for existing in tbl_pr.findall(qn("w:tblW")):
        tbl_pr.remove(existing)
    tbl_pr.append(parse_xml(f'<w:tblW {nsdecls("w")} w:w="{width_dxa}" w:type="dxa"/>'))

    row = tbl.rows[0]
    tr_pr = row._tr.get_or_add_trPr()
    tr_pr.append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))

    cell = row.cells[0]
    set_cell_width_dxa(cell, width_dxa)
    set_cell_shading(cell, HEX_ZEBRA)
    set_cell_margins(cell, top=100, bottom=100, left=160, right=140)
    set_cell_borders(
        cell,
        left=("single", "24", border_hex),
        top=("single", "4", HEX_BORDER),
        right=("single", "4", HEX_BORDER),
        bottom=("single", "4", HEX_BORDER),
    )

    p0 = cell.paragraphs[0]
    p0.paragraph_format.space_before = Pt(0)
    p0.paragraph_format.space_after = Pt(3)
    p0.paragraph_format.line_spacing = 1.15
    rt = p0.add_run(title)
    rt.font.name = FONT_BODY
    rt.font.size = Pt(10.0)
    rt.bold = True
    rt.font.color.rgb = RGB_PRIMARY if border_hex == HEX_PRIMARY else RGB_ACCENT

    for idx, segs in enumerate(body_paragraphs):
        p = cell.add_paragraph()
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0 if idx == len(body_paragraphs) - 1 else 3)
        p.paragraph_format.line_spacing = 1.15
        add_rich_runs(p, segs, base_size=9.4, base_color=RGB_BODY)

    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_before = Pt(0)
    spacer.paragraph_format.space_after = Pt(4)


def add_styled_table(
    doc: Document,
    headers: Sequence[str],
    rows: Sequence[Sequence[str | Sequence[str | tuple[str, str]]]],
    col_widths_mm: Sequence[float],
    font_size: float = 8.6,
    header_size: float = 8.8,
    cell_pad: tuple[int, int, int, int] = (65, 65, 95, 95),
    center_cols: Iterable[int] = (),
) -> None:
    """Create a fixed-layout, repeating-header, cantSplit, zebra-striped table."""
    center_set = set(center_cols)
    total_dxa = sum(mm_to_dxa(w) for w in col_widths_mm)
    col_dxas = [mm_to_dxa(w) for w in col_widths_mm]

    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False

    tbl_pr = tbl._tbl.tblPr
    tbl_pr.append(parse_xml(f'<w:tblLayout {nsdecls("w")} w:type="fixed"/>'))
    for existing in tbl_pr.findall(qn("w:tblW")):
        tbl_pr.remove(existing)
    tbl_pr.append(parse_xml(f'<w:tblW {nsdecls("w")} w:w="{total_dxa}" w:type="dxa"/>'))

    # Set tblGrid explicitly
    tbl_grid = tbl._tbl.tblGrid
    if tbl_grid is not None:
        for child in list(tbl_grid):
            tbl_grid.remove(child)
        for w_dxa in col_dxas:
            grid_col = OxmlElement("w:gridCol")
            grid_col.set(qn("w:w"), str(w_dxa))
            tbl_grid.append(grid_col)

    top_p, bot_p, left_p, right_p = cell_pad

    # Header row
    hdr_row = tbl.rows[0]
    hdr_tr_pr = hdr_row._tr.get_or_add_trPr()
    hdr_tr_pr.append(parse_xml(f'<w:tblHeader {nsdecls("w")}/>'))
    hdr_tr_pr.append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))

    for c_idx, h_text in enumerate(headers):
        cell = hdr_row.cells[c_idx]
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_width_dxa(cell, col_dxas[c_idx])
        set_cell_shading(cell, HEX_PRIMARY)
        set_cell_margins(cell, top=top_p + 10, bottom=bot_p + 10, left=left_p, right=right_p)
        set_cell_borders(
            cell,
            top=("single", "4", HEX_PRIMARY),
            bottom=("single", "10", HEX_ACCENT),
            left=("single", "4", HEX_PRIMARY),
            right=("single", "4", HEX_PRIMARY),
        )
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER if c_idx in center_set else WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.1
        r = p.add_run(h_text)
        r.font.name = FONT_BODY
        r.font.size = Pt(header_size)
        r.bold = True
        r.font.color.rgb = RGB_WHITE

    # Body rows
    for r_idx, row_data in enumerate(rows):
        row = tbl.rows[r_idx + 1]
        tr_pr = row._tr.get_or_add_trPr()
        tr_pr.append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))
        is_total = r_idx == len(rows) - 1 and isinstance(row_data[0], str) and row_data[0].startswith("Total")
        bg_hex = HEX_ZEBRA if (r_idx % 2 == 1 or is_total) else HEX_WHITE

        for c_idx, val in enumerate(row_data):
            cell = row.cells[c_idx]
            cell.vertical_alignment = WD_ALIGN_VERTICAL.TOP
            set_cell_width_dxa(cell, col_dxas[c_idx])
            set_cell_shading(cell, bg_hex)
            set_cell_margins(cell, top=top_p, bottom=bot_p, left=left_p, right=right_p)
            set_cell_borders(
                cell,
                top=("single", "6" if is_total else "4", HEX_PRIMARY if is_total else HEX_BORDER),
                bottom=("single", "8" if is_total else "4", HEX_PRIMARY if is_total else HEX_BORDER),
                left=("single", "4", HEX_BORDER),
                right=("single", "4", HEX_BORDER),
            )
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if c_idx in center_set else WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.12
            if isinstance(val, str):
                tag = "b+primary" if (is_total or c_idx == 0) else ""
                add_rich_runs(p, [(val, tag)], base_size=font_size, base_color=RGB_BODY)
            else:
                add_rich_runs(p, val, base_size=font_size, base_color=RGB_BODY)

    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_before = Pt(0)
    spacer.paragraph_format.space_after = Pt(4)


def add_figure(
    doc: Document,
    image_rel_path: str,
    caption: str,
    max_width_in: float = 6.1,
    max_height_in: float = 5.4,
) -> None:
    """Embed a PNG preserving aspect ratio within max bounds and attach caption."""
    img_path = ROOT_DIR / image_rel_path
    with Image.open(img_path) as im:
        w_px, h_px = im.size
    aspect = h_px / float(w_px)
    width_in = max_width_in
    height_in = width_in * aspect
    if height_in > max_height_in:
        height_in = max_height_in
        width_in = height_in / aspect

    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(6)
    p_img.paragraph_format.space_after = Pt(2)
    p_img.paragraph_format.keep_with_next = True
    run = p_img.add_run()
    run.add_picture(str(img_path), width=Inches(width_in))

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_before = Pt(0)
    p_cap.paragraph_format.space_after = Pt(7)
    r_cap = p_cap.add_run(caption)
    r_cap.font.name = FONT_BODY
    r_cap.font.size = Pt(9.0)
    r_cap.italic = True
    r_cap.font.color.rgb = RGB_MUTED


def add_landscape_section(doc: Document):
    sec = doc.add_section(WD_SECTION.NEW_PAGE)
    sec.orientation = WD_ORIENT.LANDSCAPE
    sec.page_width = Mm(LANDSCAPE_WIDTH_MM)
    sec.page_height = Mm(LANDSCAPE_HEIGHT_MM)
    sec.top_margin = Mm(LANDSCAPE_MARGIN_MM)
    sec.bottom_margin = Mm(LANDSCAPE_MARGIN_MM)
    sec.left_margin = Mm(LANDSCAPE_MARGIN_MM)
    sec.right_margin = Mm(LANDSCAPE_MARGIN_MM)
    configure_header_footer(sec, LANDSCAPE_USABLE_MM, first_page_blank=False)
    return sec


def add_portrait_section(doc: Document):
    sec = doc.add_section(WD_SECTION.NEW_PAGE)
    sec.orientation = WD_ORIENT.PORTRAIT
    sec.page_width = Mm(PORTRAIT_WIDTH_MM)
    sec.page_height = Mm(PORTRAIT_HEIGHT_MM)
    sec.top_margin = Mm(PORTRAIT_MARGIN_MM)
    sec.bottom_margin = Mm(PORTRAIT_MARGIN_MM)
    sec.left_margin = Mm(PORTRAIT_MARGIN_MM)
    sec.right_margin = Mm(PORTRAIT_MARGIN_MM)
    configure_header_footer(sec, PORTRAIT_USABLE_MM, first_page_blank=False)
    return sec


# ---------------------------------------------------------------------------
# Document Sections
# ---------------------------------------------------------------------------
def build_title_page(doc: Document) -> None:
    # Top decorative rule band
    band = doc.add_table(rows=1, cols=1)
    band.alignment = WD_TABLE_ALIGNMENT.CENTER
    band.autofit = False
    w_dxa = mm_to_dxa(PORTRAIT_USABLE_MM)
    band._tbl.tblPr.append(parse_xml(f'<w:tblLayout {nsdecls("w")} w:type="fixed"/>'))
    band.rows[0]._tr.get_or_add_trPr().append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))
    cell = band.rows[0].cells[0]
    set_cell_width_dxa(cell, w_dxa)
    set_cell_shading(cell, HEX_PRIMARY)
    set_cell_margins(cell, top=55, bottom=55, left=120, right=120)
    set_cell_borders(cell, bottom=("single", "18", HEX_ACCENT))
    bp = cell.paragraphs[0]
    bp.paragraph_format.space_before = Pt(0)
    bp.paragraph_format.space_after = Pt(0)
    br = bp.add_run("ASTANA IT UNIVERSITY  \u2022  SCHOOL OF SOFTWARE ENGINEERING")
    br.font.name = FONT_BODY
    br.font.size = Pt(9.5)
    br.bold = True
    br.font.color.rgb = RGB_WHITE

    add_p(doc, "", space_after=18)

    add_p(
        doc,
        [("Capstone Project (CP 2026), 6B06102 Software Engineering", "b+muted")],
        space_after=4,
        size=11.5,
    )
    p_badge = add_p(
        doc,
        [("PRE-DEFENSE 1 DELIVERABLE  |  PA1: PROBLEM DEFINITION AND RELATED WORK", "b+accent")],
        space_after=18,
        size=10.5,
    )
    set_paragraph_bottom_border(p_badge, HEX_ACCENT, sz="8", space="6")

    add_p(
        doc,
        [(
            "StatIQ \u2014 Hybrid Knowledge Discovery and Role-Adaptive RAG Platform for "
            "Heterogeneous Enterprise Documentation and OpenAPI Contracts",
            "b+primary",
        )],
        space_before=12,
        space_after=10,
        size=21.0,
    )
    add_p(
        doc,
        [(
            "Technical Assessment Report covering Project Charter, Empirical Stakeholder Evidence, "
            "Critical Literature Synthesis, System & Technology Benchmarks, Scope & Verification "
            "Framing, and Traceable Engineering Governance.",
            "i+muted",
        )],
        space_after=24,
        size=10.5,
    )

    # Metadata Card
    meta_rows = [
        ("Course & Program", "Capstone Project (CP 2026), 6B06102 Software Engineering"),
        ("Assessment Milestone", "PA1. Problem Definition and Related Work"),
        ("Student / Author", "Aldiyar Khassenov (Individual Project)"),
        ("Academic Supervisor", "Islam Omirzak (Senior Lecturer / PhD Candidate, M.Sc.Ed in CS)"),
        ("Submission Date / Deadline", "20 December 2026"),
        ("Repository URL", "https://github.com/AldiyarMaget/StatiQ-Diploma"),
        ("Active Branch / Target Tag", "capstone/pa1  |  Target Git Tag: pa1 (pending final audit)"),
        ("Issue Tracker (YouTrack)", "https://aldiyar.youtrack.cloud/projects/STATIQ (STATIQ-1 .. STATIQ-11)"),
    ]
    tbl = doc.add_table(rows=len(meta_rows), cols=2)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    tbl._tbl.tblPr.append(parse_xml(f'<w:tblLayout {nsdecls("w")} w:type="fixed"/>'))
    w1, w2 = mm_to_dxa(52.0), mm_to_dxa(PORTRAIT_USABLE_MM - 52.0)
    for idx, (k, v) in enumerate(meta_rows):
        row = tbl.rows[idx]
        row._tr.get_or_add_trPr().append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))
        c0, c1 = row.cells[0], row.cells[1]
        set_cell_width_dxa(c0, w1)
        set_cell_width_dxa(c1, w2)
        bg = HEX_ZEBRA if idx % 2 == 0 else HEX_WHITE
        set_cell_shading(c0, bg)
        set_cell_shading(c1, bg)
        set_cell_margins(c0, top=75, bottom=75, left=120, right=80)
        set_cell_margins(c1, top=75, bottom=75, left=100, right=100)
        set_cell_borders(
            c0,
            left=("single", "20", HEX_PRIMARY),
            top=("single", "4", HEX_BORDER),
            bottom=("single", "4", HEX_BORDER),
            right=("single", "4", HEX_BORDER),
        )
        set_cell_borders(
            c1,
            top=("single", "4", HEX_BORDER),
            bottom=("single", "4", HEX_BORDER),
            right=("single", "4", HEX_BORDER),
        )
        p0 = c0.paragraphs[0]
        p0.paragraph_format.space_after = Pt(0)
        add_rich_runs(p0, [(k, "b+primary")], base_size=9.5)
        p1 = c1.paragraphs[0]
        p1.paragraph_format.space_after = Pt(0)
        tag = "c" if k in {"Repository URL", "Active Branch / Target Tag", "Issue Tracker (YouTrack)"} else ""
        add_rich_runs(p1, [(v, tag)], base_size=9.5)

    add_p(doc, "", space_after=24)
    add_p(
        doc,
        [("Astana, Kazakhstan  \u2022  December 2026", "b+muted")],
        align=WD_ALIGN_PARAGRAPH.CENTER,
        space_after=0,
        size=10.0,
    )
    doc.add_page_break()


def build_toc_page(doc: Document) -> None:
    p_title = doc.add_paragraph()
    p_title.paragraph_format.space_before = Pt(4)
    p_title.paragraph_format.space_after = Pt(6)
    p_title.paragraph_format.keep_with_next = True
    r = p_title.add_run("Table of Contents & Section Overview")
    r.font.name = FONT_BODY
    r.font.size = Pt(15)
    r.bold = True
    r.font.color.rgb = RGB_PRIMARY
    set_paragraph_bottom_border(p_title, HEX_ACCENT, sz="8", space="4")

    # Native Word TOC field (populated automatically on Word COM update)
    p_toc = doc.add_paragraph()
    p_toc.paragraph_format.space_before = Pt(2)
    p_toc.paragraph_format.space_after = Pt(8)
    r1 = p_toc.add_run()
    r1._r.append(parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="begin"/>'))
    r2 = p_toc.add_run()
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = ' TOC \\o "1-2" \\h \\z \\u '
    r2._r.append(instr)
    r3 = p_toc.add_run()
    r3._r.append(parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="separate"/>'))
    r4 = p_toc.add_run("Table of Contents is dynamically generated by Microsoft Word.")
    r4.font.name = FONT_BODY
    r4.font.size = Pt(9.5)
    r4.font.color.rgb = RGB_MUTED
    r5 = p_toc.add_run()
    r5._r.append(parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="end"/>'))

    add_table_caption(doc, "Table 0.1: PA1 Report Structure and Authoritative Repository Traceability")
    toc_map = [
        ("Section 1", "Project Proposal & Week 1 Charter", "docs/proposal.md, docs/project_management.md", "STATIQ-1"),
        ("Section 2", "Evidence of Relevance (Stakeholder Study)", "docs/interviews.md", "STATIQ-2"),
        ("Section 3", "Literature Review (15 IEEE Sources)", "docs/literature_review.md", "STATIQ-3"),
        ("Section 4", "Existing System Comparison", "docs/system_comparison.md", "STATIQ-4"),
        ("Section 5", "Technology Comparison & Trade-Offs", "docs/tech_comparison.md", "STATIQ-5"),
        ("Section 6", "Scope, MVP, Research Framing & Success Criteria", "docs/proposal.md, requirements.md, verification_plan.md, prototype_ux.md", "STATIQ-6, 8, 9"),
        ("Section 7", "Repository Evidence, Architecture & Task Board", "docs/project_management.md, supervisor_feedback.md, diagrams/*", "STATIQ-7, 10, 11"),
        ("Section 8", "AI Use Statement & Integrity Disclosure", "README.md, docs/ai-log.md", "PA1 Audit"),
        ("Section 9", "References (IEEE Style & System Docs)", "docs/literature_review.md, docs/system_comparison.md", "STATIQ-3, 4"),
    ]
    add_styled_table(
        doc,
        ["Report Section", "Content Scope", "Primary Repository Sources", "YouTrack ID"],
        toc_map,
        [24.0, 65.0, 56.0, 25.0],
        font_size=8.4,
        center_cols=[3],
    )
    doc.add_page_break()


def build_section_1(doc: Document) -> None:
    add_h1(doc, "1. Project Proposal & Week 1 Charter")

    add_h2(doc, "1.1 Problem Statement")
    add_p(
        doc,
        "In modern distributed enterprise architectures, critical operational knowledge is split across two disconnected environments:",
    )
    add_numbered_item(
        doc,
        "1.",
        [("Enterprise Metadata Catalogs: ", "b"), "Semi-structured narrative regulations, methodology guidelines, and business indicator dictionaries."],
    )
    add_numbered_item(
        doc,
        "2.",
        [("Core Data Platforms & Microservice Registries: ", "b"), "Highly structured, nested OpenAPI/Swagger REST contracts and API schemas."],
    )
    add_p(
        doc,
        "Standard corporate search mechanisms and generic Large Language Model (LLM) interfaces fail in this environment due to three structural limitations:",
    )
    add_bullet(
        doc,
        [("Information Fragmentation: ", "b+primary"), "Analysts and developers must manually cross-reference business documentation with technical API contracts located in isolated storage silos."],
    )
    add_bullet(
        doc,
        [("Domain Hallucinations & Parameter Drift: ", "b+primary"), "Generic LLMs lack deterministic domain ground-truth, frequently generating non-existent API parameters, incorrect HTTP endpoints, and hallucinated payload structures."],
    )
    add_bullet(
        doc,
        [("Persona Misalignment: ", "b+primary"), "Existing search tools lack role adaptability; business users are overwhelmed by low-level technical JSON payloads, while engineers struggle to extract exact schema contracts from generic descriptive prose."],
    )

    add_h2(doc, "1.2 Target Users & Stakeholders")
    add_h3(doc, "Direct System Consumers (Target Users)")
    add_bullet(
        doc,
        [("System & Integration Analysts: ", "b"), "Require deterministic, rapid access to OpenAPI endpoint definitions, JSON request/response schemas, and integration parameters without manual inspection of production codebases."],
    )
    add_bullet(
        doc,
        [("Methodology Specialists: ", "b"), "Require verified citations of regulatory documentation, business definitions, and operational workflow guidelines."],
    )
    add_bullet(
        doc,
        [("Core Operational Engineers & Support Staff: ", "b"), "Require clear procedural instructions and structured schema visualizers for rapid issue diagnosis."],
    )

    add_h3(doc, "Governance & Academic Stakeholders")
    add_bullet(
        doc,
        [("Data Governance & Regulation Owners: ", "b"), "Responsible for accuracy, compliance, and version provenance of enterprise methodologies and reporting rules; require 100% source attribution and zero ungrounded claims."],
    )
    add_bullet(
        doc,
        [("Enterprise / Solution Architects: ", "b"), "Oversee integration standards, infrastructure footprint, and data security boundaries across microservice registries and metadata catalogs."],
    )
    add_bullet(
        doc,
        [("Academic Supervisor (Islam Omirzak): ", "b"), "Provides methodological oversight, evaluates architectural trade-offs, and audits engineering rigor across project milestones."],
    )
    add_bullet(
        doc,
        [("Capstone Examination Committee (Astana IT University): ", "b"), "Evaluates deliverable completeness, empirical validity, reproducibility, and defense readiness across PA1, PA2, and Final Defense."],
    )

    add_h2(doc, "1.3 Aim & Six Measurable Objectives")
    add_callout(
        doc,
        "Project Aim",
        [[
            "To design, implement, and validate ",
            ("StatIQ", "b+primary"),
            ", a scalable, enterprise-grade Retrieval-Augmented Generation (RAG) knowledge discovery system featuring hybrid sparse-dense search, intent-based semantic routing, and a role-adaptive web interface for unified exploration of enterprise documentation and API services.",
        ]],
    )
    objectives = [
        [("Stakeholder Validation: ", "b+primary"), "Conduct structured interviews with 4 industry practitioners across analyst, regulatory, backend, and support personas to formalize domain search pain points and separate verified operational requirements from prior assumptions (100% traceability to SRS FR/NFR)."],
        [("Hierarchical Ingestion Pipeline: ", "b+primary"), "Implement an automated startup ingestion engine (", ("ApplicationRunner", "c"), " scanning ", ("./documents", "c"), ") capable of parsing OpenAPI 3.0 contracts (", ("SwaggerSplitter", "c"), ", 100% endpoint extraction, cyclic ", ("$ref", "c"), " termination up to depth 10) and Markdown guidelines (", ("DocumentIndexer", "c"), ", 0 chunks exceeding 450 WordPiece tokens)."],
        [("Hybrid Search Architecture: ", "b+primary"), "Develop a PostgreSQL 16 + ", ("pgvector", "c"), " hybrid retrieval service combining lexical full-text indexing (", ("tsvector", "c"), ") and HNSW dense vector proximity search fused via Reciprocal Rank Fusion (", ("k=60", "c"), "), achieving ", ("Recall@3 \u2265 90%", "b"), ", ", ("Recall@5 \u2265 95%", "b"), ", ", ("MRR \u2265 0.85", "b"), ", and ", ("pre-generation p95 latency \u2264 95 ms", "b"), " under 10 concurrent clients."],
        [("Semantic Query Routing: ", "b+primary"), "Design an in-process ", ("LocalIntentRouter", "c"), " using JVM cosine proximity and keyword guards to classify query intents at ", ("\u2265 90% routing accuracy", "b"), " (N = 200 balanced prompts) without external LLM calls, and enforce deterministic out-of-domain refusal (", ("[INSUFFICIENT_CONTEXT]", "c"), ") at ", ("\u2265 95%", "b"), " across 50 negative prompts."],
        [("Role-Adaptive Web Client: ", "b+primary"), "Construct a React + Vite + TypeScript Web GUI supporting dual-role views (", ("User", "c"), " vs. ", ("Analyst", "c"), ", 100% schema/prose role compliance), ", ("100% Source Citation Completeness", "b"), ", synchronous JSON response delivery, and client-side Mermaid SVG rendering with graceful fallback."],
        [("Empirical Benchmarking & Evaluation: ", "b+primary"), "Benchmark StatIQ against a canonical Naive Dense RAG baseline across a curated 250-query evaluation suite, achieving ", ("Parameter Accuracy \u2265 95%", "b"), " (parameter hallucination rate \u2264 5%) and verifying zero Virtual Thread carrier pinning under sustained load."],
    ]
    for i, obj in enumerate(objectives, 1):
        add_numbered_item(doc, f"{i}.", obj)

    add_h2(doc, "1.4 Expected Outcomes")
    add_bullet(doc, [("Server-Side Core: ", "b"), "High-throughput backend service (Java 21 / Spring Boot 3.2.5) orchestrating automated startup document parsing, in-process ONNX vectorization, hybrid RRF search, and synchronous JSON LLM orchestration (", ("POST /api/chat", "c"), ", ", ("GET /api/status", "c"), ", ", ("GET /api/health", "c"), ")."])
    add_bullet(doc, [("Unified Knowledge Store: ", "b"), "PostgreSQL 16 with ", ("pgvector", "c"), " ensuring ACID transactional consistency across document chunks, relational metadata, ", ("tsvector", "c"), " inverted indexes, and 384D HNSW embeddings."])
    add_bullet(doc, [("Web Client Application: ", "b"), "React / Vite + TypeScript web interface providing dual-role interaction modes (", ("User", "c"), " vs. ", ("Analyst", "c"), "), skeleton shimmer loading, source attribution chips, and client-side Mermaid SVG diagram rendering."])
    add_bullet(doc, [("Evaluation Report: ", "b"), "Documented benchmark results verifying retrieval accuracy, parameter fidelity, and latency improvements over the Naive Dense RAG baseline."])

    add_h2(doc, "1.5 Prior-Work Snapshot")
    add_bullet(doc, [("Completed Prior to / at Week 1 Entry: ", "b"), "Initial problem domain observation, architectural feasibility study (PostgreSQL + ", ("pgvector", "c"), " vs. standalone vector databases, Java 21 Project Loom isolation for in-process ONNX embeddings), literature scoping, and baseline SRS/C4 structural documentation."])
    add_bullet(doc, [("Executed Within the 10-Week Capstone (150 Hours): ", "b"), "Formal stakeholder validation and empirical gap closure, full PA1 specification alignment, production backend core (", ("SwaggerSplitter", "c"), ", ", ("DocumentIndexer", "c"), ", ", ("LocalIntentRouter", "c"), ", ", ("RetrievalService", "c"), ", ", ("PromptBuilder", "c"), ", ", ("LLMClientOrchestrator", "c"), ", ", ("MermaidPostProcessor", "c"), "), React + Vite dual-role frontend, Docker Compose deployment, and the 250-query empirical benchmark."])

    add_h2(doc, "1.6 10-Week Schedule & Effort Breakdown (150 Hours)")
    add_p(
        doc,
        "The project is executed individually across a 10-week capstone cycle at a sustained pace of 15 hours per week (150 hours total), structured across five functional engineering tracks:",
    )
    add_table_caption(doc, "Table 1.1: 10-Week Engineering Schedule and Effort Breakdown (Total: 150 Hours)")
    sched_rows = [
        ["Week 1", "Discovery & Docs", "Stakeholder interviews (4 practitioners), problem statement, proposal charter, YouTrack board setup (STATIQ-1, STATIQ-2)", "15"],
        ["Week 2", "Discovery & Docs", "IEEE literature review (15 sources), existing system benchmark, tech trade-off analysis, formal SRS & C4 diagrams (STATIQ-3..STATIQ-7)", "15"],
        ["Week 3", "Discovery & Docs", "UX wireframes & API contracts, verification plan, risk register, supervisor review, PA1 compliance alignment (STATIQ-8..STATIQ-11)", "15"],
        ["Week 4", "Ingestion & DB", "Java 21 / Spring Boot 3.2.5 core scaffold, Docker Compose (PostgreSQL 16 + pgvector), Flyway migrations, HNSW + GIN indexes (STATIQ-12)", "15"],
        ["Week 5", "Ingestion & DB", "Two-pass streaming SwaggerSplitter (cycle guard depth \u2264 10), DocumentIndexer (ApplicationRunner on ./documents), FixedThreadPool ONNX isolation (STATIQ-13)", "15"],
        ["Week 6", "Hybrid Search & Router", "LocalIntentRouter (domain anchor cosine similarity + collision-safe keyword guards) and RetrievalService parallel tsvector + HNSW RRF (k=60) (STATIQ-14)", "15"],
        ["Week 7", "Hybrid Search & Router", "PromptBuilder (User/Analyst modes, [INSUFFICIENT_CONTEXT]), LLMClientOrchestrator (Gemini + fallback), MermaidPostProcessor, POST /api/chat (STATIQ-14)", "15"],
        ["Week 8", "Dual-Role Frontend", "React + Vite + TypeScript client (User/Analyst toggle, skeleton loader, source badges, Mermaid SVG rendering + fallback), UI & integration tests (STATIQ-15)", "15"],
        ["Week 9", "Evaluation & Defense", "250-query IR & generation benchmark vs. Naive Dense RAG baseline, 50-prompt OOD refusal test, Gatling/JFR latency & pinning profiling (STATIQ-16..STATIQ-18)", "15"],
        ["Week 10", "Evaluation & Defense", "Clean-environment Docker Compose reproducibility audit, supervisor review log, final thesis & defense deck assembly (STATIQ-19, STATIQ-20)", "15"],
        ["Total", "All Tracks", "Complete MVP + Empirical Validation + Defense Package", "150"],
    ]
    add_styled_table(
        doc,
        ["Week", "Track Focus", "Planned Engineering Deliverables & Milestones", "Hours"],
        sched_rows,
        [20.0, 38.0, 96.0, 16.0],
        font_size=8.4,
        center_cols=[0, 3],
    )

    add_h2(doc, "1.7 Individual Responsibilities & Governance (RACI)")
    add_p(
        doc,
        [
            "As an ", ("individual diploma project", "b"), ", ", ("Aldiyar Khassenov", "b"),
            " acts as Lead Software Engineer and Student Researcher with full accountability (A/R) across problem formulation, literature synthesis, SRS modeling, C4 architecture, Java 21 backend pipeline, React frontend, 250-query benchmarking, and YouTrack/Git traceability. ",
            ("Islam Omirzak", "b"), " (Academic Supervisor) holds consultative and supervisory approval authority (A/C) for milestone reviews and revision audits, while the ",
            ("Astana IT University Examination Committee", "b"), " holds final evaluation authority (A) at PA1, PA2, and Final Defense.",
        ],
    )


def build_section_2(doc: Document) -> None:
    add_h1(doc, "2. Evidence of Relevance")

    add_h2(doc, "2.1 Stakeholder Study Metadata & Methodology")
    add_p(
        doc,
        "To validate the problem statement with real practitioners and separate verified operational constraints from initial engineering assumptions, a structured qualitative stakeholder study was conducted across four target personas in Astana and Almaty.",
    )
    add_table_caption(doc, "Table 2.1: Stakeholder Interview Protocol Metadata")
    meta_rows = [
        ["Study Period & Duration", "September\u2013October 2026; structured online questionnaire followed by 15\u201320 minute clarifying interviews per respondent."],
        ["Participant Sample", "4 anonymized practicing IT specialists from FinTech and Enterprise IT organizations (Astana / Almaty)."],
        ["Working Language", "Conducted in Russian (operational language of surveyed teams); translated, consolidated, and standardized in English."],
        ["Confidentiality Boundary", "All personal identifiers, proprietary employer names, and internal credentials omitted per repository security standards."],
        ["Standard Inquiry Topics", "(1) Search workflows & tooling limits; (2) Docs vs. schema drift; (3) LLM hallucinations; (4) Persona output needs; (5) Trust factors."],
    ]
    add_styled_table(doc, ["Protocol Attribute", "Verified Study Detail"], meta_rows, [45.0, 125.0], font_size=8.6)

    add_h2(doc, "2.2 Key Findings by Respondent")
    respondents = [
        [("Participant 1 \u2014 Middle Systems Analyst (Enterprise Integrations & REST Services): ", "b+primary"),
         "Works across 30+ Swagger UI specs and GitLab repos. Swagger UI search is restricted to top-level paths and tags, forcing manual expansion of dozens of nested schemas. Generic LLMs invent plausible query parameters or mismatch types (e.g., string date vs. epoch timestamp). Requires exact HTTP verbs, endpoints, mandatory headers, and complete request/response JSON schemas."],
        [("Participant 2 \u2014 Business & Regulatory Analyst (Data Governance & Methodology): ", "b+primary"),
         "Navigates 40\u2013120 page regulatory manuals where keyword Ctrl+F fails across regional synonyms. Refuses any AI answer lacking explicit, verifiable citations (document title, section, article) required for compliance. Requires natural-language procedural guidance; raw JSON payloads and HTTP headers are counterproductive."],
        [("Participant 3 \u2014 Senior Backend / Integration Engineer (Java/Spring Microservices): ", "b+primary"),
         "Reports synchronization drift between narrative documentation and deployed OpenAPI contracts. Observed that pure vector similarity exhibits semantic drift on exact alphanumeric tokens (HTTP status codes, enum constants, field keys), missing exact code definitions. Demands hybrid lookup combining exact token matching with conceptual search."],
        [("Participant 4 \u2014 Technical Support Engineer (L2/L3 Enterprise Applications): ", "b+primary"),
         "Handles high-stress production incident triage involving multi-step process lifecycles and state transitions. Linear prose explanations slow down recovery under time pressure; visual sequence flows and state diagrams embedded inside answers significantly accelerate diagnosis."],
    ]
    for r in respondents:
        add_bullet(doc, r)

    add_h2(doc, "2.3 Verified Findings vs. Prior Assumptions")
    add_table_caption(doc, "Table 2.2: Empirical Synthesis \u2014 Verified Stakeholder Findings vs. Prior Engineering Assumptions")
    ver_rows = [
        ["1", "Technical analysts primarily search for nested JSON schemas and parameter types rather than high-level narrative prose.",
         [("Confirmed", "b+primary")],
         "Majority of API inquiry time is spent locating exact payload structures, field types, and required headers.",
         "Prioritize structural AST-based schema extraction over generic narrative text chunking."],
        ["2", "A single uniform response format is sufficient for all system users across an organization.",
         [("Refuted", "b+accent")],
         "Regulatory analysts are overwhelmed by raw JSON schemas; engineers find prose unhelpful for contract validation.",
         "Implement dual-persona presentation modes (User vs. Analyst) to tailor outputs to role context."],
        ["3", "Standard fixed-size character chunking (500\u20131000 tokens) is adequate for indexing OpenAPI specifications.",
         [("Refuted", "b+accent")],
         "Arbitrary token splitting cuts across JSON object hierarchies, severing parameters from parent endpoints and breaking $ref links.",
         "Implement a dedicated structural parser indexing complete endpoints and resolved schemas as atomic units."],
        ["4", "Lexical full-text search remains strictly necessary alongside dense semantic embeddings.",
         [("Confirmed", "b+primary")],
         "Dense vector models fail on exact alphanumeric codes, enum values, and parameter identifiers due to semantic dilution.",
         "Adopt hybrid retrieval fusing lexical inverted indexing with dense vector similarity via RRF."],
        ["5", "Plain text explanations are sufficient for describing operational business workflows and status lifecycles.",
         [("Refined", "b+accent")],
         "Basic questions need textual summaries, but state transitions and error recovery paths are resolved faster via visual diagrams.",
         "Incorporate an automated process diagram rendering engine (Mermaid) for structured workflow queries."],
    ]
    add_styled_table(
        doc,
        ["#", "Initial Engineering Assumption", "Status", "Verified Stakeholder Finding", "Resulting System Requirement"],
        ver_rows,
        [8.0, 42.0, 20.0, 52.0, 48.0],
        font_size=8.3,
        center_cols=[0, 2],
    )

    add_h2(doc, "2.4 Traceability to Functional Requirements (FR-*)")
    fr_map = [
        ["FR-01", "Two-Pass OpenAPI AST Parsing & Graph Cycle Detection", "Participants 1, 3; Assumptions #1, #3", "Preserves endpoint boundaries, verbs, and nested $ref schemas up to depth 10 without arbitrary slicing."],
        ["FR-03", "Pre-Retrieval Intent Routing with Ambiguity Disambiguation", "Participants 1, 2, 3; Assumption #4", "Classifies query intent prior to DB lookup to isolate regulatory vs. API silos and curb cross-domain noise."],
        ["FR-04", "Hybrid Sparse-Dense Retrieval Execution", "Participant 3; Assumption #4", "Combines PostgreSQL tsvector lexical matching and pgvector HNSW search via RRF (k=60)."],
        ["FR-05", "Grounded Response Generation & Deterministic Refusal", "Participant 2; Governance Stakeholders", "Enforces verifiable source citations (📎 Source: [file]) and deterministic [INSUFFICIENT_CONTEXT] refusal."],
        ["FR-06", "Dual-Role Adaptive Output Formatting", "Participants 1, 2; Assumption #2", "Separates prose/workflow User mode (0 raw JSON blocks) from schema-complete Analyst mode."],
        ["FR-07", "Interactive Workflow & State Diagram Rendering", "Participant 4; Assumption #5", "Detects procedural lifecycles and renders validated Mermaid SVG diagrams on the client."],
    ]
    add_table_caption(doc, "Table 2.3: Traceability from Stakeholder Findings to Core Functional Requirements")
    add_styled_table(
        doc,
        ["Req. ID", "Requirement Title", "Empirical Source", "Design Realization"],
        fr_map,
        [16.0, 48.0, 42.0, 64.0],
        font_size=8.3,
        center_cols=[0],
    )

    add_h2(doc, "2.5 Remaining Open Assumptions")
    add_p(doc, "Three empirical hypotheses remain unverified at PA1 and are scheduled for quantitative validation during MVP evaluation (Weeks 8\u20139):")
    add_numbered_item(doc, "1.", [("Cross-Domain Lookup Time Savings (Working Assumption): ", "b"), "Qualitative evidence confirms manual cross-referencing across Swagger UI and Confluence/manuals is slow and error-prone (working assumption: tens of minutes per complex cross-domain lookup). Actual end-to-end time reduction will be measured in Week 8\u20139 scenario testing."])
    add_numbered_item(doc, "2.", [("Dual-Role Cognitive Load Reduction: ", "b"), "Separating ", ("User", "c"), " and ", ("Analyst", "c"), " prompts is hypothesized to eliminate technical schema clutter for non-technical staff without omitting procedural detail; validated via cross-mode JSON AST audits (FR-06)."])
    add_numbered_item(doc, "3.", [("Generalization of Swagger Penalty Weights: ", "b"), "The RRF Swagger penalization heuristic is expected to suppress API schema noise on regulatory queries without starving legitimate cross-domain queries; penalty thresholds will be calibrated on the 250-query suite in Week 9."])


def build_section_3(doc: Document) -> None:
    add_h1(doc, "3. Literature Review")

    add_h2(doc, "3.1 Introduction & Theoretical Foundations")
    add_p(
        doc,
        "Retrieval-Augmented Generation (RAG) [1], [13] is the established architectural paradigm for grounding LLMs on private, domain-specific enterprise repositories. Deploying RAG in enterprise software environments introduces two primary engineering challenges: (1) multi-modal data heterogeneity between narrative Markdown regulations and deeply nested OpenAPI 3.0 contracts [10], and (2) retrieval precision trade-offs where dense vector search [4], [5] degrades on exact alphanumeric identifiers while sparse lexical search lacks semantic abstraction.",
    )
    add_p(
        doc,
        "This review evaluates 15 authoritative sources: 11 peer-reviewed scientific publications ([1]\u2013[3], [5]\u2013[8], [11], [12], [14], [15]), 3 technical arXiv preprints/surveys ([4], [9], [13]), and 1 industry standard (OpenAPI Initiative [10]). Eleven works reflect advances from the past five years, complemented by three foundational works ([1]\u2013[3]) and the OpenAPI 3.0.3 standard [10].",
    )

    # Switch to landscape for the 8-column Literature Matrix
    add_landscape_section(doc)
    add_h2(doc, "3.2 Structured Analysis of Literature and Prior Art (15 Sources)")
    add_table_caption(doc, "Table 3.1: Comparative Analysis Matrix of Reviewed Literature ([1]\u2013[15])")

    lit_rows = [
        ["[1]", "Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks", "P. Lewis et al.", "2020", "NeurIPS 2020",
         "Combines parametric seq2seq memory (BART) with a non-parametric dense index (DPR) for open-domain QA.",
         "Foundational RAG paradigm; defines the canonical Naive Dense RAG baseline for benchmarking.",
         "Restricted to flat contiguous text and dense proximity; fails on exact lexical tokens and shatters nested OpenAPI JSON trees."],
        ["[2]", "Efficient and robust approximate nearest neighbor search using HNSW graphs", "Yu. A. Malkov, D. A. Yashunin", "2020", "IEEE TPAMI (Vol. 42, No. 4)",
         "Introduces HNSW graph ANN search with O(log N) scaling and neighborhood heuristics.",
         "Justifies pgvector HNSW indexing for 384D embeddings (Objective 3) with low query latency.",
         "Pure vector metric space lacks lexical awareness; high RAM usage requires pairing with full-text search and routing."],
        ["[3]", "Reciprocal Rank Fusion outperforms Condorcet and individual rank learning methods", "G. V. Cormack, C. L. A. Clarke, S. Buettcher", "2009", "ACM SIGIR 2009",
         "Formulates parameter-free RRF(d) = \u2211 1 / (k + r(d)), outperforming Condorcet and learning-to-rank baselines.",
         "Mathematical foundation for fusing PostgreSQL tsvector and pgvector HNSW ranks without score normalization.",
         "Unweighted RRF treats candidate corpora uniformly, risking schema noise in regulatory queries without domain penalties."],
        ["[4]", "Text Embeddings by Weakly-Supervised Contrastive Pre-training", "L. Wang et al.", "2022", "arXiv:2212.03533 (Microsoft)",
         "Introduces E5 embedding models trained contrastively on CCPairs, outperforming BM25 across BEIR/MTEB.",
         "Justifies quantized E5-Small-v2 (384D) via in-process ONNX execution with explicit query/passage prefixes.",
         "Research preprint; encodes flat text passages, losing nested schema semantics unless pre-processed by an AST parser."],
        ["[5]", "Unsupervised Dense Information Retrieval with Contrastive Learning", "G. Izacard et al.", "2022", "TMLR 2022",
         "Demonstrates unsupervised contrastive dense retrieval (Contriever) with strong zero-shot transfer.",
         "Evidences that pure dense retrieval underperforms lexical matching in specialized closed domains.",
         "Analyzes heavy 768D BERT-base models requiring GPUs; reinforces lightweight quantized JVM inference."],
        ["[6]", "ToolLLM: Facilitating Large Language Models to Master 16000+ Real-world APIs", "Y. Qin et al.", "2024", "ICLR 2024",
         "Presents ToolBench (16,000+ REST APIs) and a Neural API Retriever for multi-step API tool execution.",
         "Validates necessity of dedicated API retrieval stages to prevent parameter drift prior to prompt assembly.",
         "Focuses on autonomous write/mutation execution via fine-tuning; StatIQ strictly restricts write-back mutations."],
        ["[7]", "Gorilla: Large Language Model Connected with Massive APIs", "S. G. Patil et al.", "2024", "NeurIPS 2024 (Vol. 37)",
         "Introduces Retriever Aware Training (RAT) and APIBench to mitigate hallucinations across shifting API docs.",
         "Substantiates parameter drift problem statement: generic LLMs fail without exact updated API grounding.",
         "Relies on expensive model fine-tuning (RAT); StatIQ substitutes retraining with runtime AST parsing and hybrid search."],
        ["[8]", "Self-RAG: Learning to Retrieve, Generate, and Critique through Self-Reflection", "A. Asai et al.", "2024", "ICLR 2024",
         "Trains LMs to retrieve on demand and critique passages via reflection tokens for factual grounding.",
         "Demonstrates hazards of indiscriminate Top-K retrieval and necessity of verifiable source attribution.",
         "Requires open-weights decoder tokens; for hosted LLMs, noise filtering must be externalized to pre-retrieval routing."],
        ["[9]", "Corrective Retrieval Augmented Generation (CRAG)", "S.-Q. Yan et al.", "2024", "arXiv:2401.15884",
         "Uses a Retrieval Evaluator to trigger chunk decompose-then-recompose or web fallback on low confidence.",
         "Decompose-then-recompose reinforces AST contract chunking and pre-generation context verification.",
         "Relies on public web search fallback, which violates enterprise confidentiality; StatIQ uses deterministic local refusal."],
        ["[10]", "OpenAPI Specification Version 3.0.3", "OpenAPI Initiative", "2020", "Linux Foundation Standard",
         "Formal language-agnostic standard describing REST paths, operations, parameters, schemas, and security.",
         "Authoritative grammar for SwaggerSplitter endpoint isolation and recursive $ref model resolution.",
         "Designed for codegen/validation, not vectorization; raw ingestion severs parameters from parent endpoints."],
        ["[11]", "RAPTOR: Recursive Abstractive Processing for Tree-Organized Retrieval", "P. Sarthi et al.", "2024", "ICLR 2024",
         "Clusters and abstractively summarizes chunks bottom-up into a tree for multi-level retrieval.",
         "Supports multi-tiered knowledge representation: high-level summaries vs. granular contracts.",
         "LLM abstractive summarization drops exact parameter types/status codes and incurs high indexing latency."],
        ["[12]", "RAGAs: Automated Evaluation of Retrieval Augmented Generation", "S. Es et al.", "2024", "EACL 2024 (ACL)",
         "Reference-free evaluation separating retriever metrics (Context Precision/Recall) from Faithfulness.",
         "Methodological basis for Verification Plan (Objective 6) alongside deterministic IR benchmarks.",
         "LLM-as-a-judge adds cost and latency; StatIQ pairs it with deterministic MRR, Recall@K, and p95 latency."],
        ["[13]", "Retrieval-Augmented Generation for Large Language Models: A Survey", "Y. Gao et al.", "2023", "arXiv:2312.10997",
         "Taxonomizes RAG into Naive, Advanced, and Modular paradigms, formalizing routing and evaluation.",
         "Positions StatIQ academically as a Modular RAG system with discrete parsing, routing, and retrieval stages.",
         "High-level survey lacking reference implementations for cyclic OpenAPI ASTs or dual-role prompt adaptation."],
        ["[14]", "VBASE: Unifying Online Vector Similarity Search and Relational Queries", "Q. Zhang et al.", "2023", "USENIX OSDI 2023",
         "Unifies online ANN search with SQL relational queries via relaxed monotonicity, eliminating dual-DB sync.",
         "System-level justification for choosing unified PostgreSQL 16 + pgvector over dual-database stacks.",
         "Evaluates Microsoft proprietary engine; used as theoretical proof for unified relational-vector ACID transactions."],
        ["[15]", "FrugalGPT: How to Use Large Language Models While Reducing Cost", "L. Chen, M. Zaharia, J. Y. Zou", "2024", "TMLR (Dec. 2024)",
         "Analyzes inference cost variance and introduces prompt adaptation and LLM cascades reducing cost up to 98%.",
         "Theoretical basis for multi-provider LLM fallback orchestration and compact context routing.",
         "Uses probabilistic scoring cascades; enterprise SLA requires deterministic HTTP 429/503 failover."],
    ]
    add_styled_table(
        doc,
        ["#", "Title", "Authors", "Year", "Venue / Publisher", "Abstract & Core Contribution", "Relevance to StatIQ Design", "Risks & Addressed Limitations"],
        lit_rows,
        [10.0, 38.0, 26.0, 12.0, 25.0, 48.0, 50.0, 52.0],
        font_size=7.6,
        header_size=8.0,
        cell_pad=(45, 45, 65, 65),
        center_cols=[0, 3],
    )

    # Return to Portrait for synthesis
    add_portrait_section(doc)
    add_h2(doc, "3.3 Critical Synthesis & Research Gaps")
    add_p(doc, "Synthesizing the 15 sources identifies four technical gaps that undermine conventional RAG deployments on mixed regulatory and API corpora:")

    add_h3(doc, "3.3.1 Structural Chunking Dilemma in Machine-Readable Contracts")
    add_p(
        doc,
        "Conventional RAG pipelines [1], [13] apply sliding-window token chunking, which breaks OpenAPI 3.0 trees [10], severing HTTP methods from path parameters and detaching $ref definitions. While ToolLLM [6] and Gorilla [7] confirm the necessity of API-level retrieval, they rely on neural fine-tuning, and RAPTOR [11] blurs exact field names through abstractive summarization. StatIQ resolves this via an AST-aware parser (SwaggerSplitter) that preserves complete HTTP operations as atomic chunks.",
    )

    add_h3(doc, "3.3.2 Lexical Degradation of Pure Dense Retrieval on Exact Identifiers")
    add_p(
        doc,
        "Dense encoders such as E5 [4] and Contriever [5] excel at semantic paraphrasing but suffer precision loss on exact alphanumeric tokens (HTTP status codes, enum literals, parameter keys). StatIQ addresses this by running PostgreSQL tsvector full-text search in parallel with pgvector HNSW [2] and fusing ranked lists via Reciprocal Rank Fusion [3].",
    )

    add_h3(doc, "3.3.3 Contextual Noise and Prompt Contamination")
    add_p(
        doc,
        "Survey evidence [13] confirms that irrelevant Top-K chunks trigger hallucinations. Reflection loops in Self-RAG [8] and web fallbacks in CRAG [9] add latency or violate enterprise data boundaries. StatIQ externalizes noise suppression into an in-process semantic router (LocalIntentRouter) that isolates document partitions before querying.",
    )

    add_h3(doc, "3.3.4 Unified Storage vs. Dual-Database Synchronization Overhead")
    add_p(
        doc,
        "Operating separate relational and vector stores introduces dual-write drift and operational complexity. Guided by VBASE [14], StatIQ consolidates relational metadata, inverted text indexes, and HNSW vector graphs inside a single ACID-compliant PostgreSQL 16 + pgvector instance.",
    )

    add_h2(doc, "3.4 Implications for StatIQ Architecture")
    add_p(
        doc,
        "Consequently, StatIQ is positioned within the Modular RAG paradigm [13], combining PostgreSQL 16 + pgvector unified persistence [2], [14], pre-retrieval semantic routing [4], [8], multi-provider LLM resilience [15], and a hybrid IR + RAGAs evaluation protocol [1], [12].",
    )


def build_section_4(doc: Document) -> None:
    add_h1(doc, "4. Existing System Comparison")

    add_h2(doc, "4.1 Evaluation Methodology & System Selection Rationale")
    add_p(
        doc,
        "To justify StatIQ's architectural niche, five systems representing distinct industry and academic paradigms were benchmarked across seven functional and operational criteria (C1\u2013C7). All competitor documentation and repositories were verified as of December 2026:",
    )
    add_bullet(doc, [("Generic Naive RAG Baseline [1]: ", "b"), "Canonical lower-bound baseline using 512-token sliding-window chunking (10% overlap) and pure dense k-NN cosine lookup."])
    add_bullet(doc, [("Dify.ai (v1.x, verified December 2026): ", "b"), "Leading open-source enterprise LLMOps and workflow orchestration platform (github.com/langgenius/dify; docs.dify.ai)."])
    add_bullet(doc, [("RAGFlow (InfiniFlow, verified December 2026): ", "b"), "Open-source RAG engine built around DeepDoc visual layout understanding for PDFs and tables (github.com/infiniflow/ragflow)."])
    add_bullet(doc, [("Swagger UI / Redoc (SmartBear / Redocly, verified December 2026): ", "b"), "Industry-standard client-side OpenAPI visualizers (swagger.io/tools/swagger-ui; redocly.com/redoc)."])
    add_bullet(doc, [("StatIQ (Proposed Modular Architecture): ", "b"), "Domain-specific Modular RAG integrating AST-level OpenAPI decomposition, in-database RRF fusion, and semantic intent routing."])

    # Landscape matrix
    add_landscape_section(doc)
    add_h2(doc, "4.2 Structured Comparison Matrix (4 Existing Systems + StatIQ)")
    add_table_caption(doc, "Table 4.1: Comparative Benchmark Matrix Across Seven Architectural Criteria (Verified December 2026)")

    def st(label: str, desc: str):
        tag = "b+primary" if label == "Supported" else ("b+accent" if label == "Partial" else "b+muted")
        return [(f"[{label}] ", tag), (desc, "")]

    sys_rows = [
        ["C1", "OpenAPI AST & Schema Hierarchy Preservation",
         st("Not Supported", "Naive token slicing severs $ref models from parent endpoints."),
         st("Partial", "Recursive text splitters fragment nested JSON/YAML structures."),
         st("Not Supported", "Lacks OpenAPI AST grammar; treats contracts as raw text/code."),
         st("Partial", "Renders schema tree visually; lacks semantic vectorization."),
         st("Supported", "Dedicated AST parser (SwaggerSplitter) chunking by HTTP operation + resolved models.")],
        ["C2", "Heterogeneous Corporate Text Ingestion",
         st("Partial", "Uniformly chunks narrative and technical text without structure."),
         st("Supported", "Mature ingestion for DOCX, Markdown, and PDF formats."),
         st("Supported", "Superior visual layout and table extraction (DeepDoc OCR)."),
         st("Not Supported", "Restricted exclusively to OpenAPI / Swagger specifications."),
         st("Partial", "Focused on Markdown and OpenAPI JSON/YAML; OCR/PDF layout is Out-of-Scope.")],
        ["C3", "Hybrid Sparse-Dense Retrieval Execution",
         st("Not Supported", "Pure dense vector proximity search (k-NN)."),
         st("Supported", "Native hybrid search (vector + full-text) across adapters."),
         st("Supported", "Robust hybrid retrieval with multi-recall fusion and reranking."),
         st("Not Supported", "Client-side substring/regex path filtering only."),
         st("Supported", "In-engine Reciprocal Rank Fusion (k=60) combining tsvector and pgvector HNSW.")],
        ["C4", "Pre-Retrieval Intent Classification & Routing",
         st("Not Supported", "Global vector lookup across entire embedding space."),
         st("Supported", "Configurable via visual Question Classifier workflow nodes."),
         st("Partial", "Dynamic routing requires custom pipeline orchestration."),
         st("Not Supported", "Static tree filtering by OpenAPI tags and paths."),
         st("Supported", "Lightweight in-process semantic routing with collision-safe keyword guards.")],
        ["C5", "Source Attribution & Grounding Granularity",
         st("Partial", "Coarse passage attribution; boundary truncation risks."),
         st("Supported", "Traceable segment citations linked to uploaded datasets."),
         st("Supported", "Precise bounding-box and passage citation grounding."),
         st("Partial", "Direct link to route; cannot synthesize natural-language answers."),
         st("Supported", "Deterministic file, section, and endpoint citation markers (Source: [file]).")],
        ["C6", "Cross-Domain Discovery (Narrative-to-API)",
         st("Not Supported", "Semantic drift on exact codes; severe context contamination."),
         st("Partial", "Requires manual workflow wiring across separate datasets."),
         st("Partial", "Weak cross-referencing between business rules and REST schemas."),
         st("Not Supported", "Zero cross-referencing; strictly an isolated API browser."),
         st("Supported", "Unified indexing linking business rules to technical API payloads.")],
        ["C7", "Deployment & Infrastructure Footprint",
         st("Partial", "Variable; typically requires Python runtime + external vector DB."),
         st("Not Supported", "Heavy multi-container stack (Postgres, Redis, Celery, Vector DB)."),
         st("Not Supported", "Resource-intensive stack (Elasticsearch, Infinity, CV models)."),
         st("Supported", "Zero server footprint (static client-side JavaScript execution)."),
         st("Supported", "Unified lightweight deployment: JVM backend + co-located PostgreSQL 16 + pgvector.")],
    ]
    add_styled_table(
        doc,
        ["ID", "Evaluation Criterion", "Naive Dense RAG [1]", "Dify.ai (v1.x, Dec 2026)", "RAGFlow (DeepDoc, Dec 2026)", "Swagger UI / Redoc (Dec 2026)", "StatIQ (Proposed)"],
        sys_rows,
        [11.0, 38.0, 40.0, 42.0, 42.0, 40.0, 48.0],
        font_size=7.9,
        header_size=8.2,
        cell_pad=(55, 55, 70, 70),
        center_cols=[0],
    )

    add_portrait_section(doc)
    add_h2(doc, "4.3 Critical Analysis & Architectural Niche of StatIQ")
    add_p(
        doc,
        "The comparison reveals a clear polarization in existing tooling: general-purpose RAG suites (Dify.ai, RAGFlow, Naive RAG) handle unstructured prose and visual documents well but lack OpenAPI AST awareness, fragmenting JSON schemas across arbitrary chunk boundaries and requiring heavy multi-service clusters. Conversely, API browsers (Swagger UI / Redoc) render contracts faithfully but offer only literal substring path matching with zero semantic discovery or regulatory cross-referencing.",
    )
    add_callout(
        doc,
        "StatIQ Architectural Niche (Four Core Differentiators)",
        [
            [("1. Structural Contract Parsing: ", "b+primary"), "SwaggerSplitter decomposes OpenAPI 3.0 contracts into atomic endpoint chunks with cycle-safe $ref resolution."],
            [("2. In-Database Hybrid Fusion: ", "b+primary"), "Parallel PostgreSQL tsvector lexical search and pgvector HNSW proximity fused via RRF resolve both natural language and exact alphanumeric codes."],
            [("3. Pre-Retrieval Domain Isolation: ", "b+primary"), "LocalIntentRouter separates regulatory prose from API contracts before database execution."],
            [("4. Lightweight Co-Located Deployment: ", "b+primary"), "Single JVM service plus co-located PostgreSQL 16 + pgvector eliminates Redis/Celery/Elasticsearch cluster overhead."],
        ],
    )
    add_p(
        doc,
        [("Official Competitor Documentation (Verified December 2026): ", "b+muted"),
         ("Dify.ai v1.x (https://github.com/langgenius/dify, https://docs.dify.ai); RAGFlow (https://github.com/infiniflow/ragflow, https://github.com/infiniflow/ragflow-docs); Swagger UI & Redoc (https://swagger.io/tools/swagger-ui/, https://redocly.com/redoc).", "muted")],
        size=8.8,
    )


def build_section_5(doc: Document) -> None:
    add_h1(doc, "5. Technology Comparison")
    add_p(
        doc,
        "Three core architectural dimensions were evaluated against mutually exclusive production alternatives. All latency figures cited for unimplemented candidates and pre-benchmark pipelines represent analytical and literature-based estimates prior to local benchmarking on the reference hardware.",
    )

    add_h2(doc, "5.1 Decision Area 1: Data Storage & Vector Persistence")
    add_table_caption(doc, "Table 5.1: Data Storage & Vector Persistence Alternatives (Evaluated vs. Selected)")
    t51 = [
        ["ACID & Transactional Co-Location", "Native ACID boundary: metadata, RBAC, and vectors commit atomically.", "Eventual consistency / dual-write sync required with primary RDBMS.", "Embedded MVCC via Arrow manifests; lacks native SQL relational joins."],
        ["Hybrid Search Integration", "Native multi-index SQL engine (tsvector + HNSW) via SQL CTEs.", "Payload filters supported; rich lexical FTS often needs external engine.", "Columnar scan; complex linguistic tokenizers require external tooling."],
        ["Operational Overhead", "Moderate to High: requires tuning shared_buffers and autovacuum.", "Low to Moderate: dedicated container with built-in quantization.", "Minimal: zero standalone server process; in-process directory store."],
        ["ANN Query Latency (Analytical Estimate)", "Fast (<15 ms for 100k vectors)* when HNSW graphs fit in RAM.", "Superior (<5 ms for 10M+ vectors)* with SIMD and PQ.", "Fast (<10 ms embedded)* via columnar disk-backed scanning."],
        ["Memory Footprint", "Shared buffer cache across relational, GIN, and HNSW indexes.", "Dedicated RAM allocation required to keep HNSW graphs resident.", "Extremely lightweight with minimal idle overhead."],
    ]
    add_styled_table(
        doc,
        ["Criterion", "Option A: PostgreSQL 16 + pgvector (Selected)", "Option B: Dedicated Vector DB (Qdrant / Milvus)", "Option C: Embedded Store (LanceDB / Chroma)"],
        t51,
        [34.0, 48.0, 44.0, 44.0],
        font_size=8.2,
    )
    add_p(
        doc,
        [("*Analytical/literature-based latency estimates prior to local benchmarking. ", "i+muted"),
         ("Trade-off (NFR-02, NFR-01): ", "b+accent"),
         "Standalone vector stores like Qdrant excel above 10M+ vectors, while embedded stores minimize daemon footprint. However, every StatIQ chunk is tightly coupled to relational provenance and access metadata. Guided by VBASE [14], PostgreSQL 16 + pgvector eliminates dual-write synchronization risk inside one ACID boundary, at the acknowledged cost of DBA tuning for HNSW RAM residency and autovacuum vector bloat.",
        ],
        size=9.2,
    )

    add_h2(doc, "5.2 Decision Area 2: Backend Server Platform & Runtime")
    add_table_caption(doc, "Table 5.2: Backend Runtime Framework Alternatives (Evaluated vs. Selected)")
    t52 = [
        ["High-Concurrency I/O", "Virtual Threads (Loom) handle blocking I/O; JNI needs pool isolation.", "Asyncio event loop handles HTTP/DB I/O; CPU parsing needs workers.", "Superior native goroutines with minimal context-switching cost."],
        ["Type Safety & AST Modeling", "Strict compile-time OOP modeling for recursive OpenAPI $ref trees.", "Dynamic typing (Pydantic) adds runtime overhead in deep traversals.", "Static structs without inheritance; verbose for recursive ASTs."],
        ["AI / RAG Ecosystem", "Emerging (LangChain4j); requires more custom orchestration code.", "Industry standard (PyTorch, Transformers, LlamaIndex).", "Limited native LLM/RAG ecosystem; mostly raw REST wrappers."],
        ["In-Process ML Vectorization", "ONNX Runtime via JNI; requires FixedThreadPool to prevent pinning.", "Native Python execution without JNI translation boundaries.", "Complex CGO bindings to C++ runtimes complicate builds."],
        ["Enterprise Governance", "Standard Actuator/Micrometer telemetry, Flyway, Spring Security.", "Modular/fragmented libraries (Alembic, Prometheus-client).", "Strong profiling (pprof) but lacks full enterprise framework."],
        ["Memory & Cold Start", "Moderate (~350\u2013500 MB heap); suited to long-running service.", "Low (~60\u2013120 MB idle); grows dynamically under ML workloads.", "Minimal (<50 ms start, ~30 MB RAM compiled binary)."],
    ]
    add_styled_table(
        doc,
        ["Criterion", "Option A: Java 21 / Spring Boot 3.2.5 (Selected)", "Option B: Python 3.11 / FastAPI", "Option C: Go 1.22 / Gin"],
        t52,
        [34.0, 48.0, 44.0, 44.0],
        font_size=8.2,
    )
    add_p(
        doc,
        [("Trade-off (FR-01, NFR-03, NFR-04): ", "b+accent"),
         "Python/FastAPI offers unmatched ML library breadth, and Go/Gin offers the smallest binary footprint. Java 21 / Spring Boot 3.2.5 is selected for strict compile-time AST safety in SwaggerSplitter, Flyway schema migrations, and enterprise observability. Its primary risk\u2014Project Loom carrier thread pinning during JNI ONNX Runtime calls\u2014is explicitly mitigated by isolating ONNX inference inside a bounded platform FixedThreadPool.",
        ],
        size=9.2,
    )

    add_h2(doc, "5.3 Decision Area 3: Information Retrieval & Context Routing")
    add_table_caption(doc, "Table 5.3: Retrieval & Context Routing Alternatives (Evaluated vs. Selected)")
    t53 = [
        ["Alphanumeric Accuracy", "Superior: tsvector guarantees exact status code and parameter ID hits.", "Poor: semantic drift treats exact codes as low-frequency points.", "Superior: hybrid first stage captures tokens; reranker refines."],
        ["Domain Isolation", "Deterministic: pre-retrieval routing isolates document silos.", "None: regulatory queries pull irrelevant API schemas.", "Moderate: reranker re-scores after noisy Top-50 retrieval."],
        ["Inference Latency Profile (Analytical Estimate)", "Moderate (25\u201345 ms core search; p95 \u2264 95 ms pre-gen SLA)*.", "Minimal (<15 ms)* single approximate vector k-NN query.", "High (150\u2013350 ms)* quadratic cross-attention over 50 passages."],
        ["Hardware Constraints", "CPU-only SLA: commodity multi-core CPUs, zero GPU required.", "CPU-only capable with low dot-product overhead.", "GPU strictly required; CPU cross-encoders exceed >400 ms."],
        ["Tuning Complexity", "Moderate: calibrate RRF k=60, anchor clusters, Swagger penalties.", "Low: similarity threshold and Top-K only.", "High: secondary model weights, batching, token truncation."],
    ]
    add_styled_table(
        doc,
        ["Criterion", "Option A: Hybrid RRF + Semantic Router (Selected)", "Option B: Pure Dense k-NN", "Option C: Two-Stage Hybrid + Cross-Encoder"],
        t53,
        [34.0, 48.0, 44.0, 44.0],
        font_size=8.2,
    )
    add_p(
        doc,
        [("*Analytical/literature-based latency estimates prior to local benchmarking (for Option A: intent+ONNX \u2264 25 ms, DB RRF \u2264 35 ms, app overhead \u2264 35 ms). ", "i+muted"),
         ("Trade-off (FR-03, FR-04, NFR-01): ", "b+accent"),
         "Although neural Cross-Encoders (Option C) yield top ranking accuracy in benchmarks, running quadratic attention on CPU-only infrastructure breaches the interactive pre-generation SLA (p95 \u2264 95 ms). Option A achieves deterministic domain isolation and exact-token + semantic recall without GPU dependencies.",
        ],
        size=9.2,
    )

    add_h2(doc, "5.4 Summary of Final Technology Decisions & Requirement Traceability")
    add_table_caption(doc, "Table 5.4: Final Stack Decisions Mapped to Requirements and Trade-Offs")
    t54 = [
        ["Data & Vector Storage", "PostgreSQL 16 + pgvector", "NFR-02, NFR-01", "ACID boundary for metadata, tsvector, and HNSW; eliminates dual-write drift; requires DBA tuning for HNSW RAM residency & autovacuum."],
        ["Backend Server Runtime", "Java 21 / Spring Boot 3.2.5", "FR-01, NFR-03, NFR-04", "Type-safe OpenAPI AST parsing, two-pass streaming memory bounds, Flyway/Micrometer; requires FixedThreadPool isolation for JNI ONNX."],
        ["Search & Intent Routing", "Hybrid RRF + LocalIntentRouter", "FR-03, FR-04, NFR-01", "Deterministic silo isolation and exact + semantic recall within CPU-only p95 \u2264 95 ms SLA; omits GPU cross-encoder reranking."],
    ]
    add_styled_table(
        doc,
        ["Architecture Layer", "Selected Technology", "Req. IDs", "Requirement Justification & Acknowledged Trade-Off"],
        t54,
        [34.0, 42.0, 24.0, 70.0],
        font_size=8.3,
        center_cols=[2],
    )


def build_section_6(doc: Document) -> None:
    add_h1(doc, "6. Scope, MVP, Research Framing & Success Criteria")

    add_h2(doc, "6.1 In-Scope MVP vs. Out-of-Scope / Target Extensions")
    add_table_caption(doc, "Table 6.1: StatIQ MVP Boundary and Post-MVP Exclusions")
    scope_rows = [
        ["Automated Startup Corpus Ingestion", "ApplicationRunner scans ./documents at startup; parses OpenAPI 3.0 (JSON/YAML) via SwaggerSplitter and Markdown via DocumentIndexer.",
         "On-demand multipart HTTP ingestion (POST /api/ingest) for CI/CD runners is a Post-MVP Target Extension."],
        ["Unified Persistence & Hybrid Search", "PostgreSQL 16 + pgvector (384D HNSW + tsvector GIN), RRF (k=60), Swagger penalization, and LocalIntentRouter.",
         "Multi-region distributed database clustering or cross-datacenter replication is excluded."],
        ["LLM & REST Delivery Contract", "Synchronous JSON POST /api/chat (supporting messages and history keys), GET /api/status, GET /api/health, Gemini Flash + fallback, [INSUFFICIENT_CONTEXT], and source citations.",
         "Server-Sent Events (SSE) token streaming is a Post-MVP Target Extension; write-back API mutations (Tool Calling) are strictly excluded."],
        ["Dual-Role Web Client & Media", "React + Vite + TypeScript client with User/Analyst toggle, skeleton shimmer loader, source badges, and client-side Mermaid SVG rendering + fallback.",
         "OCR layout reconstruction for scanned non-searchable PDFs, audio, or video processing is excluded."],
    ]
    add_styled_table(
        doc,
        ["Domain", "In-Scope (MVP Deliverables)", "Out-of-Scope / Target Extensions"],
        scope_rows,
        [34.0, 72.0, 64.0],
        font_size=8.3,
    )

    add_callout(
        doc,
        "Aligned MVP Architectural Contracts (Cross-Document Baseline)",
        [[
            ("Delivery Mode: ", "b+primary"), "Synchronous JSON (", ("POST /api/chat", "c"), " accepting ", ("messages", "c"), " or ", ("history", "c"), "); ",
            ("Startup Ingestion: ", "b+primary"), ("ApplicationRunner", "c"), " on ", ("./documents", "c"), "; ",
            ("Pre-Generation Latency SLA: ", "b+primary"), "p95 \u2264 95 ms (C=10, post-50 warm-up); ",
            ("OOD Refusal Contract: ", "b+primary"), ("50 negative prompts", "b"), " triggering ", ("[INSUFFICIENT_CONTEXT]", "c"), " at \u2265 95% (temp = 0.0).",
        ]],
        border_hex=HEX_ACCENT,
    )

    add_h2(doc, "6.2 Software Requirements Summary (FR-01..FR-10 & NFR-01..NFR-06)")
    add_table_caption(doc, "Table 6.2: Consolidated Functional and Non-Functional Requirements Specification")
    req_rows = [
        ["FR-01", "Two-Pass OpenAPI AST Parsing & Cycle Detection", "Must (M)", "100% endpoints extracted; $ref cycles terminated with {\"$ref_cycle\": ...}; depth \u2264 10; 0 StackOverflowError."],
        ["FR-02", "Two-Tier Structural Markdown Ingestion", "Must (M)", "0 chunks > 450 WordPiece tokens (400/50 overlap fallback); 100% breadcrumb hierarchy retained."],
        ["FR-03", "Pre-Retrieval Intent Routing & Disambiguation", "Must (M)", "\u2265 90% routing accuracy on N=200 balanced queries (4 intents) without LLM calls; cosine tie-breaker."],
        ["FR-04", "Hybrid Sparse-Dense Retrieval Execution", "Must (M)", "100% Top-3 recall on 50 unique alphanumeric tokens; MRR \u2265 0.85 across multi-match queries."],
        ["FR-05", "Grounded Generation & Deterministic Refusal", "Must (M)", "100% source citations; \u2265 95% [INSUFFICIENT_CONTEXT] emission on 50 OOD prompts (temp = 0.0)."],
        ["FR-06", "Dual-Role Adaptive Output Formatting", "Must (M)", "0 multi-line JSON blocks in User mode; 100% valid schema blocks in Analyst mode (30 paired prompts)."],
        ["FR-07", "Interactive Workflow & State Diagram Rendering", "Should (S)", "Server-side MermaidPostProcessor sanitization + client-side Mermaid SVG rendering with fallback."],
        ["FR-08", "Multi-Provider LLM Fallback Orchestration", "Should (S)", "Primary Gemini Flash; exponential backoff + fallback on HTTP 429/503 or 6000 ms timeout."],
        ["FR-09", "Semantic Query Result Caching", "Could (C)", "Optional cosine \u2265 0.96 cache reducing repeat query latency below 10 ms."],
        ["FR-10", "Automated Synthetic Evaluation Query Generation", "Could (C)", "Optional offline generation of \u2265 100 grounded QA pairs matching document citations."],
        ["NFR-01", "Pre-Generation Retrieval Latency SLA", "Must (M)", "p95 \u2264 95 ms (ONNX \u2264 25 ms, DB RRF \u2264 35 ms, app \u2264 35 ms) at C=10 post-50 warm-up; E2E \u2264 3000 ms."],
        ["NFR-02", "Data Co-Location & ACID Consistency", "Must (M)", "0% metadata-to-vector drift under simulated kill-9 crash injection inside PostgreSQL 16."],
        ["NFR-03", "Compute Footprint & Two-Pass Memory Bounding", "Must (M)", "Ingestion heap \u2264 1500 MB (50k-line OpenAPI); idle JVM \u2264 512 MB; Jackson streaming parser."],
        ["NFR-04", "Concurrency & Virtual Thread Pinning Prevention", "Must (M)", "ONNX JNI isolated in FixedThreadPool; 0 jdk.VirtualThreadPinned JFR events under load."],
        ["NFR-05", "Enterprise Security & Secret Sanitization", "Must (M)", "In-process embeddings; TLS 1.3 LLM calls; 100% secrets via env vars; 0 leaked keys in Git."],
        ["NFR-06", "OpenAPI Specification 3.0.3 Compatibility", "Should (S)", "100% parsing success across valid Swagger 2.0 / OpenAPI 3.0.x JSON and YAML contracts."],
    ]
    add_styled_table(
        doc,
        ["ID", "Requirement Title", "Priority", "Quantifiable Verification / Acceptance Criterion"],
        req_rows,
        [15.0, 52.0, 18.0, 85.0],
        font_size=8.0,
        center_cols=[0, 2],
    )

    add_h2(doc, "6.3 Research Question, Comparative Baseline & Evaluation Protocol")
    add_callout(
        doc,
        "Formal Capstone Research Question",
        [[
            "How effectively can a modular RAG architecture combining AST-preserving OpenAPI decomposition, in-process semantic intent routing (",
            ("LocalIntentRouter", "c"),
            "), and hybrid sparse-dense Reciprocal Rank Fusion (",
            ("tsvector", "c"), " + ", ("pgvector", "c"), " HNSW) reduce API parameter drift and improve retrieval precision across heterogeneous Markdown and OpenAPI 3.0 corpora compared to a ",
            ("Naive Dense RAG", "b"), " baseline, while maintaining a CPU-only pre-generation p95 latency \u2264 95 ms?",
        ]],
    )
    add_bullet(doc, [("Comparative Baseline (Naive Dense RAG [1]): ", "b"), "Fixed 512-token sliding-window chunking (50-token overlap, no OpenAPI AST parsing), pure dense vector k-NN cosine lookup over 384D E5 embeddings, global unfiltered search without semantic routing, and uniform prompt formatting."])
    add_bullet(doc, [("Reference Benchmark Environment: ", "b"), "4 dedicated vCPUs (x86_64, 2.8 GHz, AVX2), 8 GB RAM (JVM -Xms2g -Xmx4g), NVMe SSD, Ubuntu 22.04 LTS, OpenJDK 21 (Temurin), PostgreSQL 16.3 + pgvector 0.7.0 (shared_buffers = 1GB, work_mem = 64MB)."])
    add_bullet(doc, [("Evaluation Corpus & Query Suite (N = 250): ", "b"), "85 HTTP operations (OpenAPI 3.0) + 140+ pages of synthetic Markdown manuals; queried via 50 exact alphanumeric/code queries, 75 API schema queries, 75 regulatory guideline queries, and 50 out-of-domain negative prompts (C = 10 concurrent clients after 50 warm-up requests, 500 sustained load requests)."])

    add_h2(doc, "6.4 Verifiable Success Criteria (Week 10)")
    add_table_caption(doc, "Table 6.3: Week 10 Verifiable Capstone Success Criteria")
    crit_rows = [
        ["OpenAPI Structural Parsing", "100% endpoint extraction; cyclic $ref terminated at depth \u2264 10; 0 StackOverflowError", "JUnit 5 SwaggerSplitterTest on recursive and deeply nested OpenAPI 3.0 contracts"],
        ["Markdown Chunk Bounding", "0 chunks > 450 WordPiece tokens; 100% breadcrumb hierarchy retained", "Automated DocumentIndexer integration test on multi-section manuals"],
        ["Intent Routing Accuracy", "\u2265 90% accuracy across N = 200 balanced queries without external LLM calls", "Automated LocalIntentRouter evaluation suite"],
        ["Retrieval Precision & Recall", "Recall@3 \u2265 90%, Recall@5 \u2265 95%, MRR \u2265 0.85 (vs. Naive Dense RAG)", "250-query ground-truth benchmark harness (RetrievalService vs. Dense baseline)"],
        ["Parameter Fidelity & Citations", "Parameter Accuracy \u2265 95% (\u2264 5% drift); Citation Completeness = 100%", "Automated contract schema checker & citation regex audit across grounded queries"],
        ["Out-of-Domain Refusal", "\u2265 95% [INSUFFICIENT_CONTEXT] emission on 50 OOD prompts (temp = 0.0)", "Automated OOD negative prompt regression suite"],
        ["Dual-Role Compliance", "0 raw JSON blocks in User mode; 100% schema blocks in Analyst mode", "Cross-mode JSON AST parser check across 30 paired queries + Vitest UI tests"],
        ["Pre-Generation Latency & Loom", "p95 \u2264 95 ms (C=10, post-50 warm-up); 0 jdk.VirtualThreadPinned events", "Gatling load benchmark + JFR / -Djdk.tracePinnedThreads=full profiling"],
        ["Reproducibility", "Clean one-command startup (docker compose up) with seeded synthetic corpus", "Clean-environment deployment audit (STATIQ-20)"],
    ]
    add_styled_table(
        doc,
        ["Criterion", "Target Metric / Threshold", "Verification Method"],
        crit_rows,
        [40.0, 62.0, 68.0],
        font_size=8.2,
    )


def build_section_7(doc: Document) -> None:
    add_h1(doc, "7. Repository Evidence, Architecture Snapshot & Task Board")

    add_h2(doc, "7.1 Repository Topology & Deliverable Traceability")
    add_p(
        doc,
        [
            "All PA1 artifacts are maintained under strict version-control governance in ",
            ("https://github.com/AldiyarMaget/StatiQ-Diploma", "c"),
            " on isolated branch ", ("capstone/pa1", "c"), " (target milestone tag ", ("pa1", "c"),
            " reserved until final audit). Direct commits to ", ("main", "c"),
            " are prohibited; development proceeds via ticket-linked feature branches (", ("STATIQ-{ID}-{name}", "c"),
            ") and structured commit prefixes (", ("STATIQ-{ID}: ...", "c"), "). Local secret files (", (".env", "c"),
            ") are excluded via ", (".gitignore", "c"), ".",
        ],
    )
    add_bullet(doc, [("Documentation Suite (docs/): ", "b"), ("proposal.md, interviews.md, literature_review.md, system_comparison.md, tech_comparison.md, requirements.md, architecture.md, prototype_ux.md, verification_plan.md, project_management.md, supervisor_feedback.md, ai-log.md", "c"), "."])
    add_bullet(doc, [("Architectural Diagrams (diagrams/): ", "b"), ("system_context.png, component_diagram.png, execution_flow.png, use_case.png", "c"), " plus Mermaid sources under ", ("diagrams/sources/*.mmd", "c"), "."])

    add_h2(doc, "7.2 Architecture Snapshot & Core Diagrams")
    add_p(
        doc,
        "The StatIQ platform follows a modular monolithic backend (Java 21 / Spring Boot 3.2.5) paired with a React + Vite + TypeScript client and unified PostgreSQL 16 + pgvector persistence. In-process ONNX vectorization (E5-Small-v2, 384D) executes on a dedicated platform FixedThreadPool to prevent Project Loom carrier pinning, while LocalIntentRouter routes queries prior to hybrid tsvector + HNSW RRF retrieval.",
    )
    add_figure(
        doc,
        "diagrams/system_context.png",
        "Figure 1: StatIQ System Context Architecture (C4 Level 1) — Actors, Ingestion Sources, Core Engine, Storage, and LLM Failover.",
        max_width_in=4.7,
        max_height_in=5.2,
    )
    add_figure(
        doc,
        "diagrams/execution_flow.png",
        "Figure 2: StatIQ End-to-End Request Execution Flow — In-Process Routing, Hybrid RRF Retrieval, Prompt Assembly, and Post-Processing.",
        max_width_in=6.5,
        max_height_in=2.0,
    )

    add_h2(doc, "7.3 PA1 Task Board Status (STATIQ-1..STATIQ-11) & YouTrack Evidence")
    add_table_caption(doc, "Table 7.1: Pre-Defense 1 (PA1) YouTrack Kanban Task Board Traceability")
    yt_rows = [
        ["STATIQ-1", "Define project proposal and engineering scope (Project Proposal)", "Done", "docs/proposal.md"],
        ["STATIQ-2", "Conduct user interviews and gather empirical evidence (Evidence of Relevance)", "Done", "docs/interviews.md"],
        ["STATIQ-3", "Perform critical literature review and research synthesis (15 IEEE sources)", "Done", "docs/literature_review.md"],
        ["STATIQ-4", "Perform comparative benchmark of existing systems", "Done", "docs/system_comparison.md"],
        ["STATIQ-5", "Conduct architectural trade-off analysis and technology comparison", "Done", "docs/tech_comparison.md"],
        ["STATIQ-6", "Formalize functional and non-functional requirements specification (SRS)", "Done", "docs/requirements.md"],
        ["STATIQ-7", "Design system architecture models and structural C4/flow diagrams", "Done", "docs/architecture.md, diagrams/*"],
        ["STATIQ-8", "Prepare UI mockups and validate interactive dual-role user scenarios", "Done", "docs/prototype_ux.md"],
        ["STATIQ-9", "Define verification, testing, and empirical evaluation methodology", "Done", "docs/verification_plan.md"],
        ["STATIQ-10", "Establish project milestones, dependency mapping, and risk register", "Done", "docs/project_management.md"],
        ["STATIQ-11", "Record academic supervisor feedback and document revision plan", "Done", "docs/supervisor_feedback.md"],
    ]
    add_styled_table(
        doc,
        ["Issue ID", "Task Title", "Status", "Primary Deliverable / Artifact"],
        yt_rows,
        [22.0, 86.0, 16.0, 46.0],
        font_size=8.2,
        center_cols=[0, 2],
    )
    add_figure(
        doc,
        "docs/assets/youtrack_board.png",
        "Figure 3: StatIQ YouTrack Cloud Kanban Board Snapshot Showing Completed PA1 Tasks (STATIQ-1 through STATIQ-11).",
        max_width_in=6.3,
        max_height_in=3.4,
    )

    add_h2(doc, "7.4 Academic Supervisor Review & Closed Feedback")
    add_callout(
        doc,
        "Official Supervisor Endorsement Statement \u2014 Islam Omirzak (Pre-Defense 1)",
        [[
            "\"The student has demonstrated satisfactory progress in the analysis and design stage of the diploma project. The key deliverables include a clearly formulated problem statement, project scope, stakeholder and literature analyses, software requirements specification, architectural models, technology trade-off analysis, UX scenarios, project roadmap, risk register, and verification plan. The proposed architecture appropriately combines hierarchical OpenAPI and Markdown ingestion, hybrid sparse\u2013dense retrieval, semantic query routing, a role-adaptive web interface, and containerized deployment. These deliverables establish a coherent and traceable foundation for the implementation of the StatIQ system.\"",
        ]],
        border_hex=HEX_PRIMARY,
    )

    add_table_caption(doc, "Table 7.2: Closed Substantive Supervisor Comments and Resulting Improvements")
    fb_rows = [
        ["1. Scope Bounding (STATIQ-1, 6)", "Warned against unbounded agentic write-back mutations or tool calling in a bachelor's timeline.", "Formally excluded write-back mutations and OCR as Out-of-Scope (Won't Have) in proposal.md and requirements.md."],
        ["2. Evaluation Rigor (STATIQ-9)", "Required a formal literature baseline and quantitative IR/hallucination metrics rather than qualitative claims.", "Adopted Naive Dense RAG [1] baseline, MRR/Recall@K formulas, and 250-query testbed in verification_plan.md."],
        ["3. OpenAPI Integrity (STATIQ-7, 8)", "Highlighted that naive token chunking destroys nested $ref schemas and triggers parameter drift.", "Designed two-pass streaming SwaggerSplitter (FR-01) with cycle guard depth \u2264 10 in architecture.md."],
        ["4. Git Traceability (STATIQ-10)", "Prohibited bulk code/doc dumps; mandated bidirectional YouTrack-to-PR linkage.", "Established STATIQ-{ID} feature branching, commit prefixes, and PR gates in project_management.md."],
        ["5. Dual-Role UX (STATIQ-8)", "Recommended separating business guidance from technical JSON payloads by user role.", "Defined User vs. Analyst PromptBuilder modes, Mermaid SVG rendering, and sync JSON contract in prototype_ux.md."],
    ]
    add_styled_table(
        doc,
        ["Review Area", "Supervisor Feedback", "Closed Decision & Deliverable Impact"],
        fb_rows,
        [38.0, 62.0, 70.0],
        font_size=8.2,
    )

    add_h2(doc, "7.5 Project Risk Register Summary (RSK-01..RSK-06)")
    add_table_caption(doc, "Table 7.3: Tracked Project Risks, Exposure Scores (R = P \u00d7 I), and Mitigations")
    rsk_rows = [
        ["RSK-01", "LLM API rate limits / outages (HTTP 429/503)", "EXT", "15 (High)", "LLMClientOrchestrator retry + secondary provider fallback; cached fixture fallback."],
        ["RSK-02", "Project Loom carrier thread pinning on JNI ONNX", "TECH", "12 (High)", "Isolate ONNX inside bounded platform FixedThreadPool; audit with JFR jdk.VirtualThreadPinned."],
        ["RSK-03", "OpenAPI schema recursion & heap exhaustion", "TECH", "8 (Med)", "Jackson two-pass streaming + visited_refs cycle guard (depth \u2264 10)."],
        ["RSK-04", "Scope creep toward agentic write-back mutations", "SCHED", "9 (Med)", "Enforce MoSCoW Won't Have boundary; prioritize core backend IR metrics."],
        ["RSK-05", "Benchmark latency variance under background load", "OPS", "8 (Med)", "Fixed 4-vCPU reference environment with 50-request warm-up phase."],
        ["RSK-06", "Late supervisor architectural misalignment", "SCHED", "8 (Med)", "Continuous review logging in supervisor_feedback.md ahead of implementation."],
    ]
    add_styled_table(
        doc,
        ["ID", "Risk Description", "Cat.", "Exp.", "Preemptive Mitigation & Contingency"],
        rsk_rows,
        [16.0, 50.0, 14.0, 20.0, 70.0],
        font_size=8.1,
        center_cols=[0, 2, 3],
    )


def build_section_8(doc: Document) -> None:
    add_h1(doc, "8. AI Use Statement")
    add_callout(
        doc,
        "Academic Integrity & Generative AI Disclosure (Astana IT University)",
        [[
            "In accordance with Astana IT University academic integrity guidelines, all core problem formulation, architectural design decisions, stakeholder interviews, system trade-offs, empirical evaluation plans, and bibliographic verifications in this project were conceived, executed, and owned personally by the student (",
            ("Aldiyar Khassenov", "b+primary"),
            "). Generative AI tools (", ("Gemini", "b"), " and an ", ("AI coding/documentation agent", "b"),
            ") were used strictly in an assistive capacity for proofreading, structuring comparative tables, cross-document consistency auditing, and IEEE citation formatting. Full task-level disclosure and human verification records are maintained in ",
            ("docs/ai-log.md", "c"), ".",
        ]],
    )
    add_table_caption(doc, "Table 8.1: Summary of Assistive AI Usage and Student Verification (from docs/ai-log.md)")
    ai_rows = [
        ["Requirements & Cross-Document Audit", "Gemini", "Cross-checked PA1 specs for internal alignment (latency SLA, sync JSON, 50 OOD prompts, ./documents runner).", "Student reviewed every discrepancy, locked canonical MVP contracts, and approved all edits."],
        ["Editorial Formatting & IEEE Alignment", "AI Coding / Docs Agent", "Assisted with Markdown/DOCX table structuring, converting inline citations to IEEE [1]..[15], and KPI synchronization.", "Student personally verified all 15 bibliographic entries, authors, venues, years, DOIs, and URLs."],
        ["Technical Phrasing & Proofreading", "Gemini / Docs Agent", "Assisted with English academic phrasing and proofreading of translated interview summaries.", "Student supplied all interview records and removed unverified quantitative claims where raw notes were qualitative."],
    ]
    add_styled_table(
        doc,
        ["Stage / Activity", "AI Tool", "Assistive Purpose", "Human Oversight & Verification"],
        ai_rows,
        [38.0, 26.0, 52.0, 54.0],
        font_size=8.2,
    )


def build_section_9(doc: Document) -> None:
    add_h1(doc, "9. References (IEEE Style)")
    refs = [
        '[1] P. Lewis et al., "Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks," in Adv. Neural Inf. Process. Syst. (NeurIPS), vol. 33, pp. 9459\u20139474, 2020. Available: https://proceedings.neurips.cc/paper/2020/file/6b493230205f780e1bc26945df7481e5-Paper.pdf (doi: 10.48550/arXiv.2005.11401).',
        '[2] Y. A. Malkov and D. A. Yashunin, "Efficient and Robust Approximate Nearest Neighbor Search Using Hierarchical Navigable Small World Graphs," IEEE Trans. Pattern Anal. Mach. Intell., vol. 42, no. 4, pp. 824\u2013836, Apr. 2020, doi: 10.1109/TPAMI.2018.2889473.',
        '[3] G. V. Cormack, C. L. A. Clarke, and S. Buettcher, "Reciprocal Rank Fusion outperforms Condorcet and individual rank learning methods," in Proc. 32nd Int. ACM SIGIR Conf. Res. Dev. Inf. Retr. (SIGIR), 2009, pp. 758\u2013759, doi: 10.1145/1571941.1572114.',
        '[4] L. Wang et al., "Text Embeddings by Weakly-Supervised Contrastive Pre-training," arXiv preprint arXiv:2212.03533, 2022 (rev. Feb. 2024), doi: 10.48550/arXiv.2212.03533.',
        '[5] G. Izacard et al., "Unsupervised Dense Information Retrieval with Contrastive Learning," Trans. Mach. Learn. Res. (TMLR), 2022. Available: https://openreview.net/forum?id=jKN1pXi7b0 (doi: 10.48550/arXiv.2112.09118).',
        '[6] Y. Qin et al., "ToolLLM: Facilitating Large Language Models to Master 16000+ Real-world APIs," in Proc. 12th Int. Conf. Learn. Represent. (ICLR), 2024. Available: https://arxiv.org/abs/2307.16789.',
        '[7] S. G. Patil, T. Zhang, X. Wang, and J. E. Gonzalez, "Gorilla: Large Language Model Connected with Massive APIs," in Adv. Neural Inf. Process. Syst. (NeurIPS), vol. 37, 2024. Available: https://proceedings.neurips.cc/paper_files/paper/2024/file/e4c61f578ff07830f5c37378dd3ecb0d-Paper-Conference.pdf (doi: 10.48550/arXiv.2305.15334).',
        '[8] A. Asai, Z. Wu, Y. Wang, A. Sil, and H. Hajishirzi, "Self-RAG: Learning to Retrieve, Generate, and Critique through Self-Reflection," in Proc. 12th Int. Conf. Learn. Represent. (ICLR), 2024. Available: https://proceedings.iclr.cc/paper_files/paper/2024/file/25f7be9694d7b32d5cc670927b8091e1-Paper-Conference.pdf (doi: 10.48550/arXiv.2310.11511).',
        '[9] S.-Q. Yan, J.-C. Gu, Y. Zhu, and Z.-H. Ling, "Corrective Retrieval Augmented Generation," arXiv preprint arXiv:2401.15884, 2024, doi: 10.48550/arXiv.2401.15884.',
        '[10] OpenAPI Initiative, OpenAPI Specification Version 3.0.3, Feb. 20, 2020. Available: https://spec.openapis.org/oas/v3.0.3.html.',
        '[11] P. Sarthi et al., "RAPTOR: Recursive Abstractive Processing for Tree-Organized Retrieval," in Proc. 12th Int. Conf. Learn. Represent. (ICLR), 2024. Available: https://openreview.net/forum?id=GN921JHCRw (doi: 10.48550/arXiv.2401.18059).',
        '[12] S. Es, J. James, L. Espinosa Anke, and S. Schockaert, "RAGAs: Automated Evaluation of Retrieval Augmented Generation," in Proc. 18th Conf. Eur. Chapter Assoc. Comput. Linguist. (EACL): System Demonstrations, 2024, pp. 150\u2013158, doi: 10.18653/v1/2024.eacl-demo.16.',
        '[13] Y. Gao et al., "Retrieval-Augmented Generation for Large Language Models: A Survey," arXiv preprint arXiv:2312.10997, 2023 (rev. Mar. 2024), doi: 10.48550/arXiv.2312.10997.',
        '[14] Q. Zhang et al., "VBASE: Unifying Online Vector Similarity Search and Relational Queries via Relaxed Monotonicity," in Proc. 17th USENIX Symp. Oper. Syst. Des. Implement. (OSDI), 2023, pp. 377\u2013395. Available: https://www.usenix.org/conference/osdi23/presentation/zhang-qianxi.',
        '[15] L. Chen, M. Zaharia, and J. Y. Zou, "FrugalGPT: How to Use Large Language Models While Reducing Cost and Improving Performance," Trans. Mach. Learn. Res. (TMLR), Dec. 2024. Available: https://openreview.net/forum?id=cSimKw5p6R.',
    ]
    for ref in refs:
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Inches(0.35)
        p.paragraph_format.first_line_indent = Inches(-0.35)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(3.5)
        p.paragraph_format.line_spacing = 1.12
        idx_end = ref.index("]") + 1
        add_rich_runs(p, [(ref[:idx_end], "b+primary"), (ref[idx_end:], "")], base_size=9.0)

    add_h2(doc, "Official Documentation of Compared Systems (Verified: December 2026)")
    sys_docs = [
        [("Dify.ai (v1.x): ", "b+primary"), "Source repository: ", ("https://github.com/langgenius/dify", "c"), " | Official documentation: ", ("https://docs.dify.ai", "c"), " (Verified: December 2026)."],
        [("RAGFlow (InfiniFlow): ", "b+primary"), "Source repository: ", ("https://github.com/infiniflow/ragflow", "c"), " | Official documentation: ", ("https://github.com/infiniflow/ragflow-docs", "c"), " (Verified: December 2026)."],
        [("Swagger UI & Redoc: ", "b+primary"), "Swagger UI: ", ("https://swagger.io/tools/swagger-ui/", "c"), " | Redoc: ", ("https://redocly.com/redoc", "c"), " (Verified: December 2026)."],
    ]
    for sd in sys_docs:
        add_bullet(doc, sd, size=9.0)


def main() -> None:
    doc = Document()

    # Configure initial A4 Portrait section (Title Page + TOC + Section 1..3.1)
    sec0 = doc.sections[0]
    sec0.orientation = WD_ORIENT.PORTRAIT
    sec0.page_width = Mm(PORTRAIT_WIDTH_MM)
    sec0.page_height = Mm(PORTRAIT_HEIGHT_MM)
    sec0.top_margin = Mm(PORTRAIT_MARGIN_MM)
    sec0.bottom_margin = Mm(PORTRAIT_MARGIN_MM)
    sec0.left_margin = Mm(PORTRAIT_MARGIN_MM)
    sec0.right_margin = Mm(PORTRAIT_MARGIN_MM)
    configure_header_footer(sec0, PORTRAIT_USABLE_MM, first_page_blank=True)

    configure_styles(doc)

    build_title_page(doc)
    build_toc_page(doc)
    build_section_1(doc)
    build_section_2(doc)
    build_section_3(doc)
    build_section_4(doc)
    build_section_5(doc)
    build_section_6(doc)
    build_section_7(doc)
    build_section_8(doc)
    build_section_9(doc)

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(OUT_PATH))
    print(f"Generated: {OUT_PATH} ({OUT_PATH.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
