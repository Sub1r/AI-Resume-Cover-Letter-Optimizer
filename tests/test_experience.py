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


def test_extract_experience_ignores_education_and_project_dates_when_headers_present():

    resume = """
    Education
    Bachelor of Science in Computer Science
    State University
    2016 - 2020

    Experience
    Acme Corp
    Software Engineer
    2021 - 2024

    Projects
    Portfolio Site
    Built personal website
    2019 - 2020
    """

    experiences = extract_experiences(resume)

    assert len(experiences) == 1
    assert experiences[0].company == "Acme Corp"
    assert experiences[0].role == "Software Engineer"
    assert experiences[0].start_date == "2021"
    assert experiences[0].end_date == "2024"


def test_extract_experience_education_only_with_header_returns_empty():

    resume = """
    Education
    Bachelor of Science
    State University
    2016 - 2020
    """

    assert extract_experiences(resume) == []


def test_extract_experience_bare_snippet_without_headers_still_parses():

    snippet = """
    Beta Systems
    Backend Developer
    2020 - 2023
    """

    experiences = extract_experiences(snippet)

    assert len(experiences) == 1
    assert experiences[0].company == "Beta Systems"
    assert experiences[0].role == "Backend Developer"
    assert experiences[0].start_date == "2020"
    assert experiences[0].end_date == "2023"


def test_calculate_experience_years_same_year_multi_month_role():
    resume = """
    Experience
    Acme Corp
    Software Engineer Intern
    Jan 2024 - Nov 2024
    """
    experiences = extract_experiences(resume)

    assert len(experiences) == 1
    assert experiences[0].start_date == "2024"
    assert experiences[0].end_date == "2024"
    assert calculate_experience_years(experiences) == 1


def test_calculate_experience_years_overlapping_month_intervals():
    resume = """
    Experience
    First Corp
    Developer
    Jan 2022 - Dec 2023

    Second Corp
    Senior Developer
    Jun 2023 - Jun 2024
    """
    experiences = extract_experiences(resume)

    # Merged: Jan 2022 - Jun 2024 = 29 months -> (29 + 6) // 12 = 2 years.
    assert calculate_experience_years(experiences) == 2


def test_calculate_experience_years_multi_year_month_precision():
    resume = """
    Experience
    Alpha Inc
    Engineer
    Oct 2022 - Mar 2024
    """
    experiences = extract_experiences(resume)

    # 17 months -> (17 + 6) // 12 = 1 year (not rounded to 2 by year subtraction).
    assert calculate_experience_years(experiences) == 1


def test_parse_date_range_preserves_year_only_tuple_contract():
    from ats.experience import parse_date_range

    assert parse_date_range("Jan 2022 - Present") == ("2022", "Present")
    assert parse_date_range("2022 - 2025") == ("2022", "2025")