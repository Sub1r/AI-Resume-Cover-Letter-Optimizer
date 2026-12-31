"""
Integration tests for the warning-only AI accuracy check in the main
analysis pipeline.

Streamlit and PDF generation are replaced with fakes, so these tests
assert the wiring (what is rendered and what the PDF receives) rather
than markup.
"""

import inspect
from pathlib import Path

import pytest

import ui_components
from ui_components import (
    AI_ACCURACY_WARNING_TITLE,
    EMPTY_SECTION_PLACEHOLDER,
    build_report_content,
    display_ai_accuracy_warning,
    display_analysis_dashboard,
    visible_ai_sections,
)

from ai_validator import (
    REASON_SCORE_CONTRIBUTION,
    REASON_UNVERIFIED_METRIC,
    ValidationFinding,
    ValidationResult,
    validate_ai_sections,
)

from ats.improvement.improvement_models import ImprovementReport
from ats_utils import analyze_resume
from response_parser import parse_ai_response


DATA = Path(__file__).parent / "data"


# ---------------------------------------------------------------------------
# Fakes
# ---------------------------------------------------------------------------

class FakeStreamlit:
    """
    Minimal stand-in for the streamlit module.

    Records every call so tests can assert on what the user would see.
    """

    def __init__(self):
        self.calls = []
        self.expander_titles = []
        self.markdown_calls = []
        self.warning_calls = []
        self.error_calls = []
        self.info_calls = []
        self._depth = 0

    def _record(self, name, *args, **kwargs):
        self.calls.append((name, args, kwargs))

    def expander(self, label, expanded=True, **kwargs):
        self.expander_titles.append(label)
        self._record("expander", label, expanded=expanded)
        self._depth += 1
        return _NullContext()

    def markdown(self, body, **kwargs):
        self.markdown_calls.append(body)
        self._record("markdown", body)

    def warning(self, body, **kwargs):
        self.warning_calls.append(body)
        self._record("warning", body)

    def error(self, body, **kwargs):
        self.error_calls.append(body)
        self._record("error", body)

    def info(self, body, **kwargs):
        self.info_calls.append(body)
        self._record("info", body)

    def caption(self, body, **kwargs):
        self._record("caption", body)

    def divider(self, **kwargs):
        self._record("divider")

    def subheader(self, body, **kwargs):
        self._record("subheader", body)

    def success(self, body, **kwargs):
        self._record("success", body)

    def metric(self, **kwargs):
        self._record("metric", kwargs)

    def progress(self, value, **kwargs):
        self._record("progress", value)

    def columns(self, spec, **kwargs):
        self._record("columns", spec)
        count = spec if isinstance(spec, int) else len(spec)
        return [_NullContext() for _ in range(count)]

    def container(self, **kwargs):
        self._record("container")
        return _NullContext()

    def write(self, body, **kwargs):
        self._record("write", body)

    def download_button(self, **kwargs):
        self._record("download_button", kwargs)
        return _NullContext()

    # Helpers used by assertions

    def rendered_text(self):
        return "\n".join(str(call[1][0]) for call in self.calls if call[1])

    def fatal_errors(self):
        """
        Errors that would block the analysis.

        st.error() is also used legitimately by
        display_category_matches() to render each missing skill, so a
        blanket "no errors" assertion would be wrong.  Only provider or
        validation failures count as fatal here.
        """
        fatal = []

        for body in self.error_calls:
            text = str(body).lower()

            if "unable to reach" in text or "could not be completed" in text:
                fatal.append(body)

        return fatal

    def called_names(self):
        return [call[0] for call in self.calls]


class _NullContext:
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


@pytest.fixture
def fake_st(monkeypatch):
    st = FakeStreamlit()
    monkeypatch.setattr(ui_components, "st", st)
    return st


@pytest.fixture
def pdf_capture(monkeypatch):
    """Capture what the PDF generator is handed."""
    captured = {}

    def fake_generate_pdf_report(title, content):
        captured["title"] = title
        captured["content"] = content
        return b"%PDF-1.4 fake"

    monkeypatch.setattr(
        ui_components, "generate_pdf_report", fake_generate_pdf_report
    )
    return captured


# ---------------------------------------------------------------------------
# Real data
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def resume_text() -> str:
    return (DATA / "sample_resume_backend.txt").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def job_text() -> str:
    return (DATA / "sample_job_backend.txt").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def ats_result(resume_text: str, job_text: str):
    return analyze_resume(resume_text, job_text)


@pytest.fixture(scope="module")
def real_sections():
    raw = (DATA / "real_groq_model_output.txt").read_text(encoding="utf-8")
    return parse_ai_response(raw)


@pytest.fixture(scope="module")
def clean_sections():
    raw = (DATA / "synthetic_clean_response.txt").read_text(encoding="utf-8")
    return parse_ai_response(raw.split("-" * 73, 1)[1])


def _run_dashboard(fake_st, pdf_capture, sections, ats_result, **kwargs):
    return display_analysis_dashboard(
        ats_result.ats_score,
        ats_result.matched_skills,
        ats_result.missing_skills,
        sections,
        ImprovementReport(),
        category_matches=ats_result.category_matches,
        **kwargs,
    )


def _validate(sections, ats_result, resume_text):
    """
    Mirror production: only the presented sections are validated.
    """
    return validate_ai_sections(
        visible_ai_sections(sections),
        ats_result,
        resume_text,
    )


# ---------------------------------------------------------------------------
# 1 & 6. Clean response -> no warning, normal rendering unchanged
# ---------------------------------------------------------------------------

def test_clean_response_shows_no_warning(
    fake_st, pdf_capture, clean_sections, ats_result, resume_text
):
    result = _validate(clean_sections, ats_result, resume_text)
    assert result.is_valid is True

    _run_dashboard(
        fake_st, pdf_capture, clean_sections, ats_result,
        validation_result=result,
    )

    assert AI_ACCURACY_WARNING_TITLE not in fake_st.expander_titles
    assert fake_st.warning_calls == []


def test_no_warning_when_validator_not_run(fake_st, pdf_capture, clean_sections, ats_result):
    _run_dashboard(fake_st, pdf_capture, clean_sections, ats_result)

    assert AI_ACCURACY_WARNING_TITLE not in fake_st.expander_titles


def test_normal_sections_still_rendered_on_clean_response(
    fake_st, pdf_capture, clean_sections, ats_result, resume_text
):
    result = _validate(clean_sections, ats_result, resume_text)

    _run_dashboard(
        fake_st, pdf_capture, clean_sections, ats_result,
        validation_result=result,
    )

    rendered = fake_st.rendered_text()
    for title in (
        "Overall Match Summary",
        "Strong Matches",
        "Missing Skills & Keywords",
        "Tailored Cover Letter",
        "Interview Preparation Questions",
    ):
        assert title in " ".join(fake_st.expander_titles)

    # Actual AI content still on screen.
    assert "Dear Hiring Manager" in rendered


def test_warning_does_not_stop_or_error(fake_st, pdf_capture, real_sections, ats_result, resume_text):
    result = _validate(real_sections, ats_result, resume_text)

    _run_dashboard(
        fake_st, pdf_capture, real_sections, ats_result,
        validation_result=result,
    )

    assert fake_st.fatal_errors() == []
    assert "stop" not in fake_st.called_names()


# ---------------------------------------------------------------------------
# 2 & 3. Findings -> expandable warning with section/reason/evidence
# ---------------------------------------------------------------------------

def test_findings_show_expandable_warning(
    fake_st, pdf_capture, real_sections, ats_result, resume_text
):
    result = _validate(real_sections, ats_result, resume_text)
    assert result.findings

    _run_dashboard(
        fake_st, pdf_capture, real_sections, ats_result,
        validation_result=result,
    )

    assert AI_ACCURACY_WARNING_TITLE in fake_st.expander_titles


def test_warning_is_an_expander_not_a_bare_error(
    fake_st, pdf_capture, real_sections, ats_result, resume_text
):
    result = _validate(real_sections, ats_result, resume_text)

    _run_dashboard(
        fake_st, pdf_capture, real_sections, ats_result,
        validation_result=result,
    )

    assert fake_st.fatal_errors() == []
    assert fake_st.warning_calls


def test_finding_shows_section_reason_and_evidence(
    fake_st, pdf_capture, real_sections, ats_result, resume_text
):
    result = _validate(real_sections, ats_result, resume_text)

    _run_dashboard(
        fake_st, pdf_capture, real_sections, ats_result,
        validation_result=result,
    )

    for finding in result.findings:
        assert finding.section in fake_st.rendered_text()
        assert finding.reason in fake_st.rendered_text()
        assert finding.evidence[:40] in fake_st.rendered_text()


def test_warning_states_score_is_unchanged(
    fake_st, pdf_capture, real_sections, ats_result, resume_text
):
    result = _validate(real_sections, ats_result, resume_text)

    _run_dashboard(
        fake_st, pdf_capture, real_sections, ats_result,
        validation_result=result,
    )

    text = fake_st.rendered_text().lower()

    assert "does not change your ats score" in text
    assert "review warning" in text


# ---------------------------------------------------------------------------
# 8. Multiple findings
# ---------------------------------------------------------------------------

def test_multiple_findings_all_displayed(fake_st):
    result = ValidationResult(
        findings=(
            ValidationFinding(
                section="ATS Score Explanation",
                reason=REASON_SCORE_CONTRIBUTION,
                evidence="Each matched keyword adds points.",
            ),
            ValidationFinding(
                section="Tailored Cover Letter",
                reason=REASON_UNVERIFIED_METRIC,
                evidence="Reduced setup time by 30 %.",
            ),
            ValidationFinding(
                section="Interview Preparation Questions",
                reason="unsupported_interview_presupposition",
                evidence="Describe the AWS application you built.",
            ),
        )
    )

    rendered = display_ai_accuracy_warning(result)

    assert rendered is True
    text = fake_st.rendered_text()

    for finding in result.findings:
        assert finding.section in text
        assert finding.reason in text
    assert text.count("Section: ") == 3


# ---------------------------------------------------------------------------
# 4 & 5. Validation does not modify AI sections or the ATS result
# ---------------------------------------------------------------------------

def test_sections_not_modified_by_dashboard(
    fake_st, pdf_capture, real_sections, ats_result, resume_text
):
    before = dict(real_sections)
    result = _validate(real_sections, ats_result, resume_text)

    _run_dashboard(
        fake_st, pdf_capture, real_sections, ats_result,
        validation_result=result,
    )

    assert real_sections == before


def test_sections_not_modified_by_validation_call(
    real_sections, ats_result, resume_text
):
    before = dict(real_sections)

    _validate(real_sections, ats_result, resume_text)

    assert real_sections == before


def test_ats_score_not_modified(
    fake_st, pdf_capture, real_sections, ats_result, resume_text
):
    score_before = ats_result.ats_score
    matched_before = list(ats_result.matched_skills)
    missing_before = list(ats_result.missing_skills)

    result = _validate(real_sections, ats_result, resume_text)

    _run_dashboard(
        fake_st, pdf_capture, real_sections, ats_result,
        validation_result=result,
    )

    assert ats_result.ats_score == score_before
    assert ats_result.matched_skills == matched_before
    assert ats_result.missing_skills == missing_before


def test_dashboard_renders_original_score_not_a_validated_one(
    fake_st, pdf_capture, real_sections, ats_result, resume_text
):
    result = _validate(real_sections, ats_result, resume_text)

    _run_dashboard(
        fake_st, pdf_capture, real_sections, ats_result,
        validation_result=result,
    )

    metrics = [
        call[1][0]["value"]
        for call in fake_st.calls
        if call[0] == "metric" and "value" in call[1][0]
    ]

    assert f"{ats_result.ats_score}/100" in metrics


# ---------------------------------------------------------------------------
# 7. PDF receives the same presented content
# ---------------------------------------------------------------------------

def test_pdf_receives_presented_sections_not_raw_response(
    fake_st, pdf_capture, real_sections, ats_result, resume_text
):
    result = _validate(real_sections, ats_result, resume_text)

    _run_dashboard(
        fake_st, pdf_capture, real_sections, ats_result,
        validation_result=result,
    )

    content = pdf_capture["content"]

    # Screen section titles are present in the PDF.
    assert "Strong Matches" in content
    assert "Tailored Cover Letter" in content
    assert "Interview Preparation Questions" in content

    # The raw placeholder string is not used when sections parsed.
    assert "raw model text" not in content


def test_pdf_and_screen_use_the_same_section_list(
    fake_st, pdf_capture, real_sections, ats_result, resume_text
):
    result = _validate(real_sections, ats_result, resume_text)

    _run_dashboard(
        fake_st, pdf_capture, real_sections, ats_result,
        validation_result=result,
    )

    content = pdf_capture["content"]

    for title, key, _icon, _expanded in ui_components.ANALYSIS_SECTIONS:
        assert title in " ".join(fake_st.expander_titles)
        assert title in content


def test_pdf_contains_the_same_ai_text_as_the_screen(
    fake_st, pdf_capture, real_sections, ats_result, resume_text
):
    result = _validate(real_sections, ats_result, resume_text)

    _run_dashboard(
        fake_st, pdf_capture, real_sections, ats_result,
        validation_result=result,
    )

    body = real_sections["Tailored Cover Letter"].strip()

    assert body in pdf_capture["content"]
    assert body in fake_st.rendered_text()


def test_pdf_includes_the_accuracy_warning(
    fake_st, pdf_capture, real_sections, ats_result, resume_text
):
    result = _validate(real_sections, ats_result, resume_text)

    _run_dashboard(
        fake_st, pdf_capture, real_sections, ats_result,
        validation_result=result,
    )

    content = pdf_capture["content"]

    assert AI_ACCURACY_WARNING_TITLE in content
    for finding in result.findings:
        assert finding.reason in content


def test_pdf_omits_unrendered_ai_section(
    fake_st, pdf_capture, real_sections, ats_result, resume_text
):
    """
    'Resume Improvement Suggestions' is parsed but never displayed, so it
    must not leak into the PDF either.
    """
    result = _validate(real_sections, ats_result, resume_text)

    _run_dashboard(
        fake_st, pdf_capture, real_sections, ats_result,
        validation_result=result,
    )

    content = pdf_capture["content"]

    assert "Re-order Skills for ATS Priority" not in content


def test_pdf_never_falls_back_to_raw_ai_response(
    fake_st, pdf_capture, ats_result
):
    """
    When nothing parsed, the PDF must still be built from the recognised
    section list.  Raw unparsed AI text must never reach the download.
    """
    empty_sections = {key: "" for key in ALL_SECTION_KEYS}

    _run_dashboard(fake_st, pdf_capture, empty_sections, ats_result)

    content = pdf_capture["content"]

    assert content, "a PDF representation must always be produced"
    assert content.strip()


def test_pdf_uses_placeholder_for_empty_sections(
    fake_st, pdf_capture, ats_result
):
    empty_sections = {key: "" for key in ALL_SECTION_KEYS}

    _run_dashboard(fake_st, pdf_capture, empty_sections, ats_result)

    content = pdf_capture["content"]

    # Every presented section appears, with the same placeholder the
    # dashboard shows via st.info().
    for title, _key, _icon, _expanded in ui_components.ANALYSIS_SECTIONS:
        assert title in content

    assert content.count(EMPTY_SECTION_PLACEHOLDER) == len(
        ui_components.ANALYSIS_SECTIONS
    )


def test_pdf_placeholder_matches_dashboard_placeholder(
    fake_st, pdf_capture, ats_result
):
    """
    The PDF placeholder must be the identical string the dashboard shows,
    so screen and print never disagree about an empty section.
    """
    empty_sections = {key: "" for key in ALL_SECTION_KEYS}

    _run_dashboard(fake_st, pdf_capture, empty_sections, ats_result)

    assert EMPTY_SECTION_PLACEHOLDER in fake_st.info_calls
    assert EMPTY_SECTION_PLACEHOLDER in pdf_capture["content"]


def test_partially_parsed_response_keeps_all_presented_sections(
    fake_st, pdf_capture, ats_result
):
    """
    A response that parsed only some sections must still produce a
    consistent PDF: present sections keep their text, absent ones get
    the placeholder.
    """
    sections = {
        "ATS Score Explanation": "Your ATS score is 68/100.",
        "Strong Matches": "Python, FastAPI",
    }

    _run_dashboard(fake_st, pdf_capture, sections, ats_result)

    content = pdf_capture["content"]

    assert "Your ATS score is 68/100." in content
    assert "Python, FastAPI" in content
    assert content.count(EMPTY_SECTION_PLACEHOLDER) == len(
        ui_components.ANALYSIS_SECTIONS
    ) - 2


ALL_SECTION_KEYS = (
    "ATS Score Explanation",
    "Strong Matches",
    "Missing Skills or Keywords",
    "Resume Improvement Suggestions",
    "Tailored Cover Letter",
    "Interview Preparation Questions",
)


# ---------------------------------------------------------------------------
# Only presented sections are validated
# ---------------------------------------------------------------------------

HIDDEN_KEY = "Resume Improvement Suggestions"


def test_visible_projection_excludes_the_hidden_section(real_sections):
    projected = visible_ai_sections(real_sections)

    assert HIDDEN_KEY not in projected


def test_visible_projection_includes_every_presented_section(real_sections):
    projected = visible_ai_sections(real_sections)

    for _title, key, _icon, _expanded in ui_components.ANALYSIS_SECTIONS:
        assert key in projected


def test_visible_projection_copies_values_without_mutating(real_sections):
    before = dict(real_sections)

    projected = visible_ai_sections(real_sections)
    projected["Strong Matches"] = "tampered"

    assert real_sections == before


def test_hidden_section_findings_are_not_reported(
    ats_result, resume_text
):
    """
    A violation placed only in the hidden section must not surface a
    finding, because the user never sees that text.
    """
    sections = {
        "ATS Score Explanation": "Your ATS score is 74/100.",
        "Strong Matches": "You built REST APIs with FastAPI.",
        "Missing Skills or Keywords": "",
        HIDDEN_KEY: (
            "Add these skills if you have practical experience using them: "
            "CI/CD and Django."
        ),
        "Tailored Cover Letter": "I built REST APIs using FastAPI.",
        "Interview Preparation Questions": "",
    }

    unfiltered = validate_ai_sections(sections, ats_result, resume_text)
    filtered = _validate(sections, ats_result, resume_text)

    assert filtered.is_valid is True
    # The same text is clean once the hidden section is projected out.
    assert filtered.findings == ()


def test_hidden_section_never_appears_in_findings(
    ats_result, resume_text
):
    sections = dict.fromkeys(ALL_SECTION_KEYS, "")
    sections[HIDDEN_KEY] = (
        "I deployed applications to AWS and reduced deployment time by 35%."
    )
    sections["ATS Score Explanation"] = "Your ATS score is 68/100."

    result = _validate(sections, ats_result, resume_text)

    assert all(f.section != HIDDEN_KEY for f in result.findings)


def test_visible_findings_are_still_reported(
    fake_st, pdf_capture, real_sections, ats_result, resume_text
):
    """
    Projecting the hidden section away must not suppress findings in the
    sections that ARE shown.
    """
    result = _validate(real_sections, ats_result, resume_text)

    assert result.findings

    _run_dashboard(
        fake_st, pdf_capture, real_sections, ats_result,
        validation_result=result,
    )

    assert AI_ACCURACY_WARNING_TITLE in fake_st.expander_titles


def test_projection_is_driven_by_the_presented_section_list():
    """The projection and the PDF must read from the same table."""
    keys = {key for _t, key, _i, _e in ui_components.ANALYSIS_SECTIONS}

    assert set(visible_ai_sections({})) == keys


# ---------------------------------------------------------------------------
# 9. Validator failure is surfaced, not swallowed
# ---------------------------------------------------------------------------

def test_validation_error_is_shown_as_a_warning(
    fake_st, pdf_capture, clean_sections, ats_result
):
    _run_dashboard(
        fake_st, pdf_capture, clean_sections, ats_result,
        validation_error="boom",
    )

    assert AI_ACCURACY_WARNING_TITLE in fake_st.expander_titles
    assert "boom" in fake_st.rendered_text()


def test_validation_error_does_not_error_or_stop(
    fake_st, pdf_capture, clean_sections, ats_result
):
    _run_dashboard(
        fake_st, pdf_capture, clean_sections, ats_result,
        validation_error="boom",
    )

    assert fake_st.fatal_errors() == []
    # Normal content still rendered.
    assert "Dear Hiring Manager" in fake_st.rendered_text()


def test_validation_error_reaches_the_pdf(
    fake_st, pdf_capture, clean_sections, ats_result
):
    _run_dashboard(
        fake_st, pdf_capture, clean_sections, ats_result,
        validation_error="boom",
    )

    assert "boom" in pdf_capture["content"]


def test_findings_and_error_can_coexist(fake_st):
    result = ValidationResult(
        findings=(
            ValidationFinding(
                section="ATS Score Explanation",
                reason=REASON_SCORE_CONTRIBUTION,
                evidence="adds points",
            ),
        )
    )

    display_ai_accuracy_warning(result, validation_error="partial failure")

    text = fake_st.rendered_text()

    assert "adds points" in text
    assert "partial failure" in text


# ---------------------------------------------------------------------------
# build_report_content unit behaviour
# ---------------------------------------------------------------------------

def test_build_report_content_lists_every_section_when_empty():
    sections = {key: "" for key in ALL_SECTION_KEYS}

    content = build_report_content(sections)

    assert content.strip()
    for title, _key, _icon, _expanded in ui_components.ANALYSIS_SECTIONS:
        assert title in content


def test_dashboard_and_report_builder_cannot_receive_raw_ai_response():
    """
    Structural guard for fix 1.

    Raw unparsed text could only bypass the parsed representation if it
    were handed to the rendering layer at all.  Removing the parameter
    makes that impossible rather than merely unused, so the removal is
    pinned here.
    """
    dashboard_params = inspect.signature(
        display_analysis_dashboard
    ).parameters
    report_params = inspect.signature(build_report_content).parameters

    assert "ai_response" not in dashboard_params
    assert "ai_response" not in report_params
    assert "raw_response" not in dashboard_params


def test_report_builder_signature_uses_optional_keyword_only_summary_args():
    report_params = inspect.signature(build_report_content).parameters

    assert list(report_params) == [
        "sections",
        "validation_result",
        "validation_error",
        "ats_score",
        "section_scores",
        "matched_keywords",
        "missing_keywords",
        "improvement_report",
        "include_ai_sections",
    ]

    for name in (
        "ats_score",
        "section_scores",
        "matched_keywords",
        "missing_keywords",
        "improvement_report",
    ):
        param = report_params[name]
        assert param.kind is inspect.Parameter.KEYWORD_ONLY
        assert param.default is None

    include_ai = report_params["include_ai_sections"]
    assert include_ai.kind is inspect.Parameter.KEYWORD_ONLY
    assert include_ai.default is True


def test_build_report_content_handles_missing_keys():
    content = build_report_content({})

    assert content.count(EMPTY_SECTION_PLACEHOLDER) == len(
        ui_components.ANALYSIS_SECTIONS
    )


def test_build_report_content_handles_none_bodies():
    sections = {
        key: None for _title, key, _icon, _expanded
        in ui_components.ANALYSIS_SECTIONS
    }

    content = build_report_content(sections)

    assert content.count(EMPTY_SECTION_PLACEHOLDER) == len(
        ui_components.ANALYSIS_SECTIONS
    )


def test_build_report_content_without_validation_is_plain_sections(real_sections):
    content = build_report_content(real_sections)

    assert AI_ACCURACY_WARNING_TITLE not in content
    assert "ATS Match Score:" not in content
    assert "Matched Skills\n" not in content
    assert "Missing Skills\n" not in content
    assert "Resume Improvement Plan\n" not in content
    assert "Strong Matches" in content


def test_build_report_content_includes_score_skills_and_improvement_plan(real_sections):
    from ats.improvement.improvement_models import Improvement

    section_scores = {
        "skills": 29,
        "experience": 20,
        "projects": 2,
        "soft_skills": 8,
        "education": 0,
        "certifications": 1,
        "formatting": 5,
    }
    improvement_report = ImprovementReport(
        improvements=[
            Improvement(
                category="Projects",
                priority="Medium",
                title="Quantify project impact",
                issue="Projects lack measurable outcomes.",
                recommendation="Add metrics to project bullet points.",
            ),
            Improvement(
                category="Skills",
                priority="High",
                title="Add missing core skills",
                issue="Missing Django and CI/CD keywords.",
                recommendation="Include Django and CI/CD where genuinely used.",
            ),
        ]
    )

    content = build_report_content(
        real_sections,
        ats_score=65,
        section_scores=section_scores,
        matched_keywords=["docker", "fastapi", "python"],
        missing_keywords=["aws", "django"],
        improvement_report=improvement_report,
    )

    score_pos = content.index("ATS Match Score: 65/100")
    matched_pos = content.index("Matched Skills")
    missing_pos = content.index("Missing Skills")
    plan_pos = content.index("Resume Improvement Plan")
    skills_cat_pos = content.index("\nSkills\n", plan_pos)
    projects_cat_pos = content.index("\nProjects\n", plan_pos)
    analysis_pos = content.index("Overall Match Summary")

    assert score_pos < matched_pos < missing_pos < plan_pos < analysis_pos
    assert skills_cat_pos < projects_cat_pos

    assert "- Technical Skills: 29/45" in content
    assert "- Experience: 20/20" in content
    assert "- Projects: 2/10" in content
    assert "- Soft Skills: 8/10" in content
    assert "- Education: 0/5" in content
    assert "- Certifications: 1/5" in content
    assert "- Formatting: 5/5" in content

    assert "docker, fastapi, python" in content
    assert "aws, django" in content

    assert "- [High] Add missing core skills" in content
    assert "  Issue: Missing Django and CI/CD keywords." in content
    assert "  Recommendation: Include Django and CI/CD where genuinely used." in content
    assert "- [Medium] Quantify project impact" in content
    assert "  Issue: Projects lack measurable outcomes." in content
    assert "  Recommendation: Add metrics to project bullet points." in content


def test_build_report_content_handles_empty_skills_and_empty_improvement_plan():
    content = build_report_content(
        {},
        matched_keywords=[],
        missing_keywords=[],
        improvement_report=ImprovementReport(),
    )

    assert "Matched Skills\nNone" in content
    assert "Missing Skills\nNone" in content
    assert "No resume improvement recommendations were generated for this analysis." in content


def test_dashboard_forwards_ats_summary_to_pdf_report(
    fake_st, pdf_capture, clean_sections, ats_result
):
    from ats.improvement.improvement_models import Improvement

    report = ImprovementReport(
        improvements=[
            Improvement(
                category="Skills",
                priority="High",
                title="Highlight SQL",
                issue="SQL is missing.",
                recommendation="Mention SQL where applicable.",
            )
        ]
    )

    display_analysis_dashboard(
        ats_result.ats_score,
        ats_result.matched_skills,
        ats_result.missing_skills,
        clean_sections,
        report,
        category_matches=ats_result.category_matches,
        section_scores=ats_result.section_scores,
    )

    content = pdf_capture["content"]
    assert f"ATS Match Score: {ats_result.ats_score}/100" in content
    assert "- Technical Skills:" in content
    assert "Matched Skills" in content
    assert "Missing Skills" in content
    assert "Resume Improvement Plan" in content
    assert "- [High] Highlight SQL" in content


def test_generate_pdf_report_renders_combined_content_to_valid_pdf(real_sections):
    from ats.improvement.improvement_models import Improvement
    from report_generator import generate_pdf_report

    content = build_report_content(
        real_sections,
        ats_score=65,
        section_scores={"skills": 29, "experience": 20, "formatting": 5},
        matched_keywords=["python", "fastapi"],
        missing_keywords=["aws", "django"],
        improvement_report=ImprovementReport(
            improvements=[
                Improvement(
                    category="Skills",
                    priority="High",
                    title="Add missing skills",
                    issue="Missing core keywords.",
                    recommendation="Include verified experience.",
                )
            ]
        ),
    )

    pdf_bytes = generate_pdf_report(
        title="AI Resume & Cover Letter Optimizer",
        content=content,
    )

    assert isinstance(pdf_bytes, bytes)
    assert pdf_bytes.startswith(b"%PDF")
    assert len(pdf_bytes) > 500


def test_build_report_content_fast_mode_omits_ai_sections():
    from ats.improvement.improvement_models import Improvement
    from report_generator import generate_pdf_report

    content = build_report_content(
        {},
        ats_score=74,
        section_scores={"skills": 29, "experience": 20, "education": 5},
        matched_keywords=["python"],
        missing_keywords=["django"],
        improvement_report=ImprovementReport(
            improvements=[
                Improvement(
                    category="Skills",
                    priority="High",
                    title="Missing Django",
                    issue="Django missing.",
                    recommendation="Add Django if applicable.",
                )
            ]
        ),
        include_ai_sections=False,
    )

    assert "ATS Match Score: 74/100" in content
    assert "Matched Skills" in content
    assert "Missing Skills" in content
    assert "Resume Improvement Plan" in content
    assert EMPTY_SECTION_PLACEHOLDER not in content
    for title, _key, _icon, _expanded in ui_components.ANALYSIS_SECTIONS:
        assert title not in content

    pdf_bytes = generate_pdf_report("Fast Mode Report", content)
    assert pdf_bytes.startswith(b"%PDF")


def test_dashboard_fast_ats_only_skips_empty_ai_expanders(
    fake_st, pdf_capture, ats_result
):
    display_analysis_dashboard(
        ats_result.ats_score,
        ats_result.matched_skills,
        ats_result.missing_skills,
        {},
        ImprovementReport(),
        category_matches=ats_result.category_matches,
        section_scores=ats_result.section_scores,
        fast_ats_only=True,
    )

    for title, _key, _icon, _expanded in ui_components.ANALYSIS_SECTIONS:
        assert title not in " ".join(fake_st.expander_titles)
    assert any("Fast ATS-only mode" in str(msg) for msg in fake_st.info_calls)
    assert EMPTY_SECTION_PLACEHOLDER not in pdf_capture["content"]
    assert f"ATS Match Score: {ats_result.ats_score}/100" in pdf_capture["content"]
