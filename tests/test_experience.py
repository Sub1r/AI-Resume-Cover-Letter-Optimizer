from ats.experience import (
    extract_experiences,
    calculate_experience_years,
    score_experience,
)


def test_extract_experience_standard_year_format():

    resume = """
    ABC Technologies

    Python Developer

    2022 - 2025
    """

    experiences = extract_experiences(resume)

    assert len(experiences) == 1

    assert experiences[0].company == "ABC Technologies"
    assert experiences[0].role == "Python Developer"
    assert experiences[0].start_date == "2022"
    assert experiences[0].end_date == "2025"


def test_extract_experience_present_format():

    resume = """
    ABC Technologies

    Python Developer

    Jan 2022 - Present
    """

    experiences = extract_experiences(resume)

    assert len(experiences) == 1

    assert experiences[0].start_date == "2022"
    assert experiences[0].end_date == "Present"


def test_calculate_experience_years():

    resume = """
    ABC Technologies

    Python Developer

    2022 - 2025
    """

    experiences = extract_experiences(resume)

    years = calculate_experience_years(experiences)

    assert years == 3


def test_score_experience_full_points():

    score = score_experience(
        candidate_years=5,
        required_years=3,
    )

    assert score == 20


def test_score_experience_missing_data():

    score = score_experience(
        candidate_years=None,
        required_years=3,
    )

    assert score == 0