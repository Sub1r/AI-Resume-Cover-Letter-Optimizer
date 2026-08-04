from dataclasses import dataclass

from ats.models import (
    ATSResult,
    FormattingMetrics,
    Resume,
    SkillMatch,
)


@dataclass(frozen=True)
class ImprovementContext:
    """
    Shared context consumed by the Resume Improvement Engine.
    """

    resume: Resume
    ats_result: ATSResult
    skill_match: SkillMatch

    formatting_metrics: FormattingMetrics | None = None