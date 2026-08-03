from ats_utils import analyze_resume


def test_soft_skills_full_match():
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

def test_soft_skills_partial_match():
    resume = """
    Communication
    """

    job = """
    Communication
    Leadership
    """

    result = analyze_resume(resume, job)

    assert result.section_scores["soft_skills"] == 5

def test_soft_skills_no_match():
    resume = """
    Teamwork
    """

    job = """
    Communication
    Leadership
    """

    result = analyze_resume(resume, job)

    assert result.section_scores["soft_skills"] == 0

def test_soft_skills_contribute_to_final_score():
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

    assert result.ats_score >= 10