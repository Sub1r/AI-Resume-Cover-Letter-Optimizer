from ats.improvement.improvement_models import (
    Improvement,
    ImprovementReport,
)


def group_improvements_by_category(
    report: ImprovementReport,
) -> dict[str, list[Improvement]]:

    grouped = {}

    for improvement in report.improvements:

        if improvement.category not in grouped:
            grouped[improvement.category] = []

        grouped[improvement.category].append(
            improvement
        )

    return grouped