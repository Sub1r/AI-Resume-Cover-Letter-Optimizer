from ats.models import Resume

from .improvement_models import Improvement


def generate_education_improvements(
    resume: Resume,
) -> list[Improvement]:
    """
    Generate education-related resume improvement suggestions.
    """

    valid_education = [
        education
        for education in resume.education
        if education.degree.strip()
        or education.institution.strip()
    ]

    if valid_education:
        return []

    return [
        Improvement(
            category="Education",
            title="Education Information Missing",
            issue=(
                "Your resume does not include any education information."
            ),
            recommendation=(
                "Include your degree, institution, and graduation year "
                "if they are relevant to the position."
            ),
            priority="Medium",
        )
    ]