import re

from ats.models import Resume

from ats.experience import extract_experiences

from ats.projects import extract_projects

from ats.normalization import normalize_text

from ats.parser_constants import (
    CATEGORY_LABELS,
    RESUME_SECTION_HEADERS,
)

from ats.parser_helpers import (
    detect_section_header,
    extract_items_from_line,
    extract_skill_categories,
)

from ats.skill_categorizer import categorize_skills, extract_known_skills


_CONTACT_LINE_PATTERN = re.compile(
    r"(?i)(?:\S+@\S+\.\S+|https?://|www\."
    r"|\b(?:github|linkedin|gitlab|bitbucket|twitter)\.com\b"
    r"|\.(?:com|org|io|dev|edu|gov)\b)"
)


def _is_contact_header_line(line: str) -> bool:
    """Return True when a pre-section line looks like contact info or a URL."""
    return _CONTACT_LINE_PATTERN.search(line) is not None

# ============================================================
# EXTRACTION
# ============================================================

def parse_resume(resume_text: str) -> Resume:
    """
    Parse a resume into structured sections.

    Currently extracts skills while preserving the
    architecture for future section parsing.
    """

    resume = Resume()

    resume.experiences = extract_experiences(resume_text)

    resume.projects = extract_projects(resume_text)

    current_section = None
    current_skill_category = None

    for raw_line in resume_text.splitlines():

        line = raw_line.strip()

        if not line:
            continue

        current_section_name = detect_section_header(
    line,
    RESUME_SECTION_HEADERS,
)
        
        if current_section_name:
            current_section = current_section_name

            # Reset the current skill category whenever we enter
            # a new resume section.
            current_skill_category = None

            continue

        if (
            current_section == "skills"
            and normalize_text(line) in CATEGORY_LABELS
        ):
            current_skill_category = normalize_text(line)
            continue

        if current_section == "skills":

            # Try explicit inline categories first ("Languages: Python, Java")
            # so the category label is not glued onto the first skill.
            categorized = extract_skill_categories(line)

            if categorized:
                items = {
                    skill
                    for skills in categorized.values()
                    for skill in skills
                }
            else:
                items = extract_items_from_line(line)

            # Always maintain the flat skill set
            resume.skills.update(items)

            # If the resume doesn't provide canonical categories,
            # infer them from the skills themselves.
            if not categorized:
                categorized = categorize_skills(items)

            for category, skills in categorized.items():
                resume.skill_categories.setdefault(
                    category,
                    set(),
                ).update(skills)

            # If the resume uses multi-line layouts like:
            #
            # Backend
            # FastAPI
            # Flask
            #
            # infer the categories from the individual skills.
            if current_skill_category and items:

                categorized = categorize_skills(items)

                for category, skills in categorized.items():
                    resume.skill_categories.setdefault(
                        category,
                        set(),
                    ).update(skills)

        # Scan non-certification sections (skills, experience, projects,
        # and summary/raw lines before headers except contact/URL lines)
        # for known technical skills.  Certifications are strictly excluded
        # so credentials never leak into resume.skills.
        if current_section in {"skills", "experience", "projects"} or (
            current_section is None and not _is_contact_header_line(line)
        ):
            known_skills = extract_known_skills(line)

            if known_skills:
                resume.skills.update(known_skills)

                for category, skills in categorize_skills(known_skills).items():
                    resume.skill_categories.setdefault(
                        category,
                        set(),
                    ).update(skills)

        resume.sections.setdefault(current_section or "raw", "")
        resume.sections[current_section or "raw"] += line + "\n"
                
    return resume