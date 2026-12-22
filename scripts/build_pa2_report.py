"""Build the PA2 Word report (docs/PA2_StatIQ_Report.docx) for StatIQ.

Generates a polished academic report in A4 portrait/landscape sections using
python-docx with strict Deep Forest & Stone palette compliance (zero blue),
updates the native TOC and PAGE/NUMPAGES fields via Microsoft Word COM, and
runs an automated ZIP/XML quality audit on the resulting .docx file.
"""

from __future__ import annotations

import math
import re
import shutil
import sys
import zipfile
from pathlib import Path
from typing import Iterable, Sequence

from docx import Document
from docx.enum.section import WD_ORIENT, WD_SECTION
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Mm, Pt, RGBColor
from PIL import Image, ImageDraw, ImageFont

# ---------------------------------------------------------------------------
# Paths & Palette Constants (Deep Forest & Stone — ZERO BLUE)
# ---------------------------------------------------------------------------
ROOT_DIR = Path(__file__).resolve().parent.parent
OUT_PATH = ROOT_DIR / "docs" / "PA2_StatIQ_Report.docx"
DEP_GRAPH_PATH = ROOT_DIR / "docs" / "assets" / "dependency_graph_pa2.png"

HEX_PRIMARY = "1B4332"    # Deep Forest
HEX_ACCENT = "9C4A2D"     # Muted Terracotta
HEX_BODY = "222624"       # Warm Charcoal
HEX_MUTED = "5A625D"      # Muted Stone
HEX_ZEBRA = "F2F5F3"      # Light Sage Tint / Callout Fill
HEX_BORDER = "CED4CF"     # Soft Neutral Border
HEX_WHITE = "FFFFFF"
HEX_CODE_BG = "F5F7F5"    # Subtle code block tint

RGB_PRIMARY = RGBColor(0x1B, 0x43, 0x32)
RGB_ACCENT = RGBColor(0x9C, 0x4A, 0x2D)
RGB_BODY = RGBColor(0x22, 0x26, 0x24)
RGB_MUTED = RGBColor(0x5A, 0x62, 0x5D)
RGB_WHITE = RGBColor(0xFF, 0xFF, 0xFF)

FONT_BODY = "Calibri"
FONT_MONO = "Consolas"

# A4 dimensions in mm and dxa (1 inch = 25.4 mm = 1440 dxa)
MM_TO_DXA = 1440.0 / 25.4
PORTRAIT_WIDTH_MM = 210.0
PORTRAIT_HEIGHT_MM = 297.0
PORTRAIT_MARGIN_MM = 18.0
PORTRAIT_USABLE_MM = PORTRAIT_WIDTH_MM - 2 * PORTRAIT_MARGIN_MM  # 174 mm

LANDSCAPE_WIDTH_MM = 297.0
LANDSCAPE_HEIGHT_MM = 210.0
LANDSCAPE_MARGIN_MM = 15.0
LANDSCAPE_USABLE_MM = LANDSCAPE_WIDTH_MM - 2 * LANDSCAPE_MARGIN_MM  # 267 mm

FORBIDDEN_BLUE_HEX = {
    "0000FF", "0563C1", "2F5496", "4472C4", "1F4E79",
    "5B9BD5", "0070C0", "2E74B5", "3B82F6", "60A5FA",
    "0F172A", "1E293B", "1E3A5F", "38BDF8", "954F72",
}


def mm_to_dxa(mm_val: float) -> int:
    return int(round(mm_val * MM_TO_DXA))


# ---------------------------------------------------------------------------
# Dependency Graph Renderer (Pillow — Deep Forest & Stone, 2x High-DPI)
# ---------------------------------------------------------------------------
def _load_font(bold: bool, size: int) -> ImageFont.FreeTypeFont:
    candidates = (
        [r"C:\Windows\Fonts\calibrib.ttf", r"C:\Windows\Fonts\arialbd.ttf"]
        if bold
        else [r"C:\Windows\Fonts\calibri.ttf", r"C:\Windows\Fonts\arial.ttf"]
    )
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def _draw_arrow(draw: ImageDraw.ImageDraw, p1: tuple[float, float], p2: tuple[float, float],
                color: str = "#5A625D", width: int = 3, head_len: int = 12, head_w: int = 7) -> None:
    draw.line([p1, p2], fill=color, width=width)
    dx, dy = p2[0] - p1[0], p2[1] - p1[1]
    length = math.hypot(dx, dy)
    if length < 1:
        return
    ux, uy = dx / length, dy / length
    bx, by = p2[0] - ux * head_len, p2[1] - uy * head_len
    px, py = -uy * head_w, ux * head_w
    draw.polygon([p2, (bx + px, by + py), (bx - px, by - py)], fill=color)


def _draw_node(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int],
               title: str, subtitle: str, fill: str, border: str,
               title_color: str, sub_color: str, f_title, f_sub,
               radius: int = 12, border_w: int = 3) -> None:
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=border, width=border_w)
    x0, y0, x1, y1 = box
    cx = (x0 + x1) / 2
    t_lines = title.split("\n")
    s_lines = subtitle.split("\n") if subtitle else []

    def _lh(font):
        bb = font.getbbox("Ag")
        return bb[3] - bb[1] + 5

    th = len(t_lines) * _lh(f_title)
    sh = len(s_lines) * _lh(f_sub) + (4 if s_lines else 0)
    cur_y = (y0 + y1) / 2 - (th + sh) / 2
    for line in t_lines:
        bb = f_title.getbbox(line)
        lw = bb[2] - bb[0]
        draw.text((cx - lw / 2, cur_y), line, font=f_title, fill=title_color)
        cur_y += _lh(f_title)
    cur_y += 3
    for line in s_lines:
        bb = f_sub.getbbox(line)
        lw = bb[2] - bb[0]
        draw.text((cx - lw / 2, cur_y), line, font=f_sub, fill=sub_color)
        cur_y += _lh(f_sub)


def generate_dependency_graph(out_path: Path) -> Path:
    """Render Weeks 1-10 project dependency network matching project_management.md §5.2."""
    W, H = 2200, 960
    img = Image.new("RGB", (W, H), "#FFFFFF")
    draw = ImageDraw.Draw(img)

    f_hdr = _load_font(True, 30)
    f_subhdr = _load_font(False, 19)
    f_phase = _load_font(True, 20)
    f_title = _load_font(True, 19)
    f_sub = _load_font(False, 16)
    f_legend = _load_font(False, 17)

    # Colors (strictly Deep Forest & Stone)
    C_PRIMARY = "#1B4332"
    C_ACCENT = "#9C4A2D"
    C_BODY = "#222624"
    C_MUTED = "#5A625D"
    C_ZEBRA = "#F2F5F3"
    C_BORDER = "#CED4CF"
    C_WHITE = "#FFFFFF"
    C_DONE_BG = "#E6EFEA"

    # Outer frame header
    draw.rectangle([0, 0, W, 86], fill=C_PRIMARY)
    draw.rectangle([0, 86, W, 92], fill=C_ACCENT)
    draw.text((44, 18), "StatIQ Capstone Dependency Network (Weeks 1–10  |  150 Total Hours)", font=f_hdr, fill=C_WHITE)
    draw.text((44, 54), "Aligned with YouTrack STATIQ-1..STATIQ-20  •  Critical Path highlighted in Terracotta (#9C4A2D)", font=f_subhdr, fill="#DCE5DF")

    # Phase swimlane containers
    lanes = [
        (36, 128, 360, 835, "Phase 1: PA1 (W1–W3, 45h)"),
        (396, 128, 704, 835, "Phase 2: PA2 (W4, 15h)"),
        (740, 128, 1084, 835, "Sprint 2 (W5–W6, 30h)"),
        (1120, 128, 1464, 835, "Sprint 3 (W7–W8, 30h)"),
        (1500, 128, 1910, 835, "Sprint 4 (W9–W10, 30h)"),
    ]
    for x0, y0, x1, y1, label in lanes:
        draw.rounded_rectangle([x0, y0, x1, y1], radius=14, fill=C_ZEBRA, outline=C_BORDER, width=2)
        draw.rounded_rectangle([x0, y0, x1, y0 + 44], radius=14, fill=C_WHITE, outline=C_BORDER, width=2)
        draw.rectangle([x0 + 2, y0 + 24, x1 - 2, y0 + 44], fill=C_WHITE)
        draw.line([(x0, y0 + 44), (x1, y0 + 44)], fill=C_ACCENT, width=2)
        bb = f_phase.getbbox(label)
        draw.text(((x0 + x1) / 2 - (bb[2] - bb[0]) / 2, y0 + 10), label, font=f_phase, fill=C_PRIMARY)

    # Nodes
    nodes = {}
    # Phase 1
    nodes["S1"] = (62, 210, 334, 326)
    _draw_node(draw, nodes["S1"], "STATIQ-1..5  (Done)", "Discovery & Reviews\n28 h  •  W1–W2",
               C_DONE_BG, C_PRIMARY, C_PRIMARY, C_BODY, f_title, f_sub)
    nodes["S6"] = (62, 382, 334, 498)
    _draw_node(draw, nodes["S6"], "STATIQ-6..8  (Done)", "SRS, Architecture, UX\n12 h  •  W2–W3",
               C_DONE_BG, C_PRIMARY, C_PRIMARY, C_BODY, f_title, f_sub)
    nodes["S9"] = (62, 554, 334, 670)
    _draw_node(draw, nodes["S9"], "STATIQ-9..11  (Done)", "Plan, Risks & Feedback\n5 h  •  W3",
               C_DONE_BG, C_PRIMARY, C_PRIMARY, C_BODY, f_title, f_sub)
    nodes["M1"] = (62, 720, 334, 808)
    _draw_node(draw, nodes["M1"], "M1: PA1 Baseline", "Git Tag: pa1  (Closed)",
               C_PRIMARY, C_ACCENT, C_WHITE, "#E6EFEA", f_title, f_sub, border_w=4)

    # Phase 2
    nodes["S12"] = (422, 326, 678, 496)
    _draw_node(draw, nodes["S12"], "STATIQ-12  (Done)", "Core PoC (PG16/ONNX)\nADRs, Standards, Risks\nPA2 Report  •  15 h",
               C_DONE_BG, C_ACCENT, C_PRIMARY, C_BODY, f_title, f_sub, border_w=4)
    nodes["M2"] = (422, 586, 678, 692)
    _draw_node(draw, nodes["M2"], "M2: PA2 Review", "Target Tag: pa2\nDeadline: 27 Dec 2026",
               C_PRIMARY, C_ACCENT, C_WHITE, "#E6EFEA", f_title, f_sub, border_w=4)

    # Sprint 2
    nodes["S13"] = (766, 260, 1058, 412)
    _draw_node(draw, nodes["S13"], "STATIQ-13  (15 h)", "PoC Baseline Done;\nW5: 85-op / 140pp Corpus\n& Ingestion Hardening",
               C_WHITE, C_ACCENT, C_PRIMARY, C_BODY, f_title, f_sub, border_w=3)
    nodes["S14"] = (766, 514, 1058, 676)
    _draw_node(draw, nodes["S14"], "STATIQ-14  (15 h)", "PoC Baseline Done;\nW6: RRF/Router Tuning &\nGemini 3.5 Lite Hardening",
               C_WHITE, C_ACCENT, C_PRIMARY, C_BODY, f_title, f_sub, border_w=3)

    # Sprint 3
    nodes["S15"] = (1146, 260, 1438, 412)
    _draw_node(draw, nodes["S15"], "STATIQ-15  (18 h)", "UI Prototype Done;\nW7–W8: Full MVP Polish,\nError States & E2E Tests",
               C_WHITE, C_PRIMARY, C_PRIMARY, C_BODY, f_title, f_sub, border_w=3)
    nodes["S16"] = (1146, 514, 1438, 676)
    _draw_node(draw, nodes["S16"], "STATIQ-16  (In Progress)", "250-Query + 50-OOD\nGround-Truth Dataset &\nSHA-256 Lock  •  12 h",
               "#FBF4F0", C_ACCENT, C_ACCENT, C_BODY, f_title, f_sub, border_w=4)

    # Sprint 4
    nodes["S17"] = (1526, 198, 1884, 326)
    _draw_node(draw, nodes["S17"], "STATIQ-17  (To Do  •  10 h)", "Empirical Benchmark vs.\nNaive Dense RAG (Bootstrap/McNemar)",
               C_WHITE, C_ACCENT, C_PRIMARY, C_BODY, f_title, f_sub, border_w=3)
    nodes["S18"] = (1526, 360, 1884, 488)
    _draw_node(draw, nodes["S18"], "STATIQ-18  (To Do  •  6 h)", "Gatling Load (C=10, p95 ≤ 95 ms),\nVisualVM Heap & JFR Zero-Pinning",
               C_WHITE, C_PRIMARY, C_PRIMARY, C_BODY, f_title, f_sub, border_w=3)
    nodes["S19"] = (1526, 522, 1884, 646)
    _draw_node(draw, nodes["S19"], "STATIQ-19  (To Do  •  8 h)", "Supervisor Reviews, Final\nThesis Write-Up & Defense Deck",
               C_WHITE, C_ACCENT, C_PRIMARY, C_BODY, f_title, f_sub, border_w=3)
    nodes["S20"] = (1526, 680, 1884, 804)
    _draw_node(draw, nodes["S20"], "STATIQ-20  (To Do  •  6 h)", "Multi-Container Docker Compose,\nClean-Env & SAST/Secret Audit",
               C_WHITE, C_PRIMARY, C_PRIMARY, C_BODY, f_title, f_sub, border_w=3)

    # Final Defense node on the right
    nodes["M3"] = (1944, 418, 2166, 578)
    _draw_node(draw, nodes["M3"], "M3:\nFinal Defense", "Week 10\nTag: final-defense\n150 h Complete",
               C_PRIMARY, C_ACCENT, C_WHITE, "#E6EFEA", f_title, f_sub, border_w=4)

    def right(k):
        x0, y0, x1, y1 = nodes[k]
        return (x1, (y0 + y1) / 2)

    def left(k):
        x0, y0, x1, y1 = nodes[k]
        return (x0, (y0 + y1) / 2)

    def top(k):
        x0, y0, x1, y1 = nodes[k]
        return ((x0 + x1) / 2, y0)

    def bottom(k):
        x0, y0, x1, y1 = nodes[k]
        return ((x0 + x1) / 2, y1)

    # Critical path arrows (Terracotta) & standard dependency arrows (Muted Stone)
    _draw_arrow(draw, bottom("S1"), top("S6"), C_ACCENT, 4)
    _draw_arrow(draw, bottom("S6"), top("S9"), C_ACCENT, 4)
    _draw_arrow(draw, bottom("S9"), top("M1"), C_ACCENT, 4)
    # M1 -> S12
    draw.line([(right("M1")[0], right("M1")[1]), (378, right("M1")[1]), (378, left("S12")[1])], fill=C_ACCENT, width=4)
    _draw_arrow(draw, (378, left("S12")[1]), left("S12"), C_ACCENT, 4)
    # S12 -> M2
    _draw_arrow(draw, bottom("S12"), top("M2"), C_ACCENT, 4)
    # M2 -> S13
    draw.line([right("M2"), (722, right("M2")[1]), (722, left("S13")[1])], fill=C_ACCENT, width=4)
    _draw_arrow(draw, (722, left("S13")[1]), left("S13"), C_ACCENT, 4)
    # S13 -> S14
    _draw_arrow(draw, bottom("S13"), top("S14"), C_ACCENT, 4)
    # S13 -> S16 (routed cleanly via middle gutter)
    draw.line([(right("S13")[0], right("S13")[1] + 24), (1100, right("S13")[1] + 24), (1100, left("S16")[1] - 24)], fill=C_MUTED, width=3)
    _draw_arrow(draw, (1100, left("S16")[1] - 24), (left("S16")[0], left("S16")[1] - 24), C_MUTED, 3)
    # S14 -> S15
    draw.line([(right("S14")[0], right("S14")[1] - 22), (1088, right("S14")[1] - 22), (1088, left("S15")[1] + 18)], fill=C_MUTED, width=3)
    _draw_arrow(draw, (1088, left("S15")[1] + 18), (left("S15")[0], left("S15")[1] + 18), C_MUTED, 3)
    # S14 -> S16 (critical)
    _draw_arrow(draw, right("S14"), left("S16"), C_ACCENT, 4)
    # S16 -> S17 (critical)
    draw.line([right("S16"), (1482, right("S16")[1]), (1482, left("S17")[1])], fill=C_ACCENT, width=4)
    _draw_arrow(draw, (1482, left("S17")[1]), left("S17"), C_ACCENT, 4)
    # S14 -> S18 (routed along lower corridor y=725)
    draw.line([(bottom("S14")[0], bottom("S14")[1]), (bottom("S14")[0], 735), (1492, 735), (1492, left("S18")[1])], fill=C_MUTED, width=3)
    _draw_arrow(draw, (1492, left("S18")[1]), left("S18"), C_MUTED, 3)
    # S15 -> S20 (routed cleanly via upper corridor to right gutter, simplified directly down x=1474)
    draw.line([(right("S15")[0], right("S15")[1] - 18), (1472, right("S15")[1] - 18), (1472, left("S20")[1])], fill=C_MUTED, width=3)
    _draw_arrow(draw, (1472, left("S20")[1]), left("S20"), C_MUTED, 3)
    # S17 -> S19 & S18 -> S19 & S17/S18 -> S20 via thin left vertical bus inside Sprint 4? Use right side!
    # Right side connectors from S17, S18 -> S19, S20 -> M3
    draw.line([(right("S17")[0], right("S17")[1]), (1922, right("S17")[1]), (1922, right("S19")[1] - 18)], fill=C_ACCENT, width=4)
    _draw_arrow(draw, (1922, right("S19")[1] - 18), (right("S19")[0], right("S19")[1] - 18), C_ACCENT, 4)
    draw.line([(right("S18")[0], right("S18")[1]), (1914, right("S18")[1]), (1914, right("S19")[1] + 18)], fill=C_MUTED, width=3)
    _draw_arrow(draw, (1914, right("S19")[1] + 18), (right("S19")[0], right("S19")[1] + 18), C_MUTED, 3)
    # S19 -> M3 (critical)
    draw.line([(right("S19")[0], right("S19")[1] - 32), (1932, right("S19")[1] - 32), (1932, left("M3")[1] - 16)], fill=C_ACCENT, width=4)
    _draw_arrow(draw, (1932, left("M3")[1] - 16), (left("M3")[0], left("M3")[1] - 16), C_ACCENT, 4)
    # S20 -> M3
    draw.line([(right("S20")[0], right("S20")[1]), (1932, right("S20")[1]), (1932, left("M3")[1] + 24)], fill=C_MUTED, width=3)
    _draw_arrow(draw, (1932, left("M3")[1] + 24), (left("M3")[0], left("M3")[1] + 24), C_MUTED, 3)

    # Legend bar
    ly = 876
    draw.rounded_rectangle([36, ly, W - 36, ly + 52], radius=10, fill=C_ZEBRA, outline=C_BORDER, width=2)
    # Swatches
    items = [
        (60, C_DONE_BG, C_PRIMARY, "Completed / PoC Baseline (STATIQ-1..15)"),
        (510, "#FBF4F0", C_ACCENT, "In Progress (STATIQ-16)"),
        (850, C_WHITE, C_PRIMARY, "To Do (STATIQ-17..20)"),
        (1170, C_PRIMARY, C_ACCENT, "Milestone Gate (Git Tag)"),
    ]
    for sx, sfill, sborder, stxt in items:
        draw.rounded_rectangle([sx, ly + 14, sx + 30, ly + 38], radius=4, fill=sfill, outline=sborder, width=3)
        draw.text((sx + 40, ly + 16), stxt, font=f_legend, fill=C_BODY)
    draw.line([(1520, ly + 26), (1568, ly + 26)], fill=C_ACCENT, width=4)
    draw.text((1578, ly + 16), "Critical Path", font=f_legend, fill=C_ACCENT)
    draw.line([(1740, ly + 26), (1788, ly + 26)], fill=C_MUTED, width=3)
    draw.text((1798, ly + 16), "Supporting Dependency", font=f_legend, fill=C_MUTED)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(str(out_path), format="PNG", optimize=True)
    return out_path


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
    tc_pr.append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>'))


def set_cell_margins(cell, top: int = 60, bottom: int = 60, left: int = 90, right: int = 90) -> None:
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
    tc_pr.append(parse_xml(f'<w:tcW {nsdecls("w")} w:w="{width_dxa}" w:type="dxa"/>'))


def set_cell_borders(cell, **sides: tuple[str, str, str]) -> None:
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
    p_pr.append(
        parse_xml(
            f'<w:pBdr {nsdecls("w")}>'
            f'<w:bottom w:val="single" w:sz="{sz}" w:space="{space}" w:color="{hex_color}"/>'
            f'</w:pBdr>'
        )
    )


def set_paragraph_top_border(paragraph, hex_color: str = HEX_BORDER, sz: str = "4", space: str = "4") -> None:
    p_pr = paragraph._p.get_or_add_pPr()
    for existing in p_pr.findall(qn("w:pBdr")):
        p_pr.remove(existing)
    p_pr.append(
        parse_xml(
            f'<w:pBdr {nsdecls("w")}>'
            f'<w:top w:val="single" w:sz="{sz}" w:space="{space}" w:color="{hex_color}"/>'
            f'</w:pBdr>'
        )
    )


def add_field_run(paragraph, field_instr: str, font_size: float = 8.2, color: RGBColor = RGB_MUTED) -> None:
    r_begin = paragraph.add_run()
    r_begin.font.name = FONT_BODY
    r_begin.font.size = Pt(font_size)
    r_begin.font.color.rgb = color
    fb = OxmlElement("w:fldChar")
    fb.set(qn("w:fldCharType"), "begin")
    r_begin._r.append(fb)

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
    fs = OxmlElement("w:fldChar")
    fs.set(qn("w:fldCharType"), "separate")
    r_sep._r.append(fs)

    r_val = paragraph.add_run("1")
    r_val.font.name = FONT_BODY
    r_val.font.size = Pt(font_size)
    r_val.font.color.rgb = color

    r_end = paragraph.add_run()
    r_end.font.name = FONT_BODY
    r_end.font.size = Pt(font_size)
    r_end.font.color.rgb = color
    fe = OxmlElement("w:fldChar")
    fe.set(qn("w:fldCharType"), "end")
    r_end._r.append(fe)


def configure_header_footer(section, usable_width_mm: float, first_page_blank: bool = False) -> None:
    section.different_first_page_header_footer = first_page_blank

    header = section.header
    header.is_linked_to_previous = False
    hp = header.paragraphs[0]
    hp.text = ""
    hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    hp.paragraph_format.space_before = Pt(0)
    hp.paragraph_format.space_after = Pt(3)
    set_paragraph_bottom_border(hp, HEX_BORDER, sz="4", space="3")
    hr = hp.add_run("StatIQ \u2014 PA2 Project Plan, Requirements and Design")
    hr.font.name = FONT_BODY
    hr.font.size = Pt(8.2)
    hr.font.color.rgb = RGB_MUTED

    footer = section.footer
    footer.is_linked_to_previous = False
    fp = footer.paragraphs[0]
    fp.text = ""
    fp.paragraph_format.space_before = Pt(3)
    fp.paragraph_format.space_after = Pt(0)
    fp.paragraph_format.tab_stops.clear_all()
    fp.paragraph_format.tab_stops.add_tab_stop(Mm(usable_width_mm), WD_TAB_ALIGNMENT.RIGHT)
    set_paragraph_top_border(fp, HEX_BORDER, sz="4", space="3")

    fr_left = fp.add_run("Astana IT University \u2022 Capstone Project CP 2026 (6B06102 Software Engineering)\tPage ")
    fr_left.font.name = FONT_BODY
    fr_left.font.size = Pt(8.2)
    fr_left.font.color.rgb = RGB_MUTED
    add_field_run(fp, "PAGE", 8.2, RGB_MUTED)
    fr_mid = fp.add_run(" of ")
    fr_mid.font.name = FONT_BODY
    fr_mid.font.size = Pt(8.2)
    fr_mid.font.color.rgb = RGB_MUTED
    add_field_run(fp, "NUMPAGES", 8.2, RGB_MUTED)


def configure_styles(doc: Document) -> None:
    settings = doc.settings.element
    if settings.find(qn("w:updateFields")) is None:
        settings.append(parse_xml(f'<w:updateFields {nsdecls("w")} w:val="true"/>'))

    normal = doc.styles["Normal"]
    normal.font.name = FONT_BODY
    normal.font.size = Pt(9.6)
    normal.font.color.rgb = RGB_BODY
    normal.paragraph_format.line_spacing = 1.14
    normal.paragraph_format.space_before = Pt(0)
    normal.paragraph_format.space_after = Pt(3.5)
    strip_theme_colors(normal._element)

    for sname, sz, bold, col, sb, sa in (
        ("Heading 1", 14.5, True, RGB_PRIMARY, 12, 5),
        ("Heading 2", 11.4, True, RGB_PRIMARY, 9, 3),
        ("Heading 3", 10.0, True, RGB_ACCENT, 6, 2),
    ):
        st = doc.styles[sname]
        st.font.name = FONT_BODY
        st.font.size = Pt(sz)
        st.font.bold = bold
        st.font.color.rgb = col
        st.paragraph_format.space_before = Pt(sb)
        st.paragraph_format.space_after = Pt(sa)
        st.paragraph_format.keep_with_next = True
        strip_theme_colors(st._element)

    # Neutralize any default blue colors across all built-in styles
    for style in doc.styles:
        strip_theme_colors(style._element)
        for col in style._element.xpath(".//w:color"):
            val = (col.get(qn("w:val")) or "").upper()
            if val in FORBIDDEN_BLUE_HEX:
                col.set(qn("w:val"), HEX_BODY if style.name == "Hyperlink" else HEX_PRIMARY)

    # Explicitly force TOC 1, TOC 2, Hyperlink, FollowedHyperlink into Deep Forest & Stone
    for sname, s_type, sz, is_bold, col in (
        ("TOC 1", WD_STYLE_TYPE.PARAGRAPH, 9.8, True, RGB_PRIMARY),
        ("TOC 2", WD_STYLE_TYPE.PARAGRAPH, 9.2, False, RGB_BODY),
        ("Hyperlink", WD_STYLE_TYPE.CHARACTER, 9.2, False, RGB_BODY),
        ("FollowedHyperlink", WD_STYLE_TYPE.CHARACTER, 9.2, False, RGB_MUTED),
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
    base_size: float = 9.6,
    base_color: RGBColor = RGB_BODY,
) -> None:
    for seg in segments:
        if isinstance(seg, str):
            text, tag = seg, ""
        else:
            text, tag = seg
        run = paragraph.add_run(text)
        tags = set(tag.split("+")) if tag else set()
        run.font.name = FONT_MONO if "c" in tags else FONT_BODY
        run.font.size = Pt(max(base_size - 0.6, 6.8) if "c" in tags else base_size)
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
    space_after: float = 3.5,
    space_before: float = 0.0,
    align: WD_ALIGN_PARAGRAPH = WD_ALIGN_PARAGRAPH.LEFT,
    size: float = 9.6,
    color: RGBColor = RGB_BODY,
):
    p = doc.add_paragraph()
    p.alignment = align
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.14
    add_rich_runs(p, [segments] if isinstance(segments, str) else segments, base_size=size, base_color=color)
    return p


def add_bullet(doc: Document, segments: Sequence[str | tuple[str, str]], level: int = 0, size: float = 9.3) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Mm(5.5 + level * 4.5)
    p.paragraph_format.first_line_indent = Mm(-3.5)
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(2.2)
    p.paragraph_format.line_spacing = 1.12
    rb = p.add_run("\u2022  " if level == 0 else "\u2013  ")
    rb.font.name = FONT_BODY
    rb.font.size = Pt(size)
    rb.bold = True
    rb.font.color.rgb = RGB_ACCENT if level == 0 else RGB_PRIMARY
    add_rich_runs(p, segments, base_size=size, base_color=RGB_BODY)


def add_h1(doc: Document, text: str, page_break: bool = False) -> None:
    if page_break:
        doc.add_page_break()
    p = doc.add_heading(text, level=1)
    p.paragraph_format.space_before = Pt(4 if page_break else 11)
    p.paragraph_format.space_after = Pt(5)
    p.paragraph_format.keep_with_next = True
    for r in p.runs:
        r.font.name = FONT_BODY
        r.font.size = Pt(14.5)
        r.bold = True
        r.font.color.rgb = RGB_PRIMARY
    set_paragraph_bottom_border(p, HEX_ACCENT, sz="8", space="4")


def add_h2(doc: Document, text: str) -> None:
    p = doc.add_heading(text, level=2)
    p.paragraph_format.space_before = Pt(8.5)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    for r in p.runs:
        r.font.name = FONT_BODY
        r.font.size = Pt(11.4)
        r.bold = True
        r.font.color.rgb = RGB_PRIMARY


def add_h3(doc: Document, text: str) -> None:
    p = doc.add_heading(text, level=3)
    p.paragraph_format.space_before = Pt(5.5)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.keep_with_next = True
    for r in p.runs:
        r.font.name = FONT_BODY
        r.font.size = Pt(9.8)
        r.bold = True
        r.font.color.rgb = RGB_ACCENT


def add_table_caption(doc: Document, label: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(5)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(label)
    r.font.name = FONT_BODY
    r.font.size = Pt(8.7)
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
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    width_dxa = mm_to_dxa(usable_width_mm)

    tbl_pr = tbl._tbl.tblPr
    tbl_pr.append(parse_xml(f'<w:tblLayout {nsdecls("w")} w:type="fixed"/>'))
    for ex in tbl_pr.findall(qn("w:tblW")):
        tbl_pr.remove(ex)
    tbl_pr.append(parse_xml(f'<w:tblW {nsdecls("w")} w:w="{width_dxa}" w:type="dxa"/>'))

    tbl_grid = tbl._tbl.tblGrid
    if tbl_grid is not None:
        for ch in list(tbl_grid):
            tbl_grid.remove(ch)
        gc = OxmlElement("w:gridCol")
        gc.set(qn("w:w"), str(width_dxa))
        tbl_grid.append(gc)

    row = tbl.rows[0]
    row._tr.get_or_add_trPr().append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))
    cell = row.cells[0]
    set_cell_width_dxa(cell, width_dxa)
    set_cell_shading(cell, HEX_ZEBRA)
    set_cell_margins(cell, top=85, bottom=85, left=145, right=130)
    set_cell_borders(
        cell,
        left=("single", "24", border_hex),
        top=("single", "4", HEX_BORDER),
        right=("single", "4", HEX_BORDER),
        bottom=("single", "4", HEX_BORDER),
    )

    p0 = cell.paragraphs[0]
    p0.paragraph_format.space_before = Pt(0)
    p0.paragraph_format.space_after = Pt(2.5)
    p0.paragraph_format.line_spacing = 1.13
    rt = p0.add_run(title)
    rt.font.name = FONT_BODY
    rt.font.size = Pt(9.5)
    rt.bold = True
    rt.font.color.rgb = RGB_PRIMARY if border_hex == HEX_PRIMARY else RGB_ACCENT

    for idx, segs in enumerate(body_paragraphs):
        p = cell.add_paragraph()
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0 if idx == len(body_paragraphs) - 1 else 2.5)
        p.paragraph_format.line_spacing = 1.13
        add_rich_runs(p, segs, base_size=9.0, base_color=RGB_BODY)

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(3)


def add_code_block(
    doc: Document,
    title: str,
    code_text: str,
    usable_width_mm: float = PORTRAIT_USABLE_MM,
    font_size: float = 7.4,
) -> None:
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    width_dxa = mm_to_dxa(usable_width_mm)

    tbl_pr = tbl._tbl.tblPr
    tbl_pr.append(parse_xml(f'<w:tblLayout {nsdecls("w")} w:type="fixed"/>'))
    for ex in tbl_pr.findall(qn("w:tblW")):
        tbl_pr.remove(ex)
    tbl_pr.append(parse_xml(f'<w:tblW {nsdecls("w")} w:w="{width_dxa}" w:type="dxa"/>'))

    tbl_grid = tbl._tbl.tblGrid
    if tbl_grid is not None:
        for ch in list(tbl_grid):
            tbl_grid.remove(ch)
        gc = OxmlElement("w:gridCol")
        gc.set(qn("w:w"), str(width_dxa))
        tbl_grid.append(gc)

    row = tbl.rows[0]
    row._tr.get_or_add_trPr().append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))
    cell = row.cells[0]
    set_cell_width_dxa(cell, width_dxa)
    set_cell_shading(cell, HEX_CODE_BG)
    set_cell_margins(cell, top=65, bottom=65, left=120, right=110)
    set_cell_borders(
        cell,
        left=("single", "12", HEX_PRIMARY),
        top=("single", "4", HEX_BORDER),
        right=("single", "4", HEX_BORDER),
        bottom=("single", "4", HEX_BORDER),
    )

    p0 = cell.paragraphs[0]
    p0.paragraph_format.space_before = Pt(0)
    p0.paragraph_format.space_after = Pt(2)
    rt = p0.add_run(title)
    rt.font.name = FONT_BODY
    rt.font.size = Pt(8.1)
    rt.bold = True
    rt.font.color.rgb = RGB_PRIMARY

    for idx, line in enumerate(code_text.splitlines()):
        p = cell.add_paragraph()
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0 if idx == len(code_text.splitlines()) - 1 else 0.5)
        p.paragraph_format.line_spacing = 1.06
        r = p.add_run(line if line else " ")
        r.font.name = FONT_MONO
        r.font.size = Pt(font_size)
        r.font.color.rgb = RGB_BODY

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(3)


def add_styled_table(
    doc: Document,
    headers: Sequence[str],
    rows: Sequence[Sequence[str | Sequence[str | tuple[str, str]]]],
    col_widths_mm: Sequence[float],
    font_size: float = 8.1,
    header_size: float = 8.3,
    cell_pad: tuple[int, int, int, int] = (52, 52, 82, 82),
    center_cols: Iterable[int] = (),
    right_cols: Iterable[int] = (),
) -> None:
    center_set = set(center_cols)
    right_set = set(right_cols)
    col_dxas = [mm_to_dxa(w) for w in col_widths_mm]
    total_dxa = sum(col_dxas)

    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False

    tbl_pr = tbl._tbl.tblPr
    tbl_pr.append(parse_xml(f'<w:tblLayout {nsdecls("w")} w:type="fixed"/>'))
    for ex in tbl_pr.findall(qn("w:tblW")):
        tbl_pr.remove(ex)
    tbl_pr.append(parse_xml(f'<w:tblW {nsdecls("w")} w:w="{total_dxa}" w:type="dxa"/>'))

    tbl_grid = tbl._tbl.tblGrid
    if tbl_grid is not None:
        for ch in list(tbl_grid):
            tbl_grid.remove(ch)
        for w_dxa in col_dxas:
            gc = OxmlElement("w:gridCol")
            gc.set(qn("w:w"), str(w_dxa))
            tbl_grid.append(gc)

    top_p, bot_p, left_p, right_p = cell_pad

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
        if c_idx in center_set:
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        elif c_idx in right_set:
            p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        else:
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.08
        r = p.add_run(h_text)
        r.font.name = FONT_BODY
        r.font.size = Pt(header_size)
        r.bold = True
        r.font.color.rgb = RGB_WHITE

    for r_idx, row_data in enumerate(rows):
        row = tbl.rows[r_idx + 1]
        row._tr.get_or_add_trPr().append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))
        is_total = (
            r_idx == len(rows) - 1
            and isinstance(row_data[0], str)
            and (row_data[0].startswith("Total") or row_data[0].startswith("Aggregate"))
        )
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
            if c_idx in center_set:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            elif c_idx in right_set:
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            else:
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.11
            if isinstance(val, str):
                tag = "b+primary" if (is_total or c_idx == 0) else ""
                add_rich_runs(p, [(val, tag)], base_size=font_size, base_color=RGB_BODY)
            else:
                add_rich_runs(p, val, base_size=font_size, base_color=RGB_BODY)

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(3)


def add_figure(
    doc: Document,
    image_rel_or_abs: str | Path,
    caption: str,
    max_width_in: float = 6.5,
    max_height_in: float = 5.4,
) -> None:
    img_path = Path(image_rel_or_abs)
    if not img_path.is_absolute():
        img_path = ROOT_DIR / img_path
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
    p_img.paragraph_format.space_before = Pt(5)
    p_img.paragraph_format.space_after = Pt(2)
    p_img.paragraph_format.keep_with_next = True
    p_img.add_run().add_picture(str(img_path), width=Inches(width_in))

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_before = Pt(0)
    p_cap.paragraph_format.space_after = Pt(6)
    rc = p_cap.add_run(caption)
    rc.font.name = FONT_BODY
    rc.font.size = Pt(8.6)
    rc.italic = True
    rc.font.color.rgb = RGB_MUTED


def add_diagram_block(
    doc: Document,
    title: str,
    source_path: str,
    png_path: str,
    caption: str,
    purpose: str,
    elements: str,
    alternatives: str,
    implementation: str,
    max_width_in: float = 6.3,
    max_height_in: float = 5.0,
) -> None:
    add_h2(doc, title)
    add_p(
        doc,
        [("Editable Source: ", "b+muted"), (source_path, "c+muted"), ("   |   Export: ", "b+muted"), (png_path, "c+muted")],
        size=8.3, space_after=2.0,
    )
    add_figure(doc, png_path, caption, max_width_in=max_width_in, max_height_in=max_height_in)
    add_styled_table(
        doc,
        ["Mandatory PA2 Dimension", "Specification"],
        [
            ["Purpose", purpose],
            ["Elements", elements],
            ["Alternatives Considered", alternatives],
            ["Link to Implementation", implementation],
        ],
        [44.0, 130.0],
        font_size=8.1,
        header_size=8.2,
        cell_pad=(45, 45, 78, 78),
    )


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
    bp.paragraph_format.space_after = Pt(0)
    br = bp.add_run("ASTANA IT UNIVERSITY  \u2022  SCHOOL OF SOFTWARE ENGINEERING")
    br.font.name = FONT_BODY
    br.font.size = Pt(9.5)
    br.bold = True
    br.font.color.rgb = RGB_WHITE

    add_p(doc, "", space_after=16)
    add_p(doc, [("Capstone Project (CP 2026), 6B06102 Software Engineering", "b+muted")], space_after=4, size=11.0)
    p_badge = add_p(
        doc,
        [("PA2. PROJECT PLAN, REQUIREMENTS AND DESIGN  |  TARGET WEEK 4 / MIDTERM REVIEW (30 POINTS)", "b+accent")],
        space_after=16,
        size=9.8,
    )
    set_paragraph_bottom_border(p_badge, HEX_ACCENT, sz="8", space="6")

    add_p(
        doc,
        [(
            "StatIQ \u2014 Hybrid Knowledge Discovery and Role-Adaptive RAG Platform for "
            "Heterogeneous Enterprise Documentation and OpenAPI Contracts",
            "b+primary",
        )],
        space_before=10,
        space_after=10,
        size=20.0,
    )
    add_p(
        doc,
        [(
            "Comprehensive Design Review & Project Plan Report covering SRS, Product Backlog & RTM, "
            "ISO/IEC/IEEE 29148 & 42010 Standards Check, 7 Architectural Diagrams, 4 ADRs, "
            "Verified Core PoC (41/41 Automated Tests), Clickable UI Prototype, Evaluation Protocol, "
            "150-Hour Sprint Plan, Quantitative/Financial Risk Register, and Traceable PM Evidence.",
            "i+muted",
        )],
        space_after=22,
        size=10.0,
    )

    meta_rows = [
        ("Course & Program", "Capstone Project (CP 2026), 6B06102 Software Engineering"),
        ("Assessment", "PA2. Project Plan, Requirements and Design (Target Week 4 / Midterm Review, 30 points)"),
        ("Project Title", "StatIQ \u2014 Hybrid Knowledge Discovery and Role-Adaptive RAG Platform"),
        ("Student / Author", "Aldiyar Khassenov (Individual Project)"),
        ("Academic Supervisor", "Islam Omirzak (Senior Lecturer / PhD Candidate, M.Sc.Ed in CS)"),
        ("Submission Date / Deadline", "27 December 2026, 23:59"),
        ("Repository URL", "https://github.com/AldiyarMaget/StatiQ-Diploma"),
        ("Git Branch / Target Tag", "capstone/pa2  |  Target Git Tag: pa2"),
        ("Issue Tracker (YouTrack)", "https://aldiyar.youtrack.cloud/projects/STATIQ (STATIQ-1..STATIQ-20)"),
        ("PoC Verification Baseline", "37/37 Backend + 4/4 Frontend = 41/41 Automated Tests Passed (PG 16.16 / Docker)"),
    ]
    tbl = doc.add_table(rows=len(meta_rows), cols=2)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    tbl._tbl.tblPr.append(parse_xml(f'<w:tblLayout {nsdecls("w")} w:type="fixed"/>'))
    w1, w2 = mm_to_dxa(52.0), mm_to_dxa(PORTRAIT_USABLE_MM - 52.0)
    tbl_grid = tbl._tbl.tblGrid
    if tbl_grid is not None:
        for ch in list(tbl_grid):
            tbl_grid.remove(ch)
        for wx in (w1, w2):
            gc = OxmlElement("w:gridCol")
            gc.set(qn("w:w"), str(wx))
            tbl_grid.append(gc)

    for idx, (k, v) in enumerate(meta_rows):
        row = tbl.rows[idx]
        row._tr.get_or_add_trPr().append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))
        c0, c1 = row.cells[0], row.cells[1]
        set_cell_width_dxa(c0, w1)
        set_cell_width_dxa(c1, w2)
        bg = HEX_ZEBRA if idx % 2 == 0 else HEX_WHITE
        set_cell_shading(c0, bg)
        set_cell_shading(c1, bg)
        set_cell_margins(c0, top=68, bottom=68, left=110, right=75)
        set_cell_margins(c1, top=68, bottom=68, left=95, right=95)
        set_cell_borders(c0, left=("single", "20", HEX_PRIMARY), top=("single", "4", HEX_BORDER),
                         bottom=("single", "4", HEX_BORDER), right=("single", "4", HEX_BORDER))
        set_cell_borders(c1, top=("single", "4", HEX_BORDER), bottom=("single", "4", HEX_BORDER),
                         right=("single", "4", HEX_BORDER))
        p0 = c0.paragraphs[0]
        p0.paragraph_format.space_after = Pt(0)
        add_rich_runs(p0, [(k, "b+primary")], base_size=9.1)
        p1 = c1.paragraphs[0]
        p1.paragraph_format.space_after = Pt(0)
        tag = "c" if k in {"Repository URL", "Git Branch / Target Tag", "Issue Tracker (YouTrack)"} else ""
        add_rich_runs(p1, [(v, tag)], base_size=9.1)

    add_p(doc, "", space_after=18)
    # Key metric strip
    add_styled_table(
        doc,
        ["Total Budget", "Automated Tests", "Architecture Views", "Accepted ADRs", "Portfolio EMV"],
        [["150 hours (10 wks)", "41 / 41 passed", "7 Diagrams + .mmd", "4 ADRs (ADR-01..04)", "$287.50 (143,750 KZT)"]],
        [34.8] * 5,
        font_size=8.6, header_size=8.2, cell_pad=(55, 55, 55, 55),
        center_cols=[0, 1, 2, 3, 4],
    )

    add_p(doc, "", space_after=12)
    add_p(doc, [("Astana, Kazakhstan  \u2022  December 2026", "b+muted")],
          align=WD_ALIGN_PARAGRAPH.CENTER, space_after=0, size=9.8)
    doc.add_page_break()


def build_toc_page(doc: Document) -> None:
    p_title = doc.add_paragraph()
    p_title.paragraph_format.space_before = Pt(2)
    p_title.paragraph_format.space_after = Pt(6)
    p_title.paragraph_format.keep_with_next = True
    r = p_title.add_run("Table of Contents")
    r.font.name = FONT_BODY
    r.font.size = Pt(14.5)
    r.bold = True
    r.font.color.rgb = RGB_PRIMARY
    set_paragraph_bottom_border(p_title, HEX_ACCENT, sz="8", space="4")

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
    r4 = p_toc.add_run("Table of Contents is updated automatically by Microsoft Word.")
    r4.font.name = FONT_BODY
    r4.font.size = Pt(9.2)
    r4.font.color.rgb = RGB_MUTED
    r5 = p_toc.add_run()
    r5._r.append(parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="end"/>'))

    add_table_caption(doc, "Table 0.1: PA2 Report Structure and Authoritative Repository Traceability")
    toc_map = [
        ("Section 1", "Requirements Specification (SRS), Product Backlog & RTM", "docs/requirements.md", "FR-01..10, NFR-01..06"),
        ("Section 2", "Standards Check (ISO/IEC/IEEE 29148 & 42010)", "docs/standards_check.md", "Selective Applicability"),
        ("Section 3", "Architecture & Structural Diagrams (7 PNG + 4 Blocks Each)", "docs/architecture.md, diagrams/", "ISO 42010 Views"),
        ("Section 4", "Architecture Decision Records (ADR-01..ADR-04)", "docs/adr/ADR-01..04-*.md", "Trade-Off Rationale"),
        ("Section 5", "Proof of Concept (PoC) & Automated Tests (41/41 Passed)", "docs/poc_report.md", "Docker / PG 16.16"),
        ("Section 6", "UX / Clickable Prototype & API Examples (Figures 1–3)", "docs/prototype_ux.md, docs/assets/", "Midterm Week 4"),
        ("Section 7", "Verification, Evaluation Plan & Research Protocol", "docs/verification_plan.md", "Locked Pre-Experiment"),
        ("Section 8", "Project Plan, Effort (150 h) & Sprint Plan (W5–W10)", "docs/project_management.md", "Figure 4 Dep. Graph"),
        ("Section 9", "Quantitative & Financial Risk Register (7 Fields, EMV)", "docs/project_management.md", "Landscape Matrix"),
        ("Section 10", "Project Management Evidence (STATIQ-1..20 & Board)", "docs/project_management.md, assets/", "Figure 5 YouTrack"),
        ("Section 11", "AI Use Statement & Key Prompts Archive", "README.md, docs/ai-log.md", "Assistive Only"),
        ("Section 12", "References (IEEE Style, 17 Sources + System Docs)", "literature_review.md, standards_check.md", "[1]..[17] Verified"),
    ]
    add_styled_table(
        doc,
        ["Report Section", "Scope & Key Content", "Repository Source(s)", "PA2 Focus"],
        toc_map,
        [23.0, 72.0, 48.0, 31.0],
        font_size=7.9,
        cell_pad=(42, 42, 68, 68),
    )


# ---------------------------------------------------------------------------
# Section 1: SRS, Product Backlog & RTM
# ---------------------------------------------------------------------------
def build_section_1(doc: Document) -> None:
    add_h1(doc, "1. Requirements Specification (SRS), Product Backlog & RTM", page_break=True)

    add_h2(doc, "1.1 Purpose, Scope Boundaries & Prioritization Framework")
    add_p(
        doc,
        "This section consolidates the complete functional and non-functional requirements specification "
        "for the StatIQ platform — an enterprise-grade Retrieval-Augmented Generation (RAG) system with "
        "hybrid semantic routing designed for heterogeneous corporate regulations and OpenAPI 3.0 service contracts.",
    )
    add_table_caption(doc, "Table 1.1: System Scope Boundaries (In-Scope MVP vs. Out-of-Scope / Target Extensions)")
    add_styled_table(
        doc,
        ["Boundary Category", "Key Capabilities & Technical Constraints"],
        [
            ["In-Scope (MVP Deliverables)",
             "Automated startup ingestion (ApplicationRunner scanning ./documents) and AST parsing of OpenAPI 3.0 "
             "(JSON/YAML) and Markdown documentation; unified PostgreSQL 16 + pgvector storage (relational metadata, "
             "lexical tsvectors, 384D HNSW embeddings); pre-retrieval semantic intent routing with keyword guards; "
             "hybrid sparse-dense RRF retrieval; synchronous JSON POST /api/chat with deterministic "
             "[INSUFFICIENT_CONTEXT] refusal and source citations; dual-persona formatting (User vs. Analyst); "
             "automated Mermaid validation + client-side SVG rendering; Docker Compose deployment configuration."],
            ["Out-of-Scope / Target Extensions",
             "Post-MVP Target Extensions: Server-Sent Events (SSE) token streaming and on-demand multipart file ingestion "
             "(POST /api/ingest). Excluded from diploma scope: non-searchable scanned PDFs / OCR layout reconstruction, "
             "audio/video media streams, multi-region distributed database clustering, and direct write-back or mutating "
             "transaction execution into external production APIs (strictly read-only knowledge discovery)."],
        ],
        [44.0, 130.0],
        font_size=8.1,
    )

    add_p(
        doc,
        [("MoSCoW Prioritization: ", "b+primary"),
         ("Must Have (M) ", "b"), "\u2014 mandatory baseline verified at defense gates;  ",
         ("Should Have (S) ", "b"), "\u2014 critical enterprise reliability capabilities;  ",
         ("Could Have (C) ", "b"), "\u2014 optional enhancements if schedule permits;  ",
         ("Won\u2019t Have (W) ", "b"), "\u2014 explicitly excluded non-goals."],
        size=8.9,
    )
    add_h2(doc, "1.2 User Roles & Operating Personas")
    add_bullet(doc, [("General Operational User (User Mode): ", "b+primary"),
                     "Business methodology specialists, registry operators, and support staff requiring structured procedural guidance, "
                     "step-by-step instructions, business definitions, and visual workflow graphs. Raw JSON schemas and transport headers are abstracted away."])
    add_bullet(doc, [("Technical Integration Analyst (Analyst Mode): ", "b+primary"),
                     "System analysts, backend engineers, and integration specialists requiring exact REST endpoint signatures, path parameters, "
                     "data types, nested request/response JSON schemas, and error code mappings."])

    add_h2(doc, "1.3 Functional Requirements (FR-01..FR-10)")
    add_table_caption(doc, "Table 1.2: Functional Requirements Specification Summary (docs/requirements.md §3)")
    fr_rows = [
        ["FR-01", "Two-Pass OpenAPI AST Parsing & Cycle Detection", "Must (M)",
         "Pass 1 streams components/schemas; Pass 2 isolates each HTTP operation (Method+Path). Recursive $ref cycles terminate with {\"$ref_cycle\": \"path/to/target\"}; non-cyclic depth resolved up to 10. Zero StackOverflowError."],
        ["FR-02", "Two-Tier Structural Markdown Ingestion", "Must (M)",
         "Header-boundary splitting (levels H1–H3) evaluated via E5-Small-v2 WordPiece tokenizer. Sections > 450 tokens use recursive 400-token window / 50-token overlap. 100% child chunks retain breadcrumb hierarchy."],
        ["FR-03", "Pre-Retrieval Intent Routing & Disambiguation", "Must (M)",
         "Classifies queries into API_REQUEST, ROLES_AND_ACCESS, PROCESS_GUIDELINE, or METHODOLOGY_REGULATION via in-memory cosine similarity + keyword guards. Multi-domain keyword collisions defer to cosine winner. ≥ 90% accuracy (N = 200)."],
        ["FR-04", "Hybrid Sparse-Dense Retrieval Execution", "Must (M)",
         "Parallel PostgreSQL tsvector GIN lexical search and pgvector 384D HNSW cosine search fused via RRF(d) = ∑ 1 / (60 + r(d)) with domain penalties. 100% Top-3 recall on 50 unique alphanumeric tokens; MRR ≥ 0.85."],
        ["FR-05", "Grounded Generation & Deterministic Refusal", "Must (M)",
         "Synthesizes strictly from retrieved chunks with exact citations (filename, section, endpoint). Returns [INSUFFICIENT_CONTEXT] on ≥ 95% of 50 OOD prompts (gemini-3.5-flash-lite, thinking_level=MINIMAL + frozen system_instruction; temp=0.0 on Anthropic fallback)."],
        ["FR-06", "Dual-Role Adaptive Output Formatting", "Must (M)",
         "User mode returns prose, steps, and Mermaid diagrams with zero raw multi-line JSON objects; Analyst mode returns HTTP methods, URLs, parameter types, JSON schemas, and status codes (verified across 30 paired prompts)."],
        ["FR-07", "Interactive Workflow & State Diagram Rendering", "Should (S)",
         "Generates Mermaid.js syntax (graph TD / sequenceDiagram / stateDiagram-v2) for multi-step lifecycles, validated server-side by MermaidPostProcessor and compiled to SVG client-side with graceful code fallback."],
        ["FR-08", "Multi-Provider LLM Fallback Orchestration", "Should (S)",
         "Primary Google gemini-3.5-flash-lite (thinking_level=MINIMAL, frozen system_instruction). On HTTP 429/503 or 6000 ms timeout, exponential backoff retry + failover to Anthropic Claude 3.5 Sonnet (temp=0.0), returning sync JSON."],
        ["FR-09", "Semantic Query Result Caching", "Could (C)",
         "Optional Redis/local cache matching query vectors at similarity ≥ 0.96 to cut repeat latency below 10 ms and reduce API spend. Deferred post-MVP."],
        ["FR-10", "Automated Synthetic Evaluation Query Generation", "Could (C)",
         "Optional offline generation of ≥ 100 grounded synthetic QA pairs with verified citations. Deferred post-MVP."],
    ]
    add_styled_table(
        doc,
        ["ID", "Requirement Title", "Priority", "Functional Scope & Quantitative Acceptance Criterion"],
        fr_rows,
        [15.0, 46.0, 17.0, 96.0],
        font_size=7.8,
        center_cols=[0, 2],
        cell_pad=(42, 42, 65, 65),
    )

    add_h2(doc, "1.4 Non-Functional Requirements (NFR-01..NFR-06)")
    add_table_caption(doc, "Table 1.3: Non-Functional Requirements Specification Summary (docs/requirements.md §4)")
    nfr_rows = [
        ["NFR-01", "Retrieval Latency SLA under Concurrency", "Must (M)",
         "Reference node: 4 vCPU (x86_64, AVX2), 8 GB RAM, NVMe SSD. At C = 10 post-50 warm-up: ONNX + routing ≤ 25 ms, PG RRF ≤ 35 ms, app/prompt ≤ 35 ms, total pre-generation p95 ≤ 95 ms (Gatling, 500 requests)."],
        ["NFR-02", "Data Co-Location & ACID Consistency", "Must (M)",
         "Chunks, relational metadata, tsvector GIN, and HNSW vector embeddings reside in one ACID PostgreSQL 16 database. 0% drift across crash restarts / re-ingestion."],
        ["NFR-03", "CPU Compute Footprint & Memory Bounding", "Must (M)",
         "Peak ingestion heap ≤ 1500 MB (50,000-line OpenAPI contract via Jackson two-pass streaming); idle JVM ≤ 512 MB. VisualVM / Micrometer verified."],
        ["NFR-04", "Concurrency & Virtual Thread Pinning Prevention", "Must (M)",
         "Java 21 Virtual Threads enabled; JNI ONNX calls strictly isolated in FixedThreadPool sized to physical CPU cores. Zero jdk.VirtualThreadPinned JFR events under load."],
        ["NFR-05", "Enterprise Security & Secret Sanitization", "Must (M)",
         "In-process embeddings (no raw corpus sent externally before routing); TLS 1.3 outbound LLM calls; 100% secrets injected via env vars; zero leaked keys in Git history (SAST + git-secrets)."],
        ["NFR-06", "OpenAPI Specification Compatibility", "Should (S)",
         "100% parsing success across valid Swagger 2.0 and OpenAPI 3.0.3 JSON and YAML contracts via SwaggerSplitter."],
    ]
    add_styled_table(
        doc,
        ["ID", "Quality Attribute / Requirement", "Priority", "Quantifiable Threshold & Verification Method"],
        nfr_rows,
        [16.0, 48.0, 17.0, 93.0],
        font_size=7.9,
        center_cols=[0, 2],
        cell_pad=(42, 42, 65, 65),
    )

    # ---- LANDSCAPE SECTION FOR WIDE MATRICES (Backlog, RTM, Verification Mapping) ----
    add_landscape_section(doc)

    add_h2(doc, "1.5 Prioritized Product Backlog (MoSCoW & Week 4 Baseline — 150 Hours)")
    add_table_caption(doc, "Table 1.4: Prioritized Product Backlog (BL-01..BL-16) Aligned with 150-Hour Capstone Budget")
    bl_rows = [
        ["BL-01", "As a stakeholder, I want validated problem scope, literature synthesis, and architecture baselines before implementation.", "All", "Must (M)", "45", "STATIQ-1..11 (W1–W3)", "Done"],
        ["BL-02", "As an engineer, I want a unified PostgreSQL 16 + pgvector schema (HNSW + GIN) with Flyway migrations and Docker DB container.", "NFR-02, NFR-03", "Must (M)", "6", "STATIQ-12 (W4)", "Done (PoC Verified)"],
        ["BL-03", "As an engineer, I want in-process ONNX e5-small-v2-q (384D) inference isolated in a dedicated FixedThreadPool to prevent Loom pinning.", "NFR-03..05", "Must (M)", "5", "STATIQ-12 (W4)", "Done (PoC Verified)"],
        ["BL-04", "As a reviewer, I want the PA2 design package (SRS backlog, ISO 29148/42010 check, 7 diagrams, 4 ADRs, PoC report, financial Risk Register).", "All", "Must (M)", "4", "STATIQ-12 (W4)", "Done (PA2 Assembly)"],
        ["BL-05", "As an analyst, I want two-pass streaming OpenAPI AST ingestion with cycle detection (depth ≤ 10) and WordPiece-bounded Markdown chunking.", "FR-01, FR-02, NFR-06", "Must (M)", "8", "STATIQ-13 (W5)", "PoC Verified / W5 Hardening"],
        ["BL-06", "As a researcher, I want the synthetic corpus expanded from 4 PoC files (11 ops) to 85 OpenAPI ops and >140 pages of Markdown regulations.", "FR-01, FR-02, NFR-06", "Must (M)", "7", "STATIQ-13 (W5)", "Planned (W5 Expansion)"],
        ["BL-07", "As a user, I want single-pass LocalIntentRouter classification and hybrid tsvector + HNSW RRF (k=60) retrieval with domain penalties.", "FR-03, FR-04, NFR-01", "Must (M)", "8", "STATIQ-14 (W6)", "PoC Verified / W6 Tuning"],
        ["BL-08", "As an operator, I want gemini-3.5-flash-lite (thinking_level=MINIMAL + frozen system_instruction), Anthropic fallback (temp=0.0), and Mermaid healing.", "FR-05..08, NFR-05", "Should (S)", "7", "STATIQ-14 (W6)", "PoC Verified / W6 Hardening"],
        ["BL-09", "As a user/analyst, I want a polished responsive React web UI evolved from the clickable prototype (error states, skeleton loaders, E2E).", "FR-05..07", "Must (M)", "18", "STATIQ-15 (W7–W8)", "UI Prototype / W7–W8 Polish"],
        ["BL-10", "As a researcher, I want 250 ground-truth annotated evaluation queries (incl. 50 exact-code & 50 OOD prompts) SHA-256 locked before benchmarking.", "FR-03..06", "Must (M)", "12", "STATIQ-16 (W8)", "In Progress"],
        ["BL-11", "As a committee member, I want empirical benchmarking comparing StatIQ vs. Naive Dense RAG baseline with paired bootstrap / McNemar tests.", "FR-03..06", "Must (M)", "10", "STATIQ-17 (W9)", "To Do (W9)"],
        ["BL-12", "As an architect, I want Gatling load testing (C=10, p95 ≤ 95 ms), memory profiling (≤ 1500 MB), and JFR zero-pinning audit.", "NFR-01, NFR-03, NFR-04", "Must (M)", "6", "STATIQ-18 (W9)", "To Do (W9)"],
        ["BL-13", "As a student, I want bi-weekly supervisor reviews, thesis documentation, and final defense slides.", "All", "Must (M)", "8", "STATIQ-19 (W10)", "To Do (W10)"],
        ["BL-14", "As an evaluator, I want full multi-container Docker Compose packaging (backend + frontend + postgres), clean-env audit, and secret scan.", "NFR-05", "Must (M)", "6", "STATIQ-20 (W10)", "To Do (W10)"],
        ["BL-15", "Semantic query result caching (≥ 0.96 similarity) to lower repeat LLM latency and API cost.", "FR-09", "Could (C)", "\u2014", "Post-MVP", "Deferred"],
        ["BL-16", "Automated synthetic QA generation, SSE token streaming, and POST /api/ingest multipart endpoint.", "FR-10 + §1.2 Ext.", "Could / Won\u2019t", "\u2014", "Target Extensions", "Out-of-Scope (MVP)"],
        ["Total Committed Effort (BL-01..BL-14)", "45 + 6 + 5 + 4 + 8 + 7 + 8 + 7 + 18 + 12 + 10 + 6 + 8 + 6", "FR/NFR MVP", "Must/Should", "150", "STATIQ-1..20", "10 Weeks × 15 h/wk"],
    ]
    add_styled_table(
        doc,
        ["ID", "User Story / Backlog Item", "Linked Req.", "Priority", "Effort (h)", "YouTrack / Sprint", "Status (Week 4)"],
        bl_rows,
        [20.0, 118.0, 29.0, 22.0, 16.0, 31.0, 31.0],
        font_size=7.4, header_size=7.8, center_cols=[0, 2, 3, 4, 6], cell_pad=(36, 36, 56, 56),
    )

    add_h2(doc, "1.6 Bidirectional Requirements Traceability Matrix (RTM)")
    add_table_caption(doc, "Table 1.5: RTM — Proposal Objectives ↔ Stakeholder Findings ↔ FR/NFR ↔ Automated & Planned Tests")
    rtm_rows = [
        ["Objective 1 (Validation)", "Analysts confirm manual contract cross-referencing across silos is slow and error-prone; exact schemas required (interviews.md).", "FR-01, FR-06", "SwaggerSplitterTest, ChatControllerIntegrationTest, App.test.tsx"],
        ["Objective 2 (Ingestion)", "Naive character chunking breaks JSON schema nesting and parameter context.", "FR-01, FR-02, NFR-06", "SwaggerSplitterTest, DocumentIndexerTest, IngestionIntegrationTest"],
        ["Objective 3 (Hybrid Search)", "Pure vector search fails on exact numeric status codes and parameter IDs.", "FR-04, NFR-01", "RetrievalServiceIntegrationTest + Sprint 4 250-query benchmark & Gatling"],
        ["Objective 4 (Semantic Routing)", "Cross-domain documentation causes context contamination and parameter drift.", "FR-03, FR-05", "LocalIntentRouterTest, ChatControllerIntegrationTest + 50-OOD suite"],
        ["Objective 5 (Web Client & UX)", "Operators require visual state graphs; methodologists reject raw JSON schemas.", "FR-06, FR-07", "MermaidPostProcessorTest, MermaidDiagram.test.tsx, App.test.tsx"],
        ["Objective 6 (Evaluation)", "Lack of empirical baseline comparison undermines architectural credibility.", "NFR-01, NFR-03, NFR-04", "OnnxEmbeddingServiceTest, SystemIntegrationTest, Gatling + JFR (W9)"],
    ]
    add_styled_table(
        doc,
        ["Proposal Objective", "Stakeholder Finding (docs/interviews.md)", "Derived Req.", "Primary Verification / Acceptance Test"],
        rtm_rows,
        [44.0, 92.0, 35.0, 96.0],
        font_size=7.9, cell_pad=(42, 42, 68, 68),
    )

    add_h2(doc, "1.7 Complete Verification Protocol & Test Mapping (FR-01..10, NFR-01..06)")
    add_table_caption(doc, "Table 1.6: Exact Repository Test Methods and Pass/Fail Acceptance Criteria")
    vm_rows = [
        ["FR-01", "M", "SwaggerSplitterTest (4 methods: YAML/JSON specs, 7-level DTO chain, cyclic $ref, allOf/oneOf/anyOf depth cap 10); IngestionIntegrationTest", "100% endpoints parsed; cycles terminated with {\"$ref_cycle\": ...}; depth ≤ 10; 0 StackOverflowError."],
        ["FR-02", "M", "DocumentIndexerTest (4 methods: native WordPiece load, header split & breadcrumbs, max 450 token ceiling, fallback)", "0 chunks > 450 WordPiece tokens; 100% child chunks retain breadcrumb hierarchy."],
        ["FR-03", "M", "LocalIntentRouterTest (4 methods: 4 intents on real ONNX, collision cosine tie-break, single-pass embed) + Planned N=200 suite (W9)", "≥ 90% routing accuracy across N=200 balanced queries without LLM calls; cosine collision resolution."],
        ["FR-04", "M", "RetrievalServiceIntegrationTest (4 methods: error 104 & Draft 010 Top-3, Swagger penalty/boost, exact RRF, no double-embed) + W9 250-query suite", "100% Top-3 recall on unique alphanumeric tokens; MRR ≥ 0.85, Recall@3 ≥ 90%, Recall@5 ≥ 95% vs. baseline."],
        ["FR-05", "M", "ChatControllerIntegrationTest (normalizesInsufficientContextRefusalWithEmptySources); App.test.tsx + Planned 50-OOD suite (W9)", "≥ 95% [INSUFFICIENT_CONTEXT] emission on 50 OOD prompts; 100% citation completeness on grounded queries."],
        ["FR-06", "M", "ChatControllerIntegrationTest (userModeStripsJsonObjects..., analystModePreserves...); App.test.tsx + Planned 30-pair check (W9)", "0 multi-line JSON objects in User mode; 100% valid schema blocks in Analyst mode (30 paired prompts)."],
        ["FR-07", "S", "MermaidPostProcessorTest (4 methods: glued syntax healing, header guard, invalid downgrade, trailing fence); MermaidDiagram.test.tsx (2)", "Valid Mermaid blocks render SVG cleanly; invalid blocks downgrade/fallback without client crash."],
        ["FR-08", "S", "ChatControllerIntegrationTest (retry/backoff/failover on 429/503/timeout, 503 when both fail); LlmConfigBindingTest (2) + W6 alignment", "Forced 429/503/timeout on gemini-3.5-flash-lite fails over to Claude returning sync JSON; 503 if both fail."],
        ["FR-09", "C", "Deferred post-MVP (planned Redis/local semantic cache benchmark if implemented)", "Repeat query latency < 10 ms at cosine similarity ≥ 0.96 (deferred)."],
        ["FR-10", "C", "Deferred post-MVP (planned offline synthetic QA generation script)", "≥ 100 grounded synthetic QA pairs with verified citations (deferred)."],
        ["NFR-01", "M", "Planned Gatling Load Test (STATIQ-18, W9) on Reference Node (4 vCPU, 8 GB RAM, NVMe)", "Pre-generation retrieval latency p95 ≤ 95 ms at C = 10 after 50 warm-up requests."],
        ["NFR-02", "M", "SystemIntegrationTest (flywayMigrationCreatesExtensionTableAndIndexes); IngestionIntegrationTest + W9 crash-restart check", "0% metadata-to-vector drift or orphaned records across restarts and re-ingestion."],
        ["NFR-03", "M", "SwaggerSplitterTest (streaming AST & depth cap) + Planned VisualVM / Micrometer Heap Profile (STATIQ-18, W9)", "Peak ingestion heap ≤ 1500 MB on 50,000-line OpenAPI contract; idle heap ≤ 512 MB."],
        ["NFR-04", "M", "OnnxEmbeddingServiceTest (3 methods); SystemIntegrationTest (platform-thread bean) + Planned JFR Audit (STATIQ-18, W9)", "0 jdk.VirtualThreadPinned events in JFR and -Djdk.tracePinnedThreads=full under load."],
        ["NFR-05", "M", "LlmConfigBindingTest (quoted keys & placeholder rejection) + .gitignore audit + Planned SAST / git-secrets Scan (W10)", "100% TLS 1.3 outbound LLM calls; 0 hardcoded secrets or PII in Git history."],
        ["NFR-06", "S", "SwaggerSplitterTest (OpenAPI 3.0 YAML/JSON corpus) + Planned expanded 85-operation OpenAPI 3.0.x suite (STATIQ-13, W5)", "100% parsing success across valid Swagger 2.0 / OpenAPI 3.0.x JSON & YAML test contracts."],
    ]
    add_styled_table(
        doc,
        ["Req. ID", "Pri.", "Repository Test Class / Method(s) & Planned Benchmarks", "Pass / Fail Acceptance Criterion"],
        vm_rows,
        [18.0, 11.0, 134.0, 104.0],
        font_size=7.4, header_size=7.8, center_cols=[0, 1], cell_pad=(35, 35, 56, 56),
    )

    add_portrait_section(doc)


# ---------------------------------------------------------------------------
# Section 2: Standards Check (ISO/IEC/IEEE 29148 & 42010 ONLY)
# ---------------------------------------------------------------------------
def build_section_2(doc: Document) -> None:
    add_h1(doc, "2. Standards Check (ISO/IEC/IEEE 29148:2018 & 42010:2022)")

    add_p(
        doc,
        "In accordance with PA2 guidelines (\"standards are applied where relevant, not copied\"), this section "
        "documents a selective applicability check mapping StatIQ\u2019s requirements specification, architectural views, "
        "and design decisions against two international software engineering standards:",
    )
    add_bullet(doc, [("ISO/IEC/IEEE 29148:2018 [16] ", "b+primary"), "\u2014 Systems and software engineering: Life cycle processes \u2014 Requirements engineering."])
    add_bullet(doc, [("ISO/IEC/IEEE 42010:2022 [17] ", "b+primary"), "\u2014 Software, systems and enterprise: Architecture description."])

    add_h2(doc, "2.1 ISO/IEC/IEEE 29148:2018 Applicability Check (Requirements Engineering)")
    add_callout(
        doc,
        "Applicability Decision: Partially Applicable (Applied Selectively)",
        [["Full defense/aerospace compliance artifacts (e.g., Concept of Operations, acquisition-contract StRS) are disproportionate for a 10-week, 150-hour individual capstone project. Clauses governing SRS structure, individual requirement quality characteristics, prioritization, verifiability, and bidirectional traceability directly reduce ambiguity and guarantee testability."]],
    )
    add_table_caption(doc, "Table 2.1: ISO/IEC/IEEE 29148:2018 Clause-to-Artifact Mapping")
    add_styled_table(
        doc,
        ["ISO/IEC/IEEE 29148:2018 Aspect", "Status", "How StatIQ Applies It (docs/requirements.md)", "Evidence"],
        [
            ["SRS Scope & Boundaries (Cl. 9.6.2)", "Applicable", "Explicitly separates In-Scope MVP (startup ApplicationRunner, sync JSON POST /api/chat) from Out-of-Scope / Target Extensions (SSE, POST /api/ingest, OCR, write-backs).", "requirements.md §1.2"],
            ["User Classes & Operating Personas", "Applicable", "Defines two distinct personas (User vs. Analyst) with concrete interaction expectations driving FR-06.", "requirements.md §2"],
            ["Unique IDs & Singular Statements", "Applicable", "Immutable unique IDs (FR-01..FR-10, NFR-01..NFR-06), each expressing one cohesive capability or quality constraint.", "requirements.md §3–§4"],
            ["Requirement Quality Characteristics", "Applicable", "Eliminates vague wording via quantitative thresholds: ≤ 450 tokens (FR-02), ≥ 90% routing on N=200 (FR-03), MRR ≥ 0.85 (FR-04), ≥ 95% OOD refusal (FR-05), p95 ≤ 95 ms (NFR-01), 0 pinned threads (NFR-04).", "requirements.md §3–§4, verification_plan.md"],
            ["Prioritization", "Applicable", "MoSCoW taxonomy applied across all FR/NFR and reflected in the Product Backlog (BL-01..BL-16).", "requirements.md §1.3, §5"],
            ["Verification & Acceptance Criteria", "Applicable", "Each FR/NFR defines a concrete test method (unit, integration, Gatling, JFR, SAST) and deterministic Pass/Fail condition.", "requirements.md §3–§4, §7"],
            ["Bidirectional Traceability (RTM)", "Applicable", "Traces upward to Proposal Objectives & Stakeholder Interviews and downward to exact Java/Vitest tests and W7–W9 benchmarks.", "requirements.md §6–§7"],
            ["Formal Acquisition / SyRS Sign-off", "Not Applicable", "Excluded: individual academic capstone with no external procurement contract or multi-vendor subsystem specification.", "Documented exclusion"],
        ],
        [44.0, 22.0, 82.0, 26.0],
        font_size=7.7, center_cols=[1], cell_pad=(38, 38, 60, 60),
    )

    add_h2(doc, "2.2 ISO/IEC/IEEE 42010:2022 Applicability Check (Architecture Description)")
    add_callout(
        doc,
        "Applicability Decision: Partially Applicable (Applied Selectively)",
        [["ISO/IEC/IEEE 42010:2022 links stakeholders → concerns → viewpoints → views → architecture decisions/rationale. Applying this conceptual model ensures every diagram in diagrams/ answers a concrete engineering concern and ties directly to implementation code and ADRs."]],
    )
    add_table_caption(doc, "Table 2.2: Stakeholders and Primary Architectural Concerns")
    add_styled_table(
        doc,
        ["Stakeholder", "Primary Architectural Concerns"],
        [
            ["Technical Integration Analyst (Analyst)", "Exact OpenAPI route signatures, nested $ref preservation (depth ≤ 10), zero parameter drift, reproducible JSON schemas."],
            ["General Operational User (User)", "Clear procedural answers without raw JSON noise, visual Mermaid SVG workflow diagrams, transparent citations and OOD refusals."],
            ["Data Governance & Regulation Owner", "Grounded answers with 100% source attribution, read-only boundary (no mutating API writes), zero secret/PII leakage, ACID consistency."],
            ["Solo Software Engineer (Author)", "CPU-only feasibility, bounded memory (≤ 1500 MB ingestion heap), single-database simplicity, maintainable modular monolith."],
            ["Academic Supervisor & Committee", "Standards traceability, risk mitigation via PoC, justified alternatives/trade-offs, empirical baseline comparison, reproducibility."],
        ],
        [56.0, 118.0],
        font_size=7.9, cell_pad=(40, 40, 65, 65),
    )

    add_table_caption(doc, "Table 2.3: ISO/IEC/IEEE 42010 Viewpoints-to-Views Mapping")
    add_styled_table(
        doc,
        ["ISO 42010 Viewpoint", "StatIQ View", "Source / Export", "Primary Concerns Addressed"],
        [
            ["Context Viewpoint", "System Context (L1)", "system_context.mmd / .png", "System boundary, external actors, startup corpus (./documents), TLS 1.3 LLM APIs."],
            ["Functional / Scenario", "Use Case Model", "use_case.mmd / .png", "Persona capabilities (User, Analyst, ApplicationRunner), citation & diagram flows."],
            ["Logical / Component", "Component Diagram", "component_diagram.mmd / .png", "Modular decomposition, FixedThreadPool isolation, single-pass embedding reuse."],
            ["Information / Data", "ER / Database Schema", "er_schema.mmd / .png", "Unified relational + tsvector + vector(384) schema, ACID co-location, HNSW & GIN."],
            ["Dynamic / Behavioral", "Execution Flow & Sequence", "execution_flow / sequence_chat", "Request lifecycle, parallel retrieval + RRF, [INSUFFICIENT_CONTEXT], LLM failover."],
            ["Deployment / Physical", "Deployment Diagram", "deployment_diagram.mmd / .png", "Host JVM + in-process ONNX, Docker pgvector:pg16, UI :5173, TLS 1.3 egress, W10 roadmap."],
            ["Architecture Rationale", "ADRs (ADR-01..ADR-04)", "docs/adr/ADR-01..04-*.md", "Justified trade-offs and rejected alternatives linked to FR/NFR and quality attributes."],
        ],
        [34.0, 34.0, 43.0, 63.0],
        font_size=7.7, cell_pad=(38, 38, 60, 60),
    )
    add_p(
        doc,
        [("Excluded Formalisms: ", "b+muted"),
         ("Formal ADLs such as ArchiMate/SysML and cross-organization enterprise architecture repositories are marked Not Applicable for a single-service individual capstone.", "i+muted")],
        size=8.4,
    )


# ---------------------------------------------------------------------------
# Section 3: Architecture & 7 Structural Diagrams
# ---------------------------------------------------------------------------
def build_section_3(doc: Document) -> None:
    add_h1(doc, "3. Architecture & Structural Diagrams", page_break=True)

    add_p(
        doc,
        "StatIQ is engineered as a modular monolithic Retrieval-Augmented Generation (RAG) platform with localized "
        "semantic intent routing. It unifies semi-structured corporate guidelines (Markdown) and deeply nested "
        "OpenAPI 3.0 / Swagger contracts inside a single ACID PostgreSQL 16 + pgvector database boundary. All seven "
        "authoritative architectural diagrams are stored as editable Mermaid sources (diagrams/sources/*.mmd) with "
        "exported PNG assets embedded below. Each diagram presents all four required PA2 blocks: Purpose, Elements, "
        "Alternatives Considered, and Link to Implementation.",
    )

    add_diagram_block(
        doc,
        "3.1 Diagram 1 — System Context (Level 1)",
        "diagrams/sources/system_context.mmd",
        "diagrams/system_context.png",
        "Diagram 1: StatIQ System Context (Level 1) — Actors, Ingestion Sources, Core Engine, Storage, and LLM Failover.",
        "Establishes the StatIQ system boundary, external human/system actors, upstream document sources, unified persistence, and external hosted LLM dependencies over TLS 1.3.",
        "Integration & System Analyst, Business & Support Operator, Startup Runner (ApplicationRunner), OpenAPI 3.0 / Swagger Specs, Corporate Guidelines (Markdown), StatIQ Core Knowledge Engine, PostgreSQL 16 + pgvector, Google Gemini 3.5 Flash-Lite (primary), Anthropic Claude 3.5 Sonnet (fallback).",
        "Multi-service microservices topology with an external Python embedding service and HTTP upload gateway (POST /api/ingest) was rejected for MVP due to higher failure surface, extra network latency inside the 95 ms SLA, and unnecessary operational burden (ADR-01, ADR-02).",
        "StatiqApplication.java, IngestionStartupRunner.java, ChatController.java, LlmClientOrchestrator.java, GeminiLlmClient.java, AnthropicFallbackLlmClient.java, docker-compose.yml, ./documents/.",
        max_width_in=5.4, max_height_in=4.8,
    )

    add_diagram_block(
        doc,
        "3.2 Diagram 2 — Use Case Model",
        "diagrams/sources/use_case.mmd",
        "diagrams/use_case.png",
        "Diagram 2: StatIQ Use Case Model — Operational User, Technical Analyst, and Startup Ingestion Scenarios.",
        "Captures the primary functional scenarios across both operating personas (User vs. Analyst) and automated startup corpus ingestion, tying directly to FR-01..FR-07.",
        "Actors (Technical Integration Analyst, General Operational User, Startup ApplicationRunner), Use Cases (UC-01 Ingest OpenAPI, UC-02 Ingest Markdown, UC-03 Analyst Query, UC-04 User Query, UC-05 Inspect Mermaid Workflow, UC-06 Verify Citations & OOD Refusal), plus include/extend relationships.",
        "Merging User and Analyst into a single generic search actor was rejected because stakeholder interviews (docs/interviews.md) confirmed business operators reject raw JSON payloads while integration engineers require exact schemas (FR-06). Interactive admin upload UI (POST /api/ingest) was deferred to Target Extensions.",
        "SwaggerSplitter.java (UC-01), DocumentIndexer.java (UC-02), ChatController.java + PromptBuilder.java (UC-03, UC-04, UC-06), MermaidPostProcessor.java + client/src/components/MermaidDiagram.tsx (UC-05).",
        max_width_in=6.3, max_height_in=4.2,
    )

    add_diagram_block(
        doc,
        "3.3 Diagram 3 — Component Diagram (Draft / Core PoC)",
        "diagrams/sources/component_diagram.mmd",
        "diagrams/component_diagram.png",
        "Diagram 3: StatIQ Component Architecture — Modular Spring Boot 3.2.5 Backend PoC and UI Prototype.",
        "Decomposes the Spring Boot 3.2.5 backend PoC and early clickable React UI prototype into cohesive subsystems showing dependency direction, Virtual Thread pool isolation, and single-pass query embedding reuse.",
        "Presentation Tier (React/Vite UI Prototype, Mermaid.js Renderer), Web Layer (ChatController, SystemController, IngestionStartupRunner), Ingestion Subsystem (SwaggerSplitter, DocumentIndexer, WordPieceTokenCounter), Routing & Retrieval (LocalIntentRouter, RetrievalService), ML Runtime (FixedThreadPool, OnnxEmbeddingService), Generation Layer (PromptBuilder, LlmClientOrchestrator, MermaidPostProcessor), Data Tier (statiq_embeddings, HNSW, GIN).",
        "Separate Spring Boot services for ingestion, search, and chat orchestration were rejected because the solo-developer capstone prioritizes ACID transactions, zero serialization overhead, and single-JVM debugging. Calling ONNX directly from Virtual Threads was rejected due to carrier-thread pinning (ADR-02).",
        "Packages under src/main/java/io/statiq/ (api/, ingestion/, embedding/, routing/, retrieval/, llm/), V1__init_statiq_schema.sql, and early UI prototype in client/src/.",
        max_width_in=2.9, max_height_in=6.1,
    )

    add_diagram_block(
        doc,
        "3.4 Diagram 4 — ER / Database Schema",
        "diagrams/sources/er_schema.mmd",
        "diagrams/er_schema.png",
        "Diagram 4: Unified PostgreSQL 16 + pgvector Schema (statiq_embeddings with HNSW + GIN Indexes).",
        "Documents the unified relational, lexical, and vector schema ensuring ACID co-location and eliminating dual-write drift (NFR-02).",
        "Table statiq_embeddings: id (UUID PK), source_file (VARCHAR(255)), doc_type (VARCHAR(50)), section_path (TEXT), content (TEXT), metadata (JSONB), embedding (vector(384)), generated STORED column tsv (tsvector using 'simple' config for exact codes), created_at (TIMESTAMPTZ), and 4 indexes (HNSW cosine, GIN tsv, source_file B-tree, doc_type B-tree).",
        "Normalized multi-table design separating documents, chunks, and external vector DB collections (Qdrant/Milvus) was rejected to eliminate cross-store consistency drift and unnecessary join latency (ADR-01). English stemming ('english') was avoided in favor of 'simple' so exact error codes are never mutilated.",
        "src/main/resources/db/migration/V1__init_statiq_schema.sql, IngestionService.java, RetrievalService.java, verified by SystemIntegrationTest.java.",
        max_width_in=5.8, max_height_in=5.0,
    )

    add_diagram_block(
        doc,
        "3.5 Diagram 5 — Execution Flow (Vin → Vout)",
        "diagrams/sources/execution_flow.mmd",
        "diagrams/execution_flow.png",
        "Diagram 5: End-to-End Request Execution Flow (8-Stage Synchronous Pipeline from Vin to Vout).",
        "Provides a high-level 8-stage pipeline view tracing a query from HTTP entry (Vin) through deterministic routing, hybrid fusion, LLM generation, post-processing, and synchronous JSON return (Vout).",
        "Stages 1–8: ChatController validate → LocalIntentRouter single-pass ONNX + guards → RetrievalService parallel tsvector + HNSW → RRF k=60 + domain penalty → PromptBuilder persona/citations → LlmClientOrchestrator Gemini/Claude → MermaidPostProcessor healing → ChatController synchronous JSON delivery.",
        "Unfiltered global dense search followed by a CPU cross-encoder reranker and SSE token streaming was rejected because cross-encoders breach the p95 ≤ 95 ms SLA and SSE breaks atomic Mermaid/citation post-processing (ADR-03, ADR-04).",
        "ChatController.chat(...) orchestrating stages 1–8 in src/main/java/io/statiq/api/ChatController.java.",
        max_width_in=6.6, max_height_in=1.5,
    )

    add_diagram_block(
        doc,
        "3.6 Diagram 6 — Sequence Diagram (POST /api/chat)",
        "diagrams/sources/sequence_chat.mmd",
        "diagrams/sequence_chat.png",
        "Diagram 6: Runtime Sequence Diagram for POST /api/chat (Parallel Retrieval, OOD Branch, LLM Failover).",
        "Specifies the exact runtime message order, parallel retrieval execution, conditional [INSUFFICIENT_CONTEXT] early-exit path, and primary-to-fallback LLM failover sequence for POST /api/chat.",
        "12 participants (User/Analyst, React UI Prototype, ChatController, LocalIntentRouter, OnnxEmbeddingService/FixedThreadPool, RetrievalService, PostgreSQL 16, PromptBuilder, LlmClientOrchestrator, Gemini 3.5 Flash-Lite, Anthropic Claude, MermaidPostProcessor), par block for parallel GIN/HNSW SQL, and two alt blocks (empty retrieval refusal; HTTP 429/503/timeout retry + fallback).",
        "Re-computing query embeddings inside both router and retrieval stages (double-embedding) was explicitly rejected to save ~10–15 ms per query. Sequential lexical-then-dense fallback was rejected in favor of parallel RRF fusion for higher recall (ADR-03).",
        "ChatController.java, LocalIntentRouter.java, OnnxEmbeddingService.java, RetrievalService.java, PromptBuilder.java, LlmClientOrchestrator.java, MermaidPostProcessor.java; verified by ChatControllerIntegrationTest & RetrievalServiceIntegrationTest.",
        max_width_in=6.6, max_height_in=3.8,
    )

    add_diagram_block(
        doc,
        "3.7 Diagram 7 — Deployment Diagram",
        "diagrams/sources/deployment_diagram.mmd",
        "diagrams/deployment_diagram.png",
        "Diagram 7: StatIQ Runtime Deployment Topology (Host JVM, Docker pgvector:pg16, UI :5173, TLS 1.3 Egress).",
        "Illustrates the physical runtime nodes, network ports, persistent volume, environment-variable secret injection, TLS 1.3 egress, and exact Week 4 vs. Week 10 containerization boundary.",
        "User Workstation (React/Vite UI Prototype :5173), Application Host (Spring Boot 3.2.5 / Java 21 JVM :8080, Virtual Threads, FixedThreadPool, in-process ONNX, ./documents/, env vars), Docker Compose (statiq-postgres using pgvector/pgvector:pg16 :5432, volume statiq_pgdata), External Cloud APIs (Google GenAI API, Anthropic Messages API over TLS 1.3).",
        "Kubernetes / multi-region cloud cluster deployment was explicitly ruled Out-of-Scope (docs/requirements.md §1.2) as disproportionate for a 150-hour individual project. Full backend + frontend Dockerfile containerization is scheduled for Week 10 (STATIQ-20) once core benchmarks settle.",
        "docker-compose.yml, pom.xml, src/main/resources/application.properties, .env.example, client/vite.config.ts.",
        max_width_in=2.8, max_height_in=5.8,
    )

    add_h2(doc, "3.8 Architectural Alignment Matrix")
    add_table_caption(doc, "Table 3.1: Requirements ↔ Components ↔ Data/Index ↔ ADR/Standard ↔ Verification")
    add_styled_table(
        doc,
        ["Req.", "Component", "Data / Index", "ADR / Std.", "Verification"],
        [
            ["FR-01", "SwaggerSplitter", "statiq_embeddings (OPENAPI, JSONB)", "ISO 42010 Logical", "SwaggerSplitterTest, IngestionIT"],
            ["FR-02", "DocumentIndexer", "statiq_embeddings (REGULATION/RBAC)", "ADR-02", "DocumentIndexerTest"],
            ["FR-03", "LocalIntentRouter", "In-memory 384D anchors + guards", "ADR-03", "LocalIntentRouterTest + W9 N=200"],
            ["FR-04", "RetrievalService", "tsvector GIN + pgvector HNSW (k=60)", "ADR-01, ADR-03", "RetrievalServiceIT + W9 250-query"],
            ["FR-05", "PromptBuilder, ChatController", "[INSUFFICIENT_CONTEXT], sources[]", "ADR-04", "ChatControllerIT + W9 50-OOD"],
            ["FR-06", "PromptBuilder, client/", "mode: user | analyst", "ADR-04", "ChatControllerIT, App.test.tsx"],
            ["FR-07", "MermaidPostProcessor, UI", "Mermaid fenced blocks", "ADR-04", "MermaidPostProcessorTest, Vitest"],
            ["FR-08", "LlmClientOrchestrator", "gemini-3.5-flash-lite + Claude", "ADR-04", "ChatControllerIT, LlmConfigBinding"],
            ["NFR-01", "Router + ONNX + PG RRF", "Single-pass vector, HNSW + GIN", "ADR-01..03", "W9 Gatling (C=10, p95 ≤ 95 ms)"],
            ["NFR-02", "PostgreSQL 16 + pgvector", "Single table statiq_embeddings", "ADR-01", "SystemIT, IngestionIT"],
            ["NFR-04", "OnnxEmbeddingService", "Dedicated FixedThreadPool", "ADR-02", "OnnxEmbeddingServiceTest + W9 JFR"],
            ["NFR-05", "Env injection + TLS 1.3", ".env gitignored, placeholders only", "ISO 29148 / NFR-05", "LlmConfigBindingTest + W10 SAST"],
        ],
        [15.0, 41.0, 49.0, 26.0, 43.0],
        font_size=7.6, center_cols=[0, 3], cell_pad=(36, 36, 56, 56),
    )


# ---------------------------------------------------------------------------
# Section 4: Architecture Decision Records (ADR-01..04)
# ---------------------------------------------------------------------------
def _add_adr(
    doc: Document,
    adr_id: str,
    title: str,
    status: str,
    reqs: str,
    attrs: str,
    context: str,
    decision: str,
    alternatives: Sequence[Sequence[str]],
    pros: Sequence[str],
    cons: Sequence[str],
) -> None:
    add_h2(doc, f"{adr_id}: {title}")
    add_styled_table(
        doc,
        ["ID / Date", "Status", "Linked Requirements", "Quality Attributes"],
        [[f"{adr_id}  (2026-12-21)", status, reqs, attrs]],
        [30.0, 36.0, 56.0, 52.0],
        font_size=7.7, header_size=7.8, cell_pad=(38, 38, 58, 58),
    )
    add_p(doc, [("Context: ", "b+primary"), context], size=9.0, space_after=2.5)
    add_p(doc, [("Decision: ", "b+accent"), decision], size=9.0, space_after=3.0)
    add_table_caption(doc, f"Table: {adr_id} Alternatives Considered")
    add_styled_table(
        doc,
        ["Alternative", "Pros", "Cons / Reason Rejected"],
        alternatives,
        [44.0, 48.0, 82.0],
        font_size=7.7, cell_pad=(36, 36, 58, 58),
    )
    add_p(doc, [("Positive Consequences:", "b+primary")], size=8.8, space_after=1.5)
    for pr in pros:
        add_bullet(doc, [pr], size=8.7)
    add_p(doc, [("Negative Consequences / Accepted Risks:", "b+accent")], size=8.8, space_after=1.5, space_before=1.5)
    for cn in cons:
        add_bullet(doc, [cn], size=8.7)


def build_section_4(doc: Document) -> None:
    add_h1(doc, "4. Architecture Decision Records (ADRs)", page_break=True)
    add_p(
        doc,
        "Four accepted Architecture Decision Records (docs/adr/ADR-01..ADR-04) formally capture the rationale, "
        "rejected alternatives, and trade-offs behind StatIQ\u2019s core engineering choices. Decision Owner: Aldiyar Khassenov.",
        space_after=4,
    )

    _add_adr(
        doc, "ADR-01", "Unified PostgreSQL 16 + pgvector Storage Model",
        "Accepted (Implemented in PoC)",
        "FR-04, NFR-01, NFR-02, NFR-03",
        "ACID Consistency, Simplicity, Latency, Maintainability",
        "StatIQ stores three tightly coupled representations per chunk: structured relational/JSONB metadata, lexical full-text inverted index (tsvector) for exact alphanumeric codes (104, 422), and dense 384D semantic vectors (e5-small-v2-q) indexed via HNSW. Splitting across two engines introduces dual-write failure modes and extra container overhead on CPU-only environments.",
        "Use a single PostgreSQL 16 database with pgvector (pgvector/pgvector:pg16), co-locating relational columns, a generated STORED tsvector column with GIN index, and a vector(384) column with HNSW cosine index inside table statiq_embeddings (Flyway V1__init_statiq_schema.sql).",
        [
            ["Dedicated Vector DB (Qdrant/Milvus) + PostgreSQL", "Purpose-built filtering, billion-vector horizontal sharding.", "Introduces dual-write drift (violates NFR-02), doubles Docker Compose complexity, adds cross-service hops inside the 95 ms SLA."],
            ["Embedded Vector Store (LanceDB / Chroma)", "Minimal footprint; runs directly on local files.", "Weak transactional ACID guarantees under concurrent load, limited SQL CTE ergonomics for parallel RRF fusion, less mature Spring/Flyway integration."],
            ["Separate Elasticsearch/OpenSearch + Vector DB", "Best-in-class BM25 lexical scoring and distributed analytics.", "High JVM RAM overhead (violates NFR-03 8 GB budget) and three-way synchronization complexity."],
        ],
        [
            "Atomic ACID transactions guarantee 0% metadata-to-vector drift across restarts or failed ingestion runs (NFR-02).",
            "Single SQL CTE executes lexical (GIN) and dense (HNSW) retrieval in parallel inside one database connection.",
            "Flyway manages schema evolution reproducibly alongside Spring Boot and Testcontainers.",
        ],
        [
            "HNSW tuning (shared_buffers, work_mem, autovacuum) requires attention as corpus grows (mitigated by RSK-05).",
            "Not intended for billion-vector sharding without extensions such as Citus (explicitly Out-of-Scope in SRS §1.2).",
        ],
    )

    _add_adr(
        doc, "ADR-02", "In-Process ONNX Runtime with Dedicated FixedThreadPool Isolation",
        "Accepted (Implemented in PoC)",
        "FR-02, FR-03, NFR-01, NFR-03, NFR-04, NFR-05",
        "Concurrency Safety, Low Latency, Privacy, Simplicity",
        "StatIQ runs on Java 21 with Project Loom Virtual Threads (spring.threads.virtual.enabled=true). Embeddings use quantized e5-small-v2-q (384D) via ONNX Runtime JNI bindings. Calling native JNI directly on Virtual Threads risks carrier-thread pinning under load (C=10), while an external Python microservice adds network latency and extra containers.",
        "Execute ONNX embedding inference in-process inside the JVM, strictly isolated behind a dedicated platform FixedThreadPool sized to available CPU cores (statiq.embedding.pool-size) in OnnxEmbeddingService. Enforce E5 asymmetric prefixes (query: / passage: ) and compute the query embedding once per request inside LocalIntentRouter.",
        [
            ["External Python Embedding Microservice (FastAPI)", "Rich Python ML ecosystem; independent GPU scaling if available.", "Adds ~10–30 ms HTTP/JSON loopback overhead per query, doubles RAM footprint, adds inter-process failure modes."],
            ["Direct ONNX JNI Calls on Virtual Threads", "Slightly less boilerplate; no custom executor lifecycle.", "High risk of JDK 21 carrier-thread pinning during native JNI execution (violates NFR-04), spiking p95 latency."],
            ["Hosted Cloud Embedding API (OpenAI / Vertex)", "Zero local CPU/RAM inference load.", "Breaks local privacy/security boundary (sends raw corpus chunks externally before routing, impacting NFR-05), adds recurring token cost, exceeds ≤ 25 ms budget (NFR-01)."],
        ],
        [
            "Zero external network calls for vectorization; raw internal documentation never leaves the host during indexing (NFR-05).",
            "Bounded CPU contention and verifiable platform-thread execution (unit-tested; JFR audit in Week 9).",
            "Single JVM artifact simplifies reproducible Docker and Testcontainers execution.",
        ],
        [
            "Quantized e5-small-v2-q trades modest semantic ceiling vs. 768D/1024D models for CPU speed and 384D memory efficiency.",
            "Native ONNX libraries require explicit lifecycle cleanup (@PreDestroy) and consume off-heap RAM (monitored under NFR-03, RSK-02).",
        ],
    )

    _add_adr(
        doc, "ADR-03", "Hybrid Sparse-Dense RRF Retrieval with In-Process LocalIntentRouter",
        "Accepted (Implemented in PoC)",
        "FR-03, FR-04, NFR-01",
        "Retrieval Precision (MRR/Recall@K), Determinism, Cost",
        "Enterprise queries span structured OpenAPI contracts (exact HTTP verbs, parameter keys, status 104, Draft 010) and narrative manuals. Pure dense search suffers semantic dilution on exact codes and injects raw JSON into business prompts. LLM routing or CPU cross-encoder reranking breaches the p95 ≤ 95 ms SLA (NFR-01).",
        "Pair two deterministic CPU-only components: (1) LocalIntentRouter classifies into 4 intents using in-memory cosine similarity against domain anchors + keyword guards, deferring to pure cosine winner on multi-domain keyword collisions and passing RoutingResult.queryEmbedding() downstream (zero double-embedding); (2) RetrievalService fuses parallel tsvector GIN and pgvector HNSW ranks via RRF(d) = ∑ 1 / (60 + r_i(d)) with multipliers (swagger-penalty=0.45, swagger-boost=1.25, rbac-boost=1.15).",
        [
            ["Pure Dense Vector k-NN (Naive Dense RAG)", "Simple single-index lookup; < 15 ms.", "Fails on exact alphanumeric codes/error IDs and leaks JSON into procedural prompts. Retained solely as empirical comparison baseline."],
            ["LLM-Based Query Router / Classifier", "High zero-shot accuracy on unusual phrasing.", "Adds 300–1,000+ ms latency (breaches NFR-01), consumes extra tokens (RSK-07), reduces determinism."],
            ["Cross-Encoder Neural Reranker (BGE-Reranker)", "Strong pairwise relevance scoring.", "On CPU-only hardware, adds ~150–350 ms per query, breaching the p95 ≤ 95 ms pre-generation SLA."],
            ["Static Keyword-Only Router", "Zero compute overhead; trivially inspectable.", "Brittle on paraphrases and multi-keyword collisions (e.g., role permissions on an API endpoint)."],
        ],
        [
            "Exact error codes and endpoint names are surfaced reliably via tsvector GIN while conceptual queries remain covered by HNSW.",
            "Sub-millisecond anchor scoring and single-pass embedding keep pre-generation latency inside the 95 ms budget.",
            "Zero external API cost for routing and fusion.",
        ],
        [
            "Anchor phrases and multipliers (0.45, 1.25, 1.15) are tunable hyperparameters that must be empirically validated against the full 250-query suite in Sprint 4 (STATIQ-17).",
        ],
    )

    _add_adr(
        doc, "ADR-04", "Synchronous JSON MVP Contract, Gemini 3.5 Flash-Lite & Failover",
        "Accepted (W6 thinking_level hardening)",
        "FR-05, FR-06, FR-07, FR-08, NFR-05",
        "Availability, Output Integrity, Determinism, Cost Control",
        "StatIQ must deliver role-adapted answers with citations, validated Mermaid diagrams, and deterministic [INSUFFICIENT_CONTEXT] refusals. Two choices shape generation: synchronous JSON vs. SSE streaming, and migrating away from deprecated gemini-2.5-flash to gemini-3.5-flash-lite (where temperature/top_p/top_k are deprecated).",
        "(1) Return complete atomic JSON DTO (ChatResponse: answer, intent, sources, latencyMs) on POST /api/chat so MermaidPostProcessor and PromptBuilder run full-document validation, bracket healing, User-mode JSON stripping, and refusal normalization before rendering (SSE deferred to Target Extension). (2) Migrate primary LLM to gemini-3.5-flash-lite using thinking_level=MINIMAL and a strict frozen system_instruction; retain temperature=0.0 strictly on Anthropic Claude 3.5 Sonnet fallback invoked on HTTP 429/503 or 6000 ms timeout.",
        [
            ["SSE Token Streaming in MVP", "Lower perceived time-to-first-token (TTFT).", "Prevents atomic full-block validation by MermaidPostProcessor (partial blocks crash/flicker), breaks deterministic JSON stripping, complicates mid-stream 429/503 failover. Deferred."],
            ["Single-Provider gemini-2.5-flash", "Simpler config with legacy temperature=0.0.", "gemini-2.5-flash is deprecated (shutdown risk); single-provider design fails completely during live demos or benchmarks upon 429/503 outages (RSK-01)."],
            ["Self-Hosted Local LLM (Ollama / vLLM 7B–8B)", "Zero external API cost; fully air-gapped.", "Exceeds 4-vCPU / 8 GB RAM CPU-only reference budget (NFR-03); >10–30 s per response without GPU."],
        ],
        [
            "Atomic delivery guarantees valid Mermaid blocks, verified citations, and clean refusal cards with zero partial-stream bugs.",
            "Transparent exponential backoff + Anthropic fallback protects availability during demos and benchmarks (FR-08).",
            "gemini-3.5-flash-lite cuts per-token cost and latency vs. heavier frontier models (mitigates RSK-07).",
        ],
        [
            "Higher perceived wait vs. streaming until full JSON arrives (mitigated via UI skeleton shimmer loader; E2E SLA ≤ 3000 ms).",
            "Sprint 2 (STATIQ-14) replaces deprecated Gemini sampling fields in GeminiLlmClient with thinking_level=MINIMAL while preserving temperature=0.0 solely for AnthropicFallbackLlmClient.",
        ],
    )


# ---------------------------------------------------------------------------
# Section 5: Proof of Concept (PoC) & Automated Tests (41/41 Passed)
# ---------------------------------------------------------------------------
def build_section_5(doc: Document) -> None:
    add_h1(doc, "5. Proof of Concept (PoC) & Automated Tests", page_break=True)

    add_p(
        doc,
        "In accordance with PA2 objectives (\"the riskiest technical assumption has been tested\"), this Proof of Concept "
        "validates the four highest-risk architectural mechanisms of StatIQ inside the repository prior to Weeks 5–10 "
        "corpus expansion, full UI completion, and empirical benchmarking.",
    )
    add_table_caption(doc, "Table 5.1: Four Highest-Risk Technical Assumptions Validated in the Core PoC")
    add_styled_table(
        doc,
        ["#", "Technical Risk / Assumption", "PoC Mitigation & Mechanism Verified", "Linked Req."],
        [
            ["1", "Project Loom Carrier-Thread Pinning with ONNX JNI", "OnnxEmbeddingService isolates all JNI inference for e5-small-v2-q (384D) inside a dedicated platform FixedThreadPool sized to CPU cores (pool-size=0 → availableProcessors()), enforcing query: / passage: prefixes.", "NFR-03, NFR-04, ADR-02"],
            ["2", "Hybrid Sparse-Dense Fusion (pgvector + tsvector)", "Single PostgreSQL 16 + pgvector schema (V1__init_statiq_schema.sql) with HNSW cosine + generated STORED tsvector GIN. RetrievalService merges parallel candidates via RRF (k=60) and multipliers (0.45 / 1.25 / 1.15).", "FR-04, NFR-01, NFR-02, ADR-01/03"],
            ["3", "Local Semantic Intent Routing & Single-Pass Embed", "LocalIntentRouter scores queries in JVM memory against 4 anchor clusters, defers to pure cosine proximity on multi-domain collisions, and passes RoutingResult.queryEmbedding() downstream (zero double-embedding).", "FR-03, NFR-01, ADR-03"],
            ["4", "Two-Pass OpenAPI AST Cyclic $ref & WordPiece Ceiling", "SwaggerSplitter parses JSON/YAML specs in two passes, terminates cycles ($ref_cycle), caps depth at 10. DocumentIndexer + WordPieceTokenCounter split Markdown by headers with ≤ 450 token ceiling & breadcrumbs.", "FR-01, FR-02, NFR-03, NFR-06"],
        ],
        [8.0, 46.0, 92.0, 28.0],
        font_size=7.7, center_cols=[0, 3], cell_pad=(38, 38, 56, 56),
    )

    add_callout(
        doc,
        "Week 4 Scope Positioning (Transparent PoC vs. Roadmap Status)",
        [[
            ("Backend (src/main/java/io/statiq/): ", "b+primary"), "Verified working core PoC vertical slice with automated unit and Testcontainers integration tests on a 4-file synthetic corpus (core-regulations.md, ROLES.md, reporting-gateway-api.yaml [7 ops], enterprise-api-spec.json [4 ops]).  ",
            ("Frontend (client/): ", "b+primary"), "Early clickable UI prototype validating User Mode, Analyst Mode, OOD Refusal card, and Mermaid SVG fallback (full polish scheduled Weeks 7–8).  ",
            ("Weeks 5–10: ", "b+accent"), "Corpus expansion (85 ops / >140 pp MD), Naive Dense RAG baseline benchmark, Gatling/JFR load audits, and multi-container Docker Compose packaging.",
        ]],
        border_hex=HEX_ACCENT,
    )

    add_h2(doc, "5.1 Reproducible Verification Runbook")
    add_code_block(
        doc,
        "PowerShell Commands (Run from repository root StatiQ-Diploma/ — Java 21+, Node.js 18+, Docker Desktop)",
        "# 1. Start PostgreSQL 16 + pgvector container (manual testing / runtime)\n"
        "docker compose up -d\n"
        "# 2. Run ALL 37 backend unit + Testcontainers integration tests (Docker required)\n"
        ".\\mvnw.cmd test\n"
        "# 3. Run ALL 4 early UI prototype tests (Vitest + jsdom)\n"
        "Push-Location client; npm test; Pop-Location\n"
        "# 4. Optional local launch (supply GEMINI_API_KEY via .env / environment)\n"
        ".\\mvnw.cmd spring-boot:run\n"
        "Push-Location client; npm run dev; Pop-Location",
        font_size=7.3,
    )

    add_h2(doc, "5.2 Actual Test Execution Results (21 December 2026 — Branch capstone/pa2)")
    add_callout(
        doc,
        "Verified Overall Outcome:  37/37 Backend + 4/4 Frontend = 41/41 Tests PASSED  (BUILD SUCCESS)",
        [[
            ("Environment: ", "b+primary"), "Branch ", ("capstone/pa2", "c"), "  •  Java ", ("21.0.10", "c"),
            "  •  Docker Desktop ", ("29.2.1", "c"), " (running)  •  Testcontainers ", ("1.21.4", "c"),
            "  •  PostgreSQL ", ("16.16", "c"), " (", ("pgvector/pgvector:pg16", "c"), ")  •  Vitest ", ("v2.1.9", "c"),
            ".  ", ("0 failures, 0 errors, 0 skipped.", "b+accent"),
        ]],
    )

    add_table_caption(doc, "Table 5.2: Backend Unit Tests (No Docker Required — 21/21 Passed, Total 12.347 s)")
    add_styled_table(
        doc,
        ["Test Class", "Run", "Fail", "Err", "Skip", "Time", "Primary Scope"],
        [
            ["io.statiq.embedding.OnnxEmbeddingServiceTest", "3", "0", "0", "0", "1.397 s", "Platform-thread isolation, E5 prefixes, 384D"],
            ["io.statiq.ingestion.DocumentIndexerTest", "4", "0", "0", "0", "1.536 s", "Native WordPiece, headers, ≤ 450 ceiling"],
            ["io.statiq.ingestion.SwaggerSplitterTest", "4", "0", "0", "0", "0.578 s", "Atomic JSON/YAML, 7-lvl DTO, cycle cap 10"],
            ["io.statiq.llm.LlmConfigBindingTest", "2", "0", "0", "0", "0.786 s", ".env binding, quoted key & placeholder reject"],
            ["io.statiq.llm.MermaidPostProcessorTest", "4", "0", "0", "0", "0.040 s", "Syntax healing, header guard, downgrade"],
            ["io.statiq.routing.LocalIntentRouterTest", "4", "0", "0", "0", "2.774 s", "4-intent ONNX, collision tie-break, 1-pass"],
            ["Total Backend Unit Suite", "21", "0", "0", "0", "12.347 s", "BUILD SUCCESS (exit code 0)"],
        ],
        [63.0, 11.0, 10.0, 10.0, 10.0, 16.0, 54.0],
        font_size=7.4, header_size=7.7, center_cols=[1, 2, 3, 4, 5], cell_pad=(36, 36, 52, 52),
    )

    add_table_caption(doc, "Table 5.3: Backend Integration Tests (@Testcontainers, PostgreSQL 16.16 — 16/16 Passed)")
    add_styled_table(
        doc,
        ["Test Class", "Run", "Fail", "Err", "Skip", "Time", "Primary Scope"],
        [
            ["io.statiq.api.ChatControllerIntegrationTest", "6", "0", "0", "0", "53.77 s", "User/Analyst, OOD refusal, failover/503"],
            ["io.statiq.ingestion.IngestionIntegrationTest", "1", "0", "0", "0", "26.93 s", "Idempotent startup ApplicationRunner"],
            ["io.statiq.retrieval.RetrievalServiceIntegrationTest", "4", "0", "0", "0", "22.99 s", "Hybrid RRF (104/Draft 010), penalty/boost"],
            ["io.statiq.SystemIntegrationTest", "5", "0", "0", "0", "29.21 s", "Flyway v1, /health, /status, thread pool"],
            ["Total Backend Integration Suite", "16", "0", "0", "0", "PG 16.16", "BUILD SUCCESS (exit code 0)"],
        ],
        [68.0, 11.0, 10.0, 10.0, 10.0, 15.0, 50.0],
        font_size=7.4, header_size=7.7, center_cols=[1, 2, 3, 4, 5], cell_pad=(36, 36, 52, 52),
    )

    add_table_caption(doc, "Table 5.4: Frontend Clickable UI Prototype Tests (Vitest v2.1.9 — 4/4 Passed, Total 22.44 s)")
    add_styled_table(
        doc,
        ["Test File (client/)", "Passed", "Time", "Primary Scope"],
        [
            ["src/__tests__/MermaidDiagram.test.tsx", "2 / 2", "241 ms", "Mermaid SVG render (startOnLoad=false), graceful fallback"],
            ["src/__tests__/App.test.tsx", "2 / 2", "2,084 ms", "Role toggle (user/analyst), OOD refusal card & history filter"],
            ["Total Frontend UI Prototype Suite", "4 / 4", "22.44 s", "Test Files: 2 passed (2) | Exit code 0"],
        ],
        [64.0, 18.0, 18.0, 74.0],
        font_size=7.6, header_size=7.8, center_cols=[1, 2], cell_pad=(36, 36, 56, 56),
    )

    add_p(
        doc,
        [("Observed Startup Telemetry (Maven logs): ", "b+primary"),
         ("LLM=", "b"), ("gemini-3.5-flash-lite", "c"), ("  •  Embeddings=", "b"),
         ("e5-small-v2-q (384D, 4 platform threads)", "c"), ("  •  Router=", "b"),
         ("LocalIntentRouter (4 anchor clusters)", "c"), ("  •  Schema=", "b"), ("Flyway v1", "c"),
         ("  •  Indexed Corpus=", "b"), ("4 documents / 24 segments", "c"), "."],
        size=8.6,
    )

    add_h2(doc, "5.3 Known PoC Limitations & Remaining Work (Weeks 5–10)")
    add_bullet(doc, [("Corpus Scale (W5, STATIQ-13): ", "b"), "PoC indexes 4 synthetic files (11 OpenAPI ops); expansion to 85 ops / >140 pp Markdown is scheduled in Sprint 2."])
    add_bullet(doc, [("Gemini 3.5 Flash-Lite Parameters (W6, STATIQ-14): ", "b"), "Default model is already gemini-3.5-flash-lite; Sprint 2 replaces deprecated sampling fields in GeminiLlmClient with thinking_level=MINIMAL + frozen system_instruction."])
    add_bullet(doc, [("UI Prototype Maturity (W7–W8, STATIQ-15): ", "b"), "client/ validates core flows only; full MVP UI polish, error banners, responsiveness, and E2E integration follow in Sprint 3."])
    add_bullet(doc, [("Performance & Baseline Benchmarks (W9, STATIQ-17/18): ", "b"), "250-query Naive Dense RAG comparison, Gatling (C=10, p95 ≤ 95 ms), and JFR zero-pinning audit execute in Sprint 4."])
    add_bullet(doc, [("Multi-Container Packaging (W10, STATIQ-20): ", "b"), "docker-compose.yml currently containerizes pgvector/pgvector:pg16 only; backend and frontend Dockerfiles follow in Week 10."])


# ---------------------------------------------------------------------------
# Section 6: UX / Clickable Prototype & API Examples (Figures 1–3)
# ---------------------------------------------------------------------------
def build_section_6(doc: Document) -> None:
    add_h1(doc, "6. UX / Clickable Prototype & API Examples", page_break=True)

    add_callout(
        doc,
        "Midterm Review / Week 4 Clickable Prototype Status",
        [[
            "The React + Vite + TypeScript application inside ", ("client/", "c"),
            " is delivered as a ", ("working clickable UI prototype for Midterm Review (Week 4)", "b+accent"),
            " validating all core interaction scenarios: ", ("User Mode", "b"), ", ", ("Analyst Mode", "b"),
            ", ", ("OOD Refusal ([INSUFFICIENT_CONTEXT])", "b"), ", and ", ("Mermaid SVG rendering with graceful fallback", "b"),
            ". Final visual polish, comprehensive error-banner hardening, responsive layout refinement, and full E2E integration are scheduled for ",
            ("Sprint 3 (Weeks 7–8, STATIQ-15)", "b+primary"), ".",
        ]],
        border_hex=HEX_ACCENT,
    )

    add_h2(doc, "6.1 Scenario 1 — Operational User Querying Workflow (User Mode)")
    add_p(
        doc,
        "Actor: Business Methodologist / Registry Operator. Mode: user (default). Query: \"What are the required steps to "
        "complete an annual balance submission, and how do I resolve error status 104?\" LocalIntentRouter routes to "
        "PROCESS_GUIDELINE. StatIQ returns narrative steps, a Mermaid stateDiagram-v2 workflow graphic, and exact source "
        "citation (core-regulations.md) while strictly suppressing raw JSON payloads, headers, and cURL snippets.",
        size=9.0,
    )
    add_figure(
        doc,
        "docs/assets/ui_proto_user.png",
        "Figure 1: Clickable UI Prototype — User Mode scenario (Midterm Review / Week 4; final polish Weeks 7–8).",
        max_width_in=3.6, max_height_in=4.7,
    )

    add_h2(doc, "6.2 Scenario 2 — Technical Integration Analyst (Analyst Mode)")
    add_p(
        doc,
        "Actor: System Analyst / Integration Engineer. Mode: analyst. Query: \"What endpoint submits the package, and what "
        "is the exact JSON body schema for package creation?\" LocalIntentRouter routes to API_REQUEST; RetrievalService "
        "fetches the atomic SwaggerSplitter chunk for POST /api/v1/packages/submit, returning full HTTP headers, "
        "ApplicationPackageDTO schema, status codes (201/400/401), and OpenAPI source citation.",
        size=9.0,
    )
    add_figure(
        doc,
        "docs/assets/ui_proto_analyst.png",
        "Figure 2: Clickable UI Prototype — Analyst Mode scenario (Midterm Review / Week 4; final polish Weeks 7–8).",
        max_width_in=2.9, max_height_in=4.6,
    )

    add_h2(doc, "6.3 Scenario 3 — Out-of-Domain Refusal ([INSUFFICIENT_CONTEXT])")
    add_p(
        doc,
        "When a query falls outside the ingested corpus (e.g., \"What is today\u2019s weather in Astana?\"), RetrievalService "
        "yields zero chunks above min-dense-similarity=0.65 (or the LLM emits [INSUFFICIENT_CONTEXT]). ChatController "
        "normalizes sources to [] and the UI prototype renders a clean refusal card — excluding the refusal turn from "
        "follow-up messages/history payloads to prevent context pollution.",
        size=9.0,
    )
    add_figure(
        doc,
        "docs/assets/ui_proto_ood.png",
        "Figure 3: Clickable UI Prototype — OOD Refusal ([INSUFFICIENT_CONTEXT]) scenario (Midterm Review / Week 4).",
        max_width_in=5.5, max_height_in=2.1,
    )

    add_h2(doc, "6.4 Scenario 4 — LLM Rate Limiting, Failover & Graceful Error State")
    add_p(
        doc,
        "If gemini-3.5-flash-lite returns HTTP 429, 503, or times out after 6000 ms, LlmClientOrchestrator executes "
        "exponential backoff (max-attempts=3, initial=250 ms, multiplier=2.0) and transparently fails over to Anthropic "
        "Claude 3.5 Sonnet (temperature=0.0), still delivering 200 OK JSON. Only when both providers fail does "
        "ChatController return HTTP 503 with ChatErrorResponse.",
        size=9.0,
    )

    add_h2(doc, "6.5 Programmatic REST API Contract & JSON Examples")
    add_code_block(
        doc,
        "POST /api/chat — Request Payload (accepts both 'messages' and 'history' synonym keys)",
        '{\n'
        '  "question": "What is the endpoint for uploading reporting packages and its schema?",\n'
        '  "mode": "analyst",\n'
        '  "messages": [\n'
        '    { "role": "user", "content": "Hello, I am integrating the submission service." },\n'
        '    { "role": "assistant", "content": "Hello. How can I assist with your integration?" }\n'
        '  ]\n'
        '}',
        font_size=7.2,
    )
    add_code_block(
        doc,
        "POST /api/chat — Grounded Response (200 OK, ChatResponse.java) & OOD Refusal (200 OK)",
        '// Grounded response\n'
        '{\n'
        '  "answer": "Endpoint Signature:\\nPOST /api/v1/packages/submit ... Source: [reporting-gateway-api.yaml]",\n'
        '  "intent": "API_REQUEST",\n'
        '  "sources": ["reporting-gateway-api.yaml"],\n'
        '  "latencyMs": 842\n'
        '}\n'
        '// Out-of-domain deterministic refusal\n'
        '{ "answer": "[INSUFFICIENT_CONTEXT]", "intent": "METHODOLOGY_REGULATION", "sources": [], "latencyMs": 41 }\n'
        '// Error response (400 Bad Request or 503 Service Unavailable — ChatErrorResponse.java)\n'
        '{ "error": "All configured LLM providers failed to generate a response", "status": 503 }',
        font_size=7.1,
    )
    add_code_block(
        doc,
        "GET /api/health (HealthResponse.java)  &  GET /api/status (SystemStatusResponse.java)",
        '// GET /api/health -> 200 OK\n'
        '{ "status": "UP", "service": "statiq-core" }\n'
        '// GET /api/status -> 200 OK (503 "degraded" if PostgreSQL/pgvector unavailable)\n'
        '{\n'
        '  "status": "ready", "database": "UP", "pgvectorEnabled": true,\n'
        '  "embeddingModel": "e5-small-v2-q", "embeddingDimension": 384,\n'
        '  "documentsLoaded": 4, "segmentsIndexed": 24\n'
        '}',
        font_size=7.2,
    )


# ---------------------------------------------------------------------------
# Section 7: Verification, Evaluation Plan & Research Protocol
# ---------------------------------------------------------------------------
def build_section_7(doc: Document) -> None:
    add_h1(doc, "7. Verification, Evaluation Plan & Research Protocol", page_break=True)

    add_h2(doc, "7.1 Four-Tier Quality Assurance Strategy")
    add_bullet(doc, [("Tier 1 — Algorithmic Unit Tests: ", "b+primary"), "In-memory deterministic tests without Docker/network: SwaggerSplitterTest, DocumentIndexerTest, OnnxEmbeddingServiceTest, LocalIntentRouterTest, MermaidPostProcessorTest, LlmConfigBindingTest (21/21 passed)."])
    add_bullet(doc, [("Tier 2 — Subsystem Integration Tests (@Testcontainers, pgvector:pg16): ", "b+primary"), "RetrievalServiceIntegrationTest (RRF k=60, penalty/boost, no double-embed), IngestionIntegrationTest (idempotent ApplicationRunner), SystemIntegrationTest (Flyway v1, /health, /status, platform-thread bean)."])
    add_bullet(doc, [("Tier 3 — End-to-End REST Contract & UI Prototype Tests: ", "b+primary"), "ChatControllerIntegrationTest (MockMvc: User/Analyst formatting, [INSUFFICIENT_CONTEXT], retry/failover/503) plus Vitest checks (App.test.tsx, MermaidDiagram.test.tsx)."])
    add_bullet(doc, [("Tier 4 — Empirical Benchmark Suite (Weeks 9): ", "b+primary"), "Automated harness comparing StatIQ vs. Naive Dense RAG baseline across 250 ground-truth queries + Gatling load & JFR profiling."])

    add_h2(doc, "7.2 Quantitative Outcome Metrics & Target SLAs")
    add_bullet(doc, [("Recall@K (K ∈ {3, 5}): ", "b+primary"), "Recall@K = (1 / |Q|) · ∑ I(rank_q ≤ K).   Target: Recall@3 ≥ 90%, Recall@5 ≥ 95%."])
    add_bullet(doc, [("Mean Reciprocal Rank (MRR): ", "b+primary"), "MRR = (1 / |Q|) · ∑ (1 / rank_q).   Target: MRR ≥ 0.85."])
    add_bullet(doc, [("Parameter Accuracy Rate (A_p): ", "b+primary"), "Exact HTTP method, route path, and parameter match vs. OpenAPI contract.   Target: A_p ≥ 95% (drift ≤ 5%)."])
    add_bullet(doc, [("Source Citation Completeness (C_src): ", "b+primary"), "Grounded responses citing verified files.   Target: C_src = 100%."])
    add_bullet(doc, [("Domain Grounding Transparency (T_ood): ", "b+primary"), "Deterministic [INSUFFICIENT_CONTEXT] emission on 50 negative OOD prompts.   Target: T_ood ≥ 95%."])

    add_table_caption(doc, "Table 7.1: Pre-Generation & Interactive Latency SLAs (C = 10, Post-50 Warm-Up)")
    add_styled_table(
        doc,
        ["Pipeline Stage", "Measurement Scope", "Target (p95)"],
        [
            ["Semantic Intent & ONNX Vectorization", "In-process e5-small-v2-q embedding + 4-cluster cosine scoring", "≤ 25 ms"],
            ["Database Retrieval & RRF Re-Ranking", "pgvector HNSW + tsvector GIN parallel CTE + domain multipliers", "≤ 35 ms"],
            ["Application & Prompt Overhead", "Spring Boot dispatch, JSON serialization, PromptBuilder assembly", "≤ 35 ms"],
            ["Total Pre-Generation Latency", "Full retrieval + prompt assembly pipeline (500 measured requests)", "≤ 95 ms"],
            ["End-to-End Interactive Roundtrip", "Full sync JSON response incl. external LLM API call", "≤ 3000 ms"],
        ],
        [58.0, 90.0, 26.0],
        font_size=7.9, center_cols=[2], cell_pad=(40, 40, 62, 62),
    )

    add_h2(doc, "7.3 Reference Environment, Corpus Expansion & Query Suite (N = 250)")
    add_bullet(doc, [("Hardware Reference Node: ", "b"), "4 dedicated vCPUs (x86_64, 2.8 GHz, AVX2), 8 GB RAM (JVM -Xms2g -Xmx4g), NVMe SSD, Ubuntu 22.04 LTS, OpenJDK 21 (Temurin), PostgreSQL 16 + pgvector (shared_buffers = 1GB, work_mem = 64MB)."])
    add_bullet(doc, [("Corpus Expansion (PoC → Sprint 2, STATIQ-13): ", "b"), "From 4 synthetic PoC files (11 ops, ~38 KB) to 85 OpenAPI 3.0 HTTP operations (nested DTOs up to depth 10 + cyclic $ref) and >140 pages of synthetic Markdown manuals (zero PII)."])
    add_bullet(doc, [("Evaluation Query Suite (N = 250, STATIQ-16): ", "b"), "50 Exact Alphanumeric/Code queries (e.g., 404, 503, 104) + 75 API Schema queries + 75 Regulatory Guideline queries + 50 Out-of-Domain / Negative prompts."])

    add_h2(doc, "7.4 Naive Dense RAG Baseline [1] & Comparative Hypotheses")
    add_table_caption(doc, "Table 7.2: Systematic Hypotheses — Naive Dense RAG Baseline vs. StatIQ")
    add_styled_table(
        doc,
        ["Evaluation Dimension", "Naive Dense RAG Baseline [1]", "StatIQ (Proposed)", "Target Hypothesis"],
        [
            ["Alphanumeric Code Retrieval", "Vector dilution misses exact codes/IDs.", "Hybrid tsvector GIN + RRF + exact tokens.", "≥ 25% higher Recall@3 on code queries."],
            ["OpenAPI Contract Integrity", "512-token flat slicing breaks JSON brackets.", "SwaggerSplitter atomic HTTP ops (depth ≤ 10).", "Param error rate drops from >15% to <5%."],
            ["Prompt Context Pollution", "Global unfiltered search injects API code.", "LocalIntentRouter isolates domain silos.", "≥ 20% increase in MRR via noise removal."],
            ["Role-Adaptive Formatting", "Uniform verbose prose for all personas.", "PromptBuilder User vs. Analyst modes.", "100% role-compliant formatting."],
        ],
        [36.0, 44.0, 46.0, 48.0],
        font_size=7.7, cell_pad=(38, 38, 56, 56),
    )

    add_h2(doc, "7.5 Pre-Experiment Research Protocol (Locked as of Week 4 — 21 December 2026)")
    add_table_caption(doc, "Table 7.3: Frozen Experimental Parameters & Statistical Tests (No Post-Hoc Tuning)")
    add_styled_table(
        doc,
        ["Protocol Component", "Locked Specification"],
        [
            ["Dataset & Ground-Truth Lock", "85-op OpenAPI + >140 pp Markdown corpus (STATIQ-13) and frozen 250-query JSONL manifest with SHA-256 hash committed prior to benchmarking (STATIQ-16). Fields: query_id, category, intent_gold, relevant_sources[], required_params[], expected_refusal."],
            ["Baseline Lock", "Identical e5-small-v2-q embeddings, pgvector HNSW, and LLM provider; differs strictly in chunking (512 tokens, 50 overlap, flat text), retrieval (pure cosine k-NN, K=5, no tsvector), routing (none), and prompting (uniform template)."],
            ["Statistical Tests (α = 0.05)", "Continuous/ranked IR metrics (MRR, Recall@3, Recall@5): paired bootstrap resampling (10,000 resamples, 95% CI, two-sided p-value for Δ = StatIQ − Baseline). Paired binary outcomes (A_p, OOD Refusal, Role Compliance): McNemar\u2019s exact test on discordant pairs (b, c)."],
            ["LLM & Runtime Lock", "Primary: gemini-3.5-flash-lite with thinking_level=MINIMAL + frozen system_instruction. Fallback: claude-3-5-sonnet-latest with temperature=0.0. Fixed RRF k=60; logged multipliers (0.45, 1.25, 1.15)."],
            ["Latency Measurement Lock", "Reference 4-vCPU / 8 GB RAM / NVMe node; 50 warm-up requests excluded; 500 measured at C=10; report median, p95, p99 pre-generation latency and JFR jdk.VirtualThreadPinned event count."],
        ],
        [44.0, 130.0],
        font_size=7.8, cell_pad=(38, 38, 60, 60),
    )


# ---------------------------------------------------------------------------
# Section 8: Project Plan, Effort Estimate (150 h) & Sprint Plan Weeks 5–10
# ---------------------------------------------------------------------------
def build_section_8(doc: Document) -> None:
    add_h1(doc, "8. Project Plan, Effort Estimate (150 h) & Sprint Plan Weeks 5–10", page_break=True)

    add_h2(doc, "8.1 Sequential Milestone Roadmap & Dependency Graph (Weeks 1–10)")
    add_bullet(doc, [("M1 — PA1 Baseline (Git tag: pa1, Week 3, 45 h): ", "b+primary"), "Proposal, interviews, 15-source literature review, system/tech comparisons, initial SRS/architecture/verification baselines (STATIQ-1..11)."])
    add_bullet(doc, [("M2 — PA2 Design Review (Target tag: pa2, Week 4, 15 h; deadline 27 Dec 2026): ", "b+primary"), "Updated SRS + Backlog + RTM, ISO 29148/42010 check, 7 diagrams, 4 ADRs, verified core PoC (41/41 tests), clickable UI prototype, Sprint Plan W5–W10, quantitative/financial Risk Register (STATIQ-12)."])
    add_bullet(doc, [("M3 — Final Defense (Git tag: final-defense, Week 10, 90 h remaining): ", "b+primary"), "Expanded 85-op corpus, full MVP UI, locked 250-query + 50-OOD benchmark vs. Naive Dense RAG, Gatling/JFR audit, multi-container Docker Compose, finalized thesis (STATIQ-13..20)."])

    add_figure(
        doc,
        DEP_GRAPH_PATH,
        "Figure 4: StatIQ Capstone Dependency Network (Weeks 1–10, Critical Path Highlighted in Terracotta).",
        max_width_in=6.7, max_height_in=3.4,
    )

    add_h2(doc, "8.2 Effort Estimate per Major Phase (150-Hour Budget)")
    add_table_caption(doc, "Table 8.1: Capstone Effort Allocation (Weeks 1–10 × 15 h/week = 150 Hours)")
    add_styled_table(
        doc,
        ["Phase / Track", "Tasks Covered", "Hours", "Share"],
        [
            ["PA1 — Discovery, Literature & Baselines (W1–W3)", "STATIQ-1 (6h), 2 (7h), 3 (7h), 4 (4h), 5 (4h), 6 (5h), 7 (4h), 8 (3h), 9 (2h), 10 (2h), 11 (1h)", "45", "30.0%"],
            ["PA2 — Core PoC & Design Review (W4)", "STATIQ-12: DB/Flyway PoC (6h), ONNX/FixedThreadPool PoC (5h), PA2 Design/ADR/Risk (4h)", "15", "10.0%"],
            ["Sprint 2 — Corpus & Backend Hardening (W5–W6)", "STATIQ-13 (15h), STATIQ-14 (15h)", "30", "20.0%"],
            ["Sprint 3 — Full MVP UI & Dataset (W7–W8)", "STATIQ-15 (18h), STATIQ-16 (12h)", "30", "20.0%"],
            ["Sprint 4 — Benchmarks, Docker & Defense (W9–W10)", "STATIQ-17 (10h), STATIQ-18 (6h), STATIQ-19 (8h), STATIQ-20 (6h)", "30", "20.0%"],
            ["Total Capstone Effort", "STATIQ-1..STATIQ-20 (Weeks 1–10)", "150", "100.0%"],
        ],
        [66.0, 78.0, 15.0, 15.0],
        font_size=7.9, center_cols=[2, 3], cell_pad=(40, 40, 58, 58),
    )

    add_h2(doc, "8.3 Sprint Plan for Remaining Weeks (Weeks 5–10, 90 Hours)")
    add_table_caption(doc, "Table 8.2: Detailed Sprint Goals, Tasks, and Exit Criteria (Definition of Done)")
    add_styled_table(
        doc,
        ["Sprint & Window", "Hrs", "Sprint Goal", "Tasks & Key Deliverables", "Definition of Done (Exit Criteria)"],
        [
            ["Sprint 2\nWeeks 5–6", "30", "Scale corpus to benchmark size & harden backend routing/LLM.",
             "STATIQ-13 (15h): Harden SwaggerSplitter / DocumentIndexer + expand to 85 OpenAPI ops & >140 pp MD.  STATIQ-14 (15h): Tune RRF/anchors; align GeminiLlmClient to thinking_level=MINIMAL + frozen system_instruction.",
             "100% ingestion with 0 StackOverflowError and 0 chunks > 450 tokens; 37/37 backend unit + Testcontainers tests passing on Docker."],
            ["Sprint 3\nWeeks 7–8", "30", "Graduate client/ to full MVP UI & lock evaluation dataset.",
             "STATIQ-15 (18h): Responsive UI polish, graceful failover/503 banners, skeleton loaders, Mermaid zoom/fallback, E2E + Vitest.  STATIQ-16 (12h): Author & SHA-256 lock 250-query + 50-OOD suite.",
             "Full UI flows verified live against Spring Boot; npm run build & npm test green; frozen JSONL manifest committed pre-experiment."],
            ["Sprint 4\nWeeks 9–10", "30", "Run locked empirical evaluation, containerize stack & defend.",
             "STATIQ-17 (10h): StatIQ vs. Naive Dense RAG benchmark (bootstrap/McNemar).  STATIQ-18 (6h): Gatling C=10, heap & JFR audit.  STATIQ-19 (8h): Supervisor reviews, thesis & deck.  STATIQ-20 (6h): Full Docker Compose & secret audit.",
             "All FR/NFR thresholds demonstrated or gaps explained transparently; clean docker compose up verified; tag final-defense ready."],
        ],
        [24.0, 10.0, 34.0, 62.0, 44.0],
        font_size=7.6, center_cols=[0, 1], cell_pad=(40, 40, 56, 56),
    )


# ---------------------------------------------------------------------------
# Section 9: Quantitative & Financial Risk Register (LANDSCAPE — All 7 Fields)
# ---------------------------------------------------------------------------
def build_section_9(doc: Document) -> None:
    add_landscape_section(doc)
    add_h1(doc, "9. Quantitative & Financial Risk Register")

    add_callout(
        doc,
        "Valuation Assumptions, Probability/Impact Scales & EMV Formula",
        [[
            ("Opportunity-Cost Engineering Rate: ", "b+primary"), "$15.00 / hour (7,500 KZT / hour at reference rate 1 USD = 500 KZT).   ",
            ("Direct Expenditure Categories: ", "b+primary"), "Paid LLM API tokens (gemini-3.5-flash-lite primary + claude-3-5-sonnet-latest fallback) and optional temporary cloud VM compute for isolated 4-vCPU / 8 GB RAM load benchmarks.   ",
            ("Probability Scale (P): ", "b"), "1 = ≤15%, 2 = 16–30%, 3 = 31–45%, 4 = 46–65%, 5 = >65%.   ",
            ("Impact Scale (I): ", "b"), "1 = Minimal, 2 = Minor, 3 = Moderate, 4 = Major, 5 = Critical.   ",
            ("Expected Monetary Value (EMV): ", "b+accent"), "EMV = P_decimal × Cost Estimate (reported in USD and KZT).",
        ]],
        usable_width_mm=LANDSCAPE_USABLE_MM,
        border_hex=HEX_ACCENT,
    )

    add_table_caption(doc, "Table 9.1: Quantitative & Financial Risk Register — All 7 Mandatory PA2 Fields (RSK-01..RSK-08)")
    rsk_rows = [
        ["RSK-01", "EXT — LLM API Rate Limiting & Outages: Primary gemini-3.5-flash-lite returns HTTP 429/503 or times out during live demos or benchmarks.",
         "40%\n(3/5)", "5/5\n(Critical)", "6 h rework ($90) + $10 backup API\nTotal: $100 (50,000 KZT)\nEMV: $40.00 (20,000 KZT)",
         "Aldiyar Khassenov\n(consult: Islam Omirzak)", "Mitigation: LlmClientOrchestrator retry + exponential backoff + Anthropic Claude fallback (FR-08).\nContingency: Recorded deterministic mock fixture for offline demo backup."],
        ["RSK-02", "TECH — Project Loom Carrier-Thread Pinning: Native ONNX JNI blocks Virtual Thread carriers, inflating p95 latency above 95 ms.",
         "30%\n(3/5)", "4/5\n(Major)", "12 h rework ($180)\nTotal: $180 (90,000 KZT)\nEMV: $54.00 (27,000 KZT)",
         "Aldiyar Khassenov", "Mitigation: Dedicated FixedThreadPool sized to CPU cores (ADR-02); JFR jdk.VirtualThreadPinned audit (STATIQ-18).\nContingency: Offload ONNX runtime to local Unix-socket sidecar container."],
        ["RSK-03", "TECH — OpenAPI Schema Fragmentation & Heap Bloat: Expanding corpus to 85 ops with deep $ref graphs triggers heap > 1500 MB.",
         "20%\n(2/5)", "4/5\n(Major)", "8 h rework ($120)\nTotal: $120 (60,000 KZT)\nEMV: $24.00 (12,000 KZT)",
         "Aldiyar Khassenov", "Mitigation: Two-pass streaming Jackson parser, visited_refs cycle guard, max depth 10 (FR-01).\nContingency: Degrade to endpoint-summary metadata indexing for ultra-deep optional branches."],
        ["RSK-04", "SCHED — Scope Creep & Overextension: Attempting post-MVP extensions (SSE, POST /api/ingest, OCR) threatens Week 10 deadline.",
         "35%\n(3/5)", "3/5\n(Moderate)", "10 h schedule slip ($150)\nTotal: $150 (75,000 KZT)\nEMV: $52.50 (26,250 KZT)",
         "Aldiyar Khassenov\n(consult: Islam Omirzak)", "Mitigation: Strict MoSCoW gate (requirements.md §1.2, §5); SSE & POST /api/ingest locked Out-of-Scope.\nContingency: Defer non-critical UI animations; prioritize benchmark & Docker reproducibility."],
        ["RSK-05", "OPS — Benchmark Environment Variance & Flakiness: Background OS load skews Gatling p95 latency or PostgreSQL cache warmth.",
         "25%\n(2/5)", "4/5\n(Major)", "6 h re-runs ($90)\nTotal: $90 (45,000 KZT)\nEMV: $22.50 (11,250 KZT)",
         "Aldiyar Khassenov", "Mitigation: Locked 50 warm-up + 500 measured runs on fixed 4-vCPU / 8 GB RAM profile (verification_plan.md §4).\nContingency: Repeat in quiet window; report median, p95, p99, and 95% bootstrap CI."],
        ["RSK-06", "SCHED — Supervisor Feedback / Standards Misalignment: Late objections to ISO 29148/42010 alignment or design require rework.",
         "20%\n(2/5)", "4/5\n(Major)", "8 h revision ($120)\nTotal: $120 (60,000 KZT)\nEMV: $24.00 (12,000 KZT)",
         "Aldiyar Khassenov\n(consult: Islam Omirzak)", "Mitigation: Early PA2 Standards Check (docs/standards_check.md) & review log (docs/supervisor_feedback.md).\nContingency: Promote supervisor requests to P0 blocker tickets on YouTrack immediately."],
        ["RSK-07", "FIN — LLM API Quota & Token Budget Overrun: Repeated 250-query + 50-OOD + baseline sweeps + retries exceed planned API budget.",
         "45%\n(3/5)", "3/5\n(Moderate)", "$60 direct API + 2 h tuning ($30)\nTotal: $90 (45,000 KZT)\nEMV: $40.50 (20,250 KZT)",
         "Aldiyar Khassenov", "Mitigation: Cost-efficient gemini-3.5-flash-lite (thinking_level=MINIMAL), max output 2048 tokens, 10-query dry run, billing alerts.\nContingency: Cache raw LLM outputs per run ID; restrict Claude fallback to genuine primary failures."],
        ["RSK-08", "FIN — Unplanned Cloud / Compute Provisioning Costs: Local host cannot isolate 4 vCPU / 8 GB RAM for PostgreSQL + Gatling load runs.",
         "30%\n(2/5)", "3/5\n(Moderate)", "$40 cloud VM + 4 h setup ($60)\nTotal: $100 (50,000 KZT)\nEMV: $30.00 (15,000 KZT)",
         "Aldiyar Khassenov", "Mitigation: Enforce Docker CPU/memory limits locally (--cpus=4 --memory=8g) and stop idle containers promptly.\nContingency: Ephemeral spot/on-demand Linux VM only for 2–4 h Week 9 benchmark window (cap ≤ $40)."],
        ["Aggregate", "Total Portfolio Risk Exposure (Sum of RSK-01..RSK-08)", "—", "—",
         "Total EMV: $287.50 (143,750 KZT)\n$43.00 direct API/VM + $244.50 rework", "Aldiyar Khassenov",
         "EMV Sum: 40.00 + 54.00 + 24.00 + 52.50 + 22.50 + 24.00 + 40.50 + 30.00 = $287.50 (143,750 KZT)."],
    ]
    add_styled_table(
        doc,
        ["ID", "Description (with Category)", "Prob.", "Impact", "Cost Estimate & EMV (USD / KZT)", "Owner", "Response (Mitigation & Contingency)"],
        rsk_rows,
        [15.0, 62.0, 14.0, 16.0, 48.0, 31.0, 81.0],
        font_size=7.4, header_size=7.8, center_cols=[0, 2, 3], cell_pad=(38, 38, 52, 52),
    )

    add_portrait_section(doc)


# ---------------------------------------------------------------------------
# Section 10: Project Management Evidence (NO Empty PA2 Supervisor Section!)
# ---------------------------------------------------------------------------
def build_section_10(doc: Document) -> None:
    add_h1(doc, "10. Project Management Evidence")

    add_h2(doc, "10.1 Git Governance & Bidirectional Traceability")
    add_p(
        doc,
        [("Repository: ", "b+primary"), ("https://github.com/AldiyarMaget/StatiQ-Diploma", "c"),
         ("  •  Active Branch: ", "b+primary"), ("capstone/pa2", "c"),
         ("  •  Completed Tag: ", "b+primary"), ("pa1", "c"),
         ("  •  Target Tag: ", "b+primary"), ("pa2", "c"),
         (" (applied strictly after final report audit). Direct commits to ", "b"), ("main", "c"),
         (" are prohibited; all task work follows ", "b"), ("STATIQ-{ID}-{name}", "c"),
         (" feature branches, structured commit prefixes (", "b"), ("STATIQ-{ID}: ...", "c"),
         ("), and reviewed Pull Requests. Local files (", "b"), (".env", "c"), ", ", ("AGENTS.md", "c"),
         (") remain excluded via ", "b"), (".gitignore", "c"), "."],
        size=8.9,
    )

    add_h2(doc, "10.2 Updated YouTrack Task Board Status (STATIQ-1..STATIQ-20)")
    add_p(
        doc,
        "Statuses below exactly match the current Week 4 PA2 YouTrack Kanban Board snapshot (Figure 5): "
        "STATIQ-1..STATIQ-15 are Done (with STATIQ-12..14 delivered as verified backend PoC slices and STATIQ-15 as "
        "the working clickable UI prototype scheduled for Weeks 7–8 final polish), STATIQ-16 is In Progress, and "
        "STATIQ-17..STATIQ-20 are To Do.",
        size=8.9,
    )
    add_table_caption(doc, "Table 10.1: Full Project Task Board Status (STATIQ-1..STATIQ-20, 150 Hours)")
    yt_rows = [
        ["STATIQ-1", "Define project proposal and engineering scope", "AK", "6", "Done", "docs/proposal.md"],
        ["STATIQ-2", "Conduct user interviews & empirical evidence", "AK", "7", "Done", "docs/interviews.md"],
        ["STATIQ-3", "Critical literature review (15 IEEE sources)", "AK", "7", "Done", "docs/literature_review.md"],
        ["STATIQ-4", "Comparative benchmark of existing systems", "AK", "4", "Done", "docs/system_comparison.md"],
        ["STATIQ-5", "Technology trade-off analysis & constraints", "AK", "4", "Done", "docs/tech_comparison.md"],
        ["STATIQ-6", "Formalize SRS (FR/NFR, MoSCoW, backlog, RTM)", "AK", "5", "Done", "docs/requirements.md"],
        ["STATIQ-7", "Design architecture models & 7 diagrams", "AK", "4", "Done", "docs/architecture.md, diagrams/"],
        ["STATIQ-8", "Prepare UX wireframes & API contracts", "AK", "3", "Done", "docs/prototype_ux.md"],
        ["STATIQ-9", "Define verification plan & eval methodology", "AK", "2", "Done", "docs/verification_plan.md"],
        ["STATIQ-10", "Establish roadmap, estimates & risk register", "AK", "2", "Done", "docs/project_management.md"],
        ["STATIQ-11", "Record academic supervisor feedback (PA1)", "AK/IO", "1", "Done", "docs/supervisor_feedback.md"],
        ["STATIQ-12", "Core PoC scaffold (DB/Flyway/ONNX) + PA2 pkg", "AK", "15", "Done", "V1 SQL, Onnx, ADRs, PoC"],
        ["STATIQ-13", "Ingestion pipeline (PoC; W5 85-op expansion)", "AK", "15", "Done", "SwaggerSplitter, DocIndexer"],
        ["STATIQ-14", "RRF/Router & LLM failover (PoC; W6 tuning)", "AK", "15", "Done", "Router, Retrieval, LLM"],
        ["STATIQ-15", "React/Vite clickable UI proto (W7–W8 polish)", "AK", "18", "Done", "client/, Vitest (4/4)"],
        ["STATIQ-16", "Curate & SHA-256 lock 250-query + 50-OOD set", "AK", "12", "In Progress", "Eval JSONL manifest"],
        ["STATIQ-17", "Benchmark vs. Naive Dense RAG (stat. tests)", "AK", "10", "To Do", "Benchmark Report (W9)"],
        ["STATIQ-18", "Gatling C=10, VisualVM heap & JFR audit", "AK", "6", "To Do", "Gatling & JFR logs (W9)"],
        ["STATIQ-19", "Supervisor reviews, thesis & defense deck", "AK/IO", "8", "To Do", "Final Thesis & Deck (W10)"],
        ["STATIQ-20", "Multi-container Docker Compose & secret scan", "AK", "6", "To Do", "Dockerfiles, Audit (W10)"],
        ["Total", "All Project Tasks (STATIQ-1..STATIQ-20)", "AK/IO", "150", "15/1/4", "Weeks 1–10 × 15 h/week"],
    ]
    add_styled_table(
        doc,
        ["Issue ID", "Task Title", "Owner", "Hrs", "Status", "Deliverable / Artifact"],
        yt_rows,
        [20.0, 68.0, 13.0, 10.0, 21.0, 42.0],
        font_size=7.4, header_size=7.7, center_cols=[0, 2, 3, 4], cell_pad=(30, 30, 48, 48),
    )

    add_figure(
        doc,
        "docs/assets/youtrack_board.png",
        "Figure 5: StatIQ YouTrack Cloud Kanban Board Snapshot (Week 4 PA2: STATIQ-1..15 Done, STATIQ-16 In Progress, STATIQ-17..20 To Do).",
        max_width_in=6.6, max_height_in=2.8,
    )

    add_h2(doc, "10.3 Responsibility Allocation Matrix (RACI)")
    add_table_caption(doc, "Table 10.2: RACI Matrix (AK = Aldiyar Khassenov, IO = Islam Omirzak, EC = Examination Committee)")
    add_styled_table(
        doc,
        ["Project Activity / Deliverable", "AK (Arch/Core)", "AK (QA/Int.)", "IO (Supv.)", "EC (Comm.)"],
        [
            ["Problem Statement, Proposal & Literature Review", "A / R", "C", "C", "I"],
            ["SRS, Architecture, ADRs & 7 Structural Diagrams", "A / R", "R", "C", "I"],
            ["OpenAPI AST Ingestion, Hybrid Search & Semantic Router", "A / R", "R", "I", "I"],
            ["React Web Client & Mermaid SVG Visualization", "A / R", "R", "I", "I"],
            ["Empirical Benchmarking (MRR, Recall@K, Gatling/JFR)", "R", "A / R", "C", "I"],
            ["Git Hygiene, Traceability & YouTrack Board Audits", "A / R", "R", "C", "I"],
            ["Academic Supervision & PA1 Endorsement Log", "R", "R", "A", "I"],
            ["Milestone & Final Defense Evaluation / Grading", "I", "I", "C", "A"],
        ],
        [82.0, 23.0, 23.0, 23.0, 23.0],
        font_size=7.6, center_cols=[1, 2, 3, 4], cell_pad=(34, 34, 52, 52),
    )
    add_p(
        doc,
        [("Note on Supervisor Feedback: ", "b+muted"),
         ("The endorsed PA1 supervisor review statement from Islam Omirzak and the closed 5-item feedback matrix remain documented in ", "i+muted"),
         ("docs/supervisor_feedback.md", "c+muted"),
         (". By agreement with the course instructor, no separate PA2 supervisor feedback section is required in this submission.", "i+muted")],
        size=8.4,
    )


# ---------------------------------------------------------------------------
# Section 11: AI Use Statement
# ---------------------------------------------------------------------------
def build_section_11(doc: Document) -> None:
    add_h1(doc, "11. AI Use Statement", page_break=True)

    add_callout(
        doc,
        "Academic Integrity & Generative AI Disclosure (Astana IT University)",
        [[
            "In accordance with Astana IT University academic integrity guidelines, all system architecture, empirical research, stakeholder interviews, scope decisions, code design, test verification, EMV calculations, and bibliographic verifications in StatIQ were executed and owned personally by the student (",
            ("Aldiyar Khassenov", "b+primary"),
            "). Generative AI tools (", ("Gemini", "b"), " and an ", ("AI coding/documentation agent", "b"),
            ") were used ", ("strictly as supportive, assistive instruments", "b+accent"),
            " for cross-document consistency auditing, editorial proofreading, table/diagram formatting, IEEE citation alignment, and scaffolding helper scripts. Full task-level disclosure and key prompts are archived in ",
            ("docs/ai-log.md", "c"), " and summarized in ", ("README.md", "c"), ".",
        ]],
    )

    add_table_caption(doc, "Table 11.1: Structured AI Tool Usage Log (PA1 & PA2 — from docs/ai-log.md)")
    add_styled_table(
        doc,
        ["Milestone / Activity", "AI Tool", "Assistive Purpose", "Human Verification & Ownership"],
        [
            ["PA1: Cross-Document Audit", "Gemini", "Flagged internal contradictions (latency SLA, sync JSON, 50 OOD prompts, ./documents runner).", "Student decided canonical MVP contracts and approved all edits."],
            ["PA1: IEEE & Formatting", "AI Docs Agent", "Table structuring, APA → IEEE [1]..[15] conversion, KPI table sync.", "Student verified every author, venue, year, DOI, and URL manually."],
            ["PA1: Phrasing Polish", "Gemini / Agent", "English academic phrasing & proofreading of translated interview notes.", "Student supplied raw interviews and removed unsupported claims."],
            ["PA2: Gap Audit & Structuring", "Gemini / Agent", "Audited repo vs. PA2 rubric; drafted structured Markdown templates for standards_check, ADRs, poc_report, backlog/RTM, and risks.", "Student validated every claim against Java/SQL/TS files and verified EMV math ($15/h, 500 KZT/USD)."],
            ["PA2: Diagram & Test Support", "Gemini / Agent", "Synced 4 .mmd + drafted 3 new .mmd diagrams and PNGs; ran Maven/Vitest commands and logged exact outputs.", "Student visually inspected all 7 diagrams and reproduced 41/41 passing tests on Docker Desktop."],
        ],
        [38.0, 22.0, 56.0, 58.0],
        font_size=7.6, cell_pad=(36, 36, 54, 54),
    )

    add_h2(doc, "11.1 Key Prompts Archive Summary (Full Archive in docs/ai-log.md §5)")
    add_bullet(doc, [("PA1 — Cross-Document Consistency Audit: ", "b+primary"), "\"Audit docs/proposal.md, requirements.md, architecture.md, verification_plan.md, and prototype_ux.md for internal contradictions on API response mode, latency SLA, OOD test count, and ingestion flow. Flag each conflict without inventing numbers.\""], size=8.6)
    add_bullet(doc, [("PA1 — IEEE Citation Standardization: ", "b+primary"), "\"Convert APA-style inline citations across docs/ into IEEE numeric style [1]..[15] and check table formatting; I will verify every author, venue, year, DOI, and URL manually.\""], size=8.6)
    add_bullet(doc, [("PA2 — Read-Only Gap Audit (11 Rubric Blocks): ", "b+primary"), "\"Act as a read-only technical auditor against the attached PA2 rubric (30 pts). Report [OK/PARTIAL/MISSING] gaps across Git, SRS/Backlog, Standards Check, Diagrams, ADRs, PoC/tests, UX, Verification Protocol, Project Plan/Financial Risks, AI Log/Feedback, and Top Gaps.\""], size=8.6)
    add_bullet(doc, [("PA2 — Artifact Alignment & Report Assembly: ", "b+primary"), "\"Execute PA2 updates strictly on capstone/pa2 (no changes to main, STATIQ-*, or tag pa1; exclude AGENTS.md and .env). Run real tests, sync all 7 diagrams, author 4 ADRs, lock the evaluation protocol, build the 150h Sprint Plan + EMV Risk Register, and assemble the final report.\""], size=8.6)


# ---------------------------------------------------------------------------
# Section 12: References (IEEE Style — 15 Academic + 2 ISO Standards)
# ---------------------------------------------------------------------------
def build_section_12(doc: Document) -> None:
    add_h1(doc, "12. References (IEEE Style)")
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
        '[16] ISO/IEC/IEEE International Standard \u2014 Systems and software engineering \u2014 Life cycle processes \u2014 Requirements engineering, ISO/IEC/IEEE 29148:2018(E), Nov. 2018.',
        '[17] ISO/IEC/IEEE International Standard \u2014 Software, systems and enterprise \u2014 Architecture description, ISO/IEC/IEEE 42010:2022(E), Nov. 2022.',
    ]
    for ref in refs:
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Inches(0.32)
        p.paragraph_format.first_line_indent = Inches(-0.32)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(2.8)
        p.paragraph_format.line_spacing = 1.11
        idx_end = ref.index("]") + 1
        add_rich_runs(p, [(ref[:idx_end], "b+primary"), (ref[idx_end:], "")], base_size=8.6)

    add_h2(doc, "Official Documentation of Compared Systems (Verified: December 2026)")
    for sd in (
        [("Dify.ai (v1.x): ", "b+primary"), ("https://github.com/langgenius/dify", "c"), " | ", ("https://docs.dify.ai", "c")],
        [("RAGFlow (InfiniFlow): ", "b+primary"), ("https://github.com/infiniflow/ragflow", "c"), " | ", ("https://github.com/infiniflow/ragflow-docs", "c")],
        [("Swagger UI & Redoc: ", "b+primary"), ("https://swagger.io/tools/swagger-ui/", "c"), " | ", ("https://redocly.com/redoc", "c")],
    ):
        add_bullet(doc, sd, size=8.5)


# ---------------------------------------------------------------------------
# Word COM Field / TOC Updater & Automated Quality Audit
# ---------------------------------------------------------------------------
def update_fields_via_word_com(docx_path: Path) -> int:
    """Open docx in headless Microsoft Word, update TOC + all fields, save, return page count."""
    import win32com.client as win32

    word = win32.DispatchEx("Word.Application")
    word.Visible = False
    word.DisplayAlerts = 0
    doc = None
    try:
        doc = word.Documents.Open(str(docx_path.resolve()))
        # Update body fields and tables of contents
        for toc in doc.TablesOfContents:
            toc.Update()
        doc.Fields.Update()
        # Update headers & footers across all sections
        for sec in doc.Sections:
            for hf in (
                sec.Headers(1), sec.Headers(2), sec.Headers(3),
                sec.Footers(1), sec.Footers(2), sec.Footers(3),
            ):
                try:
                    hf.Range.Fields.Update()
                except Exception:
                    pass
        for toc in doc.TablesOfContents:
            toc.UpdatePageNumbers()
        # Re-read exact page count (wdStatisticPages = 2)
        doc.Repaginate()
        page_count = int(doc.ComputeStatistics(2))
        doc.Save()
        return page_count
    finally:
        if doc is not None:
            doc.Close(SaveChanges=False)
        word.Quit()


def sanitize_blue_after_word_com(docx_path: Path) -> int:
    """Strip any blue HEX or themeColor injected by Word COM TOC update."""
    tmp_path = docx_path.with_suffix(".tmp.docx")
    replaced = 0
    hex_pat = re.compile(r'w:val="(' + "|".join(sorted(FORBIDDEN_BLUE_HEX)) + r')"', re.IGNORECASE)
    theme_pat = re.compile(r'\s+w:theme(?:Color|Shade|Tint)="[^"]*"')

    with zipfile.ZipFile(docx_path, "r") as zin, zipfile.ZipFile(tmp_path, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename.startswith("word/") and item.filename.endswith(".xml") and (
                item.filename in {"word/document.xml", "word/styles.xml"}
                or item.filename.startswith(("word/header", "word/footer"))
            ):
                txt = data.decode("utf-8")
                txt_new, n1 = hex_pat.subn(f'w:val="{HEX_BODY}"', txt)
                txt_new = theme_pat.sub("", txt_new)
                if item.filename == "word/styles.xml":
                    txt_new = re.sub(
                        r'(<w:name\s+w:val="Hyperlink"\s*/>.*?<w:rPr>.*?)<w:u\s+w:val="single"\s*/>',
                        r'\1<w:u w:val="none"/>',
                        txt_new,
                        flags=re.DOTALL,
                    )
                replaced += n1
                data = txt_new.encode("utf-8")
            zout.writestr(item, data)

    shutil.move(str(tmp_path), str(docx_path))
    return replaced


def run_audit(docx_path: Path, page_count: int) -> None:
    size_bytes = docx_path.stat().st_size
    with zipfile.ZipFile(docx_path, "r") as z:
        names = z.namelist()
        media = sorted(n for n in names if n.startswith("word/media/"))
        xml_parts = [
            n for n in names
            if n in {"word/document.xml", "word/styles.xml"}
            or (n.startswith(("word/header", "word/footer")) and n.endswith(".xml"))
        ]
        doc_xml = z.read("word/document.xml").decode("utf-8")
        styles_xml = z.read("word/styles.xml").decode("utf-8")
        # Extract visible text only from word/document.xml
        text = re.sub(r"<[^>]+>", "", doc_xml)

        # Check Hyperlink style color (match by w:name="Hyperlink" so localized Word styleIds work)
        hl_col = None
        for m_st in re.finditer(r"<w:style\b[^>]*>.*?</w:style>", styles_xml, re.DOTALL):
            st_block = m_st.group(0)
            if re.search(r'<w:name\s+w:val="Hyperlink"\s*/>', st_block):
                m_c = re.search(r'<w:color[^>]*w:val="([0-9A-Fa-f]{6})"', st_block)
                hl_col = m_c.group(1).upper() if m_c else None
                break

        # Check forbidden blue HEX across XML parts
        blue_hits: list[tuple[str, str, int]] = []
        for part in xml_parts:
            ptxt = z.read(part).decode("utf-8")
            for hx in sorted(FORBIDDEN_BLUE_HEX):
                cnt = len(re.findall(rf'(?:w:val|w:fill|w:color)="{hx}"', ptxt, re.IGNORECASE))
                if cnt:
                    blue_hits.append((part, hx, cnt))

    placeholders = {}
    for tok in ("TODO", "TBD", "FIXME", "Lorem ipsum"):
        hits = len(re.findall(rf"\b{re.escape(tok)}\b", text, re.IGNORECASE))
        if hits:
            placeholders[tok] = hits

    leaks = {}
    for tok in ("**", "##", "$$", r"\ge", r"\le", r"\text{", r"\sum"):
        hits = text.count(tok)
        if hits:
            leaks[tok] = hits

    rk_hits = {}
    for tok in ("94-V", "832", "Adilet"):
        hits = len(re.findall(re.escape(tok), text, re.IGNORECASE))
        if hits:
            rk_hits[tok] = hits

    print("\n================ PA2 DOCX AUTOMATED AUDIT REPORT ================")
    print(f"File:                {docx_path}")
    print(f"File Size:           {size_bytes:,} bytes ({size_bytes / 1024:.1f} KB / {size_bytes / (1024 * 1024):.2f} MB)")
    print(f"Page Count (Word):   {page_count}")
    print(f"Embedded Images:     {len(media)} files in word/media/")
    for m in media:
        print(f"  - {m}")
    print(f"Hyperlink Style Col: #{hl_col} (expected #{HEX_BODY})")
    print(f"Placeholders Found:  {sum(placeholders.values())}  {placeholders}")
    print(f"MD/LaTeX Leaks:      {sum(leaks.values())}  {leaks}")
    print(f"Residual Blue HEX:   {sum(c for _, _, c in blue_hits)}  {blue_hits}")
    print(f"RK Law References:   {sum(rk_hits.values())}  {rk_hits}")
    print("=================================================================")

    failures = []
    if len(media) != 12:
        failures.append(f"Expected 12 embedded images, found {len(media)}")
    if hl_col != HEX_BODY:
        failures.append(f"Hyperlink style color #{hl_col} != #{HEX_BODY}")
    if placeholders:
        failures.append(f"Placeholders found: {placeholders}")
    if leaks:
        failures.append(f"Markdown/LaTeX leaks found: {leaks}")
    if blue_hits:
        failures.append(f"Residual blue HEX colors found: {blue_hits}")
    if rk_hits:
        failures.append(f"RK law references found: {rk_hits}")
    if failures:
        print("AUDIT STATUS: FAILED ->", "; ".join(failures))
        sys.exit(1)
    print("AUDIT STATUS: ALL CHECKS PASSED (0 violations)")


def main() -> None:
    print("Generating dependency graph (Deep Forest & Stone)...")
    generate_dependency_graph(DEP_GRAPH_PATH)

    print("Building docs/PA2_StatIQ_Report.docx...")
    doc = Document()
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
    build_section_10(doc)
    build_section_11(doc)
    build_section_12(doc)

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(OUT_PATH))
    print(f"Saved initial DOCX: {OUT_PATH} ({OUT_PATH.stat().st_size:,} bytes)")

    print("Updating TOC and PAGE/NUMPAGES fields via Microsoft Word COM...")
    page_count = update_fields_via_word_com(OUT_PATH)
    stripped = sanitize_blue_after_word_com(OUT_PATH)
    if stripped:
        print(f"Sanitized {stripped} Word COM-injected blue color attribute(s).")

    run_audit(OUT_PATH, page_count)


if __name__ == "__main__":
    main()
