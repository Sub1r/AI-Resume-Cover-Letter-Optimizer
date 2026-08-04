from ats.improvement.skill_improvements import (
    generate_skill_improvements,
)
from ats.models import SkillMatch


def test_no_missing_skills_returns_empty_list():
    skill_match = SkillMatch(
        matched=["python", "sql"],
        missing=[],
    )

    improvements = generate_skill_improvements(skill_match)

    assert improvements == []


def test_missing_skills_generates_high_priority_improvement():
    skill_match = SkillMatch(
        matched=["python"],
        missing=["docker"],
    )

    improvements = generate_skill_improvements(skill_match)

    assert len(improvements) == 1

    improvement = improvements[0]

    assert improvement.category == "Skills"
    assert improvement.priority == "High"
    assert "Docker" in improvement.issue


def test_multiple_missing_skills_generate_single_improvement():
    skill_match = SkillMatch(
        matched=["python"],
        missing=["docker", "kubernetes", "aws"],
    )

    improvements = generate_skill_improvements(skill_match)

    assert len(improvements) == 1

    improvement = improvements[0]

    assert "Docker" in improvement.issue
    assert "Kubernetes" in improvement.issue
    assert "Aws" in improvement.issue