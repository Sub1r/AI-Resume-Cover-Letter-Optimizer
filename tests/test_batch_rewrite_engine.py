from ats.improvement.improvement_models import (
    Improvement,
    ImprovementReport,
)

from ats.rewrite.batch_rewrite_engine import (
    BatchRewriteEngine,
)

from ats.rewrite.fake_batch_provider import (
    FakeBatchProvider,
)

from ats.rewrite.rewrite_styles import RewriteStyle

def test_batch_rewrite_engine_success():

    report = ImprovementReport(
        improvements=[
            Improvement(
                category="Skills",
                title="Missing Python",
                issue="Python missing",
                recommendation="Add Python.",
                priority="High",
            ),
            Improvement(
                category="Skills",
                title="Missing Docker",
                issue="Docker missing",
                recommendation="Add Docker.",
                priority="Medium",
            ),
        ]
    )

    engine = BatchRewriteEngine(
        FakeBatchProvider(),
    )

    rewritten = engine.rewrite_report(report)

    assert rewritten is not report

    assert len(rewritten.improvements) == 2

    # Original report unchanged
    assert report.improvements[0].recommendation == "Add Python."
    assert report.improvements[1].recommendation == "Add Docker."

    # Rewritten report updated
    assert (
        rewritten.improvements[0].recommendation
        == "Improved recommendation 1."
    )

    assert (
        rewritten.improvements[1].recommendation
        == "Improved recommendation 2."
    )

def test_batch_rewrite_engine_uses_selected_style():

    engine = BatchRewriteEngine(
        FakeBatchProvider(),
        rewrite_style=RewriteStyle.FRIENDLY,
    )

    assert engine.rewrite_style == RewriteStyle.FRIENDLY