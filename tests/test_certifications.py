import pytest

from ats.certifications import extract_certifications


@pytest.mark.parametrize("next_section", ["Soft Skills", "Projects", "Experience"])
def test_extract_certifications_stops_at_the_next_resume_section(next_section):
    resume = f"""
    Certifications
    AWS Certified Cloud Practitioner
    Microsoft Azure Fundamentals

    {next_section}
    Content that is not a certification
    """

    certifications = extract_certifications(resume)

    assert [certification.name for certification in certifications] == [
        "AWS Certified Cloud Practitioner",
        "Microsoft Azure Fundamentals",
    ]
