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