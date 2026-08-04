from ats.improvement.project_improvements import (
    generate_project_improvements,
)
from ats.models import Resume
from ats.models import Resume, Project
from ats.models import (
    Resume,
    Project,
)

def test_no_projects_generates_improvement():
    resume = Resume()

    improvements = generate_project_improvements(resume)

    assert len(improvements) == 1

    improvement = improvements[0]

    assert improvement.category == "Projects"
    assert improvement.priority == "High"
    assert "project" in improvement.issue.lower()

def test_projects_present_returns_empty_list():
    resume = Resume(
        projects=[
            Project(
                name="ATS Analyzer",
                description="Built with Python",
            )
        ]
    )

    improvements = generate_project_improvements(resume)

    assert improvements == []

def test_blank_projects_generate_improvement():

    resume = Resume(
        projects=[
            Project(
                name="",
                description="",
            )
        ]
    )

    improvements = generate_project_improvements(resume)

    assert len(improvements) == 1