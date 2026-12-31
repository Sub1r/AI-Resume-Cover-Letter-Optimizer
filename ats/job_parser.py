import re

from ats.models import JobDescription
from ats.normalization import normalize_text
from ats.parser_constants import CATEGORY_LABELS
from ats.parser_helpers import (
    detect_section_header,
    extract_items_from_line,
    extract_skill_categories,
    is_experience_requirement,
)
from ats.skill_categorizer import categorize_skills, extract_known_skills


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
    "education": "education",
    "education requirements": "education",
    "educational requirements": "education",
}

_MAX_EXPLICIT_ITEM_WORDS = 4

_EDUCATION_TERMS: tuple[str, ...] = (
    "bachelor",
    "master",
    "phd",
    "ph.d",
    "doctorate",
    "associate",
    "diploma",
    "mba",
    "b.tech",
    "m.tech",
    "btech",
    "mtech",
    "b.sc",
    "bsc",
    "m.sc",
    "msc",
    "b.s.",
    "m.s.",
    "b.e.",
    "m.e.",
    "b.a.",
    "m.a.",
    "computer science",
    "data science",
    "information technology",
    "engineering",
    "mathematics",
    "business",
    "management",
)

_EDUCATION_TERM_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (
        term,
        re.compile(rf"(?<![\w+#]){re.escape(normalize_text(term))}(?![\w+#])"),
    )
    for term in _EDUCATION_TERMS
)


def _extract_education_terms(line: str) -> set[str]:
    """
    Extract recognized degree and academic-field terms from a JD line.
    """
    normalized = normalize_text(line)
    if not normalized:
        return set()

    return {
        term
        for term, pattern in _EDUCATION_TERM_PATTERNS
        if pattern.search(normalized)
    }


def _extract_requirement_items(line: str, items: set[str]) -> set[str]:
    """
    Extract skills from a JD requirement/preferred line.

    Always captures known technical skills embedded in prose (even when
    the line mentions years of experience).  Explicit short items
    (<= 4 words) are preserved so unknown/custom skills keep working;
    noisy prose fragments (> 4 words) are dropped when known skills were
    found on the line.
    """
    known_skills = extract_known_skills(line)

    if is_experience_requirement(line):
        return known_skills

    if known_skills:
        short_items = {
            item
            for item in items
            if len(item.split()) <= _MAX_EXPLICIT_ITEM_WORDS
        }
        return short_items | known_skills

    return items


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

        if current_section == "education":
            jd.required_education.update(_extract_education_terms(line))
            continue

        items = extract_items_from_line(line)

        if current_section == "required":
            jd.required_education.update(_extract_education_terms(line))

            req_items = _extract_requirement_items(line, items)
            if not req_items:
                continue

            jd.required_skills.update(req_items)

            categorized = (
                {}
                if is_experience_requirement(line)
                else extract_skill_categories(line)
            )

            if not categorized:
                categorized = categorize_skills(req_items)

            for category, skills in categorized.items():
                jd.required_skill_categories.setdefault(
                    category,
                    set(),
                ).update(skills)

            if current_skill_category and req_items:
                jd.required_skill_categories.setdefault(
                    current_skill_category,
                    set(),
                ).update(req_items)

        elif current_section == "preferred":
            pref_items = _extract_requirement_items(line, items)
            if not pref_items:
                continue

            jd.preferred_skills.update(pref_items)

            categorized = (
                {}
                if is_experience_requirement(line)
                else extract_skill_categories(line)
            )

            if not categorized:
                categorized = categorize_skills(pref_items)

            for category, skills in categorized.items():
                jd.preferred_skill_categories.setdefault(
                    category,
                    set(),
                ).update(skills)

            if current_skill_category and pref_items:
                jd.preferred_skill_categories.setdefault(
                    current_skill_category,
                    set(),
                ).update(pref_items)

        elif current_section == "responsibilities":
            if not items or is_experience_requirement(line):
                continue
            jd.responsibilities.update(items)

    return jd
