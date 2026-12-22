"""Generate IEEE_Review_Paper.docx as a 1-1 copy of IEEE_Review_Paper.pdf.

The DOCX is built from the same content that generate_ieee_pdf.py lays out,
so text, order, tables, figure and references match the PDF exactly.

Run with the backend venv:
    cd backend
    venv\\Scripts\\python.exe ..\\Research_Paper\\generate_ieee_docx.py
"""
from __future__ import annotations

import html
import re
from pathlib import Path

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt
from reportlab.platypus import Image, KeepTogether, Paragraph, Spacer, Table

import generate_ieee_pdf as pdfgen

OUT = Path(__file__).resolve().parent
DOCX = OUT / "IEEE_Review_Paper.docx"

ALIGN = {
    "Title": WD_ALIGN_PARAGRAPH.CENTER,
    "Subtitle": WD_ALIGN_PARAGRAPH.CENTER,
    "Author": WD_ALIGN_PARAGRAPH.CENTER,
    "Affil": WD_ALIGN_PARAGRAPH.CENTER,
    "College": WD_ALIGN_PARAGRAPH.CENTER,
    "Emails": WD_ALIGN_PARAGRAPH.CENTER,
    "Guide": WD_ALIGN_PARAGRAPH.CENTER,
    "Head": WD_ALIGN_PARAGRAPH.LEFT,
    "Sub": WD_ALIGN_PARAGRAPH.LEFT,
    "Abstract": WD_ALIGN_PARAGRAPH.JUSTIFY,
    "Index": WD_ALIGN_PARAGRAPH.JUSTIFY,
    "Body": WD_ALIGN_PARAGRAPH.JUSTIFY,
    "Cap": WD_ALIGN_PARAGRAPH.CENTER,
    "CapC": WD_ALIGN_PARAGRAPH.CENTER,
    "Ref": WD_ALIGN_PARAGRAPH.JUSTIFY,
    "Cell": WD_ALIGN_PARAGRAPH.LEFT,
    "CellH": WD_ALIGN_PARAGRAPH.LEFT,
}

STYLE = {
    "Title": dict(size=24.0, bold=True, italic=False, lead=28.0, before=4, after=6),
    "Subtitle": dict(size=14.0, bold=False, italic=True, lead=18.0, before=2, after=12),
    "Author": dict(size=12.0, bold=True, italic=False, lead=15.0, before=0, after=3),
    "Affil": dict(size=10.5, bold=False, italic=False, lead=12.5, before=0, after=3),
    "College": dict(size=13.0, bold=False, italic=False, lead=16.0, before=0, after=5),
    "Emails": dict(size=8.0, bold=False, italic=False, lead=11.0, before=0, after=3),
    "Guide": dict(size=9.5, bold=False, italic=True, lead=11.5, before=0, after=12),
    "Abstract": dict(size=10.0, bold=False, italic=False, lead=12.2, before=0, after=5),
    "Index": dict(size=10.0, bold=False, italic=False, lead=12.2, before=0, after=8),
    "Head": dict(size=11.0, bold=True, italic=False, lead=13.5, before=11, after=4),
    "Sub": dict(size=10.0, bold=True, italic=True, lead=12.5, before=7, after=3),
    "Body": dict(size=10.0, bold=False, italic=False, lead=12.5, before=0, after=4, indent=14),
    "Cap": dict(size=9.5, bold=True, italic=False, lead=11.5, before=6, after=4),
    "CapC": dict(size=9.0, bold=False, italic=True, lead=11.0, before=3, after=6),
    "Ref": dict(size=10.0, bold=False, italic=False, lead=12.0, before=0, after=3, hanging=20),
    "Cell": dict(size=8.5, bold=False, italic=False, lead=10.5, before=0, after=0),
    "CellH": dict(size=8.5, bold=True, italic=False, lead=10.5, before=0, after=0),
}

TOKEN = re.compile(
    r'<a\b[^>]*href="([^"]*)"[^>]*>(.*?)</a>|<b>|</b>|<i>|</i>|<br\s*/?>|&[a-zA-Z]+;|[^<&]+',
    re.DOTALL,
)

BOOKMARK_ID = [100]


def set_table_borders(table):
    tblPr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), "4")
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), "000000")
        borders.append(el)
    tblPr.append(borders)
    layout = OxmlElement("w:tblLayout")
    layout.set(qn("w:type"), "fixed")
    tblPr.append(layout)


def shade(cell, fill):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tcPr.append(shd)


def add_bookmark(paragraph, name):
    bookmark_id = str(BOOKMARK_ID[0])
    BOOKMARK_ID[0] += 1
    start = OxmlElement("w:bookmarkStart")
    start.set(qn("w:id"), bookmark_id)
    start.set(qn("w:name"), name)
    end = OxmlElement("w:bookmarkEnd")
    end.set(qn("w:id"), bookmark_id)
    paragraph._p.insert(0, start)
    paragraph._p.append(end)


def hyperlink_run(paragraph, url, text, size, bold, italic):
    link = OxmlElement("w:hyperlink")
    if url.startswith("#"):
        link.set(qn("w:anchor"), url[1:])
    else:
        rid = paragraph.part.relate_to(
            url,
            "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink",
            is_external=True,
        )
        link.set(qn("r:id"), rid)
    run = OxmlElement("w:r")
    rPr = OxmlElement("w:rPr")
    rFonts = OxmlElement("w:rFonts")
    for attr in ("w:ascii", "w:hAnsi", "w:cs"):
        rFonts.set(qn(attr), "Times New Roman")
    rPr.append(rFonts)
    if bold:
        rPr.append(OxmlElement("w:b"))
    if italic:
        rPr.append(OxmlElement("w:i"))
    sz = OxmlElement("w:sz")
    sz.set(qn("w:val"), str(int(round(size * 2))))
    rPr.append(sz)
    color = OxmlElement("w:color")
    color.set(qn("w:val"), "175CD3")
    rPr.append(color)
    under = OxmlElement("w:u")
    under.set(qn("w:val"), "none")
    rPr.append(under)
    run.append(rPr)
    t = OxmlElement("w:t")
    t.set(qn("xml:space"), "preserve")
    t.text = text
    run.append(t)
    link.append(run)
    paragraph._p.append(link)


def write_markup(paragraph, text, size, bold=False, italic=False):
    """Render reportlab inline markup (<b>, <i>, <a>, <br/>, entities) into docx runs."""
    text = re.sub(r'<a\s+name="[^"]*"\s*/>', "", text)
    bold_on, italic_on = bold, italic
    for match in TOKEN.finditer(text):
        token = match.group(0)
        if token == "<b>":
            bold_on = True
        elif token == "</b>":
            bold_on = bold
        elif token == "<i>":
            italic_on = True
        elif token == "</i>":
            italic_on = italic
        elif token.startswith("<br"):
            paragraph.add_run().add_break()
        elif token.startswith("<a "):
            hyperlink_run(paragraph, match.group(1), html.unescape(match.group(2)), size, bold_on, italic_on)
        else:
            run = paragraph.add_run(html.unescape(token))
            run.font.name = "Times New Roman"
            run.font.size = Pt(size)
            run.bold = bold_on
            run.italic = italic_on


def style_paragraph(paragraph, style_name):
    conf = STYLE[style_name]
    fmt = paragraph.paragraph_format
    paragraph.alignment = ALIGN[style_name]
    fmt.space_before = Pt(conf["before"])
    fmt.space_after = Pt(conf["after"])
    fmt.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    fmt.line_spacing = Pt(conf["lead"])
    if conf.get("indent"):
        fmt.first_line_indent = Pt(conf["indent"])
    if conf.get("hanging"):
        fmt.left_indent = Pt(conf["hanging"])
        fmt.first_line_indent = Pt(-conf["hanging"])
    if style_name in ("Head", "Sub", "Cap"):
        fmt.keep_with_next = True


def flow_text(flow):
    return flow.text if isinstance(flow, Paragraph) else str(flow)


def add_table(doc, table):
    rows = table._cellvalues
    n_rows, n_cols = len(rows), len(rows[0])
    widths = [w for w in getattr(table, "_argW", []) if w]
    word_table = doc.add_table(rows=n_rows, cols=n_cols)
    word_table.alignment = WD_TABLE_ALIGNMENT.CENTER
    word_table.autofit = False
    set_table_borders(word_table)
    for c_idx in range(n_cols):
        points = widths[c_idx] if widths else 6.0 * 72 / n_cols
        for row in word_table.rows:
            row.cells[c_idx].width = Inches(points / 72.0)
    for r_idx, row in enumerate(rows):
        for c_idx, flow in enumerate(row):
            cell = word_table.cell(r_idx, c_idx)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.TOP
            para = cell.paragraphs[0]
            name = flow.style.name if isinstance(flow, Paragraph) else "Cell"
            name = name if name in STYLE else "Cell"
            style_paragraph(para, name)
            write_markup(para, flow_text(flow), STYLE[name]["size"])
            if name == "CellH":
                shade(cell, "F2F2F2")


def add_image(doc, image, caption):
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_before = Pt(6)
    paragraph.paragraph_format.space_after = Pt(3)
    paragraph.paragraph_format.keep_with_next = True
    paragraph.add_run().add_picture(str(image.filename), width=Inches(image.drawWidth / 72.0))
    if caption is not None:
        cap = doc.add_paragraph()
        style_paragraph(cap, "CapC")
        write_markup(cap, flow_text(caption), STYLE["CapC"]["size"], italic=STYLE["CapC"]["italic"])


def add_paragraph(doc, flow):
    name = flow.style.name
    paragraph = doc.add_paragraph()
    style_paragraph(paragraph, name)
    conf = STYLE[name]
    write_markup(paragraph, flow.text, conf["size"], bold=conf["bold"], italic=conf["italic"])
    ref_no = re.search(r"\[(\d+)\]", flow.text)
    if name == "Ref" and ref_no:
        add_bookmark(paragraph, f"ref{ref_no.group(1)}")


def add_page_number(section):
    paragraph = section.footer.paragraphs[0]
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run()
    run.font.name = "Times New Roman"
    run.font.size = Pt(9)
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.append(begin)
    run._r.append(instr)
    run._r.append(end)


def add_spacer(doc, points=4):
    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_before = Pt(0)
    spacer.paragraph_format.space_after = Pt(0)
    spacer.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    spacer.paragraph_format.line_spacing = Pt(points)
    return spacer


def build():
    story = pdfgen.build_story()

    doc = Document()
    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(10)

    section = doc.sections[0]
    section.page_width = Inches(8.5)
    section.page_height = Inches(11)
    for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
        setattr(section, side, Inches(0.75))
    section.footer_distance = Inches(0.35)
    add_page_number(section)

    for flow in story:
        if isinstance(flow, KeepTogether):
            items = list(flow._content)
            images = [i for i in items if isinstance(i, Image)]
            tables = [i for i in items if isinstance(i, Table)]
            captions = [i for i in items if isinstance(i, Paragraph)]
            if images:
                add_image(doc, images[0], captions[0] if captions else None)
            for table in tables:
                add_table(doc, table)
                add_spacer(doc)
        elif isinstance(flow, Paragraph):
            add_paragraph(doc, flow)
        elif isinstance(flow, Table):
            add_table(doc, flow)
            add_spacer(doc)
        elif isinstance(flow, Spacer):
            continue

    doc.core_properties.title = story[0].text
    doc.core_properties.author = "Suchit Manthen, Hitesh Chaudhari, Tejas Khaire"
    doc.core_properties.subject = "Machine learning based demand forecasting and inventory optimization"
    doc.save(str(DOCX))
    print("Wrote", DOCX)


if __name__ == "__main__":
    build()
