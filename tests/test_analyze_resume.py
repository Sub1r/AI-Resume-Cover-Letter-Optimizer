from ats_utils import (
    analyze_resume,
    calculate_match_score,
)


def test_analyze_resume_soft_skills_full_match():
    resume = """
    Skills
    Python

    Communication
    Leadership
    """

    job = """
    Requirements
    Python

    Communication
    Leadership
    """

    result = analyze_resume(resume, job)

    assert result.section_scores["soft_skills"] == 10

def test_analyze_resume_soft_skills_partial_match():
    resume = """
    Skills
    Communication
    """

    job = """
    Requirements
    Communication
    Leadership
    """

    result = analyze_resume(resume, job)

    assert result.section_scores["soft_skills"] == 5
    assert result.soft_skill_match is not None
    assert result.soft_skill_match.matched == {"communication"}
    assert result.soft_skill_match.missing == {"leadership"}

def test_analyze_resume_soft_skills_no_match():
    resume = """
    Skills
    Teamwork
    """

    job = """
    Requirements
    Communication
    Leadership
    """

    result = analyze_resume(resume, job)

    assert result.section_scores["soft_skills"] == 0

def test_analyze_resume_includes_soft_skill_score():
    resume = """
    Skills
    Python

    Communication
    Leadership
    """

    job = """
    Requirements
    Python

    Communication
    Leadership
    """

    result = analyze_resume(resume, job)

    assert "soft_skills" in result.section_scores

    assert result.section_scores["soft_skills"] == 10

    assert result.ats_score >= result.section_scores["soft_skills"]

def test_calculate_match_score_wrapper():
    resume = """
    Skills
    Python
    Communication
    """

    job = """
    Requirements
    Python
    Communication
    """

    score, matched, missing = calculate_match_score(resume, job)

    assert isinstance(score, int)
    assert "python" in matched
    assert "communication" in matched

def test_analyze_resume_includes_formatting_score():
    resume = """
    John Doe
    john@example.com
    9876543210

    Skills
    Python

    Experience
    Developer

    Education
    B.Tech
    """

    job = """
    Requirements
    Python
    """

    result = analyze_resume(resume, job)

    assert "formatting" in result.section_scores

    assert 0 <= result.section_scores["formatting"] <= 5

def test_certification_contributes_to_skill_matching():

    resume = """
    Skills
    Python

    Certifications
    AWS Cloud Practitioner
    """

    job_description = """
    Required Skills

    AWS
    Python
    """

    result = analyze_resume(
        resume,
        job_description,
    )

    assert "aws" in result.matched_skills
