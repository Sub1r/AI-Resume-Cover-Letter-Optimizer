from ats.models import ATSResult, SkillMatch

from .improvement_models import ImprovementReport
from .skill_improvements import generate_skill_improvements


def generate_improvement_report(
    result: ATSResult,
    skill_match: SkillMatch,
) -> ImprovementReport:

    improvements = []

    improvements.extend(
        generate_skill_improvements(skill_match)
    )

    return ImprovementReport(
        improvements=improvements
    )