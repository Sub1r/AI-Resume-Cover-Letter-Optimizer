"""Tests for reliability, parser, PDF, and Builder->Optimizer improvements."""

import io
from pathlib import Path
from docx import Document

from ats.builder import (
    CandidateProfile,
    ProfileContact,
    ProfileEducation,
    ProfileExperience,
    ProfileProject,
    render_resume_sections,
    render_resume_text,
)
from ats.education import extract_education
from ats.experience import calculate_experience_years, extract_experiences
from ats.models import Experience
from ats.projects import extract_projects
from ats.resume_parser import parse_resume
from ats.rewrite.batch_response_parser import parse_batch_response
from ats.soft_skills import extract_soft_skills
from ats_utils import analyze_resume
from file_handler import extract_text_from_docx, extract_text_from_file
from report_generator import generate_pdf_report


def test_generate_pdf_report_escapes_xml_special_chars():
    pdf_bytes = generate_pdf_report(
        title="R&D <Resume> Report",
        content=(
            "**Strong Matches**\n"
            "Skills: C# & .NET, latency < 100ms, throughput > 1000 req/s.\n\n"
            "Second paragraph with **bold** text."
        ),
    )
    assert pdf_bytes.startswith(b"%PDF")


def test_extract_text_from_file_handles_cp1252_and_utf8_bom():
    cp1252_file = io.BytesIO(b"Senior Developer \x96 Python")
    cp1252_file.name = "resume.txt"
    assert "Senior Developer" in extract_text_from_file(cp1252_file)

    bom_file = io.BytesIO("\ufeffJane Doe".encode("utf-8"))
    bom_file.name = "resume.txt"
    assert extract_text_from_file(bom_file) == "Jane Doe"


def test_extract_text_from_docx_includes_table_cells():
    doc = Document()
    doc.add_paragraph("Jane Doe")
    table = doc.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "Python"
    table.cell(0, 1).text = "FastAPI"
    buf = io.BytesIO()
    doc.save(buf)
    buf.seek(0)

    extracted = extract_text_from_docx(buf)
    assert "Jane Doe" in extracted
    assert "Python" in extracted
    assert "FastAPI" in extracted


def test_parse_batch_response_strips_markdown_code_fences():
    fenced = '```json\n[{"id": 1, "rewritten": "Add Docker."}]\n```'
    assert parse_batch_response(fenced) == {1: "Add Docker."}


def test_extract_projects_stops_at_next_section_header():
    resume = """
    Projects
    Resume Analyzer
    Built with Python

    Education
    Bachelor of Science in Computer Science
    State University

    Certifications
    AWS Cloud Practitioner
    """
    projects = extract_projects(resume)
    assert len(projects) == 1
    assert projects[0].name == "Resume Analyzer"


def test_experience_supports_1990s_and_merges_overlaps():
    resume = """
    Legacy Corp
    Systems Engineer
    1998 - 2001
    """
    exps = extract_experiences(resume)
    assert len(exps) == 1
    assert exps[0].start_date == "1998"
    assert exps[0].end_date == "2001"

    overlapping = [
        Experience(company="A", role="Dev", start_date="2020", end_date="2023"),
        Experience(company="B", role="Lead", start_date="2021", end_date="2024"),
    ]
    assert calculate_experience_years(overlapping) == 4


def test_education_matches_abbreviations():
    resume = """
    Education
    B.S. in Data Science
    State Institute of Technology
    """
    edu = extract_education(resume)
    assert len(edu) == 1
    assert "B.S." in edu[0].degree


def test_soft_skills_uses_word_boundaries():
    assert extract_soft_skills("communication") == {"communication"}
    assert extract_soft_skills("telecommunications") == set()


def test_parse_resume_populates_all_sections_and_inline_categories():
    resume = """
    Skills
    Languages: Python, FastAPI

    Experience
    Acme
    Engineer
    2022 - 2024
    """
    parsed = parse_resume(resume)
    assert "python" in parsed.skills
    assert "fastapi" in parsed.skills
    assert "languages python" not in parsed.skills
    assert "skills" in parsed.sections
    assert "experience" in parsed.sections
    assert "Acme" in parsed.sections["experience"]


def test_render_resume_text_feeds_ats_analyzer():
    profile = CandidateProfile(
        contact=ProfileContact(
            full_name="Ada Lovelace",
            email="ada@example.com",
            phone="5551234567",
        ),
        target_role="Backend Engineer",
        has_experience=True,
        experiences=[
            ProfileExperience(
                company="Analytical Engines",
                role="Lead Engineer",
                start_date="2022",
                end_date="2025",
                bullets=["Built Python APIs with FastAPI"],
            )
        ],
        education=[
            ProfileEducation(
                institution="University of London",
                degree="Bachelor of Science",
                field_of_study="Mathematics",
            )
        ],
        projects=[
            ProfileProject(
                name="Engine Compiler",
                description="Compiled mathematical routines",
                technologies=["Python", "Docker"],
            )
        ],
        skills=["Python", "FastAPI", "Docker"],
    )

    text = render_resume_text(render_resume_sections(profile))
    assert "Ada Lovelace" in text
    assert "EXPERIENCE" in text
    assert "SKILLS" in text

    ats = analyze_resume(text, "Required Skills\nPython\nFastAPI\nDocker")
    assert "python" in ats.matched_skills
    assert "fastapi" in ats.matched_skills
    assert "docker" in ats.matched_skills


def test_builder_complete_resume_handoff_to_optimizer(monkeypatch):
    from streamlit.testing.v1 import AppTest
    import ai_client

    class _InstantStub:
        def __init__(self, model=None):
            self.model = model or "stub"

        def generate(self, prompt: str) -> str:
            return "Could you share more?"

    monkeypatch.setattr(
        ai_client, "create_text_generator", lambda *a, **kw: _InstantStub()
    )

    profile = CandidateProfile(
        contact=ProfileContact(
            full_name="Ada Lovelace",
            email="ada@example.com",
        ),
        target_role="Backend Engineer",
        has_experience=False,
        skills=["Python", "FastAPI"],
    )

    app_path = Path(__file__).parents[1] / "app.py"
    app = AppTest.from_file(str(app_path), default_timeout=30)
    app.session_state["app_mode"] = "Build a resume"
    app.run()

    session = app.session_state["builder_session"]
    session.profile = profile
    session.complete = True
    app.run()

    handoff_buttons = [
        b for b in app.button if b.label == "Optimize this resume for a job →"
    ]
    assert len(handoff_buttons) == 1
    handoff_buttons[0].click().run()

    assert app.session_state["app_mode"] == "Analyze a resume"
    assert "Ada Lovelace" in app.session_state["analyzer_resume_text"]
    assert "Python, FastAPI" in app.session_state["analyzer_resume_text"]


def test_pdf_is_deterministic_and_blocks_reportlab_markup():
    content = (
        "Candidate <font color='red'>injection</font> & <para>tag</para>\r\n"
        "C++ / C# & R&D <<test>> **highlighted**\r\n\r\n"
        "Line A\nLine B"
    )
    first = generate_pdf_report("Title <script> & Co", content)
    second = generate_pdf_report("Title <script> & Co", content)
    assert first.startswith(b"%PDF")
    assert first == second


def test_file_handler_seek_reset_and_merged_docx_table_no_duplicates():
    txt = io.BytesIO(b"Ada Lovelace\nPython")
    txt.name = "resume.txt"
    txt.read()  # advance cursor to EOF
    assert extract_text_from_file(txt) == "Ada Lovelace\nPython"

    doc = Document()
    table = doc.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "MergedSkill"
    table.cell(0, 0).merge(table.cell(0, 1))
    buf = io.BytesIO()
    doc.save(buf)
    buf.seek(0)
    extracted = extract_text_from_docx(buf)
    assert extracted.count("MergedSkill") == 1


def test_batch_response_parser_fenced_and_error_cases():
    import pytest

    fenced_obj = '```json\n{"result": "success"}\n```'
    with pytest.raises(ValueError, match="Expected a JSON array response."):
        parse_batch_response(fenced_obj)

    fenced_bad = '```json\n{bad json\n```'
    with pytest.raises(ValueError, match="Invalid JSON response."):
        parse_batch_response(fenced_bad)

    unfenced = '[{"id": 1, "rewritten": "Keep Python."}]'
    assert parse_batch_response(unfenced) == {1: "Keep Python."}


def test_logging_does_not_expose_sensitive_data(caplog, monkeypatch):
    import logging
    from unittest.mock import MagicMock
    import ai_client
    from ats.improvement.improvement_models import Improvement, ImprovementReport
    from ats.rewrite.batch_rewrite_engine import BatchRewriteEngine
    from ats.rewrite.fake_provider import FakeAIProvider

    secret_resume = "Jane Secret | jane.secret@example.com | +1-555-999-8888"
    secret_key = "gsk-super-secret-api-key"
    raw_ai_reply = "RAW_SENSITIVE_MODEL_RESPONSE_TOKEN"

    def fake_post(url, json=None, headers=None, timeout=None):
        resp = MagicMock()
        resp.status_code = 200
        if "generate" in url:
            resp.json.return_value = {"response": raw_ai_reply}
        else:
            resp.json.return_value = {
                "choices": [{"message": {"content": raw_ai_reply}}]
            }
        return resp

    monkeypatch.setattr(ai_client.requests, "post", fake_post)

    with caplog.at_level(logging.DEBUG):
        ollama = ai_client.OllamaTextGenerator(model="llama3.2:3b")
        assert ollama.generate(secret_resume) == raw_ai_reply

        groq = ai_client.GroqTextGenerator(api_key=secret_key, model="m1")
        assert groq.generate(secret_resume) == raw_ai_reply

        engine = BatchRewriteEngine(provider=FakeAIProvider())
        engine.rewrite_report(
            ImprovementReport(
                improvements=[
                    Improvement(
                        category="Skills",
                        title="Missing SQL",
                        issue=secret_resume,
                        recommendation="Add SQL if applicable.",
                        priority="High",
                    )
                ]
            )
        )

    combined_logs = "\n".join(rec.getMessage() for rec in caplog.records)
    assert secret_resume not in combined_logs
    assert "jane.secret@example.com" not in combined_logs
    assert secret_key not in combined_logs
    assert raw_ai_reply not in combined_logs


def test_experience_current_and_overlapping_periods():
    import datetime

    current_year = datetime.date.today().year
    exps = [
        Experience(company="A", role="Dev", start_date="2022", end_date="2025"),
        Experience(company="B", role="Lead", start_date="2024", end_date="Present"),
    ]
    assert calculate_experience_years(exps) == max(current_year - 2022, 0)


def test_render_resume_text_soft_skills_no_double_suffix():
    profile = CandidateProfile(
        contact=ProfileContact(full_name="Ada Lovelace", email="ada@example.com"),
        target_role="Engineer",
        has_experience=False,
        skills=["Python"],
        soft_skills=["Communication", "Teamwork"],
    )
    text = render_resume_text(render_resume_sections(profile))
    assert "Soft skills Skills" not in text
    assert "Soft skills" in text


def _make_full_pipeline_stub():
    class _StubGen:
        def __init__(self, model=None):
            self.model = model or "stub-analyzer-model"

        def generate(self, prompt: str) -> str:
            if "Reworded question:" in prompt:
                return "Could you share that detail?"
            if "Return ONE valid JSON array" in prompt:
                return '[{"id": 1, "rewritten": "Consider adding Docker if used."}]'
            return (
                "## ATS Score Explanation\n"
                "Your deterministic ATS score reflects matched skills.\n\n"
                "## Strong Matches\n"
                "- Python\n\n"
                "## Missing Skills or Keywords\n"
                "- Docker\n\n"
                "## Resume Improvement Suggestions\n"
                "- Highlight Docker if applicable.\n\n"
                "## Tailored Cover Letter\n"
                "Dear Hiring Manager, I am excited to apply.\n\n"
                "## Interview Preparation Questions\n"
                "1. How have you used Python in backend services?\n"
            )

    return _StubGen


def test_analyzer_persistence_and_stale_input_guard(monkeypatch):
    from streamlit.testing.v1 import AppTest
    import ai_client

    stub_cls = _make_full_pipeline_stub()
    monkeypatch.setattr(ai_client, "create_text_generator", lambda *a, **kw: stub_cls())
    monkeypatch.setattr(
        ai_client.requests,
        "post",
        lambda *a, **kw: (_ for _ in ()).throw(AssertionError("No real HTTP")),
    )

    app_path = Path(__file__).parents[1] / "app.py"
    app = AppTest.from_file(str(app_path), default_timeout=30)
    app.session_state["app_mode"] = "Analyze a resume"
    app.run()

    resume_ta = [t for t in app.text_area if t.key == "analyzer_resume_text"][0]
    jd_ta = [t for t in app.text_area if t.key == "analyzer_job_description"][0]
    resume_ta.set_value("Skills\nPython\nFastAPI")
    jd_ta.set_value("Required Skills\nPython\nDocker")
    app.run()

    analyze_btn = [b for b in app.button if b.label == "🚀 Analyze Resume"][0]
    analyze_btn.click().run()

    assert "last_analysis_result" in app.session_state
    assert any("ATS Keyword Match Score" in m.label for m in app.metric)
    downloads = app.get("download_button")
    # PDF analysis report + Cover Letter PDF, DOCX, TXT.
    assert len(downloads) == 4
    assert any("stub-analyzer-model" in c.value for c in app.caption)

    # Rerunning without changing inputs preserves dashboard and exports
    app.run()
    assert any("ATS Keyword Match Score" in m.label for m in app.metric)
    assert len(app.get("download_button")) == 4

    # Editing job description hides stale analysis instead of mislabeling it
    jd_ta = [t for t in app.text_area if t.key == "analyzer_job_description"][0]
    jd_ta.set_value("Required Skills\nPython\nKubernetes").run()
    assert not any("ATS Keyword Match Score" in m.label for m in app.metric)
    assert any("changed" in i.value.lower() for i in app.info)

    # Re-running analysis replaces the previous result
    analyze_btn = [b for b in app.button if b.label == "🚀 Analyze Resume"][0]
    analyze_btn.click().run()
    assert any("ATS Keyword Match Score" in m.label for m in app.metric)
    assert (
        app.session_state["last_analysis_result"]["input_signature"][1]
        == "Required Skills\nPython\nKubernetes"
    )


def test_full_end_to_end_landing_builder_optimizer_workflow(monkeypatch):
    from streamlit.testing.v1 import AppTest
    from ats.builder.flow import next_question
    import ai_client

    stub_cls = _make_full_pipeline_stub()
    monkeypatch.setattr(ai_client, "create_text_generator", lambda *a, **kw: stub_cls())
    monkeypatch.setattr(
        ai_client.requests,
        "post",
        lambda *a, **kw: (_ for _ in ()).throw(AssertionError("No real HTTP")),
    )

    app_path = Path(__file__).parents[1] / "app.py"
    app = AppTest.from_file(str(app_path), default_timeout=30)
    app.run()

    # 1. Landing page -> Build My Resume
    build_btn = [b for b in app.button if b.label == "Build My Resume →"][0]
    build_btn.click().run()
    assert app.session_state["app_mode"] == "Build a resume"

    # 2. Complete the interview through real widgets
    answers = {
        "contact.full_name": "Ada Lovelace",
        "contact.email": "ada@example.com",
        "target_role": "Backend Engineer",
        "has_experience": "No",
        "skills": "Python, FastAPI",
    }

    for _ in range(40):
        session = app.session_state["builder_session"]
        upcoming = next_question(session)
        if upcoming is None:
            break
        fp = upcoming.question.field_path
        val = answers.get(fp, "")
        if upcoming.question.value_kind == "bool":
            if val:
                app.radio[0].set_value(val).run()
        elif app.text_area:
            app.text_area[0].set_value(val).run()
        elif app.text_input:
            # Find the builder answer text_input (not sidebar ai_model)
            builder_inputs = [
                ti for ti in app.text_input if (ti.key or "").startswith("builder_answer::")
            ]
            builder_inputs[0].set_value(val).run()
        answer_btn = [b for b in app.button if b.label == "Answer"][0]
        answer_btn.click().run()

    session = app.session_state["builder_session"]
    assert session.complete is True
    assert "Ada Lovelace" in app.get("iframe")[0].proto.srcdoc

    # 3. Click handoff button -> Analyzer mode
    handoff_btn = [
        b for b in app.button if b.label == "Optimize this resume for a job →"
    ][0]
    handoff_btn.click().run()

    assert app.session_state["app_mode"] == "Analyze a resume"
    assert "_pending_app_mode" not in app.session_state
    assert "last_analysis_result" not in app.session_state

    prefilled = app.session_state["analyzer_resume_text"]
    assert "Ada Lovelace" in prefilled
    assert "ada@example.com" in prefilled
    assert "Backend Engineer" in prefilled
    assert "Python, FastAPI" in prefilled

    # 4. Enter job description -> Analyze -> Dashboard + Downloads
    jd_ta = [t for t in app.text_area if t.key == "analyzer_job_description"][0]
    jd_ta.set_value("Required Skills\nPython\nFastAPI\nDocker").run()

    analyze_btn = [b for b in app.button if b.label == "🚀 Analyze Resume"][0]
    analyze_btn.click().run()

    assert any("ATS Keyword Match Score" in m.label for m in app.metric)
    assert len(app.get("download_button")) == 4
