from ats.models import SkillMatch
from ats.recommendation_engine.adapters import adapt_skill_match
from ats.recommendation_engine.generator import RecommendationGenerator

from .improvement_models import Improvement


def generate_skill_improvements(
    skill_match: SkillMatch,
) -> list[Improvement]:

    if not skill_match.missing:
        return []

    missing = sorted(skill_match.missing)

    findings = adapt_skill_match(skill_match)
    recommendations = RecommendationGenerator().generate(findings)

    if len(recommendations) == len(findings):
        return [
            Improvement(
                category="Skills",
                title=recommendation.title,
                issue=recommendation.title,
                recommendation=recommendation.content,
                priority="High",
            )
            for recommendation in recommendations
        ]

    return _generate_legacy_skill_improvement(missing)


def _generate_legacy_skill_improvement(
    missing: list[str],
) -> list[Improvement]:
    """Preserve existing wording when at least one skill lacks a template."""

    skills = ", ".join(skill.title() for skill in missing)

    return [
        Improvement(
            category="Skills",
            title="Missing Technical Skills",
            issue=f"Your resume is missing the following skills: {skills}.",
            recommendation=(
                "Add these skills if you have practical experience "
                "using them."
            ),
            priority="High",
        )
    ]
