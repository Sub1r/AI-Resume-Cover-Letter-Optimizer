"""Turning a raw answer into a fact on the profile.

This is the boundary where the principle becomes enforceable:

    AI asks.  Application records.  AI does not decide what the
    candidate stated.

So the only thing that happens here is a **write**.  ``apply_answer``
takes a question whose ``field_path`` the application already knows, and
puts the candidate's own words into the field that question names.  It
does not read the answer for meaning, does not call a model, and does not
touch any field other than the one named.

How the value is converted is not decided here either - it is declared on
the question as ``value_kind`` (see ``questions``).  A conversion is a
decision, and decisions live in the specification, where a reviewer can
read all of them in one place.  What remains in this module is the
mechanics of applying one.

There is no path parser.  The field name is everything after the last
dot, and the target object is decided by exactly two things the caller
already knows: which question this is, and which entry it belongs to.
``BuilderQuestion.field_path`` is a template (``experiences.company``), so
it cannot address ``experiences[1].company`` on its own - which is
precisely why the entry is passed as a live object instead of an index.
Nothing here counts entries or keeps a cursor.
"""

from __future__ import annotations

from .models import (
    CandidateProfile,
    ProfileCertification,
    ProfileContact,
    ProfileEducation,
    ProfileExperience,
    ProfileProject,
)
from .questions import BOOL, LINES, MULTI, TEXT, BuilderQuestion
from .session import BuilderSession, record_user_answer

# The container rules, spelled out.  Three cases, fixed by the spec, and
# deliberately not a resolver that could grow a fourth.
#
#   entry given   -> that entry, and the caller has already decided which
#                     job or project this is
#   contact.*     -> the one sub-object on the profile
#   anything else -> the profile itself
CONTACT_PREFIX = "contact."

# The entry type each repeatable section is made of.  Used to reject a
# Project passed to an experience question, which would otherwise write
# the value somewhere real but wrong.
SECTION_ENTRY_TYPES = {
    "experiences": ProfileExperience,
    "education": ProfileEducation,
    "projects": ProfileProject,
    "certifications": ProfileCertification,
}

# The explicit creator for each repeatable section, named here only so
# the error message can point at the right call.
SECTION_ADDER_NAMES = {
    "experiences": "add_experience",
    "education": "add_education",
    "projects": "add_project",
    "certifications": "add_certification",
}


def _field_name(question: BuilderQuestion) -> str:
    """
    Everything after the last dot.

    Not parsing: there is no grammar here, no brackets, and no index.
    The two-segment shape of every path in ``BUILDER_QUESTIONS`` is
    checked by the tests, so a malformed path fails in CI rather than
    mid-interview.
    """
    return question.field_path.rsplit(".", 1)[-1]


def _container(
    profile: CandidateProfile,
    question: BuilderQuestion,
    entry: object | None,
) -> object:
    """
    Work out what gets written to.

    Raises rather than guessing: handing a ProfileProject to an
    experience question is a programming error, and quietly writing to it
    would put a real fact in the wrong place - the one failure mode this
    whole layer exists to prevent.
    """
    if entry is None:
        prefix = question.field_path.split(".", 1)[0]

        if prefix in SECTION_ENTRY_TYPES:
            adder = SECTION_ADDER_NAMES[prefix]

            raise TypeError(
                f"{question.field_path} belongs to an entry, but no entry "
                f"was given. Create one with CandidateProfile.{adder}() "
                f"and pass it in as entry."
            )

        if question.field_path.startswith(CONTACT_PREFIX):
            return profile.contact

        return profile

    prefix = question.field_path.split(".", 1)[0]
    expected = SECTION_ENTRY_TYPES.get(prefix)

    if expected is None:
        raise TypeError(
            f"{question.field_path} is not an entry question and takes no "
            f"entry, but an entry was given"
        )

    if not isinstance(entry, expected):
        raise TypeError(
            f"{question.field_path} needs a {expected.__name__}, "
            f"got {type(entry).__name__}"
        )

    return entry


def _convert(question: BuilderQuestion, answer: object) -> object:
    """
    Apply the question's declared conversion to the raw answer.

    Each branch is mechanical: a delimiter split or nothing at all.  No
    branch reads the answer for meaning, and none of them reword,
    summarise, re-case, or deduplicate what the candidate said.
    """
    if question.value_kind == TEXT:
        if not isinstance(answer, str):
            raise TypeError(
                f"{question.field_path} is a text field and needs a "
                f"string, got {type(answer).__name__}"
            )

        return answer

    if question.value_kind == MULTI:
        if not isinstance(answer, str):
            raise TypeError(
                f"{question.field_path} is a multi field and needs a "
                f"string, got {type(answer).__name__}"
            )

        # Commas only.  The candidate chose the delimiter.  Not splitting
        # on "and", newlines, or sentence punctuation would be the
        # application deciding where one skill ends and the next begins,
        # and not preserving the order would be it discarding a choice
        # the candidate made.
        return [item.strip() for item in answer.split(",")]

    if question.value_kind == LINES:
        if not isinstance(answer, str):
            raise TypeError(
                f"{question.field_path} is a lines field and needs a "
                f"string, got {type(answer).__name__}"
            )

        # Newlines only.  An answer with no newline is one accomplishment
        # and stays one.  Splitting on sentence boundaries would be
        # editing the candidate's prose into a structure they did not
        # give.
        return [line.strip() for line in answer.split("\n")]

    if question.value_kind == BOOL:
        # Strictly typed, and this is the principle rather than a
        # technicality.  Working out that "yeah, I guess so" means True
        # is deciding what a person said, which is the one job the LLM
        # is not allowed to do and the application is not allowed to
        # do either.  The UI asks this as an explicit choice and passes
        # a real bool; anything else is a bug worth crashing on.
        if not isinstance(answer, bool):
            raise TypeError(
                f"{question.field_path} is a yes/no question and needs an "
                f"actual bool, got {type(answer).__name__}. Do not pass a "
                f"string to be interpreted - ask the candidate."
            )

        return answer

    raise ValueError(f"unknown value_kind: {question.value_kind!r}")


def apply_answer(
    session: BuilderSession,
    question: BuilderQuestion,
    answer: str | bool,
    entry: object | None = None,
) -> None:
    """
    Record *answer* against *question* and write it to the profile.

    *entry* is the specific ProfileExperience / ProfileEducation /
    ProfileProject / ProfileCertification being filled in, obtained from
    ``CandidateProfile.add_*``.  It is required for entry questions and
    must be omitted for profile-level ones.

    Three behaviours worth stating outright, because they are decisions
    rather than details:

    * An empty answer is a skip.  Nothing is written and the field keeps
      whatever it already held, because a candidate who skips a question
      has not asked to lose an answer they gave earlier.  Clearing is a
      different intention and is not reachable from here.  This applies
      to text answers only: a yes/no question has no "skipped" state, and
      the tri-state on the profile is how "not asked yet" is recorded.
    * Re-answering replaces.  Not appends.  Appending would turn a
      reworded answer into two bullets and a repeated answer into
      ``["Python", "Python"]``, which makes the stored value depend on
      how many times the candidate was asked.
    * The raw answer goes into the transcript first, and it goes in
      verbatim.  The transcript is the record of what was said; the
      profile is the record of what it meant, and only the declared
      conversion above stands between them.
    """
    record_user_answer(
        session, answer if isinstance(answer, str) else str(answer),
    )

    # Typed strictly, and checked before the skip below: an empty string
    # is still a string, and letting it through as a "skip" would give
    # BOOL questions a way to be fed text that nothing ever rejects.
    if question.value_kind == BOOL:
        if not isinstance(answer, bool):
            raise TypeError(
                f"{question.field_path} is a yes/no question and needs an "
                f"actual bool, got {type(answer).__name__}. Do not pass a "
                f"string to be interpreted - ask the candidate."
            )
    elif isinstance(answer, str) and answer.strip() == "":
        return

    container = _container(session.profile, question, entry)
    setattr(container, _field_name(question), _convert(question, answer))
