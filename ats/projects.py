from ats.models import Project

from ats.parser_helpers import (
    extract_items_from_line,
)

def extract_project_technologies(line: str) -> set[str]:
    """
    Extract technologies from a project technology line.

    Example:
        Technologies: Python, Streamlit, Ollama
    """

    if ":" not in line:
        return set()

    label, values = line.split(":", 1)

    if "technolog" not in label.lower():
        return set()

    return extract_items_from_line(values)

def extract_projects(resume_text: str) -> list[Project]:
    """
    Extract projects from a resume projects section.
    """

    projects = []

    lines = [
        line.strip()
        for line in resume_text.splitlines()
        if line.strip()
    ]

    in_projects = False
    current_project = None
    description_lines = []

    for line in lines:

        if line.lower() == "projects":
            in_projects = True
            continue

        if not in_projects:
            continue

        technologies = extract_project_technologies(line)

        if technologies and current_project:
            current_project.technologies.update(
                technologies
            )
            continue


        if current_project is None:

            current_project = Project(
                name=line
            )

            continue


        description_lines.append(line)

        if current_project:

            current_project.description = (
                " ".join(description_lines)
            )

    if current_project:

        projects.append(current_project)

    return projects