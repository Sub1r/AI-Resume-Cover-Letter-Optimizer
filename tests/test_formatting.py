import pytest

from ats.formatting import extract_formatting_metrics


def test_extract_contact_information():
    resume = """
    John Doe
    john@example.com
    9876543210
    """

    metrics = extract_formatting_metrics(resume)

    assert metrics.has_contact_info is True


def test_count_section_headers():
    resume = """
    Skills
    Python

    Experience
    Developer

    Education
    B.Tech
    """

    metrics = extract_formatting_metrics(resume)

    assert metrics.section_headers_found >= 3


def test_count_empty_lines():
    resume = """

    Skills

    Python


    """

    metrics = extract_formatting_metrics(resume)

    assert metrics.empty_lines > 0


def test_total_lines():
    resume = "Line1\nLine2\nLine3"

    metrics = extract_formatting_metrics(resume)

    assert metrics.total_lines == 3


@pytest.mark.parametrize(
    "phone",
    [
        "9876543210",
        "+1-555-123-4567",
        "(555) 123-4567",
        "+1 (555) 123-4567",
        "(555)123-4567",
        "555.123.4567",
        "+1.555.123.4567",
        "+91 98765-43210",
        "+91 98765 43210",
        "98765-43210",
        "98765 43210",
    ],
)
def test_extract_contact_info_accepts_common_phone_formats(phone):
    resume = f"""
    John Doe
    john@example.com
    {phone}
    """

    metrics = extract_formatting_metrics(resume)

    assert metrics.has_contact_info is True


@pytest.mark.parametrize(
    "not_a_phone",
    [
        "2024",
        "2022 - 2025",
        "123-4567",
        "123456789",
        "GPA: 3.85/4.0",
    ],
)
def test_extract_contact_info_rejects_short_or_year_numbers(not_a_phone):
    resume = f"""
    John Doe
    john@example.com
    {not_a_phone}
    """

    metrics = extract_formatting_metrics(resume)

    assert metrics.has_contact_info is False