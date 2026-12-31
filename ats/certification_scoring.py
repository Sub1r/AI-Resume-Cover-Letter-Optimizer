import re

from ats.models import Certification
from ats.normalization import normalize_text


def _contains_skill(skill: str, normalized_text: str) -> bool:
    normalized_skill = normalize_text(skill)
    if not normalized_skill:
        return False

    pattern = rf"(?<![\w+#]){re.escape(normalized_skill)}(?![\w+#])"
    return re.search(pattern, normalized_text) is not None


def score_certifications(
    certifications: list[Certification],
    required_skills: set[str],
) -> int:
    """
    Calculate certification relevance score without diluting against
    unrelated job-description technical skills.

    Maximum score: 5 points.

    - 0 relevant certifications -> 0
    - 1 relevant certification -> 5 if only 1 required skill, else 3
    - 2+ distinct relevant certifications -> 5
    """

    if not certifications or not required_skills:
        return 0

    relevant_certs = 0

    for certification in certifications:
        certification_name = normalize_text(certification.name)

        if any(
            _contains_skill(skill, certification_name)
            for skill in required_skills
        ):
            relevant_certs += 1

    if relevant_certs >= 2:
        return 5

    if relevant_certs == 1:
        return 5 if len(required_skills) == 1 else 3

    return 0