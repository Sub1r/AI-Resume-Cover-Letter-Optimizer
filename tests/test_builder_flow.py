"""
Tests for the deterministic flow layer.

Two things are being protected here.  The first is order: the flow walks
BUILDER_QUESTIONS and nothing else, so a change in what gets asked is a
change in the specification and has to be visible.  The second is
separation: selection reads, it does not write, and the profile only
grows when the candidate actually says something.

Every test drives the flow with fixed answers and no provider, which is
the point of the layer existing in this form.
"""

import ast
import copy
import inspect

import pytest

from ats.builder import flow as flow_module
from ats.builder.completeness import profile_is_complete
from ats.builder.flow import (
    NextQuestion,
    begin_entry,
    next_question,
    submit_answer,
    update_completion,
)
from ats.builder.models import (
    ProfileCertification,
    ProfileEducation,
    ProfileExperience,
    ProfileProject,
)
from ats.builder.questions import BOOL, BUILDER_QUESTIONS, question_for
from ats.builder.session import start_session


UNSET = object()


def q(path: str):
    return question_for(path)


def sensible(question) -> object:
    """A valid answer for *question*, of the right type."""
    return True if question.value_kind == BOOL else "value"


def answer_current(session, answer=UNSET) -> None:
    """One turn: take the next question and answer it."""
    step = next_question(session)

    assert step is not None, "flow ran out of questions unexpectedly"

    if answer is UNSET:
        answer = sensible(step.question)

    submit_answer(session, step.question, answer)


def answer_until(session, path: str, answer=UNSET) -> None:
    """
    Walk forward until *path* is the next question, then answer it.

    Intervening questions get a valid filler, so a test can state the
    one field it cares about instead of depending on the exact order of
    everything before it.
    """
    while True:
        step = next_question(session)

        assert step is not None, f"ran out of questions before {path}"

        if step.question.field_path == path:
            if answer is UNSET:
                answer = sensible(step.question)
            submit_answer(session, step.question, answer)

            return

        submit_answer(session, step.question, sensible(step.question))


def answer_everything(session, overrides=None) -> None:
    """Run the whole interview, answering every question validly."""
    overrides = overrides or {}

    while next_question(session) is not None:
        step = next_question(session)
        submit_answer(
            session,
            step.question,
            overrides.get(step.question.field_path, sensible(step.question)),
        )


# The five answers that make a profile complete on their own, for a
# candidate with no experience and nothing to list.
MINIMAL_ANSWERS = {
    "contact.full_name": "Ada Lovelace",
    "contact.email": "ada@example.test",
    "target_role": "Backend Developer",
    "has_experience": False,
    "skills": "Python, FastAPI",
}


def minimal_complete_session(overrides=None, stop_after=None):
    """
    A session that walked the whole list and finished complete.

    Every question not named is skipped with an empty answer, which is
    what a candidate with no projects or certifications does.  Skipping
    rather than filling is the only way to reach the end of the flow
    without accidentally building a full profile.

    ``stop_after`` halts as soon as the named questions have been
    answered, for tests that want to inspect a half-finished interview.

    The step ceiling is a guard, not a timeout: a flow that stops making
    progress would otherwise hang the suite, and a hang is a much worse
    failure than an assertion.
    """
    session = start_session()
    answers = {**MINIMAL_ANSWERS, **(overrides or {})}
    stop_after = set(stop_after or ())
    steps = 0

    while True:
        step = next_question(session)

        if step is None:
            return session

        steps += 1
        assert steps <= len(BUILDER_QUESTIONS) * 4, "flow made no progress"

        path = step.question.field_path

        if path in answers:
            answer = answers[path]
        elif step.question.value_kind == BOOL:
            answer = False
        else:
            answer = ""

        submit_answer(session, step.question, answer)

        if path in stop_after:
            return session


# ---------------------------------------------------------------------------
# First question
# ---------------------------------------------------------------------------

def test_the_first_question_is_the_first_in_the_specification():
    step = next_question(start_session())

    assert step is not None
    assert step.question is BUILDER_QUESTIONS[0]
    assert step.question.field_path == "contact.full_name"


def test_the_first_question_has_no_entry():
    assert next_question(start_session()).entry is None


def test_next_question_returns_a_next_question_object():
    assert isinstance(next_question(start_session()), NextQuestion)


def test_next_question_is_deterministic():
    paths = {
        next_question(start_session()).question.field_path
        for _ in range(5)
    }

    assert paths == {"contact.full_name"}


# ---------------------------------------------------------------------------
# Selection does not mutate
# ---------------------------------------------------------------------------

def test_selection_does_not_mutate_the_profile():
    session = start_session()
    before = copy.deepcopy(session.profile)

    next_question(session)

    assert session.profile == before


def test_selection_does_not_mutate_the_session():
    session = start_session()
    before = copy.deepcopy(session)

    next_question(session)

    assert session == before


def test_selection_does_not_mark_anything_asked():
    session = start_session()

    next_question(session)

    assert session.asked == set()
    assert session.current_field_path == ""
    assert session.transcript == []


def test_selection_creates_no_entries():
    session = start_session()

    next_question(session)

    assert session.profile.experiences == []
    assert session.profile.education == []
    assert session.profile.projects == []
    assert session.profile.certifications == []


def test_selection_is_idempotent():
    session = start_session()

    first = next_question(session)
    second = next_question(session)

    assert first.question is second.question


# ---------------------------------------------------------------------------
# Advancing
# ---------------------------------------------------------------------------

def test_answering_advances_to_the_next_question():
    session = start_session()

    submit_answer(session, next_question(session).question, "Ada Lovelace")

    assert next_question(session).question.field_path == "contact.email"


def test_asked_questions_are_not_repeated():
    session = start_session()

    seen = []
    for _ in range(3):
        seen.append(next_question(session).question.field_path)
        answer_current(session)

    assert seen == [
        "contact.full_name",
        "contact.email",
        "contact.phone",
    ]


def test_the_flow_walks_the_whole_list_in_order():
    session = start_session()
    seen = []

    while next_question(session) is not None:
        step = next_question(session)
        seen.append(step.question.field_path)
        submit_answer(session, step.question, sensible(step.question))

    assert seen == [question.field_path for question in BUILDER_QUESTIONS]


def test_the_flow_runs_out_and_returns_none():
    session = start_session()
    answer_everything(session)

    assert next_question(session) is None


def test_current_field_path_tracks_the_question_just_answered():
    session = start_session()

    submit_answer(session, q("contact.full_name"), "Ada")

    assert session.current_field_path == "contact.full_name"


def test_asked_records_the_field_path():
    session = start_session()

    submit_answer(session, q("contact.full_name"), "Ada")

    assert session.asked == {"contact.full_name"}


def test_a_rejected_answer_leaves_the_question_pending():
    """
    The answer is written before the question is marked asked, so a
    refused value leaves the question still to be asked rather than
    silently skipped.
    """
    session = start_session()

    with pytest.raises(TypeError):
        submit_answer(session, q("has_experience"), "yes")

    assert "has_experience" not in session.asked
    assert session.profile.has_experience is None


# ---------------------------------------------------------------------------
# has_experience gate
# ---------------------------------------------------------------------------

def test_the_gate_is_asked_before_any_experience_question():
    session = start_session()
    order = []

    while next_question(session) is not None:
        step = next_question(session)
        order.append(step.question.field_path)
        submit_answer(session, step.question, sensible(step.question))

    assert order.index("has_experience") < order.index("experiences.company")


def test_experience_questions_wait_for_the_gate():
    """
    None means the question is still to be answered.  Because the gate
    sits earlier in the list, the scan reaches it first and no experience
    entry can appear first.
    """
    session = start_session()

    while next_question(session).question.field_path != "has_experience":
        answer_current(session)

    assert session.profile.has_experience is None
    assert session.profile.experiences == []


def test_has_experience_false_skips_the_experience_section():
    session = start_session()

    while next_question(session) is not None:
        step = next_question(session)

        assert not step.question.field_path.startswith("experiences.")
        assert not isinstance(step.entry, ProfileExperience)

        value = False if step.question.field_path == "has_experience" \
            else sensible(step.question)
        submit_answer(session, step.question, value)

    assert session.profile.has_experience is False
    assert session.profile.experiences == []


def test_has_experience_false_leaves_no_experience_questions_asked():
    session = start_session()
    answer_everything(session, {"has_experience": False})

    assert not any(
        path.startswith("experiences.") for path in session.asked
    )


def test_has_experience_false_is_not_stored_as_asked_for_the_section():
    """
    Skipped questions are filtered, not marked.  Nothing has to be undone
    if the candidate changes their mind.
    """
    session = start_session()
    answer_until(session, "has_experience", False)

    assert session.profile.experiences == []
    assert "experiences.company" not in session.asked


def test_a_candidate_with_no_experience_can_complete():
    session = minimal_complete_session()

    assert session.profile.has_experience is False
    assert profile_is_complete(session.profile) is True
    assert session.complete is True


def test_has_experience_true_starts_the_experience_section():
    session = start_session()
    answer_until(session, "has_experience", True)

    step = next_question(session)

    assert step.question.field_path == "experiences.company"
    assert step.entry is None


def test_has_experience_true_creates_one_entry():
    session = start_session()
    answer_until(session, "has_experience", True)
    answer_until(session, "experiences.company", "Acme")

    assert len(session.profile.experiences) == 1
    assert session.profile.experiences[0].company == "Acme"


def test_the_whole_experience_section_uses_one_entry():
    session = start_session()
    answer_until(session, "has_experience", True)

    expected = [
        question.field_path for question in BUILDER_QUESTIONS
        if question.field_path.startswith("experiences.")
    ]

    seen = []
    for _ in expected:
        step = next_question(session)
        seen.append(step.question.field_path)
        submit_answer(session, step.question, sensible(step.question))

    assert seen == expected
    assert len(session.profile.experiences) == 1
    assert session.profile.experiences[0].company == "value"
    assert session.profile.experiences[0].technologies == ["value"]


def test_experience_fields_land_on_the_entry_not_the_profile():
    session = start_session()
    answer_until(session, "has_experience", True)
    answer_until(session, "experiences.company", "Acme")

    assert not hasattr(session.profile, "company")
    assert session.profile.experiences[0].company == "Acme"


# ---------------------------------------------------------------------------
# The active entry
# ---------------------------------------------------------------------------

def test_the_active_entry_is_preserved_across_questions():
    session = start_session()
    answer_until(session, "has_experience", True)
    answer_until(session, "experiences.company", "Acme")

    entry = session.current_entry

    assert entry is session.profile.experiences[0]

    answer_until(session, "experiences.role", "Backend Engineer")

    assert session.current_entry is entry
    assert entry.role == "Backend Engineer"


def test_a_preserved_entry_is_offered_with_the_next_question():
    session = start_session()
    answer_until(session, "has_experience", True)
    answer_until(session, "experiences.company", "Acme")

    step = next_question(session)

    assert step.question.field_path == "experiences.role"
    assert step.entry is session.profile.experiences[0]


def test_the_entry_is_reported_before_the_section_has_started():
    session = start_session()
    answer_until(session, "has_experience", True)

    assert next_question(session).entry is None


def test_begin_entry_creates_and_returns_the_entry():
    session = start_session()

    entry = begin_entry(session, q("experiences.company"))

    assert isinstance(entry, ProfileExperience)
    assert session.current_entry is entry
    assert session.profile.experiences == [entry]


def test_begin_entry_is_idempotent_within_a_section():
    session = start_session()

    first = begin_entry(session, q("experiences.company"))
    second = begin_entry(session, q("experiences.role"))

    assert first is second
    assert len(session.profile.experiences) == 1


def test_begin_entry_clears_current_entry_for_a_profile_question():
    session = start_session()
    begin_entry(session, q("experiences.company"))

    assert begin_entry(session, q("target_role")) is None
    assert session.current_entry is None


def test_a_leftover_entry_is_not_offered_to_the_next_section():
    """
    The experience entry must not be handed to the education questions.
    """
    session = start_session()
    begin_entry(session, q("experiences.company"))
    answer_until(session, "has_experience", False)

    while next_question(session).question.field_path != "education.institution":
        answer_current(session)

    step = next_question(session)

    assert step.question.field_path == "education.institution"
    assert step.entry is None


@pytest.mark.parametrize("path,model", [
    ("education.institution", ProfileEducation),
    ("projects.name", ProfileProject),
    ("certifications.name", ProfileCertification),
])
def test_each_section_creates_its_own_entry_type(path, model):
    session = start_session()

    entry = begin_entry(session, q(path))

    assert isinstance(entry, model)
    assert session.current_entry is entry


def test_a_candidate_with_no_projects_gets_no_project_entry():
    """
    Entries are created on the first real answer, so declining a whole
    section leaves no blank entry behind for completeness to complain
    about forever.
    """
    session = start_session()

    for question in BUILDER_QUESTIONS:
        if question.field_path.startswith("projects."):
            submit_answer(session, question, "")

    assert session.profile.projects == []


def test_answering_one_project_field_does_create_a_project():
    session = start_session()

    for question in BUILDER_QUESTIONS:
        if question.field_path.startswith("projects."):
            value = "Task Manager" if question.field_path == "projects.name" else ""
            submit_answer(session, question, value)

    assert len(session.profile.projects) == 1
    assert session.profile.projects[0].name == "Task Manager"
    assert session.profile.projects[0].description == ""


def test_an_incomplete_started_project_blocks_completion():
    """The other side of that coin: started means it must be finished."""
    from ats.builder.completeness import profile_missing_fields

    session = minimal_complete_session(
        {"projects.name": "Task Manager"},
        stop_after={"projects.name"},
    )

    assert session.complete is False
    assert "projects[0].description" in profile_missing_fields(
        session.profile
    )
    assert len(session.profile.projects) == 1


# ---------------------------------------------------------------------------
# Completion wiring
# ---------------------------------------------------------------------------

def test_completion_starts_false():
    assert start_session().complete is False


def test_completion_is_wired_after_a_turn():
    session = start_session()

    submit_answer(session, next_question(session).question, "Ada Lovelace")

    assert session.complete is False


def test_completion_becomes_true_when_the_profile_is_complete():
    assert minimal_complete_session().complete is True


def test_completion_matches_the_profile_exactly():
    """
    The two judgements must not drift: session.complete is nothing but
    profile_is_complete, copied across.
    """
    session = start_session()
    answer_until(session, "contact.full_name", "Ada")
    answer_until(session, "contact.email", "ada@example.test")

    assert session.complete is profile_is_complete(session.profile)


def test_update_completion_can_be_called_directly():
    session = minimal_complete_session()
    session.complete = False

    update_completion(session)

    assert session.complete is True


def test_completion_can_go_back_to_false():
    """
    Nothing is monotonic: a profile that stops being complete says so.
    """
    session = minimal_complete_session()
    assert session.complete is True

    session.profile.contact.email = ""
    update_completion(session)

    assert session.complete is False


def test_a_skipped_required_field_keeps_the_profile_incomplete():
    session = start_session()

    submit_answer(session, q("contact.full_name"), "Ada Lovelace")
    submit_answer(session, q("contact.email"), "")

    assert session.profile.contact.email == ""
    assert session.complete is False
    assert next_question(session).question.field_path == "contact.email"


# ---------------------------------------------------------------------------
# Whole interview
# ---------------------------------------------------------------------------

def test_a_scripted_interview_runs_to_the_end_deterministically():
    def run() -> tuple:
        session = start_session()
        answer_everything(session)

        return session.profile, set(session.asked)

    first_profile, first_asked = run()
    second_profile, second_asked = run()

    assert first_profile == second_profile
    assert first_asked == second_asked


def test_a_full_interview_can_reach_completion():
    session = start_session()
    answer_everything(session)

    assert session.complete is True
    assert next_question(session) is None


def test_the_transcript_has_one_turn_per_question():
    session = start_session()
    answer_everything(session)

    assert len(session.transcript) == len(BUILDER_QUESTIONS)


def test_no_bool_question_is_ever_answered_with_a_string():
    session = start_session()
    answer_everything(session)

    assert session.profile.has_experience is True
    assert session.profile.experiences[0].is_current is True


def test_the_flow_only_runs_out_when_the_profile_is_complete():
    """
    Holding a declined required question open means the flow cannot run
    dry while anything is still missing - the candidate is either
    answering, or still being asked, or finished.
    """
    session = minimal_complete_session()

    assert next_question(session) is None
    assert profile_is_complete(session.profile) is True
    assert session.complete is True


def test_a_pending_required_question_keeps_the_flow_open_forever():
    """
    The state that matters: a required field the candidate declined is
    still being asked, rather than being quietly walked past.
    """
    session = start_session()

    submit_answer(session, q("contact.full_name"), "Ada Lovelace")
    submit_answer(session, q("contact.email"), "")

    for _ in range(20):
        assert next_question(session).question.field_path == "contact.email"

    assert session.profile.contact.email == ""
    assert session.complete is False


# ---------------------------------------------------------------------------
# Declined answers and the required flag
# ---------------------------------------------------------------------------

def _reach(session, path: str) -> None:
    """
    Answer everything before *path* validly, so it becomes the question
    the flow is actually on.

    Needed because ``next_question`` returns the first *unanswered*
    question: submitting an answer to some later question does not make
    that question current.
    """
    for question in BUILDER_QUESTIONS:
        if question.field_path == path:
            return
        submit_answer(session, question, sensible(question))


def test_required_text_with_an_empty_answer_stays_pending():
    session = start_session()
    _reach(session, "contact.email")

    submit_answer(session, q("contact.email"), "")

    assert "contact.email" not in session.asked
    assert next_question(session).question.field_path == "contact.email"
    assert session.profile.contact.email == ""


def test_optional_text_with_an_empty_answer_advances():
    session = start_session()
    _reach(session, "contact.phone")

    submit_answer(session, q("contact.phone"), "")

    assert "contact.phone" in session.asked
    assert next_question(session).question.field_path == "contact.location"
    assert session.profile.contact.phone == ""


def test_required_multi_with_an_empty_answer_stays_pending():
    session = start_session()
    _reach(session, "skills")

    submit_answer(session, q("skills"), "")

    assert "skills" not in session.asked
    assert next_question(session).question.field_path == "skills"
    assert session.profile.skills == []


def test_optional_multi_with_an_empty_answer_advances():
    session = start_session()
    _reach(session, "soft_skills")

    submit_answer(session, q("soft_skills"), "")

    assert "soft_skills" in session.asked
    assert session.profile.soft_skills == []


def test_required_lines_with_an_empty_answer_stays_pending():
    session = start_session()
    _reach(session, "experiences.bullets")

    submit_answer(session, q("experiences.bullets"), "")

    assert "experiences.bullets" not in session.asked
    assert next_question(session).question.field_path == "experiences.bullets"
    assert session.profile.experiences[0].bullets == []


def test_a_required_field_on_an_active_experience_stays_pending():
    session = start_session()
    answer_until(session, "has_experience", True)
    answer_until(session, "experiences.company", "Acme")

    submit_answer(session, q("experiences.role"), "")

    assert "experiences.role" not in session.asked
    assert next_question(session).question.field_path == "experiences.role"
    assert session.profile.experiences[0].role == ""


def test_a_required_field_on_an_active_project_stays_pending():
    session = start_session()
    answer_until(session, "projects.name", "Task Manager")

    assert len(session.profile.projects) == 1

    # The project exists now, so its required description is no longer a
    # declined section - it is a hole in a started one.
    submit_answer(session, q("projects.description"), "")

    assert "projects.description" not in session.asked
    assert next_question(session).question.field_path == (
        "projects.description"
    )
    assert session.profile.projects[0].description == ""


def test_a_required_field_in_an_unstarted_section_still_advances():
    """
    Declining a required question where no entry exists is declining the
    whole section, and completeness only asks about entries that do
    exist.  Holding these open would make a candidate with no projects
    unable to finish.
    """
    session = start_session()
    answer_until(session, "has_experience", False)

    while next_question(session).question.field_path != "education.degree":
        answer_current(session, "")

    assert "education.institution" in session.asked
    assert session.profile.education == []


def test_a_declined_required_question_keeps_its_entry():
    """
    Skipping does not clear or drop the entry the candidate already
    started.
    """
    session = start_session()
    answer_until(session, "has_experience", True)
    answer_until(session, "experiences.company", "Acme")
    entry = session.current_entry

    submit_answer(session, q("experiences.role"), "")

    assert session.current_entry is entry
    assert session.profile.experiences == [entry]
    assert entry.company == "Acme"


def test_a_declined_answer_is_still_recorded_in_the_transcript():
    """
    The turn happened.  The transcript is a record of the conversation,
    not a record of accepted values.
    """
    session = start_session()

    submit_answer(session, q("contact.email"), "")

    assert session.transcript[-1]["content"] == ""


def test_a_valid_required_answer_is_still_marked_asked():
    session = start_session()

    submit_answer(session, q("contact.email"), "ada@example.test")

    assert "contact.email" in session.asked
    assert session.profile.contact.email == "ada@example.test"


def test_a_valid_required_entry_answer_is_still_marked_asked():
    session = start_session()
    answer_until(session, "has_experience", True)

    submit_answer(session, q("experiences.company"), "Acme")

    assert "experiences.company" in session.asked
    assert session.profile.experiences[0].company == "Acme"


def test_a_rejected_answer_is_still_not_marked_asked():
    session = start_session()

    with pytest.raises(TypeError):
        submit_answer(session, q("contact.full_name"), True)

    assert "contact.full_name" not in session.asked
    assert next_question(session).question.field_path == "contact.full_name"


def test_a_rejected_bool_is_still_not_marked_asked():
    session = start_session()

    with pytest.raises(TypeError):
        submit_answer(session, q("has_experience"), "yes")

    assert "has_experience" not in session.asked
    assert session.profile.has_experience is None


def test_answering_the_pending_question_later_advances_the_flow():
    session = start_session()
    _reach(session, "contact.email")

    submit_answer(session, q("contact.email"), "")
    assert next_question(session).question.field_path == "contact.email"

    submit_answer(session, q("contact.email"), "ada@example.test")

    assert "contact.email" in session.asked
    assert next_question(session).question.field_path == "contact.phone"


def test_a_declined_required_question_never_silently_advances():
    """
    Repeatedly declining is stable, not a slow walk past the question.
    """
    session = start_session()

    for _ in range(5):
        submit_answer(session, next_question(session).question, "")
        assert next_question(session).question.field_path == "contact.full_name"


def test_whitespace_only_counts_as_declined():
    session = start_session()

    submit_answer(session, q("contact.full_name"), "   ")

    assert "contact.full_name" not in session.asked
    assert next_question(session).question.field_path == "contact.full_name"


# ---------------------------------------------------------------------------
# No provider, no UI
# ---------------------------------------------------------------------------

def test_flow_module_mentions_no_provider_or_ui():
    source = inspect.getsource(flow_module)

    for forbidden in (
        "ai_client",
        "TextGenerator",
        "requests",
        "streamlit",
        "openai",
        "anthropic",
        "ollama",
    ):
        assert forbidden not in source, forbidden


def test_flow_module_imports_only_local_modules_and_stdlib():
    tree = ast.parse(inspect.getsource(flow_module))
    imported = set()

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imported.add("." * node.level + (node.module or ""))

    for name in imported:
        assert name in {
            "__future__",
            "dataclasses",
            ".answers",
            ".completeness",
            ".models",
            ".questions",
            ".session",
        }, name


def test_importing_flow_does_not_import_ai_client():
    import subprocess
    import sys

    result = subprocess.run(
        [sys.executable, "-c",
         "import ats.builder.flow, sys; print('ai_client' in sys.modules)"],
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "False"


def test_next_question_takes_no_prompt_or_provider():
    assert list(inspect.signature(next_question).parameters) == ["session"]


def test_public_flow_functions_are_documented():
    for function in (next_question, begin_entry, submit_answer,
                     update_completion):
        assert function.__doc__, function.__name__


def test_next_question_object_is_immutable():
    import dataclasses

    step = next_question(start_session())

    assert dataclasses.is_dataclass(step)

    with pytest.raises(Exception):
        step.question = None
