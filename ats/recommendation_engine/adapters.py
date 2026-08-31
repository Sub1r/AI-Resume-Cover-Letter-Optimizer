"""Adapters that translate ATS findings into recommendation-engine input."""

from ats.models import SkillMatch

from .findings import SkillFinding


def adapt_skill_match(skill_match: SkillMatch) -> list[SkillFinding]:
    """Translate missing ATS skills into neutral generator findings."""

    return [
        SkillFinding(skill=skill)
        for skill in sorted(skill_match.missing)
    ]
