import re

from .normalization import normalize_text

SOFT_SKILLS = {
    "communication",
    "leadership",
    "teamwork",
    "problem solving",
    "critical thinking",
    "adaptability",
    "time management",
    "creativity",
    "collaboration",
    "organization",
    "analytical thinking",
    "decision making",
    "interpersonal skills",
    "work ethic",
    "attention to detail",
    "self motivated",
    "self-motivated",
    "multitasking",
    "conflict resolution",
    "presentation",
    "negotiation",
}


def extract_soft_skills(text: str) -> set[str]:
    """
    Extract known soft skills from text using word-boundary matching.

    Returns
    -------
    set[str]
        Normalized soft skills.
    """

    normalized = normalize_text(text)

    found = set()
    for skill in SOFT_SKILLS:
        norm_skill = normalize_text(skill)
        if not norm_skill:
            continue
        if re.search(rf"\b{re.escape(norm_skill)}\b", normalized):
            found.add(skill)

    return found
