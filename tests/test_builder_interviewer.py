"""
Tests for the conversational interviewer.

The interviewer is the only place a model touches the builder, so these
tests are mostly about what it must NOT do.  The fake generator records
its prompt and returns fixed text, which lets a test assert on the prompt
directly instead of trusting that a real model would behave.

The load-bearing tests are the two immutability ones: ask() must leave
the profile and the session exactly as it found them.  That is the
property the whole architecture rests on, and it is cheap to state and
cheap to break.
"""

import ast
import copy
import inspect

import pytest

from ats.builder import interviewer as interviewer_module
from ats.builder.completeness import profile_is_complete
from ats.builder.flow import next_question, submit_answer
from ats.builder.interviewer import (
    CONTEXT_TURNS,
    MAX_QUESTION_CHARS,
    MAX_QUESTION_LINES,
    InterviewResult,
    Interviewer,
    _acceptable,
)
from ats.builder.questions import BOOL, BUILDER_QUESTIONS, question_for
from ats.builder.session import start_session


class FakeGenerator:
    """Records prompts, returns a canned reply or raises a canned error."""

    def __init__(self, reply="Could you tell me your full name?", error=None):
        self.reply = reply
        self.error = error
        self.prompts = []
        self.model = "fake-model"

    def generate(self, prompt: str) -> str:
        self.prompts.append(prompt)

        if self.error is not None:
            raise self.error

        return self.reply


def q(path: str):
    return question_for(path)


def make(reply="Could you tell me your full name?", error=None) -> Interviewer:
    return Interviewer(FakeGenerator(reply=reply, error=error))


# ---------------------------------------------------------------------------
# Valid output
# ---------------------------------------------------------------------------

def test_valid_output_is_returned():
    result = make("So, what's your full name?").ask(
        q("contact.full_name"), start_session()
    )

    assert result.text == "So, what's your full name?"
    assert result.used_ai is True
    assert result.error is None


def test_surrounding_whitespace_is_stripped():
    result = make("  What's your name?  \n").ask(
        q("contact.full_name"), start_session()
    )

    assert result.text == "What's your name?"
    assert result.used_ai is True


def test_a_single_line_of_exact_limit_length_is_accepted():
    reply = "x" * MAX_QUESTION_CHARS

    result = make(reply).ask(q("contact.full_name"), start_session())

    assert result.text == reply
    assert result.used_ai is True


def test_two_non_empty_lines_are_accepted():
    result = make("Happy to help.\nWhat's your full name?").ask(
        q("contact.full_name"), start_session()
    )

    assert result.used_ai is True


# ---------------------------------------------------------------------------
# Provider failure
# ---------------------------------------------------------------------------

def test_runtime_error_falls_back_to_the_deterministic_question():
    interviewer = make(error=RuntimeError("Unable to connect to Ollama."))

    result = interviewer.ask(q("contact.full_name"), start_session())

    assert result.text == "What is your full name?"
    assert result.used_ai is False
    assert result.error is not None
    assert "Unable to connect to Ollama." in result.error


def test_provider_failure_is_not_re_raised():
    interviewer = make(error=RuntimeError("boom"))

    result = interviewer.ask(q("contact.full_name"), start_session())

    assert isinstance(result, InterviewResult)


def test_a_missing_api_key_still_falls_back():
    """The shape the real providers raise when unconfigured."""
    result = make(
        error=RuntimeError("Groq API key is missing. Set the GROQ_API_KEY "
                           "environment variable."),
    ).ask(q("contact.full_name"), start_session())

    assert result.text == "What is your full name?"
    assert result.used_ai is False
    assert result.error is not None


# ---------------------------------------------------------------------------
# Output validation
# ---------------------------------------------------------------------------

def test_empty_output_falls_back():
    result = make("").ask(q("contact.full_name"), start_session())

    assert result.text == "What is your full name?"
    assert result.used_ai is False
    assert "empty" in result.error.lower()


def test_whitespace_only_output_falls_back():
    result = make("   \n\t  \n ").ask(q("contact.full_name"), start_session())

    assert result.text == "What is your full name?"
    assert result.used_ai is False
    assert result.error is not None


def test_overlong_output_falls_back():
    result = make("y" * (MAX_QUESTION_CHARS + 1)).ask(
        q("contact.full_name"), start_session()
    )

    assert result.text == "What is your full name?"
    assert result.used_ai is False
    assert str(MAX_QUESTION_CHARS) in result.error


def test_output_at_the_character_limit_plus_one_is_rejected():
    """Pins the boundary exactly, so the constant cannot drift silently."""
    interviewer = make("z" * (MAX_QUESTION_CHARS + 1))

    assert interviewer.ask(q("contact.full_name"),
                           start_session()).used_ai is False

    interviewer = make("z" * MAX_QUESTION_CHARS)

    assert interviewer.ask(q("contact.full_name"),
                           start_session()).used_ai is True


def test_more_than_two_non_empty_lines_falls_back():
    result = make("Line one\nLine two\nLine three").ask(
        q("contact.full_name"), start_session()
    )

    assert result.text == "What is your full name?"
    assert result.used_ai is False
    assert "line" in result.error.lower()


def test_two_lines_plus_blank_lines_is_still_two_lines():
    """Blank lines are not content; counting them would be pedantic."""
    result = make("Line one\n\n\nLine two").ask(
        q("contact.full_name"), start_session()
    )

    assert result.used_ai is True


def test_three_lines_where_two_are_blank_is_accepted():
    result = make("First question here\n   \nSecond question here").ask(
        q("contact.full_name"), start_session()
    )

    assert result.used_ai is True


def test_non_text_output_falls_back():
    """A provider that somehow returned a structure must not crash us."""
    result = make(reply=None).ask(q("contact.full_name"), start_session())

    assert result.text == "What is your full name?"
    assert result.used_ai is False
    assert result.error is not None


def test_the_character_limit_is_a_single_clear_constant():
    assert isinstance(MAX_QUESTION_CHARS, int)
    assert MAX_QUESTION_CHARS > 0
    assert MAX_QUESTION_LINES == 2


def test_a_realistic_question_fits_inside_the_limit():
    """The longest deterministic question must pass its own validator."""
    for question in BUILDER_QUESTIONS:
        if question.value_kind == BOOL:
            continue

        text, problem = _acceptable(question.question)

        assert problem is None, question.field_path
        assert text == question.question.strip()


# ---------------------------------------------------------------------------
# BOOL questions
# ---------------------------------------------------------------------------

def test_bool_question_never_calls_the_generator():
    generator = FakeGenerator()
    interviewer = Interviewer(generator)

    interviewer.ask(q("has_experience"), start_session())

    assert generator.prompts == []


def test_bool_question_returns_deterministic_wording():
    result = make().ask(q("has_experience"), start_session())

    assert result.text == "Do you have any work experience to include?"
    assert result.used_ai is False
    assert result.error is None


def test_is_current_is_also_a_bool_question():
    session = start_session()
    answer_until(session, "has_experience", True)

    generator = FakeGenerator()
    result = Interviewer(generator).ask(
        q("experiences.is_current"), session,
    )

    assert generator.prompts == []
    assert result.text == "Are you still working there?"
    assert result.used_ai is False


def test_a_bool_question_is_not_asked_of_a_failing_provider():
    """It never reaches the provider, so it never fails."""
    result = make(error=RuntimeError("boom")).ask(
        q("has_experience"), start_session()
    )

    assert result.text == "Do you have any work experience to include?"
    assert result.used_ai is False
    assert result.error is None


def answer_until(session, path, answer) -> None:
    while True:
        step = next_question(session)

        assert step is not None

        if step.question.field_path == path:
            submit_answer(session, step.question, answer)

            return

        value = True if step.question.value_kind == BOOL else "value"
        submit_answer(session, step.question, value)


# ---------------------------------------------------------------------------
# The prompt
# ---------------------------------------------------------------------------

def test_prompt_contains_the_supplied_field_path():
    generator = FakeGenerator()

    Interviewer(generator).ask(q("contact.email"), start_session())

    assert "contact.email" in generator.prompts[0]


def test_prompt_contains_the_question_text():
    generator = FakeGenerator()

    Interviewer(generator).ask(q("contact.full_name"), start_session())

    assert "What is your full name?" in generator.prompts[0]


def test_prompt_explicitly_says_not_to_answer():
    generator = FakeGenerator()

    Interviewer(generator).ask(q("contact.full_name"), start_session())

    prompt = generator.prompts[0]

    assert "Do NOT answer the question." in prompt


@pytest.mark.parametrize("forbidden", [
    "infer any information about the candidate",
    "summarise the conversation",
    "introduce any new question",
])
def test_prompt_states_the_prohibitions(forbidden):
    generator = FakeGenerator()

    Interviewer(generator).ask(q("contact.full_name"), start_session())

    assert forbidden in generator.prompts[0]


def test_prompt_labels_the_field_as_metadata_not_content():
    generator = FakeGenerator()

    Interviewer(generator).ask(q("contact.email"), start_session())

    prompt = generator.prompts[0]

    assert "internal metadata" in prompt
    assert "do not mention it" in prompt


def test_prompt_forbids_candidate_facts():
    generator = FakeGenerator()

    Interviewer(generator).ask(q("contact.full_name"), start_session())

    assert "Do NOT mention" in generator.prompts[0]


# ---------------------------------------------------------------------------
# Transcript context
# ---------------------------------------------------------------------------

def test_empty_session_produces_a_usable_prompt():
    generator = FakeGenerator()

    result = Interviewer(generator).ask(
        q("contact.full_name"), start_session()
    )

    assert result.used_ai is True
    assert generator.prompts[0].strip()


def test_transcript_appears_in_the_prompt():
    session = start_session()
    submit_answer(session, q("contact.full_name"), "Ada Lovelace")

    generator = FakeGenerator()
    Interviewer(generator).ask(q("contact.email"), session)

    assert "Ada Lovelace" in generator.prompts[0]


def test_transcript_is_delimited_and_labelled_reference_only():
    session = start_session()
    submit_answer(session, q("contact.full_name"), "Ada Lovelace")

    generator = FakeGenerator()
    Interviewer(generator).ask(q("contact.email"), session)

    prompt = generator.prompts[0]

    assert "<conversation>" in prompt
    assert "</conversation>" in prompt
    assert "reference only" in prompt


def test_long_transcript_is_truncated_to_recent_turns():
    session = start_session()

    for _ in range(12):
        submit_answer(session, q("contact.full_name"), "old answer")

    generator = FakeGenerator()
    Interviewer(generator).ask(q("contact.email"), session)

    prompt = generator.prompts[0]

    # The turns are all identical, so count the delimited block lines
    # rather than looking for distinct content.
    assert prompt.count("user: old answer") == CONTEXT_TURNS


def test_a_short_transcript_is_kept_whole():
    session = start_session()
    submit_answer(session, q("contact.full_name"), "Ada Lovelace")

    generator = FakeGenerator()
    Interviewer(generator).ask(q("contact.email"), session)

    assert generator.prompts[0].count("user: Ada Lovelace") == 1


def test_no_conversation_block_when_there_is_no_transcript():
    generator = FakeGenerator()

    Interviewer(generator).ask(q("contact.full_name"), start_session())

    assert "<conversation>" not in generator.prompts[0]


def test_context_window_is_a_small_defined_number():
    assert CONTEXT_TURNS == 4
    assert 1 <= CONTEXT_TURNS <= 8


# ---------------------------------------------------------------------------
# Immutability
# ---------------------------------------------------------------------------

def test_ask_does_not_mutate_the_profile():
    session = start_session()
    session.profile.contact.full_name = "Ada Lovelace"
    session.profile.skills.append("Python")
    entry = session.profile.add_experience()
    entry.company = "Acme"
    before = copy.deepcopy(session.profile)

    make().ask(q("contact.email"), session)

    assert session.profile == before


def test_ask_does_not_mutate_the_session():
    session = start_session()
    submit_answer(session, q("contact.full_name"), "Ada Lovelace")
    before = copy.deepcopy(session)

    make().ask(q("contact.email"), session)

    assert session == before


def test_ask_does_not_create_an_entry():
    session = start_session()
    answer_until(session, "has_experience", True)

    make().ask(q("experiences.company"), session)

    assert session.profile.experiences == []


def test_ask_does_not_mark_anything_asked():
    session = start_session()
    before = set(session.asked)

    make().ask(q("contact.full_name"), session)

    assert session.asked == before


def test_ask_does_not_change_completion():
    session = start_session()
    submit_answer(session, q("contact.full_name"), "Ada Lovelace")
    before = session.complete

    make().ask(q("contact.email"), session)

    assert session.complete is before


def test_ask_does_not_mutate_even_on_fallback():
    session = start_session()
    before = copy.deepcopy(session)

    make(reply="").ask(q("contact.full_name"), session)

    assert session == before


# ---------------------------------------------------------------------------
# Result contract
# ---------------------------------------------------------------------------

def test_used_ai_true_implies_no_error():
    result = make("A natural question?").ask(
        q("contact.full_name"), start_session()
    )

    assert result.used_ai is True
    assert result.error is None


def test_used_ai_false_whenever_a_fallback_happens():
    for interviewer in (
        make(error=RuntimeError("boom")),
        make(reply=""),
        make(reply="   "),
        make(reply="x" * (MAX_QUESTION_CHARS + 1)),
        make(reply="a\nb\nc"),
    ):
        result = interviewer.ask(q("contact.full_name"), start_session())

        assert result.used_ai is False
        assert result.error is not None


def test_every_result_has_showable_text():
    for interviewer in (
        make(),
        make(reply=""),
        make(error=RuntimeError("boom")),
        make(reply="a\nb\nc"),
    ):
        result = interviewer.ask(q("contact.full_name"), start_session())

        assert result.text.strip()


def test_interview_result_is_immutable():
    import dataclasses

    assert dataclasses.is_dataclass(InterviewResult)

    result = InterviewResult(text="hi", used_ai=True, error=None)

    with pytest.raises(Exception):
        result.text = "changed"


def test_interview_result_carries_no_answer_channel():
    """
    The structural safety property: there is nowhere to put a value, a
    field path, or an entry, so nothing here can reach submit_answer.
    """
    from dataclasses import fields

    assert [f.name for f in fields(InterviewResult)] == [
        "text",
        "used_ai",
        "error",
    ]


# ---------------------------------------------------------------------------
# Safety boundary
# ---------------------------------------------------------------------------

def test_module_does_not_import_the_deterministic_layers():
    tree = ast.parse(inspect.getsource(interviewer_module))
    imported = set()

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imported.add("." * node.level + (node.module or ""))

    assert imported == {
        "__future__",
        "dataclasses",
        "typing",
        "ai_client",
        ".questions",
        ".session",
    }


def test_ai_client_is_imported_for_typing_only():
    """
    The package re-exports this module, so a runtime import of
    ai_client here would pull requests into every import of
    ats.builder - including the deterministic modules.

    Checked from the source rather than sys.modules, because the test
    session shares one interpreter with the other AI tests and cannot
    observe a clean import.  The subprocess test below is what actually
    proves it.
    """
    source = inspect.getsource(interviewer_module)

    assert "if TYPE_CHECKING:" in source
    assert "from ai_client import TextGenerator" in source


def test_the_builder_package_does_not_import_ai_client():
    import subprocess
    import sys

    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import ats.builder, sys; print('ai_client' in sys.modules)",
        ],
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "False"


def test_module_mentions_no_forbidden_dependency():
    source = inspect.getsource(interviewer_module)

    for forbidden in (
        "from .flow",
        "from .answers",
        "from .completeness",
        "import flow",
        "import answers",
        "import completeness",
    ):
        assert forbidden not in source, forbidden


def test_module_mentions_no_ui():
    source = inspect.getsource(interviewer_module)

    assert "streamlit" not in source


def test_module_mentions_no_path_parser():
    source = inspect.getsource(interviewer_module)

    assert "rsplit" not in source
    assert "split(\".\")" not in source


def test_importing_interviewer_does_not_pull_in_the_rewrite_stack():
    import subprocess
    import sys

    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import ats.builder.interviewer, sys; "
            "print(any(m.startswith('ats.rewrite') for m in sys.modules))",
        ],
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "False"


def test_interviewer_only_holds_a_generator():
    interviewer = make()

    assert [name for name in vars(interviewer) if not name.startswith("_")] \
        == ["generator"]


# ---------------------------------------------------------------------------
# Full loop
# ---------------------------------------------------------------------------

def test_full_loop_with_a_working_generator_completes_the_profile():
    """
    The interviewer is a passenger.  Wiring it in changes no facts: the
    same profile is produced with and without it.
    """
    session = start_session()
    interviewer = make("A friendlier version of the question?")

    while next_question(session) is not None:
        step = next_question(session)
        result = interviewer.ask(step.question, session)

        assert result.text.strip()

        value = True if step.question.value_kind == BOOL else "a value"
        submit_answer(session, step.question, value)

    assert profile_is_complete(session.profile) is True
    assert session.complete is True


def test_full_loop_with_a_broken_generator_produces_the_same_profile():
    """
    Same profile with a dead provider, because the wording was never
    carrying anything.  This is the test that says the AI is optional.
    """
    def run(error):
        session = start_session()
        interviewer = make(error=error)

        while next_question(session) is not None:
            step = next_question(session)
            interviewer.ask(step.question, session)

            value = True if step.question.value_kind == BOOL else "a value"
            submit_answer(session, step.question, value)

        return session.profile

    assert run(None) == run(RuntimeError("boom"))


def test_the_interviewer_is_never_given_the_answer():
    """
    ask() takes a question and a session.  There is no parameter through
    which a candidate's answer could reach the model.
    """
    assert list(inspect.signature(Interviewer.ask).parameters) == [
        "self",
        "question",
        "session",
    ]


def test_ask_is_documented():
    assert Interviewer.ask.__doc__
    assert Interviewer.__doc__
