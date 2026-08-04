from ats.improvement.improvement_context import (
    ImprovementContext,
)

from ats.models import (
    ATSResult,
    FormattingMetrics,
    Resume,
    SkillMatch,
)


def test_context_creation():
    context = ImprovementContext(
        resume=Resume(),
        ats_result=ATSResult(),
        skill_match=SkillMatch(),
    )

    assert isinstance(context.resume, Resume)
    assert isinstance(context.ats_result, ATSResult)
    assert isinstance(context.skill_match, SkillMatch)
    assert context.formatting_metrics is None


def test_context_with_formatting_metrics():
    metrics = FormattingMetrics(
        has_contact_info=True,
        section_headers_found=6,
        total_lines=40,
        empty_lines=6,
    )

    context = ImprovementContext(
        resume=Resume(),
        ats_result=ATSResult(),
        skill_match=SkillMatch(),
        formatting_metrics=metrics,
    )

    assert context.formatting_metrics == metrics