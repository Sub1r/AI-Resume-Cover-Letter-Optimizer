from collections.abc import Mapping
import logging
import math
import os
import re
import time
from typing import Protocol, runtime_checkable

import requests


logger = logging.getLogger(__name__)

DEFAULT_OLLAMA_URL = "http://localhost:11434/api/generate"
DEFAULT_MODEL = "llama3.2:3b"
REQUEST_TIMEOUT = 60
_MAX_ERROR_DETAIL_CHARS = 200
_TRANSIENT_STATUS_CODES = frozenset({429, 503})
_MAX_RETRY_AFTER_SECONDS = 5.0
_BEARER_TOKEN_RE = re.compile(r"(?i)\bBearer\s+\S+")

OLLAMA_MODEL_ENV = "OLLAMA_MODEL"

GROQ_API_KEY_ENV = "GROQ_API_KEY"
GROQ_MODEL_ENV = "GROQ_MODEL"
DEFAULT_GROQ_BASE_URL = "https://api.groq.com/openai/v1"
DEFAULT_GROQ_MODEL = "openai/gpt-oss-120b"

GEMINI_API_KEY_ENV = "GEMINI_API_KEY"
GEMINI_MODEL_ENV = "GEMINI_MODEL"
DEFAULT_GEMINI_BASE_URL = (
    "https://generativelanguage.googleapis.com/v1beta/openai/"
)
DEFAULT_GEMINI_MODEL = "gemini-3.8-flash"

OPENROUTER_API_KEY_ENV = "OPENROUTER_API_KEY"
OPENROUTER_MODEL_ENV = "OPENROUTER_MODEL"
DEFAULT_OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_OPENROUTER_MODEL = "meta-llama/llama-3.3-70b-instruct"

AI_PROVIDER_ENV = "AI_PROVIDER"
DEFAULT_AI_PROVIDER = "ollama"
SUPPORTED_AI_PROVIDERS = ("ollama", "groq", "gemini", "openrouter")


def _resolve_model(
    model: str | None,
    model_env: str,
    default: str,
) -> str:
    """
    Resolve which model a provider should use.

    Precedence is explicit argument, then environment variable, then the
    provider's hardcoded default.  The constructor default is therefore
    ``None`` rather than the model string: ``None`` is the only way to
    tell "the caller did not choose" from "the caller chose exactly the
    default", and only the former may be overridden by the environment.

    A blank or whitespace-only environment value is treated as unset, so
    an empty variable cannot leave a provider with an unusable model.
    """
    if model is not None:
        return model

    from_environment = (os.environ.get(model_env) or "").strip()

    return from_environment or default


@runtime_checkable
class TextGenerator(Protocol):
    """
    Contract for the single raw prompt-in / text-out AI operation the
    application uses outside the rewrite pipeline (for example, the full
    resume analysis prompt).

    Implementations are expected to raise ``RuntimeError`` when the
    underlying AI backend cannot be reached or returns an unusable
    response.
    """

    # Identifier of the backing model, surfaced by the application so the
    # active AI backend can be named without inspecting a concrete class.
    model: str

    def generate(self, prompt: str) -> str:
        raise NotImplementedError


def _extract_chat_completion_text(data) -> str | None:
    """
    Pull the assistant message text out of an OpenAI-compatible chat
    completion payload.

    Shared by the OpenAI-compatible backends.  Returns None when the
    payload does not contain usable content so the caller can report it
    as an invalid response.
    """
    try:
        choices = data["choices"]
        content = choices[0]["message"]["content"]
    except (TypeError, KeyError, IndexError):
        return None

    if not isinstance(content, str) or not content:
        return None

    return content


_extract_groq_text = _extract_chat_completion_text
_extract_gemini_text = _extract_chat_completion_text


def _sanitize_error_detail(
    raw: str,
    secret: str | None = None,
) -> str:
    """Collapse whitespace, redact secrets/bearer tokens, and truncate."""
    cleaned = " ".join(raw.split())
    if secret:
        cleaned = cleaned.replace(secret, "[REDACTED]")
    cleaned = _BEARER_TOKEN_RE.sub("Bearer [REDACTED]", cleaned)
    if len(cleaned) > _MAX_ERROR_DETAIL_CHARS:
        cleaned = cleaned[: _MAX_ERROR_DETAIL_CHARS - 3].rstrip() + "..."
    return cleaned


def _extract_error_detail(
    response,
    *,
    secret: str | None = None,
    allow_string_error: bool = False,
) -> str:
    """
    Extract a safe, concise error detail from a non-200 HTTP response.

    For OpenAI-compatible providers, JSON ``{"error": {"message": ...}}``
    and plain-text non-JSON bodies are extracted.  When
    ``allow_string_error=True`` (Ollama), ``{"error": "..."}`` is also
    extracted.  Non-string values (including MagicMock stand-ins) are
    ignored so callers never leak object representations.
    """
    json_failed = False
    data = None

    try:
        data = response.json()
    except Exception:
        json_failed = True

    if not json_failed:
        if isinstance(data, dict):
            error = data.get("error")
            if isinstance(error, dict):
                message = error.get("message")
                if isinstance(message, str) and message.strip():
                    return _sanitize_error_detail(message, secret)
            elif (
                allow_string_error
                and isinstance(error, str)
                and error.strip()
            ):
                return _sanitize_error_detail(error, secret)
        return ""

    raw_text = getattr(response, "text", None)
    if isinstance(raw_text, str) and raw_text.strip():
        return _sanitize_error_detail(raw_text, secret)

    return ""


def _parse_retry_after(response) -> float | None:
    """
    Parse a numeric ``Retry-After`` header, capped at
    ``_MAX_RETRY_AFTER_SECONDS``.
    """
    headers = getattr(response, "headers", None)
    if not isinstance(headers, Mapping):
        return None

    raw = headers.get("Retry-After")
    if raw is None:
        raw = headers.get("retry-after")

    if not isinstance(raw, (str, int, float)):
        return None

    try:
        seconds = float(str(raw).strip())
    except ValueError:
        return None

    if not math.isfinite(seconds) or seconds < 0:
        return None

    return min(seconds, _MAX_RETRY_AFTER_SECONDS)


def _format_http_error(
    provider_name: str,
    response,
    *,
    secret: str | None = None,
    allow_string_error: bool = False,
) -> str:
    base = f"{provider_name} returned status code {response.status_code}."
    detail = _extract_error_detail(
        response,
        secret=secret,
        allow_string_error=allow_string_error,
    )
    return f"{base} {detail}" if detail else base


class OllamaTextGenerator:
    """
    TextGenerator backed by a local Ollama model.
    """

    def __init__(
        self,
        url: str = DEFAULT_OLLAMA_URL,
        model: str | None = None,
        timeout: int = REQUEST_TIMEOUT,
    ):
        self.url = url
        self.model = _resolve_model(model, OLLAMA_MODEL_ENV, DEFAULT_MODEL)
        self.timeout = timeout

    def generate(self, prompt: str) -> str:
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
        }

        logger.debug("Sending prompt to Ollama model %s (%d chars)", self.model, len(prompt))

        try:
            response = requests.post(
                self.url,
                json=payload,
                timeout=self.timeout,
            )

            if response.status_code != 200:
                raise RuntimeError(
                    _format_http_error(
                        "Ollama",
                        response,
                        allow_string_error=True,
                    )
                )

            data = response.json()

            if "response" not in data:
                raise RuntimeError(
                    "Invalid response received from Ollama."
                )

            logger.debug("Received response from Ollama model %s", self.model)
            return data["response"]

        except requests.exceptions.RequestException as e:
            raise RuntimeError(
                "Unable to connect to Ollama."
            ) from e


class _OpenAICompatibleTextGenerator:
    """
    Shared implementation for cloud providers exposing an OpenAI-compatible
    ``/chat/completions`` endpoint over plain ``requests``.
    """

    _provider_name: str = ""
    _api_key_env: str = ""
    _model_env: str = ""
    _default_model: str = ""
    _default_base_url: str = ""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        base_url: str | None = None,
        timeout: int = REQUEST_TIMEOUT,
        max_retries: int = 2,
        retry_backoff: float = 0.5,
    ):
        self.api_key = (
            api_key
            if api_key is not None
            else os.environ.get(self._api_key_env)
        )
        self.model = _resolve_model(
            model, self._model_env, self._default_model
        )
        self.base_url = (
            base_url if base_url is not None else self._default_base_url
        )
        self.timeout = timeout
        self.max_retries = max(0, max_retries)
        self.retry_backoff = max(0.0, retry_backoff)

    @property
    def endpoint(self) -> str:
        return f"{self.base_url.rstrip('/')}/chat/completions"

    def generate(self, prompt: str) -> str:
        if not self.api_key:
            raise RuntimeError(
                f"{self._provider_name} API key is missing. "
                f"Set the {self._api_key_env} environment variable."
            )

        payload = {
            "model": self.model,
            "messages": [
                {"role": "user", "content": prompt},
            ],
            "stream": False,
        }

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        logger.debug(
            "Sending prompt to %s model %s (%d chars)",
            self._provider_name,
            self.model,
            len(prompt),
        )

        try:
            response = None
            for attempt in range(self.max_retries + 1):
                response = requests.post(
                    self.endpoint,
                    json=payload,
                    headers=headers,
                    timeout=self.timeout,
                )

                if (
                    response.status_code in _TRANSIENT_STATUS_CODES
                    and attempt < self.max_retries
                ):
                    retry_after = _parse_retry_after(response)
                    delay = (
                        retry_after
                        if retry_after is not None
                        else self.retry_backoff * (2 ** attempt)
                    )
                    logger.debug(
                        "%s returned %d; retrying in %.2fs (attempt %d/%d)",
                        self._provider_name,
                        response.status_code,
                        delay,
                        attempt + 1,
                        self.max_retries,
                    )
                    if delay > 0:
                        time.sleep(delay)
                    continue

                break

            if response.status_code != 200:
                raise RuntimeError(
                    _format_http_error(
                        self._provider_name,
                        response,
                        secret=self.api_key,
                    )
                )

            data = response.json()
            text = _extract_chat_completion_text(data)

            if text is None:
                raise RuntimeError(
                    f"Invalid response received from {self._provider_name}."
                )

            logger.debug(
                "Received response from %s model %s",
                self._provider_name,
                self.model,
            )
            return text

        except requests.exceptions.RequestException as e:
            raise RuntimeError(
                f"Unable to connect to {self._provider_name}."
            ) from e


class GroqTextGenerator(_OpenAICompatibleTextGenerator):
    """
    TextGenerator backed by the Groq chat completions API.
    """

    _provider_name = "Groq"
    _api_key_env = GROQ_API_KEY_ENV
    _model_env = GROQ_MODEL_ENV
    _default_model = DEFAULT_GROQ_MODEL
    _default_base_url = DEFAULT_GROQ_BASE_URL

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        base_url: str = DEFAULT_GROQ_BASE_URL,
        timeout: int = REQUEST_TIMEOUT,
        max_retries: int = 2,
        retry_backoff: float = 0.5,
    ):
        super().__init__(
            api_key=api_key,
            model=model,
            base_url=base_url,
            timeout=timeout,
            max_retries=max_retries,
            retry_backoff=retry_backoff,
        )


class GeminiTextGenerator(_OpenAICompatibleTextGenerator):
    """
    TextGenerator backed by the Gemini OpenAI-compatible chat completions API.
    """

    _provider_name = "Gemini"
    _api_key_env = GEMINI_API_KEY_ENV
    _model_env = GEMINI_MODEL_ENV
    _default_model = DEFAULT_GEMINI_MODEL
    _default_base_url = DEFAULT_GEMINI_BASE_URL

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        base_url: str = DEFAULT_GEMINI_BASE_URL,
        timeout: int = REQUEST_TIMEOUT,
        max_retries: int = 2,
        retry_backoff: float = 0.5,
    ):
        super().__init__(
            api_key=api_key,
            model=model,
            base_url=base_url,
            timeout=timeout,
            max_retries=max_retries,
            retry_backoff=retry_backoff,
        )


class OpenRouterTextGenerator(_OpenAICompatibleTextGenerator):
    """
    TextGenerator backed by the OpenRouter chat completions API.
    """

    _provider_name = "OpenRouter"
    _api_key_env = OPENROUTER_API_KEY_ENV
    _model_env = OPENROUTER_MODEL_ENV
    _default_model = DEFAULT_OPENROUTER_MODEL
    _default_base_url = DEFAULT_OPENROUTER_BASE_URL

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        base_url: str = DEFAULT_OPENROUTER_BASE_URL,
        timeout: int = REQUEST_TIMEOUT,
        max_retries: int = 2,
        retry_backoff: float = 0.5,
    ):
        super().__init__(
            api_key=api_key,
            model=model,
            base_url=base_url,
            timeout=timeout,
            max_retries=max_retries,
            retry_backoff=retry_backoff,
        )


def resolve_ai_provider(provider: str | None = None) -> str:
    """
    Return the selected AI provider key.

    Reads AI_PROVIDER from the environment unless *provider* is given.
    Defaults to ollama so local behaviour is unchanged when the
    environment variable is absent.
    """
    value = (
        provider
        if provider is not None
        else os.environ.get(AI_PROVIDER_ENV, "")
    )
    value = value.strip().lower()

    if not value:
        return DEFAULT_AI_PROVIDER

    if value not in SUPPORTED_AI_PROVIDERS:
        raise RuntimeError(
            f"Unsupported AI provider '{value}'. "
            f"Supported providers: {', '.join(SUPPORTED_AI_PROVIDERS)}."
        )

    return value


def create_text_generator(provider: str | None = None) -> TextGenerator:
    """
    Build the TextGenerator for the selected AI provider.

    Each generator keeps its own existing defaults, and cloud providers
    continue to read their API keys from their own environment
    variables.  Model choice follows the same path: an explicit
    constructor argument wins, then that provider's <PROVIDER>_MODEL
    variable, then its hardcoded default.
    """
    key = resolve_ai_provider(provider)

    if key == "groq":
        return GroqTextGenerator()

    if key == "gemini":
        return GeminiTextGenerator()

    if key == "openrouter":
        return OpenRouterTextGenerator()

    return OllamaTextGenerator()
