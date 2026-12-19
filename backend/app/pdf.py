import html
import io
import re
from datetime import datetime, timezone
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import BaseDocTemplate, Frame, PageTemplate, Paragraph, Spacer, PageBreak
from reportlab.platypus.tableofcontents import TableOfContents


def inline_markup(text: str) -> str:
    value = escape(text)
    value = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", value)
    return re.sub(r"\*(.+?)\*", r"<i>\1</i>", value)


class NumberedCanvas(Canvas):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_states = []

    def showPage(self):
        self._saved_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        page_count = len(self._saved_states)
        for state in self._saved_states:
            self.__dict__.update(state)
            if self._pageNumber > 1:
                self.setFont("Helvetica", 8)
                self.setFillColor(colors.HexColor("#667085"))
                self.drawCentredString(A4[0] / 2, 12 * mm, f"{self._pageNumber} / {page_count}")
            Canvas.showPage(self)
        Canvas.save(self)


class MadadDocTemplate(BaseDocTemplate):
    def afterFlowable(self, flowable):
        if isinstance(flowable, Paragraph) and flowable.style.name in {"MadadHeading1", "MadadHeading2"}:
            level = 0 if flowable.style.name == "MadadHeading1" else 1
            text = flowable.getPlainText()
            key = f"toc-{self.page}-{len(text)}-{id(flowable)}"
            self.canv.bookmarkPage(key)
            self.canv.addOutlineEntry(text, key, level=level, closed=False)
            self.notify("TOCEntry", (level, text, self.page, key))


def create_pdf(title: str, content: str, sources: list[dict] | None = None) -> bytes:
    buffer = io.BytesIO()
    doc = MadadDocTemplate(buffer, pagesize=A4, rightMargin=22 * mm, leftMargin=22 * mm,
                           topMargin=22 * mm, bottomMargin=24 * mm, title=title[:200], author="Madad")
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="normal")
    doc.addPageTemplates([PageTemplate(id="main", frames=[frame])])
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="CoverTitle", parent=styles["Title"], fontName="Helvetica-Bold", fontSize=25,
                              leading=31, textColor=colors.HexColor("#252642"), alignment=TA_CENTER, spaceAfter=18))
    styles.add(ParagraphStyle(name="MadadHeading1", parent=styles["Heading1"], fontSize=17, leading=22,
                              textColor=colors.HexColor("#39348e"), spaceBefore=14, spaceAfter=8, keepWithNext=True))
    styles.add(ParagraphStyle(name="MadadHeading2", parent=styles["Heading2"], fontSize=13, leading=17,
                              textColor=colors.HexColor("#5149c8"), spaceBefore=10, spaceAfter=5, keepWithNext=True))
    styles.add(ParagraphStyle(name="MadadBody", parent=styles["BodyText"], fontName="Helvetica", fontSize=10,
                              leading=15, textColor=colors.HexColor("#303447"), spaceAfter=7))
    styles.add(ParagraphStyle(name="MadadSmall", parent=styles["BodyText"], fontSize=8, leading=11,
                              textColor=colors.HexColor("#667085"), spaceAfter=5))
    story = [Spacer(1, 48 * mm), Paragraph(inline_markup(title[:200]), styles["CoverTitle"]),
             Paragraph("Prepared by Madad", ParagraphStyle("CoverSub", parent=styles["BodyText"], alignment=TA_CENTER,
                                                              textColor=colors.HexColor("#667085"))), Spacer(1, 8 * mm),
             Paragraph(datetime.now(timezone.utc).strftime("Generated %B %d, %Y (UTC)"),
                       ParagraphStyle("CoverDate", parent=styles["BodyText"], alignment=TA_CENTER,
                                      fontSize=9, textColor=colors.HexColor("#8a8fa1"))), PageBreak()]
    if len(content) > 1800 or content.count("\n") >= 20:
        story.extend([Paragraph("Contents", styles["MadadHeading1"]), TableOfContents(), PageBreak()])
    in_code, code_lines = False, []
    for raw in content[:40000].splitlines():
        line = raw.rstrip()
        if line.startswith("```"):
            if in_code:
                story.append(Paragraph("<br/>".join(escape(part) or "&nbsp;" for part in code_lines), styles["Code"]))
                code_lines, in_code = [], False
            else:
                in_code = True
            continue
        if in_code:
            code_lines.append(line)
        elif not line.strip():
            story.append(Spacer(1, 2 * mm))
        elif line.startswith("### "):
            story.append(Paragraph(inline_markup(line[4:]), styles["MadadHeading2"]))
        elif line.startswith(("## ", "# ")):
            story.append(Paragraph(inline_markup(line[3:] if line.startswith("## ") else line[2:]), styles["MadadHeading1"]))
        elif line.startswith(("- ", "* ")):
            story.append(Paragraph("• " + inline_markup(line[2:]), styles["MadadBody"]))
        else:
            story.append(Paragraph(inline_markup(line), styles["MadadBody"]))
    if code_lines:
        story.append(Paragraph("<br/>".join(escape(part) or "&nbsp;" for part in code_lines), styles["Code"]))
    if sources:
        story.append(Paragraph("References and sources", styles["MadadHeading1"]))
        for index, source in enumerate(sources[:20], 1):
            url = str(source.get("url", ""))
            source_date = f" · {source['published_date']}" if source.get("published_date") else ""
            label = html.escape((str(source.get("title", url or f"Source {index}")) + source_date)[:400])
            if url.startswith(("https://", "http://")):
                story.append(Paragraph(f'{index}. <link href="{html.escape(url, quote=True)}" color="#5149c8">{label}</link>', styles["MadadSmall"]))
            else:
                story.append(Paragraph(f"{index}. {label}", styles["MadadSmall"]))
    doc.multiBuild(story, canvasmaker=NumberedCanvas)
    return buffer.getvalue()
