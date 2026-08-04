from ats.improvement.certification_improvements import (
    generate_certification_improvements,
)

from ats.models import Resume, Certification


def test_missing_certifications_generates_improvement():
    resume = Resume()

    improvements = generate_certification_improvements(resume)

    assert len(improvements) == 1

    improvement = improvements[0]

    assert improvement.category == "Certifications"
    assert improvement.priority == "Low"

def test_certifications_present_returns_empty_list():
    resume = Resume(
        certifications=[
            Certification(
                name="AWS Certified Cloud Practitioner",
                issuer="Amazon",
            )
        ]
    )

    improvements = generate_certification_improvements(resume)

    assert improvements == []

def test_blank_certification_generates_improvement():
    resume = Resume(
        certifications=[
            Certification()
        ]
    )

    improvements = generate_certification_improvements(resume)

    assert len(improvements) == 1