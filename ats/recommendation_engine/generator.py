"""Minimal orchestration for generating recommendations from typed findings.

The generator selects wording and returns structured recommendation objects. It
does not call ATS analysis or the rewrite engine.
"""

from __future__ import annotations

from collections.abc import Sequence

from .findings import (
    ExperienceGapFinding,
    FormattingFinding,
    MissingCertificationFinding,
    MissingEducationFinding,
    RecommendationFinding,
    SkillFinding,
    SoftSkillFinding,
)
from .models import Recommendation, RecommendationTemplate
from .rules import (
    get_certification_template,
    get_education_template,
    get_experience_template,
    get_formatting_template,
    get_skill_template,
    get_soft_skill_template,
)


class RecommendationGenerator:
    """Build recommendations from normalized, typed recommendation findings."""

    def generate(self, findings: Sequence[RecommendationFinding]) -> list[Recommendation]:
        """Create recommendations for recognized finding categories only."""

        recommendations: list[Recommendation] = []
        for finding in findings:
            template = self._find_template(finding)
            if template is not None:
                recommendations.append(self._build_recommendation(template))
        return recommendations

    def _find_template(self, finding: RecommendationFinding) -> RecommendationTemplate | None:
        if isinstance(finding, SkillFinding):
            return get_skill_template(finding.skill)
        if isinstance(finding, ExperienceGapFinding):
            return get_experience_template(finding)
        if isinstance(finding, MissingEducationFinding):
            return get_education_template()
        if isinstance(finding, MissingCertificationFinding):
            return get_certification_template()
        if isinstance(finding, FormattingFinding):
            return get_formatting_template(finding)
        if isinstance(finding, SoftSkillFinding):
            return get_soft_skill_template()
        return None

    @staticmethod
    def _build_recommendation(template: RecommendationTemplate) -> Recommendation:
        return Recommendation(
            template_key=template.key,
            category=template.category,
            title=template.title,
            content=template.render(),
            actions=template.actions,
        )
