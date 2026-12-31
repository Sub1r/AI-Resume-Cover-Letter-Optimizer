from collections.abc import Iterable
import re

from ats.normalization import normalize_text

SKILL_TO_CATEGORY: dict[str, str] = {
    # Programming Languages
    "python": "programming languages",
    "sql": "programming languages",
    "javascript": "programming languages",
    "typescript": "programming languages",
    "java": "programming languages",
    "c++": "programming languages",
    "c#": "programming languages",
    "rust": "programming languages",
    "ruby": "programming languages",
    "php": "programming languages",
    "kotlin": "programming languages",
    "swift": "programming languages",
    "bash": "programming languages",
    "golang": "programming languages",
    "html": "programming languages",
    "css": "programming languages",

    # Frameworks
    "streamlit": "frameworks",
    "fastapi": "frameworks",
    "django": "frameworks",
    "flask": "frameworks",
    "react": "frameworks",
    "next.js": "frameworks",
    "vue": "frameworks",
    "angular": "frameworks",
    "node.js": "frameworks",
    "express.js": "frameworks",
    "spring boot": "frameworks",
    "rest api": "frameworks",
    "graphql": "frameworks",
    "grpc": "frameworks",
    "microservices": "frameworks",

    # Machine Learning
    "numpy": "machine learning",
    "pandas": "machine learning",
    "scikit learn": "machine learning",
    "pytorch": "machine learning",
    "tensorflow": "machine learning",
    "keras": "machine learning",
    "xgboost": "machine learning",
    "opencv": "machine learning",

    # Natural Language Processing
    "nlp": "natural language processing",
    "text classification": "natural language processing",
    "keyword extraction": "natural language processing",
    "spacy": "natural language processing",
    "hugging face": "natural language processing",

    # AI
    "ollama": "ai",
    "llama 3.2": "ai",
    "prompt engineering": "ai",
    "langchain": "ai",
    "rag": "ai",
    "llm": "ai",

    # Database
    "postgresql": "database",
    "mysql": "database",
    "mongodb": "database",
    "redis": "database",
    "sqlite": "database",
    "oracle": "database",
    "dynamodb": "database",
    "elasticsearch": "database",

    # Data & Analytics
    "snowflake": "data & analytics",
    "bigquery": "data & analytics",
    "kafka": "data & analytics",
    "rabbitmq": "data & analytics",
    "spark": "data & analytics",
    "airflow": "data & analytics",
    "tableau": "data & analytics",
    "power bi": "data & analytics",
    "excel": "data & analytics",

    # Cloud
    "aws": "cloud",
    "azure": "cloud",
    "gcp": "cloud",

    # DevOps
    "docker": "devops",
    "kubernetes": "devops",
    "ci/cd": "devops",
    "terraform": "devops",
    "ansible": "devops",
    "jenkins": "devops",
    "github actions": "devops",
    "gitlab ci": "devops",
    "helm": "devops",
    "nginx": "devops",
    "prometheus": "devops",
    "grafana": "devops",

    # Testing
    "pytest": "testing",
    "unittest": "testing",
    "selenium": "testing",
    "playwright": "testing",
    "cypress": "testing",
    "jest": "testing",

    # Developer Tools
    "git": "developer tools",
    "github": "developer tools",
    "jira": "developer tools",
    "vs code": "developer tools",

    # Tools
    "linux": "tools",
    "figma": "tools",
}


def _compile_skill_pattern(skill: str) -> re.Pattern[str]:
    """
    Build a boundary-safe regex for a normalized skill name.

    Uses ``(?<![\\w+#])`` / ``(?![\\w+#])`` rather than ``\\b`` so
    non-word endings like ``c++`` and ``c#`` match cleanly while
    substrings such as ``sql`` inside ``postgresql`` or ``java`` inside
    ``javascript`` do not.
    """
    return re.compile(rf"(?<![\w+#]){re.escape(skill)}(?![\w+#])")


_SKILL_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (skill, _compile_skill_pattern(skill))
    for skill in SKILL_TO_CATEGORY
)


def extract_known_skills(text: str) -> set[str]:
    """
    Extract known technical skills from arbitrary text using boundary-safe
    matching against normalized text.
    """
    if not text:
        return set()

    normalized = normalize_text(text)

    if not normalized:
        return set()

    return {
        skill
        for skill, pattern in _SKILL_PATTERNS
        if pattern.search(normalized)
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