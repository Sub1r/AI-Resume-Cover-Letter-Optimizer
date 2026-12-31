import os

from dotenv import load_dotenv
import streamlit as st
from ats.ai_context import build_ai_context
from prompts import build_resume_analysis_prompt
from ai_client import (
    DEFAULT_AI_PROVIDER,
    GEMINI_API_KEY_ENV,
    GROQ_API_KEY_ENV,
    OPENROUTER_API_KEY_ENV,
    SUPPORTED_AI_PROVIDERS,
    TextGenerator,
    create_text_generator,
    resolve_ai_provider,
)
from ai_validator import validate_ai_sections
from ats_utils import analyze_resume
from ats.improvement.improvement_context import ImprovementContext
from ats.improvement.improvement_engine import generate_improvement_report
from file_handler import extract_text_from_file
from response_parser import parse_ai_response
from ui_components import display_analysis_dashboard, visible_ai_sections
from ui_builder import render_builder
from ui_landing import render_home
from styles import apply_builder_styles, apply_custom_styles
from ats.rewrite.batch_rewrite_engine import BatchRewriteEngine
from ats.rewrite.ollama_provider import OllamaProvider
from ats.rewrite.rewrite_styles import RewriteStyle

load_dotenv()

# The three things the app can be.  The landing page is the front door
# and the only one that is not a workspace; the other two are the work
# itself.  Home is listed first because it is where a session starts,
# not because it is the busiest screen.
MODE_HOME = "Home"
MODE_BUILD = "Build a resume"
MODE_ANALYZE = "Analyze a resume"


# ---------------------------------------------------------------------------
# Configuration boundary
# ---------------------------------------------------------------------------
#
# The environment decides the starting point; the session decides what
# the user picked.  Precedence is therefore
#
#     UI selection  >  environment variable  >  provider default
#
# Nothing is written back to os.environ, so a session change cannot
# leak into another browser tab or another run, and the provider
# classes keep owning the environment half of that precedence.


def _resolve_startup_provider() -> tuple[str, str | None]:
    """
    The provider the environment selects, plus the error to show when it
    selects something unsupported.

    resolve_ai_provider() raising on a bad AI_PROVIDER is correct for
    the library, but at the UI boundary it would abort the entire page
    with a traceback.  Here the failure becomes a message and the app
    falls back to the documented default so the rest of the page still
    works.
    """
    try:
        return resolve_ai_provider(), None
    except RuntimeError as exc:
        return DEFAULT_AI_PROVIDER, str(exc)


def _effective_model_for(provider: str) -> str:
    """
    The model a provider uses when the UI has not chosen one: its own
    environment variable if set, otherwise its hardcoded default.

    Delegates to create_text_generator() rather than re-reading the
    environment, so that precedence is defined in exactly one place.
    """
    return create_text_generator(provider).model


def _build_generator(
    provider: str,
    model: str,
) -> tuple[TextGenerator | None, str | None]:
    """
    Build the session's TextGenerator.

    Returns ``(generator, None)`` on success, or ``(None, message)`` when
    the provider cannot be resolved, so a configuration mistake is
    reported inside the page instead of escaping to the top of the
    script.
    """
    try:
        generator = create_text_generator(provider)
    except RuntimeError as exc:
        return None, str(exc)

    chosen = model.strip()

    if not chosen:
        return generator, None

    # Re-instantiate the same class with the model chosen in the UI, so
    # an explicit model= argument outranks the provider's environment
    # variable.  create_text_generator() owns provider dispatch and takes
    # no model argument, and reproducing its provider table here would
    # silently skip any provider added later.  Every provider reads its
    # API key from the environment in its own constructor, so nothing is
    # lost by rebuilding the object.
    return type(generator)(model=chosen), None


# API key environment variable per cloud provider, used only by the
# configuration status indicator.  Ollama is absent on purpose: it is
# local and needs no key.  The variable NAMES are already defined by
# ai_client; nothing here duplicates that, it just says which provider
# owns which one.
_PROVIDER_API_KEY_ENV = {
    "groq": GROQ_API_KEY_ENV,
    "gemini": GEMINI_API_KEY_ENV,
    "openrouter": OPENROUTER_API_KEY_ENV,
}


def _get_provider_configuration_status(
    provider: str,
) -> tuple[str, bool]:
    """
    Report whether *provider* is configured, as a label and a flag.

    The check is environment-only and never leaves the process.  A cloud
    provider is configured when its API key variable is present and
    non-blank; the key's value is used only for that test and never
    reaches the returned label, so it cannot be rendered by accident.

    Ollama is local, so it reports as configured without contacting a
    server.  A status line must not depend on an unreachable backend to
    be able to draw itself.
    """
    env_name = _PROVIDER_API_KEY_ENV.get(provider)

    if env_name is None:
        return "Configured — local Ollama", True

    configured = bool((os.environ.get(env_name) or "").strip())

    if configured:
        return "Configured", True

    return f"API key not configured ({env_name})", False


st.set_page_config(
    page_title="AI Resume & Cover Letter Optimizer",
    page_icon="📄",
    layout="wide"
)


# ---------------------------------------------------------------------------
# Where the session is
# ---------------------------------------------------------------------------
#
# The mode lives in st.session_state and nothing else decides it.  A
# session with no mode is on the landing page, which is what makes the
# front page the default rather than something the script has to opt out
# of.
#
# The landing page draws before anything else in this file, and that
# ordering is the point: no sidebar, no provider lookup, no
# create_text_generator call.  Someone opening the app with no API key
# set still sees the product, which is exactly the situation the builder
# already learned to survive.


def _enter(mode: str) -> None:
    """
    Put the session in *mode* and redraw.

    Routing lives here rather than in ui_landing: the landing page draws
    two buttons and reports which one was pressed, and only the
    composition root knows what a mode is or what it costs to enter one.
    """
    st.session_state["app_mode"] = mode
    st.rerun()


def _send_built_resume_to_analyzer(built_resume_text: str) -> None:
    """Prefill the Analyzer with a built resume and switch modes."""
    st.session_state["analyzer_resume_text"] = built_resume_text
    st.session_state.pop("last_analysis_result", None)
    st.session_state["_pending_app_mode"] = MODE_ANALYZE
    st.rerun()


pending_mode = st.session_state.pop("_pending_app_mode", None)
if pending_mode is not None:
    st.session_state["app_mode"] = pending_mode

app_mode = st.session_state.get("app_mode", MODE_HOME)

if app_mode == MODE_HOME:
    render_home(
        on_build=lambda: _enter(MODE_BUILD),
        on_optimize=lambda: _enter(MODE_ANALYZE),
    )
    st.stop()


apply_custom_styles()
startup_provider, provider_error = _resolve_startup_provider()

with st.sidebar:
    # Which workspace to run.  A radio rather than tabs because the two
    # halves are genuinely different tasks - one reads a resume you
    # already have, the other builds one - and because the builder needs
    # a session that outlives a rerun, which is exactly what
    # session_state already holds.  Above everything else in the sidebar
    # so the switch is visible without scrolling.
    #
    # The builder is listed first, and is the default here, because
    # someone already in a workspace has come to do something and the
    # builder is the longer and more useful of the two jobs.  The landing
    # page is what a session starts on; this switch only chooses between
    # the two workspaces.
    #
    # Set before the radio so that assigning the widget's own key is
    # legal: Streamlit refuses a write to a widget key once that widget
    # has been drawn in this run.
    if st.button("Back to home", use_container_width=True):
        _enter(MODE_HOME)

    app_mode = st.radio(
        "Mode",
        options=[MODE_BUILD, MODE_ANALYZE],
        key="app_mode",
    )


    if app_mode == MODE_ANALYZE:
        st.header("How to use")
        st.write("1. Upload or paste your resume.")
        st.write("2. Paste the job description.")
        st.write("3. Click Analyze Resume to run the analysis.")
        st.write(
        "4. Review your Resume Match Score, personalized recommendations, "
        "cover letter, interview questions, and downloadable report."
        )
        st.divider()

    st.header("Project Info")

    if app_mode == MODE_ANALYZE:
        fast_ats_only = st.toggle(
            "Fast ATS-only mode (skip AI)",
            value=False,
            key="fast_ats_only",
            help=(
                "Run instant deterministic ATS scoring and rule-based "
                "recommendations without calling an AI provider."
            ),
        )

        # Rewrite style only affects the analysis report, so it is not
        # offered in the builder, where no report is produced.
        rewrite_style = st.selectbox(
            "Rewrite Style",
            options=list(RewriteStyle),
            index=0,
            help="Choose how AI rewrites resume recommendations.",
        )
    else:
        fast_ats_only = False

    if provider_error:
        st.error(
            f"{provider_error}\n\n"
            f"Using {DEFAULT_AI_PROVIDER} for this session."
        )

    with st.expander("AI Settings", expanded=False):
        st.caption(
            "Applies to this session only. API keys are read from the "
            "environment and are never shown here."
        )

        selected_provider = st.selectbox(
            "AI Provider",
            options=list(SUPPORTED_AI_PROVIDERS),
            index=SUPPORTED_AI_PROVIDERS.index(startup_provider),
            key="ai_provider",
        )

        # Re-seed the model field whenever the selected provider
        # changes, so one provider's model is never carried into another
        # (switching OpenRouter -> Groq must not keep the OpenRouter
        # model).  Editing only the model leaves the marker untouched,
        # which preserves the user's choice.
        if st.session_state.get("ai_model_for_provider") != selected_provider:
            st.session_state["ai_model"] = _effective_model_for(
                selected_provider
            )
            st.session_state["ai_model_for_provider"] = selected_provider

        selected_model = st.text_input("Model", key="ai_model")

        # Drawn after the widgets so it always describes the selection
        # the user is actually looking at.  Recomputed every run, so it
        # follows a provider change without any extra state.
        status, is_configured = _get_provider_configuration_status(
            selected_provider
        )

        if is_configured:
            st.success(status)
        else:
            st.warning(status)

    st.write("Built with: Python + Streamlit")

# Composition root: the application selects the AI backend once and
# depends only on the provider/generator contracts from here on.
ai_provider = selected_provider

text_generator, generator_error = _build_generator(ai_provider, selected_model)

# The builder owns the rest of the page when it is selected.  st.stop()
# rather than an if/else around 250 lines, so the analysis screen keeps
# reading as one straight script and the two workspaces stay independent -
# the builder cannot reach an ATS result and the analyzer cannot reach a
# profile.
#
# This branch is deliberately ABOVE the "no generator" error below.  The
# builder does not need an AI provider: Interviewer.ask falls back to the
# written question whenever it cannot reach one, and a candidate filling
# in a form is not blocked by a missing API key.  The optimizer is the
# opposite case - every one of its outputs is generated, so with no
# provider there is nothing at all for it to show.
if app_mode == MODE_BUILD:
    # The builder's own stylesheet, drawn here rather than inside
    # ``render_builder`` so the composition root stays the only place that
    # decides how a workspace is themed.  Every rule in it is scoped to
    # the builder's container, so the optimizer below is untouched.
    apply_builder_styles()
    render_builder(
        text_generator,
        on_optimize_resume=_send_built_resume_to_analyzer,
    )
    st.stop()

if not fast_ats_only:
    if text_generator is None:
        st.error(
            f"❌ Unsupported AI provider '{ai_provider}'.\n\n"
            f"{generator_error}\n\n"
            "Choose a different provider in the AI Settings panel."
        )
        st.stop()

if fast_ats_only:
    ai_provider_label = "Deterministic ATS Engine (Fast Mode)"
elif text_generator is not None:
    ai_provider_label = f"{ai_provider.title()} ({text_generator.model})"
else:
    ai_provider_label = f"{ai_provider.title()} (Unavailable)"

st.markdown(
    f"""
    <div class="hero-card">
        <h1><span class="gradient-text">AI Resume</span> & Cover Letter Optimizer</h1>
        <p class="hero-subtitle">
        Upload your resume, compare it with a job description, receive a personalized Resume Match Score,
        identify missing skills and keywords, and generate tailored career insights—all powered by your configured AI provider.
        </p>
        <div class="pill-row">
            <span class="pill">⚡ {ai_provider_label}</span>
            <span class="pill">🎯 Resume Match Score</span>
            <span class="pill">📄 PDF / DOCX / TXT Upload</span>
            <span class="pill">💌 Cover Letter Generator</span>
        </div>
    </div>
    """,
    unsafe_allow_html=True
)

st.markdown("### Start Your Resume Analysis")

input_col1, input_col2 = st.columns(2)

with input_col1:
    with st.container(border=True):
        st.markdown(
            """
            <div class="card-title">📄 Resume</div>
            <div class="card-subtitle">
            Upload your resume or paste the text manually.
            Supported formats: TXT, PDF, DOCX.
            </div>
            """,
            unsafe_allow_html=True
        )

        uploaded_resume = st.file_uploader(
            "Upload resume file",
            type=["txt", "pdf", "docx"]
        )

        if uploaded_resume is not None:
            try:
                resume_text = extract_text_from_file(uploaded_resume)

                if resume_text.strip():
                    st.success("✅ Resume uploaded successfully.")
                else:
                    st.error(
                        "We couldn't extract text from this file.\n\n"
                        "Please try another PDF, DOCX, or TXT file, or paste your resume manually."
                    )
                    resume_text = ""

            except Exception:
                st.error(
                    "❌ Unable to read this file.\n\n"
                    "Please upload a valid PDF, DOCX, or TXT resume."
                )
                resume_text = ""
        else:
            resume_text = st.text_area(
                "Or paste your resume here",
                height=330,
                key="analyzer_resume_text",
                placeholder="Example: Education, skills, experience, projects..."
            )

with input_col2:
    with st.container(border=True):
        st.markdown(
            """
            <div class="card-title">💼 Job Description</div>
            <div class="card-subtitle">
            Paste the job description you want to compare your resume against.
            </div>
            """,
            unsafe_allow_html=True
        )

        uploaded_jd = st.file_uploader(
            "Upload job description file (optional)",
            type=["txt", "pdf", "docx"],
            key="jd_file_uploader",
        )

        if uploaded_jd is not None:
            try:
                job_description = extract_text_from_file(uploaded_jd)

                if job_description.strip():
                    st.success("✅ Job description uploaded successfully.")
                else:
                    st.error(
                        "We couldn't extract text from this file.\n\n"
                        "Please try another PDF, DOCX, or TXT file, or paste the job description manually."
                    )
                    job_description = ""

            except Exception:
                st.error(
                    "❌ Unable to read this file.\n\n"
                    "Please upload a valid PDF, DOCX, or TXT job description."
                )
                job_description = ""
        else:
            job_description = st.text_area(
                "Paste the job description here",
                height=330,
                key="analyzer_job_description",
                placeholder="Example: Responsibilities, required skills, qualifications..."
            )

with st.expander("Cover Letter Options (Optional)", expanded=False):
    cl_col1, cl_col2, cl_col3 = st.columns(3)
    with cl_col1:
        company_name = st.text_input("Company Name", key="cover_letter_company")
    with cl_col2:
        hiring_manager = st.text_input("Hiring Manager", key="cover_letter_hiring_manager")
    with cl_col3:
        cover_letter_tone = st.selectbox(
            "Cover Letter Tone",
            options=[
                "Default (Professional)",
                "Concise & Direct",
                "Confident & Impact-Focused",
                "Warm & Enthusiastic",
            ],
            index=0,
            key="cover_letter_tone",
        )

button_col1, button_col2, button_col3 = st.columns([1, 1, 1])

with button_col2:
    analyze_button = st.button(
        "🚀 Analyze Resume",
        type="primary",
        use_container_width=True
    )

st.markdown("<br>", unsafe_allow_html=True)

st.markdown(
    """
    <div class="feature-grid">
        <div class="feature-card">
            <div class="feature-icon">📊</div>
            <div class="feature-title">Resume Match Score</div>
            <div class="feature-text">
            See how closely your resume matches the job description based on relevant skills and keywords.
            </div>
        </div>
        <div class="feature-card">
            <div class="feature-icon">🔍</div>
            <div class="feature-title">Skill Gap Analysis</div>
            <div class="feature-text">
            Identify important skills and keywords that are missing from your resume.
            </div>
        </div>
        <div class="feature-card">
            <div class="feature-icon">💡</div>
            <div class="feature-title">Resume Improvements</div>
            <div class="feature-text">
            Receive actionable suggestions to strengthen your resume for the selected role.
            </div>
        </div>
        <div class="feature-card">
            <div class="feature-icon">💌</div>
            <div class="feature-title">Cover Letter</div>
            <div class="feature-text">Generate a tailored application letter.</div>
        </div>
        <div class="feature-card">
            <div class="feature-icon">🎤</div>
            <div class="feature-title">Interview Prep</div>
            <div class="feature-text">Prepare with likely interview questions.</div>
        </div>
    </div>
    """,
    unsafe_allow_html=True
)
current_signature = (
    resume_text,
    job_description,
    fast_ats_only,
    company_name,
    hiring_manager,
    cover_letter_tone,
)

if analyze_button:
    if not resume_text.strip() or not job_description.strip():
        st.warning("Please paste both your resume and the job description.")
    else:
        spinner_text = (
            "Running deterministic ATS analysis..."
            if fast_ats_only
            else "Analyzing your resume and generating personalized recommendations..."
        )
        with st.spinner(spinner_text):
            ats_result = analyze_resume(
                resume_text,
                job_description
            )

            improvement_context = ImprovementContext(
                resume=ats_result.resume,
                ats_result=ats_result,
                skill_match=ats_result.skill_match,
                formatting_metrics=ats_result.formatting_metrics,
            )

            improvement_report = generate_improvement_report(
                improvement_context,
            )

            validation_result = None
            validation_error = None

            if fast_ats_only:
                sections = {}
                result_provider_label = "Deterministic ATS Engine (Fast Mode)"
            else:
                # The rewrite engine reuses the generator selected above, so
                # every AI call in the app goes through the same backend.
                rewrite_engine = BatchRewriteEngine(
                    provider=OllamaProvider(text_generator),
                    rewrite_style=rewrite_style,
                    consolidate_categories=True,
                )

                improvement_report = rewrite_engine.rewrite_report(
                    improvement_report
                )

                ai_context = build_ai_context(
                    ats_result,
                    improvement_report,
                )

                prompt = build_resume_analysis_prompt(
                    resume_text,
                    job_description,
                    ai_context,
                    company_name=company_name,
                    hiring_manager=hiring_manager,
                    cover_letter_tone=cover_letter_tone,
                )

                try:
                    ai_response = text_generator.generate(prompt)

                    sections = parse_ai_response(ai_response)

                except Exception:
                    st.error(
                        f"❌ Unable to reach the {ai_provider_label} AI provider."
                        "\n\n"
                        "Please make sure:\n"
                        f"- {ai_provider_label} is configured correctly\n"
                        "- For cloud providers, the API key environment "
                        "variable is set\n"
                        "- For the local provider, the Ollama server is running "
                        "and accessible"
                    )
                    st.stop()

                # Deterministic, warning-only accuracy check on the AI output.
                # Only the sections the dashboard actually presents are checked:
                # the AI's hidden "Resume Improvement Suggestions" section is
                # replaced on screen by the deterministic report, so findings
                # there would describe content the user never sees.
                #
                # It never rewrites the analysis: a failure here is surfaced as a
                # warning so the user still sees the full result.
                try:
                    validation_result = validate_ai_sections(
                        visible_ai_sections(sections),
                        ats_result,
                        resume_text,
                    )
                except Exception as validation_failure:
                    validation_error = str(validation_failure)

                result_provider_label = ai_provider_label

        st.session_state["last_analysis_result"] = {
            "input_signature": current_signature,
            "fast_ats_only": fast_ats_only,
            "ats_score": ats_result.ats_score,
            "matched_skills": ats_result.matched_skills,
            "missing_skills": ats_result.missing_skills,
            "sections": sections,
            "improvement_report": improvement_report,
            "category_matches": ats_result.category_matches,
            "section_scores": ats_result.section_scores,
            "validation_result": validation_result,
            "validation_error": validation_error,
            "ai_provider_label": result_provider_label,
        }

saved_analysis = st.session_state.get("last_analysis_result")

if (
    saved_analysis is not None
    and saved_analysis.get("input_signature") == current_signature
):
    display_analysis_dashboard(
        saved_analysis["ats_score"],
        saved_analysis["matched_skills"],
        saved_analysis["missing_skills"],
        saved_analysis["sections"],
        saved_analysis["improvement_report"],
        category_matches=saved_analysis.get("category_matches"),
        validation_result=saved_analysis.get("validation_result"),
        validation_error=saved_analysis.get("validation_error"),
        section_scores=saved_analysis.get("section_scores"),
        ai_provider_label=saved_analysis.get("ai_provider_label"),
        fast_ats_only=saved_analysis.get("fast_ats_only", False),
    )
elif saved_analysis is not None and not analyze_button:
    st.info(
        "Your resume, job description, or analysis mode changed. "
        "Click **🚀 Analyze Resume** to run an updated analysis."
    )
elif not analyze_button:
    st.info(
        """
        ### 📊 Analysis Dashboard

        Your personalized AI resume analysis will appear here after you click **🚀 Analyze Resume**.

        **You'll receive:**

        ✅ Resume Match Score

        📋 Overall Match Summary

        ✅ Matching Skills & Keywords

        ⚠️ Missing Skills & Keywords

        💡 Personalized Resume Improvements

        💌 Tailored Cover Letter

        🎤 Interview Preparation Questions

        📄 Downloadable PDF Report
        """
    )


