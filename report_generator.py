from html import escape
from io import BytesIO
import re

from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import getSampleStyleSheet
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
