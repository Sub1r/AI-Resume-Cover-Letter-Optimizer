from unittest.mock import patch

from ats.rewrite.ollama_provider import OllamaProvider
from ats.rewrite.rewrite_models import RewriteRequest

@patch("ats.rewrite.ollama_provider.get_ai_response")
def test_ollama_provider_success(mock_get_ai_response):
    mock_get_ai_response.return_value = "Worked on authentication. (Ollama Rewrite)"
    provider = OllamaProvider()

    request = RewriteRequest(
        original_text="Worked on authentication.",
        rewrite_goal="Professional",
        section="Experience",
    )

    result = provider.rewrite(request)

    assert result.success is True
    assert result.original_text == "Worked on authentication."
    assert result.rewritten_text == "Worked on authentication. (Ollama Rewrite)"
    assert result.warnings == []
    assert result.notes == []
    assert result.error_message is None

@patch("ats.rewrite.ollama_provider.get_ai_response")
def test_ollama_provider_failure(mock_get_ai_response):
    mock_get_ai_response.side_effect = RuntimeError("Ollama model error")
    provider = OllamaProvider()

    request = RewriteRequest(
        original_text="Worked on authentication.",
        rewrite_goal="Professional",
        section="Experience",
    )

    result = provider.rewrite(request)

    assert result.success is False
    assert result.original_text == "Worked on authentication."
    assert result.rewritten_text is None
    assert result.warnings == []
    assert result.notes == []
    assert result.error_message == "Ollama model error"


# ---------------------------------------------------------------------------
# raw_prompt branch tests (TESTS C)
# ---------------------------------------------------------------------------

@patch("ats.rewrite.ollama_provider.get_ai_response")
def test_ollama_provider_raw_prompt_sends_original_text_directly(mock_get_ai_response):
    """When raw_prompt=True, get_ai_response receives original_text unchanged."""
    mock_get_ai_response.return_value = '[{"id": 1, "rewritten": "Done."}]'
    provider = OllamaProvider()

    request = RewriteRequest(
        original_text="COMPLETE BATCH PROMPT HERE",
        rewrite_goal="Professional",
        section="Skills",
        raw_prompt=True,
    )

    result = provider.rewrite(request)

    assert result.success is True
    # get_ai_response must be called with the raw original_text exactly
    mock_get_ai_response.assert_called_once_with("COMPLETE BATCH PROMPT HERE")


@patch("ats.rewrite.ollama_provider.get_ai_response")
def test_ollama_provider_raw_prompt_does_not_wrap_with_system_rules(mock_get_ai_response):
    """When raw_prompt=True, the prompt must NOT be wrapped by build_rewrite_prompt."""
    from ats.rewrite.prompt_constants import REWRITE_SYSTEM_RULES

    mock_get_ai_response.return_value = "response"
    provider = OllamaProvider()

    request = RewriteRequest(
        original_text="COMPLETE BATCH PROMPT HERE",
        rewrite_goal="Professional",
        section="Skills",
        raw_prompt=True,
    )

    provider.rewrite(request)

    actual_prompt = mock_get_ai_response.call_args[0][0]
    assert REWRITE_SYSTEM_RULES not in actual_prompt


@patch("ats.rewrite.ollama_provider.get_ai_response")
def test_ollama_provider_non_raw_prompt_wraps_text(mock_get_ai_response):
    """When raw_prompt=False (default), get_ai_response receives the built prompt."""
    from ats.rewrite.prompt_constants import REWRITE_SYSTEM_RULES

    mock_get_ai_response.return_value = "Rewritten text."
    provider = OllamaProvider()

    request = RewriteRequest(
        original_text="Worked on authentication.",
        rewrite_goal="Professional",
        section="Experience",
    )

    provider.rewrite(request)

    actual_prompt = mock_get_ai_response.call_args[0][0]
    # The normal path wraps the text, so REWRITE_SYSTEM_RULES must be present
    assert REWRITE_SYSTEM_RULES in actual_prompt
    # And the original text must appear inside the wrapper
    assert "Worked on authentication." in actual_prompt