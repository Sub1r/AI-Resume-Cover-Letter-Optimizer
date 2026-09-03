"""Focused tests for typed soft-skill recommendations."""

from dataclasses import FrozenInstanceError

import pytest

from ats.improvement.soft_skill_improvements import generate_soft_skill_improvements
from ats.models import ATSResult, SkillMatch
from ats.recommendation_engine.adapters import adapt_soft_skill_match
from ats.recommendation_engine.findings import SoftSkillFinding
from ats.recommendation_engine.generator import RecommendationGenerator


def _soft_skill_result(*missing_skills: str) -> ATSResult:
    return ATSResult(soft_skill_match=SkillMatch(missing=set(missing_skills)))


def test_soft_skill_adapter_preserves_sorted_missing_skills():
    finding = adapt_soft_skill_match(SkillMatch(missing={"teamwork", "leadership"}))

    assert finding == SoftSkillFinding(missing_skills=("leadership", "teamwork"))


def test_soft_skill_finding_is_immutable():
    finding = SoftSkillFinding(missing_skills=("leadership",))

    with pytest.raises(FrozenInstanceError):
        finding.missing_skills = ()


def test_generator_returns_a_generic_soft_skill_recommendation():
    recommendations = RecommendationGenerator().generate(
        [SoftSkillFinding(missing_skills=("leadership",))]
    )

    assert [recommendation.template_key for recommendation in recommendations] == [
        "soft_skill.evidence"
    ]
    assert "unsupported traits" in recommendations[0].content
    assert "collaboration as an unsupported trait" not in recommendations[0].content


def test_missing_soft_skills_use_the_recommendation_engine():
    improvements = generate_soft_skill_improvements(
        _soft_skill_result("communication", "leadership")
    )

    assert len(improvements) == 1
    assert improvements[0].category == "Soft Skills"
    assert improvements[0].issue == (
        "Your resume does not provide evidence for: Communication, Leadership."
    )
    assert improvements[0].title == "Demonstrate soft skills with evidence"


def test_no_missing_soft_skills_returns_no_improvement():
    assert generate_soft_skill_improvements(_soft_skill_result()) == []


def test_missing_generator_output_returns_no_improvement(monkeypatch):
    monkeypatch.setattr(RecommendationGenerator, "generate", lambda _self, _findings: [])

    assert generate_soft_skill_improvements(_soft_skill_result("leadership")) == []
