from ats.models import Project

from ats.project_scoring import score_projects


def test_project_scores_using_technologies():

    projects = [
        Project(
            name="AI App",
            description="",
            technologies={
                "python",
                "streamlit",
            },
        )
    ]

    required_skills = {
        "python",
        "streamlit",
        "fastapi",
    }


    score = score_projects(
        projects,
        required_skills,
    )


    assert score == 7



def test_project_scores_using_description():

    projects = [
        Project(
            name="NLP Project",
            description="Built an NLP application",
            technologies={
                "python",
            },
        )
    ]

    required_skills = {
        "python",
        "nlp",
    }


    score = score_projects(
        projects,
        required_skills,
    )


    assert score == 10



def test_empty_projects_return_zero():

    score = score_projects(
        [],
        {"python"},
    )


    assert score == 0