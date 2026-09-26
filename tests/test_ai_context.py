"""
Focused tests for ats/ai_context.py :: build_ai_context()

Coverage map
============
1.  Direct matched skills            – matched_skills list populated, sorted output
2.  Matched-skill fallback           – list empty, skill_match fallback used, sorted
3.  Direct missing skills            – missing_skills list populated
4.  Missing-skill fallback           – list empty, skill_match fallback used, sorted
5.  Empty skills                     – no skills anywhere → "- None" in both sections
6.  Education: degree + field        – "- Degree in Field"
7.  Education: degree only           – "- Degree", no " in " suffix
8.  Education: field only            – "- Field"
9.  No education                     – resume=None and resume.education=[] → "- None"
10. Certifications present/absent
11. Improvement plan populated/empty
12. Core scalar fields (score, experience years)
13. Full contract / section ordering
14. Blank education regression       – Education(degree="", field="") must not emit "- "
"""

import pytest

from ats.ai_context import build_ai_context
from ats.improvement.improvement_models import Improvement, ImprovementReport
from ats.models import (
    ATSResult,
    Certification,
    Education,
    Resume,
    SkillMatch,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _empty_report() -> ImprovementReport:
    return ImprovementReport(improvements=[])


def _result(**kwargs) -> ATSResult:
    """Thin wrapper so individual tests only specify what they care about."""
    return ATSResult(**kwargs)


def _improvement(
    priority: str = "High",
    category: str = "Skills",
    recommendation: str = "Add Docker.",
) -> Improvement:
    return Improvement(
        category=category,
        title="Test Title",
        issue="Test issue.",
        recommendation=recommendation,
        priority=priority,
    )


# ---------------------------------------------------------------------------
# 1. Direct matched skills
# ---------------------------------------------------------------------------

class TestMatchedSkillsDirect:

    def test_skills_appear_in_output(self):
        result = _result(matched_skills=["python", "sql"])
        output = build_ai_context(result, _empty_report())
        assert "- python" in output
        assert "- sql" in output

    def test_skills_are_sorted(self):
        result = _result(matched_skills=["sql", "python", "docker"])
        output = build_ai_context(result, _empty_report())
        matched_block = output.split("Matched Skills:")[1].split("Missing Skills:")[0]
        lines = [l.strip() for l in matched_block.splitlines() if l.strip()]
        assert lines == ["- docker", "- python", "- sql"]

    def test_skill_match_fallback_not_used_when_list_populated(self):
        """When matched_skills is non-empty the skill_match fallback must be ignored."""
        result = _result(
            matched_skills=["python"],
            skill_match=SkillMatch(matched={"should_not_appear"}),
        )
        output = build_ai_context(result, _empty_report())
        assert "should_not_appear" not in output
        assert "- python" in output


# ---------------------------------------------------------------------------
# 2. Matched-skill fallback
# ---------------------------------------------------------------------------

class TestMatchedSkillFallback:

    def test_fallback_used_when_list_empty(self):
        result = _result(
            matched_skills=[],
            skill_match=SkillMatch(matched={"aws", "docker"}),
        )
        output = build_ai_context(result, _empty_report())
        assert "- aws" in output
        assert "- docker" in output

    def test_fallback_output_is_sorted(self):
        result = _result(
            matched_skills=[],
            skill_match=SkillMatch(matched={"sql", "aws", "python"}),
        )
        output = build_ai_context(result, _empty_report())
        matched_block = output.split("Matched Skills:")[1].split("Missing Skills:")[0]
        lines = [l.strip() for l in matched_block.splitlines() if l.strip()]
        assert lines == ["- aws", "- python", "- sql"]


# ---------------------------------------------------------------------------
# 3. Direct missing skills
# ---------------------------------------------------------------------------

class TestMissingSkillsDirect:

    def test_missing_skills_appear_in_output(self):
        result = _result(missing_skills=["kubernetes", "terraform"])
        output = build_ai_context(result, _empty_report())
        assert "- kubernetes" in output
        assert "- terraform" in output

    def test_missing_skills_are_sorted(self):
        result = _result(missing_skills=["terraform", "kubernetes", "ansible"])
        output = build_ai_context(result, _empty_report())
        missing_block = output.split("Missing Skills:")[1].split("Experience:")[0]
        lines = [l.strip() for l in missing_block.splitlines() if l.strip()]
        assert lines == ["- ansible", "- kubernetes", "- terraform"]


# ---------------------------------------------------------------------------
# 4. Missing-skill fallback
# ---------------------------------------------------------------------------

class TestMissingSkillFallback:

    def test_fallback_used_when_list_empty(self):
        result = _result(
            missing_skills=[],
            skill_match=SkillMatch(missing={"fastapi", "redis"}),
        )
        output = build_ai_context(result, _empty_report())
        assert "- fastapi" in output
        assert "- redis" in output

    def test_fallback_output_is_sorted(self):
        result = _result(
            missing_skills=[],
            skill_match=SkillMatch(missing={"redis", "fastapi", "celery"}),
        )
        output = build_ai_context(result, _empty_report())
        missing_block = output.split("Missing Skills:")[1].split("Experience:")[0]
        lines = [l.strip() for l in missing_block.splitlines() if l.strip()]
        assert lines == ["- celery", "- fastapi", "- redis"]


# ---------------------------------------------------------------------------
# 5. Empty skills — both sections show "- None"
# ---------------------------------------------------------------------------

class TestEmptySkills:

    def test_both_sections_show_none(self):
        result = _result(matched_skills=[], missing_skills=[], skill_match=None)
        output = build_ai_context(result, _empty_report())
        matched_block = output.split("Matched Skills:")[1].split("Missing Skills:")[0]
        missing_block = output.split("Missing Skills:")[1].split("Experience:")[0]
        assert "- None" in matched_block
        assert "- None" in missing_block

    def test_skill_match_none_does_not_crash(self):
        result = _result(skill_match=None)
        # Must not raise
        build_ai_context(result, _empty_report())


# ---------------------------------------------------------------------------
# 6–9. Education branches
# ---------------------------------------------------------------------------

class TestEducation:

    def _resume_with(self, education_list: list) -> Resume:
        return Resume(education=education_list)

    def _result_with_education(self, education_list: list) -> ATSResult:
        return _result(resume=self._resume_with(education_list))

    # 6. Degree + field
    def test_degree_and_field(self):
        result = self._result_with_education(
            [Education(degree="B.Tech", field="Computer Science")]
        )
        output = build_ai_context(result, _empty_report())
        assert "- B.Tech in Computer Science" in output

    # 7. Degree only
    def test_degree_only(self):
        result = self._result_with_education(
            [Education(degree="B.Tech", field="")]
        )
        output = build_ai_context(result, _empty_report())
        assert "- B.Tech" in output
        # Must not append " in " when field is blank
        assert "B.Tech in " not in output

    # 8. Field only
    def test_field_only(self):
        result = self._result_with_education(
            [Education(degree="", field="Computer Science")]
        )
        output = build_ai_context(result, _empty_report())
        assert "- Computer Science" in output

    # 9a. resume=None
    def test_no_education_resume_none(self):
        result = _result(resume=None)
        output = build_ai_context(result, _empty_report())
        edu_block = output.split("Education:")[1].split("Certifications:")[0]
        assert "- None" in edu_block

    # 9b. resume present but education list empty
    def test_no_education_empty_list(self):
        result = _result(resume=Resume(education=[]))
        output = build_ai_context(result, _empty_report())
        edu_block = output.split("Education:")[1].split("Certifications:")[0]
        assert "- None" in edu_block

    # Multiple education entries
    def test_multiple_education_entries(self):
        result = self._result_with_education([
            Education(degree="B.Tech", field="CS"),
            Education(degree="M.Tech", field="AI"),
        ])
        output = build_ai_context(result, _empty_report())
        assert "- B.Tech in CS" in output
        assert "- M.Tech in AI" in output


# ---------------------------------------------------------------------------
# 10. Certifications
# ---------------------------------------------------------------------------

class TestCertifications:

    def test_certifications_present(self):
        resume = Resume(certifications=[
            Certification(name="AWS Certified Cloud Practitioner"),
            Certification(name="Google Associate Cloud Engineer"),
        ])
        result = _result(resume=resume)
        output = build_ai_context(result, _empty_report())
        assert "- AWS Certified Cloud Practitioner" in output
        assert "- Google Associate Cloud Engineer" in output

    def test_certifications_absent_shows_none(self):
        result = _result(resume=Resume(certifications=[]))
        output = build_ai_context(result, _empty_report())
        cert_block = output.split("Certifications:")[1].split("Resume Improvement Plan:")[0]
        assert "- None" in cert_block

    def test_certifications_resume_none_shows_none(self):
        result = _result(resume=None)
        output = build_ai_context(result, _empty_report())
        cert_block = output.split("Certifications:")[1].split("Resume Improvement Plan:")[0]
        assert "- None" in cert_block


# ---------------------------------------------------------------------------
# 11. Improvement plan
# ---------------------------------------------------------------------------

class TestImprovementPlan:

    def test_populated_improvement_format(self):
        report = ImprovementReport(improvements=[
            _improvement(priority="High", category="Skills", recommendation="Add Docker to your resume."),
        ])
        result = _result()
        output = build_ai_context(result, report)
        assert "- [High] Skills: Add Docker to your resume." in output

    def test_multiple_improvements(self):
        report = ImprovementReport(improvements=[
            _improvement(priority="High", category="Skills", recommendation="Add Docker."),
            _improvement(priority="Medium", category="Experience", recommendation="Quantify achievements."),
        ])
        output = build_ai_context(_result(), report)
        assert "- [High] Skills: Add Docker." in output
        assert "- [Medium] Experience: Quantify achievements." in output

    def test_empty_improvement_plan_no_crash(self):
        output = build_ai_context(_result(), _empty_report())
        assert "Resume Improvement Plan:" in output

    def test_improvement_plan_header_present_when_empty(self):
        output = build_ai_context(_result(), _empty_report())
        plan_section = output.split("Resume Improvement Plan:")[1]
        # Nothing after the header — no bullet lines
        bullet_lines = [l for l in plan_section.splitlines() if l.strip().startswith("-")]
        assert bullet_lines == []

    def test_title_and_issue_not_serialized(self):
        """title and issue must NOT appear in the AI context output."""
        report = ImprovementReport(improvements=[
            Improvement(
                category="Skills",
                title="SENTINEL_TITLE",
                issue="SENTINEL_ISSUE",
                recommendation="Add Python.",
                priority="High",
            )
        ])
        output = build_ai_context(_result(), report)
        assert "SENTINEL_TITLE" not in output
        assert "SENTINEL_ISSUE" not in output


# ---------------------------------------------------------------------------
# 12. Core scalar fields
# ---------------------------------------------------------------------------

class TestCoreScalarFields:

    def test_ats_score_format(self):
        result = _result(ats_score=72)
        output = build_ai_context(result, _empty_report())
        assert "ATS Score: 72/100" in output

    def test_ats_score_zero(self):
        result = _result(ats_score=0)
        output = build_ai_context(result, _empty_report())
        assert "ATS Score: 0/100" in output

    def test_ats_score_100(self):
        result = _result(ats_score=100)
        output = build_ai_context(result, _empty_report())
        assert "ATS Score: 100/100" in output

    def test_experience_years(self):
        result = _result(experience_years=4, required_experience_years=5)
        output = build_ai_context(result, _empty_report())
        exp_block = output.split("Experience:")[1].split("Required Experience:")[0]
        req_block = output.split("Required Experience:")[1].split("Education:")[0]
        assert "- 4 years" in exp_block
        assert "- 5 years" in req_block

    def test_experience_defaults_to_zero(self):
        result = _result()
        output = build_ai_context(result, _empty_report())
        assert "- 0 years" in output


# ---------------------------------------------------------------------------
# 13. Full contract / section ordering
# ---------------------------------------------------------------------------

EXPECTED_SECTION_ORDER = [
    "ATS ANALYSIS",
    "ATS Score:",
    "Matched Skills:",
    "Missing Skills:",
    "Experience:",
    "Required Experience:",
    "Education:",
    "Certifications:",
    "Resume Improvement Plan:",
]


class TestFullContract:

    def _full_result(self) -> ATSResult:
        resume = Resume(
            education=[Education(degree="B.Tech", field="Computer Science")],
            certifications=[Certification(name="AWS CP")],
        )
        return ATSResult(
            ats_score=78,
            matched_skills=["python", "sql"],
            missing_skills=["docker"],
            experience_years=3,
            required_experience_years=5,
            resume=resume,
        )

    def _full_report(self) -> ImprovementReport:
        return ImprovementReport(improvements=[
            _improvement(priority="High", category="Skills", recommendation="Add Docker."),
        ])

    def test_section_labels_in_order(self):
        output = build_ai_context(self._full_result(), self._full_report())
        positions = [output.index(label) for label in EXPECTED_SECTION_ORDER]
        assert positions == sorted(positions), (
            "Section labels are not in the expected order.\n"
            f"Output:\n{output}"
        )

    def test_full_output_exact(self):
        """Assert the exact string the LLM will receive for a known input."""
        output = build_ai_context(self._full_result(), self._full_report())
        expected = (
            "ATS ANALYSIS\n"
            "\n"
            "ATS Score: 78/100\n"
            "\n"
            "Matched Skills:\n"
            "- python\n"
            "- sql\n"
            "\n"
            "Missing Skills:\n"
            "- docker\n"
            "\n"
            "Experience:\n"
            "- 3 years\n"
            "\n"
            "Required Experience:\n"
            "- 5 years\n"
            "\n"
            "Education:\n"
            "- B.Tech in Computer Science\n"
            "\n"
            "Certifications:\n"
            "- AWS CP\n"
            "\n"
            "Resume Improvement Plan:\n"
            "- [High] Skills: Add Docker."
        )
        assert output == expected


# ---------------------------------------------------------------------------
# 14. Blank education regression
#     Education entries with no meaningful content must be skipped.
#     An empty bullet ("- " or "- \n") must never appear in the output.
#     If ALL entries in resume.education are blank, "- None" must be emitted.
# ---------------------------------------------------------------------------

class TestBlankEducationRegression:

    def _edu_block(self, result: ATSResult) -> str:
        output = build_ai_context(result, _empty_report())
        return output.split("Education:")[1].split("Certifications:")[0]

    def _assert_no_empty_bullet(self, edu_block: str) -> None:
        empty_bullet_lines = [
            line for line in edu_block.splitlines()
            if line.strip() in ("-", "- ")
        ]
        assert empty_bullet_lines == [], (
            f"Empty bullet(s) found in Education section: {empty_bullet_lines!r}\n"
            f"Full education block:\n{edu_block}"
        )

    def test_both_fields_empty_string(self):
        """Education(degree='', field='') must be skipped — no empty bullet."""
        result = _result(resume=Resume(education=[Education(degree="", field="")]))
        edu_block = self._edu_block(result)
        self._assert_no_empty_bullet(edu_block)

    def test_both_fields_whitespace_only(self):
        """Whitespace-only degree and field must be treated as blank and skipped."""
        result = _result(resume=Resume(education=[Education(degree="  ", field="\t")]))
        edu_block = self._edu_block(result)
        self._assert_no_empty_bullet(edu_block)

    def test_degree_whitespace_only_field_empty(self):
        """degree='   ', field='' — both blank after strip — must be skipped."""
        result = _result(resume=Resume(education=[Education(degree="   ", field="")]))
        edu_block = self._edu_block(result)
        self._assert_no_empty_bullet(edu_block)

    def test_field_whitespace_only_degree_empty(self):
        """degree='', field='   ' — both blank after strip — must be skipped."""
        result = _result(resume=Resume(education=[Education(degree="", field="   ")]))
        edu_block = self._edu_block(result)
        self._assert_no_empty_bullet(edu_block)

    def test_all_blank_entries_emit_none(self):
        """If every entry in resume.education is blank, '- None' must appear."""
        result = _result(resume=Resume(education=[
            Education(degree="", field=""),
            Education(degree="  ", field="\t"),
        ]))
        edu_block = self._edu_block(result)
        self._assert_no_empty_bullet(edu_block)
        assert "- None" in edu_block

    def test_mixed_valid_and_blank_entries(self):
        """Blank entries are skipped; valid entries are still emitted."""
        result = _result(resume=Resume(education=[
            Education(degree="", field=""),       # blank — skip
            Education(degree="B.Tech", field="CS"),  # valid — keep
        ]))
        edu_block = self._edu_block(result)
        self._assert_no_empty_bullet(edu_block)
        assert "- B.Tech in CS" in edu_block
        assert "- None" not in edu_block
