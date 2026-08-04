from ats.improvement.improvement_engine import (
    generate_improvement_report,
)

from ats.improvement.improvement_context import (
    ImprovementContext,
)

from ats.models import (
    ATSResult,
    Certification,
    Education,
    Project,
    Resume,
    SkillMatch,
)


def make_complete_resume() -> Resume:
    return Resume(
        projects=[
            Project(
                name="ATS Analyzer",
                description="Built with Python",
            )
        ],
        education=[
            Education(
                degree="B.Sc Computer Science",
                institution="XYZ University",
            )
        ],
        certifications=[
            Certification(
                name="AWS Certified Cloud Practitioner",
                issuer="Amazon",
            )
        ],
    )


def test_empty_skill_match_returns_empty_report():
    result = ATSResult()
    resume = make_complete_resume()

    skill_match = SkillMatch(
        matched={"python"},
        missing=set(),
    )

    context = ImprovementContext(
    resume=resume,
    ats_result=result,
    skill_match=skill_match,
    )

    report = generate_improvement_report(
        context,
    )

    assert report.improvements == []


def test_missing_skills_are_added_to_report():
    result = ATSResult()
    resume = make_complete_resume()

    skill_match = SkillMatch(
        matched={"python"},
        missing={"docker"},
    )

    context = ImprovementContext(
    resume=resume,
    ats_result=result,
    skill_match=skill_match,
    )

    report = generate_improvement_report(
        context,
    )

    assert len(report.improvements) == 1
    assert report.improvements[0].category == "Skills"