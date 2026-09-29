"""
A Streamlit script that renders the builder against a provider that fails.

Same shape as ``builder_ui_fixture``, but every call raises.  This is the
state a user is in when Ollama is not running or a cloud key is refused,
and the one thing that matters there is that the interview still
advances on the written question.
"""

import streamlit as st

from ats.builder import next_question
from ui_builder import render_builder


class BrokenGenerator:
    model = "broken-model"

    def generate(self, prompt: str) -> str:
        raise RuntimeError("provider is down")


render_builder(BrokenGenerator())

session = st.session_state["builder_session"]
upcoming = next_question(session)

st.text(f"FIELD={upcoming.question.field_path if upcoming else ''}")
