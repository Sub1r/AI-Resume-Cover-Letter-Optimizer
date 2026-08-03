from collections.abc import Iterable

# Temporary mapping.
# We'll expand this gradually.
SKILL_TO_CATEGORY = {
    # Programming Languages
    "python": "programming languages",
    "sql": "programming languages",

    # Machine Learning
    "numpy": "machine learning",
    "pandas": "machine learning",
    "scikit learn": "machine learning",

    # NLP
    "nlp": "natural language processing",
    "text classification": "natural language processing",
    "keyword extraction": "natural language processing",

    # Frameworks
    "streamlit": "frameworks",

    # Developer Tools
    "git": "developer tools",
    "github": "developer tools",

    # AI
    "ollama": "ai",
    "llama 3.2": "ai",
    "prompt engineering": "ai",

    # Frameworks
    "fastapi": "frameworks",
    "django": "frameworks",
    "flask": "frameworks",

    # Database
    "postgresql": "database",
    "mysql": "database",

    # Cloud
    "aws": "cloud",
    "azure": "cloud",
    "gcp": "cloud",

    # DevOps
    "docker": "devops",
    "kubernetes": "devops",
    "ci/cd": "devops",

    # Tools
    "linux": "tools",
    "git": "tools",

    # Web
    "javascript": "programming languages",
    "typescript": "programming languages",
}


def categorize_skills(
    skills: Iterable[str],
) -> dict[str, set[str]]:
    """
    Group a collection of skills into categories.

    Unknown skills are ignored.
    """

    categories: dict[str, set[str]] = {}

    for skill in skills:

        category = SKILL_TO_CATEGORY.get(skill)

        if category is None:
            continue

        categories.setdefault(category, set()).add(skill)

    return categories