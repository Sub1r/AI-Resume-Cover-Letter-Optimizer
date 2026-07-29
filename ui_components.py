import streamlit as st
from report_generator import generate_pdf_report


def display_category_matches(category_matches):
    """
    Display skill category analysis.

    Parameters
    ----------
    category_matches : list[CategoryMatch]
    """

    if not category_matches:
        return

    st.subheader("📂 Skill Category Analysis")

    for category in category_matches.values():

        with st.expander(
            f"{category.category.title()} ({category.score:.0f}% Match)",
            expanded=False
        ):

            col1, col2 = st.columns(2)

            with col1:
                st.markdown("### ✅ Matched")

                if category.matched:
                    for skill in sorted(category.matched):
                        st.success(skill)
                else:
                    st.caption("None")

            with col2:
                st.markdown("### ❌ Missing")

                if category.missing:
                    for skill in sorted(category.missing):
                        st.error(skill)
                else:
                    st.caption("None")

            progress = max(0.0, min(category.score / 100, 1.0))
            st.progress(progress)

            total_required = len(category.matched) + len(category.missing)

            st.caption(
                f"{len(category.matched)} of "
                f"{total_required} skills matched"
            )


def display_tags(items, limit=15):
    """
    Display keywords as visual badges with an expandable section
    when the list exceeds the display limit.
    """
    if not items:
        st.info("No keywords found.")
        return

    # Display the first set of keywords
    visible = items[:limit]
    st.markdown(" ".join(f"`{item}`" for item in visible))

    # Display all keywords inside an expander if there are more
    if len(items) > limit:
        with st.expander(f"View all {len(items)} keywords"):
            st.markdown(" ".join(f"`{item}`" for item in items))


def display_section(title, content, icon="📌", expanded=True):
    """
    Display a reusable analysis section.
    """
    with st.expander(f"{icon} {title}", expanded=expanded):
        if content:
            st.markdown(content)
        else:
            st.info("No information available.")


def display_analysis_dashboard(
    ats_score,
    matched_keywords,
    missing_keywords,
    sections,
    ai_response,
    category_matches=None
):
    st.divider()

    st.subheader("📊 Resume Analysis Dashboard")

    st.success(
        "Resume analysis completed successfully! Review your personalized insights below."
    )

    # ==========================
    # Score + Keyword Overview
    # ==========================

    score_col, keyword_col = st.columns(2)

    with score_col:
        with st.container(border=True):

            st.metric(
                label="Keyword Match Score",
                value=f"{ats_score}/100"
            )

            progress_value = max(0.0, min(ats_score / 100, 1.0))
            st.progress(progress_value)

            with st.expander("ℹ️ What is ATS and what does this score mean?"):
                st.markdown("""
### What is an ATS?

An **Applicant Tracking System (ATS)** is software used by many employers to organize and search job applications. It often scans resumes for relevant skills, keywords, and job-related information before a recruiter reviews them.

### How is this score calculated?

This application compares the **skills, technologies, and keywords** in your resume with those found in the job description.

A higher score generally means your resume contains more of the terms that appear in the job posting.

### Current Version

The ATS score shown in this application is based on the evaluation features currently implemented.

At present, the score primarily reflects **technical skills and keyword matching** against the job description.

Future updates will expand the ATS score to include additional factors such as:

- Professional experience
- Projects
- Education
- Certifications
- Soft skills
- Resume formatting

As these modules are implemented, the ATS score will become a more comprehensive representation of resume quality.
""")

    with keyword_col:
        with st.container(border=True):

            st.write("### ✅ Matching Skills & Keywords")
            display_tags(matched_keywords)

            st.write("### ⚠️ Missing Skills & Keywords")
            display_tags(missing_keywords)

    st.divider()

    # ==========================
    # Skill Category Analysis
    # ==========================

    display_category_matches(category_matches)

    st.divider()

    # ==========================
    # Detailed Analysis
    # ==========================

    display_section(
        "Overall Match Summary",
        sections.get("Match Score"),
        "📋",
        True
    )

    display_section(
        "Strong Matches",
        sections.get("Strong Matches"),
        "✅",
        True
    )

    display_section(
        "Missing Skills & Keywords",
        sections.get("Missing Skills or Keywords"),
        "⚠️",
        True
    )

    display_section(
        "Resume Improvement Suggestions",
        sections.get("Resume Improvement Suggestions"),
        "💡",
        True
    )

    display_section(
        "Tailored Cover Letter",
        sections.get("Tailored Cover Letter"),
        "💌",
        False
    )

    display_section(
        "Interview Preparation Questions",
        sections.get("Interview Preparation Questions"),
        "🎤",
        False
    )

    st.divider()

    # ==========================
    # PDF Report
    # ==========================

    pdf_report = generate_pdf_report(
        title="AI Resume & Cover Letter Optimizer",
        content=ai_response
    )

    with st.container(border=True):

        st.write("### 📄 Export Your Report")

        st.download_button(
            label="Download Professional PDF Report",
            data=pdf_report,
            file_name="resume_analysis_report.pdf",
            mime="application/pdf",
            use_container_width=True
        )

    st.divider()

    st.caption(
        "Built with ❤️ using Python, Streamlit, and Ollama (llama3.2:3b)"
    )