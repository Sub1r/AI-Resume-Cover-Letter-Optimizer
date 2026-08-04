from ats.improvement.improvement_engine import (
    generate_improvement_report,
)
from ats.models import ATSResult, SkillMatch


def test_empty_skill_match_returns_empty_report():
    result = ATSResult()

    skill_match = SkillMatch(
        matched={"python"},
        missing=set(),
    )

    report = generate_improvement_report(
        result,
        skill_match,
    )

    assert report.improvements == []


def test_missing_skills_are_added_to_report():
    result = ATSResult()

    skill_match = SkillMatch(
        matched={"python"},
        missing={"docker"},
    )

    report = generate_improvement_report(
        result,
        skill_match,
    )

    assert len(report.improvements) == 1
    assert report.improvements[0].category == "Skills"