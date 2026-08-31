"""Templates for education-related findings."""

from ..models import RecommendationTemplate


MISSING_DEGREE_TEMPLATE = RecommendationTemplate(
    key="education.missing_degree",
    category="education",
    title="Handle a degree requirement accurately",
    message=(
        "Do not add a degree you have not earned. If you have relevant coursework, "
        "formal training, or an equivalent credential, list it accurately in the "
        "Education section and emphasize the directly related experience already on "
        "your resume."
    ),
)
