"""ATS-aware templates for common technical-skill findings."""

from ..models import RecommendationTemplate


SQL_TEMPLATE = RecommendationTemplate(
    key="skill.sql",
    category="skills",
    title="Clarify SQL experience",
    message=(
        "If SQL reflects your actual experience, add it to the Skills section and "
        "support it with a concise, results-based bullet describing the database, "
        "querying, reporting, or analysis work you performed. This creates a clear "
        "ATS keyword match without overstating your background."
    ),
    actions=("Use the exact term 'SQL' where it is accurate.",),
)

DOCKER_TEMPLATE = RecommendationTemplate(
    key="skill.docker",
    category="skills",
    title="Clarify Docker experience",
    message=(
        "If you have used Docker, name it in the Skills section and connect it to a "
        "specific project bullet, such as containerizing an application, standardizing "
        "local environments, or supporting deployment. Keep the scope limited to work "
        "you can substantiate."
    ),
    actions=("Use the exact term 'Docker' where it is accurate.",),
)

CICD_TEMPLATE = RecommendationTemplate(
    key="skill.cicd",
    category="skills",
    title="Clarify CI/CD experience",
    message=(
        "If you contributed to automated build, test, or deployment workflows, add "
        "the term 'CI/CD' and identify the relevant tool or workflow in an experience "
        "bullet. Describe only your documented contribution so the keyword evidence "
        "remains credible to both ATS systems and reviewers."
    ),
    actions=("Name the CI/CD platform only when you used it directly.",),
)

SKILL_TEMPLATES: dict[str, RecommendationTemplate] = {
    "sql": SQL_TEMPLATE,
    "docker": DOCKER_TEMPLATE,
    "ci/cd": CICD_TEMPLATE,
}
