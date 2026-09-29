from ai_client import TextGenerator

from ats.rewrite.ollama_provider import OllamaProvider
from ats.rewrite.rewrite_models import RewriteRequest


class _StubGenerator:
    """Test double for the TextGenerator contract."""

    model = "stub-model"

    def __init__(self, response=None, error=None):
        self._response = response
        self._error = error
        self.prompts: list[str] = []

    def generate(self, prompt: str) -> str:
        self.prompts.append(prompt)
        if self._error is not None:
            raise self._error
        return self._response


def test_stub_generator_satisfies_text_generator_contract():
    assert isinstance(_StubGenerator(), TextGenerator)


def test_ollama_provider_success():
    generator = _StubGenerator("Worked on authentication. (Ollama Rewrite)")
    provider = OllamaProvider(generator)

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


def test_ollama_provider_failure():
    generator = _StubGenerator(error=RuntimeError("Ollama model error"))
    provider = OllamaProvider(generator)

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

def test_ollama_provider_raw_prompt_sends_original_text_directly():
    """When raw_prompt=True, the generator receives original_text unchanged."""
    generator = _StubGenerator('[{"id": 1, "rewritten": "Done."}]')
    provider = OllamaProvider(generator)

    request = RewriteRequest(
        original_text="COMPLETE BATCH PROMPT HERE",
        rewrite_goal="Professional",
        section="Skills",
        raw_prompt=True,
    )

    result = provider.rewrite(request)

    assert result.success is True
    # The generator must be called with the raw original_text exactly
    assert generator.prompts == ["COMPLETE BATCH PROMPT HERE"]


def test_ollama_provider_raw_prompt_does_not_wrap_with_system_rules():
    """When raw_prompt=True, the prompt must NOT be wrapped by build_rewrite_prompt."""
    from ats.rewrite.prompt_constants import REWRITE_SYSTEM_RULES

    generator = _StubGenerator("response")
    provider = OllamaProvider(generator)

    request = RewriteRequest(
        original_text="COMPLETE BATCH PROMPT HERE",
        rewrite_goal="Professional",
        section="Skills",
        raw_prompt=True,
    )

    provider.rewrite(request)

    actual_prompt = generator.prompts[0]
    assert REWRITE_SYSTEM_RULES not in actual_prompt


def test_ollama_provider_non_raw_prompt_wraps_text():
    """When raw_prompt=False (default), the generator receives the built prompt."""
    from ats.rewrite.prompt_constants import REWRITE_SYSTEM_RULES

    generator = _StubGenerator("Rewritten text.")
    provider = OllamaProvider(generator)

    request = RewriteRequest(
        original_text="Worked on authentication.",
        rewrite_goal="Professional",
        section="Experience",
    )

    provider.rewrite(request)

    actual_prompt = generator.prompts[0]
    # The normal path wraps the text, so REWRITE_SYSTEM_RULES must be present
    assert REWRITE_SYSTEM_RULES in actual_prompt
    # And the original text must appear inside the wrapper
    assert "Worked on authentication." in actual_prompt


# ---------------------------------------------------------------------------
# Provider boundary tests
# ---------------------------------------------------------------------------

def test_ollama_provider_default_generator_is_ollama_text_generator():
    from ai_client import OllamaTextGenerator

    provider = OllamaProvider()

    assert isinstance(provider.generator, OllamaTextGenerator)


def test_ollama_provider_depends_on_injected_generator():
    """The provider must not reach for an Ollama-specific global."""
    generator = _StubGenerator("Injected.")
    provider = OllamaProvider(generator)

    assert provider.generator is generator


def test_ollama_provider_implements_provider_contract():
    from ats.rewrite.ai_provider import AIProvider

    assert issubclass(OllamaProvider, AIProvider)
