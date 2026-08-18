from ats.education import extract_education


def test_extract_single_education():

    resume = """
    Education

    Bachelor of Technology

    Computer Science

    ABC University
    """

    education = extract_education(resume)

    assert len(education) == 1

    assert education[0].degree == "Bachelor of Technology"

    assert education[0].institution == "ABC University"

    assert education[0].field == "Computer Science"


def test_empty_education():

    resume = """
    Skills

    Python
    """

    education = extract_education(resume)

    assert education == []

def test_extract_education_degree_and_field_same_line():

    resume = """
    Education

    Bachelor of Science in Computer Science

    University of Texas

    2024
    """

    education = extract_education(resume)

    assert len(education) == 1

    assert (
        education[0].degree
        == "Bachelor of Science in Computer Science"
    )

    assert (
        education[0].institution
        == "University of Texas"
    )

    assert (
        education[0].field
        == "Bachelor of Science in Computer Science"
    )