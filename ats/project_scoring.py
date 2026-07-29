from ats.models import Project

from ats.normalization import normalize_text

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

def match_project_descriptions(
    projects: list[Project],
    required_skills: set[str],
) -> set[str]:
    """
    Find required skills mentioned in project descriptions.
    """

    matched = set()

    for project in projects:

        description = normalize_text(
            project.description
        )

        for skill in required_skills:

            if skill in description:
                matched.add(skill)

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


    technology_matches = match_project_technologies(
        projects,
        required_skills,
    )

    description_matches = match_project_descriptions(
        projects,
        required_skills,
    )

    matched = (
        technology_matches
        |
        description_matches
    )


    score = (
        len(matched)
        /
        len(required_skills)
    ) * 10


    return round(score)