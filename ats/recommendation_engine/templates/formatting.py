"""Templates for resume-formatting findings."""

from ..models import RecommendationTemplate


STANDARD_SECTION_TEMPLATE = RecommendationTemplate(
    key="formatting.standard_sections",
    category="formatting",
    title="Use ATS-readable section headings",
    message=(
        "Use conventional headings such as 'Experience', 'Skills', 'Education', and "
        "'Certifications' so parsers can identify the information reliably. Preserve "
        "the existing facts and avoid tables, text boxes, or decorative layouts that "
        "can obscure content during parsing."
    ),
)
