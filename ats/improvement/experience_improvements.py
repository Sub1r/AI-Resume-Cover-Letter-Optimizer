from ats.models import ATSResult

from .improvement_models import Improvement


def generate_experience_improvements(
    result: ATSResult,
) -> list[Improvement]:

    if result.required_experience_years is None:
        return []

    if result.required_experience_years == 0:
        return []

    if result.experience_years >= result.required_experience_years:
        return []

    return [
        Improvement(
            category="Experience",
            title="Experience Requirement",
            issue=(
                f"The job requires "
                f"{result.required_experience_years} years "
                f"of experience, but your resume shows "
                f"{result.experience_years}."
            ),
            recommendation=(
                "Highlight any additional relevant professional, "
                "freelance, internship, or academic experience "
                "that demonstrates your qualifications."
            ),
            priority="High",
        )
    ]