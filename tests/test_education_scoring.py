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


def test_education_no_required_terms_awards_full_credit_when_present():
    education = [
        Education(
            degree="Bachelor of Science",
            institution="State University",
            field="Computer Science",
        )
    ]

    assert score_education(education, set()) == 5
    assert score_education(education, None) == 5
    assert score_education([], set()) == 0


def test_education_matching_is_boundary_safe():
    education = [
        Education(
            degree="Diploma in Database Engineering",
            institution="Tech Institute",
            field="Database Systems",
        )
    ]

    # "ba" must not match inside "database".
    assert score_education(education, {"ba"}) == 0
    assert score_education(education, {"diploma"}) == 5