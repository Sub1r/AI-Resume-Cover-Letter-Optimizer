"""Templates for soft-skill evidence findings."""

from ..models import RecommendationTemplate


COLLABORATION_TEMPLATE = RecommendationTemplate(
    key="soft_skill.collaboration",
    category="soft_skills",
    title="Demonstrate collaboration with evidence",
    message=(
        "Rather than listing collaboration as an unsupported trait, add a factual "
        "experience bullet showing how you worked with a team, stakeholder, or partner "
        "and what outcome resulted. This provides stronger evidence for both ATS and "
        "human reviewers."
    ),
)
