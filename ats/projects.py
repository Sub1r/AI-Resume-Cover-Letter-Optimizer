from ats.models import Project
from ats.parser_constants import RESUME_SECTION_HEADERS
from ats.parser_helpers import (
    detect_section_header,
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

def looks_like_project_title(line: str) -> bool:
    """
    Basic heuristic to detect project titles.
    """

    if line.endswith(":"):
        return False

    lower_line = line.lower()

    ignored_labels = {
        "technologies",
        "technology",
        "tech stack",
        "tools",
        "languages",
    }

    if lower_line in ignored_labels:
        return False

    description_words = {
        "built",
        "created",
        "developed",
        "implemented",
        "using",
        "designed",
        "integrated",
    }

    words = lower_line.split()

    if any(word in description_words for word in words):
        return False


    # Comma-separated lines are usually skills/technologies
    if "," in line:
        return False


    return 1 <= len(words) <= 5

def extract_projects(resume_text: str) -> list[Project]:
    """
    Extract multiple projects from a resume projects section.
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
    reading_technologies = False

    def save_current_project():

        nonlocal current_project
        nonlocal description_lines
        nonlocal reading_technologies

        if current_project:

            current_project.description = (
                " ".join(description_lines)
            )

            projects.append(current_project)

        current_project = None
        description_lines = []
        reading_technologies = False

    for line in lines:

        section = detect_section_header(line, RESUME_SECTION_HEADERS)

        if section == "projects":
            if in_projects:
                save_current_project()
            in_projects = True
            continue

        if not in_projects:
            continue

        if section:
            save_current_project()
            break


        technologies = extract_project_technologies(line)

        if technologies and current_project:

            current_project.technologies.update(
                technologies
            )

            reading_technologies = False

            continue


        if (
            current_project
            and line.lower().rstrip(":") == "technologies"
        ):

            reading_technologies = True
            continue


        if reading_technologies and current_project:

            if looks_like_project_title(line):

                reading_technologies = False

            else:

                current_project.technologies.update(
                    extract_items_from_line(line)
                )

                continue


        # Detect a new project name
        if (
            current_project
            and looks_like_project_title(line)
        ):

            save_current_project()

            current_project = Project(
                name=line
            )

            continue


        if current_project is None:

            current_project = Project(
                name=line
            )

            continue


        description_lines.append(line)


    save_current_project()

    return projects