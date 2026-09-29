import os
from typing import Protocol, runtime_checkable

import requests


DEFAULT_OLLAMA_URL = "http://localhost:11434/api/generate"
DEFAULT_MODEL = "llama3.2:3b"
REQUEST_TIMEOUT = 60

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
            "stream": False

        }

        print("\n" + "=" * 80)
        print("PROMPT SENT TO OLLAMA")
        print("=" * 80)
        print(prompt)
        print("=" * 80)

        try:
            response = requests.post(
                self.url,
                json=payload,
                timeout=self.timeout
            )

            if response.status_code != 200:
                raise RuntimeError(
                    f"Ollama returned status code {response.status_code}."
                )

            data = response.json()

            print("\n" + "=" * 80)
            print("RAW RESPONSE FROM OLLAMA")
            print("=" * 80)
            print(data)
            print("=" * 80)

            if "response" not in data:
                raise RuntimeError(
                    "Invalid response received from Ollama."
                )

            return data["response"]

        except requests.exceptions.RequestException as e:
            raise RuntimeError(
                "Unable to connect to Ollama."
            ) from e


class GroqTextGenerator:
    """
    TextGenerator backed by the Groq chat completions API.

    Follows the same error-handling philosophy as OllamaTextGenerator:
    transport, HTTP, and payload problems all surface as RuntimeError.
    The API key is read from the environment unless injected, and is
    never written to logs or error messages.
    """

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        base_url: str = DEFAULT_GROQ_BASE_URL,
        timeout: int = REQUEST_TIMEOUT,
    ):
        self.api_key = (
            api_key if api_key is not None
            else os.environ.get(GROQ_API_KEY_ENV)
        )
        self.model = _resolve_model(model, GROQ_MODEL_ENV, DEFAULT_GROQ_MODEL)
        self.base_url = base_url
        self.timeout = timeout


    @property
    def endpoint(self) -> str:
        return f"{self.base_url.rstrip('/')}/chat/completions"

    def generate(self, prompt: str) -> str:
        if not self.api_key:
            raise RuntimeError(
                "Groq API key is missing. "
                f"Set the {GROQ_API_KEY_ENV} environment variable."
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

        print("\n" + "=" * 80)
        print("PROMPT SENT TO GROQ")
        print("=" * 80)
        print(prompt)
        print("=" * 80)

        try:
            response = requests.post(
                self.endpoint,
                json=payload,
                headers=headers,
                timeout=self.timeout
            )

            if response.status_code != 200:
                raise RuntimeError(
                    f"Groq returned status code {response.status_code}."
                )

            data = response.json()

            print("\n" + "=" * 80)
            print("RAW RESPONSE FROM GROQ")
            print("=" * 80)
            print(data)
            print("=" * 80)

            text = _extract_groq_text(data)

            if text is None:
                raise RuntimeError(
                    "Invalid response received from Groq."
                )

            return text

        except requests.exceptions.RequestException as e:
            raise RuntimeError(
                "Unable to connect to Groq."
            ) from e


def _extract_groq_text(data) -> str | None:
    """
    Pull the assistant message text out of a chat completion payload.

    Returns None when the payload does not contain usable content so the
    caller can report it as an invalid response.
    """
    try:
        choices = data["choices"]
        content = choices[0]["message"]["content"]
    except (TypeError, KeyError, IndexError):
        return None

    if not isinstance(content, str) or not content:
        return None

    return content


class GeminiTextGenerator:
    """
    TextGenerator backed by the Gemini OpenAI-compatible chat
    completions endpoint.

    Follows the same error-handling philosophy as OllamaTextGenerator and
    GroqTextGenerator: transport, HTTP, and payload problems all surface
    as RuntimeError.  The API key is read from the environment unless
    injected, and is never written to logs or error messages.
    """

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        base_url: str = DEFAULT_GEMINI_BASE_URL,
        timeout: int = REQUEST_TIMEOUT,
    ):
        self.api_key = (
            api_key if api_key is not None
            else os.environ.get(GEMINI_API_KEY_ENV)
        )
        self.model = _resolve_model(
            model, GEMINI_MODEL_ENV, DEFAULT_GEMINI_MODEL
        )
        self.base_url = base_url
        self.timeout = timeout


    @property
    def endpoint(self) -> str:
        return f"{self.base_url.rstrip('/')}/chat/completions"

    def generate(self, prompt: str) -> str:
        if not self.api_key:
            raise RuntimeError(
                "Gemini API key is missing. "
                f"Set the {GEMINI_API_KEY_ENV} environment variable."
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

        print("\n" + "=" * 80)
        print("PROMPT SENT TO GEMINI")
        print("=" * 80)
        print(prompt)
        print("=" * 80)

        try:
            response = requests.post(
                self.endpoint,
                json=payload,
                headers=headers,
                timeout=self.timeout
            )

            if response.status_code != 200:
                raise RuntimeError(
                    f"Gemini returned status code {response.status_code}."
                )

            data = response.json()

            print("\n" + "=" * 80)
            print("RAW RESPONSE FROM GEMINI")
            print("=" * 80)
            print(data)
            print("=" * 80)

            text = _extract_gemini_text(data)

            if text is None:
                raise RuntimeError(
                    "Invalid response received from Gemini."
                )

            return text

        except requests.exceptions.RequestException as e:
            raise RuntimeError(
                "Unable to connect to Gemini."
            ) from e


def _extract_gemini_text(data) -> str | None:
    """
    Pull the assistant message text out of a Gemini chat completion
    payload.

    Returns None when the payload does not contain usable content so the
    caller can report it as an invalid response.
    """
    try:
        choices = data["choices"]
        content = choices[0]["message"]["content"]
    except (TypeError, KeyError, IndexError):
        return None

    if not isinstance(content, str) or not content:
        return None

    return content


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


class OpenRouterTextGenerator:
    """
    TextGenerator backed by the OpenRouter chat completions API.

    OpenRouter exposes an OpenAI-compatible /chat/completions endpoint,
    so this provider speaks the same protocol and payload shape as
    GroqTextGenerator and GeminiTextGenerator over plain requests, with
    no vendor SDK.

    Error handling follows the same philosophy as the other providers:
    transport, HTTP, and payload problems all surface as RuntimeError.
    The API key is read from the environment unless injected, and is
    never written to logs or error messages.
    """

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        base_url: str = DEFAULT_OPENROUTER_BASE_URL,
        timeout: int = REQUEST_TIMEOUT,
    ):
        self.api_key = (
            api_key if api_key is not None
            else os.environ.get(OPENROUTER_API_KEY_ENV)
        )
        self.model = _resolve_model(
            model, OPENROUTER_MODEL_ENV, DEFAULT_OPENROUTER_MODEL
        )
        self.base_url = base_url
        self.timeout = timeout

    @property
    def endpoint(self) -> str:
        return f"{self.base_url.rstrip('/')}/chat/completions"

    def generate(self, prompt: str) -> str:
        if not self.api_key:
            raise RuntimeError(
                "OpenRouter API key is missing. "
                f"Set the {OPENROUTER_API_KEY_ENV} environment variable."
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

        print("\n" + "=" * 80)
        print("PROMPT SENT TO OPENROUTER")
        print("=" * 80)
        print(prompt)
        print("=" * 80)

        try:
            response = requests.post(
                self.endpoint,
                json=payload,
                headers=headers,
                timeout=self.timeout
            )

            if response.status_code != 200:
                raise RuntimeError(
                    f"OpenRouter returned status code "
                    f"{response.status_code}."
                )

            data = response.json()

            print("\n" + "=" * 80)
            print("RAW RESPONSE FROM OPENROUTER")
            print("=" * 80)
            print(data)
            print("=" * 80)

            text = _extract_chat_completion_text(data)

            if text is None:
                raise RuntimeError(
                    "Invalid response received from OpenRouter."
                )

            return text

        except requests.exceptions.RequestException as e:
            raise RuntimeError(
                "Unable to connect to OpenRouter."
            ) from e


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
