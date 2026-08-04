from ats.models import ATSResult, Resume, SkillMatch

from .education_improvements import generate_education_improvements
from .experience_improvements import generate_experience_improvements
from .improvement_models import (
    Improvement,
    ImprovementReport,
)
from .project_improvements import generate_project_improvements
from .skill_improvements import generate_skill_improvements
from .certification_improvements import (
    generate_certification_improvements,
)

def generate_improvement_report(
    result: ATSResult,
    resume: Resume,
    skill_match: SkillMatch,
) -> ImprovementReport:
    improvements: list[Improvement] = []

    improvements.extend(
        generate_skill_improvements(skill_match)
    )

    improvements.extend(
        generate_project_improvements(resume)
    )

    improvements.extend(
        generate_education_improvements(resume)
    )

    improvements.extend(
        generate_experience_improvements(result)
    )

    improvements.extend(
        generate_certification_improvements(resume)
    )

    return ImprovementReport(
        improvements=improvements,
    )