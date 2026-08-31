"""Focused tests for typed experience recommendations."""

from ats.improvement.experience_improvements import generate_experience_improvements
from ats.models import ATSResult
from ats.recommendation_engine.adapters import adapt_experience_gap
from ats.recommendation_engine.findings import ExperienceGapFinding
from ats.recommendation_engine.generator import RecommendationGenerator


def _experience_result(candidate_years: int, required_years: int) -> ATSResult:
    return ATSResult(
        experience_years=candidate_years,
        required_experience_years=required_years,
    )


def test_experience_adapter_returns_a_typed_finding():
    finding = adapt_experience_gap(_experience_result(2, 5))

    assert finding == ExperienceGapFinding(candidate_years=2, required_years=5)


def test_generator_returns_an_experience_recommendation():
    recommendations = RecommendationGenerator().generate(
        [ExperienceGapFinding(candidate_years=2, required_years=5)]
    )

    assert [recommendation.template_key for recommendation in recommendations] == ["experience.gap"]
    assert "do not add roles, dates, or years" in recommendations[0].content


def test_experience_gap_uses_the_recommendation_engine():
    improvements = generate_experience_improvements(_experience_result(2, 5))

    assert len(improvements) == 1
    assert improvements[0].title == "Experience Requirement"
    assert improvements[0].issue == (
        "The job requires 5 years of experience, but your resume shows 2."
    )
    assert "freelance, internship, contract" in improvements[0].recommendation


def test_equal_experience_returns_no_improvement():
    assert generate_experience_improvements(_experience_result(5, 5)) == []


def test_greater_than_required_experience_returns_no_improvement():
    assert generate_experience_improvements(_experience_result(6, 5)) == []


def test_missing_generator_output_uses_legacy_fallback(monkeypatch):
    monkeypatch.setattr(RecommendationGenerator, "generate", lambda _self, _findings: [])

    improvements = generate_experience_improvements(_experience_result(2, 5))

    assert improvements[0].recommendation == (
        "Highlight any additional relevant professional, freelance, internship, "
        "or academic experience that demonstrates your qualifications."
    )
