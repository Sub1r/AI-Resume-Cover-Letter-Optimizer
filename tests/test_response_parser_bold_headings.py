"""
Regression tests for bold section headings in parse_ai_response().

The real Groq capture (tests/data/real_groq_model_output.txt) marks its
sections with '**Bold**' rather than '#'.  Before this fix the parser
returned six empty sections for that response, so the dashboard rendered
six "No information available" panels.

These tests use the real capture as-is.  No model output is fabricated.
"""

from pathlib import Path

import pytest

from response_parser import parse_ai_response


DATA = Path(__file__).parent / "data"
REAL_GROQ = DATA / "real_groq_model_output.txt"

SECTION_NAMES = (
    "ATS Score Explanation",
    "Strong Matches",
    "Missing Skills or Keywords",
    "Resume Improvement Suggestions",
    "Tailored Cover Letter",
    "Interview Preparation Questions",
)


@pytest.fixture(scope="module")
def real_raw() -> str:
    return REAL_GROQ.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def real_sections(real_raw: str):
    return parse_ai_response(real_raw)


# ---------------------------------------------------------------------------
# The real capture
# ---------------------------------------------------------------------------

def test_capture_uses_bold_headings(real_raw: str):
    """Guards the premise of this regression: the model used **Bold**."""
    assert "**ATS Score Explanation**" in real_raw
    assert "**Interview Preparation Questions**" in real_raw
    assert "## " not in real_raw


def test_all_six_sections_are_recovered(real_sections):
    for name in SECTION_NAMES:
        assert real_sections[name].strip(), f"{name} was not recovered"


def test_no_section_is_empty(real_sections):
    assert all(value.strip() for value in real_sections.values())


def test_parser_returns_exactly_the_six_sections(real_sections):
    assert set(real_sections) == set(SECTION_NAMES)


def test_bold_heading_content_lands_in_the_right_section(real_sections):
    assert "68" in real_sections["ATS Score Explanation"]
    assert "FastAPI" in real_sections["Strong Matches"]
    assert "Django" in real_sections["Missing Skills or Keywords"]
    assert "unit testing" in real_sections["Resume Improvement Suggestions"]
    assert "Dear Hiring Manager" in real_sections["Tailored Cover Letter"]
    assert "Dockerize" in real_sections["Interview Preparation Questions"]


def test_content_does_not_leak_across_sections(real_sections):
    assert "Dear Hiring Manager" not in real_sections["Strong Matches"]
    assert "Dear Hiring Manager" not in real_sections["ATS Score Explanation"]
    assert "unit testing" not in real_sections["Tailored Cover Letter"]


def test_heading_lines_are_consumed_not_kept_as_content(real_sections):
    """A heading line is consumed, so it never appears inside a section."""
    for name, content in real_sections.items():
        assert f"**{name}**" not in content
        assert f"## {name}" not in content


# ---------------------------------------------------------------------------
# Bold heading forms
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "marker",
    ["**", "__", "*", "_", "#", "##", "###"],
)
def test_supported_heading_markers(marker: str):
    response = (
        f"{marker}ATS Score Explanation{marker}\n"
        "Your score is 68/100.\n"
    )

    sections = parse_ai_response(response)

    assert "Your score is 68/100." in sections["ATS Score Explanation"]


def test_bold_heading_with_trailing_colon_is_not_a_heading():
    """
    Exact matching is preserved: extra text means it is content, not a
    heading.  This keeps unrelated bold text from opening a section.
    """
    response = "**ATS Score Explanation:**\nYour score is 68/100.\n"

    sections = parse_ai_response(response)

    assert sections["ATS Score Explanation"] == ""
    assert all(not v.strip() for v in sections.values())


def test_bold_match_score_alias_still_maps():
    response = "**Match Score**\nYour score is 68/100.\n"

    sections = parse_ai_response(response)

    assert "Your score is 68/100." in sections["ATS Score Explanation"]


def test_mixed_hash_and_bold_headings_in_one_response():
    response = (
        "# Strong Matches\n"
        "Python, FastAPI\n"
        "**Tailored Cover Letter**\n"
        "Dear Hiring Manager,\n"
    )

    sections = parse_ai_response(response)

    assert "Python, FastAPI" in sections["Strong Matches"]
    assert "Dear Hiring Manager," in sections["Tailored Cover Letter"]


# ---------------------------------------------------------------------------
# Unrelated bold text must not open a section
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "bold_line",
    [
        "**AWS (cloud)** | Certification indicates exposure to AWS services.",
        "**Score:** 68 / 100",
        "**Key highlights that match your requirements:**",
        "**Python** | Professional summary lists Python.",
        "**Collaborated with a team of five developers**",
    ],
)
def test_unrelated_bold_text_is_not_a_heading(bold_line: str):
    """
    Only an exact section name after marker stripping counts.  Bold text
    that merely looks structural must stay content.
    """
    response = f"**Strong Matches**\nPython\n{bold_line}\n"

    sections = parse_ai_response(response)

    assert bold_line in sections["Strong Matches"]
    # No other section was opened.
    assert not any(
        value.strip() and name != "Strong Matches"
        for name, value in sections.items()
    )


def test_bold_section_name_inside_body_does_not_split_sections():
    """A bold section name mid-body is still a heading; markers make it one."""
    response = (
        "**Tailored Cover Letter**\n"
        "Dear Hiring Manager,\n"
        "**Strong Matches**\n"
        "I would highlight my Python experience.\n"
    )

    sections = parse_ai_response(response)

    assert "Dear Hiring Manager," in sections["Tailored Cover Letter"]
    assert "I would highlight my Python experience." in sections["Strong Matches"]


def test_bare_prose_section_name_is_still_not_a_heading():
    """
    The original prose-collision fix must survive: a bare name with no
    marker stays content.
    """
    response = (
        "**Tailored Cover Letter**\n"
        "Dear Hiring Manager,\n"
        "Strong Matches\n"
        "This is still cover letter content.\n"
    )

    sections = parse_ai_response(response)

    assert "Strong Matches" in sections["Tailored Cover Letter"]
    assert sections["Strong Matches"] == ""


# ---------------------------------------------------------------------------
# Existing behaviour is preserved
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "bad_input",
    [None, 42, [], {}],
)
def test_non_string_input_still_returns_empty_sections(bad_input):
    result = parse_ai_response(bad_input)

    assert all(not v for v in result.values())


def test_empty_string_still_returns_empty_sections():
    assert all(not v for v in parse_ai_response("").values())


def test_hash_heading_still_supported():
    response = "## Strong Matches\nPython, SQL\n"

    assert "Python, SQL" in parse_ai_response(response)["Strong Matches"]


def test_content_before_first_heading_is_still_ignored():
    response = "Here is my analysis:\n## Strong Matches\nPython\n"

    sections = parse_ai_response(response)

    for value in sections.values():
        assert "Here is my analysis" not in value


def test_parser_is_deterministic(real_raw: str):
    assert parse_ai_response(real_raw) == parse_ai_response(real_raw)
