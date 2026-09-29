import ast
from pathlib import Path

import pytest

from ai_client import (
    AI_PROVIDER_ENV,
    DEFAULT_AI_PROVIDER,
    SUPPORTED_AI_PROVIDERS,
    GeminiTextGenerator,
    GroqTextGenerator,
    OllamaTextGenerator,
    OpenRouterTextGenerator,
    TextGenerator,
    create_text_generator,
    resolve_ai_provider,
)


APP_PATH = Path(__file__).parents[1] / "app.py"


def _without_provider_env(**extra):
    import os

    env = {k: v for k, v in os.environ.items() if k != AI_PROVIDER_ENV}
    env.update(extra)
    return patch_dict(env)


def patch_dict(env):
    from unittest.mock import patch

    return patch.dict("os.environ", env, clear=True)


# ---------------------------------------------------------------------------
# resolve_ai_provider
# ---------------------------------------------------------------------------

def test_default_provider_is_ollama_when_env_unset():
    with _without_provider_env():
        assert resolve_ai_provider() == "ollama"
        assert resolve_ai_provider() == DEFAULT_AI_PROVIDER


def test_default_provider_is_ollama_when_env_empty():
    with _without_provider_env(**{AI_PROVIDER_ENV: ""}):
        assert resolve_ai_provider() == "ollama"


def test_default_provider_is_ollama_when_env_blank():
    with _without_provider_env(**{AI_PROVIDER_ENV: "   "}):
        assert resolve_ai_provider() == "ollama"


@pytest.mark.parametrize("value", ["ollama", "groq", "gemini", "openrouter"])
def test_explicit_provider_is_resolved(value):
    with _without_provider_env(**{AI_PROVIDER_ENV: value}):
        assert resolve_ai_provider() == value


@pytest.mark.parametrize("value", ["GROQ", " Gemini ", "Ollama"])
def test_provider_value_is_normalized(value):
    with _without_provider_env(**{AI_PROVIDER_ENV: value}):
        assert resolve_ai_provider() == value.strip().lower()


def test_unsupported_provider_raises_clear_runtime_error():
    with _without_provider_env(**{AI_PROVIDER_ENV: "openai"}):
        with pytest.raises(RuntimeError) as excinfo:
            resolve_ai_provider()

    message = str(excinfo.value)
    assert "openai" in message
    for supported in SUPPORTED_AI_PROVIDERS:
        assert supported in message


def test_supported_values_are_exactly_the_four_backends():
    assert SUPPORTED_AI_PROVIDERS == (
        "ollama", "groq", "gemini", "openrouter",
    )


# ---------------------------------------------------------------------------
# create_text_generator
# ---------------------------------------------------------------------------

def test_creates_ollama_by_default():
    with _without_provider_env():
        generator = create_text_generator()

    assert isinstance(generator, OllamaTextGenerator)


@pytest.mark.parametrize(
    "value,expected",
    [
        ("ollama", OllamaTextGenerator),
        ("groq", GroqTextGenerator),
        ("gemini", GeminiTextGenerator),
        ("openrouter", OpenRouterTextGenerator),
    ],
)
def test_creates_the_requested_provider(value, expected):
    with _without_provider_env(**{AI_PROVIDER_ENV: value}):
        generator = create_text_generator()

    assert isinstance(generator, expected)


@pytest.mark.parametrize("value", ["ollama", "groq", "gemini", "openrouter"])
def test_created_provider_satisfies_text_generator_contract(value):
    with _without_provider_env(**{AI_PROVIDER_ENV: value}):
        generator = create_text_generator()

    assert isinstance(generator, TextGenerator)
    assert callable(generator.generate)


def test_create_accepts_explicit_provider_argument():
    assert isinstance(create_text_generator("gemini"), GeminiTextGenerator)
    assert isinstance(create_text_generator("groq"), GroqTextGenerator)
    assert isinstance(create_text_generator("ollama"), OllamaTextGenerator)
    assert isinstance(
        create_text_generator("openrouter"), OpenRouterTextGenerator
    )


def test_create_rejects_unsupported_explicit_argument():
    with pytest.raises(RuntimeError):
        create_text_generator("anthropic")


def test_unsupported_env_value_does_not_silently_fall_back():
    """A bad AI_PROVIDER must not quietly downgrade to the local provider."""
    with _without_provider_env(**{AI_PROVIDER_ENV: "bogus"}):
        with pytest.raises(RuntimeError):
            create_text_generator()


# ---------------------------------------------------------------------------
# Provider configuration is preserved
# ---------------------------------------------------------------------------

def test_ollama_keeps_its_existing_defaults():
    with _without_provider_env(**{AI_PROVIDER_ENV: "ollama"}):
        generator = create_text_generator()

    assert generator.url == "http://localhost:11434/api/generate"
    assert generator.model == "llama3.2:3b"
    assert generator.timeout == 60


def test_groq_still_reads_its_own_env_key():
    with _without_provider_env(
        **{AI_PROVIDER_ENV: "groq", "GROQ_API_KEY": "gsk-from-env"},
    ):
        generator = create_text_generator()

    assert generator.api_key == "gsk-from-env"
    assert generator.model == "openai/gpt-oss-120b"


def test_gemini_still_reads_its_own_env_key():
    with _without_provider_env(
        **{AI_PROVIDER_ENV: "gemini", "GEMINI_API_KEY": "gemini-from-env"},
    ):
        generator = create_text_generator()

    assert generator.api_key == "gemini-from-env"
    assert generator.model == "gemini-3.8-flash"


def test_openrouter_still_reads_its_own_env_key():
    with _without_provider_env(
        **{
            AI_PROVIDER_ENV: "openrouter",
            "OPENROUTER_API_KEY": "sk-or-from-env",
        },
    ):
        generator = create_text_generator()

    assert generator.api_key == "sk-or-from-env"
    assert generator.model == "meta-llama/llama-3.3-70b-instruct"
    assert generator.base_url == "https://openrouter.ai/api/v1"


def test_cloud_provider_key_is_not_needed_at_selection_time():
    """Selection must not perform I/O or validate keys; generate() does."""
    with _without_provider_env(**{AI_PROVIDER_ENV: "groq"}):
        generator = create_text_generator()

    assert isinstance(generator, GroqTextGenerator)


# ---------------------------------------------------------------------------
# app.py wiring (static, since app.py executes Streamlit at import)
# ---------------------------------------------------------------------------

def _app_source() -> str:
    return APP_PATH.read_text(encoding="utf-8")


def test_app_selects_provider_via_ai_client():
    tree = ast.parse(_app_source())

    imported = any(
        isinstance(node, ast.ImportFrom)
        and node.module == "ai_client"
        and any(
            alias.name in ("create_text_generator", "resolve_ai_provider")
            for alias in node.names
        )
        for node in tree.body
    )

    assert imported


def test_app_no_longer_hardcodes_ollama_user_facing_text():
    source = _app_source()

    assert "Local AI with Ollama" not in source
    assert "Llama 3.2 3B via Ollama" not in source
    assert "Unable to connect to Ollama" not in source


def test_app_does_not_construct_ollama_generator_directly():
    source = _app_source()

    assert "OllamaTextGenerator" not in source


def test_app_provider_label_is_derived_from_selection():
    """The UI label must be an f-string over the selected provider."""
    tree = ast.parse(_app_source())

    labels = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.FormattedValue)
        and isinstance(node.value, ast.Name)
        and node.value.id in ("ai_provider_label", "ai_provider")
    ]

    assert labels


def test_hero_pill_interpolates_the_label():
    """The pill lives inside a triple-quoted HTML block, so that block must
    itself be an f-string or the placeholder renders literally."""
    tree = ast.parse(_app_source())

    hero_blocks = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.JoinedStr)
        and any(
            isinstance(part, ast.Constant)
            and isinstance(part.value, str)
            and "pill" in part.value
            for part in node.values
        )
    ]

    assert hero_blocks, "expected an f-string block containing the pill row"
    assert any(
        isinstance(value, ast.FormattedValue)
        and isinstance(value.value, ast.Name)
        and value.value.id == "ai_provider_label"
        for block in hero_blocks
        for value in block.values
    ), "the pill row must interpolate ai_provider_label"


def test_hero_pill_has_no_unresolved_placeholder_in_plain_string():
    """A non-f-string block would ship '{ai_provider_label}' to the browser."""
    tree = ast.parse(_app_source())

    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and "ai_provider_label}" in node.value
        ):
            pytest.fail(
                "found a non-f-string literal containing an unrendered "
                f"placeholder at line {node.lineno}"
            )


# ---------------------------------------------------------------------------
# Provider-neutral user-facing wording
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "phrase",
    [
        "local AI",
        "Local AI",
        "powered by local",
        "Analyze with Local AI",
    ],
)
def test_app_has_no_local_ai_user_facing_wording(phrase):
    assert phrase not in _app_source()


def test_hero_subtitle_is_provider_neutral():
    """The subtitle must not claim the app runs locally."""
    tree = ast.parse(_app_source())

    hero_blocks = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.JoinedStr)
        and any(
            isinstance(part, ast.Constant)
            and isinstance(part.value, str)
            and "pill" in part.value
            for part in node.values
        )
    ]

    assert hero_blocks, "expected the hero block"

    text = "".join(
        part.value
        for block in hero_blocks
        for part in block.values
        if isinstance(part, ast.Constant) and isinstance(part.value, str)
    )

    assert "career insights" in text
    assert "local" not in text.lower()
    assert "ollama" not in text.lower()
    assert "your configured AI provider" in text


def test_sidebar_analyze_step_is_provider_neutral():
    tree = ast.parse(_app_source())

    steps = [
        node.value
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and node.value.strip().startswith("3.")
    ]

    assert steps, "expected the sidebar '3.' instruction"
    for step in steps:
        assert "local" not in step.lower()
        assert "ollama" not in step.lower()


# ---------------------------------------------------------------------------
# TextGenerator contract covers what the application consumes
# ---------------------------------------------------------------------------

def test_text_generator_protocol_declares_model():
    """The app reads .model, so it must be part of the contract rather than
    a concrete-class detail."""
    annotations = TextGenerator.__annotations__

    assert "model" in annotations
    assert annotations["model"] is str


def test_every_provider_satisfies_the_model_member():
    for generator in (
        OllamaTextGenerator(),
        GroqTextGenerator(api_key="gsk-test"),
        GeminiTextGenerator(api_key="gemini-test"),
        OpenRouterTextGenerator(api_key="sk-or-test"),
    ):
        assert isinstance(generator.model, str)
        assert generator.model


def test_selection_label_uses_only_contract_members():
    """app.py must not reach for attributes outside the protocol."""
    contract_members = set(TextGenerator.__annotations__)
    contract_members |= {
        name
        for name in vars(TextGenerator)
        if not name.startswith("_")
    }

    source = _app_source()
    assert "text_generator." in source

    accessed = {
        node.attr
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Attribute)
        and isinstance(node.value, ast.Name)
        and node.value.id == "text_generator"
    }

    assert accessed
    assert accessed <= contract_members, (
        f"app.py accesses {sorted(accessed - contract_members)} which is "
        f"not on the TextGenerator protocol"
    )


def test_provider_label_combines_name_and_contract_model():
    """The label is built from the selected provider plus the contract
    model, so it renders for every backend without hardcoding."""
    for provider, model in (
        ("ollama", "llama3.2:3b"),
        ("groq", "openai/gpt-oss-120b"),
        ("gemini", "gemini-3.8-flash"),
        ("openrouter", "meta-llama/llama-3.3-70b-instruct"),
    ):
        with _without_provider_env(**{AI_PROVIDER_ENV: provider}):
            generator = create_text_generator()
            label = f"{resolve_ai_provider().title()} ({generator.model})"

        assert model in label
        assert "local" not in label.lower()
