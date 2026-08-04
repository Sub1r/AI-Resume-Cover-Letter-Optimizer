from ats.models import Resume

from .improvement_models import Improvement


def generate_project_improvements(
    resume: Resume,
) -> list[Improvement]:

    valid_projects = [
        project
        for project in resume.projects
        if project.name.strip()
    ]

    if valid_projects:
        return []

    return [
        Improvement(
            category="Projects",
            title="No Projects Found",
            issue=(
                "Your resume does not include any projects."
            ),
            recommendation=(
                "Add personal, academic, or professional projects "
                "that demonstrate relevant technical skills."
            ),
            priority="High",
        )
    ]