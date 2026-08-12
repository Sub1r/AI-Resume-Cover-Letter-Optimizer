from ats.rewrite.fake_provider import FakeAIProvider
from ats.rewrite.rewrite_models import RewriteRequest


def test_fake_provider_returns_success():
    provider = FakeAIProvider()

    request = RewriteRequest(
        original_text="Worked on authentication.",
        rewrite_goal="Professional",
        section="Experience",
    )

    result = provider.rewrite(request)

    assert result.success is True
    assert result.original_text == "Worked on authentication."
    assert result.rewritten_text == "Worked on authentication. (Fake Rewrite)"
    assert result.warnings == []
    assert result.notes == []
    assert result.error_message is None