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
