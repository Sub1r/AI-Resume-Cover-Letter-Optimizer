from unittest.mock import MagicMock, patch

import pytest
import requests

from ai_client import (
    DEFAULT_MODEL,
    OllamaTextGenerator,
    TextGenerator,
)


def _response(status_code=200, payload=None):
    response = MagicMock()
    response.status_code = status_code
    response.json.return_value = payload
    return response


def test_ollama_text_generator_satisfies_contract():
    assert isinstance(OllamaTextGenerator(), TextGenerator)


def test_generate_posts_prompt_to_ollama():
    generator = OllamaTextGenerator()

    with patch("ai_client.requests.post") as mock_post:
        mock_post.return_value = _response(payload={"response": "Hello."})

        assert generator.generate("PROMPT") == "Hello."

    url, = mock_post.call_args[0]
    kwargs = mock_post.call_args[1]

    assert url == "http://localhost:11434/api/generate"
    assert kwargs["json"] == {
        "model": DEFAULT_MODEL,
        "prompt": "PROMPT",
        "stream": False,
    }
    assert kwargs["timeout"] == 60


def test_generate_raises_on_non_200_status():
    generator = OllamaTextGenerator()

    with patch("ai_client.requests.post") as mock_post:
        mock_post.return_value = _response(status_code=500)

        with pytest.raises(RuntimeError) as excinfo:
            generator.generate("PROMPT")

    assert "Ollama returned status code 500." in str(excinfo.value)


def test_generate_raises_when_response_key_missing():
    generator = OllamaTextGenerator()

    with patch("ai_client.requests.post") as mock_post:
        mock_post.return_value = _response(payload={"unexpected": "value"})

        with pytest.raises(RuntimeError) as excinfo:
            generator.generate("PROMPT")

    assert str(excinfo.value) == "Invalid response received from Ollama."


def test_generate_wraps_request_exception():
    generator = OllamaTextGenerator()

    with patch("ai_client.requests.post") as mock_post:
        mock_post.side_effect = requests.exceptions.ConnectionError("refused")

        with pytest.raises(RuntimeError) as excinfo:
            generator.generate("PROMPT")

    assert str(excinfo.value) == "Unable to connect to Ollama."


def test_generator_honours_configured_url_model_and_timeout():
    generator = OllamaTextGenerator(
        url="http://example.test/api/generate",
        model="some-model",
        timeout=5,
    )

    with patch("ai_client.requests.post") as mock_post:
        mock_post.return_value = _response(payload={"response": "ok"})

        generator.generate("PROMPT")

    assert mock_post.call_args[0][0] == "http://example.test/api/generate"
    assert mock_post.call_args[1]["json"]["model"] == "some-model"
    assert mock_post.call_args[1]["timeout"] == 5


# ---------------------------------------------------------------------------
# Actionable error details and transient retry behaviour
# ---------------------------------------------------------------------------

def _http_response(
    status_code=200,
    payload=None,
    *,
    json_error=None,
    text="",
    headers=None,
):
    response = MagicMock()
    response.status_code = status_code
    response.text = text
    response.headers = headers or {}
    if json_error is not None:
        response.json.side_effect = json_error
    else:
        response.json.return_value = payload
    return response


def test_ollama_error_includes_json_error_detail():
    generator = OllamaTextGenerator()

    with patch("ai_client.requests.post") as mock_post:
        mock_post.return_value = _http_response(
            status_code=404,
            payload={"error": "model 'missing-model' not found"},
        )

        with pytest.raises(RuntimeError) as excinfo:
            generator.generate("PROMPT")

    assert (
        str(excinfo.value)
        == "Ollama returned status code 404. model 'missing-model' not found"
    )


def test_openai_compatible_error_extracts_message_and_redacts_secret():
    from ai_client import GroqTextGenerator

    secret = "gsk-secret-value-123"
    generator = GroqTextGenerator(api_key=secret, retry_backoff=0)

    with patch("ai_client.requests.post") as mock_post:
        mock_post.return_value = _http_response(
            status_code=400,
            payload={
                "error": {
                    "message": (
                        f"Invalid request using {secret} and "
                        "Bearer other-token-xyz " + ("x" * 260)
                    )
                }
            },
        )

        with pytest.raises(RuntimeError) as excinfo:
            generator.generate("PROMPT")

    msg = str(excinfo.value)
    assert msg.startswith("Groq returned status code 400. ")
    assert secret not in msg
    assert "other-token-xyz" not in msg
    assert "[REDACTED]" in msg
    assert msg.endswith("...")
    # Detail portion truncated to <= 200 chars.
    detail = msg.removeprefix("Groq returned status code 400. ")
    assert len(detail) <= 200
    assert mock_post.call_count == 1


def test_openai_compatible_error_extracts_plain_text_when_non_json():
    from ai_client import OpenRouterTextGenerator

    generator = OpenRouterTextGenerator(api_key="sk-or-test", retry_backoff=0)

    with patch("ai_client.requests.post") as mock_post:
        mock_post.return_value = _http_response(
            status_code=502,
            json_error=ValueError("not json"),
            text="Bad gateway upstream timeout",
        )

        with pytest.raises(RuntimeError) as excinfo:
            generator.generate("PROMPT")

    assert (
        str(excinfo.value)
        == "OpenRouter returned status code 502. Bad gateway upstream timeout"
    )


@pytest.mark.parametrize("status_code", [429, 503])
def test_transient_status_retries_and_succeeds(status_code):
    from ai_client import GroqTextGenerator

    generator = GroqTextGenerator(
        api_key="gsk-test",
        max_retries=2,
        retry_backoff=0.1,
    )
    ok_payload = {
        "choices": [{"message": {"role": "assistant", "content": "Recovered."}}]
    }

    with (
        patch("ai_client.requests.post") as mock_post,
        patch("ai_client.time.sleep") as mock_sleep,
    ):
        mock_post.side_effect = [
            _http_response(
                status_code=status_code,
                payload={"error": {"message": "Temporary overload"}},
            ),
            _http_response(status_code=200, payload=ok_payload),
        ]

        result = generator.generate("PROMPT")

    assert result == "Recovered."
    assert mock_post.call_count == 2
    mock_sleep.assert_called_once_with(0.1)


def test_retry_after_header_is_respected_and_capped():
    from ai_client import GeminiTextGenerator

    generator = GeminiTextGenerator(
        api_key="gem-test",
        max_retries=2,
        retry_backoff=0.5,
    )
    ok_payload = {
        "choices": [{"message": {"role": "assistant", "content": "OK"}}]
    }

    with (
        patch("ai_client.requests.post") as mock_post,
        patch("ai_client.time.sleep") as mock_sleep,
    ):
        mock_post.side_effect = [
            _http_response(status_code=429, headers={"Retry-After": "120"}),
            _http_response(status_code=200, payload=ok_payload),
        ]

        assert generator.generate("PROMPT") == "OK"

    mock_sleep.assert_called_once_with(5.0)


@pytest.mark.parametrize("status_code", [429, 503])
def test_persistent_transient_status_fails_after_exhausting_retries(status_code):
    from ai_client import GroqTextGenerator

    generator = GroqTextGenerator(
        api_key="gsk-test",
        max_retries=2,
        retry_backoff=0.25,
    )

    with (
        patch("ai_client.requests.post") as mock_post,
        patch("ai_client.time.sleep") as mock_sleep,
    ):
        mock_post.return_value = _http_response(
            status_code=status_code,
            payload={"error": {"message": "Still busy"}},
        )

        with pytest.raises(RuntimeError) as excinfo:
            generator.generate("PROMPT")

    assert (
        str(excinfo.value)
        == f"Groq returned status code {status_code}. Still busy"
    )
    assert mock_post.call_count == 3
    assert [c.args[0] for c in mock_sleep.call_args_list] == [0.25, 0.5]


@pytest.mark.parametrize("status_code", [400, 401])
def test_non_transient_status_is_not_retried(status_code):
    from ai_client import GroqTextGenerator

    generator = GroqTextGenerator(
        api_key="gsk-test",
        max_retries=2,
        retry_backoff=0.5,
    )

    with (
        patch("ai_client.requests.post") as mock_post,
        patch("ai_client.time.sleep") as mock_sleep,
    ):
        mock_post.return_value = _http_response(
            status_code=status_code,
            payload={"error": {"message": "Client error"}},
        )

        with pytest.raises(RuntimeError) as excinfo:
            generator.generate("PROMPT")

    assert (
        str(excinfo.value)
        == f"Groq returned status code {status_code}. Client error"
    )
    assert mock_post.call_count == 1
    mock_sleep.assert_not_called()
