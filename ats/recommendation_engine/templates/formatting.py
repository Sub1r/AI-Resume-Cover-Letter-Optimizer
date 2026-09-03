"""Templates for resume-formatting findings."""

from ..models import RecommendationTemplate


MISSING_CONTACT_INFORMATION_TEMPLATE = RecommendationTemplate(
    key="formatting.missing_contact_information",
    category="formatting",
    title="Add complete contact information",
    message=(
        "Include your email address, phone number, and LinkedIn profile if applicable."
    ),
)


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
