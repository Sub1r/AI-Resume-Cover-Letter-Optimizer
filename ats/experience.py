from __future__ import annotations

import re

from ats.models import Experience


def extract_required_years(job_description: str) -> int | None:
    """
    Extract the minimum required years of experience from a job description.
    """

    patterns = [
        r"(\d+)\+?\s+years",
        r"minimum\s+(\d+)\s+years",
        r"at least\s+(\d+)\s+years",
    ]

    text = job_description.lower()

    for pattern in patterns:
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

        match = year_pattern.search(line)

        if match and index >= 2:

            experiences.append(
                Experience(
                    company=lines[index - 2],
                    role=lines[index - 1],
                    start_date=match.group(1),
                    end_date=match.group(2),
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
    from structured experience entries.
    """

    total_years = 0

    for experience in experiences:

        try:
            start = int(experience.start_date)

            if experience.end_date.lower() == "present":
                end = 2026
            else:
                end = int(experience.end_date)

            total_years += max(end - start, 0)

        except ValueError:
            continue

    return total_years