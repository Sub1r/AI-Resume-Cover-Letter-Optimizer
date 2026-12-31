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

from ats.rewrite.ai_provider import AIProvider
from ats.rewrite.rewrite_models import RewriteRequest, RewriteResult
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


# ---------------------------------------------------------------------------
# Malformed-response fallback (TESTS B)
# ---------------------------------------------------------------------------

class _FixedResponseProvider(AIProvider):
    """Test double: always returns a fixed rewritten_text string."""

    def __init__(self, text: str):
        self._text = text

    def rewrite(self, request: RewriteRequest) -> RewriteResult:
        return RewriteResult(
            success=True,
            original_text=request.original_text,
            rewritten_text=self._text,
            warnings=[],
            notes=[],
            error_message=None,
        )


def _single_improvement_report() -> ImprovementReport:
    return ImprovementReport(
        improvements=[
            Improvement(
                category="Skills",
                title="Missing Python",
                issue="Python missing",
                recommendation="Add Python.",
                priority="High",
            ),
        ]
    )


def test_batch_engine_falls_back_on_dict_response():
    """Provider returns a JSON object instead of array — original recommendations preserved."""
    provider = _FixedResponseProvider('{"id": 1, "rewritten": "New text."}')
    engine = BatchRewriteEngine(provider)

    result = engine.rewrite_report(_single_improvement_report())

    assert len(result.improvements) == 1
    assert result.improvements[0].recommendation == "Add Python."


def test_batch_engine_falls_back_on_plain_string_response():
    """Provider returns non-JSON text — original recommendations preserved."""
    provider = _FixedResponseProvider("just some plain text")
    engine = BatchRewriteEngine(provider)

    result = engine.rewrite_report(_single_improvement_report())

    assert len(result.improvements) == 1
    assert result.improvements[0].recommendation == "Add Python."


# ---------------------------------------------------------------------------
# raw_prompt contract test (TEST D)
# ---------------------------------------------------------------------------

class _CapturingProvider(AIProvider):
    """Records every RewriteRequest it receives."""

    def __init__(self):
        self.received: list[RewriteRequest] = []

    def rewrite(self, request: RewriteRequest) -> RewriteResult:
        self.received.append(request)
        # Return a valid batch response so the engine doesn't short-circuit.
        return RewriteResult(
            success=True,
            original_text=request.original_text,
            rewritten_text='[{"id": 1, "rewritten": "Captured."}]',
            warnings=[],
            notes=[],
            error_message=None,
        )


def test_batch_engine_sets_raw_prompt_on_request():
    """BatchRewriteEngine must set raw_prompt=True on the RewriteRequest it sends."""
    provider = _CapturingProvider()
    engine = BatchRewriteEngine(provider)

    engine.rewrite_report(_single_improvement_report())

    assert len(provider.received) == 1
    assert provider.received[0].raw_prompt is True


# ---------------------------------------------------------------------------
# Conditional-preservation fallback tests
# ---------------------------------------------------------------------------

def _conditional_report() -> ImprovementReport:
    """A report whose recommendation contains a load-bearing conditional phrase."""
    return ImprovementReport(
        improvements=[
            Improvement(
                category="Skills",
                title="Missing Technical Skills",
                issue="Ci/Cd, Django, Sql, and Unit Testing are missing.",
                recommendation=(
                    "Add these skills if you have practical experience using them."
                ),
                priority="High",
            ),
        ]
    )


def test_batch_engine_preserves_original_when_rewrite_drops_conditional():
    """When the original has a conditional phrase and the rewrite has none,
    the engine must fall back to the original recommendation."""
    provider = _FixedResponseProvider(
        '[{"id": 1, "rewritten": "Add Ci/Cd, Django, Sql, and Unit Testing to your resume."}]'
    )
    engine = BatchRewriteEngine(provider)

    result = engine.rewrite_report(_conditional_report())

    assert len(result.improvements) == 1
    assert result.improvements[0].recommendation == (
        "Add these skills if you have practical experience using them."
    )


def test_batch_engine_uses_rewrite_when_conditional_is_preserved():
    """When the original has a conditional phrase and the rewrite also contains
    a conditional phrase, the rewrite should be used."""
    provider = _FixedResponseProvider(
        '[{"id": 1, "rewritten": "Add Ci/Cd, Django, Sql, and Unit Testing only if applicable to your background."}]'
    )
    engine = BatchRewriteEngine(provider)

    result = engine.rewrite_report(_conditional_report())

    assert len(result.improvements) == 1
    assert result.improvements[0].recommendation == (
        "Add Ci/Cd, Django, Sql, and Unit Testing only if applicable to your background."
    )


def test_batch_engine_uses_rewrite_for_unconditional_original():
    """When the original recommendation has no conditional phrase, the rewrite
    should always be used regardless of its phrasing."""
    unconditional_report = ImprovementReport(
        improvements=[
            Improvement(
                category="Skills",
                title="Missing Python",
                issue="Python missing",
                recommendation="Add Python to your skills section.",
                priority="High",
            ),
        ]
    )
    provider = _FixedResponseProvider(
        '[{"id": 1, "rewritten": "Include Python in your technical skills section."}]'
    )
    engine = BatchRewriteEngine(provider)

    result = engine.rewrite_report(unconditional_report)

    assert len(result.improvements) == 1
    assert result.improvements[0].recommendation == (
        "Include Python in your technical skills section."
    )


# ---------------------------------------------------------------------------
# Consolidated single-batch mode tests
# ---------------------------------------------------------------------------

def _multi_category_report() -> ImprovementReport:
    return ImprovementReport(
        improvements=[
            Improvement(
                category="Skills",
                title="Missing Docker",
                issue="Docker is missing.",
                recommendation="Add Docker only if you have used it.",
                priority="High",
            ),
            Improvement(
                category="Projects",
                title="Add metrics",
                issue="Projects lack metrics.",
                recommendation="Quantify outcomes in project bullets.",
                priority="Medium",
            ),
            Improvement(
                category="Experience",
                title="Highlight impact",
                issue="Impact unclear.",
                recommendation="Describe measurable results from your role.",
                priority="Low",
            ),
        ]
    )


def test_consolidated_mode_makes_single_call_and_preserves_metadata():
    import json

    class _SingleCallProvider(AIProvider):
        def __init__(self):
            self.received: list[RewriteRequest] = []

        def rewrite(self, request: RewriteRequest) -> RewriteResult:
            self.received.append(request)
            response = json.dumps([
                {
                    "id": 1,
                    # Intentionally drop conditional to verify per-item fallback.
                    "rewritten": "Add Docker to your skills section.",
                },
                {
                    "id": 2,
                    "rewritten": "Include concrete metrics in each project bullet.",
                },
                # Omit id 3 to verify missing-item fallback.
            ])
            return RewriteResult(
                success=True,
                original_text=request.original_text,
                rewritten_text=response,
                warnings=[],
                notes=[],
                error_message=None,
            )

    provider = _SingleCallProvider()
    engine = BatchRewriteEngine(provider, consolidate_categories=True)
    report = _multi_category_report()

    result = engine.rewrite_report(report)

    assert len(provider.received) == 1
    sent_prompt = provider.received[0].original_text
    assert '"category": "Skills"' in sent_prompt
    assert '"category": "Projects"' in sent_prompt
    assert '"category": "Experience"' in sent_prompt

    assert [item.category for item in result.improvements] == [
        "Skills", "Projects", "Experience"
    ]
    assert [item.title for item in result.improvements] == [
        "Missing Docker", "Add metrics", "Highlight impact"
    ]
    assert [item.priority for item in result.improvements] == [
        "High", "Medium", "Low"
    ]
    assert [item.issue for item in result.improvements] == [
        item.issue for item in report.improvements
    ]
    # Item 1 dropped conditional -> original kept.
    assert result.improvements[0].recommendation == (
        "Add Docker only if you have used it."
    )
    # Item 2 valid rewrite applied.
    assert result.improvements[1].recommendation == (
        "Include concrete metrics in each project bullet."
    )
    # Item 3 omitted -> original kept.
    assert result.improvements[2].recommendation == (
        "Describe measurable results from your role."
    )


def test_consolidated_mode_makes_zero_calls_on_empty_report():
    provider = _CapturingProvider()
    engine = BatchRewriteEngine(provider, consolidate_categories=True)

    result = engine.rewrite_report(ImprovementReport(improvements=[]))

    assert result.improvements == []
    assert provider.received == []