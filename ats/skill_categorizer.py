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