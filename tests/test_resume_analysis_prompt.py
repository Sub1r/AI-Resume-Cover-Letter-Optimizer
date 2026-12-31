"""
Tests for prompts.build_resume_analysis_prompt.

These tests verify that the generated prompt contains the required factual
grounding rules and interview-question boundaries. They check the prompt
TEXT, not LLM output — they prove the rules are wired into the production
prompt, not that a model will obey them.
"""

from prompts import build_resume_analysis_prompt


def _build_prompt():
    return build_resume_analysis_prompt(
        resume_text="Resume text here",
        job_description="Job description here",
        ai_context="ATS analysis here",
    )


# ---------------------------------------------------------------------------
# Input injection
# ---------------------------------------------------------------------------

def test_prompt_contains_resume_text():
    prompt = build_resume_analysis_prompt(
        resume_text="Jane Doe, Python developer",
        job_description="JD",
        ai_context="ATS",
    )
    assert "Jane Doe, Python developer" in prompt


def test_prompt_contains_job_description():
    prompt = build_resume_analysis_prompt(
        resume_text="Resume",
        job_description="Wanted: Kubernetes experience",
        ai_context="ATS",
    )
    assert "Wanted: Kubernetes experience" in prompt


def test_prompt_contains_ai_context():
    prompt = build_resume_analysis_prompt(
        resume_text="Resume",
        job_description="JD",
        ai_context="ATS score: 85",
    )
    assert "ATS score: 85" in prompt


# ---------------------------------------------------------------------------
# Section headings preserved
# ---------------------------------------------------------------------------

def test_prompt_preserves_all_section_headings():
    prompt = _build_prompt()
    for heading in (
        "## ATS Score Explanation",
        "## Strong Matches",
        "## Missing Skills or Keywords",
        "## Resume Improvement Suggestions",
        "## Tailored Cover Letter",
        "## Interview Preparation Questions",
    ):
        assert heading in prompt, f"Missing heading: {heading}"


# ---------------------------------------------------------------------------
# Resume fact boundary
# ---------------------------------------------------------------------------

def test_prompt_prohibits_inventing_projects():
    assert "projects" in _build_prompt().lower()


def test_prompt_prohibits_inventing_technologies():
    assert "technologies" in _build_prompt().lower()


def test_prompt_prohibits_inventing_achievements():
    assert "achievements" in _build_prompt().lower()


def test_prompt_prohibits_inventing_responsibilities():
    assert "responsibilities" in _build_prompt().lower()


def test_prompt_prohibits_inventing_deployment_experience():
    prompt = _build_prompt()
    assert "deployment experience" in prompt.lower()


def test_prompt_prohibits_inventing_cloud_experience():
    assert "cloud experience" in _build_prompt().lower()


def test_prompt_prohibits_inventing_testing_or_framework_usage():
    prompt = _build_prompt()
    assert "testing or framework usage" in prompt.lower()


def test_prompt_prohibits_inventing_team_or_collaboration_details():
    prompt = _build_prompt()
    assert "team size" in prompt.lower()
    assert "collaboration details" in prompt.lower()


def test_prompt_prohibits_inferring_beyond_resume():
    prompt = _build_prompt()
    assert "infer experience" in prompt.lower()


# ---------------------------------------------------------------------------
# Job description boundary
# ---------------------------------------------------------------------------

def test_prompt_prohibits_treating_jd_as_experience_evidence():
    prompt = _build_prompt()
    assert "job requirement as evidence" in prompt.lower()


def test_prompt_prohibits_creating_experience_from_jd():
    prompt = _build_prompt()
    assert "create candidate experience from a jd requirement" in prompt.lower()


# ---------------------------------------------------------------------------
# ATS boundary
# ---------------------------------------------------------------------------

def test_prompt_reinforces_ats_authority():
    prompt = _build_prompt()
    assert "recalculate, override, or contradict" in prompt.lower()


# ---------------------------------------------------------------------------
# Match Reasoning Boundary
# ---------------------------------------------------------------------------

def test_prompt_forbids_inventing_match_reasoning():
    prompt = _build_prompt()
    assert "do not invent or speculate about why the ats matched or missed" in prompt.lower()


def test_prompt_missing_keyword_does_not_establish_why_missed():
    prompt = _build_prompt()
    assert "missing ats keyword does not establish why it was missed" in prompt.lower()


def test_prompt_forbids_claiming_resume_mentions_skill_without_support():
    prompt = _build_prompt()
    assert "do not claim that the resume does or does not mention a skill unless" in prompt.lower()
    assert "directly supported by the resume text" in prompt.lower()


def test_prompt_report_mismatch_factually_without_inventing_reason():
    prompt = _build_prompt()
    assert "report the mismatch factually without inventing a reason" in prompt.lower()


# ---------------------------------------------------------------------------
# Exact Evidence Boundary
# ---------------------------------------------------------------------------

def test_prompt_exact_evidence_related_tech_not_different_tech():
    prompt = _build_prompt()
    assert "mentioning a related technology does not establish experience with a different technology" in prompt.lower()


def test_prompt_exact_evidence_jd_requirement_not_candidate_experience():
    prompt = _build_prompt()
    assert "a required jd skill is not evidence of candidate experience" in prompt.lower()


def test_prompt_exact_evidence_no_conversion_of_broader_concept():
    prompt = _build_prompt()
    assert "broader or related concept must not be converted into a specific claimed technology" in prompt.lower()


def test_prompt_exact_evidence_examples_present():
    prompt = _build_prompt()
    assert "pytest can support explicit unit-testing evidence" in prompt.lower()
    assert "postgresql does not by itself establish sql experience" in prompt.lower()
    assert "git/github does not establish ci/cd" in prompt.lower()
    assert "docker does not establish aws" in prompt.lower()
    assert "django requirement in the jd does not establish django experience" in prompt.lower()


def test_prompt_exact_evidence_neutral_language_when_insufficient():
    prompt = _build_prompt()
    assert "the resume does not explicitly establish" in prompt.lower()
    assert "the jd requires x, but the resume does not demonstrate it" in prompt.lower()
    assert "the ats marked x as missing, although the resume contains related evidence for y" in prompt.lower()


def test_prompt_exact_evidence_no_first_person_claims_from_related():
    prompt = _build_prompt()
    assert "never turn related evidence into a first-person claim" in prompt.lower()


def test_prompt_exact_evidence_no_invented_implementation_details():
    prompt = _build_prompt()
    assert "never invent implementation details to make a candidate appear to meet a requirement" in prompt.lower()


# ---------------------------------------------------------------------------
# Interview question boundary
# ---------------------------------------------------------------------------

def test_prompt_prohibits_presupposing_experience_in_questions():
    prompt = _build_prompt()
    assert "presuppose experience" in prompt.lower()


def test_prompt_requires_neutral_or_conditional_wording():
    prompt = _build_prompt()
    assert "neutral or conditional wording" in prompt.lower()


def test_prompt_includes_conditional_question_example():
    prompt = _build_prompt()
    assert "How would you approach" in prompt


# ---------------------------------------------------------------------------
# Prohibited failure categories
# ---------------------------------------------------------------------------

def test_prompt_lists_prohibited_failure_categories():
    prompt = _build_prompt()
    assert "Invented project-specific experience" in prompt
    assert "Invented technology usage" in prompt
    assert "Invented achievements" in prompt
    assert "Invented responsibilities" in prompt
    assert "Invented deployment or cloud experience" in prompt
    assert "Invented testing or framework usage" in prompt
    assert "Invented team or collaboration details" in prompt


# ---------------------------------------------------------------------------
# Missing skill ≠ absence of experience
# ---------------------------------------------------------------------------

def test_prompt_distinguishes_missing_skill_from_absence_of_experience():
    prompt = _build_prompt()
    assert "missing skill" in prompt.lower()
    assert "does not by itself mean the candidate lacks experience" in prompt.lower()


def test_prompt_requires_resume_cross_check_for_missing_skills():
    prompt = _build_prompt()
    assert "check the resume for explicit supporting evidence" in prompt.lower()


def test_prompt_requires_evidence_no_evidence_distinction():
    prompt = _build_prompt()
    assert "if evidence exists" in prompt.lower()
    assert "if no evidence exists" in prompt.lower()


def test_prompt_forbids_inferring_from_related_technologies():
    prompt = _build_prompt()
    assert "never infer presence or absence solely from related technologies" in prompt.lower()


def test_prompt_forbids_inferring_from_certifications():
    prompt = _build_prompt()
    assert "never infer presence or absence solely from" in prompt.lower()
    assert "certifications" in prompt.lower()


def test_prompt_forbids_inferring_from_jd():
    prompt = _build_prompt()
    assert "never infer presence or absence solely from" in prompt.lower()
    assert "jd" in prompt.lower()


# ---------------------------------------------------------------------------
# Missing Skills section strengthened
# ---------------------------------------------------------------------------

def test_prompt_missing_skills_section_requires_resume_check():
    prompt = _build_prompt()
    assert "check the resume for explicit evidence" in prompt.lower()


def test_prompt_missing_skills_section_acknowledges_resume_evidence():
    prompt = _build_prompt()
    assert "candidate has relevant experience but the ats keyword was not matched" in prompt.lower()


def test_prompt_missing_skills_section_forbids_stating_lacks_skill_when_evidence_exists():
    prompt = _build_prompt()
    assert "do not state the candidate lacks the skill when resume evidence exists" in prompt.lower()


# ---------------------------------------------------------------------------
# Interview question boundary: certification ≠ hands-on
# ---------------------------------------------------------------------------

def test_prompt_interview_certification_not_hands_on():
    prompt = _build_prompt()
    assert "certification is evidence of the certification" in prompt.lower()
    assert "not automatically evidence of hands-on" in prompt.lower()


def test_prompt_interview_certification_not_deployment_experience():
    prompt = _build_prompt()
    assert "deployment" in prompt.lower()
    assert "production experience" in prompt.lower()


# ---------------------------------------------------------------------------
# Interview question boundary: related tech ≠ direct experience
# ---------------------------------------------------------------------------

def test_prompt_interview_related_tech_not_direct_experience():
    prompt = _build_prompt()
    assert "related technology is not evidence of direct experience" in prompt.lower()


def test_prompt_interview_forbids_converting_related_to_direct():
    prompt = _build_prompt()
    assert "do not convert related experience into claimed direct experience" in prompt.lower()


# ---------------------------------------------------------------------------
# Existing ATS authority rules remain present
# ---------------------------------------------------------------------------

def test_prompt_ats_authority_still_enforced():
    prompt = _build_prompt()
    assert "recalculate, override, or contradict" in prompt.lower()
    assert "authoritative source for" in prompt.lower()
    assert "ats score" in prompt.lower()
    assert "matched skills" in prompt.lower()
    assert "missing skills" in prompt.lower()
    assert "resume improvement plan" in prompt.lower()


# ---------------------------------------------------------------------------
# ATS Score Explanation tightened
# ---------------------------------------------------------------------------

def test_prompt_ats_score_explanation_no_speculation_on_contribution():
    prompt = _build_prompt()
    assert "must not speculate about individual skill contribution to the score" in prompt.lower()
    assert "unless the deterministic analysis explicitly provides that contribution" in prompt.lower()


def test_prompt_ats_score_explanation_may_report_deterministic_fields():
    prompt = _build_prompt()
    assert "may report the deterministic ats score" in prompt.lower()
    assert "matched skills" in prompt.lower()
    assert "missing skills" in prompt.lower()
    assert "supplied ats findings" in prompt.lower()


# ---------------------------------------------------------------------------
# Optional cover letter customization
# ---------------------------------------------------------------------------

def test_prompt_is_byte_identical_when_cover_letter_options_omitted_or_blank():
    base = build_resume_analysis_prompt("Resume", "JD", "ATS")
    with_defaults = build_resume_analysis_prompt(
        "Resume",
        "JD",
        "ATS",
        company_name=None,
        hiring_manager="   ",
        cover_letter_tone="Default (Professional)",
    )
    assert base == with_defaults
    assert "Cover Letter Preferences:" not in base


def test_prompt_includes_cover_letter_preferences_when_provided():
    prompt = build_resume_analysis_prompt(
        "Resume",
        "JD",
        "ATS",
        company_name="Acme Corp",
        hiring_manager="Jane Smith",
        cover_letter_tone="Concise & Direct",
    )

    assert "Cover Letter Preferences:" in prompt
    assert "- Target company: Acme Corp" in prompt
    assert "- Address the letter to: Jane Smith" in prompt
    assert "- Requested tone: Concise & Direct" in prompt
    assert "factual grounding rules" in prompt.lower()
