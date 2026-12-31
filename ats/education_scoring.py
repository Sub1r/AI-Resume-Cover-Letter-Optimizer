import re

from ats.models import Education
from ats.normalization import normalize_text


def _contains_term(term: str, normalized_text: str) -> bool:
    normalized_term = normalize_text(term)
    if not normalized_term:
        return False

    pattern = rf"(?<![\w+#]){re.escape(normalized_term)}(?![\w+#])"
    return re.search(pattern, normalized_text) is not None


def match_education(
    education: list[Education],
    required_terms: set[str],
) -> set[str]:
    """
    Find education terms matching job requirements using boundary-safe
    matching on normalized text.
    """

    matched = set()

    for item in education:

        text = normalize_text(
            f"{item.degree} {item.field}"
        )

        for term in required_terms:

            if _contains_term(term, text):
                matched.add(term)

    return matched


def score_education(
    education: list[Education],
    required_terms: set[str] | None,
) -> int:
    """
    Calculate education score.

    Maximum: 5 points.

    When the job description specifies education requirements, score
    proportionally against those terms.  When no explicit education
    requirements are listed, award full credit (5) if the candidate
    provides a valid education entry and 0 otherwise.
    """

    if not education:
        return 0

    if not required_terms:
        return 5

    matched = match_education(
        education,
        required_terms,
    )

    score = (
        len(matched)
        /
        len(required_terms)
    ) * 5

    return round(score)