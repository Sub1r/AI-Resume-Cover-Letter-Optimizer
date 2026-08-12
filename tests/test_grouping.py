from ats.improvement.improvement_models import (
    Improvement,
    ImprovementReport,
)

from ats.rewrite.grouping import (
    group_improvements_by_category,
)


def test_group_improvements_by_category():

    report = ImprovementReport(
        improvements=[
            Improvement(
                category="Skills",
                title="Missing Python",
                issue="Python is missing.",
                recommendation="Add Python to your skills section.",
                priority="High",
            ),
            Improvement(
                category="Skills",
                title="Missing Docker",
                issue="Docker is missing.",
                recommendation="Add Docker to your skills section.",
                priority="Medium",
            ),
            Improvement(
                category="Projects",
                title="Weak Project",
                issue="Needs metrics.",
                recommendation="Add measurable results.",
                priority="High",
            ),
        ]
    )

    grouped = group_improvements_by_category(report)

    assert len(grouped) == 2

    assert "Skills" in grouped
    assert "Projects" in grouped

    assert len(grouped["Skills"]) == 2
    assert len(grouped["Projects"]) == 1

    assert grouped["Skills"][0].title == "Missing Python"
    assert grouped["Skills"][1].title == "Missing Docker"
    assert grouped["Projects"][0].title == "Weak Project"