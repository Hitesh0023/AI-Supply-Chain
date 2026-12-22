"""Build the updated fluid-layout PDF report without altering previous PDFs.

Two documents are produced and merged:
  1. chapters.pdf - Chapter 1 through Appendices, Arabic page numbers.
  2. prelims.pdf  - Abstract, TOC, abbreviations and lists, Roman page numbers.
The TOC and lists use the page numbers collected from the chapters PDF.

Key layout improvements over build_pdf_corrected.py:
  - Slightly larger, more readable table font (9.5-10.0 pt) with per-column
    minimum-word width guards so narrow columns never wrap mid-word.
  - Tables flow fluidly across page breaks (repeatRows=1) instead of jumping
    wholly to the next page and leaving large blank gaps; CondPageBreak ensures
    a heading/caption is never orphaned without at least the header + first row.
  - Bullet and numbered lists flow fluidly across page breaks instead of being
    wrapped in KeepTogether; headings stay attached only to the first item.
  - Figures and diagrams remain wrapped in KeepTogether so they are never cut
    or split across pages.
"""
from __future__ import annotations

import io
import sys
from pathlib import Path

from PIL import Image as PILImage

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

from pypdf import PdfReader, PdfWriter
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm, inch
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, CondPageBreak, Frame, Image, KeepTogether,
                                LongTable, NextPageTemplate, PageBreak, PageTemplate,
                                Paragraph, Preformatted, Spacer, Table, TableStyle)

import content

BASE = Path(__file__).resolve().parent.parent
ASSETS = BASE / "Diagrams"
FRONT_ASSETS = BASE_DIR / "front_assets"
PUBLISHED_PAPER = BASE / "Report and paper" / "IJRTI2612463 (1).pdf"
FINAL = BASE / "AI_Supply_Chain_Final_Report_Updated.pdf"
FRONT = BASE / "_build_front_updated.pdf"
CHAPTERS = BASE / "_build_chapters_updated.pdf"
PRELIMS = BASE / "_build_prelims_updated.pdf"

FONT_DIR = Path(r"C:\Windows\Fonts")
try:
    pdfmetrics.registerFont(TTFont("TNR", str(FONT_DIR / "times.ttf")))
    pdfmetrics.registerFont(TTFont("TNR-B", str(FONT_DIR / "timesbd.ttf")))
    pdfmetrics.registerFont(TTFont("TNR-I", str(FONT_DIR / "timesi.ttf")))
    pdfmetrics.registerFont(TTFont("TNR-BI", str(FONT_DIR / "timesbi.ttf")))
    F = "TNR"; FB = "TNR-B"; FI = "TNR-I"
except Exception:
    F = "Times-Roman"; FB = "Times-Bold"; FI = "Times-Italic"

PAGE_W, PAGE_H = A4
LEFT = 3.17 * cm
RIGHT = 2.54 * cm
TOP = 2.54 * cm
BOTTOM = 2.54 * cm
CONTENT_W = PAGE_W - LEFT - RIGHT
HEADER = "AI-Based Supply Chain Management: Demand Forecasting and Inventory Optimization"

BODY = ParagraphStyle("Body", fontName=F, fontSize=12, leading=17.2, alignment=TA_JUSTIFY,
                      firstLineIndent=18, spaceAfter=4)
ABSTRACT = ParagraphStyle("Abstract", fontName=F, fontSize=11.5, leading=16.4, alignment=TA_JUSTIFY,
                          spaceAfter=4)
KEYWORDS = ParagraphStyle("Keywords", fontName=F, fontSize=11.5, leading=16.4, alignment=TA_JUSTIFY,
                          spaceAfter=4)
CHAPTER = ParagraphStyle("Chapter", fontName=FB, fontSize=16, leading=20, alignment=TA_CENTER,
                         spaceBefore=0, spaceAfter=14, keepWithNext=True)
SECTION = ParagraphStyle("Section", fontName=FB, fontSize=14, leading=18, alignment=TA_LEFT,
                         spaceBefore=11, spaceAfter=6)
SUBSECTION = ParagraphStyle("Subsection", fontName=FB, fontSize=12, leading=16, alignment=TA_LEFT,
                            spaceBefore=9, spaceAfter=4)
CAPTION = ParagraphStyle("Caption", fontName=F, fontSize=9, leading=11.5, alignment=TA_CENTER,
                         spaceBefore=4, spaceAfter=10)
TABLE_CAP = ParagraphStyle("TableCap", fontName=FB, fontSize=9.5, leading=12.0, alignment=TA_LEFT,
                           spaceBefore=8, spaceAfter=4)
EQUATION_EXPL = ParagraphStyle("EqExpl", fontName=F, fontSize=10.5, leading=14, alignment=TA_JUSTIFY,
                               spaceAfter=10)
BULLET = ParagraphStyle("Bullet", parent=BODY, leftIndent=16, firstLineIndent=0,
                        bulletIndent=4, spaceAfter=2.5)
NUMBER = ParagraphStyle("Number", parent=BODY, leftIndent=22, firstLineIndent=0,
                        bulletIndent=4, spaceAfter=2.5)
REF = ParagraphStyle("Ref", fontName=F, fontSize=9.5, leading=12, alignment=TA_JUSTIFY,
                     leftIndent=18, firstLineIndent=-18, spaceAfter=3)
CODE = ParagraphStyle("Code", fontName="Courier", fontSize=7.3, leading=9.0,
                      backColor=colors.HexColor("#f6f8fa"), borderColor=colors.HexColor("#d0d5dd"),
                      borderWidth=0.5, borderPadding=4, spaceBefore=4, spaceAfter=8)
TOC0 = ParagraphStyle("TOC0", fontName=FB, fontSize=9.8, leading=13, alignment=TA_LEFT,
                      leftIndent=14, firstLineIndent=-14, spaceBefore=2)
TOC1 = ParagraphStyle("TOC1", fontName=F, fontSize=9.5, leading=12.5, alignment=TA_LEFT, leftIndent=18)
TOCP = ParagraphStyle("TOCP", fontName=F, fontSize=9.5, leading=12.5, alignment=TA_RIGHT)
LIST = ParagraphStyle("List", fontName=F, fontSize=9.5, leading=12.5, alignment=TA_LEFT,
                      leftIndent=14, firstLineIndent=-14)
LISTP = ParagraphStyle("ListP", fontName=F, fontSize=9.5, leading=12.5, alignment=TA_RIGHT)


def esc(text) -> str:
    return str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def roman(number: int) -> str:
    values = [(1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"),
              (50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]
    out = ""
    for value, symbol in values:
        while number >= value:
            out += symbol
            number -= value
    return out.lower()


class ReportHeading(Paragraph):
    def __init__(self, text, style, level=0, toc_text=None):
        self.report_level = level
        self.report_text = toc_text or text
        super().__init__(text, style)


class ReportCaption(Paragraph):
    def __init__(self, text, style, kind):
        self.report_kind = kind
        self.report_text = text
        super().__init__(text, style)


class ReportDoc(BaseDocTemplate):
    def __init__(self, filename, collect=False, **kwargs):
        super().__init__(filename, **kwargs)
        self.collect = collect
        self.headings = []
        self.captions = []

    def afterFlowable(self, flowable):
        if not self.collect:
            return
        if hasattr(flowable, "report_level"):
            self.headings.append((flowable.report_level, flowable.report_text, self.page))
        if hasattr(flowable, "report_kind"):
            self.captions.append((flowable.report_kind, flowable.report_text, self.page))


def header_footer(roman_pages=False):
    def draw(canvas, doc):
        canvas.saveState()
        canvas.setFont(F, 8)
        canvas.drawString(LEFT, PAGE_H - 1.35 * cm, HEADER)
        canvas.drawRightString(PAGE_W - RIGHT, PAGE_H - 1.35 * cm, "LoGMIEER, NASHIK")
        canvas.setLineWidth(0.5)
        canvas.line(LEFT, PAGE_H - 1.6 * cm, PAGE_W - RIGHT, PAGE_H - 1.6 * cm)
        page = roman(doc.page + 3) if roman_pages else str(doc.page)
        canvas.drawCentredString(PAGE_W / 2, 1.2 * cm, page)
        canvas.restoreState()
    return draw


def _resolve_image_path(path):
    candidate = ASSETS / path
    if candidate.exists():
        return candidate
    return BASE / path


def _cropped_image(path):
    """Trim uniform white margins around a figure so labels are as large as
    possible inside the content width, without changing the drawing."""
    full = _resolve_image_path(path)
    try:
        image = PILImage.open(full).convert("RGB")
        gray = image.convert("L")
        mask = gray.point(lambda value: 255 if value < 248 else 0)
        bbox = mask.getbbox()
        if bbox:
            margin = 14
            left = max(0, bbox[0] - margin)
            top = max(0, bbox[1] - margin)
            right = min(image.width, bbox[2] + margin)
            bottom = min(image.height, bbox[3] + margin)
            if (right - left) > 40 and (bottom - top) > 40:
                image = image.crop((left, top, right, bottom))
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        buffer.seek(0)
        return PILImage.open(buffer), (buffer, image.size)
    except Exception:
        return None, (str(full), ImageReader(str(full)).getSize())


def image_flowable(path, width_in):
    cropped, (source, size) = _cropped_image(path)
    iw, ih = size
    width = min(width_in * inch, CONTENT_W)
    height = width * ih / iw
    max_height = PAGE_H - TOP - BOTTOM - 30
    if height > max_height:
        height = max_height
        width = height * iw / ih
    if cropped is not None:
        buffer = io.BytesIO()
        cropped.save(buffer, format="PNG")
        buffer.seek(0)
        return Image(buffer, width=width, height=height)
    return Image(str(source), width=width, height=height)


def equation_image(path, max_width_in=4.8, max_height_in=0.75):
    full = ASSETS / path
    reader = ImageReader(str(full))
    iw, ih = reader.getSize()
    # Render at natural 300 DPI size so 12.5pt math matches 12pt body text uniformly
    width = (iw / 300.0) * inch
    height = (ih / 300.0) * inch
    if width > max_width_in * inch:
        width = max_width_in * inch
        height = width * ih / iw
    if height > max_height_in * inch:
        height = max_height_in * inch
        width = height * iw / ih
    return Image(str(full), width=width, height=height)


def table_style(font_size):
    return ParagraphStyle("cell", fontName=F, fontSize=font_size, leading=font_size * 1.3,
                          alignment=TA_LEFT)


def _fit_col_widths(block, size, pad_lr=4.5):
    """Scale configured column widths to CONTENT_W while guaranteeing each column
    fits its longest unbreakable token at the chosen font size."""
    headers = block["headers"]
    widths = block.get("widths")
    if widths:
        total = sum(widths)
        col_widths = [w / total * CONTENT_W for w in widths]
    else:
        col_widths = [CONTENT_W / len(headers)] * len(headers)

    pad = pad_lr * 2 + 1.5
    min_widths = [0.0] * len(headers)
    for ci, h in enumerate(headers):
        for token in str(h).split():
            min_widths[ci] = max(min_widths[ci], pdfmetrics.stringWidth(token, FB, size) + pad)
    for row in block["rows"]:
        for ci, cell in enumerate(row):
            for token in str(cell).split():
                if "/" in token or ("." in token and len(token) > 15):
                    continue
                min_widths[ci] = max(min_widths[ci], pdfmetrics.stringWidth(token, F, size) + pad)

    deficit = 0.0
    for ci in range(len(col_widths)):
        if col_widths[ci] < min_widths[ci]:
            deficit += min_widths[ci] - col_widths[ci]
            col_widths[ci] = min_widths[ci]
    if deficit > 0:
        slacks = [max(0.0, col_widths[ci] - min_widths[ci]) for ci in range(len(col_widths))]
        total_slack = sum(slacks)
        if total_slack > 0:
            scale = min(1.0, deficit / total_slack)
            for ci in range(len(col_widths)):
                col_widths[ci] -= slacks[ci] * scale
    return col_widths


def _wrap_slash_tokens(text, avail_w, font_name, size):
    """Allow long slash-joined lists (not paths/URLs) to wrap cleanly after '/'."""
    out = []
    for tok in str(text).split(" "):
        if ("/" in tok and not tok.startswith("/") and "http" not in tok
                and pdfmetrics.stringWidth(tok, font_name, size) > avail_w):
            tok = tok.replace("/", "/ ")
        out.append(tok)
    return " ".join(out)


def make_table(block):
    size = max(float(block.get("font", 8.0)) + 1.5, 9.5)
    size = min(size, 10.0)
    col_widths = _fit_col_widths(block, size)
    h_style = ParagraphStyle("h", fontName=FB, fontSize=size, leading=size * 1.3, alignment=TA_LEFT)
    c_style = table_style(size)
    headers = [Paragraph(esc(_wrap_slash_tokens(h, col_widths[ci] - 9.0, FB, size)), h_style)
               for ci, h in enumerate(block["headers"])]
    rows = []
    for row in block["rows"]:
        rows.append([Paragraph(esc(_wrap_slash_tokens(cell, col_widths[ci] - 9.0, F, size)), c_style)
                     for ci, cell in enumerate(row)])
    data = [headers] + rows
    table = LongTable(data, colWidths=col_widths, repeatRows=1, splitByRow=1)
    style = [
        ("LINEABOVE", (0, 0), (-1, 0), 0.9, colors.black),
        ("LINEBELOW", (0, 0), (-1, 0), 0.7, colors.black),
        ("LINEBELOW", (0, -1), (-1, -1), 0.9, colors.black),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4.5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4.5),
        ("TOPPADDING", (0, 0), (-1, -1), 4.0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4.0),
    ]
    for row_index in range(1, len(data) - 1):
        style.append(("LINEBELOW", (0, row_index), (-1, row_index), 0.25,
                      colors.HexColor("#9aa3ad")))
    table.setStyle(TableStyle(style))
    return table


def _append_fluid_table(story, block, heading=None):
    """Append a table (and optional preceding heading) so it starts on the current
    page whenever at least the caption, header row, and first data row fit, and
    otherwise continues fluidly across pages with repeated headers."""
    cap = f"Table {block['num']}: {block['caption']}"
    cap_flowable = ReportCaption(esc(cap), TABLE_CAP, "Table")
    tbl = make_table(block)
    tbl.wrap(CONTENT_W, 10000)
    row_heights = getattr(tbl, "_rowHeights", [])
    min_rows_h = sum(row_heights[:2]) if len(row_heights) >= 2 else sum(row_heights)
    _, cap_h = cap_flowable.wrap(CONTENT_W, 10000)
    needed = cap_h + TABLE_CAP.spaceBefore + TABLE_CAP.spaceAfter + min_rows_h + 6
    if heading is not None:
        _, h_h = heading.wrap(CONTENT_W, 10000)
        needed += h_h + heading.style.spaceBefore + heading.style.spaceAfter
    story.append(CondPageBreak(needed))
    if heading is not None:
        story.append(heading)
    story.append(cap_flowable)
    story.append(tbl)
    story.append(Spacer(1, 8))


def build_chapters():
    doc = ReportDoc(str(CHAPTERS), pagesize=A4, leftMargin=LEFT, rightMargin=RIGHT,
                    topMargin=TOP, bottomMargin=BOTTOM, collect=True,
                    title="AI-Based Supply Chain Management: Demand Forecasting and Inventory Optimization",
                    author="Suchit V. Manthen, Tejas V. Khaire, Hitesh D. Chaudhari")
    frame = Frame(LEFT, BOTTOM, CONTENT_W, PAGE_H - TOP - BOTTOM, id="body",
                  leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
    doc.addPageTemplates([PageTemplate(id="chapter", frames=[frame], onPage=header_footer(False))])

    blocks = content.CHAPTER_BLOCKS
    cleaned = []
    for i, block in enumerate(blocks):
        if block["t"] == "pagebreak" and i + 1 < len(blocks):
            nxt_block = blocks[i + 1]
            if nxt_block["t"] in ("chapter", "appendix_title"):
                continue
            # Remove the forced mid-chapter pagebreak inside Chapter 9 (9.3 -> 9.4)
            if nxt_block["t"] == "section" and nxt_block.get("num") == "9.4":
                continue
        cleaned.append(block)

    paper_count = len(PdfReader(str(PUBLISHED_PAPER)).pages) if PUBLISHED_PAPER.exists() else 0
    paper_start_page = None

    story = []
    first_chapter = True
    skip_count = 0
    for i, block in enumerate(cleaned):
        if skip_count > 0:
            skip_count -= 1
            continue
        kind = block["t"]
        if (kind == "pagebreak" and i > 0 and paper_count > 0
                and any(cleaned[j]["t"] == "section" and cleaned[j].get("num") == "D"
                        for j in range(max(0, i - 6), i))):
            # Reserve exact page slots for the published paper so Appendix E
            # receives accurate footer numbers and TOC/table page references.
            story.append(PageBreak())
            for k in range(paper_count):
                story.append(Spacer(1, 1))
                if k < paper_count - 1:
                    story.append(PageBreak())
            story.append(PageBreak())
            continue
        if kind == "chapter":
            if not first_chapter:
                story.append(PageBreak())
            first_chapter = False
            toc = f"CHAPTER {block['num']}: {block['title'].upper()}"
            story.append(ReportHeading(
                f"<font size=13>CHAPTER {esc(block['num'])}</font><br/>{esc(block['title'].upper())}",
                CHAPTER, level=0, toc_text=toc))
            story.append(Spacer(1, 6))
        elif kind in ("section", "subsection"):
            text = f"{block['num']} {block['title']}"
            style = SECTION if kind == "section" else SUBSECTION
            level = 1 if kind == "section" else 2
            heading = ReportHeading(esc(text), style, level=level, toc_text=text.upper())
            nxt = cleaned[i + 1] if i + 1 < len(cleaned) else None
            nxt2 = cleaned[i + 2] if i + 2 < len(cleaned) else None
            if nxt is not None and nxt["t"] in ("figure", "graph"):
                # Exception: never split or cut figures/diagrams
                label = "Figure" if nxt["t"] == "figure" else "Graph"
                cap = f"{label} {nxt['num']}: {nxt['caption']}"
                story.append(KeepTogether([heading, image_flowable(nxt["path"], nxt["width"]),
                                           ReportCaption(esc(cap), CAPTION, label)]))
                skip_count = 1
            elif (kind == "section" and nxt is not None and nxt["t"] == "subsection"
                  and nxt2 is not None and nxt2["t"] in ("figure", "graph")):
                sub_text = f"{nxt['num']} {nxt['title']}"
                sub_h = ReportHeading(esc(sub_text), SUBSECTION, level=2, toc_text=sub_text.upper())
                label = "Figure" if nxt2["t"] == "figure" else "Graph"
                cap = f"{label} {nxt2['num']}: {nxt2['caption']}"
                story.append(KeepTogether([heading, sub_h, image_flowable(nxt2["path"], nxt2["width"]),
                                           ReportCaption(esc(cap), CAPTION, label)]))
                skip_count = 2
            elif nxt is not None and nxt["t"] == "table":
                _append_fluid_table(story, nxt, heading=heading)
                skip_count = 1
            elif nxt is not None and nxt["t"] == "bullets":
                items = [Paragraph(esc(item), BULLET, bulletText="-") for item in nxt["items"]]
                story.append(KeepTogether([heading, items[0]]))
                for item in items[1:]:
                    story.append(item)
                story.append(Spacer(1, 3))
                skip_count = 1
            elif nxt is not None and nxt["t"] == "numbered":
                items = [Paragraph(esc(item), NUMBER, bulletText=f"{n}.")
                         for n, item in enumerate(nxt["items"], 1)]
                story.append(KeepTogether([heading, items[0]]))
                for item in items[1:]:
                    story.append(item)
                story.append(Spacer(1, 3))
                skip_count = 1
            else:
                _, h_h = heading.wrap(CONTENT_W, 10000)
                min_after = 64 if (nxt is not None and nxt["t"] == "subsection") else 44
                story.append(CondPageBreak(h_h + style.spaceBefore + style.spaceAfter + min_after))
                story.append(heading)
        elif kind == "p":
            text = block["text"]
            style = KEYWORDS if text.startswith("Keywords:") else BODY
            para = Paragraph(esc(text), style)
            nxt = cleaned[i + 1] if i + 1 < len(cleaned) else None
            if text.rstrip().endswith(":") and nxt is not None and nxt["t"] in ("bullets", "numbered"):
                if nxt["t"] == "bullets":
                    items = [Paragraph(esc(item), BULLET, bulletText="-") for item in nxt["items"]]
                else:
                    items = [Paragraph(esc(item), NUMBER, bulletText=f"{n}.")
                             for n, item in enumerate(nxt["items"], 1)]
                story.append(KeepTogether([para, items[0]]))
                for item in items[1:]:
                    story.append(item)
                story.append(Spacer(1, 3))
                skip_count = 1
            else:
                story.append(para)
        elif kind == "bullets":
            for item in block["items"]:
                story.append(Paragraph(esc(item), BULLET, bulletText="-"))
            story.append(Spacer(1, 3))
        elif kind == "numbered":
            for number, item in enumerate(block["items"], 1):
                story.append(Paragraph(esc(item), NUMBER, bulletText=f"{number}."))
            story.append(Spacer(1, 3))
        elif kind in ("figure", "graph"):
            # Exception: never split or cut figures/diagrams
            label = "Figure" if kind == "figure" else "Graph"
            cap = f"{label} {block['num']}: {block['caption']}"
            story.append(KeepTogether([image_flowable(block["path"], block["width"]),
                                       ReportCaption(esc(cap), CAPTION, label)]))
        elif kind == "table":
            _append_fluid_table(story, block)
        elif kind == "equation":
            img = equation_image(block["image"])
            eq_table = Table([[img, Paragraph(f"({block['num']})", ParagraphStyle(
                "eqn", fontName=F, fontSize=11, leading=14, alignment=TA_RIGHT))]],
                colWidths=[CONTENT_W - 38, 38])
            eq_table.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                                          ("LEFTPADDING", (0, 0), (-1, -1), 0),
                                          ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                                          ("TOPPADDING", (0, 0), (-1, -1), 2),
                                          ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
            story.append(KeepTogether([eq_table]))
            story.append(Paragraph(esc(block["explanation"]), EQUATION_EXPL))
        elif kind == "code":
            if block.get("caption"):
                story.append(Paragraph(f"<i>{esc(block['caption'])}</i>", TABLE_CAP))
            story.append(Preformatted(block["text"], CODE))
        elif kind == "references_title":
            story.append(ReportHeading("REFERENCES", CHAPTER, level=0, toc_text="REFERENCES"))
            story.append(Spacer(1, 6))
        elif kind == "references":
            for item in block["items"]:
                story.append(Paragraph(esc(item), REF))
            story.append(Spacer(1, 8))
        elif kind == "appendix_title":
            story.append(CondPageBreak(2.6 * inch))
            story.append(ReportHeading("APPENDICES", CHAPTER, level=0, toc_text="APPENDICES"))
            story.append(Spacer(1, 6))
        elif kind == "pagebreak":
            story.append(PageBreak())
    doc.build(story)
    _insert_published_paper(doc)
    return doc


def _insert_published_paper(chapters_doc):
    """Replace the reserved placeholder pages right after Appendix D's intro page
    with the actual 8-page published IJRTI PDF so TOC, tables, and footers match."""
    if not PUBLISHED_PAPER.exists():
        return
    app_e_page = None
    for _, text, page in chapters_doc.headings:
        if text.startswith("E "):
            app_e_page = page
            break
    if app_e_page is None:
        return

    chap_reader = PdfReader(str(CHAPTERS))
    paper_reader = PdfReader(str(PUBLISHED_PAPER))
    insert_count = len(paper_reader.pages)
    # The placeholder pages occupy [split_idx - insert_count : split_idx]
    split_idx = app_e_page - 1
    before_end = split_idx - insert_count

    writer = PdfWriter()
    for p in chap_reader.pages[:before_end]:
        writer.add_page(p)
    for p in paper_reader.pages:
        writer.add_page(p)
    for p in chap_reader.pages[split_idx:]:
        writer.add_page(p)
    with open(CHAPTERS, "wb") as handle:
        writer.write(handle)


def toc_table(headings):
    rows = []
    for level, text, page in headings:
        if level > 1:
            continue
        style = TOC0 if level == 0 else TOC1
        rows.append([Paragraph(esc(text), style), Paragraph(str(page), TOCP)])
    table = LongTable(rows, colWidths=[CONTENT_W - 38, 38])
    table.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                                ("TOPPADDING", (0, 0), (-1, -1), 1),
                                ("BOTTOMPADDING", (0, 0), (-1, -1), 1)]))
    return table


def caption_table(captions, kind):
    rows = [[Paragraph(esc(text), LIST), Paragraph(str(page), LISTP)]
            for k, text, page in captions if k == kind]
    if not rows:
        return Paragraph("None.", LIST)
    table = LongTable(rows, colWidths=[CONTENT_W - 38, 38])
    table.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                                ("TOPPADDING", (0, 0), (-1, -1), 1),
                                ("BOTTOMPADDING", (0, 0), (-1, -1), 1)]))
    return table


def abbreviation_table(items):
    data = [[Paragraph(esc(a), ParagraphStyle("ab", fontName=FB, fontSize=9.5, leading=12)),
             Paragraph(esc(b), LIST)] for a, b in items]
    table = LongTable(data, colWidths=[1.2 * inch, CONTENT_W - 1.2 * inch])
    table.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                                ("TOPPADDING", (0, 0), (-1, -1), 2),
                                ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
    return table


def build_prelims(chapters_doc):
    doc = ReportDoc(str(PRELIMS), pagesize=A4, leftMargin=LEFT, rightMargin=RIGHT,
                    topMargin=TOP, bottomMargin=BOTTOM, collect=False)
    frame = Frame(LEFT, BOTTOM, CONTENT_W, PAGE_H - TOP - BOTTOM, id="body",
                  leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
    doc.addPageTemplates([PageTemplate(id="prelim", frames=[frame], onPage=header_footer(True))])

    story = []
    prelim = list(content.PRELIM_BLOCKS)
    while prelim and prelim[-1]["t"] == "pagebreak":
        prelim.pop()
    for block in prelim:
        kind = block["t"]
        if kind == "abstract_title":
            story.append(Paragraph("ABSTRACT", CHAPTER))
        elif kind == "toc_title":
            story.append(Paragraph("TABLE OF CONTENTS", CHAPTER))
        elif kind == "toc_placeholder":
            story.append(toc_table(chapters_doc.headings))
        elif kind == "list_title":
            if block.get("text") == "LIST OF TABLES":
                story.append(Spacer(1, 20))
            story.append(Paragraph(esc(block["text"]), CHAPTER))
        elif kind == "figure_list":
            story.append(caption_table(chapters_doc.captions, "Figure"))
        elif kind == "graph_list":
            story.append(caption_table(chapters_doc.captions, "Graph"))
        elif kind == "table_list":
            story.append(caption_table(chapters_doc.captions, "Table"))
        elif kind == "abbreviations":
            story.append(abbreviation_table(block["items"]))
        elif kind == "p":
            text = block["text"]
            style = KEYWORDS if text.startswith("Keywords:") else ABSTRACT
            story.append(Paragraph(esc(text), style))
        elif kind == "pagebreak":
            story.append(PageBreak())
        elif kind == "chapter":
            break
    doc.build(story)
    return doc


def build_front_pages():
    """Build the 3 front pages (Cover, Certificate, Acknowledgment) in Times New Roman
    so their typography and Page 3 header/footer match the rest of the report."""
    doc = BaseDocTemplate(str(FRONT), pagesize=A4, leftMargin=LEFT, rightMargin=RIGHT,
                          topMargin=TOP, bottomMargin=BOTTOM)
    frame = Frame(LEFT, BOTTOM, CONTENT_W, PAGE_H - TOP - BOTTOM, id="body",
                  leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)

    def ack_header_footer(canvas, doc_obj):
        canvas.saveState()
        canvas.setFont(F, 8)
        canvas.drawString(LEFT, PAGE_H - 1.35 * cm, HEADER)
        canvas.drawRightString(PAGE_W - RIGHT, PAGE_H - 1.35 * cm, "LoGMIEER, NASHIK")
        canvas.setLineWidth(0.5)
        canvas.line(LEFT, PAGE_H - 1.6 * cm, PAGE_W - RIGHT, PAGE_H - 1.6 * cm)
        canvas.drawCentredString(PAGE_W / 2, 1.2 * cm, "iii")
        canvas.restoreState()

    doc.addPageTemplates([
        PageTemplate(id="plain", frames=[frame]),
        PageTemplate(id="ack", frames=[frame], onPage=ack_header_footer),
    ])

    def cstyle(name, font=F, size=12, leading=16, after=6, align=TA_CENTER):
        return ParagraphStyle(name, fontName=font, fontSize=size, leading=leading,
                              alignment=align, spaceAfter=after)

    banner_path = FRONT_ASSETS / "p1_img0_107.png"
    crest_path = FRONT_ASSETS / "p1_img1_108.png"
    story = []

    # ---- Page 1: Cover Page ----
    if banner_path.exists():
        bw, bh = ImageReader(str(banner_path)).getSize()
        b_w = CONTENT_W
        b_h = b_w * bh / bw
        story.append(Image(str(banner_path), width=b_w, height=b_h))
        story.append(Spacer(1, 14))
    story.append(Paragraph("SAVITRIBAI PHULE PUNE UNIVERSITY", cstyle("cov1", FB, 14, 18, 10)))
    story.append(Paragraph("A PRELIMINARY PROJECT REPORT ON", cstyle("cov2", FB, 12.5, 16, 12)))
    story.append(Paragraph(
        "AI-Based Supply Chain Management:<br/>Demand Forecasting and Inventory Optimization",
        cstyle("cov_title", FB, 16.5, 22, 14)))
    story.append(Paragraph(
        "SUBMITTED TOWARDS THE<br/>PARTIAL FULFILLMENT OF THE REQUIREMENTS OF",
        cstyle("cov3", F, 11.5, 16, 10)))
    story.append(Paragraph(
        "BACHELOR OF ENGINEERING<br/>(ARTIFICIAL INTELLIGENCE AND MACHINE LEARNING ENGINEERING)",
        cstyle("cov4", FB, 12, 16.5, 14)))
    story.append(Paragraph("BY", cstyle("cov_by", FB, 12, 15, 8)))

    cov_students = Table(
        [[Paragraph("Suchit V. Manthen", cstyle("st_l", F, 12, 15, 0, TA_LEFT)),
          Paragraph("Roll No: 14", cstyle("st_r", F, 12, 15, 0, TA_LEFT))],
         [Paragraph("Tejas V. Khaire", cstyle("st_l2", F, 12, 15, 0, TA_LEFT)),
          Paragraph("Roll No: 10", cstyle("st_r2", F, 12, 15, 0, TA_LEFT))],
         [Paragraph("Hitesh D. Chaudhari", cstyle("st_l3", F, 12, 15, 0, TA_LEFT)),
          Paragraph("Roll No: 4", cstyle("st_r3", F, 12, 15, 0, TA_LEFT))]],
        colWidths=[2.3 * inch, 1.2 * inch], hAlign="CENTER")
    cov_students.setStyle(TableStyle([
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
    ]))
    story.append(cov_students)
    story.append(Spacer(1, 14))
    story.append(Paragraph("Under The Guidance of", cstyle("cov_g1", F, 12, 15, 4)))
    story.append(Paragraph("Prof. N. V. Kapade", cstyle("cov_g2", FB, 13, 17, 14)))
    if crest_path.exists():
        story.append(Image(str(crest_path), width=1.02 * inch, height=1.02 * inch))
        story.append(Spacer(1, 14))
    story.append(Paragraph(
        "DEPARTMENT OF A.I.M.L. ENGINEERING<br/>"
        "LOKNETE GOPINATHJI MUNDE INSTITUTE OF<br/>"
        "ENGINEERING EDUCATION AND RESEARCH, NASHIK.<br/>"
        "SAVITRIBAI PHULE PUNE UNIVERSITY",
        cstyle("cov_dept", FB, 11.5, 16, 10)))
    story.append(Paragraph("Academic Year: 2026–27", cstyle("cov_yr", F, 11.5, 15, 0)))

    # ---- Page 2: Certificate Page ----
    story.append(PageBreak())
    if crest_path.exists():
        story.append(Image(str(crest_path), width=1.02 * inch, height=1.02 * inch))
        story.append(Spacer(1, 10))
    story.append(Paragraph(
        "LoGMIEER, NASHIK<br/>DEPARTMENT OF A.I.M.L. ENGINEERING",
        cstyle("cert_hdr", FB, 13, 18, 16)))
    story.append(Paragraph("CERTIFICATE", cstyle("cert_title", FB, 18, 22, 18)))
    story.append(Paragraph("This is to certify that the Project Entitled", cstyle("cert1", F, 12, 16, 14)))
    story.append(Paragraph(
        "AI-Based Supply Chain Management:<br/>Demand Forecasting and Inventory Optimization",
        cstyle("cert_proj", FB, 14.5, 20, 16)))
    story.append(Paragraph("Submitted by", cstyle("cert2", F, 12, 16, 10)))

    cert_students = Table(
        [[Paragraph("Manthen Suchit Venkatesh", cstyle("cs_l1", F, 12, 15, 0, TA_LEFT)),
          Paragraph("Roll No: 14", cstyle("cs_r1", F, 12, 15, 0, TA_LEFT))],
         [Paragraph("Khaire Tejas Vijay", cstyle("cs_l2", F, 12, 15, 0, TA_LEFT)),
          Paragraph("Roll No: 10", cstyle("cs_r2", F, 12, 15, 0, TA_LEFT))],
         [Paragraph("Chaudhari Hitesh Dadabhau", cstyle("cs_l3", F, 12, 15, 0, TA_LEFT)),
          Paragraph("Roll No: 4", cstyle("cs_r3", F, 12, 15, 0, TA_LEFT))]],
        colWidths=[2.6 * inch, 1.2 * inch], hAlign="CENTER")
    cert_students.setStyle(TableStyle([
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
    ]))
    story.append(cert_students)
    story.append(Spacer(1, 20))
    story.append(Paragraph(
        "is a bonafide work carried out by Students under the supervision of Prof. N. V. Kapade "
        "and it is submitted towards the partial fulfillment of the requirement of Bachelor of "
        "Engineering (AIML Engineering) Project.",
        ParagraphStyle("cert_body", fontName=F, fontSize=12, leading=18, alignment=TA_JUSTIFY, spaceAfter=64)))

    sigs = Table(
        [[Paragraph("<b>Prof. N. V. Kapade</b><br/>Internal Guide", cstyle("sg1", F, 11, 15, 0)),
          Paragraph("<b>Dr. B. S. Shirole</b><br/>H.O.D", cstyle("sg2", F, 11, 15, 0)),
          Paragraph("<b>Dr. K. V. Chandratre</b><br/>Principal", cstyle("sg3", F, 11, 15, 0))]],
        colWidths=[CONTENT_W / 3] * 3)
    sigs.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 2),
        ("RIGHTPADDING", (0, 0), (-1, -1), 2),
    ]))
    story.append(sigs)
    story.append(Spacer(1, 34))
    story.append(Paragraph("<b>External Examiner</b>", cstyle("ext", F, 11, 15, 0)))

    # ---- Page 3: Acknowledgment (same header/footer & top alignment as report) ----
    story.append(NextPageTemplate("ack"))
    story.append(PageBreak())
    story.append(Paragraph("ACKNOWLEDGMENT", CHAPTER))
    ack_body = ParagraphStyle("AckBody", fontName=F, fontSize=12, leading=17.2,
                              alignment=TA_JUSTIFY, firstLineIndent=18, spaceAfter=8)
    story.append(Paragraph(
        "It is our immense pleasure to work on this project <b>AI-Based Supply Chain Management: "
        "Demand Forecasting and Inventory Optimization</b>. It is only the blessing of our divine "
        "master which has prompted and mentally equipped us to undergo the study of this project.",
        ack_body))
    story.append(Paragraph(
        "We would like to thank <b>Dr. K. V. Chandratre</b>, Principal, Loknete Gopinathji Munde "
        "Institute of Engineering Education and Research, for giving us such an opportunity to "
        "develop practical knowledge about the subject. We are also thankful to <b>Dr. B. S. "
        "Shirole</b>, Head of AIML Engineering Department, for his valuable encouragement at every "
        "phase of our project work and completion.",
        ack_body))
    story.append(Paragraph(
        "We offer our sincere thanks to our guide <b>Prof. N. V. Kapade</b>, who very "
        "affectionately encourages us to work on the subject and gave her valuable guidance time to "
        "time. While preparing this project, we are very much thankful to her.",
        ack_body))
    story.append(Paragraph(
        "We are also grateful to the entire staff of the A.I.M.L. Engineering Department for "
        "their kind co-operation, which helped us in the successful completion of our project.",
        ack_body))
    story.append(Spacer(1, 22))

    ack_sig = Table(
        [[Paragraph("", cstyle("as0", F, 12, 15, 0)),
          Paragraph("Suchit V. Manthen", cstyle("as1", F, 12, 15, 0, TA_LEFT)),
          Paragraph("Roll No: 14", cstyle("as1r", F, 12, 15, 0, TA_LEFT))],
         [Paragraph("", cstyle("as0b", F, 12, 15, 0)),
          Paragraph("Tejas V. Khaire", cstyle("as2", F, 12, 15, 0, TA_LEFT)),
          Paragraph("Roll No: 10", cstyle("as2r", F, 12, 15, 0, TA_LEFT))],
         [Paragraph("", cstyle("as0c", F, 12, 15, 0)),
          Paragraph("Hitesh D. Chaudhari", cstyle("as3", F, 12, 15, 0, TA_LEFT)),
          Paragraph("Roll No: 4", cstyle("as3r", F, 12, 15, 0, TA_LEFT))],
         [Paragraph("", cstyle("as0d", F, 12, 15, 0)),
          Paragraph("B.E. AIML Engg.", cstyle("as4", F, 12, 15, 0, TA_RIGHT)),
          Paragraph("", cstyle("as4r", F, 12, 15, 0))]],
        colWidths=[CONTENT_W - 3.2 * inch, 2.0 * inch, 1.2 * inch])
    ack_sig.setStyle(TableStyle([
        ("SPAN", (1, 3), (2, 3)),
        ("LEFTPADDING", (0, 0), (-1, -1), 2),
        ("RIGHTPADDING", (0, 0), (-1, -1), 2),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
    ]))
    story.append(ack_sig)
    doc.build(story)
    return doc


def merge():
    writer = PdfWriter()
    for path in (FRONT, PRELIMS, CHAPTERS):
        reader = PdfReader(str(path))
        for page in reader.pages:
            writer.add_page(page)
    with open(FINAL, "wb") as handle:
        writer.write(handle)


def main():
    build_front_pages()
    chapters_doc = build_chapters()
    prelims_doc = build_prelims(chapters_doc)
    merge()
    print("Wrote", FINAL)
    print("Chapters pages:", chapters_doc.page)
    print("Prelim pages:", prelims_doc.page)
    print("Final pages:", len(PdfReader(str(FINAL)).pages))


if __name__ == "__main__":
    main()
