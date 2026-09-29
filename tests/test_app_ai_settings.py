"""
Tests for the session-only AI Settings controls in app.py.

app.py is a Streamlit script: it runs on import and cannot be imported
into a test process directly.  These tests install a fake ``streamlit``
module, execute the real app script against it, and inspect the module
globals it produced - so the wiring under test is the shipping wiring,
not a reimplementation of it.

Widget interaction is simulated through ``st.session_state``, which is
exactly how Streamlit hands a previous run's selection back to the next
one.
"""

import os
import sys
from unittest.mock import patch

import pytest

from ai_client import (
    DEFAULT_AI_PROVIDER,
    DEFAULT_GEMINI_MODEL,
    DEFAULT_GROQ_MODEL,
    DEFAULT_MODEL,
    DEFAULT_OPENROUTER_MODEL,
    SUPPORTED_AI_PROVIDERS,
    GeminiTextGenerator,
    GroqTextGenerator,
    OllamaTextGenerator,
    OpenRouterTextGenerator,
)


# ---------------------------------------------------------------------------
# Fake Streamlit
# ---------------------------------------------------------------------------

class StopTest(Exception):
    """Raised by the fake st.stop()."""


class _NullContext:
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class FakeStreamlit:
    """
    Enough of the Streamlit surface for app.py to run headless.

    Widgets resolve their return value from ``session_state`` when they
    carry a key, which is how a real Streamlit run receives the value
    the user picked on the previous run.
    """

    def __init__(self, session_state=None):
        self.session_state = dict(session_state or {})
        self.markdown_calls = []
        self.error_calls = []
        self.info_calls = []
        self.caption_calls = []
        self.expander_labels = []
        self.selectbox_calls = []
        self.text_input_calls = []

    # -- page / layout ---------------------------------------------------

    def set_page_config(self, **kwargs):
        pass

    class _Sidebar(_NullContext):
        def __init__(self, outer):
            self._outer = outer

    @property
    def sidebar(self):
        return self._Sidebar(self)

    def columns(self, spec, **kwargs):
        if isinstance(spec, int):
            count = spec
        else:
            count = len(spec)
        return [_NullContext() for _ in range(count)]

    def container(self, **kwargs):
        return _NullContext()

    def expander(self, label, expanded=True, **kwargs):
        self.expander_labels.append(label)
        return _NullContext()

    def spinner(self, label, **kwargs):
        return _NullContext()

    def divider(self):
        pass

    # -- output ----------------------------------------------------------

    def markdown(self, body, **kwargs):
        self.markdown_calls.append(body)

    def caption(self, body, **kwargs):
        self.caption_calls.append(body)

    def write(self, body, **kwargs):
        pass

    def header(self, body, **kwargs):
        pass

    def subheader(self, body, **kwargs):
        pass

    def info(self, body, **kwargs):
        self.info_calls.append(body)

    def error(self, body, **kwargs):
        self.error_calls.append(body)

    def warning(self, body, **kwargs):
        pass

    def success(self, body, **kwargs):
        pass

    def stop(self):
        raise StopTest()

    # -- widgets ---------------------------------------------------------

    def selectbox(self, label, options, index=0, key=None, **kwargs):
        self.selectbox_calls.append((label, list(options), key))

        if key is not None and key in self.session_state:
            value = self.session_state[key]
        else:
            value = list(options)[index]

        # Streamlit stores every keyed widget's value in session_state,
        # which is how the next run receives the user's selection.
        if key is not None:
            self.session_state[key] = value

        return value

    def text_input(self, label, value="", key=None, **kwargs):
        self.text_input_calls.append((label, key))

        if key is not None and key in self.session_state:
            resolved = self.session_state[key]
        else:
            resolved = value

        if key is not None:
            self.session_state[key] = resolved

        return resolved

    def text_area(self, label, **kwargs):
        return ""

    def file_uploader(self, label, **kwargs):
        return None

    def button(self, label, **kwargs):
        return False


# ---------------------------------------------------------------------------
# Running the real app script
# ---------------------------------------------------------------------------

@pytest.fixture
def run_app(monkeypatch):
    """
    Execute app.py against a fake Streamlit and return
    (module, fake_streamlit).

    ``env`` sets or removes environment variables; ``session`` seeds
    st.session_state exactly as a previous run would have left it.
    """
    import styles

    def _run(session=None, env=None):
        fake = FakeStreamlit(session)

        environment = dict(os.environ)
        for name, value in (env or {}).items():
            if value is None:
                environment.pop(name, None)
            else:
                environment[name] = value

        monkeypatch.setitem(sys.modules, "streamlit", fake)
        monkeypatch.setattr(styles, "apply_custom_styles", lambda: None)

        with patch.dict("os.environ", environment, clear=True):
            sys.modules.pop("app", None)
            try:
                import app as app_module
            finally:
                sys.modules.pop("app", None)

        return app_module, fake

    yield _run


# ---------------------------------------------------------------------------
# Defaults are unchanged
# ---------------------------------------------------------------------------

def test_default_provider_is_ollama_when_environment_is_silent(run_app):
    app_module, _fake = run_app(
        env={
            "AI_PROVIDER": None,
            "OLLAMA_MODEL": None,
            "GROQ_MODEL": None,
            "GEMINI_MODEL": None,
            "OPENROUTER_MODEL": None,
        },
    )

    assert app_module.ai_provider == "ollama"
    assert app_module.ai_provider == DEFAULT_AI_PROVIDER
    assert isinstance(app_module.text_generator, OllamaTextGenerator)
    assert app_module.text_generator.model == DEFAULT_MODEL


def test_ai_provider_environment_still_selects_the_provider(run_app):
    app_module, _fake = run_app(
        env={
            "AI_PROVIDER": "gemini",
            "GEMINI_API_KEY": "gemini-test",
            "GEMINI_MODEL": "env/gemini-model",
        },
    )

    assert app_module.ai_provider == "gemini"
    assert isinstance(app_module.text_generator, GeminiTextGenerator)
    assert app_module.text_generator.model == "env/gemini-model"


def test_no_interaction_leaves_the_environment_model_in_place(run_app):
    """The model box is seeded from the environment, not from a default."""
    app_module, _fake = run_app(
        env={
            "AI_PROVIDER": "openrouter",
            "OPENROUTER_API_KEY": "sk-or-test",
            "OPENROUTER_MODEL": "env/openrouter-model",
        },
    )

    assert app_module.text_generator.model == "env/openrouter-model"


def test_label_reports_the_effective_model(run_app):
    app_module, _fake = run_app(
        env={"AI_PROVIDER": "groq", "GROQ_API_KEY": "gsk-test"},
    )

    assert app_module.ai_provider_label == f"Groq ({DEFAULT_GROQ_MODEL})"


# ---------------------------------------------------------------------------
# Session selection
# ---------------------------------------------------------------------------

def test_session_provider_is_used(run_app):
    app_module, _fake = run_app(
        session={
            "ai_provider": "groq",
            "ai_model": "session/model",
            "ai_model_for_provider": "groq",
        },
        env={"AI_PROVIDER": "ollama", "GROQ_API_KEY": "gsk-test"},
    )

    assert app_module.ai_provider == "groq"
    assert isinstance(app_module.text_generator, GroqTextGenerator)


def test_session_provider_overrides_the_environment_provider(run_app):
    """UI selection outranks AI_PROVIDER."""
    app_module, _fake = run_app(
        session={
            "ai_provider": "openrouter",
            "ai_model": "session/model",
            "ai_model_for_provider": "openrouter",
        },
        env={"AI_PROVIDER": "ollama", "OPENROUTER_API_KEY": "sk-or-test"},
    )

    assert app_module.ai_provider == "openrouter"
    assert isinstance(app_module.text_generator, OpenRouterTextGenerator)


def test_session_model_is_passed_explicitly_and_beats_the_environment(run_app):
    """
    The UI model must reach the provider as an explicit model= argument,
    so it outranks GROQ_MODEL.
    """
    app_module, _fake = run_app(
        session={
            "ai_provider": "groq",
            "ai_model": "ui/chosen-model",
            "ai_model_for_provider": "groq",
        },
        env={
            "AI_PROVIDER": "groq",
            "GROQ_API_KEY": "gsk-test",
            "GROQ_MODEL": "env/groq-model",
        },
    )

    assert app_module.text_generator.model == "ui/chosen-model"
    assert app_module.ai_provider_label == "Groq (ui/chosen-model)"


@pytest.mark.parametrize("provider,api_key_env,default", [
    ("ollama", None, DEFAULT_MODEL),
    ("groq", "GROQ_API_KEY", DEFAULT_GROQ_MODEL),
    ("gemini", "GEMINI_API_KEY", DEFAULT_GEMINI_MODEL),
    ("openrouter", "OPENROUTER_API_KEY", DEFAULT_OPENROUTER_MODEL),
])
def test_every_provider_accepts_a_session_model(
    provider, api_key_env, default, run_app
):
    app_module, _fake = run_app(
        session={
            "ai_provider": provider,
            "ai_model": "ui/model",
            "ai_model_for_provider": provider,
        },
        env={
            "AI_PROVIDER": "ollama",
            api_key_env: "test-key" if api_key_env else None,
        },
    )

    assert app_module.ai_provider == provider
    assert app_module.text_generator.model == "ui/model"
    assert default != "ui/model"


# ---------------------------------------------------------------------------
# Provider and model stay in sync
# ---------------------------------------------------------------------------

def test_changing_provider_reseeds_the_model_field(run_app):
    """
    The OpenRouter -> Groq case: a model name from one provider must not
    survive the switch.
    """
    app_module, fake = run_app(
        session={
            "ai_provider": "groq",
            "ai_model": "meta-llama/llama-3.3-70b-instruct",
            "ai_model_for_provider": "openrouter",
        },
        env={
            "AI_PROVIDER": "ollama",
            "GROQ_API_KEY": "gsk-test",
            "OPENROUTER_API_KEY": "sk-or-test",
        },
    )

    assert fake.session_state["ai_model"] == DEFAULT_GROQ_MODEL
    assert app_module.text_generator.model == DEFAULT_GROQ_MODEL


def test_changing_provider_prefers_that_providers_environment_model(run_app):
    app_module, fake = run_app(
        session={
            "ai_provider": "gemini",
            "ai_model": DEFAULT_GROQ_MODEL,
            "ai_model_for_provider": "groq",
        },
        env={
            "AI_PROVIDER": "ollama",
            "GEMINI_API_KEY": "gemini-test",
            "GEMINI_MODEL": "env/gemini-model",
        },
    )

    assert fake.session_state["ai_model"] == "env/gemini-model"
    assert app_module.text_generator.model == "env/gemini-model"


def test_changing_model_preserves_the_provider(run_app):
    app_module, fake = run_app(
        session={
            "ai_provider": "gemini",
            "ai_model": "my/own-model",
            "ai_model_for_provider": "gemini",
        },
        env={
            "AI_PROVIDER": "ollama",
            "GEMINI_API_KEY": "gemini-test",
            "GEMINI_MODEL": "env/gemini-model",
        },
    )

    assert fake.session_state["ai_provider"] == "gemini"
    assert fake.session_state["ai_model_for_provider"] == "gemini"
    assert fake.session_state["ai_model"] == "my/own-model"
    assert app_module.ai_provider == "gemini"
    assert app_module.text_generator.model == "my/own-model"


def test_first_run_seeds_both_session_fields(run_app):
    _app_module, fake = run_app(
        env={
            "AI_PROVIDER": "openrouter",
            "OPENROUTER_API_KEY": "sk-or-test",
        },
    )

    assert fake.session_state["ai_provider"] == "openrouter"
    assert fake.session_state["ai_model_for_provider"] == "openrouter"
    assert fake.session_state["ai_model"] == DEFAULT_OPENROUTER_MODEL


def test_ai_settings_appears_in_the_sidebar(run_app):
    _app_module, fake = run_app(env={"AI_PROVIDER": "ollama"})

    assert "AI Settings" in fake.expander_labels
    assert any(
        label == "AI Provider" for label, _o, _k in fake.selectbox_calls
    )
    assert any(label == "Model" for label, _k in fake.text_input_calls)


def test_api_keys_are_never_asked_for_in_the_ui(run_app):
    """Only Provider and Model belong in the UI; keys stay in the env."""
    _app_module, fake = run_app(
        env={
            "AI_PROVIDER": "groq",
            "GROQ_API_KEY": "sk-super-secret-value",
        },
    )

    asked = [label for label, _o, _k in fake.selectbox_calls]
    asked += [label for label, _k in fake.text_input_calls]

    assert "API Key" not in asked
    assert not any("secret" in str(body) for body in fake.caption_calls)
    assert not any(
        "sk-super-secret-value" in str(body) for body in fake.markdown_calls
    )


# ---------------------------------------------------------------------------
# Invalid provider handling
# ---------------------------------------------------------------------------

def test_invalid_environment_provider_does_not_abort_the_app(run_app):
    app_module, fake = run_app(env={"AI_PROVIDER": "not-a-provider"})

    assert app_module.ai_provider == DEFAULT_AI_PROVIDER
    assert isinstance(app_module.text_generator, OllamaTextGenerator)
    assert any("not-a-provider" in str(body) for body in fake.error_calls)


def test_invalid_environment_provider_still_renders_the_page(run_app):
    """The point of the guard: the analysis UI must still be usable."""
    _app_module, fake = run_app(env={"AI_PROVIDER": "not-a-provider"})

    assert fake.info_calls, "the pre-analysis dashboard placeholder is missing"
    assert any("### Start Your Resume Analysis" in str(body)
               for body in fake.markdown_calls)


def test_invalid_provider_still_falls_back_to_defaults_for_the_model(run_app):
    _app_module, fake = run_app(
        env={"AI_PROVIDER": "not-a-provider", "OLLAMA_MODEL": None},
    )

    assert fake.session_state["ai_model"] == DEFAULT_MODEL


# ---------------------------------------------------------------------------
# _build_generator, tested directly
# ---------------------------------------------------------------------------

def test_build_generator_rejects_an_invalid_provider_without_raising():
    import app as app_module

    generator, error = app_module._build_generator("nope", "any/model")

    assert generator is None
    assert "nope" in error


def test_build_generator_falls_back_when_the_model_is_blank():
    import app as app_module

    generator, error = app_module._build_generator("ollama", "   ")

    assert error is None
    assert generator.model == DEFAULT_MODEL


def test_build_generator_strips_the_model():
    import app as app_module

    generator, error = app_module._build_generator("ollama", "  m  ")

    assert error is None
    assert generator.model == "m"


def test_effective_model_for_covers_every_provider():
    import app as app_module

    for provider in SUPPORTED_AI_PROVIDERS:
        assert app_module._effective_model_for(provider)


# ---------------------------------------------------------------------------
# The rewrite flow still receives the session's generator
# ---------------------------------------------------------------------------

def test_rewrite_flow_uses_the_session_generator(run_app):
    app_module, _fake = run_app(
        session={
            "ai_provider": "openrouter",
            "ai_model": "ui/rewrite-model",
            "ai_model_for_provider": "openrouter",
        },
        env={"AI_PROVIDER": "ollama", "OPENROUTER_API_KEY": "sk-or-test"},
    )

    provider = app_module.OllamaProvider(app_module.text_generator)

    assert provider.generator is app_module.text_generator
    assert provider.generator.model == "ui/rewrite-model"
