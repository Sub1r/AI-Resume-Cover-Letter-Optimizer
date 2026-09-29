"""
Tests for the OpenRouter text-generation provider.

OpenRouter is exercised through the same contract and the same
error-handling style as the existing cloud providers, so these tests are
deliberately parallel to tests/test_groq_provider.py and
tests/test_gemini_provider.py.  The provider talks plain requests, so
nothing here touches the network.
"""

from unittest.mock import MagicMock, patch

import pytest
import requests

from ai_client import (
    DEFAULT_OPENROUTER_BASE_URL,
    DEFAULT_OPENROUTER_MODEL,
    OPENROUTER_API_KEY_ENV,
    GeminiTextGenerator,
    GroqTextGenerator,
    OllamaTextGenerator,
    OpenRouterTextGenerator,
    TextGenerator,
)


API_KEY = "sk-or-test-key-value"


def _response(status_code=200, payload=None):
    response = MagicMock()
    response.status_code = status_code
    response.json.return_value = payload
    return response


def _completion(content="Generated text."):
    return {
        "choices": [
            {"message": {"role": "assistant", "content": content}},
        ],
    }


# ---------------------------------------------------------------------------
# Contract compatibility and configuration
# ---------------------------------------------------------------------------

def test_openrouter_generator_satisfies_text_generator_contract():
    assert isinstance(OpenRouterTextGenerator(api_key=API_KEY), TextGenerator)


def test_all_providers_share_the_same_contract():
    """Every backend must be usable interchangeably by the application."""
    assert isinstance(OllamaTextGenerator(), TextGenerator)
    assert isinstance(GroqTextGenerator(api_key="gsk-test"), TextGenerator)
    assert isinstance(GeminiTextGenerator(api_key="gemini-test"), TextGenerator)
    assert isinstance(OpenRouterTextGenerator(api_key=API_KEY), TextGenerator)


def test_default_model_and_base_url():
    generator = OpenRouterTextGenerator(api_key=API_KEY)

    assert generator.model == DEFAULT_OPENROUTER_MODEL
    assert generator.base_url == "https://openrouter.ai/api/v1"
    assert generator.base_url == DEFAULT_OPENROUTER_BASE_URL


def test_model_is_configurable():
    generator = OpenRouterTextGenerator(
        api_key=API_KEY, model="some-org/some-model"
    )

    assert generator.model == "some-org/some-model"


def test_endpoint_is_chat_completions():
    generator = OpenRouterTextGenerator(api_key=API_KEY)

    assert generator.endpoint == (
        "https://openrouter.ai/api/v1/chat/completions"
    )
    assert "//chat" not in generator.endpoint


def test_endpoint_normalises_a_trailing_slash_base_url():
    generator = OpenRouterTextGenerator(
        api_key=API_KEY,
        base_url="https://openrouter.ai/api/v1/",
    )

    assert generator.endpoint == (
        "https://openrouter.ai/api/v1/chat/completions"
    )


def test_injected_configuration_is_used():
    generator = OpenRouterTextGenerator(
        api_key=API_KEY,
        model="custom-model",
        base_url="https://example.test/api/v1",
        timeout=7,
    )

    assert generator.api_key == API_KEY
    assert generator.model == "custom-model"
    assert generator.base_url == "https://example.test/api/v1"
    assert generator.timeout == 7
    assert generator.endpoint == (
        "https://example.test/api/v1/chat/completions"
    )


def test_api_key_read_from_environment_when_not_injected():
    with patch.dict("os.environ", {OPENROUTER_API_KEY_ENV: "sk-or-from-env"}):
        generator = OpenRouterTextGenerator()

    assert generator.api_key == "sk-or-from-env"


def test_timeout_defaults_to_shared_request_timeout():
    assert (
        OpenRouterTextGenerator(api_key=API_KEY).timeout
        == OllamaTextGenerator().timeout
        == GroqTextGenerator(api_key="gsk-test").timeout
    )


# ---------------------------------------------------------------------------
# Request construction
# ---------------------------------------------------------------------------

def test_successful_response_returns_generated_text_only():
    generator = OpenRouterTextGenerator(api_key=API_KEY)

    with patch("ai_client.requests.post") as mock_post:
        mock_post.return_value = _response(payload=_completion("Hello there."))

        result = generator.generate("PROMPT")

    assert result == "Hello there."


def test_request_url_and_payload():
    generator = OpenRouterTextGenerator(api_key=API_KEY)

    with patch("ai_client.requests.post") as mock_post:
        mock_post.return_value = _response(payload=_completion())

        generator.generate("MY PROMPT")

    assert mock_post.call_args[0][0] == (
        "https://openrouter.ai/api/v1/chat/completions"
    )

    payload = mock_post.call_args[1]["json"]
    assert payload["model"] == DEFAULT_OPENROUTER_MODEL
    assert payload["stream"] is False
    assert payload["messages"] == [
        {"role": "user", "content": "MY PROMPT"},
    ]
    assert mock_post.call_args[1]["timeout"] == 60


def test_authorization_header_is_constructed_correctly():
    generator = OpenRouterTextGenerator(api_key=API_KEY)

    with patch("ai_client.requests.post") as mock_post:
        mock_post.return_value = _response(payload=_completion())

        generator.generate("PROMPT")

    headers = mock_post.call_args[1]["headers"]
    assert headers["Authorization"] == f"Bearer {API_KEY}"
    assert headers["Content-Type"] == "application/json"


def test_configured_model_is_the_one_requested():
    generator = OpenRouterTextGenerator(
        api_key=API_KEY, model="vendor/custom-model"
    )

    with patch("ai_client.requests.post") as mock_post:
        mock_post.return_value = _response(payload=_completion())

        generator.generate("PROMPT")

    assert mock_post.call_args[1]["json"]["model"] == "vendor/custom-model"


def test_streaming_is_disabled():
    generator = OpenRouterTextGenerator(api_key=API_KEY)

    with patch("ai_client.requests.post") as mock_post:
        mock_post.return_value = _response(payload=_completion())

        generator.generate("PROMPT")

    assert mock_post.call_args[1]["json"]["stream"] is False


def test_api_key_is_not_exposed_in_error_messages(capsys):
    """A failing request must not leak the key into logs or the exception."""
    generator = OpenRouterTextGenerator(api_key=API_KEY)

    with patch("ai_client.requests.post") as mock_post:
        mock_post.return_value = _response(
            status_code=401,
            payload={"error": "invalid api key"},
        )

        with pytest.raises(RuntimeError) as excinfo:
            generator.generate("PROMPT")

    message = str(excinfo.value)
    assert message == "OpenRouter returned status code 401."
    assert API_KEY not in message
    assert API_KEY not in str(excinfo.value.__cause__ or "")

    captured = capsys.readouterr()
    assert API_KEY not in captured.out
    assert API_KEY not in captured.err


# ---------------------------------------------------------------------------
# Error handling
# ---------------------------------------------------------------------------

def test_missing_api_key_raises_runtime_error():
    import os

    with patch.dict("os.environ", {}, clear=False):
        os.environ.pop(OPENROUTER_API_KEY_ENV, None)

        with patch("ai_client.requests.post") as mock_post:
            generator = OpenRouterTextGenerator()

            with pytest.raises(RuntimeError) as excinfo:
                generator.generate("PROMPT")

    assert OPENROUTER_API_KEY_ENV in str(excinfo.value)
    assert "missing" in str(excinfo.value).lower()
    mock_post.assert_not_called()


def test_empty_api_key_raises_runtime_error():
    generator = OpenRouterTextGenerator(api_key="")

    with patch("ai_client.requests.post") as mock_post:
        with pytest.raises(RuntimeError):
            generator.generate("PROMPT")

    mock_post.assert_not_called()


@pytest.mark.parametrize("status_code", [400, 401, 402, 429, 500, 503])
def test_non_success_http_response_raises_runtime_error(status_code):
    generator = OpenRouterTextGenerator(api_key=API_KEY)

    with patch("ai_client.requests.post") as mock_post:
        mock_post.return_value = _response(status_code=status_code)

        with pytest.raises(RuntimeError) as excinfo:
            generator.generate("PROMPT")

    message = str(excinfo.value)
    assert "OpenRouter" in message
    assert str(status_code) in message


def test_request_exception_raises_runtime_error():
    generator = OpenRouterTextGenerator(api_key=API_KEY)

    with patch("ai_client.requests.post") as mock_post:
        mock_post.side_effect = requests.exceptions.ConnectionError("refused")

        with pytest.raises(RuntimeError) as excinfo:
            generator.generate("PROMPT")

    assert str(excinfo.value) == "Unable to connect to OpenRouter."


def test_request_exception_is_chained_from_original():
    original = requests.exceptions.ConnectionError("refused")
    generator = OpenRouterTextGenerator(api_key=API_KEY)

    with patch("ai_client.requests.post") as mock_post:
        mock_post.side_effect = original

        with pytest.raises(RuntimeError) as excinfo:
            generator.generate("PROMPT")

    assert excinfo.value.__cause__ is original


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"choices": []},
        {"choices": [{}]},
        {"choices": [{"message": {}}]},
        {"choices": [{"message": {"content": None}}]},
        {"choices": [{"message": {"content": ""}}]},
        {"choices": [{"message": {"content": 42}}]},
        {"choices": "unexpected"},
        None,
        [],
    ],
)
def test_malformed_response_raises_runtime_error(payload):
    """No KeyError/IndexError/TypeError may leak out of generate()."""
    generator = OpenRouterTextGenerator(api_key=API_KEY)

    with patch("ai_client.requests.post") as mock_post:
        mock_post.return_value = _response(payload=payload)

        with pytest.raises(RuntimeError) as excinfo:
            generator.generate("PROMPT")

    assert str(excinfo.value) == "Invalid response received from OpenRouter."


# ---------------------------------------------------------------------------
# Provider selection
# ---------------------------------------------------------------------------

def test_explicit_provider_selection_returns_openrouter():
    from ai_client import create_text_generator

    assert isinstance(
        create_text_generator("openrouter"), OpenRouterTextGenerator
    )


def test_environment_provider_selection_returns_openrouter():
    from ai_client import AI_PROVIDER_ENV, create_text_generator

    with patch.dict(
        "os.environ",
        {AI_PROVIDER_ENV: "openrouter", OPENROUTER_API_KEY_ENV: "sk-or-env"},
        clear=True,
    ):
        generator = create_text_generator()

    assert isinstance(generator, OpenRouterTextGenerator)
    assert generator.api_key == "sk-or-env"
    assert generator.model == DEFAULT_OPENROUTER_MODEL


def test_provider_selection_is_case_insensitive():
    from ai_client import create_text_generator

    assert isinstance(
        create_text_generator("  OpenRouter  "), OpenRouterTextGenerator
    )


def test_selection_does_not_require_an_api_key():
    """Selection must not perform I/O or validate keys; generate() does."""
    from ai_client import create_text_generator

    with patch.dict(
        "os.environ", {}, clear=True
    ):
        generator = create_text_generator("openrouter")

    assert isinstance(generator, OpenRouterTextGenerator)
    assert generator.api_key is None


def test_unsupported_provider_still_fails():
    from ai_client import create_text_generator, resolve_ai_provider

    with pytest.raises(RuntimeError) as excinfo:
        resolve_ai_provider("openai")

    message = str(excinfo.value)
    assert "openai" in message
    assert "openrouter" in message

    with pytest.raises(RuntimeError):
        create_text_generator("anthropic")


def test_existing_providers_are_unaffected():
    """
    Adding a fourth backend must not change how the existing three are
    selected or configured.
    """
    from ai_client import create_text_generator

    assert isinstance(
        create_text_generator("ollama"), OllamaTextGenerator
    )
    assert isinstance(
        create_text_generator("groq"), GroqTextGenerator
    )
    assert isinstance(
        create_text_generator("gemini"), GeminiTextGenerator
    )
