"""
A Streamlit script that renders the builder against a fake AI provider.

Driven by ``tests/test_builder_ui.py`` through ``AppTest.from_file``.
Streamlit's test harness re-executes a script from source in a fresh
module, so globals cannot be injected - which is why this is a real file
rather than a function handed to ``AppTest.from_function``.

The fake generator counts its calls in ``session_state`` rather than in a
module global, because the script is re-executed on every rerun and a
module counter would reset each time.  What the test cares about is
whether the *UI* re-asks, and only session state survives a rerun.
"""

import streamlit as st

from ats.builder import (
    mark_question_asked,
    next_question,
    start_session,
    update_completion,
)
from ats.builder.questions import BUILDER_QUESTIONS
from ui_builder import render_builder

_CALLS_KEY = "fixture_generator_calls"


class FixtureGenerator:
    """Always returns usable wording, and counts what it was asked for."""

    model = "fixture-model"

    def generate(self, prompt: str) -> str:
        st.session_state[_CALLS_KEY] = (
            st.session_state.get(_CALLS_KEY, 0) + 1
        )

        return "Could you tell me a bit more about that?"


st.session_state.setdefault(_CALLS_KEY, 0)

# ``fixture_break_experience`` exists so a test can reach the state the
# interview can no longer produce on its own: every question answered,
# but the profile claiming work experience with no entry behind it.
# Nothing in the question script can get there - the experience section's
# yes/no question forces an entry - so it has to be arranged directly.
# Applied before the UI is drawn, because the point is for the UI to see
# the broken state and respond to it.
if st.session_state.get("fixture_break_experience"):
    broken = st.session_state.get("builder_session")

    if broken is None:
        broken = start_session()
        st.session_state["builder_session"] = broken

    broken.profile.has_experience = True
    broken.profile.experiences.clear()

    # The questions have to be marked asked too, or reopening the gate
    # simply starts the experience section again - which is the whole
    # point of the button, and not the state under test.
    for question in BUILDER_QUESTIONS:
        if question.field_path.startswith("experiences."):
            mark_question_asked(broken, question.field_path)

    update_completion(broken)

render_builder(FixtureGenerator())

session = st.session_state["builder_session"]
upcoming = next_question(session)

# Exposed so the test can tell which question is on screen.  The field
# path, not the wording, because several sections reuse field names.
st.text(f"FIELD={upcoming.question.field_path if upcoming else ''}")
st.text(f"KIND={upcoming.question.value_kind if upcoming else ''}")
