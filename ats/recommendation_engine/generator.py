"""Minimal orchestration for a future recommendation-engine integration.

The generator accepts neutral finding mappings, looks up wording, and returns
structured recommendation objects. It does not call the ATS or rewrite engine.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from .models import Recommendation, RecommendationContext, RecommendationTemplate
from .rules import (
    get_certification_template,
    get_education_template,
    get_experience_template,
    get_formatting_template,
    get_skill_template,
    get_soft_skill_template,
)


class RecommendationGenerator:
    """Build recommendations from normalized future ATS findings.

    Finding mappings are deliberately used until the ATS exposes a stable
    integration contract. This class does not integrate with that contract yet.
    """

    def generate(self, findings: Sequence[Mapping[str, Any]]) -> list[Recommendation]:
        """Create recommendations for recognized finding categories only."""

        recommendations: list[Recommendation] = []
        for finding in findings:
            template = self._find_template(finding)
            if template is not None:
                recommendations.append(self._build_recommendation(template, finding))
        return recommendations

    def _find_template(self, finding: Mapping[str, Any]) -> RecommendationTemplate | None:
        category = str(finding.get("category", "")).strip().casefold()
        if category == "skill":
            return get_skill_template(str(finding.get("skill", "")))
        if category == "experience_gap":
            return get_experience_template()
        if category == "missing_degree":
            return get_education_template()
        if category == "missing_certification":
            return get_certification_template()
        if category == "formatting":
            return get_formatting_template()
        if category == "soft_skill":
            return get_soft_skill_template()
        return None

    @staticmethod
    def _build_recommendation(
        template: RecommendationTemplate, finding: Mapping[str, Any]
    ) -> Recommendation:
        context = RecommendationContext(
            attributes={key: str(value) for key, value in finding.items() if value is not None}
        )
        return Recommendation(
            template_key=template.key,
            category=template.category,
            title=template.title,
            content=template.render(context),
            actions=template.actions,
        )
