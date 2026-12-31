from __future__ import annotations

import datetime
import re

from ats.models import Experience
from ats.parser_constants import RESUME_SECTION_HEADERS
from ats.parser_helpers import detect_section_header


def extract_required_years(job_description: str) -> int | None:
    """
    Extract the minimum required years of experience from a job description.

    For a range such as "1–3 years" or "1-3 years", the lower bound (1) is
    returned as the required threshold.  A plain "3+ years" or "3 years"
    also returns 3.
    """

    # Normalise en-dash / em-dash to ASCII hyphen so a single set of
    # patterns can handle all common typographic variants.
    text = job_description.lower().replace("\u2013", "-").replace("\u2014", "-")

    # Range pattern: "1-3 years" → capture the lower bound (group 1).
    range_pattern = r"(\d+)\s*-\s*\d+\s+years"

    # Plain patterns: "3+ years", "minimum 3 years", "at least 3 years".
    plain_patterns = [
        r"(\d+)\+?\s+years",
        r"minimum\s+(\d+)\s+years",
        r"at least\s+(\d+)\s+years",
    ]

    # Try range first so "1-3 years" returns 1 rather than 3.
    match = re.search(range_pattern, text)
    if match:
        return int(match.group(1))

    for pattern in plain_patterns:
        match = re.search(pattern, text)
        if match:
            return int(match.group(1))

    return None


def extract_candidate_years(resume_text: str) -> int | None:
    """
    Temporary experience extraction.

    Will later be replaced with date-based calculation.
    """

    patterns = [
        r"(\d+)\+?\s+years",
        r"(\d+)\s+years of experience",
    ]

    text = resume_text.lower()

    for pattern in patterns:
        match = re.search(pattern, text)

        if match:
            return int(match.group(1))

    return None

_MONTH_MAP: dict[str, int] = {
    "jan": 1,
    "feb": 2,
    "mar": 3,
    "apr": 4,
    "may": 5,
    "jun": 6,
    "jul": 7,
    "aug": 8,
    "sep": 9,
    "oct": 10,
    "nov": 11,
    "dec": 12,
}

_DATE_RANGE_PATTERN = re.compile(
    r"((?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+)?"
    r"((?:19|20)\d{2})"
    r"\s*[-–]\s*"
    r"((?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+)?"
    r"((?:19|20)\d{2}|present)",
    re.IGNORECASE,
)

_SINGLE_MONTH_YEAR_PATTERN = re.compile(
    r"((?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*)\s+"
    r"((?:19|20)\d{2})",
    re.IGNORECASE,
)


def _parse_month_name(month_text: str | None) -> int | None:
    if not month_text:
        return None
    return _MONTH_MAP.get(month_text.strip()[:3].lower())


def parse_date_range_with_months(
    line: str,
) -> tuple[str, str, int | None, int | None] | None:
    """
    Extract start/end years and optional month numbers (1-12) from a
    date-range line.
    """
    match = _DATE_RANGE_PATTERN.search(line)
    if not match:
        return None

    start_month = _parse_month_name(match.group(1))
    start_year = match.group(2)
    end_month = _parse_month_name(match.group(3))
    end_year = match.group(4)

    return start_year, end_year, start_month, end_month


def parse_date_range(line: str) -> tuple[str, str] | None:
    """
    Extract start and end dates from experience lines.

    Supports:
    2022 - 2025
    Jan 2022 - Present
    2021-2024
    """
    parsed = parse_date_range_with_months(line)
    if not parsed:
        return None

    start_year, end_year, _start_month, _end_month = parsed
    return start_year, end_year

def extract_experiences(resume_text: str) -> list[Experience]:
    """
    Extract experience entries from resume text.

    Initial version:
    Detects simple patterns like:

    Company Name
    Role
    2022 - 2025

    Future versions will support:
    - date parsing
    - multiple jobs
    - overlapping dates
    """

    experiences = []

    lines = [
        line.strip()
        for line in resume_text.splitlines()
        if line.strip()
    ]

    has_section_headers = any(
        detect_section_header(line, RESUME_SECTION_HEADERS)
        for line in lines
    )

    if has_section_headers:
        experience_lines: list[str] = []
        in_experience = False

        for line in lines:
            section = detect_section_header(line, RESUME_SECTION_HEADERS)

            if section == "experience":
                in_experience = True
                continue

            if section:
                if in_experience:
                    break
                continue

            if in_experience:
                experience_lines.append(line)

        lines = experience_lines

    for index, line in enumerate(lines):

        date_range = parse_date_range_with_months(line)

        if date_range and index >= 2:

            start_date, end_date, start_month, end_month = date_range

            experiences.append(
                Experience(
                    company=lines[index - 2],
                    role=lines[index - 1],
                    start_date=start_date,
                    end_date=end_date,
                    start_month=start_month,
                    end_month=end_month,
                )
            )

    return experiences

def score_experience(
    candidate_years: int | None,
    required_years: int | None,
) -> int:
    """
    Score candidate experience against job requirement.

    Maximum score: 20 points.
    """

    MAX_SCORE = 20

    if candidate_years is None or required_years is None:
        return 0

    if required_years <= 0:
        return 0

    ratio = candidate_years / required_years

    if ratio >= 1:
        return MAX_SCORE

    if ratio >= 0.75:
        return 15

    if ratio >= 0.50:
        return 10

    return 5


def _parse_experience_date(
    date_text: str,
    explicit_month: int | None,
) -> tuple[int, int | None]:
    """
    Parse a start/end date string into ``(year, month_or_none)``.
    """
    if explicit_month is not None:
        return int(date_text), explicit_month

    match = _SINGLE_MONTH_YEAR_PATTERN.search(date_text)
    if match:
        return int(match.group(2)), _parse_month_name(match.group(1))

    return int(date_text), None


def calculate_experience_years(
    experiences: list[Experience],
) -> int:
    """
    Calculate total years of experience from structured experience
    entries, merging overlapping month-granularity intervals.

    Pure year-only ranges (e.g., ``2022 - 2025``) retain exact integer
    year differences (3 years).  When months are present (e.g.,
    ``Jan 2024 - Nov 2024``), intervals are calculated in months and
    rounded with >= 6 months rounding up to the next year.
    """

    today = datetime.date.today()
    current_year = today.year
    current_month = today.month
    intervals: list[tuple[int, int]] = []

    for experience in experiences:

        try:
            start_year, start_month = _parse_experience_date(
                experience.start_date,
                getattr(experience, "start_month", None),
            )

            is_present = experience.end_date.strip().lower() == "present"
            if is_present:
                end_year = current_year
                # Keep year-only "YYYY - Present" ranges exact in integer
                # years regardless of the current calendar month; use
                # current_month when a month was provided on the start date.
                end_month = current_month if start_month is not None else 1
            else:
                end_year, end_month = _parse_experience_date(
                    experience.end_date,
                    getattr(experience, "end_month", None),
                )

            start_index = start_year * 12 + ((start_month or 1) - 1)
            end_index = end_year * 12 + ((end_month or 1) - 1)

            if end_index > start_index:
                intervals.append((start_index, end_index))

        except ValueError:
            continue

    if not intervals:
        return 0

    intervals.sort()
    merged: list[list[int]] = [[intervals[0][0], intervals[0][1]]]

    for start, end in intervals[1:]:
        if start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])

    total_months = sum(end - start for start, end in merged)
    return (total_months + 6) // 12