"""
Tests for builder conversation state.

The invariant these tests protect is that a session is bookkeeping only.
It records what was asked and what was said; it never moves a
candidate's words into a profile field.  That boundary is what keeps the
LLM from ever owning a resume fact, so several tests here deliberately
assert that the profile is untouched and that no provider is contacted.
"""

import builtins
import inspect
import os
import socket
import sys
from dataclasses import fields

import pytest

from ats.builder import session as session_module
from ats.builder.models import CandidateProfile, ProfileExperience
from ats.builder.session import (
    BuilderSession,
    mark_complete,
    mark_question_asked,
    record_user_answer,
    set_current_field,
    start_session,
)


# ---------------------------------------------------------------------------
# Declared shape
# ---------------------------------------------------------------------------

def test_builder_session_fields():
    assert [f.name for f in fields(BuilderSession)] == [
        "profile",
        "transcript",
        "current_field_path",
        "asked",
        "complete",
        "current_entry",
    ]


def test_builder_session_uses_slots():
    """Streamlit re-runs the script constantly; keep the object cheap."""
    assert BuilderSession.__slots__ == (
        "profile",
        "transcript",
        "current_field_path",
        "asked",
        "complete",
        "current_entry",
    )


def test_current_entry_defaults_to_none():
    """A live entry object, or nothing - never an index or a path."""
    assert BuilderSession().current_entry is None


def test_current_entry_holds_a_live_entry_object():
    session = start_session()
    entry = session.profile.add_experience()

    session.current_entry = entry

    assert session.current_entry is entry


def test_current_entry_survives_a_copy_of_the_session():
    """
    The reason this field exists: Streamlit re-runs the script and hands
    the session back, and the entry must still be the same object.
    """
    import copy

    session = start_session()
    entry = session.profile.add_experience()
    session.current_entry = entry

    assert copy.copy(session).current_entry is entry


def test_candidate_profile_does_not_use_slots():
    """
    The opposite decision, deliberately: the profile is expected to grow
    fields, and slots cannot be added after class creation.
    """
    assert not hasattr(CandidateProfile, "__slots__")


def test_new_session_defaults():
    session = BuilderSession()

    assert session.profile == CandidateProfile()
    assert session.transcript == []
    assert session.current_field_path == ""
    assert session.asked == set()
    assert session.complete is False


# ---------------------------------------------------------------------------
# start_session
# ---------------------------------------------------------------------------

def test_start_session_returns_an_empty_session():
    session = start_session()

    assert isinstance(session, BuilderSession)
    assert session.profile == CandidateProfile()
    assert session.transcript == []
    assert session.asked == set()
    assert session.current_field_path == ""
    assert session.complete is False


def test_start_session_can_resume_an_existing_profile():
    profile = CandidateProfile(summary="Backend developer.")

    session = start_session(profile)

    assert session.profile is profile


def test_start_session_gives_each_call_its_own_profile():
    first = start_session()
    second = start_session()

    assert first.profile is not second.profile

    first.profile.skills.append("python")

    assert second.profile.skills == []


def test_start_session_does_not_copy_a_passed_profile():
    """The session holds the caller's object; it is not a snapshot."""
    profile = CandidateProfile()
    session = start_session(profile)

    profile.summary = "changed after the session started"

    assert session.profile.summary == "changed after the session started"


def test_start_session_profile_parameter_is_optional():
    assert (
        inspect.signature(start_session).parameters["profile"].default
        is None
    )


# ---------------------------------------------------------------------------
# Transcript
# ---------------------------------------------------------------------------

def test_record_user_answer_appends_the_answer():
    session = start_session()

    record_user_answer(session, "I work at Acme as a backend developer.")

    assert session.transcript == [
        {
            "role": "user",
            "content": "I work at Acme as a backend developer.",
        }
    ]


def test_answers_accumulate_in_order():
    session = start_session()

    record_user_answer(session, "First answer.")
    record_user_answer(session, "Second answer.")
    record_user_answer(session, "Third answer.")

    assert [turn["content"] for turn in session.transcript] == [
        "First answer.",
        "Second answer.",
        "Third answer.",
    ]


def test_every_transcript_turn_has_a_user_role_and_content():
    session = start_session()

    record_user_answer(session, "Something")

    for turn in session.transcript:
        assert set(turn) == {"role", "content"}
        assert turn["role"] == "user"
        assert isinstance(turn["content"], str)


def test_transcripts_are_independent_between_sessions():
    first = start_session()
    second = start_session()

    record_user_answer(first, "Acme")

    assert second.transcript == []


def test_empty_answer_is_still_recorded():
    """Skipping a field is a real turn, not a missing one."""
    session = start_session()

    record_user_answer(session, "")

    assert len(session.transcript) == 1
    assert session.transcript[0]["content"] == ""


def test_answer_is_stored_verbatim():
    session = start_session()

    answer = "  Worked at Acme from summer 2023 - present  "
    record_user_answer(session, answer)

    assert session.transcript[0]["content"] == answer


# ---------------------------------------------------------------------------
# Current field
# ---------------------------------------------------------------------------

def test_current_field_path_defaults_to_empty():
    assert start_session().current_field_path == ""


def test_set_current_field():
    session = start_session()

    set_current_field(session, "contact.email")

    assert session.current_field_path == "contact.email"


def test_set_current_field_can_be_changed():
    session = start_session()

    set_current_field(session, "contact.email")
    set_current_field(session, "experiences[0].company")

    assert session.current_field_path == "experiences[0].company"


def test_current_field_path_is_stored_verbatim():
    """
    No field-path parser yet.  Deciding what a path means belongs to the
    question script, so an unfamiliar path is accepted untouched.
    """
    session = start_session()

    set_current_field(session, "experiences[0].accomplishments.deadline")

    assert session.current_field_path == (
        "experiences[0].accomplishments.deadline"
    )


def test_current_field_path_can_be_cleared():
    session = start_session()

    set_current_field(session, "contact.email")
    set_current_field(session, "")

    assert session.current_field_path == ""


def test_setting_the_current_field_does_not_mark_it_asked():
    """Two separate bookkeeping facts; neither implies the other."""
    session = start_session()

    set_current_field(session, "contact.email")

    assert session.asked == set()


# ---------------------------------------------------------------------------
# Asked tracking
# ---------------------------------------------------------------------------

def test_mark_question_asked():
    session = start_session()

    mark_question_asked(session, "contact.email")

    assert session.asked == {"contact.email"}


def test_unasked_field_is_absent_from_asked():
    session = start_session()

    assert "contact.email" not in session.asked


def test_multiple_questions_accumulate():
    session = start_session()

    mark_question_asked(session, "contact.email")
    mark_question_asked(session, "contact.phone")
    mark_question_asked(session, "contact.location")

    assert session.asked == {
        "contact.email",
        "contact.phone",
        "contact.location",
    }


def test_asking_the_same_field_twice_is_allowed():
    """
    A candidate may skip a field and be asked again, so this must not
    raise or reject the repeat.
    """
    session = start_session()

    mark_question_asked(session, "contact.email")
    mark_question_asked(session, "contact.email")

    assert session.asked == {"contact.email"}


def test_asked_sets_are_independent_between_sessions():
    first = start_session()
    second = start_session()

    mark_question_asked(first, "contact.email")

    assert second.asked == set()


def test_marking_asked_does_not_change_the_current_field():
    session = start_session()

    set_current_field(session, "contact.phone")
    mark_question_asked(session, "contact.email")

    assert session.current_field_path == "contact.phone"


# ---------------------------------------------------------------------------
# Completion
# ---------------------------------------------------------------------------

def test_mark_complete():
    session = start_session()

    mark_complete(session)

    assert session.complete is True


def test_mark_complete_is_deterministic():
    """
    Unconditional by design.  Whether the profile is rich enough to
    render is a completeness question, and answering it here would give
    two answers to one question.
    """
    session = start_session()

    mark_complete(session)
    assert session.complete is True

    mark_complete(session, False)
    assert session.complete is False

    mark_complete(session)
    mark_complete(session)
    assert session.complete is True


def test_mark_complete_default_argument_is_true():
    assert (
        inspect.signature(mark_complete).parameters["complete"].default
        is True
    )


def test_an_empty_profile_can_still_be_marked_complete():
    """This module does not judge completeness; that is not its job."""
    session = start_session()

    mark_complete(session)

    assert session.complete is True
    assert session.profile == CandidateProfile()


# ---------------------------------------------------------------------------
# Independent sessions
# ---------------------------------------------------------------------------

def test_two_sessions_are_fully_independent():
    first = start_session()
    second = start_session()

    record_user_answer(first, "Acme")
    mark_question_asked(first, "contact.email")
    set_current_field(first, "contact.email")
    mark_complete(first)

    assert second.transcript == []
    assert second.asked == set()
    assert second.current_field_path == ""
    assert second.complete is False
    assert second.profile == CandidateProfile()


# ---------------------------------------------------------------------------
# THE INVARIANT: no helper writes to the profile
# ---------------------------------------------------------------------------

SESSION_HELPERS = (
    start_session,
    record_user_answer,
    mark_question_asked,
    set_current_field,
    mark_complete,
)


def populated() -> CandidateProfile:
    return CandidateProfile(
        summary="Backend developer.",
        skills={"Python"},
        experiences=[ProfileExperience(company="Acme")],
    )


def test_no_helper_writes_to_the_profile():
    """
    Every helper is exercised on a session carrying a populated profile,
    and the profile must come back untouched.  This is the test that
    keeps the LLM from ever owning a resume fact.
    """
    before = populated()

    session = BuilderSession(profile=before)

    set_current_field(session, "contact.email")
    mark_question_asked(session, "contact.email")
    record_user_answer(session, "ada@example.test")
    mark_complete(session)

    assert session.profile is before
    assert session.profile == populated()
    assert session.profile.summary == "Backend developer."
    assert session.profile.skills == {"Python"}
    assert session.profile.experiences[0].company == "Acme"
    assert session.profile.contact.email == ""


def test_recording_an_answer_does_not_mutate_the_profile():
    session = start_session(populated())

    record_user_answer(session, "ada@example.test")

    assert session.profile == populated()
    assert session.profile.contact.email == ""


def test_a_long_conversation_never_touches_the_profile():
    session = start_session()

    for index in range(25):
        record_user_answer(session, f"I worked at Company {index} in 20{index}.")
        mark_question_asked(session, f"experiences[{index}].company")
        set_current_field(session, f"experiences[{index}].company")

    assert session.profile == CandidateProfile()
    assert len(session.transcript) == 25
    assert len(session.asked) == 25


def test_helpers_return_none():
    """The mutating helpers mutate; they do not hand back a new value."""
    assert set_current_field(start_session(), "contact.email") is None
    assert mark_question_asked(start_session(), "contact.email") is None
    assert record_user_answer(start_session(), "hello") is None
    assert mark_complete(start_session()) is None


# ---------------------------------------------------------------------------
# No AI / provider dependency
# ---------------------------------------------------------------------------

def test_session_module_source_mentions_no_provider():
    """
    The session is deterministic bookkeeping.  It must not pull in
    ai_client, and therefore cannot reach a provider.
    """
    source = inspect.getsource(session_module)

    for forbidden in (
        "ai_client",
        "TextGenerator",
        "requests",
        "openai",
        "anthropic",
        "ollama",
        "prompt",
        "streamlit",
    ):
        assert forbidden not in source, forbidden


def test_importing_the_session_module_does_not_import_ai_client():
    """
    Structural, checked on a clean interpreter: importing the builder
    session must not drag the provider stack in with it.
    """
    import subprocess

    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import ats.builder.session, sys; "
            "print('ai_client' in sys.modules)",
        ],
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "False"


def test_no_helper_accepts_anything_provider_shaped():
    """
    A behavioural backstop: no helper takes an argument that could be a
    generator, a provider, or a prompt.
    """
    for helper in SESSION_HELPERS:
        parameters = list(inspect.signature(helper).parameters)

        # start_session is the factory and takes no session; every
        # other helper's first argument is the session it mutates.
        expected_first = "profile" if helper is start_session else "session"
        assert parameters[0] == expected_first, helper.__name__

        for name in parameters:
            lowered = name.lower()
            assert "generator" not in lowered, helper.__name__
            assert "provider" not in lowered, helper.__name__
            assert "prompt" not in lowered, helper.__name__
            assert "client" not in lowered, helper.__name__


def test_helpers_do_not_perform_io():
    """
    No helper opens a file, a socket, or a subprocess.  Everything they
    do is in-memory bookkeeping.
    """
    opened = []

    def tracking_open(*args, **kwargs):
        opened.append(args[0] if args else kwargs.get("file"))
        return real_open(*args, **kwargs)

    def forbidden(*args, **kwargs):
        raise AssertionError("the builder session must not do this")

    real_open = builtins.open
    real_socket = socket.socket
    real_os_open = os.open

    builtins.open = tracking_open
    socket.socket = forbidden
    os.open = forbidden

    try:
        session = start_session()
        set_current_field(session, "contact.email")
        mark_question_asked(session, "contact.email")
        record_user_answer(session, "Answer.")
        mark_complete(session)
    finally:
        builtins.open = real_open
        socket.socket = real_socket
        os.open = real_os_open

    assert opened == []


# ---------------------------------------------------------------------------
# Package surface
# ---------------------------------------------------------------------------

def test_package_exports_the_documented_api():
    import ats.builder as builder

    for name in (
        "BuilderSession",
        "CandidateProfile",
        "ProfileCertification",
        "ProfileContact",
        "ProfileEducation",
        "ProfileExperience",
        "ProfileProject",
        "mark_complete",
        "mark_question_asked",
        "record_user_answer",
        "set_current_field",
        "start_session",
    ):
        assert name in builder.__all__, name
        assert hasattr(builder, name), name


def test_every_public_helper_is_exported():
    """No helper defined in session.py is left off the package surface."""
    public = {
        name
        for name, value in vars(session_module).items()
        if inspect.isfunction(value)
        and not name.startswith("_")
        and value.__module__ == session_module.__name__
    }

    assert public

    import ats.builder as builder

    for name in public:
        assert name in builder.__all__, name


def test_builder_imports_nothing_from_ats_models():
    """
    The ATS read model and the builder write model stay apart.  Nothing
    in the builder package may import from ats.models.
    """
    import ats.builder.models as builder_models

    for module in (builder_models, session_module):
        source = inspect.getsource(module)

        assert "from ats.models" not in source
        assert "from ats import models" not in source
        assert "from ..models import" not in source


def test_importing_the_builder_does_not_import_ats_models():
    import subprocess

    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import ats.builder, sys; "
            "print('ats.models' in sys.modules)",
        ],
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "False"


@pytest.mark.parametrize("helper", SESSION_HELPERS)
def test_every_helper_is_documented(helper):
    assert helper.__doc__, f"{helper.__name__} has no docstring"
