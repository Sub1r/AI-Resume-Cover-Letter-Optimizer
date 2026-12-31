import re

from ats.models import Education
from ats.parser_constants import RESUME_SECTION_HEADERS
from ats.parser_helpers import detect_section_header


_DEGREE_PATTERN = re.compile(
    r"(?<!\w)(?:"
    r"bachelors?|masters?|associates?|diploma|doctorate"
    r"|b\.tech\.?|btech|m\.tech\.?|mtech"
    r"|b\.sc\.?|bsc|m\.sc\.?|msc"
    r"|b\.s\.?|m\.s\.?|b\.e\.?|m\.e\.?"
    r"|b\.a\.?|ba|m\.a\.?|ma"
    r"|mba|ph\.?d\.?"
    r")(?!\w)",
    re.IGNORECASE,
)


def extract_education(
    resume_text: str,
) -> list[Education]:
    """
    Extract education entries from a resume.
    """

    education = []

    lines = [
        line.strip()
        for line in resume_text.splitlines()
        if line.strip()
    ]

    in_education = False

    current_degree = ""
    current_field = ""
    current_institution = ""

    def save_current_education():

        nonlocal current_degree, current_field, current_institution

        if current_degree and current_institution:

            education.append(
                Education(
                    degree=current_degree,
                    institution=current_institution,
                    field=current_field,
                )
            )

        # Always clear the in-progress entry.  An incomplete entry must not
        # leak its degree or field into the next education record.
        current_degree = ""
        current_field = ""
        current_institution = ""

    for line in lines:

        section = detect_section_header(
            line,
            RESUME_SECTION_HEADERS,
        )

        if section == "education":
            # Support repeated Education headers without combining records.
            if in_education:
                save_current_education()
            in_education = True
            continue

        if not in_education:
            continue

        if section:
            save_current_education()
            break


        lower_line = line.lower()


        is_institution = any(
            keyword in lower_line
            for keyword in [
                "university",
                "college",
                "institute",
                "school",
                "academy",
                "polytechnic",
            ]
        )

        is_field = any(
            keyword in lower_line
            for keyword in [
                "computer science",
                "engineering",
                "business",
                "arts",
                "science",
                "management",
                "information technology",
                "data science",
                "mathematics",
            ]
        )

        is_degree = _DEGREE_PATTERN.search(lower_line) is not None

        # A repeated degree or institution starts the next record.  Detect
        # this before assigning attributes so a new field cannot overwrite
        # the prior record while it is being finalized.
        if (
            (is_degree and current_degree)
            or (is_institution and current_institution)
        ):
            save_current_education()

        if is_degree:
            current_degree = line

        if is_institution:
            current_institution = line

        # Only treat a line as a standalone field if it was not already
        # classified as a degree.  A combined line such as
        # "Bachelor of Science in Computer Science" matches both the degree
        # and field keyword lists; in that case the degree classification
        # takes precedence and the field is left blank.
        if is_field and not is_degree:
            current_field = line

    save_current_education()

    return education
