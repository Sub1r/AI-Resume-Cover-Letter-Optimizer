from ats.models import (
    ATSResult,
    SkillMatch,
)

from ats.normalization import normalize_text

from ats.resume_parser import parse_resume

from ats.job_parser import parse_job_description

from ats.projects import extract_projects

from ats.project_scoring import score_projects

from ats.education import extract_education

from ats.education_scoring import score_education

from ats.certifications import extract_certifications

from ats.certification_scoring import score_certifications

from ats.soft_skills import extract_soft_skills

from ats.skill_matching import (
    match_skills,
    match_skill_categories,
)

from ats.soft_skill_scoring import (
    match_soft_skills,
    score_soft_skills,
)

from ats.experience import (
    extract_required_years,
    calculate_experience_years,
    score_experience,
)

from ats.formatting import extract_formatting_metrics

from ats.formatting_scoring import score_formatting

# ============================================================
# CONFIGURATION
# ============================================================

SCORE_WEIGHTS = {
    "skills": 45,
    "experience": 20,
    "projects": 10,
    "education": 5,
    "certifications": 5,
    "soft_skills": 10,
    "formatting": 5,
}

# ============================================================
# SCORING
# ============================================================

def score_skills(skill_match: SkillMatch):

    if not skill_match.matched and not skill_match.missing:
        return 0

    total = len(skill_match.matched) + len(skill_match.missing)

    return round(
        len(skill_match.matched) / total
        * SCORE_WEIGHTS["skills"]
    )


def calculate_final_score(section_scores):

    return min(sum(section_scores.values()), 100)


# ============================================================
# MAIN PUBLIC FUNCTION
# ============================================================

def analyze_resume(resume_text: str, job_description: str):
    """
    Main ATS analysis pipeline.
    """

    resume = parse_resume(resume_text)

    job = parse_job_description(job_description)

    projects = extract_projects(resume_text)

    education = extract_education(resume_text)

    certifications = extract_certifications(resume_text)

    for certification in certifications:
        normalized = normalize_text(certification.name)
        resume.skills.add(normalized)

    resume.projects = projects

    resume.education = education

    resume.certifications = certifications

    formatting_metrics = extract_formatting_metrics(
    resume_text
    )

    resume_soft_skills = extract_soft_skills(resume_text)

    required_soft_skills = extract_soft_skills(job_description)

    skill_match = match_skills(
        resume.skills,
        job.required_skills,
    )

    soft_skill_match = match_soft_skills(
    resume_soft_skills,
    required_soft_skills,
    )

    category_matches = match_skill_categories(
        resume.skill_categories,
        job.required_skill_categories,
    )

    candidate_years = calculate_experience_years(
        resume.experiences
    )

    required_years = extract_required_years(
        job_description
    )

    experience_score = score_experience(
        candidate_years,
        required_years,
    )

    soft_skill_score = score_soft_skills(
    soft_skill_match
    )

    formatting_score = score_formatting(
    formatting_metrics
    )

    section_scores = {
        "skills": score_skills(skill_match),

        "experience": experience_score,

        "projects": score_projects(
            projects,
            job.required_skills,
        ),

        "education": score_education(
            education,
            job.required_skills,
        ),

        "certifications": score_certifications(
            certifications,
            job.required_skills,
        ),

        "soft_skills": soft_skill_score,

        "formatting": formatting_score,
    }

    result = ATSResult()

    result.ats_score = calculate_final_score(section_scores)

    result.matched_skills = sorted(skill_match.matched)

    result.missing_skills = sorted(skill_match.missing)

    result.section_scores = section_scores

    result.category_matches = category_matches

    result.experience_years = candidate_years

    result.required_experience_years = required_years

    result.resume = resume

    result.skill_match = skill_match

    result.soft_skill_match = soft_skill_match

    result.formatting_metrics = formatting_metrics

    return result

def calculate_match_score(resume_text: str, job_description: str):
    """
    Backward-compatible wrapper.

    Keeps the old API working while the new ATS engine
    is being developed.
    """

    result = analyze_resume(resume_text, job_description)

    return (
        result.ats_score,
        result.matched_skills,
        result.missing_skills,
    )
