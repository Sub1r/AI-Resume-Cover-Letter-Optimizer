"""Templates for experience-coverage findings."""

from ..models import RecommendationTemplate


EXPERIENCE_GAP_TEMPLATE = RecommendationTemplate(
    key="experience.gap",
    category="experience",
    title="Experience Requirement",
    message=(
        "Highlight relevant experience you can accurately substantiate, including "
        "professional, freelance, internship, contract, research, academic-project, "
        "or open-source work where applicable. Focus on the responsibilities, tools, "
        "and outcomes that demonstrate your qualifications; do not add roles, dates, "
        "or years of experience that are not supported by your background."
    ),
)
