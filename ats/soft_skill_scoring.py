from .models import SkillMatch


def match_soft_skills(
    resume_soft_skills: set[str],
    required_soft_skills: set[str],
) -> SkillMatch:
    """
    Compare resume soft skills against the required soft skills.

    Returns a SkillMatch containing:
    - matched skills
    - missing skills
    - score (0.0–1.0)
    """

    if not required_soft_skills:
        return SkillMatch(
            matched=set(),
            missing=set(),
            score=0.0,
        )

    matched = resume_soft_skills & required_soft_skills
    missing = required_soft_skills - resume_soft_skills

    score = len(matched) / len(required_soft_skills)

    return SkillMatch(
        matched=matched,
        missing=missing,
        score=score,
    )


def score_soft_skills(match: SkillMatch) -> int:
    """
    Convert a SkillMatch into a score out of 10.
    """

    return round(match.score * 10)