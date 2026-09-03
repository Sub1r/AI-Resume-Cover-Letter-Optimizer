from ats.models import Resume
from ats.recommendation_engine.adapters import adapt_missing_certification
from ats.recommendation_engine.generator import RecommendationGenerator

from .improvement_models import Improvement


def generate_certification_improvements(
    resume: Resume,
) -> list[Improvement]:
    """
    Generate certification-related resume improvement suggestions.
    """

    valid_certifications = [
        certification
        for certification in resume.certifications
        if certification.name.strip()
    ]

    if valid_certifications:
        return []

    finding = adapt_missing_certification(resume)
    recommendations = RecommendationGenerator().generate([finding])

    if not recommendations:
        return _generate_legacy_certification_improvement()

    recommendation = recommendations[0]

    return [
        Improvement(
            category="Certifications",
            title=recommendation.title,
            issue="Your resume does not include any certifications.",
            recommendation=recommendation.content,
            priority="Low",
        )
    ]


def _generate_legacy_certification_improvement() -> list[Improvement]:
    """Preserve the existing output if no certification template is available."""

    return [
        Improvement(
            category="Certifications",
            title="No Certifications Listed",
            issue=(
                "Your resume does not include any certifications."
            ),
            recommendation=(
                "Add relevant certifications if they strengthen "
                "your qualifications for the role."
            ),
            priority="Low",
        )
    ]
