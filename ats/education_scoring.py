from ats.models import Education
from ats.normalization import normalize_text


def match_education(
    education: list[Education],
    required_terms: set[str],
) -> set[str]:
    """
    Find education terms matching job requirements.
    """

    matched = set()

    for item in education:

        text = normalize_text(
            f"{item.degree} {item.field}"
        )

        for term in required_terms:

            if normalize_text(term) in text:
                matched.add(term)

    return matched


def score_education(
    education: list[Education],
    required_terms: set[str],
) -> int:
    """
    Calculate education score.

    Maximum: 5 points.
    """

    if not education or not required_terms:
        return 0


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