from html import escape
from io import BytesIO
import re

from docx import Document
from docx.shared import Inches, Pt
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer


_BOLD_RE = re.compile(r"\*\*(.+?)\*\*")


def _format_paragraph_text(text: str) -> str:
    """
    Escape XML/HTML characters for ReportLab Paragraph and convert simple
    markdown bold markers (``**...**``) to ``<b>...</b>``.
    """
    escaped = escape(text, quote=False)
    escaped = _BOLD_RE.sub(r"<b>\1</b>", escaped)
    return escaped.replace("\n", "<br/>")


def generate_pdf_report(title, content):
    """
    Generate a PDF report and return it as bytes.

    Parameters
    ----------
    title : str
        The title displayed at the top of the PDF.

    content : str
        The main body text of the report.

    Returns
    -------
    bytes
        The generated PDF as a byte string.
    """

    safe_title = (
        title.replace("\r\n", "\n").replace("\r", "\n")
        if isinstance(title, str)
        else ""
    )
    safe_content = (
        content.replace("\r\n", "\n").replace("\r", "\n")
        if isinstance(content, str)
        else ""
    )

    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=LETTER,
        title=safe_title or "Resume Analysis Report",
        invariant=1,
    )
    styles = getSampleStyleSheet()

    elements = [
        Paragraph(_format_paragraph_text(safe_title), styles["Heading1"]),
        Spacer(1, 8),
    ]

    blocks = [
        block.strip()
        for block in safe_content.split("\n\n")
        if block.strip()
    ]

    if not blocks:
        elements.append(
            Paragraph(_format_paragraph_text(safe_content), styles["BodyText"])
        )
    else:
        for block in blocks:
            elements.append(
                Paragraph(_format_paragraph_text(block), styles["BodyText"])
            )
            elements.append(Spacer(1, 6))

    document.build(elements)

    buffer.seek(0)
    return buffer.getvalue()


def _normalize_newlines(text) -> str:
    if not isinstance(text, str):
        return ""
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _split_paragraphs(text: str) -> list[str]:
    normalized = _normalize_newlines(text)
    return [block.strip() for block in normalized.split("\n\n") if block.strip()]


def generate_cover_letter_docx(
    cover_letter_text: str,
    title: str = "Tailored Cover Letter",
) -> bytes:
    """
    Generate a clean, single-column ATS-friendly DOCX cover letter in
    memory and return it as bytes.
    """
    document = Document()

    for section in document.sections:
        section.top_margin = Inches(1.0)
        section.bottom_margin = Inches(1.0)
        section.left_margin = Inches(1.0)
        section.right_margin = Inches(1.0)

    normal_style = document.styles["Normal"]
    normal_style.font.name = "Calibri"
    normal_style.font.size = Pt(11)

    safe_title = _normalize_newlines(title).strip()
    if safe_title:
        heading_para = document.add_paragraph()
        heading_para.paragraph_format.space_after = Pt(10)
        run = heading_para.add_run(safe_title)
        run.bold = True
        run.font.name = "Calibri"
        run.font.size = Pt(13)

    blocks = _split_paragraphs(cover_letter_text)
    if not blocks:
        document.add_paragraph(_normalize_newlines(cover_letter_text))
    else:
        for block in blocks:
            para = document.add_paragraph()
            para.paragraph_format.space_after = Pt(8)
            lines = block.split("\n")
            for idx, line in enumerate(lines):
                run = para.add_run(line)
                run.font.name = "Calibri"
                run.font.size = Pt(11)
                if idx < len(lines) - 1:
                    run.add_break()

    buffer = BytesIO()
    document.save(buffer)
    buffer.seek(0)
    return buffer.getvalue()


def generate_cover_letter_pdf(
    cover_letter_text: str,
    title: str = "Tailored Cover Letter",
) -> bytes:
    """
    Generate a clean, letter-formatted PDF cover letter deterministically
    (``invariant=1``) and return it as bytes.
    """
    safe_title = _normalize_newlines(title).strip()
    safe_body = _normalize_newlines(cover_letter_text)

    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=LETTER,
        leftMargin=54,
        rightMargin=54,
        topMargin=54,
        bottomMargin=54,
        title=safe_title or "Cover Letter",
        invariant=1,
    )
    styles = getSampleStyleSheet()
    body_style = ParagraphStyle(
        "CoverLetterBody",
        parent=styles["BodyText"],
        fontSize=11,
        leading=15,
        spaceAfter=8,
    )

    blocks = _split_paragraphs(safe_body)
    elements = []

    if not blocks:
        elements.append(Paragraph(_format_paragraph_text(safe_body), body_style))
    else:
        for block in blocks:
            elements.append(Paragraph(_format_paragraph_text(block), body_style))

    document.build(elements)
    buffer.seek(0)
    return buffer.getvalue()
