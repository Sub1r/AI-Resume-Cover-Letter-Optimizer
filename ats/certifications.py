from ats.models import Certification
from ats.parser_constants import RESUME_SECTION_HEADERS
from ats.parser_helpers import detect_section_header


def extract_certifications(
    resume_text: str,
) -> list[Certification]:
    """
    Extract certifications from the resume.
    """

    certifications = []

    lines = [
        line.strip()
        for line in resume_text.splitlines()
        if line.strip()
    ]

    in_certifications = False

    for line in lines:

        section = detect_section_header(
            line,
            RESUME_SECTION_HEADERS,
        )

        if section == "certifications":
            in_certifications = True
            continue

        if not in_certifications:
            continue

        # A certification section ends as soon as another recognized resume
        # section starts.  This prevents section content from becoming a
        # certification merely because it follows the heading.
        if section:
            break

        certifications.append(
            Certification(
                name=line
            )
        )

    return certifications
