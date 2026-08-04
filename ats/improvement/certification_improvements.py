from ats.models import Resume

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