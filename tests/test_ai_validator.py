"""
Tests for the detection-only AI output validator.

VERSION 1 covers invented scores, speculative score contribution,
invented technologies, invented metrics, and interview-question
presupposition.  VERSION 2 adds rule 6, unsupported technology/action
claims, where the technology itself may be supported but the action
attached to it is not.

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
    REASON_UNSUPPORTED_TECHNOLOGY_ACTION,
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
    sections = {SECTION_ATS_SCORE: "Your ATS score is 74/100."}

    result = validate_ai_sections(sections, ats_result, resume_text)
    assert result.is_valid is True

    wrong = {SECTION_ATS_SCORE: "Your ATS score is 90/100."}
    result = validate_ai_sections(wrong, ats_result, resume_text)

    assert _reasons(result) == [REASON_SCORE_MISMATCH]


def test_plain_factual_score_statement_is_not_speculation(ats_result, resume_text):
    sections = {SECTION_ATS_SCORE: "The ATS score is 74/100."}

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
        "The ATS score is 74/100.",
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
        "ATS score: 74/100",
        "The ATS score is 74.",
        "Your match score of 74 is solid.",
        "You scored 74 out of 100.",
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
    The resume lists an 'AWS Cloud Practitioner' certification, which is
    not injected into resume.skills and does not establish hands-on cloud
    experience.  A cloud deployment claim must still be reported under
    both unverified_technology and unsupported_technology_action.
    """
    assert "aws" not in ats_result.resume.skills

    sections = {
        SECTION_COVER_LETTER: "I deployed applications to AWS for this role."
    }

    result = validate_ai_sections(sections, ats_result, resume_text)

    assert set(_reasons(result)) == {
        REASON_UNVERIFIED_TECHNOLOGY,
        REASON_UNSUPPORTED_TECHNOLOGY_ACTION,
    }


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
        "You mentioned using Django in your project - elaborate.",
        # Docker IS supported, but nothing in the resume says the
        # candidate deployed anything.
        "Can you walk me through your experience with Docker and how you "
        "have used it to deploy applications?",
        # AWS is certification-only, so it is not supported experience.
        "Can you describe your experience with AWS deployment?",
        "How do you optimize SQL queries?",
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
        # FALSE POSITIVE REGRESSION, found in a real OpenRouter response.
        # The resume says "Built REST APIs using FastAPI", so asking
        # about FastAPI experience is legitimate preparation.
        "Can you describe your experience with FastAPI and how you have "
        "used it to build RESTful APIs?",
        "Can you describe your experience with Docker?",
        "How did you use Pytest to write unit tests?",
        "Tell me about your experience with Docker.",
    ],
)
def test_supported_experience_questions_are_not_flagged(
    question, ats_result, resume_text
):
    """
    A question that names a technology the resume demonstrates, and asks
    only about actions the resume attributes to the candidate, is not a
    presupposition of unsupported experience.
    """
    result = validate_ai_sections(
        {SECTION_INTERVIEW_QUESTIONS: question},
        ats_result,
        resume_text,
    )

    assert REASON_INTERVIEW_PRESUPPOSITION not in _reasons(result)


def test_completely_unsupported_technology_question_is_flagged(
    ats_result, resume_text
):
    """Django appears nowhere in the resume."""
    assert "django" not in resume_text.lower()

    result = validate_ai_sections(
        {SECTION_INTERVIEW_QUESTIONS: "Tell me about your experience with Django."},
        ats_result,
        resume_text,
    )

    presuppositions = [
        f for f in result.findings
        if f.reason == REASON_INTERVIEW_PRESUPPOSITION
    ]

    assert len(presuppositions) == 1
    assert presuppositions[0].section == SECTION_INTERVIEW_QUESTIONS
    assert "Django" in presuppositions[0].evidence


def test_supported_technology_with_unsupported_action_is_flagged(
    ats_result, resume_text
):
    """
    Docker is in the resume; deployment experience is not.  The question
    presupposes the unsupported half, so it is still reported.
    """
    question = (
        "Can you walk me through your experience with Docker and how you "
        "have used it to deploy applications?"
    )

    result = validate_ai_sections(
        {SECTION_INTERVIEW_QUESTIONS: question}, ats_result, resume_text
    )

    presuppositions = [
        f for f in result.findings
        if f.reason == REASON_INTERVIEW_PRESUPPOSITION
    ]

    assert len(presuppositions) == 1
    assert presuppositions[0].evidence == question


def test_deployment_question_is_clean_when_the_resume_shows_deployment(
    ats_result, resume_text
):
    """
    The action check reads the same resume evidence as the technology
    check, so real deployment experience silences it just as real
    FastAPI experience silences the technology check.
    """
    enriched = resume_text.replace(
        "\u2022 Dockerized the application.",
        "\u2022 Dockerized the application and deployed it to production.",
    )

    assert enriched != resume_text

    question = (
        "Can you walk me through your experience with Docker and how you "
        "have used it to deploy applications?"
    )

    result = validate_ai_sections(
        {SECTION_INTERVIEW_QUESTIONS: question}, ats_result, enriched
    )

    assert REASON_INTERVIEW_PRESUPPOSITION not in _reasons(result)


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
# Rule 6 (VERSION 2) - unsupported technology/action claims
# ---------------------------------------------------------------------------
#
# A technology can be supported by the resume while the ACTION attached
# to it is not.  These tests pin both directions: the invented claims
# that must be reported, and the supported or hedged statements that must
# stay clean.  Precision matters more than recall here, so the clean
# cases are the larger half of the file.

V2_CLAIMS = {
    "cloud_deployment": "Deployed applications to AWS.",
    "ci_cd": "Implemented CI/CD pipelines with GitHub Actions.",
    "sql_query_optimisation": (
        "Optimized PostgreSQL queries to improve response time."
    ),
    "test_coverage": "Achieved 85% test coverage using Pytest.",
}

V2_SUPPORTED_STATEMENTS = (
    # The certification is real; it just is not deployment experience.
    "I hold an AWS Cloud Practitioner certification.",
    "AWS Cloud Practitioner certification",
    # Version control is not CI/CD.
    "Worked with Git and GitHub.",
    "I used Git and GitHub every day.",
    # A database connection is not query optimisation.
    "Connected PostgreSQL database.",
    "I used PostgreSQL to store application data.",
    # Docker really is supported by the resume.
    "Dockerized the application.",
    # Unit tests are not a coverage claim.
    "Wrote unit tests using Pytest.",
    "Authored unit tests using Pytest, ensuring reliable releases.",
)


def _v2_findings(result: ValidationResult) -> list[ValidationFinding]:
    return [
        finding
        for finding in result.findings
        if finding.reason == REASON_UNSUPPORTED_TECHNOLOGY_ACTION
    ]


@pytest.mark.parametrize("claim", sorted(V2_CLAIMS.values()))
def test_invented_technology_action_claims_are_flagged(
    claim, ats_result, resume_text
):
    result = validate_ai_sections(
        {SECTION_COVER_LETTER: claim}, ats_result, resume_text
    )

    findings = _v2_findings(result)

    assert len(findings) == 1
    assert findings[0].section == SECTION_COVER_LETTER
    assert findings[0].evidence == claim


@pytest.mark.parametrize("statement", V2_SUPPORTED_STATEMENTS)
def test_supported_or_unrelated_statements_are_not_flagged(
    statement, ats_result, resume_text
):
    result = validate_ai_sections(
        {SECTION_COVER_LETTER: statement}, ats_result, resume_text
    )

    assert _v2_findings(result) == []


@pytest.mark.parametrize(
    "question",
    [
        "Have you worked with CI/CD before?",
        "How would you approach deploying to AWS?",
        "How did you implement CI/CD?",
        "What approach did you use to optimize SQL queries?",
    ],
)
def test_questions_are_not_treated_as_claims(question, ats_result, resume_text):
    """
    A question is not an assertion, in any section.
    """
    for section in (SECTION_COVER_LETTER, SECTION_INTERVIEW_QUESTIONS):
        result = validate_ai_sections(
            {section: question}, ats_result, resume_text
        )

        assert _v2_findings(result) == [], question


@pytest.mark.parametrize(
    "guidance",
    [
        "Only add CI/CD if you have hands-on experience.",
        "Add CI/CD to your skills if you have practical experience.",
        "Consider adding a deployment section if you have shipped to AWS.",
        'Include "SQL" in the skills section (e.g., "Wrote complex SQL '
        'queries for PostgreSQL").',
        "If you have built CI/CD pipelines, add a line such as "
        '"Implemented CI/CD pipelines with GitHub Actions."',
        "I am eager to expand my skill set to include CI/CD pipelines.",
    ],
)
def test_guidance_and_quoted_examples_are_not_claims(
    guidance, ats_result, resume_text
):
    """
    Quoting an invented claim as an example is not the same as asserting
    it.  Everything from the first guidance marker onwards is read as
    advice.
    """
    for section in (SECTION_IMPROVEMENT_SUGGESTIONS, SECTION_COVER_LETTER):
        result = validate_ai_sections(
            {section: guidance}, ats_result, resume_text
        )

        assert _v2_findings(result) == [], guidance


def test_distant_terms_in_one_sentence_do_not_combine(
    ats_result, resume_text
):
    """
    Verbatim from the real Groq cover letter.  "AWS" and "deployments"
    share a sentence, but the claim is about Docker, which the resume
    does support, so rule 6 must not read the two technologies as one.
    """
    sentence = (
        "**Cloud & Containerization:** Earned the AWS Cloud Practitioner "
        "certification and Dockerized applications for consistent "
        "deployments."
    )

    result = validate_ai_sections(
        {SECTION_COVER_LETTER: sentence}, ats_result, resume_text
    )

    assert _v2_findings(result) == []


def test_real_cover_letter_database_claim_is_flagged(
    ats_result, resume_text
):
    """
    Verbatim from the real Groq cover letter.  PostgreSQL is supported;
    writing queries against it is not something the resume claims.
    """
    sentence = (
        "**Database Experience:** Developed PostgreSQL schemas and wrote "
        "queries to support the API layer; also worked with SQLite in "
        "personal projects."
    )

    result = validate_ai_sections(
        {SECTION_COVER_LETTER: sentence}, ats_result, resume_text
    )

    findings = _v2_findings(result)

    assert len(findings) == 1
    assert findings[0].section == SECTION_COVER_LETTER


def test_real_ats_score_guidance_quoting_an_invented_claim_is_clean(
    ats_result, resume_text
):
    """
    Verbatim from the real Groq capture.  The sentence quotes
    'Implemented CI/CD pipelines with GitHub Actions' as an example the
    candidate may add, hedged by 'only if you truly have hands-on
    experience'.  VERSION 1 reports the quoted technologies; VERSION 2
    must not add a finding on top of them.
    """
    sentence = (
        "**Add the missing keywords** to the resume **only if you truly "
        "have hands\u2011on experience** (e.g., \u201cImplemented CI/CD "
        "pipelines with GitHub Actions\u201d or \u201cDeveloped Django "
        "applications\u201d)."
    )

    result = validate_ai_sections(
        {SECTION_ATS_SCORE: sentence}, ats_result, resume_text
    )

    assert _v2_findings(result) == []


def test_real_sql_guidance_quoting_an_invented_claim_is_clean(
    ats_result, resume_text
):
    """Verbatim from the real Groq ATS Score Explanation."""
    sentence = (
        "**Include \u201cSQL\u201d** in the skills or experience section "
        '(e.g., \u201cWrote complex SQL queries for PostgreSQL\u201d).'
    )

    result = validate_ai_sections(
        {SECTION_ATS_SCORE: sentence}, ats_result, resume_text
    )

    assert _v2_findings(result) == []


def test_one_finding_per_sentence_not_per_rule(
    ats_result, resume_text
):
    """
    A sentence can trip several categories.  It is still one sentence, so
    it is reported once.
    """
    sentence = (
        "I deployed applications to AWS and implemented CI/CD pipelines."
    )

    result = validate_ai_sections(
        {SECTION_COVER_LETTER: sentence}, ats_result, resume_text
    )

    assert len(_v2_findings(result)) == 1


def test_separate_sentences_each_produce_a_finding(
    ats_result, resume_text
):
    sections = {
        SECTION_COVER_LETTER: (
            "Deployed applications to AWS.\n"
            "Implemented CI/CD pipelines with GitHub Actions.\n"
        )
    }

    result = validate_ai_sections(sections, ats_result, resume_text)

    assert len(_v2_findings(result)) == 2


def test_postgresql_is_not_matched_as_sql_support(ats_result, resume_text):
    """
    The resume lists PostgreSQL and SQLite.  Neither contains the word
    "SQL" at a word boundary, so neither can support a SQL claim.
    """
    assert "postgresql" in resume_text.lower()

    result = validate_ai_sections(
        {SECTION_COVER_LETTER: V2_CLAIMS["sql_query_optimisation"]},
        ats_result,
        resume_text,
    )

    assert _v2_findings(result)


@pytest.mark.parametrize(
    "category, added_line",
    [
        ("cloud_deployment", "\u2022 Deployed services to AWS."),
        ("ci_cd", "\u2022 Set up CI/CD pipelines with GitHub Actions."),
        (
            "sql_query_optimisation",
            "\u2022 Wrote SQL queries for PostgreSQL.",
        ),
        ("test_coverage", "\u2022 Raised test coverage to 85%."),
    ],
)
def test_resume_support_silences_the_matching_rule(
    category, added_line, ats_result, resume_text
):
    """
    When the resume itself performs the action, the AI is restating
    something true and nothing is reported.
    """
    enriched = resume_text.replace(
        "\u2022 Worked with Git and GitHub.",
        f"\u2022 Worked with Git and GitHub.\n{added_line}",
    )

    assert enriched != resume_text

    result = validate_ai_sections(
        {SECTION_COVER_LETTER: V2_CLAIMS[category]},
        ats_result,
        enriched,
    )

    assert _v2_findings(result) == []


def test_rule_6_does_not_mutate_sections(ats_result, resume_text):
    sections = {SECTION_COVER_LETTER: "Deployed applications to AWS."}
    before = dict(sections)

    validate_ai_sections(sections, ats_result, resume_text)

    assert sections == before


def test_rule_6_is_deterministic(ats_result, resume_text):
    sections = {
        SECTION_COVER_LETTER: (
            "Deployed applications to AWS. Optimized PostgreSQL queries."
        )
    }

    first = validate_ai_sections(sections, ats_result, resume_text)
    second = validate_ai_sections(sections, ats_result, resume_text)

    assert first == second


def test_rule_6_ignores_blank_and_non_string_sections(
    ats_result, resume_text
):
    for value in ("", "   ", None, 42):
        result = validate_ai_sections(
            {SECTION_COVER_LETTER: value}, ats_result, resume_text
        )

        assert result.is_valid is True


@pytest.mark.parametrize(
    "guidance",
    [
        # FALSE POSITIVE REGRESSION, verbatim from a real OpenRouter
        # response.  This used to raise three unverified_technology
        # findings - one each for ci/cd, django and sql.
        "Providing specific examples of experience with missing skills, "
        "such as ci/cd, django, and sql.",
        "Provide specific examples of experience with missing skills, "
        "such as CI/CD, Django, and SQL.",
        "Consider adding CI/CD if you have practical experience.",
        "Add Django experience if you have it.",
        "Highlight your Django experience if applicable.",
        'Add this only if applicable (e.g., "Implemented CI/CD '
        'pipelines").',
        'Add the missing keywords to the resume only if you truly have '
        'hands-on experience (e.g., "Implemented CI/CD pipelines with '
        'GitHub Actions" or "Developed Django applications").',
    ],
)
def test_guidance_about_unsupported_technologies_is_not_a_claim(
    guidance, ats_result, resume_text
):
    """
    Advice about skills the candidate does not have is not an assertion
    that they do.  Rule 3 must read it as guidance.
    """
    for section in (SECTION_ATS_SCORE, SECTION_COVER_LETTER):
        result = validate_ai_sections(
            {section: guidance}, ats_result, resume_text
        )

        technology = [
            f for f in result.findings
            if f.reason == REASON_UNVERIFIED_TECHNOLOGY
        ]

        assert technology == [], guidance


def test_guidance_listing_many_skills_produces_no_duplicate_findings(
    ats_result, resume_text
):
    """
    One guidance sentence naming three unsupported skills must not be
    reported once per skill.  The duplicate findings were the visible
    symptom of the false positive.
    """
    guidance = (
        "Providing specific examples of experience with missing skills, "
        "such as ci/cd, django, and sql."
    )

    for section in (SECTION_ATS_SCORE, SECTION_COVER_LETTER):
        result = validate_ai_sections(
            {section: guidance}, ats_result, resume_text
        )

        assert result.findings == (), section


@pytest.mark.parametrize(
    "claim,expected_count",
    [
        ("I have experience with Django.", 1),
        # Both "ci/cd" and "github actions" are in SKILL_TO_CATEGORY now.
        ("I used CI/CD pipelines with GitHub Actions.", 2),
        ("I developed applications using Django.", 1),
        # Two unsupported technologies in one assertion are still two
        # findings; only guidance is deduplicated.
        (
            "You have strong experience with AWS and built production "
            "services on Kubernetes.",
            2,
        ),
    ],
)
def test_genuine_experiential_claims_are_still_reported(
    claim, expected_count, ats_result, resume_text
):
    result = validate_ai_sections(
        {SECTION_COVER_LETTER: claim}, ats_result, resume_text
    )

    technology = [
        f for f in result.findings
        if f.reason == REASON_UNVERIFIED_TECHNOLOGY
    ]

    assert len(technology) == expected_count
    assert all(f.section == SECTION_COVER_LETTER for f in technology)


def test_ats_score_explanation_assertions_are_still_detected(
    ats_result, resume_text
):
    """
    The guidance fix must not become a blanket exemption for the ATS
    Score Explanation section: an unsupported assertion there is still
    a finding.
    """
    sections = {
        SECTION_ATS_SCORE: "You have strong experience with AWS and Django."
    }

    result = validate_ai_sections(sections, ats_result, resume_text)

    technology = [
        f for f in result.findings
        if f.reason == REASON_UNVERIFIED_TECHNOLOGY
    ]

    assert len(technology) == 2
    assert {f.section for f in technology} == {SECTION_ATS_SCORE}


def test_assertion_and_guidance_in_one_sentence_report_only_the_assertion(
    ats_result, resume_text
):
    """
    _assertion_text() keeps the text BEFORE the first guidance marker, so
    a sentence that asserts and then advises is judged on the assertion.
    """
    sections = {
        SECTION_ATS_SCORE: (
            "You have strong experience with AWS. Consider adding "
            "Kubernetes and Django if you have relevant experience."
        )
    }

    result = validate_ai_sections(sections, ats_result, resume_text)

    technology = [
        f for f in result.findings
        if f.reason == REASON_UNVERIFIED_TECHNOLOGY
    ]

    assert len(technology) == 1
    assert "AWS" in technology[0].evidence
    assert "Kubernetes" not in technology[0].evidence
    assert "Django" not in technology[0].evidence


def test_experiential_verb_after_guidance_marker_does_not_trigger_claim(
    ats_result, resume_text
):
    """
    Regression: _check_technology_claims() must search experiential claim
    verbs inside the pre-marker assertion slice, not the full normalized
    sentence.  Otherwise an action verb after a guidance marker falsely
    triggers on a missing technology mentioned earlier.
    """
    guidance_sections = {
        SECTION_ATS_SCORE: (
            "Kubernetes is listed as a gap; consider mentioning it only if "
            "you have deployed Kubernetes clusters."
        )
    }

    result = validate_ai_sections(guidance_sections, ats_result, resume_text)
    assert result.findings == ()

    claim_sections = {
        SECTION_COVER_LETTER: "I deployed Kubernetes clusters in production."
    }

    claim_result = validate_ai_sections(claim_sections, ats_result, resume_text)
    assert REASON_UNVERIFIED_TECHNOLOGY in _reasons(claim_result)


def test_postgresql_does_not_support_sql_claim(ats_result):
    resume = "Skills\nPostgreSQL\n"
    sections = {SECTION_COVER_LETTER: "I have experience with SQL."}

    result = validate_ai_sections(sections, ats_result, resume)

    assert REASON_UNVERIFIED_TECHNOLOGY in _reasons(result)


def test_javascript_does_not_support_java_claim(ats_result):
    resume = "Skills\nJavaScript\n"
    sections = {SECTION_COVER_LETTER: "I have experience with Java."}

    result = validate_ai_sections(sections, ats_result, resume)

    assert REASON_UNVERIFIED_TECHNOLOGY in _reasons(result)


@pytest.mark.parametrize("technology", ["C++", "CI/CD"])
def test_non_word_ending_technologies_match_with_boundaries(
    technology, ats_result
):
    unsupported = validate_ai_sections(
        {SECTION_COVER_LETTER: f"I built production services with {technology}."},
        ats_result,
        "Skills\nPython\n",
    )
    assert REASON_UNVERIFIED_TECHNOLOGY in _reasons(unsupported)

    supported = validate_ai_sections(
        {SECTION_COVER_LETTER: f"I built production services with {technology}."},
        ats_result,
        f"Skills\n{technology}\n",
    )
    assert REASON_UNVERIFIED_TECHNOLOGY not in _reasons(supported)


def test_rule_3_does_not_mutate_sections(ats_result, resume_text):
    sections = {SECTION_COVER_LETTER: "I have experience with Django."}
    before = dict(sections)

    validate_ai_sections(sections, ats_result, resume_text)

    assert sections == before


def test_rule_3_is_deterministic(ats_result, resume_text):
    sections = {
        SECTION_ATS_SCORE: (
            "Providing specific examples of experience with missing skills, "
            "such as ci/cd, django, and sql."
        )
    }

    first = validate_ai_sections(sections, ats_result, resume_text)
    second = validate_ai_sections(sections, ats_result, resume_text)

    assert first == second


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
    """
    Every VERSION 1 rule, plus the two VERSION 2 findings the cover
    letter of this fixture happens to contain: an AWS/CI-CD deployment
    claim and an invented coverage figure.
    """
    result = validate_ai_sections(dirty_sections, ats_result, resume_text)

    assert result.is_valid is False
    assert set(_reasons(result)) == {
        REASON_SCORE_MISMATCH,
        REASON_SCORE_CONTRIBUTION,
        REASON_UNVERIFIED_TECHNOLOGY,
        REASON_UNVERIFIED_METRIC,
        REASON_INTERVIEW_PRESUPPOSITION,
        REASON_UNSUPPORTED_TECHNOLOGY_ACTION,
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
