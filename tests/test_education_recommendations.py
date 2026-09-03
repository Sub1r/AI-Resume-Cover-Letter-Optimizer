"""Focused tests for typed education recommendations."""

from ats.improvement.education_improvements import generate_education_improvements
from ats.models import Resume
from ats.recommendation_engine.adapters import adapt_missing_education
from ats.recommendation_engine.findings import MissingEducationFinding
from ats.recommendation_engine.generator import RecommendationGenerator


def test_education_adapter_returns_a_typed_finding():
    finding = adapt_missing_education(Resume())

    assert finding == MissingEducationFinding()


def test_generator_returns_an_education_recommendation():
    recommendations = RecommendationGenerator().generate([MissingEducationFinding()])

    assert [recommendation.template_key for recommendation in recommendations] == [
        "education.missing_degree"
    ]
    assert "Do not add a degree you have not earned" in recommendations[0].content


def test_missing_education_uses_the_recommendation_engine():
    improvements = generate_education_improvements(Resume())

    assert len(improvements) == 1
    assert improvements[0].title == "Handle a degree requirement accurately"
    assert improvements[0].issue == "Your resume does not include any education information."
    assert "formal training" in improvements[0].recommendation


def test_missing_generator_output_uses_legacy_fallback(monkeypatch):
    monkeypatch.setattr(RecommendationGenerator, "generate", lambda _self, _findings: [])

    improvements = generate_education_improvements(Resume())

    assert improvements[0].title == "Education Information Missing"
    assert improvements[0].recommendation == (
        "Include your degree, institution, and graduation year "
        "if they are relevant to the position."
    )
