"""
Tests for the answer-mapping layer.

The principle this layer enforces is: the AI asks, the application
records, and nobody decides what the candidate actually said.  Most of
these tests exist to catch one of the three ways that can go wrong -
storing something other than what was said, writing to a field the
question does not name, or quietly inferring a value.

Everything here is pure: no provider, no Streamlit, no network.  A
failure should always be reproducible without running the app.
"""

import ast
import copy
import inspect
import typing

import pytest

from ats.builder import answers as answers_module
from ats.builder.answers import apply_answer
from ats.builder.completeness import profile_is_complete, profile_missing_fields
from ats.builder.models import (
    CandidateProfile,
    ProfileCertification,
    ProfileContact,
    ProfileEducation,
    ProfileExperience,
    ProfileProject,
)
from ats.builder.questions import (
    BOOL,
    BUILDER_QUESTIONS,
    LINES,
    MULTI,
    TEXT,
    question_for,
)
from ats.builder.session import start_session


def q(path: str):
    """The question for a path, failing loudly if there is not one."""
    question = question_for(path)

    assert question is not None, f"no question for {path}"

    return question


# ---------------------------------------------------------------------------
# Scalar writes
# ---------------------------------------------------------------------------

def test_writes_a_scalar_to_the_profile():
    session = start_session()

    apply_answer(session, q("target_role"), "Backend Developer")

    assert session.profile.target_role == "Backend Developer"


def test_writes_a_contact_field_to_the_contact_object():
    session = start_session()

    apply_answer(session, q("contact.full_name"), "Ada Lovelace")

    assert session.profile.contact.full_name == "Ada Lovelace"


def test_a_contact_field_does_not_land_on_the_profile_itself():
    """
    contact.email is a field of ProfileContact. Writing it as an
    attribute of the profile would either raise or, worse, be "fixed"
    later by a stray default.
    """
    session = start_session()

    apply_answer(session, q("contact.email"), "ada@example.test")

    assert not hasattr(session.profile, "email")
    assert session.profile.contact.email == "ada@example.test"


@pytest.mark.parametrize("path", [
    "contact.full_name",
    "contact.email",
    "contact.phone",
    "contact.location",
    "contact.linkedin",
    "contact.website",
])
def test_every_contact_question_writes_to_contact(path):
    session = start_session()

    apply_answer(session, q(path), "some value")

    attribute = path.split(".", 1)[1]

    assert getattr(session.profile.contact, attribute) == "some value"


def test_writes_to_a_nested_entry():
    session = start_session()
    entry = session.profile.add_experience()

    apply_answer(session, q("experiences.company"), "Acme", entry=entry)

    assert entry.company == "Acme"


def test_writes_to_education():
    session = start_session()
    entry = session.profile.add_education()

    apply_answer(session, q("education.institution"), "State University",
                 entry=entry)

    assert entry.institution == "State University"


def test_writes_to_a_project():
    session = start_session()
    entry = session.profile.add_project()

    apply_answer(session, q("projects.name"), "Task Manager", entry=entry)

    assert entry.name == "Task Manager"


def test_writes_to_a_certification():
    session = start_session()
    entry = session.profile.add_certification()

    apply_answer(session, q("certifications.issuer"), "Amazon", entry=entry)

    assert entry.issuer == "Amazon"


# ---------------------------------------------------------------------------
# Exact string preservation
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("answer", [
    "Ada Lovelace",
    "ada@example.test",
    "  padded  ",
    "Mixed CASE Value",
    "Python, FastAPI",
    "Cut latency by 40% - across all endpoints",
    "A very long answer. With several sentences. That must survive intact.",
    "Unicode: café, naïve, 日本語",
    "Has\ttab and\nnewline",
    "1,234.56",
    "Trail ",
])
def test_text_fields_store_the_exact_string(answer):
    session = start_session()

    apply_answer(session, q("target_role"), answer)

    assert session.profile.target_role == answer


def test_text_fields_are_not_normalised():
    """No stripping, no re-casing, no whitespace collapsing."""
    session = start_session()

    apply_answer(session, q("contact.full_name"), "  ada   LOVELACE  ")

    assert session.profile.contact.full_name == "  ada   LOVELACE  "


def test_an_email_is_not_lowercased_or_validated():
    session = start_session()

    apply_answer(session, q("contact.email"), "  Ada@Example.TEST ")

    assert session.profile.contact.email == "  Ada@Example.TEST "


# ---------------------------------------------------------------------------
# MULTI: comma splitting
# ---------------------------------------------------------------------------

def test_multi_splits_on_commas():
    session = start_session()

    apply_answer(session, q("skills"), "Python, FastAPI, PostgreSQL")

    assert session.profile.skills == ["Python", "FastAPI", "PostgreSQL"]


def test_multi_preserves_the_candidates_order():
    """
    Order is a fact about the answer. A set would destroy it and make
    the rendered resume depend on hash ordering.
    """
    session = start_session()

    apply_answer(
        session, q("skills"), "PostgreSQL, Python, FastAPI, Docker",
    )

    assert session.profile.skills == [
        "PostgreSQL",
        "Python",
        "FastAPI",
        "Docker",
    ]


def test_multi_strips_surrounding_whitespace_only():
    session = start_session()

    apply_answer(session, q("skills"), "  Python ,  FastAPI  ")

    assert session.profile.skills == ["Python", "FastAPI"]


def test_multi_does_not_split_on_and():
    """
    "and" is not a delimiter the candidate chose. Splitting on it would
    be the application deciding where one skill ends.
    """
    session = start_session()

    apply_answer(session, q("skills"), "Python and FastAPI")

    assert session.profile.skills == ["Python and FastAPI"]


def test_multi_does_not_split_on_newlines():
    session = start_session()

    apply_answer(session, q("skills"), "Python\nFastAPI")

    assert session.profile.skills == ["Python\nFastAPI"]


def test_multi_does_not_split_on_sentence_punctuation():
    session = start_session()

    apply_answer(session, q("skills"), "Python. FastAPI.")

    assert session.profile.skills == ["Python. FastAPI."]


def test_multi_does_not_lowercase_or_deduplicate():
    """python and Python are two different strings the candidate gave."""
    session = start_session()

    apply_answer(session, q("skills"), "python, Python, PYTHON")

    assert session.profile.skills == ["python", "Python", "PYTHON"]


def test_multi_keeps_duplicates_the_candidate_actually_typed():
    session = start_session()

    apply_answer(session, q("skills"), "Python, Python")

    assert session.profile.skills == ["Python", "Python"]


def test_multi_of_a_single_item():
    session = start_session()

    apply_answer(session, q("skills"), "Python")

    assert session.profile.skills == ["Python"]


def test_soft_skills_are_multi():
    session = start_session()

    apply_answer(session, q("soft_skills"), "Mentoring, Communication")

    assert session.profile.soft_skills == ["Mentoring", "Communication"]


def test_experience_technologies_are_multi():
    session = start_session()
    entry = session.profile.add_experience()

    apply_answer(session, q("experiences.technologies"), "Python, Redis",
                 entry=entry)

    assert entry.technologies == ["Python", "Redis"]


def test_project_technologies_are_multi():
    session = start_session()
    entry = session.profile.add_project()

    apply_answer(session, q("projects.technologies"), "React, Node",
                 entry=entry)

    assert entry.technologies == ["React", "Node"]


# ---------------------------------------------------------------------------
# LINES: newline splitting
# ---------------------------------------------------------------------------

def test_lines_splits_on_newlines():
    session = start_session()
    entry = session.profile.add_experience()

    apply_answer(
        session,
        q("experiences.bullets"),
        "Cut API latency by 40%\nOwned the on-call rotation",
        entry=entry,
    )

    assert entry.bullets == [
        "Cut API latency by 40%",
        "Owned the on-call rotation",
    ]


def test_lines_preserves_line_order():
    session = start_session()
    entry = session.profile.add_experience()

    apply_answer(session, q("experiences.bullets"), "First\nSecond\nThird",
                 entry=entry)

    assert entry.bullets == ["First", "Second", "Third"]


def test_lines_strips_surrounding_whitespace_only():
    session = start_session()
    entry = session.profile.add_experience()

    apply_answer(session, q("experiences.bullets"), "  One  \n  Two  ",
                 entry=entry)

    assert entry.bullets == ["One", "Two"]


def test_a_line_answer_with_no_newline_stays_one_item():
    """
    Deciding where one accomplishment ends and the next begins is
    editorialising, and the candidate did not give a delimiter.
    """
    session = start_session()
    entry = session.profile.add_experience()

    apply_answer(
        session,
        q("experiences.bullets"),
        "Cut latency. Raised revenue. Hired two engineers.",
        entry=entry,
    )

    assert entry.bullets == [
        "Cut latency. Raised revenue. Hired two engineers.",
    ]


def test_lines_does_not_split_on_commas():
    session = start_session()
    entry = session.profile.add_experience()

    apply_answer(session, q("experiences.bullets"), "Did A, then B",
                 entry=entry)

    assert entry.bullets == ["Did A, then B"]


def test_lines_keeps_internal_punctuation_and_casing():
    session = start_session()
    entry = session.profile.add_experience()

    apply_answer(
        session,
        q("experiences.bullets"),
        "Reduced p99 latency by 40%\nMigrated 12 services to k8s",
        entry=entry,
    )

    assert entry.bullets == [
        "Reduced p99 latency by 40%",
        "Migrated 12 services to k8s",
    ]


def test_project_bullets_are_lines():
    session = start_session()
    entry = session.profile.add_project()

    apply_answer(session, q("projects.bullets"), "Built the API\nWrote tests",
                 entry=entry)

    assert entry.bullets == ["Built the API", "Wrote tests"]


# ---------------------------------------------------------------------------
# BOOL: strict typing
# ---------------------------------------------------------------------------

def test_bool_accepts_true():
    session = start_session()

    apply_answer(session, q("has_experience"), True)

    assert session.profile.has_experience is True


def test_bool_accepts_false():
    session = start_session()

    apply_answer(session, q("has_experience"), False)

    assert session.profile.has_experience is False


def test_is_current_accepts_true():
    session = start_session()
    entry = session.profile.add_experience()

    apply_answer(session, q("experiences.is_current"), True, entry=entry)

    assert entry.is_current is True


def test_is_current_accepts_false():
    session = start_session()
    entry = session.profile.add_experience()

    apply_answer(session, q("experiences.is_current"), False, entry=entry)

    assert entry.is_current is False


@pytest.mark.parametrize("answer", [
    "yes",
    "Yes",
    "y",
    "true",
    "True",
    "no",
    "n",
    "false",
    "",
    "I guess so",
    "maybe",
    "yeah I have some",
    "1",
    "0",
])
def test_bool_rejects_every_string(answer):
    """
    The core of the principle.  Working out that "yeah I have some"
    means True is deciding what the candidate said - the one job neither
    the LLM nor the application is allowed to do.  A string here is a
    bug in the UI, not a value to be interpreted.
    """
    session = start_session()

    with pytest.raises(TypeError):
        apply_answer(session, q("has_experience"), answer)

    assert session.profile.has_experience is None


@pytest.mark.parametrize("answer", [1, 0, None, [], {}, 1.0, object()])
def test_bool_rejects_other_types(answer):
    session = start_session()
    entry = session.profile.add_experience()

    with pytest.raises(TypeError):
        apply_answer(session, q("experiences.is_current"), answer,
                     entry=entry)

    assert entry.is_current is None


def test_bool_error_explains_that_asking_is_the_fix():
    session = start_session()

    with pytest.raises(TypeError, match="ask the candidate"):
        apply_answer(session, q("has_experience"), "yes")


def test_text_questions_reject_bools():
    """The strictness runs both ways."""
    session = start_session()

    with pytest.raises(TypeError):
        apply_answer(session, q("target_role"), True)


def test_multi_questions_reject_bools():
    session = start_session()

    with pytest.raises(TypeError):
        apply_answer(session, q("skills"), True)


# ---------------------------------------------------------------------------
# Entry validation
# ---------------------------------------------------------------------------

def test_an_entry_is_required_for_entry_questions():
    """
    With no entry there is no target, so nothing should be written - and
    no list should grow to paper over it.
    """
    session = start_session()

    with pytest.raises(TypeError):
        apply_answer(session, q("experiences.company"), "Acme")

    assert session.profile.experiences == []


def test_the_wrong_entry_type_is_rejected():
    """
    A real value written to the wrong place is the exact failure this
    layer exists to prevent, so it raises rather than writing.
    """
    session = start_session()
    project = session.profile.add_project()
    before = copy.deepcopy(project)

    with pytest.raises(TypeError, match="ProfileExperience"):
        apply_answer(session, q("experiences.company"), "Acme", entry=project)

    assert project == before
    assert session.profile.experiences == []


@pytest.mark.parametrize("path,method", [
    ("experiences.company", "add_experience"),
    ("education.degree", "add_education"),
    ("projects.name", "add_project"),
    ("certifications.name", "add_certification"),
])
def test_each_entry_question_accepts_only_its_own_type(path, method):
    session = start_session()
    entry = getattr(session.profile, method)()

    apply_answer(session, q(path), "a value", entry=entry)

    section = path.split(".")[0]
    assert getattr(session.profile, section)[0] is entry


def test_a_profile_level_question_rejects_an_entry():
    session = start_session()
    entry = session.profile.add_experience()

    with pytest.raises(TypeError):
        apply_answer(session, q("target_role"), "Backend Developer",
                     entry=entry)

    assert session.profile.target_role == ""


def test_a_contact_question_rejects_an_entry():
    session = start_session()
    entry = session.profile.add_experience()

    with pytest.raises(TypeError):
        apply_answer(session, q("contact.email"), "ada@example.test",
                     entry=entry)

    assert session.profile.contact.email == ""


# ---------------------------------------------------------------------------
# Repeated entries stay independent
# ---------------------------------------------------------------------------

def test_two_experiences_keep_independent_values():
    session = start_session()
    first = session.profile.add_experience()
    second = session.profile.add_experience()

    apply_answer(session, q("experiences.company"), "Acme", entry=first)
    apply_answer(session, q("experiences.company"), "Globex", entry=second)

    assert first.company == "Acme"
    assert second.company == "Globex"


def test_answers_for_one_entry_do_not_reach_another():
    session = start_session()
    first = session.profile.add_experience()
    second = session.profile.add_experience()

    apply_answer(session, q("experiences.role"), "Developer", entry=first)
    apply_answer(session, q("experiences.company"), "Globex", entry=second)

    assert first.role == "Developer"
    assert first.company == ""
    assert second.company == "Globex"
    assert second.role == ""


def test_list_collections_are_per_entry():
    session = start_session()
    first = session.profile.add_experience()
    second = session.profile.add_experience()

    apply_answer(session, q("experiences.technologies"), "Python",
                 entry=first)
    apply_answer(session, q("experiences.technologies"), "Go, Rust",
                 entry=second)

    assert first.technologies == ["Python"]
    assert second.technologies == ["Go", "Rust"]


def test_repeated_projects_stay_independent():
    session = start_session()
    first = session.profile.add_project()
    second = session.profile.add_project()

    apply_answer(session, q("projects.name"), "App One", entry=first)
    apply_answer(session, q("projects.name"), "App Two", entry=second)

    assert first.name == "App One"
    assert second.name == "App Two"


def test_entry_order_follows_creation_not_answering():
    session = start_session()
    first = session.profile.add_experience()
    second = session.profile.add_experience()

    apply_answer(session, q("experiences.company"), "Globex", entry=second)
    apply_answer(session, q("experiences.company"), "Acme", entry=first)

    assert session.profile.experiences == [first, second]
    assert session.profile.experiences[0].company == "Acme"


def test_apply_answer_never_creates_an_entry():
    """
    Auto-creation would make "which job was that?" depend on the order
    questions arrived in, and would leave the candidate with a list they
    never knowingly started.
    """
    session = start_session()

    apply_answer(session, q("skills"), "Python")

    assert session.profile.experiences == []
    assert session.profile.projects == []
    assert session.profile.education == []
    assert session.profile.certifications == []


# ---------------------------------------------------------------------------
# Empty answers do not clear
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("answer", ["", " ", "   ", "\n", "\t", "  \n  "])
def test_an_empty_answer_does_not_clear_a_scalar(answer):
    session = start_session()
    apply_answer(session, q("target_role"), "Backend Developer")

    apply_answer(session, q("target_role"), answer)

    assert session.profile.target_role == "Backend Developer"


def test_an_empty_answer_does_not_clear_a_contact_field():
    session = start_session()
    apply_answer(session, q("contact.email"), "ada@example.test")

    apply_answer(session, q("contact.email"), "")

    assert session.profile.contact.email == "ada@example.test"


def test_an_empty_answer_does_not_clear_a_collection():
    session = start_session()
    apply_answer(session, q("skills"), "Python, FastAPI")

    apply_answer(session, q("skills"), "")

    assert session.profile.skills == ["Python", "FastAPI"]


def test_an_empty_answer_does_not_clear_bullets():
    session = start_session()
    entry = session.profile.add_experience()
    apply_answer(session, q("experiences.bullets"), "Did a thing",
                 entry=entry)

    apply_answer(session, q("experiences.bullets"), "", entry=entry)

    assert entry.bullets == ["Did a thing"]


def test_a_bool_question_has_no_empty_answer_state():
    """
    "Not answered" on a yes/no question is the tri-state None, and the
    way to express it is to not call apply_answer.  An empty string is
    still a string, and letting it through as a skip would give BOOL
    questions a text path that nothing else rejects.
    """
    session = start_session()

    with pytest.raises(TypeError):
        apply_answer(session, q("has_experience"), "")

    assert session.profile.has_experience is None


def test_skipping_a_bool_question_is_done_by_not_calling():
    session = start_session()

    assert session.profile.has_experience is None
    assert profile_is_complete(session.profile) is False


def test_an_empty_answer_is_still_recorded_in_the_transcript():
    """
    The candidate did say something, or did not. Either way the turn
    happened and the transcript is the record of turns.
    """
    session = start_session()

    apply_answer(session, q("target_role"), "")

    assert len(session.transcript) == 1
    assert session.transcript[0]["content"] == ""


# ---------------------------------------------------------------------------
# Re-answering replaces
# ---------------------------------------------------------------------------

def test_re_answering_a_scalar_replaces():
    session = start_session()

    apply_answer(session, q("target_role"), "Backend Developer")
    apply_answer(session, q("target_role"), "Platform Engineer")

    assert session.profile.target_role == "Platform Engineer"


def test_re_answering_multi_replaces_rather_than_appends():
    session = start_session()

    apply_answer(session, q("skills"), "Python, FastAPI")
    apply_answer(session, q("skills"), "Go, Rust")

    assert session.profile.skills == ["Go", "Rust"]


def test_re_answering_bullets_replaces_rather_than_appends():
    session = start_session()
    entry = session.profile.add_experience()

    apply_answer(session, q("experiences.bullets"), "First\nSecond",
                 entry=entry)
    apply_answer(session, q("experiences.bullets"), "Third", entry=entry)

    assert entry.bullets == ["Third"]


def test_re_answering_technologies_replaces():
    session = start_session()
    entry = session.profile.add_experience()

    apply_answer(session, q("experiences.technologies"), "Python",
                 entry=entry)
    apply_answer(session, q("experiences.technologies"), "Go", entry=entry)

    assert entry.technologies == ["Go"]


def test_repeating_the_same_answer_does_not_duplicate_it():
    """
    Appending would make the stored value depend on how many times the
    candidate was asked, which is not a fact about them.
    """
    session = start_session()

    for _ in range(3):
        apply_answer(session, q("skills"), "Python, FastAPI")

    assert session.profile.skills == ["Python", "FastAPI"]


def test_re_answering_a_bool_replaces():
    session = start_session()

    apply_answer(session, q("has_experience"), True)
    apply_answer(session, q("has_experience"), False)

    assert session.profile.has_experience is False


def test_re_answering_is_idempotent_for_every_kind():
    session = start_session()
    entry = session.profile.add_experience()

    for path, answer in [
        ("contact.full_name", "Ada"),
        ("target_role", "Dev"),
        ("skills", "Python, Go"),
        ("has_experience", True),
    ]:
        apply_answer(session, q(path), answer)
        apply_answer(session, q(path), answer)

    for path, answer in [
        ("experiences.company", "Acme"),
        ("experiences.bullets", "Did a thing"),
    ]:
        apply_answer(session, q(path), answer, entry=entry)
        apply_answer(session, q(path), answer, entry=entry)

    assert session.profile.contact.full_name == "Ada"
    assert session.profile.skills == ["Python", "Go"]
    assert entry.bullets == ["Did a thing"]


def test_a_skipped_answer_in_between_does_not_disturb_the_value():
    session = start_session()

    apply_answer(session, q("target_role"), "Backend Developer")
    apply_answer(session, q("target_role"), "")
    apply_answer(session, q("target_role"), "")

    assert session.profile.target_role == "Backend Developer"


# ---------------------------------------------------------------------------
# Transcript
# ---------------------------------------------------------------------------

def test_the_raw_answer_is_recorded_verbatim():
    session = start_session()
    answer = "  Python, FastAPI and PostgreSQL  "

    apply_answer(session, q("skills"), answer)

    assert session.transcript[0]["content"] == answer
    assert session.transcript[0]["role"] == "user"


def test_the_raw_answer_is_recorded_even_when_it_is_split():
    """
    The transcript is the record of what was said; the profile is the
    record of what it became. Both exist, and they are not the same.
    """
    session = start_session()

    apply_answer(session, q("skills"), "Python, FastAPI")

    assert session.transcript[0]["content"] == "Python, FastAPI"
    assert session.profile.skills == ["Python", "FastAPI"]


def test_a_bool_answer_is_recorded_as_a_string():
    session = start_session()

    apply_answer(session, q("has_experience"), True)

    assert session.transcript[0]["content"] == "True"
    assert session.profile.has_experience is True


def test_answers_accumulate_in_order():
    session = start_session()

    apply_answer(session, q("contact.full_name"), "Ada")
    apply_answer(session, q("contact.email"), "ada@example.test")
    apply_answer(session, q("target_role"), "Backend Developer")

    assert [turn["content"] for turn in session.transcript] == [
        "Ada",
        "ada@example.test",
        "Backend Developer",
    ]


def test_the_caller_does_not_need_to_record_the_answer_separately():
    session = start_session()

    apply_answer(session, q("target_role"), "Backend Developer")

    assert len(session.transcript) == 1


def test_a_rejected_bool_is_still_in_the_transcript():
    """
    The attempt happened, even though it was refused. The transcript is
    a record of the conversation, not a record of accepted values.
    """
    session = start_session()

    with pytest.raises(TypeError):
        apply_answer(session, q("has_experience"), "yes")

    assert session.transcript[0]["content"] == "yes"


# ---------------------------------------------------------------------------
# Only the target field changes
# ---------------------------------------------------------------------------

def test_only_the_target_field_changes():
    session = start_session()
    entry = session.profile.add_experience()
    before = copy.deepcopy(session.profile)

    apply_answer(session, q("experiences.company"), "Acme", entry=entry)

    after = session.profile

    assert entry.company == "Acme"
    assert entry.role == before.experiences[0].role
    assert entry.bullets == []
    assert entry.technologies == []
    assert after.contact == before.contact
    assert after.target_role == before.target_role
    assert after.skills == []
    assert after.projects == []
    assert after.education == []
    assert after.certifications == []
    assert after.has_experience is None


def test_the_session_is_otherwise_untouched():
    session = start_session()
    session.asked.add("contact.email")
    session.current_field_path = "contact.email"

    apply_answer(session, q("target_role"), "Backend Developer")

    assert session.current_field_path == "contact.email"
    assert session.asked == {"contact.email"}
    assert session.complete is False


def test_applying_does_not_complete_the_session():
    """
    Completeness is session.py's business and is not this layer's.
    """
    session = start_session()
    entry = session.profile.add_experience()

    for path, answer in [
        ("contact.full_name", "Ada"),
        ("contact.email", "ada@example.test"),
        ("target_role", "Dev"),
        ("has_experience", True),
        ("skills", "Python"),
    ]:
        apply_answer(session, q(path), answer)

    apply_answer(session, q("experiences.company"), "Acme", entry=entry)
    apply_answer(session, q("experiences.role"), "Engineer", entry=entry)

    assert profile_is_complete(session.profile) is True
    assert session.complete is False


def test_writing_to_one_entry_does_not_touch_a_sibling():
    session = start_session()
    first = session.profile.add_experience()
    second = session.profile.add_experience()
    second_snapshot = copy.deepcopy(second)

    apply_answer(session, q("experiences.company"), "Acme", entry=first)

    assert second == second_snapshot


# ---------------------------------------------------------------------------
# Determinism
# ---------------------------------------------------------------------------

def test_the_same_answers_produce_the_same_profile():
    def run() -> CandidateProfile:
        session = start_session()
        entry = session.profile.add_experience()

        for path, answer in [
            ("contact.full_name", "Ada"),
            ("contact.email", "ada@example.test"),
            ("target_role", "Backend Developer"),
            ("has_experience", True),
            ("skills", "Python, FastAPI"),
            ("soft_skills", "Mentoring"),
        ]:
            apply_answer(session, q(path), answer)

        for path, answer in [
            ("experiences.company", "Acme"),
            ("experiences.role", "Engineer"),
            ("experiences.bullets", "Did A\nDid B"),
            ("experiences.technologies", "Python, Redis"),
        ]:
            apply_answer(session, q(path), answer, entry=entry)

        return session.profile

    assert run() == run()


def test_repeated_questions_ask_in_the_same_order_every_time():
    def run() -> list[str]:
        session = start_session()
        entries = {
            "experiences": session.profile.add_experience(),
            "education": session.profile.add_education(),
            "projects": session.profile.add_project(),
            "certifications": session.profile.add_certification(),
        }

        for question in BUILDER_QUESTIONS:
            answer = True if question.value_kind == BOOL else "value"
            apply_answer(
                session,
                question,
                answer,
                entry=entries.get(question.field_path.split(".")[0]),
            )

        return [turn["content"] for turn in session.transcript]

    assert run() == run()


def test_apply_answer_returns_none():
    session = start_session()

    assert apply_answer(session, q("target_role"), "Dev") is None


# ---------------------------------------------------------------------------
# No provider, no UI, no I/O
# ---------------------------------------------------------------------------

def test_answers_module_mentions_no_provider_or_ui():
    source = inspect.getsource(answers_module)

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


def test_answers_module_imports_only_local_modules():
    tree = ast.parse(inspect.getsource(answers_module))
    imported = set()

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imported.add("." * node.level + (node.module or ""))

    for name in imported:
        assert name in {
            "__future__",
            ".models",
            ".questions",
            ".session",
        }, name


def test_answers_module_does_not_mention_ats():
    source = inspect.getsource(answers_module)

    assert "ats.models" not in source
    assert "from ats" not in source


def test_importing_answers_does_not_import_ai_client():
    import subprocess
    import sys

    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import ats.builder.answers, sys; "
            "print('ai_client' in sys.modules)",
        ],
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "False"


def test_apply_answer_performs_no_io():
    import builtins
    import os
    import socket

    opened = []
    real_open = builtins.open
    real_socket = socket.socket
    real_os_open = os.open

    def tracking_open(*args, **kwargs):
        opened.append(args[0] if args else kwargs.get("file"))

        return real_open(*args, **kwargs)

    def forbidden(*args, **kwargs):
        raise AssertionError("apply_answer must not do this")

    builtins.open = tracking_open
    socket.socket = forbidden
    os.open = forbidden

    try:
        session = start_session()
        entry = session.profile.add_experience()
        apply_answer(session, q("target_role"), "Dev")
        apply_answer(session, q("experiences.company"), "Acme", entry=entry)
        apply_answer(session, q("has_experience"), True)
    finally:
        builtins.open = real_open
        socket.socket = real_socket
        os.open = real_os_open

    assert opened == []


def test_apply_answer_takes_no_generator_or_prompt():
    parameters = list(inspect.signature(apply_answer).parameters)

    assert parameters == ["session", "question", "answer", "entry"]

    for name in parameters:
        lowered = name.lower()
        assert "generator" not in lowered
        assert "prompt" not in lowered
        assert "provider" not in lowered


def test_apply_answer_is_documented():
    assert apply_answer.__doc__


# ---------------------------------------------------------------------------
# Every question is answerable
# ---------------------------------------------------------------------------

def test_every_question_has_a_value_kind():
    for question in BUILDER_QUESTIONS:
        assert question.value_kind in (TEXT, MULTI, LINES, BOOL)


def test_every_entry_question_can_be_answered_with_its_own_type():
    entry_type = {
        "experiences": ProfileExperience,
        "education": ProfileEducation,
        "projects": ProfileProject,
        "certifications": ProfileCertification,
    }

    for question in BUILDER_QUESTIONS:
        parts = question.field_path.split(".")

        if len(parts) != 2 or parts[0] not in entry_type:
            continue

        session = start_session()
        entry = getattr(session.profile, _adder_for(parts[0]))()
        answer = True if question.value_kind == BOOL else "a value"

        apply_answer(session, question, answer, entry=entry)


def _adder_for(section: str) -> str:
    return {
        "experiences": "add_experience",
        "education": "add_education",
        "projects": "add_project",
        "certifications": "add_certification",
    }[section]


def test_no_question_targets_a_field_the_adder_owns():
    """Sanity: the question list and the adders agree on the four."""
    entry_paths = {
        question.field_path.split(".")[0]
        for question in BUILDER_QUESTIONS
        if question.field_path.split(".")[0] in {
            "experiences",
            "education",
            "projects",
            "certifications",
        }
    }

    assert entry_paths == {
        "experiences",
        "education",
        "projects",
        "certifications",
    }


# ---------------------------------------------------------------------------
# Full scripted interview
# ---------------------------------------------------------------------------

def test_a_full_scripted_interview_produces_a_complete_profile():
    """
    The end-to-end check: the specification is actually satisfiable.
    If a value_kind were wrong, or a required field unanswerable, this is
    the test that fails - and it fails without any provider involved.
    """
    session = start_session()

    experience = session.profile.add_experience()
    education = session.profile.add_education()
    project = session.profile.add_project()
    certification = session.profile.add_certification()

    entries = {
        "experiences": experience,
        "education": education,
        "projects": project,
        "certifications": certification,
    }

    answers = {
        "contact.full_name": "Ada Lovelace",
        "contact.email": "ada@example.test",
        "contact.phone": "+1-555-0100",
        "contact.location": "Austin, TX",
        "contact.linkedin": "linkedin.example/ada",
        "contact.website": "ada.example",
        "target_role": "Backend Developer",
        "has_experience": True,
        "experiences.company": "Acme",
        "experiences.role": "Backend Engineer",
        "experiences.location": "Remote",
        "experiences.start_date": "summer 2023",
        "experiences.is_current": True,
        "experiences.end_date": "",
        "experiences.bullets": "Cut API latency by 40%\nOwned the migration",
        "experiences.technologies": "Python, FastAPI, Redis",
        "education.institution": "State University",
        "education.degree": "BS Computer Science",
        "education.field_of_study": "Computer Science",
        "education.start_date": "2019",
        "education.end_date": "2023",
        "education.grade": "3.8",
        "projects.name": "Task Manager",
        "projects.description": "A small CRUD API",
        "projects.bullets": "Built the endpoints\nWrote the tests",
        "projects.technologies": "Python, Docker",
        "projects.link": "github.example/ada/task-manager",
        "skills": "Python, FastAPI, PostgreSQL",
        "soft_skills": "Mentoring, Communication",
        "certifications.name": "AWS Cloud Practitioner",
        "certifications.issuer": "Amazon",
        "certifications.issued_date": "March 2024",
        "certifications.credential_id": "ABC-123",
    }

    for question in BUILDER_QUESTIONS:
        section = question.field_path.split(".")[0]
        apply_answer(
            session,
            question,
            answers[question.field_path],
            entry=entries.get(section),
        )

    profile = session.profile

    assert profile_missing_fields(profile) == []
    assert profile_is_complete(profile) is True

    # Spot-check that the values landed as the candidate gave them.
    assert profile.contact.full_name == "Ada Lovelace"
    assert profile.target_role == "Backend Developer"
    assert profile.has_experience is True
    assert profile.skills == ["Python", "FastAPI", "PostgreSQL"]
    assert profile.soft_skills == ["Mentoring", "Communication"]

    assert experience.company == "Acme"
    assert experience.is_current is True
    assert experience.end_date == ""
    assert experience.bullets == [
        "Cut API latency by 40%",
        "Owned the migration",
    ]
    assert experience.technologies == ["Python", "FastAPI", "Redis"]

    assert education.institution == "State University"
    assert project.name == "Task Manager"
    assert project.bullets == ["Built the endpoints", "Wrote the tests"]
    assert certification.name == "AWS Cloud Practitioner"

    assert len(session.transcript) == len(BUILDER_QUESTIONS)


def test_a_candidate_with_no_experience_reaches_completion():
    """
    The other end of the branch: saying "no" is an answer, and the
    interview must be able to finish.
    """
    session = start_session()

    apply_answer(session, q("contact.full_name"), "Ada Lovelace")
    apply_answer(session, q("contact.email"), "ada@example.test")
    apply_answer(session, q("target_role"), "Backend Developer")
    apply_answer(session, q("has_experience"), False)
    apply_answer(session, q("skills"), "Python, FastAPI")

    assert profile_is_complete(session.profile) is True


def test_order_is_preserved_through_a_whole_interview():
    session = start_session()

    apply_answer(
        session,
        q("skills"),
        "PostgreSQL, Python, FastAPI, Docker, Redis, Kafka",
    )

    assert session.profile.skills == [
        "PostgreSQL",
        "Python",
        "FastAPI",
        "Docker",
        "Redis",
        "Kafka",
    ]


def test_a_second_interview_starts_from_nothing():
    """Sessions must not leak into each other."""
    first = start_session()
    second = start_session()

    apply_answer(first, q("contact.full_name"), "Ada")

    assert second.profile.contact.full_name == ""
    assert second.transcript == []
