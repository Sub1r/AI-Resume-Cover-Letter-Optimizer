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

    assert score == 2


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