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