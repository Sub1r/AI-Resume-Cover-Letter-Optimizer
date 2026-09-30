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
# Phase 2B: the question shown once
# ---------------------------------------------------------------------------
#
# The panel used to show the same question three times - the field name as
# a 28px subheader, the assistant's wording, and the widget's own label
# under it - and the tests below are about that never coming back.  They
# are written against the *element tree* rather than against rendered
# geometry, because AppTest has no layout engine: "the label is not drawn"
# is a statement about the widget's configuration, and "the subheader is
# gone" is a statement about what the pane drew.

def _interview_widgets(app):
    """The answer widgets drawn in the interview pane, in order."""
    return [
        widget
        for widget in (list(app.text_input) + list(app.text_area) + list(app.radio))
    ]


def test_the_assistant_wording_is_the_only_visible_question():
    """
    The wording is what the candidate reads, and it is the one prominent
    question on the panel.
    """
    interview = pane_text(boot(), 1)

    assert "**Could you tell me a bit more about that?**" in interview


def test_the_field_name_is_no_longer_drawn_as_a_heading():
    """
    The field name used to be an ``st.subheader`` inside the question,
    which made it the largest text on the panel and outranked the question
    it was labelling.  It is a restatement of the field path and nothing
    else, so it is not drawn at all now.
    """
    interview = pane_text(boot(), 1)

    assert "### Full Name" not in interview
    assert "## Full Name" not in interview
    assert "\nFull Name" not in interview


def test_the_question_area_has_no_subheader_at_all():
    """
    Stated on the code rather than on one field, because any future
    question would bring the heading back with it and ``Full Name`` would
    not catch that.  The call, not the bare name - the docstrings talk
    about what used to be drawn.
    """
    source = inspect.getsource(ui_builder)

    assert "st.subheader(" not in source


def test_the_widgets_keep_the_question_as_their_label():
    """
    Hiding the duplicate must not cost the association between the answer
    and the question it belongs to.  The label is still the real question,
    and still exactly what ``BuilderQuestion`` declares - this is what a
    screen reader announces, and it is the wording the test harness would
    otherwise have to guess at.
    """
    app = boot()

    assert app.text_input[0].label == _question_text("contact.full_name")


def test_the_widget_label_is_hidden_rather_than_removed():
    """
    ``label_visibility`` rather than an empty label.  The label is still
    on the element; the browser is told not to draw it.  An empty label
    would also stop the duplication but would leave the answer
    unassociated with anything.
    """
    assert ui_builder._HIDDEN_LABEL == "collapsed"

    source = inspect.getsource(ui_builder._draw_answer_input)

    assert "label_visibility=_HIDDEN_LABEL" in source


def test_every_kind_of_answer_widget_hides_its_label():
    """
    The question is drawn once for a yes/no question and for a
    one-per-line one, not just for a single-line text input.  Driven to
    each kind and asserted on the drawn widget rather than on the source,
    so a new branch in ``_draw_answer_input`` that forgot the keyword
    fails here.
    """
    text = boot()
    radio = goto(boot(), "has_experience")
    multi = goto(boot(), "skills")
    through_gate = step(goto(boot(), "has_experience"), answer="Yes")
    lines = goto(through_gate, "experiences.bullets")

    assert text.text_input[0].label == _question_text("contact.full_name")
    assert radio.radio[0].label == _question_text("has_experience")
    assert multi.text_input[0].label == _question_text("skills")
    assert lines.text_area[0].label == _question_text("experiences.bullets")


def _question_text(path: str) -> str:
    return next(q.question for q in BUILDER_QUESTIONS if q.field_path == path)


def test_the_question_and_the_widget_label_are_the_same_string_once_drawn():
    """
    The duplication was: the wording on screen, and then the widget's
    label - the same question - a few lines below it.  The wording comes
    from the model, so it is compared against the label only when the
    provider is not rewriting anything, which is the provider-less case
    where the two are identical and the duplication is at its worst.
    """
    app = boot(NO_PROVIDER_FIXTURE)
    question = _question_text("contact.full_name")

    assert f"**{question}**" in pane_text(app, 1)
    assert app.text_input[0].label == question


def _solitary_bodies(node) -> list:
    """
    Every markdown body that sits alone in its own container.

    Streamlit does not expose a keyed container's key to the test
    harness, but a container drawn around exactly one markdown body
    appears in the element tree as exactly that: a ``flex_container`` with
    a single markdown child and nothing else.  That shape is what
    ``_draw_question`` puts the eyebrow and the wording into, and it is how
    the hierarchy is asserted here without reaching for a tag name that
    Streamlit is free to change.
    """
    found = []

    for child in _descendants(node):
        if getattr(child, "type", None) != "flex_container":
            continue

        if len(child.children) != 1:
            continue

        only = next(iter(child.children.values()))

        if type(only).__name__ == "Markdown":
            found.append(only.value)

    return found


def test_the_eyebrow_and_the_wording_are_each_alone_in_their_own_container():
    """
    The question is a hierarchy of exactly two things above the widget:
    the section the question belongs to, and the question itself.  The
    field name is not among them, and nothing else has been promoted into
    the space where it used to sit.
    """
    assert _solitary_bodies(panes(boot())[1]) == [
        "*Personal*",
        "**Could you tell me a bit more about that?**",
    ]


def test_the_required_mark_is_drawn_where_it_belongs():
    """
    A required question says so, in its own container between the answer
    box and the submit button, so the stylesheet can make it a quiet mark
    rather than a warning.  The flag is read off ``BuilderQuestion`` and
    nothing about it is inferred here.
    """
    app = boot()
    question = next(
        q for q in BUILDER_QUESTIONS if q.field_path == "contact.full_name"
    )

    assert question.required is True
    assert "Required" in [c.value for c in app.caption]


def test_the_required_mark_sits_between_the_answer_box_and_the_submit():
    """
    Position within the form, as document order in the element tree, so
    the mark cannot drift to the top of the panel or below the button.
    """
    app = boot()
    form = _form(app)
    children = list(form.children.values())

    assert [child.type for child in children] == [
        "text_input",
        "flex_container",
        "button",
    ]

    assert [
        c.value
        for c in _descendants(children[1])
        if type(c).__name__ == "Caption"
    ] == ["Required"]


def test_an_optional_question_carries_no_required_mark():
    """
    The other half: the mark is not a fixed part of the panel.
    """
    app = goto(boot(), "contact.phone")
    question = next(q for q in BUILDER_QUESTIONS if q.field_path == "contact.phone")

    assert question.required is False
    assert "Required" not in [c.value for c in app.caption]


def _form(app):
    """The answer form drawn in the interview pane."""
    for node in _descendants(panes(app)[1]):
        if getattr(node, "type", None) == "form":
            return node

    raise AssertionError("the answer form is missing")


# ---------------------------------------------------------------------------
# Phase 2B: the utility controls
# ---------------------------------------------------------------------------

def _control_grid(app) -> list:
    """
    The rows of columns the section controls are drawn in.

    A row of columns is a ``flex_container`` whose children are all
    ``Column`` nodes.  The interview pane's own wrapper does not qualify -
    its children are markdown bodies, a form and a divider - so this finds
    the controls' rows and nothing else.  The outer workspace row is a row
    of columns too, but it belongs to the frame rather than to the pane, so
    it is not searched.
    """
    rows = []

    for node in _descendants(panes(app)[1]):
        if getattr(node, "type", None) != "flex_container":
            continue

        children = list(node.children.values())

        if children and all(
            type(child).__name__ == "Column" for child in children
        ):
            rows.append(node)

    return rows


def test_the_section_controls_form_a_two_by_two_grid():
    """
    Four controls in a 2x2 grid rather than a row of four.  At the
    interview pane's width a row of four gave each label a 78px column and
    the buttons came out 208-275px tall, wrapping over nine to twelve
    lines each and pushing the rest of the controls off the panel.

    Asserted on the shape of the rows rather than on button positions, so
    the layout can be restyled without the test breaking - and so a single
    row of four, which also holds four buttons, cannot pass.
    """
    app = boot()
    rows = _control_grid(app)

    assert len(rows) == 2, "expected two rows of two controls"

    for row in rows:
        assert len(row.children) == ui_builder._CONTROLS_PER_ROW

    assert sum(len(row.children) for row in rows) == len(
        ui_builder._REPEATABLE_CONTROLS
    )


def test_all_four_section_controls_are_in_the_grid():
    """
    The grid holds the same four buttons, in the same order, as the row it
    replaced.  Checked by label so the assertion does not depend on which
    row a control happens to sit in.
    """
    app = boot()
    labels = [b.label for b in app.button]

    for _, label in ui_builder._REPEATABLE_CONTROLS:
        assert label in labels, label

    assert labels.index("Add another job") < labels.index(
        "Add another qualification"
    )
    assert labels.index("Add another project") < labels.index(
        "Add another certification"
    )


def test_the_grid_stays_in_the_interview_pane_and_not_in_the_rail():
    """
    Moving the controls into the rail was considered and not done: the
    button a candidate reaches for has to stay where it was.  Asserted
    against the pane, not against a y-coordinate, and against the rail's
    own text - the rail draws labels, not buttons, so a control that had
    migrated would show up there.
    """
    app = boot()
    rail = pane_text(app, 0)

    for _, label in ui_builder._REPEATABLE_CONTROLS:
        assert label not in rail, label

    grid = _control_grid(app)

    assert len(grid) == 2
    assert not any(
        "Add another" in pane_text(app, index) for index in (2,)
    ), "the grid must not be in the preview pane"


def test_the_two_controls_below_the_grid_are_still_below_it():
    """
    "Change my answer about work experience" and "Start over" did not join
    the grid.  They are whole-width secondary controls below it, and they
    are still below it.
    """
    app = boot()
    labels = [b.label for b in app.button]

    assert "Change my answer about work experience" in labels
    assert "Start over" in labels

    grid = labels.index("Add another certification")

    assert labels.index("Change my answer about work experience") > grid
    assert labels.index("Start over") > grid


def test_the_answer_button_is_still_the_primary_submit_and_comes_first():
    """
    The one control that advances the interview, and the reason the rest
    of this suite can press it.  Located by label rather than by index
    alone, so the grid above it cannot change what is being pressed.
    """
    app = boot()
    answers = [b for b in app.button if b.label == "Answer"]

    assert answers, "the submit button is missing"
    assert answers[0].proto.is_form_submitter is True
    assert [b.label for b in app.button][0] == "Answer"


def test_the_utility_buttons_are_plain_secondary_buttons():
    """
    Streamlit marks a plain button ``secondary`` and only the form's submit
    ``primaryFormSubmit``.  The four controls are utility: they go back
    somewhere the candidate has already been, and they must not look like
    the thing that moves the interview forward.
    """
    app = boot()

    for _, label in ui_builder._REPEATABLE_CONTROLS:
        assert button(app, label).proto.is_form_submitter is False, label

    assert button(app, "Answer").proto.is_form_submitter is True


def test_the_utility_buttons_fill_their_column():
    """
    ``use_container_width`` is what stops the label wrapping into a tall
    button, and it is the thing that was missing from the arrangement that
    produced 275px tall controls.  Asserted on the call rather than on
    geometry, because AppTest has no layout engine to measure.
    """
    source = inspect.getsource(ui_builder._section_controls)

    assert "use_container_width=True" in source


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


def test_the_preview_height_is_a_workspace_height_not_a_page_height():
    """
    The preview pane is the tallest of the three, so the frame takes the
    height of its tallest child and this one number decided how tall the
    whole screen was.  At 1400 the page was 1562px against a 1105px
    viewport, and question one was 1300px of grey around an 80px
    document - a candidate scrolled to answer the first question.

    The bound is a workspace budget rather than an exact figure: large
    enough that a page of a finished resume shows at a glance, small
    enough that the interview beside it stays on screen.  The document
    scrolls inside the frame for the rest, which is what a preview is for.
    """
    assert 400 <= ui_builder._PREVIEW_HEIGHT <= 700


def test_the_preview_height_is_the_only_thing_that_decides_the_page_height():
    """
    One constant, read in exactly one place, so the height of the screen
    can be reasoned about from one number rather than by reading the
    drawing code.  A second place that set an iframe height - or a second
    constant for the same box - would be how the page grew past the
    viewport in the first place.
    """
    source = inspect.getsource(ui_builder)

    assert source.count("_PREVIEW_HEIGHT") == 2, "define once, read once"
    assert source.count("_PREVIEW_HEIGHT =") == 1

    assert source.count("st.iframe(") == 1
    assert "height=_PREVIEW_HEIGHT" in inspect.getsource(
        ui_builder._draw_preview
    )


def test_the_document_pane_gets_the_largest_share_of_the_width():
    """
    The renderer caps the resume at 760px and pads it 40px inside that, so
    the frame's width decides whether the document reads as a page or as a
    narrow column of text.  The rail and the interview give up width to it;
    the interview can afford to, because its controls are a 2x2 grid and a
    390px form is a comfortable one.
    """
    weights = ui_builder._COLUMN_SPEC

    assert weights == sorted(weights)
    assert weights[2] == max(weights)
    assert weights[2] > 2 * weights[0]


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


def test_the_question_hierarchy_is_hung_off_handles_and_not_off_tag_names():
    """
    The eyebrow and the question are drawn inside keyed containers, and
    the stylesheet targets those keys.  It used to target ``h3 em`` and
    ``h3 strong``, which matched nothing: ``st.markdown`` emits
    ``<p><em>`` and ``<p><strong>``, so the eyebrow drew as plain 16px body
    text and the question as 16px semi-bold while a 28px field name
    outranked both.

    Stated as a property of the sheet so a future edit cannot quietly put
    the tag-name selectors back.
    """
    css = builder_css()
    found = selectors(css)

    assert "h3 em" not in css
    assert "h3 strong" not in css

    for key in (
        ui_builder.EYEBROW_KEY,
        ui_builder.QUESTION_KEY,
        ui_builder.REQUIRED_KEY,
    ):
        assert any(key in line for line in found), key


def test_the_inert_nav_rule_is_gone():
    """
    ``p:not(:first-child)`` in the rail never matched anything.  Streamlit
    wraps every markdown body in its own element container, so a rail
    paragraph is always the first child of its own parent and the
    ``:not`` was always false - and the counts the rule was written for
    are not paragraphs at all, but a markdown list.  The rule is stated
    here so it cannot come back in its old form.
    """
    assert ":not(:first-child)" not in builder_css()

    assert "div[class~=\"st-key-resumeai-nav\"] li" in builder_css()


def test_the_rail_divider_is_told_to_fill_the_row():
    """
    The rail is about 500px of content in a row the interview and the
    document make 760px tall.  Streamlit stretches the rail's *column* to
    the row's height but leaves the layout wrapper inside that column at
    its content height, so a border drawn on the rail alone stopped a
    third of the way down the panel and the rail read as a separate card
    rather than as the left edge of the same row.

    The wrapper has no class to hang a rule on, so it is reached by the
    child it directly contains.  Stated here because it is the one rule in
    the sheet that reaches an element this app does not own, and it has to
    stay inside the frame.
    """
    css = builder_css()

    assert "div:has(> div[class~=\"st-key-resumeai-nav\"])" in css
    assert ":not(:first-child)" not in css


def test_the_divider_rule_cannot_reach_outside_the_builder():
    """
    The one structural selector in the sheet is anchored to the frame, so
    a ``st-key-resumeai-nav`` element anywhere else on the page - the
    landing page, the optimizer - cannot pull a wrapper into shape.
    """
    found = selectors(builder_css())

    structural = [line for line in found if ":has(" in line]

    assert structural
    assert all('div[class~="st-key-resumeai-builder"]' in line
               for line in structural)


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
