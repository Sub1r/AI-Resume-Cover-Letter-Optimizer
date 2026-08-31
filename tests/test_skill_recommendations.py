"""Focused tests for skill recommendations routed through the new engine."""

from ats.improvement.skill_improvements import generate_skill_improvements
from ats.models import SkillMatch


def _skill_match(*skills: str) -> SkillMatch:
    return SkillMatch(missing=set(skills))


def test_sql_skill_uses_sql_template():
    improvements = generate_skill_improvements(_skill_match("sql"))

    assert len(improvements) == 1
    assert improvements[0].title == "Clarify SQL experience"
    assert "ATS keyword match" in improvements[0].recommendation


def test_docker_skill_uses_docker_template():
    improvements = generate_skill_improvements(_skill_match("docker"))

    assert len(improvements) == 1
    assert improvements[0].title == "Clarify Docker experience"
    assert "containerizing an application" in improvements[0].recommendation


def test_cicd_alias_uses_cicd_template():
    improvements = generate_skill_improvements(_skill_match("cicd"))

    assert len(improvements) == 1
    assert improvements[0].title == "Clarify CI/CD experience"
    assert "automated build, test, or deployment workflows" in improvements[0].recommendation


def test_unknown_skill_uses_legacy_fallback():
    improvements = generate_skill_improvements(_skill_match("kubernetes"))

    assert len(improvements) == 1
    assert improvements[0].title == "Missing Technical Skills"
    assert improvements[0].recommendation == (
        "Add these skills if you have practical experience using them."
    )


def test_multiple_templated_skills_use_multiple_templates():
    improvements = generate_skill_improvements(_skill_match("sql", "docker"))

    assert [improvement.title for improvement in improvements] == [
        "Clarify Docker experience",
        "Clarify SQL experience",
    ]
