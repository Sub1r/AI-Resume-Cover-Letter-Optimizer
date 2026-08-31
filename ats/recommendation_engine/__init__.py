"""Foundation for rule-based, fact-preserving ATS recommendations.

The package owns typed findings, rule selection, and reusable recommendation
content. It does not call ATS analysis, scoring, or the LLM rewrite engine.
"""

from .findings import (
    ExperienceGapFinding,
    FormattingFinding,
    MissingCertificationFinding,
    MissingEducationFinding,
    RecommendationFinding,
    SkillFinding,
    SoftSkillFinding,
)
from .generator import RecommendationGenerator
from .models import Recommendation, RecommendationContext, RecommendationTemplate

__all__ = [
    "Recommendation",
    "RecommendationContext",
    "RecommendationFinding",
    "RecommendationGenerator",
    "RecommendationTemplate",
    "SkillFinding",
    "ExperienceGapFinding",
    "MissingEducationFinding",
    "MissingCertificationFinding",
    "FormattingFinding",
    "SoftSkillFinding",
]
