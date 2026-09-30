"""
The three-pane Builder workspace, driven as a real Streamlit app.

Phase 2A turns the builder from one vertical column into a workspace: a
rail on the left, the interview in the middle, and the resume being
written on the right.  The interesting property of that change is not the
arrangement - it is that the interview had to survive being rearranged.

The flow is the thing worth protecting.  ``next_question`` decides what
is asked, ``submit_answer`` is the only way anything reaches the profile,
and ``render_resume_sections`` -> ``render_resume_html`` is the only way
the profile becomes a document.  All three are asserted here as still
holding while the screen around them changes, because a layout that
looked right and quietly broke the yes/no question, or stopped
re-rendering the preview, would pass every test that only counted
columns.

So these tests come in two kinds.  Some are about the panes: are there
three of them, is the preview there on question one, does it follow the
profile.  The rest are about the behaviour that had to come along
unchanged, asserted here rather than assumed, because the layout change
touched the code that draws all of it.

The preview's payload is read off ``IFrame.srcdoc`` rather than counted.
"Iframe exists" passes for a frame that never updates, and a preview that
does not follow the profile is the specific failure this workspace was
built to avoid.
"""

import inspect

import ui_builder
from ats.builder import BUILDER_QUESTIONS, render_resume_html, render_resume_sections
from ui_test_helpers import button

import test_builder_ui
from test_builder_ui import (
    NO_PROVIDER_FIXTURE,
    answer_yes_to_gate,
    boot,
    complete_interview,
    downloads,
    field,
    goto,
    session,
    step,
)

# ``styles`` and ``test_landing_page`` are imported inside the tests that
# need them rather than here.  Importing a module that holds a reference to
# ``streamlit`` at collection time binds it before
# ``test_app_ai_settings`` swaps ``sys.modules["streamlit"]`` for its fake,
# and that file's own comment describes exactly the class of damage that
# causes.  ``test_builder_ui`` is safe because it is already imported by
# pytest's collection order before that swap happens.


def _styles():
    """The stylesheet module, imported late for the reason above."""
    import styles

    return styles


def _landing():
    """The landing page's own tests, imported late for the same reason."""
    import test_landing_page

    return test_landing_page

# ``Block.Column.VerticalAlignment.TOP`` is 0 in the proto, and AppTest
# hands the number back rather than the name.  Named here so the assertion
# reads as what it means.
_ALIGN_TOP = 0


# ---------------------------------------------------------------------------
# Reading the workspace
# ---------------------------------------------------------------------------

def preview(app):
    """The one iframe on the page, or None if there is not exactly one."""
    frames = app.get("iframe")

    return frames[0] if len(frames) == 1 else None


def resume_html(app) -> str:
    """What the candidate can currently see on the right."""
    frame = preview(app)

    assert frame is not None, "the preview is missing from the workspace"

    return frame.proto.srcdoc


def panes(app) -> list:
    """
    The three columns of the workspace, in the order they are drawn.

    Read off the element tree rather than through ``app.columns``, because
    that accessor returns every column on the page in document order -
    including the four the "add another" controls draw inside the
    interview pane.  The workspace frame is the container
    ``render_builder`` opens, and the first row of columns beneath it is
    the layout: the controls' own row is nested deeper inside the
    interview pane, so depth-first finds the workspace first.
    """
    for node in app.main:
        frame = _first_row_of_columns(node)

        if frame is not None:
            return list(frame.children.values())

    raise AssertionError("the workspace drew no columns")


def _first_row_of_columns(node):
    """The outermost flex_container under *node* whose children are columns."""
    if getattr(node, "type", None) != "flex_container":
        return None

    if all(
        type(child).__name__ == "Column"
        for child in node.children.values()
    ):
        return node

    for child in getattr(node, "children", {}).values():
        found = _first_row_of_columns(child)

        if found is not None:
            return found

    return None


def pane_text(app, index: int) -> str:
    """Every markdown body drawn in one pane."""
    bodies = [
        element.value
        for element in _descendants(panes(app)[index])
        if type(element).__name__ == "Markdown"
    ]

    return "\n".join(bodies)


def pane_status(app, index: int) -> str:
    """The progress bar's own label in one pane."""
    bodies = [
        element.text
        for element in _descendants(panes(app)[index])
        if type(element).__name__ == "UnknownElement"
        and element.proto.DESCRIPTOR.name == "Progress"
    ]

    return "\n".join(bodies)


def _descendants(node):
    """*node* and everything under it."""
    yield node

    for child in getattr(node, "children", {}).values():
        yield from _descendants(child)


# ---------------------------------------------------------------------------
# The panes
# ---------------------------------------------------------------------------

def test_the_workspace_is_three_columns_wide():
    """
    The arrangement itself.  Two columns would be a chat beside a
    document; four would mean something was drawn outside the frame the
    layout was specified against.
    """
    assert len(panes(boot())) == 3


def test_the_columns_are_the_widths_the_layout_asked_for():
    """
    A rail, an interview and a document - narrow, middle, widest - with
    every pane aligned to the top, so the rail does not float halfway down
    a tall interview.
    """
    column = panes(boot())

    weights = [c.proto.weight for c in column]

    assert weights == sorted(weights)
    assert weights[2] > weights[0]
    assert [c.proto.vertical_alignment for c in column] == [_ALIGN_TOP] * 3


def test_the_workspace_frame_is_keyed_for_the_stylesheet_to_find():
    """
    Every rule in ``apply_builder_styles`` hangs off one of these keys, so
    the containers are not decoration: without them the builder would draw
    the reference's layout and none of its styling.
    """
    assert ui_builder.BUILDER_KEY == "resumeai-builder"
    assert ui_builder.NAV_KEY == "resumeai-nav"
    assert ui_builder.INTERVIEW_KEY == "resumeai-interview"
    assert ui_builder.PREVIEW_KEY == "resumeai-preview"


def test_the_rail_names_the_workspace_and_both_destinations():
    """
    The rail says where you are and where you could go.  Labels, not
    buttons: there is no new routing behind them, and a button that went
    nowhere would be the fake functionality this screen is moving away
    from.
    """
    rail = pane_text(boot(), 0)

    assert "ResumeAI" in rail
    assert "Build Resume" in rail
    assert "Optimize Resume" in rail


def test_the_rail_carries_the_progress_and_the_recorded_counts():
    """
    Status belongs in the rail, and both halves of it are read from the
    session rather than decided by the pane.
    """
    app = boot()

    assert pane_status(app, 0) == "0 of 33 questions answered"
    assert "Name:" in pane_text(app, 0)

    app = step(app, answer="Ada Lovelace")

    assert pane_status(app, 0) == "1 of 33 questions answered"
    assert "Ada Lovelace" in pane_text(app, 0)


def test_the_rail_draws_no_buttons():
    """
    What makes the rail navigation rather than furniture.  It also keeps
    the Answer button first on the page, which is how the rest of this
    suite drives the interview.
    """
    app = boot()

    assert [b.label for b in app.button][:2] == [
        "Answer",
        "Add another job",
    ]


def test_the_rail_links_are_keyed_rather_than_escaped_markup():
    """
    A ``<div>`` written inside ``st.markdown`` reaches the browser as
    visible angle brackets, so the labels are drawn in keyed containers
    instead.  That is also why the stylesheet can reach them without raw
    HTML, which is what keeps ``test_the_preview_is_still_sandboxed``'s
    half-apart about escaping intact.
    """
    assert ui_builder.NAV_LINK_KEYS == {
        "Build Resume": "resumeai-nav-build",
        "Optimize Resume": "resumeai-nav-optimize",
    }

    rail = pane_text(boot(), 0)

    assert "<div" not in rail
    assert "&lt;" not in rail


def test_the_interview_pane_draws_the_question():
    """
    The centre pane is the same screen it was, in a column: the heading,
    the eyebrow, the question and the widget that answers it.
    """
    interview = pane_text(boot(), 1)

    assert "### Build your resume" in interview
    assert "*Personal*" in interview


# ---------------------------------------------------------------------------
# The live preview
# ---------------------------------------------------------------------------

def test_the_preview_is_there_on_the_first_question():
    """
    The point of the whole change.  The builder used to draw the resume
    only once the profile was complete, so a candidate answered thirty
    questions without seeing any of it land and discovered the result at
    the end.  An empty profile renders to a bare header rather than
    failing, so there is nothing to wait for.
    """
    app = boot()

    assert field(app) == "contact.full_name"
    assert session(app).complete is False
    assert preview(app) is not None
    assert "Your resume" in pane_text(app, 2)


def test_the_preview_follows_the_profile_after_an_answer():
    """
    Read off ``srcdoc`` rather than counted, because "an iframe exists"
    passes just as well for a frame that never updates.  The document is
    re-rendered from the profile on every run, which is the only thing
    keeping the two panes in step.
    """
    app = boot()

    assert "Ada Lovelace" not in resume_html(app)

    app = step(app, answer="Ada Lovelace")

    assert "Ada Lovelace" in resume_html(app)


def test_the_preview_keeps_up_through_the_interview():
    """
    Not just the first answer.  Every answer mutates the same profile and
    re-runs the same script, so the frame has to follow all the way to a
    complete one.
    """
    app = complete_interview(boot())

    assert "Ada Lovelace" in resume_html(app)
    assert "ada@example.test" in resume_html(app)


def test_the_preview_is_the_document_the_downloads_are_built_from():
    """
    One representation of the resume, not two.  ``_draw_preview`` returns
    the HTML it drew and ``_draw_downloads`` is handed that same string,
    so a candidate cannot download something other than what they can see.
    AppTest replaces a download's payload with a media path, so the
    comparison is made against what the renderer produces for the same
    profile.
    """
    app = complete_interview(boot())
    expected = render_resume_html(render_resume_sections(session(app).profile))

    assert resume_html(app) == expected


def test_the_downloads_are_still_gated_on_completion():
    """
    A live preview is not a half-finished download.  The preview is there
    from question one; the files appear only when there is something whole
    to hand over.
    """
    app = boot()

    assert preview(app) is not None
    assert not downloads(app)

    app = complete_interview(app)

    assert len(downloads(app)) == 2


def test_the_preview_survives_a_profile_that_cannot_be_finished():
    """
    The stalled case: the flow has run out of questions but the profile is
    still missing something.  The centre pane says so, and the right pane
    keeps showing what has been built - a warning about incompleteness
    beside an empty document would read as a failure of the app.
    """
    app = complete_interview(boot())
    app.session_state["fixture_break_experience"] = True
    app.run()

    assert field(app) == ""
    assert session(app).complete is False
    assert any("no more questions" in w.value for w in app.warning)
    assert "Ada Lovelace" in resume_html(app)
    assert not downloads(app)


def test_the_preview_is_still_sandboxed():
    """
    The document carries its own stylesheet and goes into an iframe, so it
    cannot restyle the workspace around it.  Now that the workspace is
    styled heavily, that matters more, not less.
    """
    source = inspect.getsource(ui_builder)

    assert "st.iframe" in source
    assert "unsafe_allow_html" not in source


# ---------------------------------------------------------------------------
# The architecture, through the new layout
# ---------------------------------------------------------------------------
#
# The same chain, asserted end to end while it is being drawn inside
# columns: next_question -> Interviewer.ask -> answer -> submit_answer ->
# CandidateProfile -> render_resume_sections -> render_resume_html.

def test_the_panes_are_driven_by_one_next_question_decision():
    """
    All three panes read the one session this function opens.  If the
    layout ever grew a second call, the rail could show a progress count
    for one question while the interview drew another.
    """
    source = inspect.getsource(ui_builder)

    # render_builder's own decision, and _submit_turn's read-back of
    # whether the question stayed pending.  No third.
    assert source.count("next_question(") == 2


def test_the_preview_is_built_from_the_profile_by_the_shared_renderer():
    """
    The last two links of the chain, spelled out: the document is
    ``render_resume_sections`` over ``session.profile`` and then
    ``render_resume_html``, with no second resume representation anywhere
    in the UI.
    """
    source = inspect.getsource(ui_builder)

    assert "render_resume_sections(profile)" in source
    assert "render_resume_html(sections)" in source


def test_an_answer_still_reaches_the_profile_through_the_form():
    """
    The chain's first link, and the one the layout could have broken: the
    widget, the form, the submit button, ``submit_answer``.
    """
    app = boot()

    app.text_input[0].set_value("Ada Lovelace")
    app.run()
    button(app, "Answer").click().run()

    assert session(app).profile.contact.full_name == "Ada Lovelace"
    assert "Ada Lovelace" in resume_html(app)


def test_a_yes_no_question_is_still_a_radio_and_still_a_real_bool():
    """
    The interview pane was moved, not rebuilt: a yes/no question is still
    drawn as a radio with nothing else in its column, and "yes" is still a
    ``True`` in the profile rather than a string the UI decided on.
    """
    app = goto(boot(), "has_experience")

    assert app.radio
    assert not app.text_input
    assert not app.text_area

    app = step(app, answer="Yes")

    assert session(app).profile.has_experience is True
    assert not isinstance(session(app).profile.has_experience, str)


def test_the_wording_is_still_asked_once_per_question():
    """
    The provider cost is unchanged by the move.  The cache lives in
    session_state keyed by field path, so a candidate typing in the middle
    pane still costs one call per question and not one per keystroke.
    """
    app = boot()
    before = app.session_state["fixture_generator_calls"]

    app = step(app, answer="Ada Lovelace")

    assert app.session_state["fixture_generator_calls"] == before + 1


def test_the_notice_still_appears_when_a_required_question_is_declined():
    """
    A notice is drawn in the interview pane rather than across the top of
    the page, and it is still shown exactly once and then cleared.
    """
    app = step(boot(), answer="Ada Lovelace")
    app = step(app, answer="")

    assert [w.value for w in app.warning] == [
        "This one is needed before the resume can be built."
    ]

    app = step(app, answer="ada@example.test")

    assert list(app.warning) == []


def test_the_question_order_is_unchanged():
    """
    The pane is a place to draw a question; it does not get to choose one.
    Walked behaviourally rather than by reading the source.
    """
    app = boot()
    asked = []
    answered_gate = False

    for _ in range(45):
        if field(app) == "":
            break
        asked.append(field(app))

        if field(app) == "has_experience" and not answered_gate:
            app = step(app, answer="Yes")
            answered_gate = True
            continue

        app = step(app)

    assert asked == [q.field_path for q in BUILDER_QUESTIONS]


# ---------------------------------------------------------------------------
# The behaviour that had to come along unchanged
# ---------------------------------------------------------------------------

def test_start_over_returns_the_workspace_to_question_one():
    """
    Start over resets the session and reruns, so both the interview pane
    and the preview have to come back with it - the frame is drawn from
    the profile on every run and must not be left holding the old
    document.
    """
    app = complete_interview(boot())

    assert "Ada Lovelace" in resume_html(app)

    button(app, "Start over").click().run()

    assert session(app).profile.contact.full_name == ""
    assert session(app).asked == set()
    assert field(app) == "contact.full_name"
    assert "Ada Lovelace" not in resume_html(app)


def test_the_section_controls_still_open_another_entry():
    """
    Deliberately still drawn below the question in the interview pane
    rather than in the rail, so the button a candidate reaches for has not
    moved between one release and the next.
    """
    app = complete_interview(boot())
    answer_yes_to_gate(app)

    button(app, "Add another job").click().run()

    assert field(app) == "experiences.company"
    assert app.text_input[0].value == ""


def test_the_workspace_works_with_no_provider_at_all():
    """
    The case ``app.py`` hands a ``None`` generator to.  The interview pane
    falls back to the written question and the preview still renders, so a
    candidate with no API key gets the same workspace with one fewer
    flourish.
    """
    app = boot(NO_PROVIDER_FIXTURE)

    assert not app.exception
    assert field(app) == "contact.full_name"
    assert "What is your full name?" in pane_text(app, 1)
    assert preview(app) is not None

    app = step(app, answer="Ada Lovelace")

    assert session(app).profile.contact.full_name == "Ada Lovelace"
    assert "Ada Lovelace" in resume_html(app)


def test_the_workspace_is_reached_through_the_app_as_before(monkeypatch):
    """
    The real ``app.py``, walked in from the landing page.  The panes are a
    change inside the builder, not a new route, so the front door has to
    arrive at the same screen with the preview already drawn.
    """
    app = test_builder_ui.open_builder(monkeypatch)

    assert app.session_state["app_mode"] == "Build a resume"
    assert len(panes(app)) == 3
    assert preview(app) is not None


# ---------------------------------------------------------------------------
# The optimizer
# ---------------------------------------------------------------------------

def test_the_optimizer_draws_no_builder_panes(monkeypatch):
    """
    The builder's stylesheet is drawn for the builder and scoped to the
    builder's own container, so the analyzer below it in ``app.py`` is
    unchanged - and demonstrably so: still its upload box and its two
    text areas, no resume preview, and none of the builder's own chrome.
    """
    landing = _landing()
    app = landing.boot(monkeypatch)
    button(app, landing.OPTIMIZE_CTA).click().run()

    assert app.session_state["app_mode"] == "Analyze a resume"
    assert not app.get("iframe")
    assert not app.get("progress")
    assert not any("Build your resume" in m.value for m in app.markdown)
    assert app.file_uploader
    assert len(app.text_area) == 2


def test_the_optimizer_still_refuses_to_run_with_no_provider(monkeypatch):
    """
    The other half of the builder's provider-less fallback: the analyzer
    has none, and the two branches still sit on opposite sides of the
    no-generator error in ``app.py``.  Entered with the landing page's
    own working-provider route so only the error is under test.
    """
    from streamlit.testing.v1 import AppTest

    test_builder_ui._refuse_after_the_sidebar_has_looked(monkeypatch)

    app = AppTest.from_file(str(test_builder_ui.APP), default_timeout=60)
    app.run()
    button(app, _landing().OPTIMIZE_CTA).click().run()

    assert app.session_state["app_mode"] == "Analyze a resume"
    assert any("Unsupported AI provider" in e.value for e in app.error)
    assert not any("Build your resume" in m.value for m in app.markdown)


def test_the_optimizer_reaches_its_own_screen_with_a_provider(monkeypatch):
    """
    Entered the way a candidate with a working model would, so the
    optimizer is checked as a screen and not only as an error state.
    """
    landing = _landing()
    app = landing.boot(monkeypatch)
    button(app, landing.OPTIMIZE_CTA).click().run()

    assert app.session_state["app_mode"] == "Analyze a resume"
    assert app.file_uploader
    assert not app.get("iframe")


# ---------------------------------------------------------------------------
# The stylesheet
# ---------------------------------------------------------------------------

def builder_css() -> str:
    """Every rule ``apply_builder_styles`` draws, comments and Python out."""
    body = inspect.getsource(_styles().apply_builder_styles)

    start = body.index("<style>") + len("<style>")
    end = body.index("</style>")

    return _strip_comments(body[start:end])


def _strip_comments(css: str) -> str:
    out = []
    index = 0

    while index < len(css):
        opening = css.find("/*", index)

        if opening == -1:
            out.append(css[index:])
            break

        out.append(css[index:opening])

        closing = css.find("*/", opening + 2)

        if closing == -1:
            break

        index = closing + 2

    return "".join(out)


def selectors(css: str) -> list[str]:
    """Every selector in *css*, one per line, comments already gone."""
    found = []

    for rule in css.split("}"):
        head = rule.split("{")[0]

        if "{" not in rule:
            continue

        found.extend(line.strip() for line in head.splitlines() if line.strip())

    return found


def test_every_builder_rule_is_scoped_to_the_builder():
    """
    The scoping rule, stated as a property of all the rules rather than as
    the absence of one that happens to be global today.  A rule naming no
    builder key would follow the candidate into the optimizer, which draws
    through ``apply_custom_styles`` in the same run.
    """
    found = selectors(builder_css())

    assert found, "no builder rules were found"

    unscoped = [line for line in found if "st-key-resumeai-" not in line]

    assert unscoped == [], unscoped


def test_the_builder_stylesheet_reaches_no_streamlit_chrome():
    """
    ``st-key-`` classes are this app's own handles on the widgets it drew.
    A ``data-testid`` would be a Streamlit implementation detail, and would
    break silently when that detail changed.
    """
    assert "data-testid" not in builder_css()


def test_the_builder_stylesheet_reaches_no_global_element():
    """
    No bare ``button``, ``h3``, ``input`` or ``textarea`` rule.  Each of
    those is restated under a pane key instead, which is what lets the
    primary action be blue while everything below it stays quiet.
    """
    found = selectors(builder_css())

    for tag in ("button", "h1", "h2", "h3", "input", "textarea", "iframe"):
        bare = [
            line for line in found
            if line.split(",")[0].strip().split()[0] == tag
        ]

        assert bare == [], (tag, bare)


def test_the_primary_action_and_the_secondary_controls_are_told_apart():
    """
    Streamlit marks the form's submit button ``primaryFormSubmit`` and
    every other button in the pane ``secondary``.  Those two kinds are how
    the stylesheet makes the one action that advances the interview blue
    while the controls that go backwards stay quiet - a rule that could
    not name them would have to paint everything the same colour.
    """
    css = builder_css()

    assert 'button[kind="primaryFormSubmit"]' in css
    assert 'button[kind="secondary"]' in css
    assert "#2563eb" in css


def test_the_dark_theme_is_left_in_place_for_the_rest_of_the_app():
    """
    The optimizer has not been redesigned.  Its theme is untouched, and the
    builder's rules are additions rather than replacements - the builder
    goes light pane by pane as the migration finishes.
    """
    dark = inspect.getsource(_styles().apply_custom_styles)

    assert "rgba(15, 23, 42, 0.72)" in dark
    assert "linear-gradient(90deg, #2563eb, #7c3aed, #ec4899)" in dark


def test_the_builder_stylesheet_is_drawn_only_by_the_builder_branch():
    """
    ``app.py`` calls it from the builder branch, so the analyzer's run
    never emits it at all - scoping is the second line of defence, not the
    only one.
    """
    source = test_builder_ui.APP.read_text(encoding="utf-8")

    assert source.count("apply_builder_styles()") == 1
    assert source.index("if app_mode == MODE_BUILD:") < source.index(
        "if text_generator is None:"
    )
