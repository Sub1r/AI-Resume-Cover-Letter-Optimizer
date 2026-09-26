"""
Regression tests for the four targeted correctness fixes:

1. extract_required_years() – en-dash / hyphen ranges, plain patterns.
2. calculate_experience_years() – "Present" uses the current calendar year.
3. SKILL_TO_CATEGORY – "git" maps to exactly one category ("developer tools").
4. parse_ai_response() – bare prose matching a section name does not start a
   new section; only '#'-prefixed lines are treated as headings.
"""

import datetime
from unittest.mock import patch

import pytest

from ats.experience import (
    calculate_experience_years,
    extract_required_years,
)
from ats.models import Experience
from ats.skill_categorizer import SKILL_TO_CATEGORY, categorize_skills
from response_parser import parse_ai_response


# ---------------------------------------------------------------------------
# Fix 1 – extract_required_years() range and plain patterns
# ---------------------------------------------------------------------------

class TestExtractRequiredYears:

    def test_hyphen_range_returns_lower_bound(self):
        """'1-3 years' → 1 (lower bound, ASCII hyphen)."""
        assert extract_required_years("1-3 years of experience") == 1

    def test_en_dash_range_returns_lower_bound(self):
        """'1–3 years' → 1 (lower bound, Unicode en-dash U+2013)."""
        assert extract_required_years("1\u20133 years of experience") == 1

    def test_em_dash_range_returns_lower_bound(self):
        """'1—3 years' → 1 (lower bound, Unicode em-dash U+2014)."""
        assert extract_required_years("1\u20143 years of experience") == 1

    def test_plain_plus_pattern(self):
        """'3+ years' → 3."""
        assert extract_required_years("3+ years of Python experience") == 3

    def test_plain_without_plus(self):
        """'5 years' → 5."""
        assert extract_required_years("requires 5 years of experience") == 5

    def test_minimum_keyword(self):
        """'minimum 4 years' → 4."""
        assert extract_required_years("minimum 4 years of experience") == 4

    def test_at_least_keyword(self):
        """'at least 2 years' → 2."""
        assert extract_required_years("at least 2 years required") == 2

    def test_range_higher_number_not_returned(self):
        """For '2-5 years' the upper bound (5) must NOT be returned."""
        result = extract_required_years("2-5 years")
        assert result == 2
        assert result != 5

    def test_no_experience_mention_returns_none(self):
        """Job description with no experience mention → None."""
        assert extract_required_years("We are looking for a Python developer.") is None

    def test_range_in_sentence_context(self):
        """Range embedded in a full sentence."""
        jd = "Candidates should have 3\u20135 years of relevant industry experience."
        assert extract_required_years(jd) == 3


# ---------------------------------------------------------------------------
# Fix 2 – calculate_experience_years() uses current calendar year for "Present"
#
# All tests in this class mock datetime.date.today() to return 2030-01-01.
# This ensures the tests are independent of the real system clock AND that
# they would fail against the old hardcoded `end = 2026` implementation
# (2030 - start ≠ 2026 - start for any non-trivial start year).
# ---------------------------------------------------------------------------

MOCK_TODAY = datetime.date(2030, 1, 1)


class TestCalculateExperienceYearsPresent:

    def test_present_uses_current_year(self):
        """End date 'Present' should use today's year (mocked to 2030), not 2026."""
        with patch("ats.experience.datetime") as mock_dt:
            mock_dt.date.today.return_value = MOCK_TODAY
            experiences = [
                Experience(
                    company="Acme Corp",
                    role="Engineer",
                    start_date="2027",
                    end_date="Present",
                )
            ]
            # 2030 - 2027 = 3; with hardcoded 2026 this would be max(2026-2027,0) = 0
            assert calculate_experience_years(experiences) == 3

    def test_present_case_insensitive(self):
        """'present' (lowercase) must be treated identically to 'Present'."""
        with patch("ats.experience.datetime") as mock_dt:
            mock_dt.date.today.return_value = MOCK_TODAY
            experiences = [
                Experience(
                    company="Acme Corp",
                    role="Engineer",
                    start_date="2028",
                    end_date="present",
                )
            ]
            # 2030 - 2028 = 2
            assert calculate_experience_years(experiences) == 2

    def test_fixed_end_date_unaffected(self):
        """A fixed end year must be calculated correctly regardless of mocked today."""
        with patch("ats.experience.datetime") as mock_dt:
            mock_dt.date.today.return_value = MOCK_TODAY
            experiences = [
                Experience(
                    company="Acme Corp",
                    role="Engineer",
                    start_date="2020",
                    end_date="2023",
                )
            ]
            assert calculate_experience_years(experiences) == 3

    def test_present_result_not_hardcoded_2026(self):
        """
        The calculation must use today().year, not the literal 2026.

        With mocked year = 2030 and start = 2027, the expected result is 3.
        The old hardcoded implementation would return max(2026-2027, 0) = 0,
        so this test would fail against the old code.
        """
        with patch("ats.experience.datetime") as mock_dt:
            mock_dt.date.today.return_value = MOCK_TODAY
            experiences = [
                Experience(
                    company="Acme Corp",
                    role="Engineer",
                    start_date="2027",
                    end_date="Present",
                )
            ]
            assert calculate_experience_years(experiences) == 2030 - 2027
            assert calculate_experience_years(experiences) != 2026 - 2027


# ---------------------------------------------------------------------------
# Fix 3 – "git" has exactly one category in SKILL_TO_CATEGORY
# ---------------------------------------------------------------------------

class TestGitCategoryMapping:

    def test_git_maps_to_developer_tools(self):
        """'git' must map to 'developer tools', not 'tools'."""
        assert SKILL_TO_CATEGORY["git"] == "developer tools"

    def test_git_key_not_duplicated(self):
        """
        Verify there is no silent overwrite: iterating the dict items should
        produce exactly one entry for 'git'.
        """
        git_entries = [(k, v) for k, v in SKILL_TO_CATEGORY.items() if k == "git"]
        assert len(git_entries) == 1

    def test_categorize_skills_git_returns_developer_tools(self):
        """categorize_skills({'git'}) must return the developer tools bucket."""
        result = categorize_skills({"git"})
        assert result == {"developer tools": {"git"}}

    def test_categorize_skills_git_not_in_tools_bucket(self):
        """The 'tools' bucket must not contain 'git'."""
        result = categorize_skills({"git"})
        assert "tools" not in result


# ---------------------------------------------------------------------------
# Fix 4 – parse_ai_response() prose collision fix
# ---------------------------------------------------------------------------

class TestParseAiResponseSectionCollision:

    def test_bare_section_name_in_body_does_not_start_new_section(self):
        """
        A line that is exactly a known section name but has no '#' prefix
        must be treated as body content, not a new section heading.
        """
        response = (
            "## Tailored Cover Letter\n"
            "Dear Hiring Manager,\n"
            "Strong Matches\n"          # bare prose — must NOT start a new section
            "This is still cover letter content.\n"
        )
        sections = parse_ai_response(response)

        # The bare "Strong Matches" line must be part of the cover letter body.
        assert "Strong Matches" in sections["Tailored Cover Letter"]

        # The "Strong Matches" section itself must remain empty (never triggered).
        assert sections["Strong Matches"] == ""

    def test_hash_prefixed_heading_starts_new_section(self):
        """A line starting with '#' followed by a known name must start a section."""
        response = (
            "## Strong Matches\n"
            "Python, FastAPI\n"
        )
        sections = parse_ai_response(response)
        assert "Python, FastAPI" in sections["Strong Matches"]

    def test_single_hash_heading_recognised(self):
        """'# Strong Matches' (single hash) must also be recognised."""
        response = "# Strong Matches\nReact, TypeScript\n"
        sections = parse_ai_response(response)
        assert "React, TypeScript" in sections["Strong Matches"]

    def test_match_score_alias_still_works(self):
        """Legacy '## Match Score' heading must still map to 'ATS Score Explanation'."""
        response = "## Match Score\nYour score is 72/100.\n"
        sections = parse_ai_response(response)
        assert "Your score is 72/100." in sections["ATS Score Explanation"]
        assert sections["Strong Matches"] == ""

    def test_non_string_input_returns_empty_sections(self):
        """None / non-string input must return all sections as empty strings."""
        for bad_input in (None, 42, [], {}):
            result = parse_ai_response(bad_input)
            assert all(v == "" for v in result.values()), (
                f"Expected all empty for input {bad_input!r}, got {result}"
            )

    def test_empty_string_returns_empty_sections(self):
        """An empty string must not raise and must return all sections empty."""
        result = parse_ai_response("")
        assert all(v == "" for v in result.values())

    def test_full_valid_response_populates_all_sections(self):
        """A well-formed six-section response must populate every section."""
        response = "\n".join([
            "## ATS Score Explanation",
            "Score details here.",
            "## Strong Matches",
            "Python, SQL",
            "## Missing Skills or Keywords",
            "Docker",
            "## Resume Improvement Suggestions",
            "Add Docker.",
            "## Tailored Cover Letter",
            "Dear Hiring Manager,",
            "## Interview Preparation Questions",
            "Tell me about yourself.",
        ])
        sections = parse_ai_response(response)
        for key, value in sections.items():
            assert value.strip() != "", f"Section '{key}' was unexpectedly empty"

    def test_content_before_first_heading_is_ignored(self):
        """Preamble before the first '#' heading must not corrupt any section."""
        response = (
            "Here is my analysis:\n"
            "## Strong Matches\n"
            "Python\n"
        )
        sections = parse_ai_response(response)
        assert "Python" in sections["Strong Matches"]
        # The preamble must not appear in any section.
        for value in sections.values():
            assert "Here is my analysis" not in value
