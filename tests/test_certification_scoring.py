from ats.models import Certification
from ats.certification_scoring import score_certifications


def test_certification_full_match():

    certifications = [
        Certification(name="AWS Certified Cloud Practitioner"),
        Certification(name="Python Professional Certificate"),
    ]

    score = score_certifications(
        certifications,
        {"aws", "python"},
    )

    assert score == 5


def test_certification_partial_match():

    certifications = [
        Certification(name="AWS Certified Cloud Practitioner"),
    ]

    score = score_certifications(
        certifications,
        {"aws", "python"},
    )

    assert score == 3


def test_certification_no_match():

    certifications = [
        Certification(name="Azure Fundamentals"),
    ]

    score = score_certifications(
        certifications,
        {"python"},
    )

    assert score == 0


def test_empty_certifications():

    score = score_certifications(
        [],
        {"python"},
    )

    assert score == 0


def test_single_relevant_cert_not_diluted_by_large_jd():
    certifications = [
        Certification(name="AWS Certified Cloud Practitioner"),
    ]
    required = {
        "aws", "python", "fastapi", "django", "rest api", "postgresql",
        "sql", "docker", "git", "github", "pytest", "linux", "ci/cd", "redis",
    }

    assert score_certifications(certifications, required) == 3


def test_single_relevant_cert_with_single_required_skill_scores_full():
    certifications = [
        Certification(name="AWS Certified Cloud Practitioner"),
    ]

    assert score_certifications(certifications, {"aws"}) == 5


def test_dual_keyword_cert_not_double_counted():
    certifications = [
        Certification(name="AWS and Python Dual Certificate"),
    ]

    assert score_certifications(certifications, {"aws", "python"}) == 3


def test_certification_matching_is_boundary_safe():
    certifications = [
        Certification(name="PostgreSQL Administration"),
        Certification(name="JavaScript Developer Certificate"),
    ]

    assert score_certifications(certifications, {"sql", "java"}) == 0
    assert score_certifications(certifications, {"postgresql", "javascript"}) == 5