import re

from .models import FormattingMetrics
from .parser_constants import RESUME_SECTION_HEADERS
from .parser_helpers import detect_section_header

EMAIL_PATTERN = re.compile(
    r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"
)

PHONE_PATTERN = re.compile(
    r"(?:\+?\d{1,3}[- ]?)?(?:\d{10}|\d{3}[- ]\d{3}[- ]\d{4})"
)


def extract_formatting_metrics(
    resume_text: str,
) -> FormattingMetrics:
    """
    Extract measurable formatting information from a resume.
    """

    lines = resume_text.splitlines()

    total_lines = len(lines)

    empty_lines = sum(
        1
        for line in lines
        if not line.strip()
    )

    
    has_email = EMAIL_PATTERN.search(resume_text) is not None

    has_phone = PHONE_PATTERN.search(resume_text) is not None

    has_contact_info = has_email and has_phone

    headers = set()

    for line in lines:
        header = detect_section_header(
            line.strip(),
            RESUME_SECTION_HEADERS,
        )
        if header:
            headers.add(header)

    headers_found = len(headers)

    return FormattingMetrics(
        has_contact_info=has_contact_info,
        section_headers_found=headers_found,
        total_lines=total_lines,
        empty_lines=empty_lines,
    )