from ats.improvement.experience_improvements import (
    generate_experience_improvements,
)

from ats.models import ATSResult


def test_sufficient_experience_returns_no_improvements():

    result = ATSResult(
        experience_years=5,
        required_experience_years=3,
    )

    improvements = generate_experience_improvements(result)

    assert improvements == []

def test_missing_experience_generates_improvement():

    result = ATSResult(
        experience_years=2,
        required_experience_years=5,
    )

    improvements = generate_experience_improvements(result)

    assert len(improvements) == 1

    improvement = improvements[0]

    assert improvement.category == "Experience"

    assert improvement.priority == "High"

def test_no_experience_required_returns_empty_list():

    result = ATSResult(
        experience_years=0,
        required_experience_years=0,
    )

    improvements = generate_experience_improvements(result)

    assert improvements == []

def test_unknown_required_experience_years_returns_empty_list():

    result = ATSResult(
        experience_years=3,
        required_experience_years=None,
    )

    improvements = generate_experience_improvements(result)

    assert improvements == []
