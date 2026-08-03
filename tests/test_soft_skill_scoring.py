from ats.models import SkillMatch
from ats.soft_skill_scoring import (
    match_soft_skills,
    score_soft_skills,
)


def test_full_match():
    match = match_soft_skills(
        {"communication", "leadership"},
        {"communication", "leadership"},
    )

    assert match.matched == {
        "communication",
        "leadership",
    }

    assert match.missing == set()
    assert score_soft_skills(match) == 10


def test_partial_match():
    match = match_soft_skills(
        {"communication"},
        {"communication", "leadership"},
    )

    assert match.matched == {"communication"}
    assert match.missing == {"leadership"}
    assert score_soft_skills(match) == 5


def test_no_match():
    match = match_soft_skills(
        {"teamwork"},
        {"communication", "leadership"},
    )

    assert match.matched == set()
    assert match.missing == {
        "communication",
        "leadership",
    }

    assert score_soft_skills(match) == 0


def test_empty_requirements():
    match = match_soft_skills(
        {"communication"},
        set(),
    )

    assert match.score == 0
    assert score_soft_skills(match) == 0