import streamlit as st


def apply_custom_styles():
    st.markdown(
        """
        <style>
        .stApp {
            background:
                radial-gradient(circle at top left, rgba(37, 99, 235, 0.22), transparent 35%),
                radial-gradient(circle at top right, rgba(168, 85, 247, 0.18), transparent 35%),
                linear-gradient(135deg, #020617 0%, #0f172a 55%, #111827 100%);
            color: #f8fafc;
        }

        .block-container {
            padding-top: 2rem;
            padding-bottom: 3rem;
            max-width: 1400px;
        }

        h1 {
            font-size: 3.4rem !important;
            line-height: 1.1 !important;
            font-weight: 900 !important;
            letter-spacing: -0.04em;
        }

        .gradient-text {
            background: linear-gradient(90deg, #60a5fa, #a78bfa, #f472b6);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }

        .hero-card {
            padding: 2rem;
            border-radius: 24px;
            background: rgba(15, 23, 42, 0.72);
            border: 1px solid rgba(148, 163, 184, 0.18);
            box-shadow: 0 24px 80px rgba(0, 0, 0, 0.35);
            margin-bottom: 2rem;
        }

        .hero-subtitle {
            font-size: 1.1rem;
            color: #cbd5e1;
            max-width: 850px;
            margin-top: 0.8rem;
        }

        .pill-row {
            display: flex;
            gap: 0.7rem;
            flex-wrap: wrap;
            margin-top: 1.2rem;
        }

        .pill {
            padding: 0.45rem 0.8rem;
            border-radius: 999px;
            background: rgba(99, 102, 241, 0.16);
            border: 1px solid rgba(129, 140, 248, 0.35);
            color: #dbeafe;
            font-size: 0.9rem;
        }

        .input-card {
            padding: 1.4rem;
            border-radius: 22px;
            background: rgba(15, 23, 42, 0.74);
            border: 1px solid rgba(148, 163, 184, 0.20);
            box-shadow: 0 18px 60px rgba(0, 0, 0, 0.25);
            min-height: 560px;
        }

        .card-title {
            font-size: 1.45rem;
            font-weight: 800;
            margin-bottom: 0.25rem;
            color: #f8fafc;
        }

        .card-subtitle {
            color: #94a3b8;
            margin-bottom: 1rem;
        }

        .stTextArea textarea {
            background: rgba(30, 41, 59, 0.9) !important;
            color: #f8fafc !important;
            border: 1px solid rgba(148, 163, 184, 0.25) !important;
            border-radius: 16px !important;
        }

        .stFileUploader {
            background: rgba(30, 41, 59, 0.72);
            padding: 1rem;
            border-radius: 16px;
            border: 1px dashed rgba(148, 163, 184, 0.35);
        }

        .stButton button {
            background: linear-gradient(90deg, #2563eb, #7c3aed, #ec4899) !important;
            color: white !important;
            border: none !important;
            border-radius: 16px !important;
            padding: 0.85rem 1.8rem !important;
            font-weight: 800 !important;
            font-size: 1rem !important;
            box-shadow: 0 12px 35px rgba(124, 58, 237, 0.35);
        }

        .stButton button:hover {
            transform: translateY(-2px);
            box-shadow: 0 18px 45px rgba(236, 72, 153, 0.35);
        }

        .feature-grid {
            display: grid;
            grid-template-columns: repeat(5, 1fr);
            gap: 1rem;
            margin-top: 1.5rem;
            margin-bottom: 2rem;
        }

        .feature-card {
            padding: 1rem;
            border-radius: 18px;
            background: rgba(15, 23, 42, 0.72);
            border: 1px solid rgba(148, 163, 184, 0.18);
        }

        .feature-icon {
            font-size: 1.6rem;
        }

        .feature-title {
            font-weight: 800;
            margin-top: 0.5rem;
        }

        .feature-text {
            color: #94a3b8;
            font-size: 0.9rem;
        }

        div[data-testid="stMetric"] {
            background: rgba(15, 23, 42, 0.75);
            padding: 1rem;
            border-radius: 18px;
            border: 1px solid rgba(148, 163, 184, 0.20);
        }

        .stExpander {
            background: rgba(15, 23, 42, 0.70) !important;
            border-radius: 16px !important;
            border: 1px solid rgba(148, 163, 184, 0.20) !important;
        }

        .priority-badge {
            display: inline-flex;
            align-items: center;
            justify-content: center;
            padding: 0.3rem 0.55rem;
            border-radius: 999px;
            border: 1px solid rgba(148, 163, 184, 0.28);
            font-size: 0.78rem;
            font-weight: 800;
            white-space: nowrap;
        }

        .priority-high {
            background: rgba(239, 68, 68, 0.18);
            color: #fecaca;
            border-color: rgba(248, 113, 113, 0.42);
        }

        .priority-medium {
            background: rgba(245, 158, 11, 0.18);
            color: #fde68a;
            border-color: rgba(251, 191, 36, 0.42);
        }

        .priority-low {
            background: rgba(34, 197, 94, 0.16);
            color: #bbf7d0;
            border-color: rgba(74, 222, 128, 0.38);
        }

        .priority-default {
            background: rgba(148, 163, 184, 0.14);
            color: #e2e8f0;
        }

        .improvement-label {
            color: #94a3b8;
            font-size: 0.78rem;
            font-weight: 800;
            margin-top: 0.6rem;
            text-transform: uppercase;
        }

section[data-testid="stSidebar"] {
            background: rgba(2, 6, 23, 0.92);
            border-right: 1px solid rgba(148, 163, 184, 0.15);
        }
        </style>
        """,
        unsafe_allow_html=True
    )


def apply_builder_styles():
    """
    The Builder workspace, drawn as a light three-pane product surface.

    Scoped to ``div[class~="st-key-resumeai-builder"]`` - the container
    ``render_builder`` opens - and to the three pane keys inside it.  Every
    selector here is qualified by one of those, so none of it can reach the
    ATS optimizer, which draws through ``apply_custom_styles`` in the same
    run.  The dark rules above are left in place for the panels this
    workspace does not own yet; they are not being replaced, only worked
    around, and the builder goes light pane by pane as the migration
    finishes.

    No global element selectors and no ``data-testid`` selectors.  A bare
    ``button`` rule here would restyle the optimizer's buttons and the
    landing page's, and a ``data-testid`` rule would be scoped to a
    Streamlit implementation detail rather than to anything this module
    owns.  ``st-key-`` classes are the app's own handles on the widgets it
    drew, so they are the correct thing to hang a rule on.
    """
    st.markdown(
        """
        <style>
        /* -- The workspace frame ---------------------------------------- */

        /* A light surface for the whole builder, so the panes below can
           sit on paper rather than on the dark application theme. */
        div[class~="st-key-resumeai-builder"] {
            background:
                radial-gradient(circle at top right, rgba(37, 99, 235, 0.05), transparent 45%),
                linear-gradient(180deg, #f8fafc 0%, #f1f5f9 100%);
            border: 1px solid rgba(15, 23, 42, 0.08);
            border-radius: 20px;
            padding: 1.75rem 1.5rem;
            margin-top: 0.5rem;
        }

        /* -- The rail --------------------------------------------------- */

        div[class~="st-key-resumeai-nav"] {
            background: transparent;
            border-right: 1px solid rgba(15, 23, 42, 0.08);
            padding-right: 1rem;
        }

        /* Streamlit wraps each markdown body in its own p; the rail wants
           them tight together rather than a list of loose paragraphs. */
        div[class~="st-key-resumeai-nav"] p {
            margin: 0 0 0.15rem 0;
        }

        /* The wordmark, the one line in the rail that is not a value. */
        div[class~="st-key-resumeai-nav"] p:first-child {
            font-size: 1.05rem;
            letter-spacing: -0.01em;
            color: #0f172a;
            margin-bottom: 0.9rem;
        }

        /* The navigation labels.  Each is drawn in its own keyed container
           by _draw_nav rather than as markup inside a markdown body,
           because st.markdown escapes its HTML - a div written there
           reaches the browser as visible angle brackets.  A keyed
           container is the same handle the panes use, so the rail can be
           styled without the stylesheet ever being handed raw HTML. */
        div[class~="st-key-resumeai-nav-build"] p,
        div[class~="st-key-resumeai-nav-optimize"] p {
            font-size: 0.88rem;
            font-weight: 600;
            color: #475569;
            padding: 0.45rem 0.6rem;
            border-radius: 9px;
            border: 1px solid transparent;
            margin: 0 0 0.2rem 0;
        }

        /* The workspace the candidate is in.  Only one can be current at a
           time, so this is a position rather than a state. */
        div[class~="st-key-resumeai-nav-build"] p {
            background: #ffffff;
            border-color: rgba(37, 99, 235, 0.28);
            color: #1d4ed8;
        }

        /* The recorded-so-far counts sit under the progress bar, so they
           read as the same block of status rather than as content.  The
           nav links and the progress label are excluded by scoping to the
           counts' own paragraph markup. */
        div[class~="st-key-resumeai-nav"] p:not(:first-child) {
            font-size: 0.82rem;
            color: #64748b;
        }

        /* The progress bar: thin, blue, and quiet. */
        div[class~="st-key-resumeai-nav"] .stProgress {
            margin: 0.9rem 0 0.2rem 0;
        }

        div[class~="st-key-resumeai-nav"] .stProgress [role="progressbar"] > div > div {
            background: #2563eb;
        }

        /* -- The interview pane ----------------------------------------- */

        div[class~="st-key-resumeai-interview"] {
            background: #ffffff;
            border: 1px solid rgba(15, 23, 42, 0.08);
            border-radius: 16px;
            padding: 1.5rem 1.5rem 1.25rem 1.5rem;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
        }

        /* Generous whitespace around the question itself, so the answer
           box is the obvious place to go next. */
        div[class~="st-key-resumeai-interview"] h3 {
            color: #0f172a;
            letter-spacing: -0.02em;
            margin-bottom: 0.15rem;
        }

        div[class~="st-key-resumeai-interview"] p {
            color: #64748b;
        }

        /* The section eyebrow the question opens with. */
        div[class~="st-key-resumeai-interview"] h3 em {
            color: #2563eb;
            font-size: 0.78rem;
            font-style: normal;
            font-weight: 700;
            letter-spacing: 0.08em;
            text-transform: uppercase;
        }

        /* The question itself. */
        div[class~="st-key-resumeai-interview"] h3 strong {
            color: #0f172a;
            font-weight: 700;
            line-height: 1.35;
        }

        /* The answer box, and the yes/no control. */
        div[class~="st-key-resumeai-interview"] textarea {
            background: #f8fafc !important;
            color: #0f172a !important;
            border: 1px solid rgba(15, 23, 42, 0.14) !important;
            border-radius: 12px !important;
            padding: 0.75rem 0.85rem !important;
        }

        div[class~="st-key-resumeai-interview"] input[type="text"] {
            background: #f8fafc !important;
            color: #0f172a !important;
            border: 1px solid rgba(15, 23, 42, 0.14) !important;
            border-radius: 12px !important;
        }

        div[class~="st-key-resumeai-interview"] [role="radiogroup"] label {
            background: #f8fafc;
            border: 1px solid rgba(15, 23, 42, 0.12);
            border-radius: 12px;
            color: #334155;
            font-weight: 600;
        }

        /* The primary action.  The dark theme paints every button with a
           gradient; the one that actually advances the interview is the
           one that should look like the way forward.  Streamlit gives the
           form's submit button kind="primaryFormSubmit", which is what
           separates it from the secondary controls below. */
        div[class~="st-key-resumeai-interview"] button[kind="primaryFormSubmit"] {
            background: #2563eb !important;
            color: #ffffff !important;
            border: none !important;
            border-radius: 12px !important;
            box-shadow: 0 6px 18px rgba(37, 99, 235, 0.28) !important;
            font-weight: 700 !important;
        }

        /* Everything else in the pane is a control for going back or
           starting again: present, but deliberately quieter than the
           action above.  Streamlit marks those kind="secondary". */
        div[class~="st-key-resumeai-interview"] button[kind="secondary"] {
            background: #ffffff !important;
            color: #475569 !important;
            border: 1px solid rgba(15, 23, 42, 0.12) !important;
            border-radius: 10px !important;
            font-size: 0.84rem !important;
            font-weight: 600 !important;
            box-shadow: none !important;
        }

        div[class~="st-key-resumeai-interview"] button[kind="secondary"]:hover {
            border-color: rgba(37, 99, 235, 0.40) !important;
            color: #1d4ed8 !important;
            box-shadow: none !important;
        }

        /* The pane still carries the dark theme's button rules above it, so
           the hover lift is withdrawn here or the two fight. */
        div[class~="st-key-resumeai-interview"] button:hover {
            transform: none !important;
        }

        div[class~="st-key-resumeai-interview"] hr {
            border-color: rgba(15, 23, 42, 0.08);
        }

        /* -- The preview pane ------------------------------------------- */

        div[class~="st-key-resumeai-preview"] {
            background: #ffffff;
            border: 1px solid rgba(15, 23, 42, 0.08);
            border-radius: 16px;
            padding: 1.25rem 1.25rem 1.25rem 1.25rem;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
        }

        /* The document sits on its own neutral ground, visibly separate
           from the panels around it. */
        div[class~="st-key-resumeai-preview"] iframe {
            background: #e2e8f0;
            border: 1px solid rgba(15, 23, 42, 0.10);
            border-radius: 12px;
        }

        div[class~="st-key-resumeai-preview"] h3 {
            color: #0f172a;
            letter-spacing: -0.02em;
        }

        div[class~="st-key-resumeai-preview"] p {
            color: #64748b;
        }

        div[class~="st-key-resumeai-preview"] button[kind="secondary"] {
            background: #ffffff !important;
            color: #334155 !important;
            border: 1px solid rgba(15, 23, 42, 0.12) !important;
            border-radius: 10px !important;
            font-weight: 600 !important;
            box-shadow: none !important;
        }

        /* -- Light text inside the panes -------------------------------- */

        /* The dark theme sets the page text colour on .stApp; every
           element this workspace draws inherits it, so it is restated
           once here rather than on each rule above. */
        div[class~="st-key-resumeai-builder"] p,
        div[class~="st-key-resumeai-builder"] li,
        div[class~="st-key-resumeai-builder"] label {
            color: #334155;
        }

        div[class~="st-key-resumeai-builder"] strong {
            color: #0f172a;
        }
        </style>
        """,
        unsafe_allow_html=True
    )
