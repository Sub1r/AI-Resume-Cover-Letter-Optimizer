"""Making the deterministic question sound like a person.

This is the only module in the builder that talks to a model, and it has
exactly one job: take the question ``flow`` already decided on and return
a more natural wording of it.

Everything that matters is decided before this point.  The caller ran
``flow.next_question()``, which chose the field, worked out whether a
repeated entry is involved, and checked the gates.  That decision arrives
here as a ``BuilderQuestion`` argument.  This module never re-derives it,
never looks at which field it is, and never touches the profile - the
imports are the enforcement, since ``flow``, ``answers`` and
``completeness`` are deliberately absent and there is no way to reach a
profile from here.

So what could the model possibly do wrong?  It could answer the question
it was given, or volunteer something it thinks it knows about the
candidate, or return an essay.  The prompt asks it not to, and
``_acceptable`` checks that it did not: a question is short, and it is at
most a couple of lines.  That length bound is the real control here.  It
is deliberately a size check and not a semantic one - judging whether a
sentence *means* something dishonest is the job of a validator built for
facts, and there is nothing factual in a question.

The return type is the safety property.  ``InterviewResult`` carries
wording, a flag, and a message.  There is no field path in it, no value,
and no entry, so there is nothing here that could be mistaken for an
answer and handed to ``submit_answer`` by mistake.

Failing is normal, not exceptional.  A provider being down, a model
mid-swap, a refused key - all of it lands on the deterministic
``question.question`` with ``used_ai=False``, because a slightly stiff
question is a much better outcome than an interview that stops.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from .questions import BOOL, BuilderQuestion
from .session import BuilderSession

if TYPE_CHECKING:
    # Typing only.  Imported lazily because the package re-exports this
    # module, so a runtime import here would drag ai_client - and
    # requests - into every import of ats.builder, including the
    # deterministic modules that are meant to run with no AI present at
    # all.  ``from __future__ import annotations`` above makes the
    # annotation below a string, so nothing needs the name at runtime.
    from ai_client import TextGenerator

# A resume question is one sentence.  This is generous enough for a
# chatty model to say "Could you tell me a bit more about..." and still
# small enough that an essay is rejected outright.
MAX_QUESTION_CHARS = 200

# A follow-up clause plus the question itself.  Past this the model has
# stopped asking and started writing something else.
MAX_QUESTION_LINES = 2

# How many recent turns are shown for continuity.  A handful is enough
# for "thanks" and "and after that?" to read naturally, and a short
# window keeps the model from drifting into summarising the candidate.
CONTEXT_TURNS = 4

_SYSTEM_RULES = """\
You reword questions for a resume-building interview.

Rules:
- Rewrite the supplied question so it sounds natural and conversational.
- Output the question only.
- Do NOT answer the question.
- Do NOT mention, assume, or infer any information about the candidate.
- Do NOT summarise the conversation.
- Do NOT introduce any new question.
- Keep it to one short sentence.
"""


@dataclass(frozen=True, slots=True)
class InterviewResult:
    """
    What to put in front of the candidate.

    ``text`` is always safe to show: the model's wording when it passed
    validation, otherwise the question exactly as it was written.

    ``used_ai`` says whether the model was involved, and ``error`` says
    why not.  A caller can render the same way either way, and choose to
    mention the degradation if it wants to.
    """

    text: str
    used_ai: bool
    error: str | None


def _transcript_context(session: BuilderSession) -> str:
    """
    The most recent turns, for wording continuity only.

    Optional by design - a first question has nothing to refer back to
    and must work without it.  The block is labelled and delimited so the
    model reads it as background, not as material to respond to.
    """
    turns = session.transcript[-CONTEXT_TURNS:]

    if not turns:
        return ""

    lines = [
        f"{turn['role']}: {turn['content']}" for turn in turns
    ]

    return (
        "\n\nRecent conversation (reference only, for tone - do not "
        "respond to it and do not summarise it):\n"
        "<conversation>\n"
        + "\n".join(lines)
        + "\n</conversation>"
    )


def _build_prompt(question: BuilderQuestion, session: BuilderSession) -> str:
    return f"""{_SYSTEM_RULES}
Field being asked about (internal metadata - do not mention it):
{question.field_path}

Question to reword:
{question.question}{_transcript_context(session)}

Reworded question:"""


def _line_count(text: str) -> int:
    return len([line for line in text.splitlines() if line.strip()])


def _acceptable(raw: object) -> tuple[str | None, str | None]:
    """
    Check the model's wording.

    Returns ``(text, None)`` when it is usable, or ``(None, reason)`` when
    it is not.

    Size only, on purpose.  The question is the one thing the model is
    allowed to produce, and it has an obvious shape: short, and at most a
    line or two.  Anything longer is the model answering, elaborating, or
    inventing, and is not worth trying to understand - it is worth
    throwing away and using the deterministic wording instead.
    """
    if not isinstance(raw, str):
        return None, f"AI wording was not text ({type(raw).__name__})."

    text = raw.strip()

    if not text:
        return None, "AI wording was empty."

    if len(text) > MAX_QUESTION_CHARS:
        return (
            None,
            f"AI wording was {len(text)} characters, over the "
            f"{MAX_QUESTION_CHARS} character limit.",
        )

    lines = _line_count(text)

    if lines > MAX_QUESTION_LINES:
        return (
            None,
            f"AI wording was {lines} lines, over the "
            f"{MAX_QUESTION_LINES} line limit.",
        )

    return text, None


class Interviewer:
    """
    Asks the flow's question, in whatever voice the model can manage.

    Holds a ``TextGenerator`` and nothing else.  It is not given a
    profile, an entry, or a way to submit anything, so there is no
    arrangement of calls that would let it record a fact.

    ``generator`` may be None, and that is not a degraded construction -
    the app simply has no AI provider configured.  Every question then
    comes back as the deterministic wording, which is the same outcome as
    a provider that is configured and unreachable.
    """

    def __init__(self, generator: TextGenerator | None) -> None:
        self.generator = generator

    def ask(
        self,
        question: BuilderQuestion,
        session: BuilderSession,
    ) -> InterviewResult:
        """
        Return conversational wording for *question*.

        A yes/no question is returned untouched and the model is never
        called.  Those are answered by an explicit control rather than a
        text box, so there is nothing to make conversational, and asking
        a model to reword a question whose answer must be a strict bool
        only invites the two halves to disagree about what was asked.

        Never raises for a provider failure.  The interview is not
        allowed to end because a backend is unavailable, so every
        problem becomes the deterministic question plus a reason the
        caller may choose to show.
        """
        if question.value_kind == BOOL:
            return InterviewResult(
                text=question.question,
                used_ai=False,
                error=None,
            )

        # No generator at all is the same situation as a generator that
        # failed, and is handled the same way.  The app hands one over
        # only when a provider is configured, and it must not be able to
        # stop the interview by leaving it out: ``None.generate`` would
        # raise AttributeError, which is a programming mistake rather than
        # a provider being down, and the interview would end on a
        # question the candidate never got to answer.
        if self.generator is None:
            return InterviewResult(
                text=question.question,
                used_ai=False,
                error="No AI provider is configured.",
            )

        try:
            raw = self.generator.generate(_build_prompt(question, session))
        except RuntimeError as exc:
            return InterviewResult(
                text=question.question,
                used_ai=False,
                error=f"AI is unavailable: {exc}",
            )

        text, problem = _acceptable(raw)

        if problem is not None:
            return InterviewResult(
                text=question.question,
                used_ai=False,
                error=problem,
            )

        return InterviewResult(text=text, used_ai=True, error=None)
