from ats.models import FormattingMetrics

from .improvement_models import Improvement


def generate_formatting_improvements(
    metrics: FormattingMetrics,
) -> list[Improvement]:

    improvements = []

    if not metrics.has_contact_info:
        improvements.append(
            Improvement(
                category="Formatting",
                title="Missing Contact Information",
                issue="Your resume is missing contact information.",
                recommendation=(
                    "Include your email address, phone number, "
                    "and LinkedIn profile if applicable."
                ),
                priority="Low",
            )
        )

    if metrics.section_headers_found < 4:
        improvements.append(
            Improvement(
                category="Formatting",
                title="Incomplete Resume Sections",
                issue="Your resume is missing common section headers.",
                recommendation=(
                    "Include clear sections such as Skills, "
                    "Experience, Projects, and Education."
                ),
                priority="Low",
            )
        )

    return improvements