from ats.models import ATSResult
from ats.recommendation_engine.adapters import adapt_soft_skill_match
from ats.recommendation_engine.generator import RecommendationGenerator

from .improvement_models import Improvement


def generate_soft_skill_improvements(
    result: ATSResult,
) -> list[Improvement]:
    """Generate evidence-based improvements for missing soft skills."""

    match = result.soft_skill_match
    if match is None or not match.missing:
        return []

    finding = adapt_soft_skill_match(match)
    recommendations = RecommendationGenerator().generate([finding])

    if not recommendations:
        return []

    recommendation = recommendations[0]
    missing_skills = ", ".join(skill.title() for skill in finding.missing_skills)

    return [
        Improvement(
            category="Soft Skills",
            title=recommendation.title,
            issue=f"Your resume does not provide evidence for: {missing_skills}.",
            recommendation=recommendation.content,
            priority="Medium",
        )
    ]
