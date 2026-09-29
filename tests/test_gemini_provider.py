from unittest.mock import MagicMock, patch

import pytest
import requests

from ai_client import (
    DEFAULT_GEMINI_BASE_URL,
    DEFAULT_GEMINI_MODEL,
    GEMINI_API_KEY_ENV,
    GeminiTextGenerator,
    GroqTextGenerator,
    OllamaTextGenerator,
    TextGenerator,
)


API_KEY = "gemini-test-key-value"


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

def test_gemini_generator_satisfies_text_generator_contract():
    assert isinstance(GeminiTextGenerator(api_key=API_KEY), TextGenerator)


def test_all_providers_share_the_same_contract():
    """Every backend must be usable interchangeably by the application."""
    assert isinstance(OllamaTextGenerator(), TextGenerator)
    assert isinstance(GroqTextGenerator(api_key="gsk-test"), TextGenerator)
    assert isinstance(GeminiTextGenerator(api_key=API_KEY), TextGenerator)


def test_default_model_and_base_url():
    generator = GeminiTextGenerator(api_key=API_KEY)

    assert generator.model == "gemini-3.8-flash"
    assert generator.model == DEFAULT_GEMINI_MODEL
    assert generator.base_url == (
        "https://generativelanguage.googleapis.com/v1beta/openai/"
    )
    assert generator.base_url == DEFAULT_GEMINI_BASE_URL


def test_endpoint_is_chat_completions():
    """The default base URL carries a trailing slash; the endpoint must
    not end up with a doubled separator."""
    generator = GeminiTextGenerator(api_key=API_KEY)

    assert generator.endpoint == (
        "https://generativelanguage.googleapis.com/v1beta/openai"
        "/chat/completions"
    )
    assert "//chat" not in generator.endpoint


def test_injected_configuration_is_used():
    generator = GeminiTextGenerator(
        api_key=API_KEY,
        model="custom-model",
        base_url="https://example.test/v1beta/openai/",
        timeout=7,
    )

    assert generator.api_key == API_KEY
    assert generator.model == "custom-model"
    assert generator.base_url == "https://example.test/v1beta/openai/"
    assert generator.timeout == 7
    assert generator.endpoint == (
        "https://example.test/v1beta/openai/chat/completions"
    )


def test_api_key_read_from_environment_when_not_injected():
    with patch.dict("os.environ", {GEMINI_API_KEY_ENV: "gemini-from-env"}):
        generator = GeminiTextGenerator()

    assert generator.api_key == "gemini-from-env"


def test_timeout_defaults_to_shared_request_timeout():
    assert (
        GeminiTextGenerator(api_key=API_KEY).timeout
        == OllamaTextGenerator().timeout
        == GroqTextGenerator(api_key="gsk-test").timeout
    )


# ---------------------------------------------------------------------------
# Request construction
# ---------------------------------------------------------------------------

def test_successful_response_returns_generated_text_only():
    generator = GeminiTextGenerator(api_key=API_KEY)

    with patch("ai_client.requests.post") as mock_post:
        mock_post.return_value = _response(payload=_completion("Hello there."))

        result = generator.generate("PROMPT")

    assert result == "Hello there."


def test_prompt_is_sent_as_a_single_user_message():
    generator = GeminiTextGenerator(api_key=API_KEY)

    with patch("ai_client.requests.post") as mock_post:
        mock_post.return_value = _response(payload=_completion())

        generator.generate("MY PROMPT")

    assert mock_post.call_args[0][0] == (
        "https://generativelanguage.googleapis.com/v1beta/openai"
        "/chat/completions"
    )

    payload = mock_post.call_args[1]["json"]
    assert payload["model"] == "gemini-3.8-flash"
    assert payload["stream"] is False
    assert payload["messages"] == [
        {"role": "user", "content": "MY PROMPT"},
    ]
    assert mock_post.call_args[1]["timeout"] == 60


def test_authorization_header_is_constructed_correctly():
    generator = GeminiTextGenerator(api_key=API_KEY)

    with patch("ai_client.requests.post") as mock_post:
        mock_post.return_value = _response(payload=_completion())

        generator.generate("PROMPT")

    headers = mock_post.call_args[1]["headers"]
    assert headers["Authorization"] == f"Bearer {API_KEY}"
    assert headers["Content-Type"] == "application/json"


def test_api_key_is_not_exposed_in_error_messages(capsys):
    """A failing request must not leak the key into logs or the exception."""
    generator = GeminiTextGenerator(api_key=API_KEY)

    with patch("ai_client.requests.post") as mock_post:
        mock_post.return_value = _response(
            status_code=401,
            payload={"error": "invalid api key"},
        )

        with pytest.raises(RuntimeError) as excinfo:
            generator.generate("PROMPT")

    message = str(excinfo.value)
    assert message == "Gemini returned status code 401."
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
        os.environ.pop(GEMINI_API_KEY_ENV, None)

        with patch("ai_client.requests.post") as mock_post:
            generator = GeminiTextGenerator()

            with pytest.raises(RuntimeError) as excinfo:
                generator.generate("PROMPT")

    assert GEMINI_API_KEY_ENV in str(excinfo.value)
    assert "missing" in str(excinfo.value).lower()
    mock_post.assert_not_called()


def test_empty_api_key_raises_runtime_error():
    generator = GeminiTextGenerator(api_key="")

    with patch("ai_client.requests.post") as mock_post:
        with pytest.raises(RuntimeError):
            generator.generate("PROMPT")

    mock_post.assert_not_called()


def test_non_success_http_response_raises_runtime_error():
    generator = GeminiTextGenerator(api_key=API_KEY)

    with patch("ai_client.requests.post") as mock_post:
        mock_post.return_value = _response(status_code=429)

        with pytest.raises(RuntimeError) as excinfo:
            generator.generate("PROMPT")

    assert str(excinfo.value) == "Gemini returned status code 429."


def test_request_exception_raises_runtime_error():
    generator = GeminiTextGenerator(api_key=API_KEY)

    with patch("ai_client.requests.post") as mock_post:
        mock_post.side_effect = requests.exceptions.ConnectionError("refused")

        with pytest.raises(RuntimeError) as excinfo:
            generator.generate("PROMPT")

    assert str(excinfo.value) == "Unable to connect to Gemini."


def test_request_exception_is_chained_from_original():
    original = requests.exceptions.ConnectionError("refused")
    generator = GeminiTextGenerator(api_key=API_KEY)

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
        {"choices": "unexpected"},
        None,
        [],
    ],
)
def test_malformed_response_raises_runtime_error(payload):
    """No KeyError/IndexError/TypeError may leak out of generate()."""
    generator = GeminiTextGenerator(api_key=API_KEY)

    with patch("ai_client.requests.post") as mock_post:
        mock_post.return_value = _response(payload=payload)

        with pytest.raises(RuntimeError) as excinfo:
            generator.generate("PROMPT")

    assert str(excinfo.value) == "Invalid response received from Gemini."
