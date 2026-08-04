from ats.improvement.formatting_improvements import (
    generate_formatting_improvements,
)
from ats.models import FormattingMetrics


def test_good_formatting_returns_empty_list():
    metrics = FormattingMetrics(
        has_contact_info=True,
        section_headers_found=6,
        total_lines=40,
        empty_lines=6,
    )

    improvements = generate_formatting_improvements(metrics)

    assert improvements == []

def test_missing_contact_info_generates_improvement():
    metrics = FormattingMetrics(
        has_contact_info=False,
        section_headers_found=6,
        total_lines=40,
        empty_lines=6,
    )

    improvements = generate_formatting_improvements(metrics)

    assert len(improvements) == 1

    improvement = improvements[0]

    assert improvement.category == "Formatting"
    assert improvement.title == "Missing Contact Information"

def test_missing_sections_generates_improvement():
    metrics = FormattingMetrics(
        has_contact_info=True,
        section_headers_found=2,
        total_lines=40,
        empty_lines=6,
    )

    improvements = generate_formatting_improvements(metrics)

    assert len(improvements) == 1

    improvement = improvements[0]

    assert improvement.category == "Formatting"
    assert improvement.title == "Incomplete Resume Sections"

def test_multiple_formatting_issues_generate_multiple_improvements():
    metrics = FormattingMetrics(
        has_contact_info=False,
        section_headers_found=2,
        total_lines=40,
        empty_lines=6,
    )

    improvements = generate_formatting_improvements(metrics)

    assert len(improvements) == 2

    titles = {improvement.title for improvement in improvements}

    assert "Missing Contact Information" in titles
    assert "Incomplete Resume Sections" in titles