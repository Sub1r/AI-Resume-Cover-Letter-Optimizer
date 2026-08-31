"""Templates for certification-related findings."""

from ..models import RecommendationTemplate


MISSING_CERTIFICATION_TEMPLATE = RecommendationTemplate(
    key="certification.missing",
    category="certifications",
    title="Handle a certification requirement accurately",
    message=(
        "Do not list a certification unless it has been earned. If it is in progress, "
        "state that status and the expected completion date only when both are true; "
        "otherwise, strengthen the resume with verified experience and related training."
    ),
)
