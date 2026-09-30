"""Walking the candidate through the interview, deterministically.

Every other builder module answers one question.  This one answers
"what now", and it does so by looking at three things and nothing else:
the order in ``BUILDER_QUESTIONS``, what ``session.asked`` already
covers, and what the profile currently says.  There is no model in this
loop and no reading of the candidate's words - the AI may eventually
decide *how to word* a question, but nothing here depends on that, and
the whole flow can be driven from a script of fixed answers.

The design turns on one decision: an entry is a live object, not an
index.  ``session.current_entry`` holds the actual ProfileExperience the
candidate is filling in, so "which job is this?" never has to be
recomputed from a position, and a path like ``experiences[1].company``
never has to exist.  ``answers.apply_answer`` already takes that object,
so nothing here converts one into the other.

Entries are created lazily, on the first real answer in a section.  That
is not only tidier than creating on arrival at the section - it is what
keeps a candidate who has no projects from being left with a blank
project they never mentioned, which completeness would then correctly but
uselessly report as missing forever.

One rule sits on top of that, and it exists because of a deadlock.
Declining the first question of an unstarted section is declining the
whole section, so the question is put behind us - but an answer later in
that same section still creates the entry, and the profile then holds an
entry with a hole in it that nothing would ask about.  So an entry that
exists and still needs a required answer is finished before another one
is started, and the questions it is missing are re-opened at the moment
it appears.  Both halves read the required fields from
``completeness``, so the interview cannot walk past something the
candidate is being shown as missing.
"""

from __future__ import annotations

from dataclasses import dataclass

from .answers import apply_answer
from .completeness import (
    entry_missing_fields,
    first_incomplete_entry,
    profile_is_complete,
)
from .models import REPEATABLE_SECTIONS, SECTION_ADDER_NAMES, Entry
from .questions import BUILDER_QUESTIONS, BuilderQuestion
from .session import (
    BuilderSession,
    mark_complete,
    mark_question_asked,
    set_current_field,
)

# The one section with a gate.  has_experience is a tri-state, and each
# of its three values means something different for what comes next.
EXPERIENCE_SECTION = "experiences"
EXPERIENCE_GATE_FIELD = "has_experience"


@dataclass(frozen=True, slots=True)
class NextQuestion:
    """
    The next question, and the entry it applies to.

    ``entry`` is the entry that already exists for this section, or None
    when the section has not been started.  None on a profile-level
    question simply means the question is not about an entry.
    """

    question: BuilderQuestion
    entry: Entry | None


def _section_of(field_path: str) -> str:
    """The leading segment, which is the section or a top-level field."""
    return field_path.split(".", 1)[0]


def _is_entry_question(question: BuilderQuestion) -> bool:
    return _section_of(question.field_path) in REPEATABLE_SECTIONS


def _entry_for(
    session: BuilderSession,
    question: BuilderQuestion,
) -> Entry | None:
    """
    The entry an answer to *question* belongs to, or None when the
    question is not about an entry.

    The entry the session is inside comes first, because that is the one
    the candidate is filling in.  Failing that, an entry of the right
    kind that already exists: a section can hold an entry that still
    needs an answer while ``current_entry`` points elsewhere, and the
    answer to that outstanding question belongs to it rather than to a
    fresh entry nobody has asked for yet.
    """
    section = _section_of(question.field_path)
    expected = REPEATABLE_SECTIONS[section]

    # An entry left over from a previous section is not this section's
    # entry, so it is passed over rather than reused.
    if isinstance(session.current_entry, expected):
        return session.current_entry

    return first_incomplete_entry(session.profile, section)


def _reopen_gaps(
    session: BuilderSession,
    section: str,
    entry: Entry,
) -> None:
    """
    Re-open the required questions of *section* that *entry* still has
    no value for.

    Called whenever the interview arrives at an entry, so the flow can
    never walk past a field that entry needs.

    The failure this prevents is a deadlock, and it is worth stating
    plainly because ``asked`` looks like enough on its own.  A candidate
    who declines ``certifications.name`` on an unstarted section is
    declining the whole section, so the question is marked asked and no
    entry is created - correct so far.  But answering ``issuer`` a
    moment later *does* create the entry, and the profile now holds a
    certification with no name.  ``asked`` says the name was dealt
    with, so nothing asks it again, ``profile_missing_fields`` reports
    ``certifications[0].name`` for ever, and the candidate is told to
    add another certification - which creates a second entry and leaves
    the first one nameless still.  The question had to be re-opened at
    the moment the entry appeared.

    Which questions to re-open is ``entry_missing_fields``' answer, the
    same table completeness reports from, so the flow and the checklist
    cannot disagree about what the entry still needs.
    """
    gaps = entry_missing_fields(section, entry)

    if not gaps:
        return

    for question in BUILDER_QUESTIONS:
        if not question.required:
            continue

        if _section_of(question.field_path) != section:
            continue

        if question.field_path.rsplit(".", 1)[-1] in gaps:
            session.asked.discard(question.field_path)


def _section_is_skipped(session: BuilderSession, question: BuilderQuestion) -> bool:
    """
    Whether this question is not going to be asked.

    Only the experience section has a gate, and only because
    ``has_experience`` is the one question in the list whose answer
    changes whether a block of questions applies at all:

      None  - not answered yet, so the gate question itself is still
              ahead of us in the list and the experience questions must
              wait
      True  - ask them
      False - they are not asked at all

    Skipped questions are filtered out of the scan rather than marked
    asked.  Filtering keeps the decision reversible: nothing has to be
    undone if the candidate changes their mind, and asking the same
    question again still works.
    """
    if _section_of(question.field_path) != EXPERIENCE_SECTION:
        return False

    return session.profile.has_experience is not True


def next_question(session: BuilderSession) -> NextQuestion | None:
    """
    The next question to put to the candidate, or None if there is none.

    The scan is the first unanswered, unskipped question in
    ``BUILDER_QUESTIONS`` order.  That is the entire selection rule, and
    it is why the order of that tuple is a specification rather than an
    implementation detail.

    Returns None when the list is exhausted.  That is not the same as a
    complete profile: a candidate who skipped a required field has run
    out of questions while still incomplete, and ``update_completion``
    is what reflects that honestly.  Guessing a follow-up question is
    out of scope for v1.

    Pure.  It reads the session and returns a value; it does not mark
    anything asked, set a current field, or touch the profile.
    """
    for question in BUILDER_QUESTIONS:

        if question.field_path in session.asked:
            continue

        if _section_is_skipped(session, question):
            continue

        entry = None

        if _is_entry_question(question):
            entry = _entry_for(session, question)

        return NextQuestion(question, entry)

    return None


def begin_entry(
    session: BuilderSession,
    question: BuilderQuestion,
) -> Entry | None:
    """
    Position the session on an entry, creating one if the section is new.

    Returns the entry the question should be answered against, or None
    for a profile-level question - which also clears ``current_entry``,
    so the session never claims to be inside a section it has left.

    Called once per real answer, so it is idempotent within a section:
    the first answer creates the entry, and every later answer in that
    section gets the same one back.  This is where a second job would be
    created, and nothing else in the codebase creates entries.

    A section with an entry that still needs a required answer is not
    given a new one.  Creating a second entry there would leave the
    answer going to the entry nobody had seen while the gap stayed where
    it was, and ``_reopen_gaps`` then re-asks it against the entry that
    actually needs it.  Either way the flow asks for it; the difference
    is which entry ends up holding the candidate's words.
    """
    section = _section_of(question.field_path)
    expected = REPEATABLE_SECTIONS.get(section)

    if expected is None:
        session.current_entry = None

        return None

    if isinstance(session.current_entry, expected):
        return session.current_entry

    entry = first_incomplete_entry(session.profile, section)

    if entry is None:
        entry = getattr(session.profile, SECTION_ADDER_NAMES[section])()

    session.current_entry = entry
    _reopen_gaps(session, section, entry)

    return entry


def _answer_is_skipped(answer: object) -> bool:
    """
    Whether this answer is a skip.

    A bool is never a skip: a yes/no question has no "not answered yet"
    answer, and the profile's tri-state is how that is recorded - by not
    asking at all.
    """
    return isinstance(answer, str) and answer.strip() == ""


def _stays_pending(
    session: BuilderSession,
    question: BuilderQuestion,
    answer: object,
) -> bool:
    """
    Whether this turn should leave the question on the list.

    A required question the candidate declined stays pending, so
    ``next_question`` offers it again.  Marking it asked would let the
    flow walk past something the profile still needs, and the interview
    would end with required fields unfilled and nothing left to ask -
    the flow running dry while the profile is incomplete, which is the
    one state a candidate cannot act on.

    The exception is a required question in a repeatable section that
    has not been started.  There, declining the question is declining
    the whole section: no entry exists for it to belong to, and
    completeness only asks about entries that do exist.  Holding those
    questions open would mean a candidate with no projects could never
    get past the project questions.

    "Started" is read off the profile rather than off
    ``session.current_entry``, because the cursor is not the fact.  It
    is cleared every time the interview answers a profile-level
    question and every time a caller reopens a section, so a candidate
    who had already given a certification an issuer, then added a job
    elsewhere, would find ``current_entry`` empty while the
    certification sat there with no name - and declining the name would
    be recorded as declining a section that had in fact been started.
    That is the deadlock: a required question marked asked with nothing
    to ask it again and nothing on the profile that can be filled.  The
    profile is where "started" is recorded, so the profile is what this
    reads.

    This is the flow's decision, so it lives here.  ``apply_answer``
    stays a pure value application and keeps treating every empty answer
    as a skip, required or not.
    """
    if not _answer_is_skipped(answer):
        return False

    if not question.required:
        return False

    return not (
        _is_entry_question(question)
        and not getattr(session.profile, _section_of(question.field_path))
    )


def submit_answer(
    session: BuilderSession,
    question: BuilderQuestion,
    answer: str | bool,
) -> None:
    """
    Record one turn: apply the answer, mark it asked, update completion.

    The whole deterministic turn, in the one order that is correct -
    the answer is written before the question is marked asked, so an
    exception from a rejected value leaves the question still pending
    rather than silently skipped.

    A skipped answer creates no entry.  ``apply_answer`` records the
    turn in the transcript and returns without writing, which is what
    lets a candidate decline an entire section without ending up with a
    blank one blocking completeness.

    Whether a declined required question is marked asked is decided by
    ``_stays_pending``, not here: the turn is always recorded, but only a
    question the candidate has genuinely put off stays open.
    """
    set_current_field(session, question.field_path)

    entry = None if _answer_is_skipped(answer) else begin_entry(
        session, question
    )

    apply_answer(session, question, answer, entry=entry)

    if not _stays_pending(session, question, answer):
        mark_question_asked(session, question.field_path)

    update_completion(session)


def update_completion(session: BuilderSession) -> None:
    """
    Reflect the profile's completeness onto the session.

    The only place the two independent judgements meet.
    ``completeness`` decides whether the profile is renderable and
    ``session.complete`` records that for whoever is driving the UI; each
    keeps its own rule, and neither imports the other.
    """
    mark_complete(session, profile_is_complete(session.profile))
