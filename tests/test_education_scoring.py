from ats.models import Education

from ats.education_scoring import score_education


def test_education_full_match():

    education = [
        Education(
            degree="Bachelor of Technology",
            institution="ABC University",
            field="Computer Science",
        )
    ]

    score = score_education(
        education,
        {
            "computer science",
            "bachelor",
        }
    )

    assert score == 5



def test_education_partial_match():

    education = [
        Education(
            degree="Bachelor of Technology",
            institution="ABC University",
            field="Computer Science",
        )
    ]

    score = score_education(
        education,
        {
            "computer science",
            "master",
        }
    )

    assert score == 2



def test_empty_education():

    score = score_education(
        [],
        {
            "computer science",
        }
    )

    assert score == 0