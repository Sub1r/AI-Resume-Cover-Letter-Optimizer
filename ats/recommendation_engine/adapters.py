"""Adapters that translate ATS findings into recommendation-engine input."""

from ats.models import ATSResult, Resume, SkillMatch

from .findings import ExperienceGapFinding, MissingEducationFinding, SkillFinding


def adapt_skill_match(skill_match: SkillMatch) -> list[SkillFinding]:
    """Translate missing ATS skills into neutral generator findings."""

    return [
        SkillFinding(skill=skill)
        for skill in sorted(skill_match.missing)
    ]


def adapt_experience_gap(result: ATSResult) -> ExperienceGapFinding:
    """Translate ATS experience values into a factual experience-gap finding."""

    return ExperienceGapFinding(
        candidate_years=result.experience_years,
        required_years=result.required_experience_years,
    )


def adapt_missing_education(resume: Resume) -> MissingEducationFinding:
    """Translate a missing education section into a neutral finding."""

    return MissingEducationFinding()
