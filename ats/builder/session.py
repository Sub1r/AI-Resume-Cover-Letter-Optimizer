"""Conversation state for the builder interview.

A BuilderSession records *what has been asked* and *what has been said*,
and nothing else.  It is the bookkeeping half of the interview, and it is
entirely deterministic.

The invariant that matters: no helper in this module writes to
``session.profile``.  Moving a candidate's words into a field is an act
of interpretation, and it belongs in a future ``answers`` layer that can
be tested for exactly that.  Until that layer exists the profile is
read-only from here, so the model can never end up owning a fact by
accident.

There is no field-path parser here either.  ``current_field_path`` is
carried as an opaque string: deciding what a path means is a question
for the question script, not for the session.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .models import CandidateProfile


@dataclass(slots=True)
class BuilderSession:
    """
    State of one builder interview.

    ``slots=True`` matches ``ats.rewrite.rewrite_models``: Streamlit
    holds this object in session_state and re-runs the script on every
    interaction, so the per-rerun allocation cost is worth avoiding.
    It is used here and NOT on CandidateProfile, which is expected to
    grow fields and could not have slots added after class creation.
    """

    profile: CandidateProfile = field(default_factory=CandidateProfile)
    transcript: list[dict[str, str]] = field(default_factory=list)
    current_field_path: str = ""
    asked: set[str] = field(default_factory=set)
    complete: bool = False


def start_session(
    profile: CandidateProfile | None = None,
) -> BuilderSession:
    """
    Begin a builder interview.

    Passing an existing profile continues a partly filled one; passing
    none starts from an empty profile.  Either way the session records no
    facts of its own.
    """
    return BuilderSession(
        profile=profile if profile is not None else CandidateProfile(),
    )


def record_user_answer(session: BuilderSession, text: str) -> None:
    """
    Append what the candidate said to the transcript.

    The only helper that stores candidate words, and it stores them as
    one opaque string.  Interpreting them - deciding that the answer
    belongs to ``contact.email``, say - is not this module's job, so the
    profile is untouched.
    """
    session.transcript.append({"role": "user", "content": text})


def mark_question_asked(session: BuilderSession, field_path: str) -> None:
    """
    Record that a field has been put to the candidate.

    Bookkeeping only.  A repeat question is still a legitimate event - a
    candidate may skip a field and be asked again - so this does not
    refuse to mark a field twice.
    """
    session.asked.add(field_path)


def set_current_field(session: BuilderSession, field_path: str) -> None:
    """
    Point the session at the field the interview is currently on.

    The path is stored verbatim.  Nothing validates or resolves it, so
    this cannot reject a field the question script legitimately wants.
    """
    session.current_field_path = field_path


def mark_complete(session: BuilderSession, complete: bool = True) -> None:
    """
    Mark the interview finished, or reopen it.

    Deliberately unconditional.  Whether the profile is actually complete
    enough to render is a question for a ``completeness`` module, and
    duplicating that rule here would give two answers to one question.
    """
    session.complete = complete
