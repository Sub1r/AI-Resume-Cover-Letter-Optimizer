from ats.skill_categorizer import categorize_skills

skills = {
    "python",
    "sql",
    "streamlit",
    "git",
    "github",
    "numpy",
    "unknown skill",
}

print(categorize_skills(skills))


from ats.normalization import normalize_text
from ats.skill_categorizer import SKILL_TO_CATEGORY, extract_known_skills


def test_all_skill_to_category_keys_are_normalized():
    unnormalized = {
        key: normalize_text(key)
        for key in SKILL_TO_CATEGORY
        if normalize_text(key) != key
    }
    assert unnormalized == {}


def test_skill_to_category_expanded_size_and_categories():
    assert 85 <= len(SKILL_TO_CATEGORY) <= 100
    assert SKILL_TO_CATEGORY["git"] == "developer tools"
    assert SKILL_TO_CATEGORY["pytorch"] == "machine learning"
    assert SKILL_TO_CATEGORY["terraform"] == "devops"
    assert SKILL_TO_CATEGORY["pytest"] == "testing"
    assert SKILL_TO_CATEGORY["snowflake"] == "data & analytics"


def test_extract_known_skills_boundary_safety():
    assert extract_known_skills("postgresql") == {"postgresql"}
    assert "sql" not in extract_known_skills("postgresql")
    assert "sql" not in extract_known_skills("sqlite")
    assert extract_known_skills("javascript") == {"javascript"}
    assert "java" not in extract_known_skills("javascript")
    assert extract_known_skills("github") == {"github"}
    assert "git" not in extract_known_skills("github")


def test_extract_known_skills_non_word_tokens_and_prose():
    text = (
        "Built microservices with C++, C#, Node.js, Next.js, and CI/CD "
        "deployed on AWS using Docker and Kubernetes."
    )
    found = extract_known_skills(text)
    assert {
        "microservices",
        "c++",
        "c#",
        "node.js",
        "next.js",
        "ci/cd",
        "aws",
        "docker",
        "kubernetes",
    } <= found


def test_express_prose_does_not_false_positive_and_expressjs_maps():
    assert "express" not in SKILL_TO_CATEGORY
    assert SKILL_TO_CATEGORY["express.js"] == "frameworks"
    assert "express.js" not in extract_known_skills(
        "I want to express interest in this backend engineering role."
    )
    assert extract_known_skills("Built APIs with Express.js and ExpressJS.") == {
        "express.js"
    }