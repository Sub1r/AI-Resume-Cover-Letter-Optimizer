from ats.models import Resume
from ats.recommendation_engine.adapters import adapt_missing_education
from ats.recommendation_engine.generator import RecommendationGenerator

from .improvement_models import Improvement


def generate_education_improvements(
    resume: Resume,
) -> list[Improvement]:
    """
    Generate education-related resume improvement suggestions.
    """

    valid_education = [
        education
        for education in resume.education
        if education.degree.strip()
        or education.institution.strip()
    ]

    if valid_education:
        return []

    finding = adapt_missing_education(resume)
    recommendations = RecommendationGenerator().generate([finding])

    if not recommendations:
        return _generate_legacy_education_improvement()

    recommendation = recommendations[0]

    return [
        Improvement(
            category="Education",
            title=recommendation.title,
            issue="Your resume does not include any education information.",
            recommendation=recommendation.content,
            priority="Medium",
        )
    ]


def _generate_legacy_education_improvement() -> list[Improvement]:
    """Preserve the existing output if no education template is available."""

    return [
        Improvement(
            category="Education",
            title="Education Information Missing",
            issue=(
                "Your resume does not include any education information."
            ),
            recommendation=(
                "Include your degree, institution, and graduation year "
                "if they are relevant to the position."
            ),
            priority="Medium",
        )
    ]
