from ats.models import ATSResult, SkillMatch

from .experience_improvements import (
    generate_experience_improvements,
)
from .improvement_models import ImprovementReport
from .skill_improvements import (
    generate_skill_improvements,
)


def generate_improvement_report(
    result: ATSResult,
    skill_match: SkillMatch,
) -> ImprovementReport:

    improvements = []

    improvements.extend(
        generate_skill_improvements(skill_match)
    )

    improvements.extend(
        generate_experience_improvements(result)
    )

    return ImprovementReport(
        improvements=improvements
    )