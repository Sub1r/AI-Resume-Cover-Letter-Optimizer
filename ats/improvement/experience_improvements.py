from ats.models import ATSResult
from ats.recommendation_engine.adapters import adapt_experience_gap
from ats.recommendation_engine.generator import RecommendationGenerator

from .improvement_models import Improvement


def generate_experience_improvements(
    result: ATSResult,
) -> list[Improvement]:

    if result.required_experience_years is None:
        return []

    if result.required_experience_years == 0:
        return []

    if result.experience_years >= result.required_experience_years:
        return []

    finding = adapt_experience_gap(result)
    recommendations = RecommendationGenerator().generate([finding])

    if not recommendations:
        return _generate_legacy_experience_improvement(result)

    recommendation = recommendations[0]

    return [
        Improvement(
            category="Experience",
            title=recommendation.title,
            issue=_experience_issue(result),
            recommendation=recommendation.content,
            priority="High",
        )
    ]


def _generate_legacy_experience_improvement(
    result: ATSResult,
) -> list[Improvement]:
    """Preserve the existing output if no experience template is available."""

    return [
        Improvement(
            category="Experience",
            title="Experience Requirement",
            issue=_experience_issue(result),
            recommendation=(
                "Highlight any additional relevant professional, "
                "freelance, internship, or academic experience "
                "that demonstrates your qualifications."
            ),
            priority="High",
        )
    ]


def _experience_issue(result: ATSResult) -> str:
    """Build the existing experience-gap issue text from ATS facts."""

    return (
        f"The job requires {result.required_experience_years} years "
        f"of experience, but your resume shows {result.experience_years}."
    )
