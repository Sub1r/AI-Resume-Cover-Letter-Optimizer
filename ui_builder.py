"""The builder interview, drawn.

This is the first Streamlit surface for the resume builder, and it is
deliberately thin.  Every decision about *what* to ask and *where the
answer goes* already belongs to ``ats.builder.flow`` and
``ats.builder.answers``; this module decides only how to draw a question,
how to read a widget, and what to show when the profile is ready.  If a
rule about the interview is being implemented here, it is in the wrong
file.

Three things follow from that, and they are the reason this file looks
the way it does.

**The loop is Streamlit's own.**  There is no state machine, no step
counter, and no navigation.  Every widget interaction re-runs the script,
and each run asks ``next_question`` what to do next.  Streamlit is the
loop; the session is the only state.

**The AI is called once per question, not once per rerun.**  Streamlit
re-runs on every keystroke, so calling ``Interviewer.ask`` inline would
send the same question to the provider dozens of times and make the
wording flicker while the candidate types.  The result is cached in
session_state by field path, so a question costs one call however many
times the page re-renders.

**Nothing here writes a fact.**  The only write path is
``submit_answer``, called with a raw string or a real bool.  A yes/no
question is drawn as a radio and submitted as ``True``/``False`` - never
as a string, and never by inspecting what the candidate typed, because
"working out that 'yeah' means yes" is exactly the interpretation this
whole builder refuses to perform.

Two states need naming, because both are real and neither is a bug to
paper over.  A skipped *required* question stays pending by design
(``flow._stays_pending``), so the same question is redrawn; the candidate
is told it is required instead of being quietly walked past.  And the flow
can run out of questions while the profile is still incomplete - a
candidate who said they have experience but skipped every field, or
finished one job when they meant to list three.  ``next_question`` returns
None there, and this module shows the missing-fields checklist plus the
buttons that open the section again, rather than pretending the interview
is over.
"""

from __future__ import annotations

from typing import Callable

import streamlit as st
from ai_client import TextGenerator
from ats.builder import (
    BuilderSession,
    InterviewResult,
    Interviewer,
    NextQuestion,
    deserialize_session,
    next_question,
    render_resume_html,
    render_resume_pdf,
    render_resume_sections,
    render_resume_text,
    serialize_session,
    start_session,
    submit_answer,
    update_completion,
)
from ats.builder.completeness import profile_missing_fields
from ats.builder.interviewer import CONTEXT_TURNS
from ats.builder.questions import (
    BOOL,
    LINES,
    MULTI,
    BUILDER_QUESTIONS,
    BuilderQuestion,
)

# Session-state keys.  Named in one place so the interview's whole
# footprint in Streamlit's state is readable in one glance.
SESSION_KEY = "builder_session"
WORDING_KEY = "builder_wording"
ROUND_KEY = "builder_round"
NOTICE_KEY = "builder_notice"

# The repeatable sections, in the order the "add another" controls appear.
# A label for the button and the field-path prefix that identifies the
# section - the same two-segment shape every path in BUILDER_QUESTIONS has.
# The prefix is read off the path rather than from BuilderQuestion.section,
# because section there is the interview's label ("experience") and this
# needs the profile's key ("experiences").  Reading the prefix is not
# parsing: it is a split, and it is how a caller locates the section a
# path belongs to without the builder growing a path grammar.
_REPEATABLE_CONTROLS = (
    ("experiences", "Add another job"),
    ("education", "Add another qualification"),
    ("projects", "Add another project"),
    ("certifications", "Add another certification"),
)

# The experience gate, spelled out because it is the one control that is
# not "add another": answering it "no" skipped the whole section, and
# nothing else in the flow offers a way back into it.
_EXPERIENCE_GATE = "has_experience"

_YES_NO = ("Yes", "No")

# The widget's label is the question, and the question is already on screen
# a line above the widget.  Named once so the value is greppable and so
# every widget in the interview is hidden the same way - a keyword in
# three places is three chances to spell it differently.
_HIDDEN_LABEL = "collapsed"

# The height of the live preview, in pixels.
#
# This is the one number that used to decide the height of the whole
# workspace, because the preview pane is the tallest of the three and the
# frame takes the height of its tallest child.  At 1400 the document was
# given more room than it could use - an empty profile renders to about
# 80px, so question one was 1300px of grey - and the page grew to 1562px
# against a 1105px viewport, meaning a candidate scrolled to answer the
# first question.
#
# The value is now a workspace decision rather than a document decision: it
# is tall enough to show most of a page of a finished resume at a glance,
# and the frame scrolls inside it for the rest, so the interview beside it
# stays on screen.  The renderer's own ``.resume`` rules are untouched, and
# the preview is re-rendered from the profile on every run exactly as
# before - only the box it is drawn in is smaller.
_PREVIEW_HEIGHT = 560

# The workspace frame.  One container around the whole screen, so the
# stylesheet has a single element to scope every Builder rule to - the
# optimizer draws through the same global theme and must not be reached.
BUILDER_KEY = "resumeai-builder"

# The three panes of the workspace, as relative widths: a narrow rail, the
# interview, and the document.  ``vertical_alignment`` matters because the
# rails are short and the interview is tall; without it Streamlit centres
# each pane in the row and the navigation floats halfway down the page.
#
# The document is given the largest share because it is the one pane whose
# content has a natural width: the renderer draws the resume into a box
# capped at 760px, and inside the 456px frame the interview column used to
# get, that cap could never bind and the resume came out as a 438px column
# of text.  The rail and the interview give up a little width to it, which
# the interview can afford - a 390px form is a comfortable one, and its
# controls are a 2x2 grid rather than a row of four.
_COLUMN_SPEC = [0.6, 1.5, 2.1]

# Keys for the three panes.  Named so the stylesheet can target a panel
# without reaching for a heading or a position, and so a reader can see the
# whole layout in one glance.
NAV_KEY = "resumeai-nav"
INTERVIEW_KEY = "resumeai-interview"
PREVIEW_KEY = "resumeai-preview"

# Keys for the two navigation labels.  Containers rather than markup inside
# a markdown body, because ``st.markdown`` escapes its HTML: a ``<div>``
# written there arrives as visible angle brackets.  A keyed container is
# the same handle the panes use, so the stylesheet reaches both without
# ever being handed raw HTML.
NAV_LINK_KEYS = {
    "Build Resume": "resumeai-nav-build",
    "Optimize Resume": "resumeai-nav-optimize",
}

# Keys for the three parts of the question, and for the grid of section
# controls underneath it.
#
# These exist for the same reason the nav labels do, and for one more: a
# bare ``em`` or ``strong`` is not a handle.  The stylesheet that gives the
# question its hierarchy once targeted ``h3 em`` and ``h3 strong``, and
# matched nothing - ``st.markdown`` emits ``<p><em>`` and
# ``<p><strong>``, so the eyebrow drew as plain 16px body text and the
# question as 16px semi-bold, while the field name it drew underneath as a
# 28px ``st.subheader`` was the largest thing on the screen.  A keyed
# container is something the stylesheet can be certain about, so the
# hierarchy is hung off these rather than off a tag name.
EYEBROW_KEY = "resumeai-eyebrow"
QUESTION_KEY = "resumeai-question"
REQUIRED_KEY = "resumeai-required"
CONTROLS_KEY = "resumeai-controls"

# Keys for the two parts of the conversation that is drawn above the live
# question: who is asking, and what the candidate has said so far.
#
# Same handle-not-tag-name reasoning as the three above.  The identity is a
# keyed container rather than markup in the pane's markdown body for the
# reason ``NAV_LINK_KEYS`` gives - ``st.markdown`` escapes its HTML, so a
# div written there arrives as visible angle brackets - and the transcript
# needs one for the other reason: it is a bounded, scrollable region with
# its own bubbles, which cannot be told apart from the question's own
# paragraphs by anything except a class of its own.
IDENTITY_KEY = "resumeai-identity"
TRANSCRIPT_KEY = "resumeai-transcript"

# The section controls as rows, left to right.
#
# A single row of four was the wrong shape for the pane: at 361px of inner
# width it handed each label a 78px column, and ``use_container_width``
# removed the only thing that would have stopped the text wrapping - so
# "Add another qualification" drew as a 275px tall button wrapping over
# twelve lines, and the four of them pushed the real controls off the
# bottom of the panel.  Two columns gives each label room to sit on one or
# two lines at full width.  The order the controls appear in is unchanged.
_CONTROLS_PER_ROW = 2


# ---------------------------------------------------------------------------
# Session wiring
# ---------------------------------------------------------------------------


def _session() -> BuilderSession:
    """
    The session, starting one on first use.

    Kept in session_state so it survives the rerun after every answer.  A
    new session is created on demand rather than eagerly, so returning to
    the builder mid-interview resumes exactly where it was.
    """
    existing = st.session_state.get(SESSION_KEY)

    if isinstance(existing, BuilderSession):
        return existing

    session = start_session()
    st.session_state[SESSION_KEY] = session

    return session


def _round_for(section: str) -> int:
    """
    How many times *section* has been opened this interview.

    Exists for one problem: Streamlit keeps a widget's value under its
    key, so a second job's first question would inherit the first job's
    answer to the same question.  Bumping the round on each new entry
    gives every attempt its own key, so each field starts empty and the
    candidate can see what has already been recorded.
    """
    rounds = st.session_state.get(ROUND_KEY)

    if not isinstance(rounds, dict):
        rounds = {}
        st.session_state[ROUND_KEY] = rounds

    return rounds.get(section, 0)


def _bump_round(section: str) -> None:
    rounds = st.session_state.setdefault(ROUND_KEY, {})
    rounds[section] = rounds.get(section, 0) + 1


def _answer_key(field_path: str) -> str:
    """
    The widget key for one answer.

    Keyed by section, round and path, which is unique per attempt and
    reused when the same field is legitimately asked again - a candidate
    who skipped a required field and is asked it a second time should see
    their own previous text, not an empty box.
    """
    section = field_path.split(".", 1)[0]

    return f"builder_answer::{section}::{_round_for(section)}::{field_path}"


def _notice() -> str | None:
    """
    Take the flash message left by the previous run, clearing it.

    The message is stored rather than drawn directly because the handler
    that produces it ends in ``st.rerun()``: anything written to the page
    before that rerun would be thrown away with the rest of the run.
    """
    message = st.session_state.get(NOTICE_KEY)
    st.session_state[NOTICE_KEY] = None

    return message if isinstance(message, str) else None


def _set_notice(message: str) -> None:
    st.session_state[NOTICE_KEY] = message


# ---------------------------------------------------------------------------
# Section controls
# ---------------------------------------------------------------------------


def _reopen_section(session: BuilderSession, section: str) -> None:
    """
    Send the interview back into a repeatable section for a new entry.

    Two changes, and both are unavoidable.  ``current_entry`` is cleared
    so ``flow.begin_entry`` creates a new entry instead of handing back
    the one just finished, and the section's questions are un-marked so
    they are asked again for that new entry.

    The entry itself is not created here.  ``CandidateProfile.add_*`` is
    deliberately explicit, and ``flow.begin_entry`` is the one place that
    decides an entry exists - so this only reopens the door, and the entry
    appears when the candidate's first answer for it arrives.
    """
    session.current_entry = None

    for question in BUILDER_QUESTIONS:
        if question.field_path.split(".", 1)[0] == section:
            session.asked.discard(question.field_path)

    _bump_round(section)
    update_completion(session)


def _reopen_experience_gate(session: BuilderSession) -> None:
    """
    Put the work-experience question back.

    Answering "no" filters the whole experience block out of
    ``next_question`` and marks the gate asked, so a candidate who
    changes their mind would otherwise have no way to say so.

    Clearing it from ``asked`` is only half of that.  The profile still
    holds the old answer, and ``profile_missing_fields`` reads a "no" as
    a finished answer - so completeness would stay satisfied and the page
    would go on showing the finished resume instead of the question.  The
    gate is reset to None for the same reason it starts as None: None is
    this profile's own record of "not decided yet", and that is exactly
    the state the candidate has put it back into.

    This is the one place the UI writes to the profile outside
    ``submit_answer``, and it is not an exception to the rule that the
    application does not interpret.  Nothing here is read off the
    candidate's words; a value they gave earlier is being withdrawn
    because they clicked a button saying so.
    """
    session.asked.discard(_EXPERIENCE_GATE)
    session.profile.has_experience = None
    update_completion(session)


# ---------------------------------------------------------------------------
# The conversation above the question
# ---------------------------------------------------------------------------
#
# The centre pane reads as a conversation: who is asking, what the candidate
# has already said, and then the question they are being asked now.  The
# history is not a new record - it is ``session.transcript``, which the flow
# has been writing all along for exactly this purpose - read back and drawn.
# Nothing here appends to it, and there is no second copy anywhere.
#
# The transcript holds *user* turns only, and that is a property the rest of
# the package deliberately enforces rather than an oversight: a turn records
# what was said, and the only thing this package writes to it is the
# candidate's own words.  So the history below is one-sided on purpose.
# Reconstructing which question produced which answer would mean either
# re-deriving the ask order - which is ``flow``'s job, not this pane's - or
# keeping a second ordered record, and neither is worth a list of strings.
# The question being asked now is drawn separately, in its own keyed block,
# so the live question never has to be told apart from the history.


def _history_body(content: str) -> str:
    """
    How one recorded turn is shown.

    A pure mapping from what the transcript holds to what the pane draws,
    and nothing else.  It takes a string, it returns a string, and it does
    not touch the session - the record of what was said is not the record of
    how it is displayed, and this function is the whole of the difference
    between them.

    Three cases are not verbatim:

    * A yes/no answer is recorded as ``str(bool)`` - ``apply_answer`` hands
      ``record_user_answer`` whatever the candidate gave, and a bool stringifies
      - so it comes back as ``"True"`` or ``"False"``.  A chat bubble
      reading "True" is not a conversation, so it is shown as the answer
      the candidate actually gave.
    * A skipped or declined answer is recorded as an empty string, and an
      empty bubble would read as a rendering fault.  It is shown as the
      fact it is: the question was put and deliberately not answered.
    * Everything else is returned exactly as typed, newlines included.  The
      stylesheet pairs ``pre-wrap`` with this, so a multi-line answer keeps
      the candidate's own line breaks instead of collapsing into one run of
      text.

    The bool mapping is a display decision made without the question's
    declared kind, because the transcript does not carry it.  A candidate
    who typed the literal word "True" into a text question is therefore
    shown "Yes".  Nothing is lost and nothing is written - the transcript
    still holds exactly what they said - but the pane is choosing to read
    a bare bool string as the answer it came from.
    """
    if content == "True":
        return "Yes"

    if content == "False":
        return "No"

    if content == "":
        return "Skipped"

    return content


def _draw_conversation(session: BuilderSession) -> None:
    """
    Draw who is asking, and what has been said so far.

    A reader.  Every line of the interview's behaviour is in ``flow`` and
    ``answers``; this opens no question, collects no answer, and writes to
    nothing.  That is what makes the pane free to be reshaped: there is no
    behaviour here for a layout to break.

    Two things are drawn, in this order.

    The identity is always there.  It is two lines of text and nothing else
    - no avatar, no image, no markup - because ``st.markdown`` escapes its
    HTML and this module never passes raw HTML to Streamlit.  A keyed
    container is the same handle the panes and the nav labels use, and it
    is enough for the stylesheet to make the name read as a presence.

    The history is drawn only when there is any.  Question one is the first
    turn of every interview, so an empty container would put a hollow box
    above the question for the most common state there is.

    How much is drawn is ``CONTEXT_TURNS`` - four - read from
    ``ats.builder.interviewer`` rather than declared here.  That is the same
    number the model is given as recent conversation when it rewords the
    next question, so what the candidate can see and what the assistant can
    hear are the same window, and a second constant could only drift from
    it.  Older turns are counted in one line rather than drawn: a
    33-question interview would otherwise push the pane to three times the
    height of the resume beside it.
    """
    with st.container(key=IDENTITY_KEY):
        st.markdown("**ResumeAI**")
        st.caption("Resume assistant")

    turns = session.transcript

    if not turns:
        return

    hidden = len(turns) - CONTEXT_TURNS

    if hidden > 0:
        st.caption(f"{hidden} earlier turn(s)")

    with st.container(key=TRANSCRIPT_KEY):
        for turn in turns[-CONTEXT_TURNS:]:
            st.markdown(_history_body(turn["content"]))


# ---------------------------------------------------------------------------
# Question rendering
# ---------------------------------------------------------------------------


def _wording(
    interviewer: Interviewer,
    question: BuilderQuestion,
    session: BuilderSession,
) -> InterviewResult:
    """
    The question as the candidate should read it, asked for at most once.

    Cached by field path in session_state.  Streamlit re-runs the script
    on every keystroke in the answer box, and an inline call would send
    the provider the same prompt on each one - and would let the wording
    change under the cursor, mid-answer.

    A failure is cached too.  Otherwise a provider that is down would be
    retried on every rerun, and the candidate would watch a spinner for a
    question that is already known to fall back to the written wording.
    """
    cached = st.session_state.get(WORDING_KEY)

    if not isinstance(cached, dict):
        cached = {}
        st.session_state[WORDING_KEY] = cached

    if question.field_path in cached:
        return cached[question.field_path]

    result = interviewer.ask(question, session)
    cached[question.field_path] = result

    return result


def _draw_answer_input(question) -> object:
    """
    Draw the widget that matches the question's declared value kind.

    The kind is read from the question rather than guessed from the path,
    so a new question is wired up correctly by adding it to
    ``BUILDER_QUESTIONS`` and nothing else.  This is a rendering
    decision, not an interpretation: the widget collects, and
    ``answers`` still decides what the collected text means.

    The label is the question's own text, kept on the widget - that is
    what associates the answer with the question for a screen reader -
    but not shown.  It was previously drawn visibly *underneath* the
    wording the candidate was reading, so the same question appeared
    twice on the panel.  ``label_visibility`` is Streamlit's own way of
    saying that: the label stays in the element and in the DOM, and the
    browser is told not to render it.
    """
    key = _answer_key(question.field_path)
    label = question.question
    hidden = dict(label_visibility=_HIDDEN_LABEL)

    if question.value_kind == BOOL:
        choice = st.radio(
            label,
            options=list(_YES_NO),
            index=None,
            key=key,
            **hidden,
        )

        if choice is None:
            return None

        return choice == _YES_NO[0]

    if question.value_kind == LINES:
        return st.text_area(
            label,
            height=180,
            key=key,
            placeholder=(
                "One accomplishment per line.\n"
                "Example:\n"
                "Cut API response time by 40% by adding a cache layer\n"
                "Led the migration of 12 services to the new platform"
            ),
            help=(
                "One per line, and each line stays exactly as you type it."
            ),
            **hidden,
        )

    if question.value_kind == MULTI:
        return st.text_input(
            label,
            key=key,
            placeholder="Python, PostgreSQL, FastAPI",
            help="Separate each one with a comma.",
            **hidden,
        )

    return st.text_input(label, key=key, **hidden)


def _submit_turn(
    session: BuilderSession,
    question: BuilderQuestion,
    answer: object,
) -> None:
    """
    Hand one turn to the flow, then report what the flow decided.

    The only place in this module that touches the profile's data, and it
    does so exclusively through ``submit_answer``.  A yes/no question
    whose radio is untouched arrives as None and is refused here rather
    than passed on: ``None`` is not a bool, and inventing one would be the
    application deciding what the candidate did not say.

    An empty answer to a *required* question is a different matter, and it
    is deliberately not refused.  ``flow._stays_pending`` owns that
    decision, and it is subtler than a bare "required" test: declining
    the first question of a repeatable section that has not been started
    means declining the whole section, and the flow accepts that and
    moves on.  Refusing it here would override the flow, make that branch
    unreachable, and strand a candidate who said they have work
    experience but wants to skip it - on the first question of the
    section, for ever, with no way past it.

    So the answer is submitted either way, and the flow's own outcome is
    read back: if ``next_question`` offers the same field again, the
    question stayed pending and the candidate is told why.  The notice
    reports what happened; it is not a rule of its own.
    """
    if question.value_kind == BOOL and not isinstance(answer, bool):
        _set_notice("Choose Yes or No to answer this one.")
        st.rerun()

    submit_answer(session, question, answer)

    following = next_question(session)

    if (
        following is not None
        and following.question.field_path == question.field_path
    ):
        _set_notice("This one is needed before the resume can be built.")

    st.rerun()


# ---------------------------------------------------------------------------
# Result
# ---------------------------------------------------------------------------


def _draw_preview(session: BuilderSession) -> None:
    """
    The resume as it currently stands, beside the question that is filling
    it in.

    Rendered from the profile through the same projection the tests cover,
    so what is previewed is what is downloaded - there is deliberately no
    second representation of the resume anywhere in this module.

    It draws on every run, including the first.  An empty profile renders
    to a header and nothing else rather than failing, so a candidate can
    watch their answer appear in the document instead of being asked to
    imagine it and then discovering the result at the very end.

    Nothing is cached here.  The profile is the only source, Streamlit
    re-runs the whole script on every interaction, and ``submit_answer``
    mutates that profile in place - so re-rendering is what keeps the two
    panes in step, and a cache would be the one thing that could let them
    drift apart.

    The HTML goes into a sandboxed iframe rather than into the page: it
    carries its own stylesheet, and injecting that into the app's DOM would
    let a resume's CSS restyle the surrounding application.
    """
    profile = session.profile

    st.markdown("### Your resume")

    if profile.target_role:
        st.caption(f"Built for: {profile.target_role}")

    sections = render_resume_sections(profile)
    html = render_resume_html(sections)

    st.iframe(html, width="stretch", height=_PREVIEW_HEIGHT)

    return sections, html


def _draw_downloads(sections, html: str) -> None:
    """
    Let the candidate take the finished resume away.

    Offered only once the profile is complete, because before that there is
    nothing to hand over - a PDF of half a resume is a worse outcome than a
    visible empty preview and a question still to answer.  The preview
    itself is not gated this way; see ``_draw_preview``.
    """
    st.download_button(
        "Download resume (PDF)",
        data=render_resume_pdf(sections),
        file_name="resume.pdf",
        mime="application/pdf",
        use_container_width=True,
    )

    st.download_button(
        "Download resume (HTML)",
        data=html,
        file_name="resume.html",
        mime="text/html",
        use_container_width=True,
    )


def _draw_summary(session: BuilderSession) -> None:
    """
    What has been recorded so far.

    Read back from the profile rather than from the transcript, so it
    shows the values that will actually be rendered - including the ones
    a declined question never wrote.  It is also the only place the
    candidate can check a fact before it reaches a PDF.
    """
    profile = session.profile
    contact = profile.contact

    rows = [
        ("Name", contact.full_name),
        ("Email", contact.email),
        ("Target role", profile.target_role),
        ("Jobs", len(profile.experiences)),
        ("Qualifications", len(profile.education)),
        ("Projects", len(profile.projects)),
        ("Certifications", len(profile.certifications)),
    ]

    for label, value in rows:
        shown = value if value not in ("", None) else "—"
        st.markdown(f"- **{label}:** {shown}")


def _section_controls(session: BuilderSession) -> None:
    """
    The buttons that let a candidate go back for more of something.

    Shown throughout the interview, not only when the flow runs dry.
    Nothing in the question script asks "and then a second job?", so
    without these the interview would end after exactly one of each -
    which is a plausible-looking resume that is quietly wrong.

    The four "add another" buttons are a 2x2 grid rather than a row of
    four, because the pane is not wide enough for a row: four equal
    columns of a 361px pane are 78px each, and a label like "Add another
    qualification" wraps over twelve lines and draws a 275px tall button.
    The grid gives each label a column of about 180px, which fits it on one
    or two lines.

    The two controls below the grid stay below it, in the interview pane
    and in the same order.  They are not in the rail, and this change did
    not move them there: the button a candidate reaches for has to be in
    the same place between one release and the next.
    """
    with st.container(key=CONTROLS_KEY):
        for start in range(0, len(_REPEATABLE_CONTROLS), _CONTROLS_PER_ROW):
            row = _REPEATABLE_CONTROLS[start:start + _CONTROLS_PER_ROW]
            columns = st.columns(len(row))

            for column, (section, label) in zip(columns, row):
                if column.button(label, use_container_width=True):
                    _reopen_section(session, section)
                    st.rerun()

    if st.button("Change my answer about work experience"):
        _reopen_experience_gate(session)
        st.rerun()

    if st.button("Start over", use_container_width=False):
        st.session_state[SESSION_KEY] = start_session()
        st.session_state[ROUND_KEY] = {}
        st.session_state[WORDING_KEY] = {}
        st.rerun()

    _draw_edit_and_remove_controls(session)


def _format_entry_label(section: str, entry) -> str:
    if section == "experiences":
        parts = [entry.company, entry.role]
    elif section == "education":
        parts = [entry.institution, entry.degree]
    else:
        parts = [entry.name]

    label = " — ".join(part for part in parts if part)
    return label or "Untitled entry"


def _reopen_field(session: BuilderSession, field_path: str) -> None:
    session.asked.discard(field_path)
    section = field_path.split(".", 1)[0]
    _bump_round(section)

    cached = st.session_state.get(WORDING_KEY)
    if isinstance(cached, dict):
        cached.pop(field_path, None)

    update_completion(session)


def _remove_entry(session: BuilderSession, section: str, index: int) -> None:
    entries = getattr(session.profile, section)
    if 0 <= index < len(entries):
        removed = entries.pop(index)
        if session.current_entry is removed:
            session.current_entry = None
        update_completion(session)


def _draw_edit_and_remove_controls(session: BuilderSession) -> None:
    """Allow re-answering previously answered top-level fields or removing entries."""
    repeatable_sections = {sec for sec, _label in _REPEATABLE_CONTROLS}
    answered_fields = [
        question
        for question in BUILDER_QUESTIONS
        if question.field_path.split(".", 1)[0] not in repeatable_sections
        and question.field_path != _EXPERIENCE_GATE
        and question.field_path in session.asked
    ]
    has_entries = any(
        bool(getattr(session.profile, sec))
        for sec, _label in _REPEATABLE_CONTROLS
    )

    with st.expander("Edit answers or remove entries", expanded=False):
        if not answered_fields and not has_entries:
            st.caption("No answered fields or entries to edit yet.")
            return

        if answered_fields:
            field_labels = {
                question.field_path: (
                    f"{question.section.replace('_', ' ').title()}: "
                    f"{question.field_path.split('.', 1)[-1].replace('_', ' ').title()}"
                )
                for question in answered_fields
            }
            selected_path = st.selectbox(
                "Answered field",
                options=[question.field_path for question in answered_fields],
                format_func=lambda path: field_labels[path],
                key="builder_edit_field_select",
            )
            if st.button(
                "Re-answer selected field",
                key="builder_reanswer_field",
                use_container_width=True,
            ):
                _reopen_field(session, selected_path)
                st.rerun()

        for section, _add_label in _REPEATABLE_CONTROLS:
            entries = getattr(session.profile, section)
            if not entries:
                continue

            st.markdown(f"**{section.title()}**")
            for index, entry in enumerate(entries):
                label_col, btn_col = st.columns([3, 1])
                label_col.write(_format_entry_label(section, entry))
                if btn_col.button(
                    "Remove",
                    key=f"builder_remove::{section}::{index}",
                    use_container_width=True,
                ):
                    _remove_entry(session, section, index)
                    _set_notice(f"Removed {section} entry.")
                    st.rerun()


def _draw_draft_controls(session: BuilderSession) -> None:
    """Save the current builder session as JSON or restore a saved draft."""
    with st.expander("Save / Load Draft", expanded=False):
        st.download_button(
            "Download draft (.json)",
            data=serialize_session(session),
            file_name="resume_draft.json",
            mime="application/json",
            use_container_width=True,
            key="builder_download_draft",
        )

        uploaded = st.file_uploader(
            "Load draft (.json)",
            type=["json"],
            key="builder_draft_uploader",
        )

        if st.button(
            "Restore draft",
            use_container_width=True,
            key="builder_restore_draft",
        ):
            if uploaded is None:
                _set_notice("Upload a draft .json file first.")
                st.rerun()

            try:
                raw_json = uploaded.getvalue().decode("utf-8")
                restored = deserialize_session(raw_json)
            except (UnicodeDecodeError, ValueError) as exc:
                st.error(f"Could not restore draft: {exc}")
                return

            st.session_state[SESSION_KEY] = restored
            st.session_state[ROUND_KEY] = {}
            st.session_state[WORDING_KEY] = {}
            _set_notice("Draft restored.")
            st.rerun()


def _draw_stalled(session: BuilderSession) -> None:
    """
    Out of questions, but not finished.

    ``next_question`` returning None means the script is exhausted, not
    that the profile can be rendered.  The difference is visible and
    actionable: the missing fields are listed exactly as
    ``completeness`` reports them, and the section buttons above reopen
    the one that needs another entry.
    """
    st.warning(
        "The interview has no more questions, but the resume is still "
        "missing something. Use the buttons above to add another entry, "
        "or start over."
    )

    missing = profile_missing_fields(session.profile)

    st.markdown("**Still needed:**")
    st.markdown("\n".join(f"- `{field}`" for field in missing))


def _draw_progress(session: BuilderSession) -> None:
    total = len(BUILDER_QUESTIONS)
    answered = len(session.asked)

    st.progress(min(answered / total, 1.0), text=f"{answered} of {total} questions answered")


# ---------------------------------------------------------------------------
# The workspace rail
# ---------------------------------------------------------------------------


def _draw_nav(session: BuilderSession) -> None:
    """
    The workspace rail: what this screen is, and where it can go.

    Labels rather than buttons, on purpose.  The two workspaces already
    exist and are reached from the landing page and the sidebar, so the
    rail's job is to say where a candidate is, not to add a third way in.
    Drawing a button that had nothing behind it would be the fake
    functionality this screen is supposed to be moving away from.

    The progress bar and the recorded-so-far counts belong here too: both
    are status, and status is what a rail is for.
    """
    st.markdown("**ResumeAI**")

    for link, key in NAV_LINK_KEYS.items():
        with st.container(key=key):
            st.markdown(link)

    _draw_progress(session)

    _draw_summary(session)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def render_builder(
    text_generator: TextGenerator | None,
    on_optimize_resume: Callable[[str], None] | None = None,
) -> None:
    """
    Draw the builder interview, from wherever it has got to.

    ``text_generator`` may be None, meaning no AI provider is configured.
    The interview does not need one: ``Interviewer`` falls back to the
    written question, and the whole flow is deterministic, so a candidate
    can complete a resume with no model reachable at all.  The optimizer
    has no such fallback - every one of its outputs is generated - which is
    why the app stops that path but lets this one run.

    The whole screen is a pure function of the session: read the next
    question, draw it, collect an answer, hand it over, and let Streamlit
    re-enter.  There is no step to advance and no page to navigate back
    from, because the session already knows what comes next.

    The screen is three panes and one flow.  Left is the rail, centre is
    the interview, right is the resume being written - and the same
    ``next_question`` decision drives all three, so they cannot disagree
    about where the candidate is.  Nothing here decides anything new about
    the interview; the panes only decide where things are drawn.

    Note the order of the two checks in the centre pane.  "There is
    another question" is asked *before* "the profile is complete enough to
    render", and that order is load-bearing.  ``session.complete`` and
    "the interview has finished" are different claims, and they come apart
    in a way a candidate would notice: a new job needs only a company and
    a role for ``completeness`` to be satisfied, so opening a second one on
    a finished resume would flip ``complete`` after two answers and the
    interview would stop mid-job.  The candidate would get a resume with a
    second job carrying no dates and no accomplishments, having been asked
    about neither.  Presence of a question is the safer test, and it is
    also the more honest one - it is what the flow actually knows.
    """
    session = _session()
    interviewer = Interviewer(text_generator)

    with st.container(key=BUILDER_KEY):
        nav, interview, preview = st.columns(
            _COLUMN_SPEC,
            gap="medium",
            vertical_alignment="top",
        )

        with nav, st.container(key=NAV_KEY):
            _draw_nav(session)

        with interview, st.container(key=INTERVIEW_KEY):
            _draw_interview(session, interviewer)

        with preview, st.container(key=PREVIEW_KEY):
            sections, html = _draw_preview(session)

            if session.complete:
                _draw_downloads(sections, html)

                if on_optimize_resume is not None and st.button(
                    "Optimize this resume for a job →",
                    use_container_width=True,
                ):
                    on_optimize_resume(render_resume_text(sections))


def _draw_interview(
    session: BuilderSession,
    interviewer: Interviewer,
) -> None:
    """
    The centre pane: who is asking, what has been said, the question now,
    the answer, and the controls that let a candidate go back for more.

    Unchanged in behaviour from the single-column screen.  It is a
    function of ``next_question`` and ``submit_answer`` alone, and every
    one of the properties the builder is tested for - the wording cache
    costing one provider call per question, a yes/no question arriving as
    a real bool, a declined required question staying on screen - is a
    property of that flow and survives being drawn in a column.

    The conversation above the question is drawn from the same session and
    changes none of that.  ``_draw_conversation`` reads the transcript and
    draws; it asks nothing, so the question on screen when it returns is
    the question the flow had already decided on, and the one the candidate
    is about to answer.
    """
    st.markdown("### Build your resume")
    st.caption(
        "Answer one question at a time. Nothing is guessed or rewritten - "
        "what you type is what goes on the resume."
    )

    notice = _notice()

    if notice:
        st.warning(notice)

    _draw_conversation(session)

    upcoming = next_question(session)

    if upcoming is not None:
        _draw_question(session, interviewer, upcoming)
        st.divider()
        _section_controls(session)
        _draw_draft_controls(session)

        return

    if not session.complete:
        _draw_stalled(session)

    st.divider()
    _section_controls(session)
    _draw_draft_controls(session)


def _draw_question(
    session: BuilderSession,
    interviewer: Interviewer,
    upcoming: NextQuestion,
) -> None:
    """
    Draw one question, its widget, and the submit button.

    The panel shows the question once.  It used to show it three times:
    the field name as an ``st.subheader``, the wording the assistant
    produced, and the widget's own label beneath it - with the field name
    at 28px the largest text on the screen and the actual question as
    16px body copy underneath it.  Now the wording is the only prominent
    question, and the widget keeps the real question as its label for the
    accessibility tree without drawing it (``label_visibility``).  The
    eyebrow and the wording are drawn inside keyed containers so the
    stylesheet has a handle for the hierarchy that does not depend on the
    shape of the markdown.

    The field name is not drawn at all now.  It was never information the
    candidate did not already have - it is a restatement of the field path
    - and the question itself is the better heading for the panel.
    """
    question = upcoming.question

    with st.container(key=EYEBROW_KEY):
        st.markdown(f"*{question.section.replace('_', ' ').title()}*")

    if question.field_path == _EXPERIENCE_GATE and session.profile.experiences:
        st.info(
            f"You have already added "
            f"{len(session.profile.experiences)} job(s) to this resume. "
            "Answering No will not remove them - they stay on the resume."
        )

    result = _wording(interviewer, question, session)

    with st.container(key=QUESTION_KEY):
        st.markdown(f"**{result.text}**")

    if not result.used_ai:
        st.caption(
            "Shown as written. The assistant only rewords questions, so "
            "answering works exactly the same either way."
        )

    with st.form(f"builder_form::{_answer_key(question.field_path)}"):
        answer = _draw_answer_input(question)

        # The "Required" mark.  It is drawn inside the form, between the
        # input and the submit, rather than up with the question: a keyed
        # container opened *before* the form makes the test harness retain
        # the previous question's submit button, and the mark reads as
        # well next to the answer box as it does under the wording.
        if question.required:
            with st.container(key=REQUIRED_KEY):
                st.caption("Required")

        submitted = st.form_submit_button("Answer", type="primary")

    if submitted:
        _submit_turn(session, question, answer)
