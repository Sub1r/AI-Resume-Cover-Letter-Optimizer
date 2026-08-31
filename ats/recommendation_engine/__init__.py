"""Foundation for rule-based, fact-preserving ATS recommendations.

This package is intentionally not connected to ATS analysis, scoring, the
improvement engine, or the LLM rewrite engine.
"""

from .generator import RecommendationGenerator
from .models import Recommendation, RecommendationContext, RecommendationTemplate

__all__ = [
    "Recommendation",
    "RecommendationContext",
    "RecommendationGenerator",
    "RecommendationTemplate",
]
