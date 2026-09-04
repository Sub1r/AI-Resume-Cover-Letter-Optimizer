from ats.recommendation_engine import (
    FormattingFinding,
    RecommendationContext,
    RecommendationFinding,
    RecommendationGenerator,
    RecommendationTemplate,
    SkillFinding,
)


def test_generator_ignores_unknown_finding():
    generator = RecommendationGenerator()

    recommendations = generator.generate([RecommendationFinding()])

    assert recommendations == []


def test_generator_ignores_unsupported_formatting_issue():
    generator = RecommendationGenerator()

    recommendations = generator.generate(
        [FormattingFinding(issue_type="unknown_issue")]
    )

    assert recommendations == []


def test_recommendation_template_renders_context_values():
    template = RecommendationTemplate(
        key="test.context",
        category="test",
        title="Context test",
        message="Experience: {years} years",
    )
    context = RecommendationContext(attributes={"years": "3"})

    assert template.render(context) == "Experience: 3 years"


def test_generator_preserves_template_actions():
    generator = RecommendationGenerator()

    recommendations = generator.generate([SkillFinding(skill="SQL")])

    assert len(recommendations) == 1
    assert recommendations[0].actions
