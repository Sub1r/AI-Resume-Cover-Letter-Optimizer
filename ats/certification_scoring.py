from ats.models import Certification


def score_certifications(
    certifications: list[Certification],
    required_skills: set[str],
) -> int:
    """
    Calculate certification relevance score.

    Maximum score: 5 points.
    """

    if not certifications or not required_skills:
        return 0

    matched = 0

    for certification in certifications:
        certification_name = certification.name.lower()

        for skill in required_skills:
            if skill in certification_name:
                matched += 1

    score = (matched / len(required_skills)) * 5

    return min(round(score), 5)