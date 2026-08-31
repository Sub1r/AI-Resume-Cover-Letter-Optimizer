"""Templates for experience-coverage findings."""

from ..models import RecommendationTemplate


EXPERIENCE_GAP_TEMPLATE = RecommendationTemplate(
    key="experience.gap",
    category="experience",
    title="Address an experience gap",
    message=(
        "Where your existing experience is relevant, make the connection explicit "
        "with a focused bullet that names the responsibility, tools, and measurable "
        "outcome. Do not claim time in a role or responsibility you did not hold; use "
        "adjacent, verifiable experience to improve ATS coverage."
    ),
)
