"""Adapters that translate ATS findings into recommendation-engine input."""

from ats.models import SkillMatch


def adapt_skill_match(skill_match: SkillMatch) -> list[dict[str, str]]:
    """Translate missing ATS skills into neutral generator findings."""

    return [
        {"category": "skill", "skill": skill}
        for skill in sorted(skill_match.missing)
    ]
