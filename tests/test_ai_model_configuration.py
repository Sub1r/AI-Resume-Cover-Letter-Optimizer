"""
Tests for environment-based model configuration across every provider.

Each provider resolves its model as: explicit constructor argument, then
its <PROVIDER>_MODEL environment variable, then the hardcoded default
that shipped with the provider.  The defaults themselves are unchanged,
so an environment that says nothing about models behaves exactly as
before.
"""

import os
from unittest.mock import patch

import pytest

from ai_client import (
    DEFAULT_GEMINI_MODEL,
    DEFAULT_GROQ_MODEL,
    DEFAULT_MODEL,
    DEFAULT_OPENROUTER_MODEL,
    GEMINI_MODEL_ENV,
    GROQ_MODEL_ENV,
    OLLAMA_MODEL_ENV,
    OPENROUTER_MODEL_ENV,
    GeminiTextGenerator,
    GroqTextGenerator,
    OllamaTextGenerator,
    OpenRouterTextGenerator,
    create_text_generator,
)


# provider key, model env var, default model, factory, extra constructor
# arguments needed to build the provider without an API key
PROVIDERS = (
    {
        "key": "ollama",
        "env": OLLAMA_MODEL_ENV,
        "default": DEFAULT_MODEL,
        "factory": OllamaTextGenerator,
        "kwargs": {},
    },
    {
        "key": "groq",
        "env": GROQ_MODEL_ENV,
        "default": DEFAULT_GROQ_MODEL,
        "factory": GroqTextGenerator,
        "kwargs": {"api_key": "gsk-test"},
    },
    {
        "key": "gemini",
        "env": GEMINI_MODEL_ENV,
        "default": DEFAULT_GEMINI_MODEL,
        "factory": GeminiTextGenerator,
        "kwargs": {"api_key": "gemini-test"},
    },
    {
        "key": "openrouter",
        "env": OPENROUTER_MODEL_ENV,
        "default": DEFAULT_OPENROUTER_MODEL,
        "factory": OpenRouterTextGenerator,
        "kwargs": {"api_key": "sk-or-test"},
    },
)

PROVIDER_IDS = [provider["key"] for provider in PROVIDERS]

# (model env var, default model, factory, required constructor kwargs)
CASES = [
    (p["env"], p["default"], p["factory"], p["kwargs"])
    for p in PROVIDERS
]

MODEL_ENVS = (
    OLLAMA_MODEL_ENV,
    GROQ_MODEL_ENV,
    GEMINI_MODEL_ENV,
    OPENROUTER_MODEL_ENV,
)


def _without(*env_names, **values):
    """
    Environment with *env_names* removed, plus any extra variables.
    """
    env = {
        key: value
        for key, value in os.environ.items()
        if key not in env_names
    }
    env.update(values)

    return patch.dict("os.environ", env, clear=True)


# ---------------------------------------------------------------------------
# Defaults are unchanged
# ---------------------------------------------------------------------------

def test_default_model_constants_are_unchanged():
    assert DEFAULT_MODEL == "llama3.2:3b"
    assert DEFAULT_GROQ_MODEL == "openai/gpt-oss-120b"
    assert DEFAULT_GEMINI_MODEL == "gemini-3.8-flash"
    assert DEFAULT_OPENROUTER_MODEL == "meta-llama/llama-3.3-70b-instruct"


def test_model_env_var_names():
    assert OLLAMA_MODEL_ENV == "OLLAMA_MODEL"
    assert GROQ_MODEL_ENV == "GROQ_MODEL"
    assert GEMINI_MODEL_ENV == "GEMINI_MODEL"
    assert OPENROUTER_MODEL_ENV == "OPENROUTER_MODEL"


@pytest.mark.parametrize("env_name,default,factory,kwargs", CASES)
def test_provider_uses_its_default_when_environment_is_silent(
    env_name, default, factory, kwargs
):
    with _without(env_name):
        generator = factory(**kwargs)

    assert generator.model == default


# ---------------------------------------------------------------------------
# Environment override
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("env_name,default,factory,kwargs", CASES)
def test_environment_overrides_the_default_model(
    env_name, default, factory, kwargs
):
    with _without(env_name, **{env_name: "overridden/model"}):
        generator = factory(**kwargs)

    assert generator.model == "overridden/model"
    assert generator.model != default


@pytest.mark.parametrize("env_name,default,factory,kwargs", CASES)
def test_environment_value_is_stripped(env_name, default, factory, kwargs):
    with _without(env_name, **{env_name: "  spaced/model  "}):
        generator = factory(**kwargs)

    assert generator.model == "spaced/model"


# ---------------------------------------------------------------------------
# Blank environment values fall back
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("env_name,default,factory,kwargs", CASES)
@pytest.mark.parametrize("blank", ["", "   ", "\t", "\n  \n"])
def test_blank_environment_value_falls_back_to_default(
    env_name, default, factory, kwargs, blank
):
    with _without(env_name, **{env_name: blank}):
        generator = factory(**kwargs)

    assert generator.model == default


# ---------------------------------------------------------------------------
# Explicit argument wins
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("env_name,default,factory,kwargs", CASES)
def test_explicit_model_argument_beats_the_environment(
    env_name, default, factory, kwargs
):
    with _without(env_name, **{env_name: "from/environment"}):
        generator = factory(**kwargs, model="explicit/model")

    assert generator.model == "explicit/model"


@pytest.mark.parametrize("env_name,default,factory,kwargs", CASES)
def test_explicit_default_is_still_respected_over_the_environment(
    env_name, default, factory, kwargs
):
    """
    Passing model=<the default> is a real choice, not "unset", so the
    environment must not override it.  This is why the constructors use
    None rather than the default string as their parameter default.
    """
    with _without(env_name, **{env_name: "from/environment"}):
        generator = factory(**kwargs, model=default)

    assert generator.model == default


def test_explicit_none_falls_back_to_the_environment():
    with _without(
        OLLAMA_MODEL_ENV, **{OLLAMA_MODEL_ENV: "from/environment"}
    ):
        generator = OllamaTextGenerator(model=None)

    assert generator.model == "from/environment"


# ---------------------------------------------------------------------------
# One provider's variable does not leak into another
# ---------------------------------------------------------------------------

def test_each_provider_ignores_the_other_model_variables():
    with _without(*MODEL_ENVS, **{GROQ_MODEL_ENV: "only/groq"}):
        assert GeminiTextGenerator(
            api_key="gemini-test"
        ).model == DEFAULT_GEMINI_MODEL
        assert OpenRouterTextGenerator(
            api_key="sk-or-test"
        ).model == DEFAULT_OPENROUTER_MODEL
        assert OllamaTextGenerator().model == DEFAULT_MODEL
        assert GroqTextGenerator(
            api_key="gsk-test"
        ).model == "only/groq"


def test_each_provider_resolves_its_own_variable_when_all_are_set():
    with _without(*MODEL_ENVS, **{
        OLLAMA_MODEL_ENV: "ollama/model",
        GROQ_MODEL_ENV: "groq/model",
        GEMINI_MODEL_ENV: "gemini/model",
        OPENROUTER_MODEL_ENV: "openrouter/model",
    }):
        assert OllamaTextGenerator().model == "ollama/model"
        assert GroqTextGenerator(
            api_key="gsk-test"
        ).model == "groq/model"
        assert GeminiTextGenerator(
            api_key="gemini-test"
        ).model == "gemini/model"
        assert OpenRouterTextGenerator(
            api_key="sk-or-test"
        ).model == "openrouter/model"


# ---------------------------------------------------------------------------
# The selected model is the one sent to the provider
# ---------------------------------------------------------------------------

def test_ollama_sends_the_configured_model():
    from ai_client import DEFAULT_OLLAMA_URL

    with patch("ai_client.requests.post") as mock_post:
        mock_post.return_value = _ollama_response()

        with _without(OLLAMA_MODEL_ENV, **{OLLAMA_MODEL_ENV: "env/model"}):
            OllamaTextGenerator().generate("PROMPT")

    assert mock_post.call_args[0][0] == DEFAULT_OLLAMA_URL
    assert mock_post.call_args[1]["json"]["model"] == "env/model"


def test_cloud_providers_send_the_configured_model():
    cases = (
        (GROQ_MODEL_ENV, "groq/model", GroqTextGenerator, "gsk-test"),
        (GEMINI_MODEL_ENV, "gemini/model", GeminiTextGenerator,
         "gemini-test"),
        (OPENROUTER_MODEL_ENV, "openrouter/model", OpenRouterTextGenerator,
         "sk-or-test"),
    )

    for env_name, model, factory, api_key in cases:
        with patch("ai_client.requests.post") as mock_post:
            mock_post.return_value = _chat_response()

            with _without(env_name, **{env_name: model}):
                factory(api_key=api_key).generate("PROMPT")

        assert mock_post.call_args[1]["json"]["model"] == model, env_name


def _ollama_response():
    class _Response:
        status_code = 200

        @staticmethod
        def json():
            return {"response": "ok"}

    return _Response()


def _chat_response():
    class _Response:
        status_code = 200

        @staticmethod
        def json():
            return {"choices": [{"message": {"content": "ok"}}]}

    return _Response()


# ---------------------------------------------------------------------------
# Provider selection is unchanged
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("provider", PROVIDER_IDS)
def test_provider_selection_still_returns_a_configured_generator(provider):
    with _without(*MODEL_ENVS, **{f"AI_PROVIDER": provider}):
        generator = create_text_generator()

    assert generator.model


@pytest.mark.parametrize("provider", PROVIDER_IDS)
def test_selected_provider_honours_its_model_variable(provider):
    entry = next(p for p in PROVIDERS if p["key"] == provider)

    with _without(
        *MODEL_ENVS,
        **{"AI_PROVIDER": provider, entry["env"]: "selected/model"},
    ):
        generator = create_text_generator()

    assert generator.model == "selected/model"


@pytest.mark.parametrize("provider", PROVIDER_IDS)
def test_selected_provider_falls_back_to_its_default(provider):
    entry = next(p for p in PROVIDERS if p["key"] == provider)

    with _without(*MODEL_ENVS, **{"AI_PROVIDER": provider}):
        generator = create_text_generator()

    assert generator.model == entry["default"]


def test_model_configuration_does_not_change_provider_resolution():
    """A bogus AI_PROVIDER must still fail, whatever the model vars say."""
    with _without(*MODEL_ENVS, **{GROQ_MODEL_ENV: "any/model"}):
        with pytest.raises(RuntimeError) as excinfo:
            create_text_generator("anthropic")

    assert "anthropic" in str(excinfo.value)
