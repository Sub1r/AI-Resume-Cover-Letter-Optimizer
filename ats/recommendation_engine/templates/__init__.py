"""Reusable, fact-preserving wording grouped by recommendation domain."""

from .certifications import MISSING_CERTIFICATION_TEMPLATE
from .education import MISSING_DEGREE_TEMPLATE
from .experience import EXPERIENCE_GAP_TEMPLATE
from .skills import SKILL_TEMPLATES

__all__ = [
    "EXPERIENCE_GAP_TEMPLATE",
    "MISSING_CERTIFICATION_TEMPLATE",
    "MISSING_DEGREE_TEMPLATE",
    "SKILL_TEMPLATES",
]
