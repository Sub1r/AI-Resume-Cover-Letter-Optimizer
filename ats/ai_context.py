from ats.models import ATSResult
from ats.improvement.improvement_models import (
    ImprovementReport,
)


def build_ai_context(
    ats_result: ATSResult,
    improvement_report: ImprovementReport,
) -> str:
    lines = []

    lines.append("ATS ANALYSIS")
    lines.append("")
    lines.append(f"ATS Score: {ats_result.ats_score}/100")
    lines.append("")

    matched_skills = sorted(ats_result.matched_skills)
    if not matched_skills and ats_result.skill_match is not None:
        matched_skills = sorted(ats_result.skill_match.matched)
    lines.append("Matched Skills:")
    if matched_skills:
        lines.extend(f"- {skill}" for skill in matched_skills)
    else:
        lines.append("- None")
    lines.append("")

    missing_skills = sorted(ats_result.missing_skills)
    if not missing_skills and ats_result.skill_match is not None:
        missing_skills = sorted(ats_result.skill_match.missing)
    lines.append("Missing Skills:")
    if missing_skills:
        lines.extend(f"- {skill}" for skill in missing_skills)
    else:
        lines.append("- None")
    lines.append("")

    lines.append("Experience:")
    lines.append(f"- {ats_result.experience_years} years")
    lines.append("")
    lines.append("Required Experience:")
    lines.append(f"- {ats_result.required_experience_years} years")
    lines.append("")

    lines.append("Education:")
    if ats_result.resume and ats_result.resume.education:
        education_lines = []
        for education in ats_result.resume.education:
            degree = education.degree.strip()
            field = education.field.strip()
            if degree and field:
                education_lines.append(f"- {degree} in {field}")
            elif degree:
                education_lines.append(f"- {degree}")
            elif field:
                education_lines.append(f"- {field}")
            # Both blank — skip this entry; it carries no meaningful content.
        if education_lines:
            lines.extend(education_lines)
        else:
            lines.append("- None")
    else:
        lines.append("- None")
    lines.append("")

    lines.append("Certifications:")
    if ats_result.resume and ats_result.resume.certifications:
        for certification in ats_result.resume.certifications:
            lines.append(f"- {certification.name}")
    else:
        lines.append("- None")

    lines.append("")
    lines.append("Resume Improvement Plan:")
    for improvement in improvement_report.improvements:
        lines.append(
            f"- [{improvement.priority}] "
            f"{improvement.category}: "
            f"{improvement.recommendation}"
        )

    return "\n".join(lines)
