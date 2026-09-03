"""Focused tests for typed formatting recommendations."""

from dataclasses import FrozenInstanceError

import pytest

from ats.improvement.formatting_improvements import generate_formatting_improvements
from ats.models import FormattingMetrics
from ats.recommendation_engine.adapters import adapt_formatting_issue
from ats.recommendation_engine.findings import FormattingFinding
from ats.recommendation_engine.generator import RecommendationGenerator


def _metrics(
    *,
    has_contact_info: bool = True,
    section_headers_found: int = 6,
) -> FormattingMetrics:
    return FormattingMetrics(
        has_contact_info=has_contact_info,
        section_headers_found=section_headers_found,
        total_lines=40,
        empty_lines=6,
    )


@pytest.mark.parametrize(
    "issue_type",
    ["missing_contact_information", "incomplete_section_headings"],
)
def test_formatting_finding_stores_the_issue_type(issue_type: str):
    assert FormattingFinding(issue_type=issue_type).issue_type == issue_type


def test_formatting_finding_is_immutable():
    finding = FormattingFinding(issue_type="missing_contact_information")

    with pytest.raises(FrozenInstanceError):
        finding.issue_type = "incomplete_section_headings"


def test_formatting_adapter_preserves_the_issue_type():
    finding = adapt_formatting_issue("incomplete_section_headings")

    assert finding == FormattingFinding(issue_type="incomplete_section_headings")


@pytest.mark.parametrize(
    ("issue_type", "template_key"),
    [
        ("missing_contact_information", "formatting.missing_contact_information"),
        ("incomplete_section_headings", "formatting.standard_sections"),
    ],
)
def test_generator_selects_the_template_for_each_formatting_issue(
    issue_type: str,
    template_key: str,
):
    recommendations = RecommendationGenerator().generate(
        [FormattingFinding(issue_type=issue_type)]
    )

    assert [recommendation.template_key for recommendation in recommendations] == [template_key]


def test_missing_contact_information_uses_the_recommendation_engine():
    improvements = generate_formatting_improvements(_metrics(has_contact_info=False))

    assert len(improvements) == 1
    assert improvements[0].title == "Missing Contact Information"
    assert improvements[0].recommendation == (
        "Include your email address, phone number, and LinkedIn profile if applicable."
    )


def test_incomplete_section_headings_use_the_recommendation_engine():
    improvements = generate_formatting_improvements(_metrics(section_headers_found=2))

    assert len(improvements) == 1
    assert improvements[0].title == "Incomplete Resume Sections"


def test_multiple_formatting_issues_preserve_legacy_order():
    improvements = generate_formatting_improvements(
        _metrics(has_contact_info=False, section_headers_found=2)
    )

    assert [improvement.title for improvement in improvements] == [
        "Missing Contact Information",
        "Incomplete Resume Sections",
    ]


def test_clean_formatting_returns_no_improvements():
    assert generate_formatting_improvements(_metrics()) == []


def test_empty_generator_output_uses_legacy_fallback(monkeypatch):
    monkeypatch.setattr(RecommendationGenerator, "generate", lambda _self, _findings: [])

    improvements = generate_formatting_improvements(
        _metrics(has_contact_info=False, section_headers_found=2)
    )

    assert [improvement.title for improvement in improvements] == [
        "Missing Contact Information",
        "Incomplete Resume Sections",
    ]
    assert [improvement.recommendation for improvement in improvements] == [
        "Include your email address, phone number, and LinkedIn profile if applicable.",
        "Include clear sections such as Skills, Experience, Projects, and Education.",
    ]
