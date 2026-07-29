from ats.models import Project

def match_project_technologies(
    projects: list[Project],
    required_skills: set[str],
) -> set[str]:
    """
    Find technologies from projects that match
    job requirements.
    """

    matched = set()

    for project in projects:

        matched.update(
            project.technologies
            &
            required_skills
        )

    return matched

def score_projects(
    projects: list[Project],
    required_skills: set[str],
) -> int:
    """
    Calculate project relevance score.

    Maximum score: 10 points.
    """

    if not projects or not required_skills:
        return 0


    matched = match_project_technologies(
        projects,
        required_skills,
    )


    score = (
        len(matched)
        /
        len(required_skills)
    ) * 10


    return round(score)