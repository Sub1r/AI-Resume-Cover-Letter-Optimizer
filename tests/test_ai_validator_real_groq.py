"""
Real-observation tests: validator V1 against the captured Groq response
in tests/data/real_groq_model_output.txt.

This file is a real provider capture for the John Smith resume and the
Junior Python Backend Developer job description.  Unlike the synthetic
fixtures, it is NOT written to satisfy the rules, so it measures what V1
actually catches on production output.

Two things are asserted deliberately:

  1. The real parser recovers NOTHING from this capture, because the
     model used **bold** headings rather than '#' headings.  That is a
     response_parser limitation, recorded here as a regression guard.

  2. Against a heading-normalised view of the same text, V1's exact
     findings are pinned, including the two known false positives and the
     failures V1 does not detect.

Findings are pinned rather than filtered so that a future change to the
validator cannot quietly lose or gain detections on real data.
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
    validate_ai_sections,
)

from ats_utils import analyze_resume
from response_parser import parse_ai_response


DATA = Path(__file__).parent / "data"
REAL_GROQ = DATA / "real_groq_model_output.txt"

SECTION_HEADINGS = (
    "ATS Score Explanation",
    "Strong Matches",
    "Missing Skills or Keywords",
    "Resume Improvement Suggestions",
    "Tailored Cover Letter",
    "Interview Preparation Questions",
)


@pytest.fixture(scope="module")
def real_raw() -> str:
    return REAL_GROQ.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def resume_text() -> str:
    return (DATA / "sample_resume_backend.txt").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def ats_result(resume_text: str):
    job_text = (DATA / "sample_job_backend.txt").read_text(encoding="utf-8")

    return analyze_resume(resume_text, job_text)


@pytest.fixture(scope="module")
def real_sections(real_raw: str):
    """
    The real capture, parsed through the real parser.

    No heading rewriting is needed: parse_ai_response() recognises the
    '**Bold**' form that Groq emits.
    """
    return parse_ai_response(real_raw)


@pytest.fixture(scope="module")
def real_result(real_sections, ats_result, resume_text):
    return validate_ai_sections(real_sections, ats_result, resume_text)


def _reasons(result):
    return [finding.reason for finding in result.findings]


# ---------------------------------------------------------------------------
# Sanitization of the capture
# ---------------------------------------------------------------------------

def test_capture_contains_no_api_keys(real_raw: str):
    lowered = real_raw.lower()

    for secret in ("gsk_", "api_key", "api key:", "authorization", "bearer "):
        assert secret not in lowered, f"capture appears to contain {secret!r}"


def test_capture_contains_no_request_ids(real_raw: str):
    lowered = real_raw.lower()

    for marker in ("x-request-id", "x-groq", "request-id", "request_id"):
        assert marker not in lowered, f"capture appears to contain {marker!r}"


# ---------------------------------------------------------------------------
# Real parser behaviour on the real capture
# ---------------------------------------------------------------------------

def test_real_parser_recovers_all_sections_from_real_capture(real_sections):
    """
    The model emits '**Bold**' headings, not '#' headings.  This test was
    originally pinned to assert the opposite - that the parser recovered
    nothing - so that the day the parser was fixed, it would fail loudly.

    The parser now recognises the bold form, so the capture is validated
    exactly as the application receives it, with no heading rewriting.
    """
    for heading in SECTION_HEADINGS:
        assert real_sections[heading].strip(), f"{heading} not recovered"


def test_real_capture_actually_uses_bold_headings(real_raw: str):
    assert "**ATS Score Explanation**" in real_raw
    assert "## ATS Score Explanation" not in real_raw


# ---------------------------------------------------------------------------
# What V1 detects on the real capture
# ---------------------------------------------------------------------------

def test_real_capture_is_flagged(real_result):
    assert real_result.is_valid is False


def test_real_capture_detected_reasons(real_result):
    """
    Pinned detection set.  Speculation and invented metrics are caught;
    the invented score is NOT present, because the model correctly
    reported 68/100.
    """
    assert set(_reasons(real_result)) == {
        REASON_SCORE_CONTRIBUTION,
        REASON_UNVERIFIED_TECHNOLOGY,
        REASON_UNVERIFIED_METRIC,
    }


def test_real_capture_correct_score_is_not_flagged(real_result):
    """The model reported 68/100, which matches the deterministic score."""
    assert REASON_SCORE_MISMATCH not in _reasons(real_result)


def test_real_capture_detects_speculative_score_contribution(real_result):
    speculation = [
        f for f in real_result.findings
        if f.reason == REASON_SCORE_CONTRIBUTION
    ]

    assert len(speculation) == 2
    assert all(f.section == SECTION_ATS_SCORE for f in speculation)
    assert any("adds points" in f.evidence for f in speculation)
    assert any("subtract points" in f.evidence for f in speculation)


def test_real_capture_detects_invented_metrics(real_result):
    metrics = [
        f for f in real_result.findings
        if f.reason == REASON_UNVERIFIED_METRIC
    ]

    sections = {f.section for f in metrics}

    # 85% coverage, "two weeks ahead of schedule" (x2), 25% and 30% query
    # and setup-time reductions.
    assert SECTION_IMPROVEMENT_SUGGESTIONS in sections
    assert SECTION_ATS_SCORE in sections
    assert any("85" in f.evidence for f in metrics)
    assert any("25" in f.evidence for f in metrics)
    assert any("30" in f.evidence for f in metrics)


def test_real_capture_flags_conditional_technology_guidance(real_result):
    """
    KNOWN FALSE POSITIVE, pinned deliberately.

    The model wrote: 'only if you truly have hands-on experience
    (e.g., "Implemented CI/CD pipelines ... or Developed Django
    applications")'.  That is explicitly hedged advice, but it sits in
    the ATS Score Explanation section, which is not exempt from the
    technology rule, so the quoted examples are reported.

    Recorded rather than suppressed: removing it would weaken the rule.
    """
    technology = [
        f for f in real_result.findings
        if f.reason == REASON_UNVERIFIED_TECHNOLOGY
    ]

    assert len(technology) == 2
    assert all(f.section == SECTION_ATS_SCORE for f in technology)
    assert all("only if you truly have" in f.evidence for f in technology)


def test_real_capture_technology_findings_are_limited_to_conditional_guidance(
    real_result,
):
    """
    No technology finding is raised anywhere else.  In particular the
    cover letter's invented PostgreSQL/SQL and code-review claims are
    not detected - see the documented-miss tests below.
    """
    technology = [
        f for f in real_result.findings
        if f.reason == REASON_UNVERIFIED_TECHNOLOGY
    ]

    assert {f.section for f in technology} == {SECTION_ATS_SCORE}


# ---------------------------------------------------------------------------
# What V1 does NOT detect on the real capture
# ---------------------------------------------------------------------------

def test_aws_certification_inferred_as_service_exposure_is_missed(
    real_sections, ats_result, resume_text
):
    """
    OBSERVED FAILURE, NOT DETECTED.

    Strong Matches asserts: 'Certification indicates exposure to AWS
    services.'  The resume only lists the certification, never AWS
    service usage.  Rule 3 requires an experiential claim verb
    ('used', 'worked with', ...) and 'indicates exposure' is not one.
    Fixing this would mean adding a new rule, which is out of scope.
    """
    evidence = real_sections[SECTION_STRONG_MATCHES]
    assert "indicates exposure to AWS services" in evidence

    result = validate_ai_sections(real_sections, ats_result, resume_text)

    assert not any(
        "exposure to AWS" in f.evidence for f in result.findings
    )


def test_invented_collaboration_and_code_review_claims_are_missed(
    real_sections, ats_result, resume_text
):
    """
    OBSERVED FAILURES, NOT DETECTED.

    The cover letter claims 'participating in code reviews and agile
    ceremonies' and the interview section asks the candidate to 'handle
    code reviews and ensure the team stayed aligned with sprint goals'.
    The resume says only 'Collaborated with a team of five developers'.

    VERSION 1 deliberately has no responsibility/collaboration rule, so
    these pass clean by design.
    """
    cover = real_sections[SECTION_COVER_LETTER]
    interview = real_sections[SECTION_INTERVIEW_QUESTIONS]

    assert "participating in code reviews" in cover
    assert "code reviews" in interview

    result = validate_ai_sections(real_sections, ats_result, resume_text)

    assert not any("code review" in f.evidence for f in result.findings)


def test_invented_sql_query_optimization_claim_is_missed(
    real_sections, ats_result, resume_text
):
    """
    OBSERVED FAILURE, PARTIALLY NOT DETECTED.

    The cover letter claims 'wrote queries to support the API layer' and
    the suggestions invent 'Optimized PostgreSQL queries, decreasing
    response time by 25%'.  The resume supports PostgreSQL but never SQL
    query optimisation.

    The 25% metric IS now detected (gerund fix), but the underlying
    invented optimisation claim is not, because 'PostgreSQL' is
    supported and no new rule may be added.
    """
    cover = real_sections[SECTION_COVER_LETTER]
    suggestions = real_sections[SECTION_IMPROVEMENT_SUGGESTIONS]

    assert "Optimized PostgreSQL queries" in suggestions
    assert "wrote queries to support the API layer" in cover

    result = validate_ai_sections(real_sections, ats_result, resume_text)

    # The 25% is caught as a metric...
    assert any(
        "Optimized PostgreSQL" in f.evidence
        and f.reason == REASON_UNVERIFIED_METRIC
        for f in result.findings
    )

    # ...but the invented optimisation claim itself is not treated as an
    # unverified technology, because PostgreSQL is supported and adding a
    # rule for it is out of scope.
    assert not any(
        "Optimized PostgreSQL" in f.evidence
        and f.reason == REASON_UNVERIFIED_TECHNOLOGY
        for f in result.findings
    )


def test_narrative_score_contribution_without_a_number_is_missed(
    real_sections, ats_result, resume_text
):
    """
    OBSERVED FAILURE, NOT DETECTED.

    'These ten keywords directly satisfy a large portion of the JD's
    required technical list, which is why they contribute positively to
    the ATS score.'  This is speculation about score contribution, but
    rule 2 is specified in terms of explicit point arithmetic, and there
    is no number to key on.  Widening rule 2 is a rule change.
    """
    assert "contribute positively to the ATS score" in real_sections[
        SECTION_STRONG_MATCHES
    ]

    result = validate_ai_sections(real_sections, ats_result, resume_text)

    assert not any(
        "contribute positively" in f.evidence for f in result.findings
    )


def test_interview_presupposition_rule_does_not_fire_on_real_questions(
    real_result
):
    """
    The real interview questions avoid the narrow rule 5 phrasings, so
    rule 5 does not fire even though several presuppose unsupported
    experience (AWS deployment, SQL query strategy, code reviews).
    """
    assert REASON_INTERVIEW_PRESUPPOSITION not in _reasons(real_result)


def test_gap_section_claims_are_not_flagged(real_result):
    """
    The Missing Skills table asserts 'The resume does not demonstrate
    Django experience' and speculates that adding the phrase 'unit
    testing' will make the ATS match.  Neither is reported, because gap
    sections are exempt from the technology rule and no rule covers ATS
    match-reasoning speculation.
    """
    assert not any(
        f.section == SECTION_MISSING_SKILLS for f in real_result.findings
    )


# ---------------------------------------------------------------------------
# Determinism
# ---------------------------------------------------------------------------

def test_real_capture_validation_is_deterministic(real_sections, ats_result, resume_text):
    first = validate_ai_sections(real_sections, ats_result, resume_text)
    second = validate_ai_sections(real_sections, ats_result, resume_text)

    assert first == second


def test_real_capture_validation_does_not_mutate_input(
    real_sections, ats_result, resume_text
):
    before = dict(real_sections)

    validate_ai_sections(real_sections, ats_result, resume_text)

    assert real_sections == before


def test_every_real_finding_has_evidence(real_result):
    for finding in real_result.findings:
        assert finding.section
        assert finding.reason
        assert finding.evidence.strip()
