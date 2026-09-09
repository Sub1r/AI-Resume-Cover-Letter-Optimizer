from ats.models import JobDescription
from ats.normalization import normalize_text
from ats.parser_constants import CATEGORY_LABELS
from ats.parser_helpers import (
    detect_section_header,
    extract_items_from_line,
    extract_skill_categories,
    is_experience_requirement,
)
from ats.skill_categorizer import categorize_skills


SECTION_HEADERS = {
    "requirements": "required",
    "required qualifications": "required",
    "required skills": "required",
    "technical skills": "required",
    "mandatory skills": "required",
    "essential skills": "required",
    "qualifications": "required",
    "skills": "required",
    "preferred": "preferred",
    "preferred skills": "preferred",
    "preferred qualifications": "preferred",
    "desired skills": "preferred",
    "nice to have": "preferred",
    "responsibilities": "responsibilities",
    "what you'll do": "responsibilities",
    "what you will do": "responsibilities",
    "duties": "responsibilities",
    "job responsibilities": "responsibilities",
}


def parse_job_description(job_description: str) -> JobDescription:
    """
    Parse a job description into structured sections.

    The parser reads the document line by line, detects section
    headers, and extracts information into a structured
    JobDescription object.
    """

    jd = JobDescription()

    current_section = None
    current_skill_category = None

    for raw_line in job_description.splitlines():
        line = raw_line.strip()

        if not line:
            continue

        current_section_name = detect_section_header(
            line,
            SECTION_HEADERS,
        )

        if current_section_name:
            current_section = current_section_name
            current_skill_category = None
            continue

        if (
            current_section in {"required", "preferred"}
            and normalize_text(line) in CATEGORY_LABELS
        ):
            current_skill_category = normalize_text(line)
            continue

        items = extract_items_from_line(line)

        if not items:
            continue

        if is_experience_requirement(line):
            continue

        if current_section == "required":
            jd.required_skills.update(items)

            categorized = extract_skill_categories(line)

            if not categorized:
                categorized = categorize_skills(items)

            for category, skills in categorized.items():
                jd.required_skill_categories.setdefault(
                    category,
                    set(),
                ).update(skills)

            if current_skill_category and items:
                jd.required_skill_categories.setdefault(
                    current_skill_category,
                    set(),
                ).update(items)

        elif current_section == "preferred":
            jd.preferred_skills.update(items)

            categorized = extract_skill_categories(line)

            for category, skills in categorized.items():
                jd.preferred_skill_categories.setdefault(
                    category,
                    set(),
                ).update(skills)

            if current_skill_category and items:
                jd.preferred_skill_categories.setdefault(
                    current_skill_category,
                    set(),
                ).update(items)

        elif current_section == "responsibilities":
            jd.responsibilities.update(items)

    return jd
