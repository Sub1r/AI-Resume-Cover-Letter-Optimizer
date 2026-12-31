import sys
from pathlib import Path

# Add the project root to Python's module search path
sys.path.append(str(Path(__file__).resolve().parent.parent))

from ats_utils import parse_job_description

jd_text = """
Required Skills

Languages:
Python

Frameworks:
FastAPI

Cloud:
AWS

Databases:
PostgreSQL

Developer Tools:
Docker
Git
"""

job = parse_job_description(jd_text)

print("===== JOB DESCRIPTION =====")
print(jd_text)
print("===========================")
print()

print("Job Object:")
print(job)

print()

print("Required Skills:")
print(job.required_skills)

print()

print("Preferred Skills:")
print(job.preferred_skills)

print()

print("Responsibilities:")
print(job.responsibilities)


def test_parse_flat_skill_list_into_categories():

    jd = """
Technical Skills:

- Python
- FastAPI
- PostgreSQL
- Docker
- Kubernetes
- AWS
"""

    result = parse_job_description(jd)

    assert result.required_skill_categories["programming languages"] == {"python"}
    assert result.required_skill_categories["frameworks"] == {"fastapi"}
    assert result.required_skill_categories["database"] == {"postgresql"}
    assert result.required_skill_categories["cloud"] == {"aws"}
    assert result.required_skill_categories["devops"] == {
        "docker",
        "kubernetes",
    }

def test_experience_requirement_not_added_as_skill():

    jd = """
Required Skills

Python
FastAPI
3+ years of backend development experience.
"""

    result = parse_job_description(jd)

    assert "python" in result.required_skills
    assert "fastapi" in result.required_skills

    assert (
        "3+ years of backend development experience."
        not in result.required_skills
    )


def test_prose_bullets_extract_known_skills_and_drop_noisy_fragments():
    jd = """
Requirements
- 3+ years of experience with Python and Django
- 3+ years building REST APIs with Python, FastAPI, and PostgreSQL
- Hands-on experience deploying containerized services using Docker and Kubernetes
- CustomInternalTool
"""
    result = parse_job_description(jd)

    assert {"python", "django", "fastapi", "postgresql", "docker", "kubernetes"} <= result.required_skills
    assert "custominternaltool" in result.required_skills
    assert not any("years" in skill for skill in result.required_skills)
    assert not any(len(skill.split()) > 4 for skill in result.required_skills)


def test_preferred_prose_bullets_extract_known_skills():
    jd = """
Preferred Qualifications
- Familiarity working with Redis, Terraform, and GitHub Actions in production
"""
    result = parse_job_description(jd)

    assert {"redis", "terraform", "github actions"} <= result.preferred_skills
    assert result.preferred_skill_categories["devops"] >= {"terraform", "github actions"}


def test_extract_required_education_from_education_and_requirements():
    jd = """
Requirements
- Python
- Bachelor's degree in Computer Science

Education
Master's degree in Data Science or related field.
"""
    result = parse_job_description(jd)

    assert {"bachelor", "computer science", "master", "data science"} <= result.required_education
    assert "python" in result.required_skills