"""Isolated itinerary renderer. Only bundled artwork may be read from disk."""

import json
import sys
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from unicodedata import east_asian_width
from xml.sax.saxutils import escape, quoteattr

GREEN = "116349"
MUTED = "425F55"
GOLD = "7A5318"
BANNER = "135B47"
LIME = "DCF797"
BAO = Path(__file__).resolve().parent / "assets" / "trip-bao.png"
BANNER_H = 44.5
BAO_W = 61.5


def strap(plan):
    count = sum(k == "day" for k, _, _ in plan["rows"])
    timed = any(k in ("slot", "ride") for k, _, _ in plan["rows"])
    if plan["zh"]:
        return ("分时行程" if timed else "旅行计划") + (f"   /   {count} 天" if count else "")
    title = "TIMED ITINERARY" if timed else "TRAVEL ITINERARY"
    return title + (f"   /   {count} DAY" + ("S" if count != 1 else "") if count else "")


def heading(value):
    # Use a typographic dash between a day number and its heading in the document.
    return value.replace(" · ", " – ").strip().rstrip(".。") or value


def flow(rows):
    """Keep short days intact, but let long days continue over a page boundary."""
    breaks = [i for i, row in enumerate(rows) if row[0] == "day"] + [len(rows)]
    keep = set()
    for first, end in zip(breaks, breaks[1:], strict=False):
        length = sum(
            1 + (sum(2 if east_asian_width(ch) in "WF" else 1 for ch in value) // 68)
            for _, _, value in rows[first:end]
        )
        if length <= 20:
            keep.update(range(first, end - 1))
        elif end - first > 3:
            keep.add(end - 2)
    for i, row in enumerate(rows):
        yield (*row, i in keep)


def word(plan):
    from docx import Document
    from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.opc.constants import RELATIONSHIP_TYPE as RT
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Inches, Pt, RGBColor

    doc = Document()
    meta = doc.core_properties
    meta.author = meta.last_modified_by = "PandaBuddy"
    meta.title = plan["title"]
    meta.comments = ""
    meta.created = meta.modified = datetime.now(UTC)
    section = doc.sections[0]
    section.page_width, section.page_height = Inches(8.5), Inches(11)
    section.left_margin = section.right_margin = section.bottom_margin = Inches(1)
    section.top_margin = Pt(82)
    section.header_distance = Pt(24)

    for name, size, bold in [
        ("Normal", 12, False),
        ("Heading 1", 15, True),
        ("Title", 18, True),
        ("Footer", 10, False),
    ]:
        style = doc.styles[name]
        font = style.font
        font.name = "Times New Roman"
        font.size = Pt(size)
        font.bold = bold
        font.color.rgb = RGBColor.from_string("000000")
        settings = style.element.get_or_add_rPr()
        for key in list(settings.rFonts.attrib):
            if "theme" in key.lower():
                del settings.rFonts.attrib[key]
        settings.rFonts.set(qn("w:eastAsia"), "Arial Unicode MS")
        for tag in ("w:spacing", "w:kern"):
            for el in settings.findall(qn(tag)):
                settings.remove(el)
        pp = style.element.get_or_add_pPr()
        for el in pp.findall(qn("w:pBdr")):
            pp.remove(el)
        pf = style.paragraph_format
        pf.space_before = Pt(9 if name == "Heading 1" else 0)
        pf.space_after = Pt(3.5)
        # The template's East Asian character grid can inflate even short
        # timetable rows in Word and LibreOffice. Keep a consistent baseline.
        snap = OxmlElement("w:snapToGrid")
        snap.set(qn("w:val"), "0")
        pp.append(snap)
        pf.line_spacing = Pt(size * 1.38) if plan["zh"] else 1.1
        pf.keep_with_next = bold
        pf.widow_control = True
    # The illustration lives in the running header, outside the editable body.
    header = section.header
    tail = header.paragraphs[0]
    bar = header.add_table(rows=1, cols=2, width=Inches(6.5))
    bar.autofit = False
    tail._p.addprevious(bar._tbl)
    tail.paragraph_format.line_spacing = Pt(1)
    tail.paragraph_format.space_after = Pt(0)
    margins = OxmlElement("w:tblCellMar")
    for edge in ("top", "left", "bottom", "right"):
        padding = OxmlElement("w:" + edge)
        padding.set(qn("w:w"), "0")
        padding.set(qn("w:type"), "dxa")
        margins.append(padding)
    bar._tbl.tblPr.append(margins)
    for i, width in enumerate((468 - BAO_W - 9, BAO_W + 9)):
        cell = bar.cell(0, i)
        cell.width = bar.columns[i].width = Pt(width)
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        shade = OxmlElement("w:shd")
        shade.set(qn("w:fill"), BANNER)
        cell._tc.get_or_add_tcPr().append(shade)
        p = cell.paragraphs[0]
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.space_before = Pt(0)
        if i:
            # Exact-height lines put part of an inline image above the baseline
            # in Word and LibreOffice. Fit the line to the image instead.
            p.paragraph_format.line_spacing = 1.0
            marker = OxmlElement("w:rPr")
            size = OxmlElement("w:sz")
            size.set(qn("w:val"), "2")
            marker.append(size)
            p._p.get_or_add_pPr().append(marker)
            mark = p.add_run()
            mark.font.size = Pt(1)
            picture = mark.add_picture(BytesIO(BAO.read_bytes()), width=Pt(BAO_W), height=Pt(BANNER_H))
            picture._inline.docPr.set("descr", "手拿地图的阿宝" if plan["zh"] else "Bao with a map")
        else:
            for name, height, size, colour in [
                ("PandaBuddy", 20, 16, "FFFFFF"),
                (strap(plan), 13, 9.5, LIME),
            ]:
                if colour == LIME:
                    p = cell.add_paragraph()
                p.paragraph_format.left_indent = Pt(13)
                p.paragraph_format.space_after = Pt(0)
                p.paragraph_format.line_spacing = Pt(height)
                run = p.add_run(name)
                run.bold = True
                run.font.size = Pt(size)
                run.font.color.rgb = RGBColor.from_string(colour)
    foot = section.footer.paragraphs[0]
    foot.alignment = WD_ALIGN_PARAGRAPH.CENTER
    page = OxmlElement("w:fldSimple")
    page.set(qn("w:instr"), "PAGE")
    foot._p.append(page)

    def secondary(p, content, color=MUTED):
        r = p.add_run(content)
        r.font.size = Pt(10.5)
        r.font.color.rgb = RGBColor.from_string(color)

    doc.add_heading(heading(plan["title"]), 0)
    for kind, clock, value, keep in flow(plan["rows"]):
        if kind == "day":
            doc.add_heading(heading(value), 1)
            continue
        p = doc.add_paragraph()
        fmt = p.paragraph_format
        fmt.keep_with_next = keep
        if kind == "estimate":
            secondary(p, value, GOLD)
            fmt.keep_with_next = True
        elif kind == "ride":
            fmt.keep_together = True
            fmt.space_before = Pt(3)
            stamp = p.add_run(clock + "   ")
            stamp.bold = True
            stamp.font.color.rgb = RGBColor.from_string(GREEN)
            p.add_run(value)
        else:
            if clock:
                fmt.left_indent = Inches(0.82)
                fmt.first_line_indent = Inches(-0.82)
                fmt.tab_stops.add_tab_stop(Inches(0.82))
                fmt.keep_together = True
                stamp = p.add_run(clock + "\t")
                stamp.bold = True
                stamp.font.color.rgb = RGBColor.from_string(GREEN)
            p.add_run(value)
    secondary(doc.add_paragraph(), plan["footer"])
    if plan["links"]:
        doc.add_heading(plan["heading"], 1)
        for name, url, detail in plan["links"]:
            p = doc.add_paragraph()
            p.paragraph_format.keep_together = True
            r = p.add_run(name)
            if url:
                link = OxmlElement("w:hyperlink")
                link.set(qn("r:id"), p.part.relate_to(url, RT.HYPERLINK, is_external=True))
                r.underline = True
                r.font.color.rgb = RGBColor.from_string(GREEN)
                link.append(r._r)
                p._p.append(link)
            else:
                r.bold = True
            if detail:
                secondary(p, "\n" + detail)
    buf = BytesIO()
    doc.save(buf)
    return buf.getvalue()


def pdf(plan):
    from reportlab.lib.colors import HexColor
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.cidfonts import UnicodeCIDFont
    from reportlab.platypus import Paragraph, SimpleDocTemplate

    normal, bold, cjk = "Times-Roman", "Times-Bold", "STSong-Light"
    pdfmetrics.registerFont(UnicodeCIDFont(cjk))

    def runs(text, font):
        # Escape all plan/label text before the small, fixed set of layout tags is added.
        chunks = []
        fallback = False
        widths = getattr(pdfmetrics.getFont(font).face, "charWidths", None)
        for ch in text:
            code = ord(ch)
            other = code not in widths if widths else code > 255
            if other != fallback:
                chunks.append(f'<font name="{cjk}">' if other else "</font>")
                fallback = other
            chunks.append(escape(ch))
        if fallback:
            chunks.append("</font>")
        return "".join(chunks)

    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        topMargin=76,
        bottomMargin=65,
        leftMargin=52,
        rightMargin=52,
        title=plan["title"],
        author="PandaBuddy",
        subject="Itinerary",
    )
    styles = {}
    for key, font, sz, col, before, after, keep in [
        ("title", bold, 21, "153A31", 0, 10, True),
        ("day", bold, 16, "163D34", 8, 4, True),
        ("body", normal, 12, "192F2A", 0, 5, False),
        ("slot", normal, 12, "192F2A", 0, 3.5, False),
        ("estimate", normal, 11, GOLD, 0, 6, True),
        ("ride", normal, 12, "192F2A", 3, 6, False),
        ("foot", normal, 10.5, MUTED, 5, 7, False),
        ("link", normal, 12, GREEN, 2, 2, False),
        ("meta", normal, 10.5, MUTED, 0, 5, False),
    ]:
        styles[key] = ParagraphStyle(
            key,
            fontName=font,
            fontSize=sz,
            textColor=HexColor("#" + col),
            leading=sz * 1.4,
            allowWidows=0,
            allowOrphans=0,
            spaceBefore=before,
            spaceAfter=after,
            keepWithNext=keep,
            leftIndent=62 if key == "slot" else 0,
            bulletIndent=0,
            bulletFontName=bold,
            bulletFontSize=12,
            bulletColor=HexColor("#" + GREEN),
            splitLongWords=True,
        )
    story = []

    def add(key, value, clock="", url="", keep=False):
        style = styles[key]
        wrap = any("\u3000" <= ch <= "\u9fff" for ch in value)
        if keep or wrap:
            style = ParagraphStyle(
                key + "-flow",
                parent=style,
                keepWithNext=keep or style.keepWithNext,
                wordWrap="CJK" if wrap else None,
            )
        content = runs(value, style.fontName)
        if key == "ride":
            content = f'<font name="{bold}" color="#{GREEN}">{runs(clock, bold)}</font> &#160; ' + content
            clock = ""
        if url:
            content = f"<link href={quoteattr(url)}><u>{content}</u></link>"
        if clock and any(ord(ch) > 255 and ch != "≈" for ch in clock):
            style = ParagraphStyle(key + "-clock", parent=style, bulletFontName=cjk)
        story.append(Paragraph(content, style, bulletText=clock or None))

    add("title", heading(plan["title"]))
    for kind, clock, value, keep in flow(plan["rows"]):
        add(kind, heading(value) if kind == "day" else value, clock, keep=keep)
    add("foot", plan["footer"])
    if plan["links"]:
        add("day", plan["heading"])
        for name, url, detail in plan["links"]:
            add("link" if url else "body", name, url=url, keep=bool(detail))
            if detail:
                add("meta", detail)

    def page(canvas, doc):
        canvas.saveState()
        y = A4[1] - 24 - BANNER_H
        canvas.setFillColor(HexColor("#" + BANNER))
        canvas.rect(58, y, A4[0] - 116, BANNER_H, stroke=0, fill=1)
        canvas.saveState()
        clip = canvas.beginPath()
        clip.rect(58, y, A4[0] - 116, BANNER_H)
        canvas.clipPath(clip, stroke=0, fill=0)
        canvas.drawImage(str(BAO), A4[0] - 58 - 9 - BAO_W, y, BAO_W, BANNER_H)
        canvas.restoreState()
        canvas.setFillColor(HexColor("#FFFFFF"))
        canvas.setFont(bold, 16)
        canvas.drawString(71, y + 23, "PandaBuddy")
        canvas.setFillColor(HexColor("#" + LIME))
        canvas.setFont(cjk if plan["zh"] else bold, 9.5)
        canvas.drawString(71, y + 9, strap(plan))
        canvas.setFillColor(HexColor("#" + GREEN))
        canvas.setFont(normal, 10)
        canvas.drawCentredString(A4[0] / 2, 35, str(doc.page))
        canvas.restoreState()

    doc.build(story, onFirstPage=page, onLaterPages=page)
    return buf.getvalue()


if __name__ == "__main__":
    output = {"docx": word, "pdf": pdf}[sys.argv[1]]
    sys.stdout.buffer.write(output(json.load(sys.stdin.buffer)))
