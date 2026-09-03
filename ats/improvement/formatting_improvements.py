from ats.models import FormattingMetrics
from ats.recommendation_engine.adapters import adapt_formatting_issue
from ats.recommendation_engine.generator import RecommendationGenerator

from .improvement_models import Improvement


def generate_formatting_improvements(
    metrics: FormattingMetrics,
) -> list[Improvement]:

    improvements = []

    if not metrics.has_contact_info:
        improvements.append(
            _generate_formatting_improvement(
                "missing_contact_information",
                _legacy_missing_contact_information(),
            )
        )

    if metrics.section_headers_found < 4:
        improvements.append(
            _generate_formatting_improvement(
                "incomplete_section_headings",
                _legacy_incomplete_section_headings(),
            )
        )

    return improvements


def _generate_formatting_improvement(
    issue_type: str,
    legacy_improvement: Improvement,
) -> Improvement:
    """Use recommendation-engine wording while preserving legacy fallback."""

    finding = adapt_formatting_issue(issue_type)
    recommendations = RecommendationGenerator().generate([finding])

    if not recommendations:
        return legacy_improvement

    recommendation = recommendations[0]
    return Improvement(
        category="Formatting",
        title=legacy_improvement.title,
        issue=legacy_improvement.issue,
        recommendation=recommendation.content,
        priority="Low",
    )


def _legacy_missing_contact_information() -> Improvement:
    return Improvement(
        category="Formatting",
        title="Missing Contact Information",
        issue="Your resume is missing contact information.",
        recommendation=(
            "Include your email address, phone number, "
            "and LinkedIn profile if applicable."
        ),
        priority="Low",
    )


def _legacy_incomplete_section_headings() -> Improvement:
    return Improvement(
        category="Formatting",
        title="Incomplete Resume Sections",
        issue="Your resume is missing common section headers.",
        recommendation=(
            "Include clear sections such as Skills, "
            "Experience, Projects, and Education."
        ),
        priority="Low",
    )
