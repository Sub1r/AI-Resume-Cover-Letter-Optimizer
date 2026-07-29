from __future__ import annotations

import re


def extract_required_years(job_description: str) -> int | None:
    """
    Extract the minimum required years of experience from a job description.

    Examples:
        "3+ years"
        "Minimum 5 years"
        "2 years of experience"

    Returns:
        int | None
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
    Placeholder implementation.

    This will be improved later to calculate experience
    from employment history instead of simple pattern matching.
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