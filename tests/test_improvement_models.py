import pytest

from ats.improvement.improvement_models import (
    Improvement,
    ImprovementReport,
)


def test_improvement_creation():
    improvement = Improvement(
        category="Skills",
        title="Missing Python",
        issue="Python is required by the job description.",
        recommendation="Add Python experience if applicable.",
        priority="High",
    )

    assert improvement.category == "Skills"
    assert improvement.title == "Missing Python"
    assert improvement.issue == "Python is required by the job description."
    assert improvement.recommendation == "Add Python experience if applicable."
    assert improvement.priority == "High"


def test_empty_report():
    report = ImprovementReport()

    assert report.improvements == []
    assert report.high_priority == []
    assert report.medium_priority == []
    assert report.low_priority == []


def test_high_priority_filter():
    report = ImprovementReport(
        improvements=[
            Improvement(
                "Skills",
                "Missing Python",
                "Python is missing.",
                "Add Python.",
                "High",
            ),
            Improvement(
                "Projects",
                "Weak Projects",
                "Projects lack impact.",
                "Add measurable achievements.",
                "Medium",
            ),
        ]
    )

    assert len(report.high_priority) == 1
    assert report.high_priority[0].title == "Missing Python"


def test_medium_priority_filter():
    report = ImprovementReport(
        improvements=[
            Improvement(
                "Skills",
                "Missing Python",
                "Python is missing.",
                "Add Python.",
                "High",
            ),
            Improvement(
                "Projects",
                "Weak Projects",
                "Projects lack impact.",
                "Add measurable achievements.",
                "Medium",
            ),
        ]
    )

    assert len(report.medium_priority) == 1
    assert report.medium_priority[0].title == "Weak Projects"


def test_low_priority_filter():
    report = ImprovementReport(
        improvements=[
            Improvement(
                "Formatting",
                "Minor Formatting",
                "Resume spacing is inconsistent.",
                "Adjust spacing.",
                "Low",
            ),
            Improvement(
                "Skills",
                "Missing Python",
                "Python is missing.",
                "Add Python.",
                "High",
            ),
        ]
    )

    assert len(report.low_priority) == 1
    assert report.low_priority[0].title == "Minor Formatting"