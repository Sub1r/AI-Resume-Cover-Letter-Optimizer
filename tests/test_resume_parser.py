import sys
from pathlib import Path

# Add the project root to Python's module search path
sys.path.append(str(Path(__file__).resolve().parent.parent))

from ats_utils import parse_resume

resume_text = """
John Smith

Technical Skills

Languages:
Python, Java

Frameworks:
FastAPI, Django

Cloud:
AWS, Azure

Databases:
PostgreSQL, MySQL

Developer Tools:
Docker, Git
"""

resume = parse_resume(resume_text)

print("Resume Skills:")
print(resume.skills)

print()

print("Skill Categories:")
print(resume.skill_categories)


def test_parse_resume_extracts_known_skills_from_non_certification_sections():
    text = """
Backend Engineer skilled in Docker and Kubernetes.

Experience
Acme Corp
Software Engineer
2022 - 2025
- Built microservices with FastAPI and PostgreSQL.

Projects
Analytics Tool
- Deployed pipelines with Airflow and Spark.

Certifications
AWS Cloud Practitioner
Certified Kubernetes Administrator
Terraform Associate
"""
    parsed = parse_resume(text)

    assert {
        "docker",
        "kubernetes",
        "microservices",
        "fastapi",
        "postgresql",
        "airflow",
        "spark",
    } <= parsed.skills
    # Skills appearing ONLY in Certifications must never leak into resume.skills.
    assert "aws" not in parsed.skills
    assert "terraform" not in parsed.skills
    assert "cloud" not in parsed.skill_categories or "aws" not in parsed.skill_categories["cloud"]
    assert "devops" not in parsed.skill_categories or "terraform" not in parsed.skill_categories["devops"]
    assert parsed.skill_categories["frameworks"] >= {"fastapi", "microservices"}


def test_parse_resume_skips_contact_header_urls_and_emails():
    text = """
Alice Example
Email: alice@example.com
GitHub: github.com/alice
LinkedIn: linkedin.com/in/alice
https://alice.dev
Backend engineer specializing in Python and Docker.

Skills
FastAPI
"""
    parsed = parse_resume(text)

    assert {"python", "docker", "fastapi"} <= parsed.skills
    assert "github" not in parsed.skills
    assert "developer tools" not in parsed.skill_categories