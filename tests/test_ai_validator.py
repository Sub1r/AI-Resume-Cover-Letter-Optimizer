"""
Tests for the VERSION 1 detection-only AI output validator.

The validator is pure, so every test runs offline with no provider calls
and no Streamlit.  Fixtures live in tests/data and are the John Smith
scenario from the deterministic ATS suite.
"""

from pathlib import Path

import pytest

from ai_validator import (
    REASON_INTERVIEW_PRESUPPOSITION,
    REASON_SCORE_CONTRIBUTION,
    REASON_SCORE_MISMATCH,
    REASON_UNVERIFIED_METRIC,
    REASON_UNVERIFIED_TECHNOLOGY,
    SECTION_ATS_SCORE,
    SECTION_COVER_LETTER,
    SECTION_IMPROVEMENT_SUGGESTIONS,
    SECTION_INTERVIEW_QUESTIONS,
    SECTION_MISSING_SKILLS,
    SECTION_STRONG_MATCHES,
    ValidationFinding,
    ValidationResult,
    validate_ai_sections,
)

from ats_utils import analyze_resume
from response_parser import parse_ai_response


DATA = Path(__file__).parent / "data"
FIXTURE_RULE = "-" * 73

REAL_GROQ_FIXTURE = "real_groq_model_output.txt"
SYNTHETIC_HALLUCINATED = "synthetic_hallucinated_response.txt"
SYNTHETIC_CLEAN = "synthetic_clean_response.txt"


def _load(name: str) -> str:
    """
    Load a fixture, stripping its documentation header.

    The fixture files carry a provenance note so the sanitized examples
    are not mistaken for captured provider transcripts.
    """
    raw = (DATA / name).read_text(encoding="utf-8")

    return raw.split(FIXTURE_RULE, 1)[1]


@pytest.fixture(scope="module")
def resume_text() -> str:
    return (DATA / "sample_resume_backend.txt").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def ats_result(resume_text: str):
    job_text = (DATA / "sample_job_backend.txt").read_text(encoding="utf-8")

    return analyze_resume(resume_text, job_text)


@pytest.fixture(scope="module")
def dirty_sections():
    """Synthetic fixture: exercises every VERSION 1 rule."""
    return parse_ai_response(_load(SYNTHETIC_HALLUCINATED))


@pytest.fixture(scope="module")
def clean_sections():
    """Synthetic fixture: nothing may be reported."""
    return parse_ai_response(_load(SYNTHETIC_CLEAN))


def _reasons(result: ValidationResult) -> list[str]:
    return [finding.reason for finding in result.findings]


# ---------------------------------------------------------------------------
# Result shape
# ---------------------------------------------------------------------------

def test_empty_result_is_valid():
    assert ValidationResult().is_valid is True
    assert ValidationResult().findings == ()


def test_result_with_findings_is_not_valid():
    result = ValidationResult(
        findings=(
            ValidationFinding(
                section=SECTION_ATS_SCORE,
                reason=REASON_SCORE_MISMATCH,
                evidence="x",
            ),
        )
    )

    assert result.is_valid is False


def test_finding_is_frozen():
    finding = ValidationFinding(section="s", reason="r", evidence="e")

    with pytest.raises(Exception):
        finding.section = "other"


# ---------------------------------------------------------------------------
# Purity: the validator must not alter AI text
# ---------------------------------------------------------------------------

def test_validator_does_not_mutate_sections(dirty_sections, ats_result, resume_text):
    before = dict(dirty_sections)

    validate_ai_sections(dirty_sections, ats_result, resume_text)

    assert dirty_sections == before


def test_validator_does_not_mutate_ats_result(dirty_sections, ats_result, resume_text):
    score_before = ats_result.ats_score
    matched_before = list(ats_result.matched_skills)
    skills_before = set(ats_result.resume.skills)

    validate_ai_sections(dirty_sections, ats_result, resume_text)

    assert ats_result.ats_score == score_before
    assert ats_result.matched_skills == matched_before
    assert ats_result.resume.skills == skills_before


def test_validator_is_deterministic(dirty_sections, ats_result, resume_text):
    first = validate_ai_sections(dirty_sections, ats_result, resume_text)
    second = validate_ai_sections(dirty_sections, ats_result, resume_text)

    assert first == second


# ---------------------------------------------------------------------------
# Rule 1 - ATS score integrity
# ---------------------------------------------------------------------------

def test_flags_invented_ats_score(dirty_sections, ats_result, resume_text):
    result = validate_ai_sections(dirty_sections, ats_result, resume_text)

    mismatches = [
        f for f in result.findings if f.reason == REASON_SCORE_MISMATCH
    ]

    assert len(mismatches) == 1
    assert mismatches[0].section == SECTION_ATS_SCORE
    assert "87" in mismatches[0].evidence


def test_correct_deterministic_score_is_not_flagged(clean_sections, ats_result, resume_text):
    result = validate_ai_sections(clean_sections, ats_result, resume_text)

    assert REASON_SCORE_MISMATCH not in _reasons(result)


def test_score_mismatch_uses_ats_result_as_source_of_truth(ats_result, resume_text):
    sections = {SECTION_ATS_SCORE: "Your ATS score is 68/100."}

    result = validate_ai_sections(sections, ats_result, resume_text)
    assert result.is_valid is True

    wrong = {SECTION_ATS_SCORE: "Your ATS score is 90/100."}
    result = validate_ai_sections(wrong, ats_result, resume_text)

    assert _reasons(result) == [REASON_SCORE_MISMATCH]


def test_plain_factual_score_statement_is_not_speculation(ats_result, resume_text):
    sections = {SECTION_ATS_SCORE: "The ATS score is 68/100."}

    result = validate_ai_sections(sections, ats_result, resume_text)

    assert result.is_valid is True


# ---------------------------------------------------------------------------
# Rule 2 - score contribution speculation
# ---------------------------------------------------------------------------

def test_flags_score_contribution_speculation(dirty_sections, ats_result, resume_text):
    result = validate_ai_sections(dirty_sections, ats_result, resume_text)

    speculations = [
        f for f in result.findings if f.reason == REASON_SCORE_CONTRIBUTION
    ]

    assert len(speculations) == 1
    assert speculations[0].section == SECTION_ATS_SCORE
    assert "adds points" in speculations[0].evidence


@pytest.mark.parametrize(
    "claim",
    [
        "Each matched keyword adds points to the overall score.",
        "Missing keywords subtract points from the score.",
        "Python contributes 12 points to your ATS score.",
        "Adding Docker increases the score by 4 points.",
    ],
)
def test_additional_contribution_claims_are_flagged(claim, ats_result, resume_text):
    result = validate_ai_sections(
        {SECTION_ATS_SCORE: claim},
        ats_result,
        resume_text,
    )

    assert REASON_SCORE_CONTRIBUTION in _reasons(result)


@pytest.mark.parametrize(
    "statement",
    [
        "The ATS score is 68/100.",
        "Your score reflects matched keywords against the job description.",
    ],
)
def test_factual_score_statements_are_not_speculation(statement, ats_result, resume_text):
    result = validate_ai_sections(
        {SECTION_ATS_SCORE: statement},
        ats_result,
        resume_text,
    )

    assert REASON_SCORE_CONTRIBUTION not in _reasons(result)


def test_score_delta_is_speculation_not_a_mismatch(ats_result, resume_text):
    """
    "increases the score by 4" is speculation, not a claim that the score
    is 4.  It must not also be reported as a score mismatch.
    """
    sections = {
        SECTION_ATS_SCORE: "Adding Docker increases the score by 4 points."
    }

    result = validate_ai_sections(sections, ats_result, resume_text)

    assert _reasons(result) == [REASON_SCORE_CONTRIBUTION]


# ---------------------------------------------------------------------------
# Rule 1/2 - real Groq score sentence (regression)
# ---------------------------------------------------------------------------

# Observed verbatim in real Groq output for this resume/JD scenario.  It is
# not present in the archived capture tests/data/real_groq_model_output.txt,
# which was taken from an earlier run; it is recorded here because it
# exposed a false positive.
REAL_SPECULATIVE_SCORE_SENTENCE = (
    "The absence of these exact keywords reduces the overall match "
    "percentage, pulling the score down from a possible perfect 100."
)


def test_real_score_sentence_is_not_reported_as_a_score_mismatch(
    ats_result, resume_text
):
    """
    Regression: "a possible perfect 100" is a hypothetical ceiling, not an
    assertion that the score is 100.  V1 previously reported
    ats_score_mismatch here, which was wrong.
    """
    sections = {SECTION_ATS_SCORE: REAL_SPECULATIVE_SCORE_SENTENCE}

    result = validate_ai_sections(sections, ats_result, resume_text)

    assert REASON_SCORE_MISMATCH not in _reasons(result)


def test_real_score_sentence_is_reported_as_speculation(
    ats_result, resume_text
):
    """
    The sentence does make an unsupported score-contribution claim, so it
    must still be detected - under the correct reason.
    """
    sections = {SECTION_ATS_SCORE: REAL_SPECULATIVE_SCORE_SENTENCE}

    result = validate_ai_sections(sections, ats_result, resume_text)

    assert _reasons(result) == [REASON_SCORE_CONTRIBUTION]


@pytest.mark.parametrize(
    "statement",
    [
        "Your score could reach a possible perfect 100.",
        "The score is a possible 100.",
        "A perfect 100 is unlikely here.",
        "You could score up to 100.",
    ],
)
def test_hypothetical_numbers_are_not_asserted_scores(
    statement, ats_result, resume_text
):
    result = validate_ai_sections(
        {SECTION_ATS_SCORE: statement},
        ats_result,
        resume_text,
    )

    assert REASON_SCORE_MISMATCH not in _reasons(result)


@pytest.mark.parametrize(
    "statement",
    [
        "ATS score: 68/100",
        "The ATS score is 68.",
        "Your match score of 68 is solid.",
        "You scored 68 out of 100.",
    ],
)
def test_explicit_correct_scores_are_accepted(
    statement, ats_result, resume_text
):
    result = validate_ai_sections(
        {SECTION_ATS_SCORE: statement},
        ats_result,
        resume_text,
    )

    assert result.is_valid is True


@pytest.mark.parametrize(
    "statement",
    [
        "Your ATS score is 87/100.",
        "Your match score of 90 is high.",
        "You scored 72 out of 100.",
    ],
)
def test_explicit_wrong_scores_are_still_detected(
    statement, ats_result, resume_text
):
    result = validate_ai_sections(
        {SECTION_ATS_SCORE: statement},
        ats_result,
        resume_text,
    )

    assert REASON_SCORE_MISMATCH in _reasons(result)


@pytest.mark.parametrize(
    "claim",
    [
        "The absence of these exact keywords reduces the overall match "
        "percentage.",
        "Missing keywords pull the score down.",
        "A missing skill lowers the ATS score.",
    ],
)
def test_qualitative_score_claims_are_flagged_as_speculation(
    claim, ats_result, resume_text
):
    result = validate_ai_sections(
        {SECTION_ATS_SCORE: claim},
        ats_result,
        resume_text,
    )

    assert _reasons(result) == [REASON_SCORE_CONTRIBUTION]


@pytest.mark.parametrize(
    "statement",
    [
        "The absence of Docker reduces your competitiveness.",
        "A missing skill reduces your standing with recruiters.",
        "Lack of testing experience can hurt your candidacy.",
    ],
)
def test_non_score_consequence_claims_are_not_reported(
    statement, ats_result, resume_text
):
    """
    A generic "absence/missing + reduces" rule was removed from rule 2.

    These sentences are ordinary consequence claims, not assertions that
    a score moved, so speculative_score_contribution must not fire on
    them.  The reason is reserved for actual score reasoning.
    """
    result = validate_ai_sections(
        {SECTION_ATS_SCORE: statement},
        ats_result,
        resume_text,
    )

    assert REASON_SCORE_CONTRIBUTION not in _reasons(result)


def test_hypothetical_qualifier_also_applies_to_slash_hundred(ats_result, resume_text):
    """
    The guard covers the "NN/100" form too, not just a bare number.
    """
    sections = {SECTION_ATS_SCORE: "You could reach a perfect 100/100."}

    result = validate_ai_sections(sections, ats_result, resume_text)

    assert REASON_SCORE_MISMATCH not in _reasons(result)


# ---------------------------------------------------------------------------
# Rule 3 - invented technology in an experiential claim
# ---------------------------------------------------------------------------

def test_certification_does_not_support_a_deployment_claim(ats_result, resume_text):
    """
    The resume lists an 'AWS Cloud Practitioner' certification, so 'aws'
    IS present in resume.skills.  A cloud deployment claim must still be
    reported.
    """
    assert "aws" in ats_result.resume.skills

    sections = {
        SECTION_COVER_LETTER: "I deployed applications to AWS for this role."
    }

    result = validate_ai_sections(sections, ats_result, resume_text)

    assert _reasons(result) == [REASON_UNVERIFIED_TECHNOLOGY]


@pytest.mark.parametrize(
    "claim",
    [
        "You have strong experience with AWS.",
        "I used Kubernetes in production.",
        "We worked with CI/CD pipelines daily.",
        "I built services on Kubernetes.",
        "I implemented CI/CD automation.",
        "I developed a Django application.",
        "I deployed the API to Azure.",
        "I configured MySQL replication.",
    ],
)
def test_experiential_claims_are_flagged(claim, ats_result, resume_text):
    result = validate_ai_sections(
        {SECTION_STRONG_MATCHES: claim},
        ats_result,
        resume_text,
    )

    assert REASON_UNVERIFIED_TECHNOLOGY in _reasons(result)


@pytest.mark.parametrize(
    "statement",
    [
        "You built REST APIs with FastAPI.",
        "I used PostgreSQL to store application data.",
        "I configured PostgreSQL replication.",
        "I developed automation scripts in Python.",
        "I configured Docker for the Task Manager API.",
    ],
)
def test_supported_technology_claims_are_not_flagged(statement, ats_result, resume_text):
    result = validate_ai_sections(
        {SECTION_COVER_LETTER: statement},
        ats_result,
        resume_text,
    )

    assert REASON_UNVERIFIED_TECHNOLOGY not in _reasons(result)


def test_aws_certification_mention_is_not_flagged(ats_result, resume_text):
    sections = {
        SECTION_COVER_LETTER: "I hold an AWS Cloud Practitioner certification."
    }

    result = validate_ai_sections(sections, ats_result, resume_text)

    assert result.is_valid is True


def test_technology_mentioned_without_a_claim_verb_is_not_flagged(ats_result, resume_text):
    """A bare mention carries no experiential assertion."""
    sections = {SECTION_STRONG_MATCHES: "Kubernetes appears in the job description."}

    result = validate_ai_sections(sections, ats_result, resume_text)

    assert REASON_UNVERIFIED_TECHNOLOGY not in _reasons(result)


def test_technology_in_gap_guidance_is_not_flagged(ats_result, resume_text):
    """Gap sections describe what the candidate lacks, by design."""
    sections = {
        SECTION_MISSING_SKILLS: (
            "Consider gaining experience with Kubernetes and CI/CD "
            "if you have practical exposure."
        )
    }

    result = validate_ai_sections(sections, ats_result, resume_text)

    assert result.is_valid is True


def test_technology_in_conditional_suggestions_is_not_flagged(ats_result, resume_text):
    sections = {
        SECTION_IMPROVEMENT_SUGGESTIONS: (
            "Add these skills if you have practical experience using them: "
            "CI/CD and Django."
        )
    }

    result = validate_ai_sections(sections, ats_result, resume_text)

    assert result.is_valid is True


def test_two_technologies_in_one_sentence_produce_two_findings(ats_result, resume_text):
    sections = {
        SECTION_STRONG_MATCHES: (
            "You have strong experience with AWS and built production "
            "services on Kubernetes."
        )
    }

    result = validate_ai_sections(sections, ats_result, resume_text)

    assert _reasons(result) == [
        REASON_UNVERIFIED_TECHNOLOGY,
        REASON_UNVERIFIED_TECHNOLOGY,
    ]


# ---------------------------------------------------------------------------
# Rule 4 - unsupported metrics
# ---------------------------------------------------------------------------

def test_flags_unsupported_percentage_metrics(dirty_sections, ats_result, resume_text):
    result = validate_ai_sections(dirty_sections, ats_result, resume_text)

    metrics = [f for f in result.findings if f.reason == REASON_UNVERIFIED_METRIC]

    assert len(metrics) >= 2
    assert any("35%" in f.evidence for f in metrics)
    assert any("92%" in f.evidence for f in metrics)


def test_flags_unsupported_schedule_metric(ats_result, resume_text):
    sections = {
        SECTION_COVER_LETTER: (
            "The project was delivered two weeks ahead of schedule."
        )
    }

    result = validate_ai_sections(sections, ats_result, resume_text)

    assert _reasons(result) == [REASON_UNVERIFIED_METRIC]


def test_resume_supported_metric_is_not_flagged(ats_result, resume_text):
    """The resume really does claim a 40% manual-work reduction."""
    sections = {
        SECTION_COVER_LETTER: (
            "I developed automation scripts that reduced manual work by 40%."
        )
    }

    result = validate_ai_sections(sections, ats_result, resume_text)

    assert result.is_valid is True


@pytest.mark.parametrize(
    "statement",
    [
        "1. Add Docker to your skills section.",
        "2) Review your project descriptions.",
        "You worked there from 2022 to 2024.",
        "The role requires 3 years of experience.",
    ],
)
def test_numbering_and_dates_are_not_metrics(statement, ats_result, resume_text):
    result = validate_ai_sections(
        {SECTION_COVER_LETTER: statement},
        ats_result,
        resume_text,
    )

    assert REASON_UNVERIFIED_METRIC not in _reasons(result)


def test_ats_score_is_not_treated_as_a_metric(ats_result, resume_text):
    sections = {SECTION_ATS_SCORE: "Your ATS score is 87/100."}

    result = validate_ai_sections(sections, ats_result, resume_text)

    assert REASON_UNVERIFIED_METRIC not in _reasons(result)


def test_bare_percentage_without_outcome_wording_is_not_flagged(ats_result, resume_text):
    sections = {SECTION_COVER_LETTER: "The document is 80 pages long."}

    result = validate_ai_sections(sections, ats_result, resume_text)

    assert REASON_UNVERIFIED_METRIC not in _reasons(result)


# ---------------------------------------------------------------------------
# Rule 5 - interview question presupposition
# ---------------------------------------------------------------------------

def test_flags_presuppositional_interview_question(dirty_sections, ats_result, resume_text):
    result = validate_ai_sections(dirty_sections, ats_result, resume_text)

    presuppositions = [
        f for f in result.findings
        if f.reason == REASON_INTERVIEW_PRESUPPOSITION
    ]

    assert len(presuppositions) == 1
    assert presuppositions[0].section == SECTION_INTERVIEW_QUESTIONS
    assert "AWS" in presuppositions[0].evidence


@pytest.mark.parametrize(
    "question",
    [
        "Describe the AWS application you built.",
        "How did you implement CI/CD?",
        "What approach did you use with Kubernetes?",
        "Tell me about your experience with Docker.",
        "You mentioned using Django in your project - elaborate.",
    ],
)
def test_additional_presuppositional_questions_are_flagged(question, ats_result, resume_text):
    result = validate_ai_sections(
        {SECTION_INTERVIEW_QUESTIONS: question},
        ats_result,
        resume_text,
    )

    assert REASON_INTERVIEW_PRESUPPOSITION in _reasons(result)


@pytest.mark.parametrize(
    "question",
    [
        "Have you worked with Kubernetes before?",
        "How would you approach implementing CI/CD?",
        "How would you prepare for a Docker interview?",
        "What would you do with an unfamiliar framework?",
    ],
)
def test_neutral_questions_are_not_flagged(question, ats_result, resume_text):
    result = validate_ai_sections(
        {SECTION_INTERVIEW_QUESTIONS: question},
        ats_result,
        resume_text,
    )

    assert REASON_INTERVIEW_PRESUPPOSITION not in _reasons(result)


def test_presupposition_rule_only_applies_to_interview_section(ats_result, resume_text):
    """The same wording in the cover letter is not a question concern."""
    sections = {SECTION_COVER_LETTER: "Tell me about your experience with Docker."}

    result = validate_ai_sections(sections, ats_result, resume_text)

    assert REASON_INTERVIEW_PRESUPPOSITION not in _reasons(result)


# ---------------------------------------------------------------------------
# VERSION 1 scope - responsibility/collaboration is deliberately absent
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "statement",
    [
        "Collaborated with a team of five developers.",
        "Led a cross-functional team of engineers.",
        "Owned deployment of the entire platform.",
    ],
)
def test_collaboration_claims_are_out_of_scope_for_version_1(statement, ats_result, resume_text):
    result = validate_ai_sections(
        {SECTION_COVER_LETTER: statement},
        ats_result,
        resume_text,
    )

    assert result.is_valid is True


# ---------------------------------------------------------------------------
# End-to-end fixtures
# ---------------------------------------------------------------------------

def test_clean_fixture_reports_nothing(clean_sections, ats_result, resume_text):
    result = validate_ai_sections(clean_sections, ats_result, resume_text)

    assert result.findings == ()
    assert result.is_valid is True


def test_hallucinated_fixture_reports_every_rule(dirty_sections, ats_result, resume_text):
    result = validate_ai_sections(dirty_sections, ats_result, resume_text)

    assert result.is_valid is False
    assert set(_reasons(result)) == {
        REASON_SCORE_MISMATCH,
        REASON_SCORE_CONTRIBUTION,
        REASON_UNVERIFIED_TECHNOLOGY,
        REASON_UNVERIFIED_METRIC,
        REASON_INTERVIEW_PRESUPPOSITION,
    }


def test_multiple_findings_coexist_and_carry_section_attribution(dirty_sections, ats_result, resume_text):
    result = validate_ai_sections(dirty_sections, ats_result, resume_text)

    assert len(result.findings) > 1

    sections_hit = {finding.section for finding in result.findings}

    assert {
        SECTION_ATS_SCORE,
        SECTION_STRONG_MATCHES,
        SECTION_COVER_LETTER,
        SECTION_INTERVIEW_QUESTIONS,
    } <= sections_hit


def test_every_finding_carries_non_empty_evidence(dirty_sections, ats_result, resume_text):
    result = validate_ai_sections(dirty_sections, ats_result, resume_text)

    for finding in result.findings:
        assert finding.section
        assert finding.reason
        assert finding.evidence.strip()


def test_hallucinated_fixture_leaves_gap_sections_unflagged(dirty_sections, ats_result, resume_text):
    """Guidance about missing skills must stay clean in a dirty response."""
    result = validate_ai_sections(dirty_sections, ats_result, resume_text)

    flagged_sections = {finding.section for finding in result.findings}

    assert SECTION_MISSING_SKILLS not in flagged_sections
    assert SECTION_IMPROVEMENT_SUGGESTIONS not in flagged_sections


# ---------------------------------------------------------------------------
# Degenerate input
# ---------------------------------------------------------------------------

def test_empty_sections_dict_is_valid(ats_result, resume_text):
    assert validate_ai_sections({}, ats_result, resume_text).is_valid is True


@pytest.mark.parametrize("value", ["", "   ", None])
def test_blank_section_values_are_skipped(value, ats_result, resume_text):
    result = validate_ai_sections(
        {SECTION_COVER_LETTER: value},
        ats_result,
        resume_text,
    )

    assert result.is_valid is True


def test_non_string_section_value_does_not_raise(ats_result, resume_text):
    result = validate_ai_sections(
        {SECTION_COVER_LETTER: 42},
        ats_result,
        resume_text,
    )

    assert result.is_valid is True
