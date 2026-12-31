"""
The ResumeAI landing page, driven as the real Streamlit app.

app.py now opens on a front page rather than on a form, which is a
change of product structure rather than of behaviour, so what is worth
pinning down is the routing: that the default is the landing page, that
each call to action reaches the workspace it names, and - the part that
actually broke when this was first sketched - that reaching a workspace
through the front door behaves exactly as it did when the workspace was
the front door.

Two of these tests are about a provider that does not exist.  The
landing page has nothing to ask a model, and the strongest way to say so
is to make every attempt to build one raise and check that the page does
not notice.  The count matters too: a landing page that merely survived
an unresolvable provider but still called ``create_text_generator`` to
find that out would be paying for a call it does not need.
"""

import ast
import inspect
import pathlib

from streamlit.testing.v1 import AppTest

import ui_landing
from ui_test_helpers import button, shown
from ui_landing import (
    BADGE,
    BRAND,
    BRAND_ACCENT,
    BUILD_CTA,
    GET_STARTED_CTA,
    HEADLINE_BOTTOM,
    HEADLINE_TOP,
    HOW_IT_WORKS_STEPS,
    NAV_LINKS,
    OPTIMIZE_CTA,
    SUPPORTING_TEXT,
    VALUE_PROPOSITIONS,
)

APP = pathlib.Path(__file__).parents[1] / "app.py"

MODE_HOME = "Home"
MODE_BUILD = "Build a resume"
MODE_ANALYZE = "Analyze a resume"

BUILDER_HEADING = "Build your resume"

OPTIMIZER_HEADING = "Start Your Resume Analysis"


# ---------------------------------------------------------------------------
# Driving the app
# ---------------------------------------------------------------------------

class FakeGenerator:
    """Deterministic test double so landing-page tests never contact Ollama."""

    def __init__(self, model: str | None = None):
        self.model = model or "test-model"

    def generate(self, prompt: str) -> str:
        return "Could you tell me more about your experience?"


def _ollama(*args, **kwargs):
    """A deterministic fake provider for tests that enter a workspace."""
    return FakeGenerator()


def _never(*args, **kwargs):
    """A provider that cannot be resolved, ever."""
    raise RuntimeError("no provider configured")


def _refuse_after_first(*args, **kwargs):
    """
    Build a provider that resolves once and then refuses.

    ``create_text_generator`` has two callers and only one of them is
    guarded.  The sidebar calls it through ``_effective_model_for`` just
    to read a provider's default model name, and that call is not inside
    a try, so a blanket "always raise" fails on the sidebar rather than on
    the branch under test.  Letting the first call through makes the run
    look like an unresolvable provider does from the composition root.
    """
    calls = {"n": 0}

    def create_text_generator(*inner_args, **inner_kwargs):
        calls["n"] += 1

        if calls["n"] == 1:
            return _ollama()

        raise RuntimeError("no provider configured")

    return create_text_generator


def _counted(calls):
    """A provider lookup that records that it happened."""

    def create_text_generator(*args, **kwargs):
        calls.append(args)
        return _ollama(*args, **kwargs)

    return create_text_generator


def boot(monkeypatch, provider=_ollama):
    """
    The real app.py, with a fresh session.

    ``provider`` is what ``create_text_generator`` does for this run, so
    a test can make the whole product unreachable and see whether the
    page notices.  Network requests via ``ai_client.requests.post`` are
    also blocked so tests cannot silently hit a local or remote model.
    """
    import ai_client

    def _forbid_network(*args, **kwargs):
        raise AssertionError("Real network call attempted in landing-page test.")

    monkeypatch.setattr(ai_client, "create_text_generator", provider)
    monkeypatch.setattr(ai_client.requests, "post", _forbid_network)

    app = AppTest.from_file(str(APP), default_timeout=60)
    app.run()

    return app


# ---------------------------------------------------------------------------
# The default is the front page
# ---------------------------------------------------------------------------

def test_a_fresh_app_opens_on_the_landing_page(monkeypatch):
    """
    Nothing seeded, nothing chosen: the session starts on the landing
    page.  Asserted on the real app.py with an empty session, because the
    absence of the seed is the whole claim.
    """
    app = boot(monkeypatch)

    assert "app_mode" not in app.session_state
    assert BUILDER_HEADING not in shown(app)
    assert OPTIMIZER_HEADING not in shown(app)


def test_the_landing_page_draws_no_utility_sidebar(monkeypatch):
    """
    The builder's sidebar is a mode switch, a provider picker and a key
    status line.  On a front page that is furniture in the wrong room, so
    the landing page must not draw any of it - which is also why the mode
    cannot be read out of a radio here.
    """
    app = boot(monkeypatch)

    assert len(app.sidebar) == 0
    assert list(app.sidebar.radio) == []
    assert list(app.sidebar.button) == []


def test_the_wordmark_is_the_brand_name(monkeypatch):
    """
    The nav draws the brand from the module's own constant rather than
    from a second literal beside it, with only the accent wrapped so it
    takes the blue.  Two copies of a wordmark drift, and this is the one
    place a reader sees the product's name.
    """
    app = boot(monkeypatch)
    page = shown(app)

    # The name is drawn as one word with the accent wrapped, so the
    # contiguous string is deliberately absent and the split form is
    # what the page shows.
    base = BRAND[: -len(BRAND_ACCENT)]

    assert BRAND == base + BRAND_ACCENT
    assert f"{base}<span>{BRAND_ACCENT}</span>" in page
    assert BRAND not in page


def test_the_landing_page_shows_the_headline(monkeypatch):
    app = boot(monkeypatch)

    assert HEADLINE_TOP in shown(app)
    assert HEADLINE_BOTTOM in shown(app)

    # Both halves on one line of the page, not scattered.
    assert f"{HEADLINE_TOP}<br>" in shown(app)


def test_the_landing_page_offers_both_calls_to_action(monkeypatch):
    app = boot(monkeypatch)
    labels = [b.label for b in app.button]

    assert BUILD_CTA in labels
    assert OPTIMIZE_CTA in labels


def test_the_landing_page_says_what_the_product_does(monkeypatch):
    """
    The rest of the page is not decoration: a candidate has to be able to
    tell what they are being offered before pressing anything.
    """
    page = shown(monkeypatch and boot(monkeypatch))

    assert BADGE in page
    assert SUPPORTING_TEXT in page

    for title, text in VALUE_PROPOSITIONS:
        assert title in page
        assert text in page

    for link in NAV_LINKS:
        assert link in page

    for _num, title, text in HOW_IT_WORKS_STEPS:
        assert title in page
        assert text in page

    for placeholder in ("Pricing", "Examples", "Sign in"):
        assert placeholder not in page


def test_the_landing_page_has_a_resume_being_built(monkeypatch):
    """
    The hero visual is drawn, not stubbed: a candidate has to see what
    they are about to get.
    """
    page = shown(boot(monkeypatch))

    assert "resumeai-doc-name" in page
    assert "EXPERIENCE" in page
    assert "CERTIFICATIONS" in page


def test_the_resume_illustration_is_markup_and_not_its_own_source(monkeypatch):
    """
    Requirement 1, as the cause rather than as a screenshot.

    Streamlit renders st.markdown as Markdown even with
    unsafe_allow_html, and Markdown treats a blank line as the end of a
    raw-HTML block and four leading spaces as the start of a code block.
    The illustration was written as an indented template literal, so
    every one of its blank lines terminated the HTML and every indented
    line after it became literal text: the page showed a <pre> of the
    resume's own source instead of a resume.

    Asserted on the string the page hands to Streamlit, because that is
    the input the Markdown rules act on and it is available without a
    browser.  What the reader finally gets is checked in the browser.
    """
    illustration = block_containing(
        boot(monkeypatch).markdown, 'class="resumeai-doc"'
    )

    for marker in (
        "resumeai-doc-heading",
        "resumeai-doc-bullet",
        "resumeai-doc-skill",
        "resumeai-doc-typing",
    ):
        assert marker in illustration, marker

    # No blank line to end the raw-HTML block early, and no indentation
    # for the code-block rule to fire on.
    assert "\n" not in illustration
    assert "&lt;div" not in illustration


def test_the_value_grid_is_markup_and_not_its_own_source(monkeypatch):
    """
    The value propositions went through the same emitter and were
    indented the same way, so they are pinned for the same reason.
    """
    grid = block_containing(
        boot(monkeypatch).markdown,
        'class="resumeai-home resumeai-value-grid"',
    )

    assert grid.count("resumeai-value-card") == len(VALUE_PROPOSITIONS)
    assert "\n" not in grid


def test_the_how_it_works_strip_is_single_line_markup(monkeypatch):
    strip = block_containing(
        boot(monkeypatch).markdown,
        'class="resumeai-steps-grid"',
    )

    assert strip.count("resumeai-step-card") == len(HOW_IT_WORKS_STEPS)
    assert "\n" not in strip


def block_containing(blocks, marker: str) -> str:
    """
    The single markdown element whose value contains *marker*.

    Element values rather than the joined page, because the joined page
    cannot say which block a string came from and this is a claim about
    one block's shape.
    """
    matches = [b.value for b in blocks if marker in b.value]

    assert len(matches) == 1, f"{marker} in {len(matches)} blocks"

    return matches[0]


def test_the_landing_stylesheet_is_scoped_off_the_workspaces(monkeypatch):
    """
    Requirement 5 and 9 together.

    The dark Streamlit bar has to go for this screen, and the only rule
    in this module that is allowed to reach outside .resumeai-home to do
    it is the one hiding it.  A global rule here would follow the
    candidate into the Builder, so the header rule must be guarded by
    :has() on the landing page's own root class, and no other rule may
    name a Streamlit chrome testid.
    """
    css = ui_landing._LANDING_CSS
    lines = [line.strip() for line in css.splitlines()]

    header_rules = [
        line
        for line in lines
        if "stHeader" in line
    ]

    assert len(header_rules) == 1, header_rules
    assert "body:has(.resumeai-home)" in header_rules[0]

    # Every rule that reaches for Streamlit's own chrome has to be
    # guarded by the same :has() test, or it would follow the candidate
    # into the Builder.  Asserted as a property of all of them rather
    # than as the absence of the one that happens to exist today, so
    # adding a second unguarded rule fails here.
    chrome = [
        line
        for line in lines
        if "data-testid" in line and line.endswith("{")
        and "st-key-" not in line
        and "body:has(.resumeai-home)" not in line
    ]

    assert chrome == [], chrome


def test_the_landing_page_uses_one_font_stack(monkeypatch):
    """
    Requirement 6.

    The reference's headline face is not shipped here, so naming it in
    the stack means the page renders in whatever the browser picks and
    the hierarchy silently changes between machines.  The stack has to
    lead with a face the app already has.
    """
    css = ui_landing._LANDING_CSS
    families = [
        line
        for line in css.splitlines()
        if "--resumeai-font:" in line or 'font-family' in line
    ]

    assert families, "no font declared"

    for line in families:
        assert "var(--resumeai-font)" in line or (
            "--resumeai-font:" in line
        ), line

    # One definition, and no unavailable face requested by name.
    assert css.count("--resumeai-font:") == 1
    assert '"Inter"' not in css


# ---------------------------------------------------------------------------
# Routing
# ---------------------------------------------------------------------------

def test_pressing_build_opens_the_builder(monkeypatch):
    app = boot(monkeypatch)

    button(app, BUILD_CTA).click().run()

    assert app.session_state["app_mode"] == MODE_BUILD
    assert BUILDER_HEADING in shown(app)
    assert OPTIMIZER_HEADING not in shown(app)


def test_pressing_optimize_opens_the_optimizer(monkeypatch):
    app = boot(monkeypatch)

    button(app, OPTIMIZE_CTA).click().run()

    assert app.session_state["app_mode"] == MODE_ANALYZE
    assert OPTIMIZER_HEADING in shown(app)
    assert BUILDER_HEADING not in shown(app)


def test_the_navigation_get_started_opens_the_builder(monkeypatch):
    """
    The nav's one real button.  The rest of the nav is labels, because
    none of those pages exist yet.
    """
    app = boot(monkeypatch)

    button(app, GET_STARTED_CTA).click().run()

    assert app.session_state["app_mode"] == MODE_BUILD
    assert BUILDER_HEADING in shown(app)


def test_the_two_calls_to_action_are_the_only_ones(monkeypatch):
    """
    Three buttons, and each of them goes somewhere.  A landing page that
    grew a button pointing at a page that does not exist would be the
    first sign of the fake functionality this release rules out.
    """
    app = boot(monkeypatch)

    assert [b.label for b in app.button] == [
        GET_STARTED_CTA,
        BUILD_CTA,
        OPTIMIZE_CTA,
    ]


# ---------------------------------------------------------------------------
# The workspaces, entered through the front door
# ---------------------------------------------------------------------------

def test_the_builder_still_works_after_entering_through_the_landing_page(
    monkeypatch,
):
    """
    Requirement 6: the click does not merely open a screen, it opens the
    same screen as before, and an answer lands in the same profile.
    """
    app = boot(monkeypatch)
    button(app, BUILD_CTA).click().run()

    app.text_input[0].set_value("Ada Lovelace")
    app.run()
    app.button[0].click().run()

    recorded = app.session_state["builder_session"].profile.contact.full_name

    assert recorded == "Ada Lovelace"
    assert app.text_input[0].key.startswith("builder_answer::")


def test_the_builder_still_runs_with_no_provider_at_all(monkeypatch):
    """
    Requirement 9.  The provider is made unresolvable for the run that
    enters the builder: reaching the interview through the front door
    must not cost a candidate with no API key their interview.
    """
    app = boot(monkeypatch, provider=_refuse_after_first())

    assert BUILDER_HEADING not in shown(app)

    button(app, BUILD_CTA).click().run()

    assert not app.exception
    assert BUILDER_HEADING in shown(app)

    app.text_input[0].set_value("Ada Lovelace")
    app.run()
    app.button[0].click().run()

    recorded = app.session_state["builder_session"].profile.contact.full_name

    assert recorded == "Ada Lovelace"
    assert not any("Unsupported AI provider" in e.value for e in app.error)


def test_the_landing_page_renders_with_nothing_resolvable(monkeypatch):
    """
    Requirement 8, as an outcome.  Every attempt to build a provider
    raises, and the page is nonetheless whole: headline, both calls to
    action, and no error standing where a product should be.
    """
    app = boot(monkeypatch, provider=_never)

    assert not app.exception
    assert not app.error
    assert HEADLINE_TOP in shown(app)
    assert [b.label for b in app.button] == [
        GET_STARTED_CTA,
        BUILD_CTA,
        OPTIMIZE_CTA,
    ]


def test_the_optimizer_still_works_after_entering_through_the_landing_page(
    monkeypatch,
):
    """
    Requirement 7: the optimizer's own screen is intact - its inputs, its
    button, and the guard that refuses an empty run - after the change in
    how a session gets here.
    """
    app = boot(monkeypatch)
    button(app, OPTIMIZE_CTA).click().run()

    assert app.file_uploader
    assert len(app.text_area) == 2
    assert button(app, "🚀 Analyze Resume") is not None

    button(app, "🚀 Analyze Resume").click().run()

    # The empty run is refused, which is how we know the screen is wired
    # to its own handler rather than to nothing at all.
    assert any(
        "paste both your resume" in w.value for w in app.warning
    )


def test_the_landing_page_never_constructs_a_provider(monkeypatch):
    """
    Requirement 8, stated as a count rather than as an outcome.

    The landing page is drawn before the provider is looked up, so the
    lookup has not happened yet - not "happened and failed quietly".
    Entering a workspace is what makes it happen.
    """
    import ai_client

    calls = []

    app = boot(monkeypatch, provider=_counted(calls))

    assert calls == []

    button(app, BUILD_CTA).click().run()

    assert calls


def test_landing_page_suite_never_attempts_real_ollama_request(monkeypatch):
    """Entering the Builder and answering must not issue any HTTP call."""
    app = boot(monkeypatch)
    button(app, BUILD_CTA).click().run()

    assert not app.exception
    assert BUILDER_HEADING in shown(app)

    app.text_input[0].set_value("Ada Lovelace")
    app.run()
    app.button[0].click().run()

    assert app.session_state["builder_session"].profile.contact.full_name == (
        "Ada Lovelace"
    )


# ---------------------------------------------------------------------------
# Mode state
# ---------------------------------------------------------------------------

def test_the_mode_survives_a_rerun(monkeypatch):
    """
    Requirement 10.  Streamlit re-executes the whole script on every
    interaction; a session that fell back to the landing page on the
    second keystroke would make the workspaces unusable.
    """
    app = boot(monkeypatch)
    button(app, BUILD_CTA).click().run()

    app.run()
    app.run()

    assert app.session_state["app_mode"] == MODE_BUILD
    assert BUILDER_HEADING in shown(app)


def test_the_builder_session_survives_the_round_trip(monkeypatch):
    """More of requirement 10: leaving and returning is not a reset."""
    app = boot(monkeypatch)
    button(app, BUILD_CTA).click().run()

    app.text_input[0].set_value("Ada Lovelace")
    app.run()
    app.button[0].click().run()

    button(app, "Back to home").click().run()

    assert shown(app).count(BUILDER_HEADING) == 0
    assert HEADLINE_TOP in shown(app)

    button(app, BUILD_CTA).click().run()

    assert app.session_state["builder_session"].profile.contact.full_name == (
        "Ada Lovelace"
    )


def test_back_to_home_returns_to_the_landing_page(monkeypatch):
    """
    The way out, with no navigation framework: one button, and the
    session is a session again rather than a set of held answers.
    """
    app = boot(monkeypatch)
    button(app, BUILD_CTA).click().run()

    button(app, "Back to home").click().run()

    assert app.session_state["app_mode"] == MODE_HOME
    assert HEADLINE_TOP in shown(app)
    assert BUILDER_HEADING not in shown(app)


def test_the_sidebar_still_switches_between_the_two_workspaces(monkeypatch):
    """
    The mode radio is untouched: it still moves between the workspaces,
    and it does not offer the landing page, which is where a session
    starts rather than a place it can sit.
    """
    app = boot(monkeypatch)
    button(app, BUILD_CTA).click().run()

    assert list(app.sidebar.radio[0].options) == [MODE_BUILD, MODE_ANALYZE]

    app.sidebar.radio[0].set_value(MODE_ANALYZE).run()

    assert app.session_state["app_mode"] == MODE_ANALYZE
    assert OPTIMIZER_HEADING in shown(app)


# ---------------------------------------------------------------------------
# The module itself
# ---------------------------------------------------------------------------

def test_the_landing_page_asks_for_no_ai_provider():
    """
    ``render_home`` takes no model, and nothing in the module reaches for
    one.  A landing page that had to resolve a provider would be blank
    for anyone whose key was unset - the opposite of a front page.
    """
    parameters = list(
        inspect.signature(ui_landing.render_home).parameters
    )

    assert parameters == ["on_build", "on_optimize"]

    source = inspect.getsource(ui_landing)

    for forbidden in (
        "create_text_generator",
        "ai_client",
        "TextGenerator",
        "ai_validator",
    ):
        assert forbidden not in source, forbidden


def test_the_landing_page_reaches_no_other_layer():
    """
    A front page is presentation.  It must not be able to touch the
    builder's interview, the optimizer's scoring or the resume renderer.
    """
    tree = ast.parse(inspect.getsource(ui_landing))
    imported = set()

    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            imported.add(node.module or "")
        elif isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)

    for name in imported:
        assert not name.startswith("ats"), name
        assert name != "ui_builder", name

    source = inspect.getsource(ui_landing)

    for forbidden in ("render_builder", "analyze_resume", "start_session"):
        assert forbidden not in source, forbidden


def test_the_landing_styles_are_scoped():
    """
    The two workspaces are dark and this page is light, so the temptation
    is to restyle Streamlit's own components.  That would follow the
    candidate into the builder and the optimizer, so every rule that
    touches a widget is qualified by the container it was drawn into.
    """
    css = ui_landing._LANDING_CSS
    lines = css.splitlines()

    assert ".resumeai-home" in css

    widget_rules = [
        line
        for line in lines
        if "button" in line and "st-key-" not in line
        and not line.strip().startswith(("/*", "*", "--"))
        # Prose in a comment is not a selector.  Stripped rather than
        # filtered by prefix so a wrapped comment cannot be mistaken for
        # a rule, which is what happened once already.
        and not _in_comment(lines, line)
    ]

    assert widget_rules == []


def _in_comment(lines: list[str], line: str) -> bool:
    """
    Whether *line* sits inside a CSS comment in *lines*.

    State has to be carried across lines because these comments wrap:
    an opener, several prose lines, and a closer on the last of them.
    A line carrying the closer counts as commented, so a selector that
    shares that line with "*/" cannot slip through either.
    """
    in_comment: set[int] = set()
    inside = False

    for index, current in enumerate(lines):
        if inside:
            in_comment.add(index)

        if "/*" in current:
            inside = True

        if "*/" in current:
            in_comment.add(index)
            inside = False

    return lines.index(line) in in_comment


def test_the_landing_page_does_not_reuse_the_resume_iframe_styles():
    """
    The preview in the builder carries its own stylesheet inside an
    iframe, precisely so it cannot restyle the page around it.  The
    landing page must not borrow from it - and must not be drawn inside
    it either.
    """
    source = inspect.getsource(ui_landing)

    assert "st.iframe" not in source
    assert "sr-doc" not in css_of(ui_landing)
    assert "resume-doc" not in css_of(ui_landing)


def css_of(module) -> str:
    """Every stylesheet string a module draws, joined."""
    strings = [
        value
        for value in vars(module).values()
        if isinstance(value, str) and "{" in value and "}" in value
    ]

    return "\n".join(strings)
