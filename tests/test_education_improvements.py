from ats.improvement.education_improvements import (
    generate_education_improvements,
)

from ats.models import (
    Education,
    Resume,
)


def test_missing_education_generates_improvement():
    resume = Resume()

    improvements = generate_education_improvements(resume)

    assert len(improvements) == 1

    improvement = improvements[0]

    assert improvement.category == "Education"
    assert improvement.priority == "Medium"
    assert "education" in improvement.issue.lower()


def test_education_present_returns_empty_list():
    resume = Resume(
        education=[
            Education(
                degree="B.Sc Computer Science",
                institution="XYZ University",
            )
        ]
    )

    improvements = generate_education_improvements(resume)

    assert improvements == []


def test_blank_education_generates_improvement():
    resume = Resume(
        education=[
            Education()
        ]
    )

    improvements = generate_education_improvements(resume)

    assert len(improvements) == 1