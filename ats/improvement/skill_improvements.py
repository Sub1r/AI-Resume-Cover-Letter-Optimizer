from ats.models import SkillMatch

from .improvement_models import Improvement


def generate_skill_improvements(
    skill_match: SkillMatch,
) -> list[Improvement]:

    if not skill_match.missing:
        return []

    missing = sorted(skill_match.missing)

    skills = ", ".join(skill.title() for skill in missing)

    return [
        Improvement(
            category="Skills",
            title="Missing Technical Skills",
            issue=f"Your resume is missing the following skills: {skills}.",
            recommendation=(
                "Add these skills if you have practical experience "
                "using them."
            ),
            priority="High",
        )
    ]