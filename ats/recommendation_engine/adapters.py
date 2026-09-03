"""Adapters that translate ATS findings into recommendation-engine input."""

from ats.models import ATSResult, Resume, SkillMatch

from .findings import (
    ExperienceGapFinding,
    FormattingFinding,
    MissingCertificationFinding,
    MissingEducationFinding,
    SkillFinding,
    SoftSkillFinding,
)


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


def adapt_missing_certification(resume: Resume) -> MissingCertificationFinding:
    """Translate a missing certification section into a neutral finding."""

    return MissingCertificationFinding()


def adapt_soft_skill_match(match: SkillMatch) -> SoftSkillFinding:
    """Translate missing ATS soft skills into a neutral finding."""

    return SoftSkillFinding(missing_skills=tuple(sorted(match.missing)))


def adapt_formatting_issue(issue_type: str) -> FormattingFinding:
    """Translate a deterministic formatting issue into a neutral finding."""

    return FormattingFinding(issue_type=issue_type)
