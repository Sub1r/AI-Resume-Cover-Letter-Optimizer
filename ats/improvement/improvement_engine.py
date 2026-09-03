from .improvement_context import ImprovementContext
from .improvement_models import ImprovementReport

from .skill_improvements import generate_skill_improvements
from .project_improvements import generate_project_improvements
from .experience_improvements import generate_experience_improvements
from .education_improvements import generate_education_improvements
from .certification_improvements import generate_certification_improvements
from .formatting_improvements import generate_formatting_improvements
from .soft_skill_improvements import generate_soft_skill_improvements


def generate_improvement_report(
    context: ImprovementContext,
) -> ImprovementReport:
    """
    Generate a consolidated resume improvement report from
    all available improvement modules.
    """

    improvements = []

    improvements.extend(
        generate_skill_improvements(
            context.skill_match,
        )
    )

    improvements.extend(
        generate_project_improvements(
            context.resume,
        )
    )

    improvements.extend(
        generate_experience_improvements(
            context.ats_result,
        )
    )

    improvements.extend(
        generate_education_improvements(
            context.resume,
        )
    )

    improvements.extend(
        generate_certification_improvements(
            context.resume,
        )
    )

    improvements.extend(
        generate_soft_skill_improvements(
            context.ats_result,
        )
    )

    if context.formatting_metrics is not None:
        improvements.extend(
            generate_formatting_improvements(
                context.formatting_metrics,
            )
        )

    return ImprovementReport(
        improvements=improvements,
    )
