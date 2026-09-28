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