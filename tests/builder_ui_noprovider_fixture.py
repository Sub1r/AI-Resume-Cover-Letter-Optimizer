"""
A Streamlit script that renders the builder with no AI provider at all.

This is the case the app has to survive: ``_build_generator`` returns
None when the selected provider cannot be resolved, the builder branch
runs anyway, and the interview has to be completable on the written
questions alone.
"""

import streamlit as st

from ats.builder import next_question
from ui_builder import render_builder

# Deliberately None.  There is no generator to construct here, which is
# the point - the app hands render_builder whatever it has.
render_builder(None)

session = st.session_state["builder_session"]
upcoming = next_question(session)

st.text(f"FIELD={upcoming.question.field_path if upcoming else ''}")
st.text(f"COMPLETE={session.complete}")
