import re

from ats.constants import SYNONYM_MAP

from dataclasses import dataclass, field

from typing import Set

from ats.models import (
    ATSResult,
    CategoryMatch,
    JobDescription,
    Resume,
    SkillMatch,
)

from ats.normalization import (
    normalize_text,
    normalize_unicode,
    normalize_separators,
    apply_synonyms,
    collapse_whitespace,
)

from ats.resume_parser import parse_resume

from ats.projects import extract_projects

from ats.project_scoring import score_projects

from ats.education import extract_education

from ats.education_scoring import score_education

from ats.certifications import extract_certifications

from ats.certification_scoring import score_certifications

from ats.soft_skills import extract_soft_skills

from ats.soft_skill_scoring import (
    match_soft_skills,
    score_soft_skills,
)

from ats.experience import (
    extract_required_years,
    calculate_experience_years,
    score_experience,
)

from ats.parser_constants import (
    RESUME_SECTION_HEADERS,
    CATEGORY_LABELS,
)

from ats.parser_helpers import (
    detect_section_header,
    extract_items_from_line,
    extract_skill_categories,
    tokenize_line,
    clean_item,
    is_experience_requirement,
)

from ats.formatting import extract_formatting_metrics

from ats.formatting_scoring import score_formatting

from ats.skill_categorizer import categorize_skills

# ============================================================
# CONFIGURATION
# ============================================================

SCORE_WEIGHTS = {
    "skills": 45,
    "experience": 20,
    "projects": 10,
    "education": 5,
    "certifications": 5,
    "soft_skills": 10,
    "formatting": 5,
}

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

# ============================================================
# TEXT NORMALIZATION
# ============================================================

def _old_normalize_text(text: str) -> str:

    if not text:
        return ""

    text = text.lower()

    text = normalize_unicode(text)

    text = normalize_separators(text)

    text = apply_synonyms(text)

    text = collapse_whitespace(text)

    return text

def _old_normalize_unicode(text: str) -> str:

    return (
        text.replace("–", "-")
            .replace("—", "-")
            .replace("’", "'")
            .replace("“", '"')
            .replace("”", '"')
    )

def _old_normalize_separators(text: str) -> str:

    text = re.sub(r"[_\-]+", " ", text)

    text = re.sub(
        r"[^\w\s./+#]",
        " ",
        text
    )

    return text

def _old_apply_synonyms(text: str) -> str:

    for old, new in SYNONYM_MAP.items():

        pattern = rf"\b{re.escape(old)}\b"

        text = re.sub(pattern, new, text)

    return text

def _old_collapse_whitespace(text: str) -> str:

    return re.sub(
        r"\s+",
        " ",
        text
    ).strip()

# ============================================================
# EXTRACTION
# ============================================================

def detect_section_header(
    line: str,
    section_headers: dict[str, str],
) -> str | None:
    """
    Detect whether a line is a known section header.

    Returns the normalized section name (e.g. "skills",
    "required", "preferred") or None.
    """

    normalized = normalize_text(line)

    # Remove common markdown prefixes
    normalized = normalized.lstrip("#").strip()

    # Remove trailing colon
    normalized = normalized.rstrip(":").strip()

    return section_headers.get(normalized)

def extract_skill_categories(line: str) -> dict[str, set[str]]:
    """
    Extract categorized skills from a resume line.

    Example:
        Languages: Python, Java
        Frameworks: FastAPI, Django
    """

    results: dict[str, set[str]] = {}

    if ":" not in line:
        return results

    category_text, skills_text = line.split(":", 1)

    category = normalize_text(category_text)

    if category not in CATEGORY_LABELS:
        return results

    skills = extract_items_from_line(skills_text)

    if skills:
        results[category] = skills

    return results

def legacy_parse_resume(resume_text: str) -> Resume:
    """
    Parse a resume into structured sections.

    Currently extracts skills while preserving the
    architecture for future section parsing.
    """

    resume = Resume()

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

            items = extract_items_from_line(line)

            # Always maintain the flat skill set
            resume.skills.update(items)

            # Support the existing "Category: skill1, skill2" format
            categorized = extract_skill_categories(line)

            for category, skills in categorized.items():
                resume.skill_categories.setdefault(category, set()).update(skills)

            # Support multi-line category layouts
            if current_skill_category and items:
                resume.skill_categories.setdefault(
                    current_skill_category,
                    set()
                ).update(items)

                resume.sections.setdefault(current_section or "raw", "")
                resume.sections[current_section or "raw"] += line + "\n"

    return resume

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

            # Reset the current skill category whenever we
            # enter a new JD section.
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

            # Maintain backward compatibility
            jd.required_skills.update(items)

            # Try explicit categories first
            categorized = extract_skill_categories(line)

            # NEW:
            # If the line doesn't contain an explicit category,
            # infer categories from the individual skills.
            if not categorized:
                categorized = categorize_skills(items)

            for category, skills in categorized.items():
                jd.required_skill_categories.setdefault(
                    category,
                    set()
                ).update(skills)

            # Existing support for multi-line category layouts
            if current_skill_category and items:
                jd.required_skill_categories.setdefault(
                    current_skill_category,
                    set()
                ).update(items)

        elif current_section == "preferred":

            # Maintain backward compatibility
            jd.preferred_skills.update(items)

            # Support inline categories
            categorized = extract_skill_categories(line)

            for category, skills in categorized.items():
                jd.preferred_skill_categories.setdefault(
                    category,
                    set()
                ).update(skills)

            # Support multi-line categories
            if current_skill_category and items:
                jd.preferred_skill_categories.setdefault(
                    current_skill_category,
                    set()
                ).update(items)

        elif current_section == "responsibilities":
            jd.responsibilities.update(items)

    return jd


# ============================================================
# MATCHING
# ============================================================

def match_skills(resume_skills, required_skills):

    matched = resume_skills & required_skills
    missing = required_skills - resume_skills

    return SkillMatch(
        matched=matched,
        missing=missing,
        score=0.0
    )

def match_skill_categories(
    resume_categories: dict[str, set[str]],
    job_categories: dict[str, set[str]],
) -> dict[str, CategoryMatch]:
    """
    Match resume skills against job skills by category.
    """

    matches: dict[str, CategoryMatch] = {}

    for category, required_skills in job_categories.items():

        candidate_skills = resume_categories.get(category, set())

        matched = candidate_skills & required_skills
        missing = required_skills - candidate_skills

        if required_skills:
            score = (len(matched) / len(required_skills)) * 100
        else:
            score = 100.0

        matches[category] = CategoryMatch(
            category=category,
            matched=matched,
            missing=missing,
            score=round(score, 1),
        )

    return matches


# ============================================================
# SCORING
# ============================================================

def score_skills(skill_match: SkillMatch):

    if not skill_match.matched and not skill_match.missing:
        return 0

    total = len(skill_match.matched) + len(skill_match.missing)

    return round(
        len(skill_match.matched) / total
        * SCORE_WEIGHTS["skills"]
    )


def calculate_final_score(section_scores):

    return min(sum(section_scores.values()), 100)


# ============================================================
# MAIN PUBLIC FUNCTION
# ============================================================

def analyze_resume(resume_text: str, job_description: str):
    """
    Main ATS analysis pipeline.
    """

    resume = parse_resume(resume_text)

    job = parse_job_description(job_description)

    projects = extract_projects(resume_text)

    education = extract_education(resume_text)

    certifications = extract_certifications(resume_text)

    for certification in certifications:
        normalized = normalize_text(certification.name)
        resume.skills.add(normalized)

    resume.projects = projects

    resume.education = education

    resume.certifications = certifications

    formatting_metrics = extract_formatting_metrics(
    resume_text
    )

    resume_soft_skills = extract_soft_skills(resume_text)

    required_soft_skills = extract_soft_skills(job_description)

    skill_match = match_skills(
        resume.skills,
        job.required_skills,
    )

    soft_skill_match = match_soft_skills(
    resume_soft_skills,
    required_soft_skills,
    )

    category_matches = match_skill_categories(
        resume.skill_categories,
        job.required_skill_categories,
    )

    candidate_years = calculate_experience_years(
        resume.experiences
    )

    required_years = extract_required_years(
        job_description
    )

    experience_score = score_experience(
        candidate_years,
        required_years,
    )

    soft_skill_score = score_soft_skills(
    soft_skill_match
    )

    formatting_score = score_formatting(
    formatting_metrics
    )

    section_scores = {
        "skills": score_skills(skill_match),

        "experience": experience_score,

        "projects": score_projects(
            projects,
            job.required_skills,
        ),

        "education": score_education(
            education,
            job.required_skills,
        ),

        "certifications": score_certifications(
            certifications,
            job.required_skills,
        ),

        "soft_skills": soft_skill_score,

        "formatting": formatting_score,
    }

    result = ATSResult()

    result.ats_score = calculate_final_score(section_scores)

    result.matched_skills = sorted(skill_match.matched)

    result.missing_skills = sorted(skill_match.missing)

    result.section_scores = section_scores

    result.category_matches = category_matches

    result.experience_years = candidate_years

    result.required_experience_years = required_years

    result.resume = resume

    result.skill_match = skill_match

    result.soft_skill_match = soft_skill_match

    result.formatting_metrics = formatting_metrics

    return result

def calculate_match_score(resume_text: str, job_description: str):
    """
    Backward-compatible wrapper.

    Keeps the old API working while the new ATS engine
    is being developed.
    """

    result = analyze_resume(resume_text, job_description)

    return (
        result.ats_score,
        result.matched_skills,
        result.missing_skills,
    )
