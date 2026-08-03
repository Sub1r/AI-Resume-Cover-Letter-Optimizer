from ats.formatting_scoring import score_formatting
from ats.models import FormattingMetrics


def test_score_formatting_full_score():
    metrics = FormattingMetrics(
        has_contact_info=True,
        section_headers_found=4,
        total_lines=20,
        empty_lines=2,
    )

    assert score_formatting(metrics) == 5


def test_score_formatting_partial_score():
    metrics = FormattingMetrics(
        has_contact_info=True,
        section_headers_found=2,
        total_lines=10,
        empty_lines=2,
    )

    assert score_formatting(metrics) == 3


def test_score_formatting_zero_score():
    metrics = FormattingMetrics(
        has_contact_info=False,
        section_headers_found=0,
        total_lines=5,
        empty_lines=3,
    )

    assert score_formatting(metrics) == 0


def test_score_formatting_whitespace_penalty():
    metrics = FormattingMetrics(
        has_contact_info=True,
        section_headers_found=4,
        total_lines=20,
        empty_lines=10,
    )

    assert score_formatting(metrics) == 3