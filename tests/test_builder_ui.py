"""
The builder UI, driven as a real Streamlit app.

``ui_builder`` has no logic of its own to unit test - it draws a question,
collectes a widget value, and hands it to ``flow``.  What is worth
testing is the behaviour that only exists once Streamlit is actually
running: whether a widget key survives a rerun, whether a form submits,
whether the session outlives a re-execution of the script, and above all
whether the screen shows the question the flow says is next.

So these tests run the real app through ``AppTest`` rather than mocking
Streamlit out.  A mock would be asserting that the UI calls the methods
the test expects it to call, which is the one thing that cannot go wrong
in a test and the one thing most likely to be wrong in a browser.

Two things are checked here that the deterministic layers already cover,
and the duplication is deliberate.  ``answers`` proves it refuses a string
for a yes/no question, and ``flow`` proves a declined required question
stays pending.  What only the running app can show is that the UI never
*offers* the opportunity - that the radio is a radio, and that the
candidate is told why a question did not go away.
"""

import ast
import inspect
import pathlib

import pytest
from streamlit.testing.v1 import AppTest

import ui_builder
from ats.builder.questions import BUILDER_QUESTIONS
from ui_landing import BUILD_CTA, OPTIMIZE_CTA
from ui_test_helpers import button, shown

FIXTURE = pathlib.Path(__file__).parent / "builder_ui_fixture.py"
BROKEN_FIXTURE = (
    pathlib.Path(__file__).parent / "builder_ui_broken_fixture.py"
)
NO_PROVIDER_FIXTURE = (
    pathlib.Path(__file__).parent / "builder_ui_noprovider_fixture.py"
)
APP = pathlib.Path(__file__).parent.parent / "app.py"

# Answers keyed on field path, which is the only thing unique to a
# question - several sections reuse "location", "name" and "bullets".
VALUES = {
    "contact.full_name": "Ada Lovelace",
    "contact.email": "ada@example.test",
    "contact.phone": "+1-555-0100",
    "contact.location": "Austin, TX",
    "contact.linkedin": "linkedin.example/ada",
    "contact.website": "ada.example",
    "target_role": "Backend Developer",
    "experiences.company": "Acme",
    "experiences.role": "Engineer",
    "experiences.location": "Remote",
    "experiences.start_date": "2023",
    "experiences.end_date": "2022",
    "experiences.bullets": "Cut latency 40%\nOwned migration",
    "experiences.technologies": "Python, Redis",
    "education.institution": "State University",
    "education.degree": "BS",
    "projects.name": "Task Manager",
    "projects.description": "A CRUD API",
    "projects.bullets": "Built the endpoints",
    "projects.technologies": "Docker",
    "skills": "Python, FastAPI",
    "soft_skills": "Mentoring",
    "certifications.name": "AWS Cloud Practitioner",
    "certifications.issuer": "Amazon",
}


# ---------------------------------------------------------------------------
# Driving the app
# ---------------------------------------------------------------------------

def boot(script=FIXTURE):
    app = AppTest.from_file(str(script), default_timeout=30)
    app.run()

    return app


def session(app):
    return app.session_state["builder_session"]


def field(app):
    """The field path of the question currently on screen."""
    return app.text[0].value[len("FIELD="):]


def kind(app):
    return app.text[1].value[len("KIND="):]


def warnings(app):
    return [w.value for w in app.warning]


def downloads(app):
    return app.get("download_button")


def step(app, answer=None, overrides=None):
    """
    Answer the question on screen once.

    ``answer`` overrides everything; ``overrides`` replaces the default
    table for the paths it names, which is how a second job gets
    different values from the first.
    """
    path = field(app)
    table = {**VALUES, **(overrides or {})}

    if answer is None:
        answer = table.get(path, "")

    if app.radio:
        if answer not in ("Yes", "No"):
            answer = "No"
        app.radio[0].set_value(answer)
    elif app.text_area:
        app.text_area[0].set_value(answer)
    else:
        app.text_input[0].set_value(answer)

    app.run()
    app.button[0].click().run()

    return app


def drain(app, limit=45, decline=False, overrides=None):
    """Answer until the flow has no question left."""
    for _ in range(limit):
        if field(app) == "":
            return app
        app = step(
            app,
            answer="" if decline else None,
            overrides=overrides,
        )

    raise AssertionError(f"flow never drained; stuck on {field(app)!r}")


def goto(app, path, limit=45):
    """Answer until *path* is the question on screen."""
    for _ in range(limit):
        if field(app) == path:
            return app
        app = step(app)

    raise AssertionError(f"never reached {path!r}; stuck on {field(app)!r}")


def answer_yes_to_gate(app, overrides=None):
    """
    Reopen the experience gate on a finished profile and answer it.

    A complete profile has no question on screen, so the only way back to
    the gate is the button the UI provides for exactly that.
    """
    button(app, "Change my answer about work experience").click().run()

    assert field(app) == "has_experience"

    return step(app, answer="Yes", overrides=overrides)


def complete_interview(app, overrides=None):
    """Answer everything, with work experience declined."""
    app = goto(app, "has_experience")
    app = step(app, answer="No", overrides=overrides)

    return drain(app)


# ---------------------------------------------------------------------------
# The loop
# ---------------------------------------------------------------------------

def test_the_first_question_is_the_full_name():
    assert field(boot()) == "contact.full_name"


def test_answering_advances_to_the_next_question():
    app = step(boot(), answer="Ada Lovelace")

    assert field(app) == "contact.email"
    assert session(app).profile.contact.full_name == "Ada Lovelace"


def test_answers_survive_a_rerun():
    """
    Streamlit re-executes the whole script on every interaction and
    rebuilds every widget.  If the session were held anywhere else, the
    profile would reset on the second keystroke.
    """
    app = step(boot(), answer="Ada Lovelace")
    app.run()

    assert session(app).profile.contact.full_name == "Ada Lovelace"


def test_the_whole_interview_reaches_a_complete_profile():
    app = complete_interview(boot())

    assert session(app).complete is True
    assert field(app) == ""


def test_the_session_lives_under_the_name_the_architecture_names():
    from ats.builder import BuilderSession

    app = boot()

    assert isinstance(app.session_state["builder_session"], BuilderSession)
    assert ui_builder.SESSION_KEY == "builder_session"


# ---------------------------------------------------------------------------
# A question that will not go away
# ---------------------------------------------------------------------------

def test_declining_a_required_question_explains_itself():
    app = step(boot(), answer="Ada Lovelace")
    app = step(app, answer="")

    assert warnings(app) == [
        "This one is needed before the resume can be built."
    ]


def test_a_declined_required_question_is_asked_again():
    app = step(boot(), answer="Ada Lovelace")
    app = step(app, answer="")

    assert field(app) == "contact.email"


def test_a_declined_required_question_writes_nothing():
    app = step(boot(), answer="Ada Lovelace")
    app = step(app, answer="")

    assert session(app).profile.contact.email == ""


def test_answering_after_a_decline_moves_on():
    app = step(boot(), answer="Ada Lovelace")
    app = step(app, answer="")
    app = step(app, answer="ada@example.test")

    assert field(app) == "contact.phone"
    assert session(app).profile.contact.email == "ada@example.test"


def test_a_stale_warning_does_not_survive_into_the_next_question():
    """
    The notice is stored for the rerun that follows a refusal.  Left
    alone it would greet the candidate with the previous question's
    complaint.
    """
    app = step(boot(), answer="Ada Lovelace")
    app = step(app, answer="")
    app = step(app, answer="ada@example.test")

    assert warnings(app) == []


def test_optional_questions_may_be_declined_in_silence():
    app = step(boot(), answer="Ada Lovelace")
    app = step(app, answer="ada@example.test")
    app = step(app, answer="")  # phone, optional

    assert warnings(app) == []
    assert field(app) == "contact.location"
    assert session(app).profile.contact.phone == ""


# ---------------------------------------------------------------------------
# Yes/no questions
# ---------------------------------------------------------------------------

def test_a_yes_no_question_is_drawn_as_a_radio():
    app = goto(boot(), "has_experience")

    assert kind(app) == "bool"
    assert app.radio
    assert not app.text_input
    assert not app.text_area


def test_an_unanswered_yes_no_question_is_refused():
    app = goto(boot(), "has_experience")
    app.button[0].click().run()  # submitted with the radio untouched

    assert warnings(app) == ["Choose Yes or No to answer this one."]


def test_an_unanswered_yes_no_question_records_nothing():
    app = goto(boot(), "has_experience")
    app.button[0].click().run()

    assert session(app).profile.has_experience is None
    assert field(app) == "has_experience"


def test_a_yes_no_answer_is_stored_as_a_real_bool():
    app = goto(boot(), "has_experience")
    app = step(app, answer="Yes")

    assert session(app).profile.has_experience is True
    assert not isinstance(session(app).profile.has_experience, str)


def test_answering_no_records_false_not_an_empty_string():
    app = goto(boot(), "has_experience")
    app = step(app, answer="No")

    assert session(app).profile.has_experience is False


def test_answering_no_skips_the_experience_questions():
    app = goto(boot(), "has_experience")
    app = step(app, answer="No")

    assert field(app) != "experiences.company"


# ---------------------------------------------------------------------------
# The AI
# ---------------------------------------------------------------------------

def test_the_question_is_reworded_by_the_assistant():
    app = boot()

    assert "Could you tell me a bit more about that?" in shown(app)


def test_the_assistant_is_called_once_per_question_not_once_per_rerun():
    """
    The whole point of caching the wording.  Streamlit re-runs on every
    keystroke, so an uncached call would send the same prompt dozens of
    times per question and let the wording change mid-answer.
    """
    app = goto(boot(), "contact.email")
    calls_on_arrival = app.session_state["fixture_generator_calls"]

    app.text_input[0].set_value("a")
    app.run()
    app.run()
    app.run()

    assert app.session_state["fixture_generator_calls"] == calls_on_arrival


def test_the_first_question_costs_one_call():
    assert boot().session_state["fixture_generator_calls"] == 1


def test_each_new_question_costs_exactly_one_more_call():
    app = boot()
    before = app.session_state["fixture_generator_calls"]

    app = step(app, answer="Ada Lovelace")

    # One for the new question, and none for the old one being re-rendered.
    assert app.session_state["fixture_generator_calls"] == before + 1


def test_a_yes_no_question_costs_no_call():
    """
    ``Interviewer.ask`` returns yes/no questions untouched without calling
    the model, so arriving at one must not spend a call.
    """
    app = goto(boot(), "target_role")
    before = app.session_state["fixture_generator_calls"]

    # Answering the role moves to the yes/no question and draws it.
    app = step(app)

    assert field(app) == "has_experience"
    assert app.session_state["fixture_generator_calls"] == before


def test_a_failing_provider_still_advances_the_interview():
    app = goto(boot(BROKEN_FIXTURE), "has_experience")
    app = step(app, answer="Yes")

    assert field(app) == "experiences.company"
    assert session(app).profile.has_experience is True


def test_a_failing_provider_falls_back_to_the_written_question():
    app = boot(BROKEN_FIXTURE)

    assert "What is your full name?" in shown(app)
    assert any("Shown as written" in c.value for c in app.caption)


# ---------------------------------------------------------------------------
# No provider at all
# ---------------------------------------------------------------------------
#
# ``_build_generator`` returns None when the selected provider cannot be
# resolved, and app.py hands that None straight to the builder.  These
# cover that path, because it is the one the app now depends on: the
# interview has to be completable with no model reachable whatsoever.

def test_the_interview_opens_with_no_provider():
    app = boot(NO_PROVIDER_FIXTURE)

    assert field(app) == "contact.full_name"
    assert not app.exception


def test_the_written_question_is_used_with_no_provider():
    app = boot(NO_PROVIDER_FIXTURE)

    assert "What is your full name?" in shown(app)
    assert any("Shown as written" in c.value for c in app.caption)


def test_answers_are_recorded_with_no_provider():
    app = boot(NO_PROVIDER_FIXTURE)
    app = step(app, answer="Ada Lovelace")

    assert session(app).profile.contact.full_name == "Ada Lovelace"
    assert field(app) == "contact.email"


def test_a_yes_no_question_is_still_answered_with_no_provider():
    app = goto(boot(NO_PROVIDER_FIXTURE), "has_experience")
    app = step(app, answer="No")

    assert session(app).profile.has_experience is False


def test_the_whole_interview_completes_with_no_provider():
    app = complete_interview(boot(NO_PROVIDER_FIXTURE))

    assert session(app).complete is True
    assert app.text[1].value == "COMPLETE=True"
    resume_downloads = [
        d for d in downloads(app) if d.label.startswith("Download resume")
    ]
    assert len(resume_downloads) == 2
    assert any(d.label == "Download draft (.json)" for d in downloads(app))


def test_an_interviewer_with_no_generator_never_raises():
    """
    The guard is the point.  Without it ``None.generate`` raises
    AttributeError, which is a bug rather than a provider being down, and
    the interview would die on the first question.
    """
    from ats.builder import Interviewer, start_session
    from ats.builder.questions import question_for

    result = Interviewer(None).ask(
        question_for("contact.full_name"), start_session()
    )

    assert result.text == "What is your full name?"
    assert result.used_ai is False
    assert result.error == "No AI provider is configured."


# ---------------------------------------------------------------------------
# app.py wiring
# ---------------------------------------------------------------------------
#
# app.py opens on the landing page now, so every one of these has to
# enter the builder the way a candidate does: by pressing the button.
# The landing page itself is covered in ``test_landing_page``.

def _refuse_after_the_sidebar_has_looked(monkeypatch):
    """
    Make the app's composition root see an unresolvable provider.

    ``create_text_generator`` has two callers, and only one of them is the
    thing under test.  The sidebar calls it through
    ``_effective_model_for`` just to learn a provider's default model
    name, and that call is not guarded, so a blanket "always raise" would
    fail on the sidebar rather than on the branch being checked.  The
    first call therefore succeeds and every later one raises, which is
    what an unresolvable provider looks like from the composition root.
    """
    import ai_client

    calls = {"n": 0}

    def refuse_after_first(*args, **kwargs):
        calls["n"] += 1

        if calls["n"] == 1:
            return ai_client.OllamaTextGenerator()

        raise RuntimeError("no provider configured")

    monkeypatch.setattr(
        ai_client, "create_text_generator", refuse_after_first
    )


def open_builder(monkeypatch):
    """The real app.py, walked in from the landing page to the builder."""
    _refuse_after_the_sidebar_has_looked(monkeypatch)

    app = AppTest.from_file(str(APP), default_timeout=60)
    app.run()
    button(app, BUILD_CTA).click().run()

    return app


def test_pressing_build_opens_the_builder(monkeypatch):
    """
    The product's front door: landing page, one click, builder.  Asserted
    on the real app.py with nothing seeded into session_state, because the
    point is that the session starts on the landing page.
    """
    app = open_builder(monkeypatch)

    assert app.session_state["app_mode"] == "Build a resume"
    assert app.radio[0].options[0] == "Build a resume"
    assert any("Build your resume" in m.value for m in app.markdown)
    assert not any("Analyze Resume" in m.value for m in app.markdown)


def test_the_builder_the_app_shows_is_usable(monkeypatch):
    """
    The default has to be a working screen, not just the right label.
    """
    app = open_builder(monkeypatch)

    app.text_input[0].set_value("Ada Lovelace")
    app.run()
    app.button[0].click().run()

    assert app.session_state["builder_session"].profile.contact.full_name == (
        "Ada Lovelace"
    )


def test_app_py_runs_the_builder_even_with_no_provider(monkeypatch):
    """
    The integration bug this guards: the builder branch used to sit below
    the "no generator" error, so an unresolvable provider stopped the
    page before the builder drew anything - even though the builder works
    without a provider and the optimizer does not.
    """
    app = open_builder(monkeypatch)

    assert not app.exception
    assert not any("Unsupported AI provider" in e.value for e in app.error)
    assert any("Build your resume" in m.value for m in app.markdown)
    assert app.text_input[0].key.startswith("builder_answer::")


def test_the_builder_the_app_shows_can_be_answered(monkeypatch):
    """
    Not just "it rendered".  The whole point of the ordering is that the
    interview is usable, so the page has to accept an answer and record it
    with no provider in reach.
    """
    app = open_builder(monkeypatch)

    app.text_input[0].set_value("Ada Lovelace")
    app.run()
    app.button[0].click().run()

    recorded = app.session_state["builder_session"].profile.contact.full_name

    assert recorded == "Ada Lovelace"


def test_app_py_still_refuses_to_run_the_optimizer_with_no_provider(
    monkeypatch,
):
    """
    The other half of the ordering: moving the branch must not have
    weakened the optimizer, whose every output is generated.
    """
    _refuse_after_the_sidebar_has_looked(monkeypatch)

    app = AppTest.from_file(str(APP), default_timeout=60)
    app.run()
    button(app, OPTIMIZE_CTA).click().run()

    assert app.session_state["app_mode"] == "Analyze a resume"
    assert any("Unsupported AI provider" in e.value for e in app.error)
    assert not any("Build your resume" in m.value for m in app.markdown)


# ---------------------------------------------------------------------------
# More than one of something
# ---------------------------------------------------------------------------

def test_adding_a_second_job_asks_about_that_job_in_full():
    """
    The bug this guards: a new experience entry satisfies
    ``profile_missing_fields`` after a company and a role, so the profile
    reads as complete while the job has no dates and no accomplishments.
    The UI has to keep asking on the strength of the question existing,
    not on the profile being complete.
    """
    app = complete_interview(boot())

    app = answer_yes_to_gate(app)
    button(app, "Add another job").click().run()

    asked = []

    for _ in range(10):
        if field(app) == "":
            break
        asked.append(field(app))
        app = step(app, overrides={
            "experiences.company": "Globex",
            "experiences.role": "Analyst",
        })

    assert asked == [
        "experiences.company",
        "experiences.role",
        "experiences.location",
        "experiences.start_date",
        "experiences.is_current",
        "experiences.end_date",
        "experiences.bullets",
        "experiences.technologies",
    ]


def test_a_second_job_does_not_inherit_the_first_jobs_answers():
    app = complete_interview(boot())
    app = answer_yes_to_gate(app)

    button(app, "Add another job").click().run()

    assert app.text_input[0].value == ""


def test_two_jobs_both_reach_the_profile():
    app = complete_interview(boot())
    app = answer_yes_to_gate(app)
    button(app, "Add another job").click().run()
    app = drain(app, limit=15, overrides={
        "experiences.company": "Globex",
        "experiences.role": "Analyst",
    })

    companies = [e.company for e in session(app).profile.experiences]

    assert companies == ["Globex"]


def test_two_jobs_both_reach_the_resume():
    from ats.builder import render_resume_sections

    app = complete_interview(boot())
    app = answer_yes_to_gate(app)
    button(app, "Add another job").click().run()
    app = drain(app, limit=15, overrides={
        "experiences.company": "Globex",
        "experiences.role": "Analyst",
    })

    sections = render_resume_sections(session(app).profile)
    experience = next(s for s in sections if s.heading == "EXPERIENCE")

    assert [e.title for e in experience.entries] == ["Globex"]


def test_declining_the_first_field_of_a_new_entry_is_accepted():
    """
    ``flow._stays_pending`` treats a declined required question in a
    section that has not been started as declining the whole section,
    because there is no entry for it to belong to.  The UI has to let
    that through: a "required means mandatory" check on the UI side would
    strand a candidate on the first question of the section for ever,
    with no way past it and no way to say they meant to skip it.
    """
    app = complete_interview(boot())
    app = answer_yes_to_gate(app)
    button(app, "Add another job").click().run()

    app = step(app, answer="")  # company, the first field of a new entry

    assert field(app) == "experiences.role"
    assert session(app).profile.experiences == []
    assert warnings(app) == []


def test_a_required_question_with_an_entry_open_does_not_let_go():
    """
    The other side of the same rule, and the reason it exists: once an
    entry exists, a required field belongs to it, so declining leaves the
    question in place rather than dropping a half-written job on the
    resume.
    """
    app = goto(boot(), "has_experience")
    app = step(app, answer="Yes")
    app = goto(app, "experiences.bullets")

    app = step(app, answer="")

    assert field(app) == "experiences.bullets"
    assert session(app).profile.experiences[0].bullets == []
    assert any("needed before" in w for w in warnings(app))


def test_adding_a_job_while_the_gate_says_no_does_nothing():
    """
    ``next_question`` filters the whole experience block out while
    ``has_experience`` is not True, so reopening the section cannot
    produce a question.  Doing nothing is correct; the candidate has a
    button for the gate itself.
    """
    app = complete_interview(boot())
    before = field(app)

    button(app, "Add another job").click().run()

    assert field(app) == before


def test_the_experience_gate_can_be_answered_again():
    app = complete_interview(boot())

    button(app, "Change my answer about work experience").click().run()

    assert field(app) == "has_experience"
    assert session(app).profile.has_experience is None
    assert session(app).complete is False


def test_answering_the_gate_again_lets_jobs_be_added():
    app = complete_interview(boot())
    button(app, "Change my answer about work experience").click().run()
    app = step(app, answer="Yes")

    button(app, "Add another job").click().run()

    assert field(app) == "experiences.company"


# ---------------------------------------------------------------------------
# Running out of questions
# ---------------------------------------------------------------------------

def test_an_incomplete_profile_reports_what_is_missing():
    """
    Every question answered, but the profile short of an experience entry
    behind a "yes" to the gate.  ``flow`` cannot reach this state on its
    own - the experience section's yes/no question forces an entry, so
    there is no way to run out of questions while short of one - but a
    profile can arrive here from a saved draft, and the screen must not
    present it as finished.
    """
    app = complete_interview(boot())
    app.session_state["fixture_break_experience"] = True
    app.run()

    assert field(app) == ""
    assert session(app).profile.has_experience is True
    assert session(app).profile.experiences == []
    assert any("no more questions" in w for w in warnings(app))
    assert "experiences" in shown(app)
    assert not [
        d for d in downloads(app) if d.label.startswith("Download resume")
    ]


# ---------------------------------------------------------------------------
# The result
# ---------------------------------------------------------------------------

def test_a_complete_profile_shows_the_resume():
    app = complete_interview(boot())

    assert session(app).complete is True
    resume_downloads = [
        d for d in downloads(app) if d.label.startswith("Download resume")
    ]
    assert len(resume_downloads) == 2
    assert any(d.label == "Download draft (.json)" for d in downloads(app))


def test_the_pdf_download_is_offered():
    """
    The bytes themselves are covered by ``test_builder_render``; what the
    UI owns is offering them under the right name and type.  AppTest
    replaces the payload with a mock media path, so the content is not
    readable from here.
    """
    app = complete_interview(boot())
    pdf = next(d for d in downloads(app) if d.label == "Download resume (PDF)")
    html = next(d for d in downloads(app) if d.label == "Download resume (HTML)")

    assert pdf.label == "Download resume (PDF)"
    assert pdf.url.endswith(".pdf")
    assert html.url.endswith(".html")


def test_the_preview_is_sandboxed_from_the_page():
    """
    The resume carries its own stylesheet.  Injected into the app's DOM it
    could restyle the surrounding page, so it goes into an iframe.
    """
    source = inspect.getsource(ui_builder)

    assert "st.iframe" in source
    assert "unsafe_allow_html" not in source


def test_the_recorder_writes_only_through_the_flow():
    """
    ``submit_answer`` is the only path from the screen to the profile,
    except for the one documented reset of the experience gate.
    """
    tree = ast.parse(inspect.getsource(ui_builder))

    called = [
        getattr(node.func, "id", None) or getattr(node.func, "attr", None)
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
    ]

    assert called.count("submit_answer") == 1
    assert "apply_answer" not in called


def test_start_over_clears_everything():
    app = complete_interview(boot())

    button(app, "Start over").click().run()

    assert session(app).profile.contact.full_name == ""
    assert session(app).profile.experiences == []
    assert session(app).asked == set()
    assert session(app).transcript == []
    assert session(app).complete is False
    assert field(app) == "contact.full_name"


# ---------------------------------------------------------------------------
# The module itself
# ---------------------------------------------------------------------------

def test_the_ui_calls_no_ai_provider_itself():
    """
    ``interviewer`` is the only thing in the builder allowed to talk to a
    model, and the UI must not go around it.
    """
    tree = ast.parse(inspect.getsource(ui_builder))

    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            name = getattr(node.func, "attr", "")
            assert name != "generate", "the UI must not call a generator"


def test_the_ui_does_not_reach_into_the_ats_scoring_code():
    imported = set()

    for node in ast.walk(ast.parse(inspect.getsource(ui_builder))):
        if isinstance(node, ast.ImportFrom):
            imported.add(node.module or "")
        elif isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)

    for name in imported:
        assert not name.startswith("ats.models"), name
        assert name not in {"ats_utils", "ai_validator", "response_parser"}
        assert not name.startswith("ats.rewrite")


def test_the_ui_asks_in_the_order_the_question_script_specifies():
    """
    Which question comes next is ``flow``'s decision, and the order in
    ``BUILDER_QUESTIONS`` is the specification.  The UI is checked
    behaviourally rather than by reading its source: walk the whole
    interview and the order the screen actually asked in has to be the
    order the script declares.  A UI that quietly reordered questions
    would pass a source check and fail this one.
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

    expected = [
        q.field_path for q in BUILDER_QUESTIONS
    ]

    assert asked == expected


@pytest.mark.parametrize("name", [
    "_reopen_section",
    "_reopen_experience_gate",
    "_wording",
    "_submit_turn",
])
def test_the_helper_that_owns_each_behaviour_exists(name):
    assert callable(getattr(ui_builder, name))


# ---------------------------------------------------------------------------
# Edit answered fields and remove repeatable entries
# ---------------------------------------------------------------------------

def test_reopen_answered_top_level_field_and_overwrite_value():
    app = step(boot(), answer="Ada Lovelace")
    app = step(app, answer="ada@example.test")

    assert field(app) == "contact.phone"
    assert session(app).profile.contact.full_name == "Ada Lovelace"

    edit_select = next(
        sb for sb in app.selectbox if sb.key == "builder_edit_field_select"
    )
    edit_select.set_value("contact.full_name").run()

    reanswer_btn = next(
        b for b in app.button if b.key == "builder_reanswer_field"
    )
    reanswer_btn.click().run()

    assert field(app) == "contact.full_name"
    app = step(app, answer="Grace Hopper")

    assert session(app).profile.contact.full_name == "Grace Hopper"
    # Returns to the next unanswered question (contact.phone).
    assert field(app) == "contact.phone"


def test_remove_repeatable_entry_updates_profile_and_completion():
    app = goto(boot(), "has_experience")
    app = step(app, answer="Yes")
    app = goto(app, "experiences.bullets")
    app = step(app, answer="Cut latency 40%")
    app = goto(app, "education.institution")

    assert len(session(app).profile.experiences) == 1

    remove_btn = next(
        b for b in app.button if b.key == "builder_remove::experiences::0"
    )
    remove_btn.click().run()

    assert session(app).profile.experiences == []
    assert session(app).complete is False
    assert not app.exception
    # Next turn continues cleanly without error.
    app = step(app, answer="State University")
    assert session(app).profile.education[0].institution == "State University"
