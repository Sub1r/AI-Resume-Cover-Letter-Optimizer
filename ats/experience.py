from __future__ import annotations

import datetime
import re

from ats.models import Experience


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

def parse_date_range(line: str) -> tuple[str, str] | None:
    """
    Extract start and end dates from experience lines.

    Supports:
    2022 - 2025
    Jan 2022 - Present
    2021-2024
    """

    pattern = re.compile(
        r"((?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+)?"
        r"((?:19|20)\d{2})"
        r"\s*[-–]\s*"
        r"((?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+)?"
        r"((?:19|20)\d{2}|present)",
        re.IGNORECASE,
    )

    match = pattern.search(line)

    if not match:
        return None

    start_year = match.group(2)
    end_year = match.group(4)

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

    year_pattern = re.compile(
        r"(20\d{2})\s*[-–]\s*(20\d{2}|present)",
        re.IGNORECASE,
    )

    for index, line in enumerate(lines):

        date_range = parse_date_range(line)

        if date_range and index >= 2:

            start_date, end_date = date_range

            experiences.append(
                Experience(
                    company=lines[index - 2],
                    role=lines[index - 1],
                    start_date=start_date,
                    end_date=end_date,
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

def calculate_experience_years(
    experiences: list[Experience],
) -> int:
    """
    Calculate total years of experience
    from structured experience entries, merging overlapping year ranges.
    """

    current_year = datetime.date.today().year
    intervals: list[tuple[int, int]] = []

    for experience in experiences:

        try:
            start = int(experience.start_date)

            if experience.end_date.lower() == "present":
                end = current_year
            else:
                end = int(experience.end_date)

            if end > start:
                intervals.append((start, end))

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

    return sum(end - start for start, end in merged)