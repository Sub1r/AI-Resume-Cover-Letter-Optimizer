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
    Extract known soft skills from text.

    Returns
    -------
    set[str]
        Normalized soft skills.
    """

    normalized = normalize_text(text)

    found = {
        skill
        for skill in SOFT_SKILLS
        if normalize_text(skill) in normalized
    }

    return found