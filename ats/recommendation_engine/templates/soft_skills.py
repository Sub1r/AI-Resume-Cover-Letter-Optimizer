"""Templates for soft-skill evidence findings."""

from ..models import RecommendationTemplate


SOFT_SKILL_EVIDENCE_TEMPLATE = RecommendationTemplate(
    key="soft_skill.evidence",
    category="soft_skills",
    title="Demonstrate soft skills with evidence",
    message=(
        "Rather than listing soft skills as unsupported traits, add factual experience "
        "bullets that show relevant responsibilities, collaboration, or outcomes. This "
        "provides stronger evidence for both ATS and human reviewers."
    ),
)
