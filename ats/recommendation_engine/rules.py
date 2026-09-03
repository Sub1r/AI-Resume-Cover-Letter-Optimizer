"""Template lookup helpers, kept separate from template wording.

This module has no ATS, scoring, improvement-engine, or rewrite-engine logic.
"""

from .findings import ExperienceGapFinding, FormattingFinding
from .models import RecommendationTemplate
from .templates.certifications import MISSING_CERTIFICATION_TEMPLATE
from .templates.education import MISSING_DEGREE_TEMPLATE
from .templates.experience import EXPERIENCE_GAP_TEMPLATE
from .templates.formatting import (
    MISSING_CONTACT_INFORMATION_TEMPLATE,
    STANDARD_SECTION_TEMPLATE,
)
from .templates.skills import SKILL_TEMPLATES
from .templates.soft_skills import SOFT_SKILL_EVIDENCE_TEMPLATE


def get_skill_template(skill: str) -> RecommendationTemplate | None:
    """Return a template for a supported skill, if one is defined."""

    normalized_skill = skill.strip().casefold()
    aliases = {
        "cicd": "ci/cd",
        "ci cd": "ci/cd",
        "continuous integration/continuous delivery": "ci/cd",
    }
    return SKILL_TEMPLATES.get(aliases.get(normalized_skill, normalized_skill))


def get_experience_template(
    finding: ExperienceGapFinding,
) -> RecommendationTemplate:
    """Return the template for a factual experience-gap finding."""

    return EXPERIENCE_GAP_TEMPLATE


def get_education_template() -> RecommendationTemplate:
    """Return the reusable missing-degree template."""

    return MISSING_DEGREE_TEMPLATE


def get_certification_template() -> RecommendationTemplate:
    """Return the reusable missing-certification template."""

    return MISSING_CERTIFICATION_TEMPLATE


def get_formatting_template(
    finding: FormattingFinding,
) -> RecommendationTemplate | None:
    """Return the template for a deterministic formatting issue."""

    templates = {
        "missing_contact_information": MISSING_CONTACT_INFORMATION_TEMPLATE,
        "incomplete_section_headings": STANDARD_SECTION_TEMPLATE,
    }
    return templates.get(finding.issue_type)


def get_soft_skill_template() -> RecommendationTemplate:
    """Return the reusable soft-skill-evidence template."""

    return SOFT_SKILL_EVIDENCE_TEMPLATE
