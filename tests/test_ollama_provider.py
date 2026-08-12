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