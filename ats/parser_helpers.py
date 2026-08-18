import re

from ats.normalization import normalize_text
from ats.parser_constants import (
    CATEGORY_LABELS,
    CONNECTOR_WORDS,
)

# Lowest-level helpers

def normalize_delimiters(text: str) -> str:
    """
    Convert all common separators into commas.
    """

    separators = [
        ";",
        "|",
        "•",
        "·",
    ]

    for sep in separators:
        text = text.replace(sep, ",")

    # Only treat slashes surrounded by spaces as separators.
    text = re.sub(r"\s+/\s+", ",", text)

    text = re.sub(r"\band\b", ",", text)
    text = re.sub(r"\bor\b", ",", text)

    return text

def clean_item(item: str) -> str:

    item = item.strip()

    # Remove common bullet characters
    item = re.sub(r"^[•\-\*]+\s*", "", item)

    item = normalize_text(item)

    words = []

    for word in item.split():

        if word in CONNECTOR_WORDS:
            continue

        words.append(word)

    cleaned = " ".join(words)

    if cleaned in CATEGORY_LABELS:
        return ""

    return cleaned

def tokenize_line(line: str) -> list[str]:
    """
    Split a line into raw tokens using the supported delimiters.

    This function does NOT clean or normalize the tokens.
    It only separates them.
    """

    normalized = normalize_delimiters(line)

    return [
        token.strip()
        for token in normalized.split(",")
        if token.strip()
    ]

# Mid-level helpers

def detect_section_header(
    line: str,
    section_headers: dict[str, str],
) -> str | None:
    """
    Detect whether a line is a known section header.

    Returns the normalized section name (e.g. "skills",
    "required", "preferred") or None.
    """

    normalized = normalize_text(line)

    # Remove common markdown prefixes
    normalized = normalized.lstrip("#").strip()

    # Remove trailing colon
    normalized = normalized.rstrip(":").strip()

    return section_headers.get(normalized)

def extract_items_from_line(line: str) -> set[str]:
    """
    Extract individual skills from one JD line.
    """

    parts = tokenize_line(line)

    results = set()

    for part in parts:

        cleaned = clean_item(part)

        if len(cleaned) < 2:
            continue

        results.add(cleaned)

    return results

# High-level helper

def extract_skill_categories(line: str) -> dict[str, set[str]]:
    """
    Extract categorized skills from a resume line.

    Example:
        Languages: Python, Java
        Frameworks: FastAPI, Django
    """

    results: dict[str, set[str]] = {}

    if ":" not in line:
        return results

    category_text, skills_text = line.split(":", 1)

    category = normalize_text(category_text)

    if category not in CATEGORY_LABELS:
        return results

    skills = extract_items_from_line(skills_text)

    if skills:
        results[category] = skills

    return results


EXPERIENCE_PATTERN = re.compile(
    r"\b\d+\+?\s*(?:years?|yrs?)\b",
    re.IGNORECASE,
)


def is_experience_requirement(text: str) -> bool:
    """
    Return True if a line describes an experience requirement
    rather than a technical skill.
    """
    return bool(EXPERIENCE_PATTERN.search(text))