import pytest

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
    """
    When degree and field are combined on one line (e.g. "Bachelor of Science
    in Computer Science"), the line is classified as a degree only.
    field must be empty — not a copy of the degree string.
    """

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

    # field must be empty — the degree line must not be duplicated here
    assert education[0].field == ""


def test_extract_education_separate_field_line():
    """
    When the field of study appears on its own line (separate from the degree
    line), it must still be captured correctly in the field attribute.
    """

    resume = """
    Education

    Bachelor of Technology

    Computer Science

    ABC University
    """

    education = extract_education(resume)

    assert len(education) == 1
    assert education[0].degree == "Bachelor of Technology"
    assert education[0].field == "Computer Science"
    assert education[0].institution == "ABC University"


def test_extract_education_real_sample_shape():
    """
    Regression test for the exact shape from the smoke-test resume:
      Bachelor of Science in Computer Science
      University of Texas
      2024
    degree and field must not be identical strings.
    """

    resume = """
    Education

    Bachelor of Science in Computer Science
    University of Texas
    2024
    """

    education = extract_education(resume)

    assert len(education) == 1
    assert education[0].degree == "Bachelor of Science in Computer Science"
    assert education[0].institution == "University of Texas"
    # field is blank — the degree line must not be duplicated
    assert education[0].field == ""
    # Confirm the defect is absent: degree and field must not be the same string
    assert education[0].degree != education[0].field


def test_extract_education_does_not_duplicate_education_like_later_content():

    resume = """
    Education
    Bachelor of Science in Computer Science
    University of Texas

    Certifications
    Bachelor of Cloud Computing Certificate
    Online University
    """

    education = extract_education(resume)

    assert len(education) == 1
    assert education[0].degree == "Bachelor of Science in Computer Science"
    assert education[0].institution == "University of Texas"


def test_extract_multiple_education_entries_without_duplicates():

    resume = """
    Education
    Bachelor of Science in Computer Science
    University of Texas
    Master of Science in Data Science
    Stanford University

    Skills
    Python
    """

    education = extract_education(resume)

    assert [item.degree for item in education] == [
        "Bachelor of Science in Computer Science",
        "Master of Science in Data Science",
    ]
    assert [item.institution for item in education] == [
        "University of Texas",
        "Stanford University",
    ]


@pytest.mark.parametrize(
    "degree_line",
    [
        "BSc in Computer Science",
        "B.Sc Computer Science",
        "B.Sc. in Physics",
        "MSc in Data Science",
        "M.Sc Data Science",
        "M.Sc. in Mathematics",
        "BA in Economics",
        "B.A. in Literature",
        "MA in History",
        "M.A. in Philosophy",
        "BTech in Information Technology",
        "MTech in Artificial Intelligence",
        "Diploma in Web Development",
        "Doctorate in Physics",
        "Ph.D in Computer Science",
        "Ph.D. in Chemistry",
    ],
)
def test_extract_education_recognizes_common_degree_abbreviations(degree_line):

    resume = f"""
    Education
    {degree_line}
    State University
    """

    education = extract_education(resume)

    assert len(education) == 1
    assert education[0].degree == degree_line
    assert education[0].institution == "State University"


@pytest.mark.parametrize(
    "non_degree_line",
    [
        "Database Engineering",
        "Project Management",
        "Webmaster Operations",
    ],
)
def test_extract_education_rejects_substring_false_positives(non_degree_line):

    resume = f"""
    Education
    {non_degree_line}
    State University
    """

    assert extract_education(resume) == []
