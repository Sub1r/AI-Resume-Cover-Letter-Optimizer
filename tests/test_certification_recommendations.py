"""Focused tests for typed certification recommendations."""

from ats.improvement.certification_improvements import generate_certification_improvements
from ats.models import Resume
from ats.recommendation_engine.adapters import adapt_missing_certification
from ats.recommendation_engine.findings import MissingCertificationFinding
from ats.recommendation_engine.generator import RecommendationGenerator


def test_certification_adapter_returns_a_typed_finding():
    finding = adapt_missing_certification(Resume())

    assert finding == MissingCertificationFinding()


def test_generator_returns_a_certification_recommendation():
    recommendations = RecommendationGenerator().generate([MissingCertificationFinding()])

    assert [recommendation.template_key for recommendation in recommendations] == [
        "certification.missing"
    ]
    assert "Do not list a certification unless it has been earned" in recommendations[0].content


def test_missing_certification_uses_the_recommendation_engine():
    improvements = generate_certification_improvements(Resume())

    assert len(improvements) == 1
    assert improvements[0].title == "Handle a certification requirement accurately"
    assert improvements[0].issue == "Your resume does not include any certifications."
    assert "verified experience and related training" in improvements[0].recommendation


def test_missing_generator_output_uses_legacy_fallback(monkeypatch):
    monkeypatch.setattr(RecommendationGenerator, "generate", lambda _self, _findings: [])

    improvements = generate_certification_improvements(Resume())

    assert improvements[0].title == "No Certifications Listed"
    assert improvements[0].recommendation == (
        "Add relevant certifications if they strengthen "
        "your qualifications for the role."
    )
