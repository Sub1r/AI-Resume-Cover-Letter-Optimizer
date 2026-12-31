import ast
from pathlib import Path


APP_PATH = Path(__file__).parents[1] / "app.py"


def test_app_uses_batch_rewrite_engine():
    tree = ast.parse(APP_PATH.read_text(encoding="utf-8"))

    imported_batch_engine = any(
        isinstance(node, ast.ImportFrom)
        and node.module == "ats.rewrite.batch_rewrite_engine"
        and any(alias.name == "BatchRewriteEngine" for alias in node.names)
        for node in tree.body
    )

    batch_engine_calls = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "BatchRewriteEngine"
    ]

    rewrite_report_calls = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "rewrite_report"
    ]

    assert imported_batch_engine
    assert len(batch_engine_calls) == 1
    assert len(rewrite_report_calls) == 1
    assert any(
        kw.arg == "consolidate_categories"
        and isinstance(kw.value, ast.Constant)
        and kw.value.value is True
        for kw in batch_engine_calls[0].keywords
    )


def test_app_fast_ats_only_mode_makes_zero_ai_calls(monkeypatch):
    from streamlit.testing.v1 import AppTest
    import ai_client

    calls: list[str] = []

    class _CountingStub:
        model = "counting-stub"

        def __init__(self, model=None):
            if model is not None:
                self.model = model

        def generate(self, prompt: str) -> str:
            calls.append(prompt)
            return "[]"

    monkeypatch.setattr(
        ai_client, "create_text_generator", lambda *a, **kw: _CountingStub()
    )
    monkeypatch.delenv("GROQ_API_KEY", raising=False)

    at = AppTest.from_file(str(APP_PATH), default_timeout=20)
    at.session_state["app_mode"] = "Analyze a resume"
    at.run()

    # Enable Fast ATS-only mode and provide resume + JD.
    fast_toggle = [
        t for t in at.toggle if t.key == "fast_ats_only"
    ][0]
    fast_toggle.set_value(True)
    at.text_area(key="analyzer_resume_text").set_value(
        "Skills\nPython\nFastAPI\nDocker\n\n"
        "Education\nBachelor of Science in Computer Science\nState University\n"
    )
    at.text_area(key="analyzer_job_description").set_value(
        "Required Skills\nPython\nFastAPI\nDjango\nAWS\n"
    )

    analyze_btn = [b for b in at.button if "Analyze Resume" in b.label][0]
    analyze_btn.click().run()

    assert not at.exception
    assert calls == []
    assert at.session_state["last_analysis_result"]["fast_ats_only"] is True
    assert at.session_state["last_analysis_result"]["sections"] == {}
    assert any("Fast ATS-only mode" in el.value for el in at.info)


def test_app_full_mode_makes_one_rewrite_and_one_analysis_call(monkeypatch):
    from streamlit.testing.v1 import AppTest
    import ai_client

    calls: list[str] = []

    class _CountingStub:
        model = "counting-stub"

        def __init__(self, model=None):
            if model is not None:
                self.model = model

        def generate(self, prompt: str) -> str:
            calls.append(prompt)
            if len(calls) == 1:
                return '[{"id": 1, "rewritten": "Add missing skills only if applicable."}]'
            return (
                "## ATS Score Explanation\nYour score is shown above.\n"
                "## Strong Matches\nPython.\n"
                "## Missing Skills or Keywords\nDjango.\n"
                "## Resume Improvement Suggestions\nReview gaps.\n"
                "## Tailored Cover Letter\nDear Hiring Manager,\n"
                "## Interview Preparation Questions\nTell me about Python.\n"
            )

    monkeypatch.setattr(
        ai_client, "create_text_generator", lambda *a, **kw: _CountingStub()
    )

    at = AppTest.from_file(str(APP_PATH), default_timeout=20)
    at.session_state["app_mode"] = "Analyze a resume"
    at.run()

    at.text_area(key="analyzer_resume_text").set_value(
        "Skills\nPython\nFastAPI\n\n"
        "Education\nBachelor of Science in Computer Science\nState University\n"
    )
    at.text_area(key="analyzer_job_description").set_value(
        "Required Skills\nPython\nFastAPI\nDjango\nAWS\n"
    )

    analyze_btn = [b for b in at.button if "Analyze Resume" in b.label][0]
    analyze_btn.click().run()

    assert not at.exception
    # Exactly 1 consolidated rewrite call + 1 analysis call = 2 total LLM calls.
    assert len(calls) == 2
    assert '"category":' in calls[0]
    assert at.session_state["last_analysis_result"]["fast_ats_only"] is False
    assert "Dear Hiring Manager" in (
        at.session_state["last_analysis_result"]["sections"]["Tailored Cover Letter"]
    )
