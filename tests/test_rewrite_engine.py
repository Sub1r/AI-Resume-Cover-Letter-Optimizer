from ats.improvement.improvement_models import (
    Improvement,
    ImprovementReport,
)

from ats.rewrite.fake_provider import FakeAIProvider
from ats.rewrite.rewrite_engine import RewriteEngine
from ats.rewrite.ai_provider import AIProvider
from ats.rewrite.rewrite_models import RewriteResult


class FailingProvider(AIProvider):
    def rewrite(self, request):
        return RewriteResult(
            success=False,
            original_text=request.original_text,
            rewritten_text=None,
            warnings=[],
            notes=[],
            error_message="Failure",
        )


def test_rewrite_engine_rewrites_recommendations():
    report = ImprovementReport(
        improvements=[
            Improvement(
                category="Skills",
                title="Missing Skill",
                issue="Python is missing.",
                recommendation="Add Python to your skills section.",
                priority="High",
            )
        ]
    )
    engine = RewriteEngine(FakeAIProvider())
    result = engine.rewrite_report(report)
    assert len(result.improvements) == 1

    improvement = result.improvements[0]

    assert (
        improvement.recommendation
        == "Add Python to your skills section. (Fake Rewrite)"
    )

    assert improvement.category == "Skills"
    assert improvement.title == "Missing Skill"
    assert improvement.issue == "Python is missing."
    assert improvement.priority == "High"


def test_rewrite_engine_preserves_original_on_failure():
    report = ImprovementReport(
        improvements=[
            Improvement(
                category="Skills",
                title="Missing Skill",
                issue="Python is missing.",
                recommendation="Add Python to your skills section.",
                priority="High",
            )
        ]
    )
    engine = RewriteEngine(FailingProvider())
    result = engine.rewrite_report(report)
    assert len(result.improvements) == 1

    improvement = result.improvements[0]

    assert (
        improvement.recommendation
        == "Add Python to your skills section."
    )

    assert improvement.category == "Skills"
    assert improvement.title == "Missing Skill"
    assert improvement.issue == "Python is missing."
    assert improvement.priority == "High"