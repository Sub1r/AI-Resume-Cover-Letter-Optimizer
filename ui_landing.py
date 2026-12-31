"""
The ResumeAI landing page.

A front page, not a utility screen.  The builder opens with a form and the
optimizer opens with a file uploader, so neither of them is a place to
decide what the product is; this is.  It answers one question - which of
the two jobs do you have - and hands the session to the workspace that
does it.

Two consequences shaped this module.

It needs no AI provider.  The builder copes without one, and the landing
page has less to do than either workspace, so nothing here constructs or
inspects a generator.  That is why ``render_home`` takes no model
argument: a landing page that had to resolve a provider would draw
nothing for anyone whose key was unset.

It owns no routing.  ``on_build`` and ``on_optimize`` are handed in by
the composition root, which is the only place that knows what "build
mode" means.  This module draws two buttons and reports which one was
pressed.

The styles are scoped and self-contained: ``.resumeai-home`` and the
``st-key-`` containers the widgets are drawn into.  Nothing here restyles
a Streamlit heading or button globally, and none of it reaches the
application theme, because ``styles.apply_custom_styles`` is not called
on this screen.  The page is light while the workspaces are dark, and
neither has to know about the other.

The one rule that reaches outside ``.resumeai-home`` - the Streamlit
header - is guarded by ``body:has(.resumeai-home)``, so it can only ever
match while this page is the one on screen.  A browser that does not
support ``:has()`` keeps the header, which is a cosmetic loss; a
browser that does cannot restyle the Builder or the Optimizer by
accident, which is not.
"""

from __future__ import annotations

import streamlit as st

# ---------------------------------------------------------------------------
# Copy
# ---------------------------------------------------------------------------
#
# Named rather than written inline, so a test can assert on the string
# the page actually shows instead of a fragment of the markup around it.

# The wordmark is one name with the last two letters accented, so the
# accent is named and the whole is built from it rather than the whole
# being named and the accent typed out again beside it.  Two literals
# that have to agree is how a wordmark ends up saying ResumeAl one day.
BRAND_ACCENT = "AI"

BRAND = "Resume" + BRAND_ACCENT

BADGE = "AI Resume Builder"

HEADLINE_TOP = "Your resume starts"

HEADLINE_BOTTOM = "with a conversation."

SUPPORTING_TEXT = (
    "Answer a few simple questions about your experience, skills and "
    "goals. Our AI will turn your answers into a professional, tailored "
    "resume."
)

SUPPORTING_FOOT = (
    "No templates to fill in, no blank page to stare at - just a "
    "conversation, and a resume at the end of it."
)

BUILD_CTA = "Build My Resume →"

OPTIMIZE_CTA = "Optimize an Existing Resume →"

GET_STARTED_CTA = "Get started"

# Navigation is presentation only.  Sign in, pricing and the other pages
# are not part of this release, so they are drawn as labels rather than
# as buttons that would promise somewhere to go.
NAV_LINKS = ("Home", "Resume Builder", "ATS Optimizer", "Privacy-First")

VALUE_PROPOSITIONS = (
    ("Simple conversation", "No writing experience needed"),
    ("Professional results", "Clean, modern, ATS-friendly"),
    ("Tailored to your goals", "Built with the power of AI"),
)

HOW_IT_WORKS_STEPS = (
    (
        "1",
        "Build or Upload",
        "Create a resume by conversation or upload an existing PDF, DOCX, or TXT.",
    ),
    (
        "2",
        "Deterministic ATS Audit",
        "Score skills, experience, projects, education, certs, and formatting transparently.",
    ),
    (
        "3",
        "Grounded AI & Export",
        "Get factual, non-fabricated insights, tailored cover letters, and PDF/DOCX exports.",
    ),
)


# ---------------------------------------------------------------------------
# Styles
# ---------------------------------------------------------------------------
#
# Light page, dark ink, one blue.  The page background and the theme
# variables live here rather than in ``styles``, which owns the dark
# workspaces - this stylesheet is only ever emitted on this screen, so
# the two cannot collide and neither has to know about the other.
#
# One font stack, named once.  The reference calls for a geometric sans
# that this project does not ship, so asking for it by name would mean
# the page renders in whatever the browser falls back to and the
# hierarchy quietly changes between machines.  The stack below leads
# with the font the rest of the app already uses and falls back through
# the platform UI faces, so the landing page matches the Builder rather
# than looking imported.

_LANDING_CSS = """
<style>
:root {
    --resumeai-ink: #0b1220;
    --resumeai-muted: #5b6b84;
    --resumeai-blue: #2563eb;
    --resumeai-blue-dark: #1d4ed8;
    --resumeai-line: #e6ebf5;
    --resumeai-surface: #ffffff;
    --resumeai-font: "Source Sans Pro", "Source Sans 3", -apple-system,
        BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
}

:root {
    --primary-color: #2563eb;
    --background-color: #ffffff;
    --secondary-background-color: #f7f9fd;
    --text-color: #0b1220;
    --border-color: #e6ebf5;
}

/* -- the landing canvas --------------------------------------------------- */

.stApp {
    background:
        radial-gradient(760px 420px at 14% 8%, rgba(37, 99, 235, 0.14),
            transparent 64%),
        radial-gradient(640px 380px at 88% 2%, rgba(139, 92, 246, 0.12),
            transparent 62%),
        linear-gradient(180deg, #ffffff 0%, #f7faff 100%);
    color: var(--resumeai-ink);
}

.block-container {
    padding-top: 1.1rem;
    padding-bottom: 2.4rem;
    max-width: 1240px;
}

.resumeai-home {
    font-family: var(--resumeai-font);
    color: var(--resumeai-ink);
    letter-spacing: -0.011em;
}

/* -- framework chrome, this screen only ----------------------------------- */

/* The dark Streamlit bar sits above a white page and eats the top of the
   composition.  :has() on the page's own root class is what makes this
   safe: the rule matches only while a landing page is on screen, so the
   Builder and the Optimizer keep their header. */
body:has(.resumeai-home) header[data-testid="stHeader"] {
    display: none;
}

body:has(.resumeai-home) [data-testid="stMain"] {
    padding-top: 0;
}

/* -- navigation ---------------------------------------------------------- */

/* Matched on the whole class token, not with [class*=].  Streamlit
   writes the st-key- class into the middle of the container's class
   list, so neither an anchored prefix nor a substring is reliable -
   and "st-key-resumeai-nav" is a prefix of "st-key-resumeai-nav-start",
   so a substring would style the Get started button as though it were
   the bar itself and inflate the row by its margin and padding.  This is
   also why the nav rule reads the way it does rather than the shorter
   substring form. */div[class~="st-key-resumeai-nav"] {
    border-bottom: 1px solid var(--resumeai-line);
    padding-bottom: 0.8rem;
    margin-bottom: 2.6rem;
}

div[class~="st-key-resumeai-nav"] [data-testid="stHorizontalBlock"] {
    align-items: center;
}

.resumeai-brand {
    font-size: 1.15rem;
    font-weight: 800;
    letter-spacing: -0.03em;
    color: var(--resumeai-ink);
    line-height: 1.2;
}

.resumeai-brand span {
    color: var(--resumeai-blue);
}

.resumeai-nav-links {
    display: flex;
    gap: 1.5rem;
    font-size: 0.88rem;
    color: var(--resumeai-muted);
    white-space: nowrap;
}

.resumeai-nav-links b {
    color: var(--resumeai-ink);
    font-weight: 600;
}

/* -- hero ---------------------------------------------------------------- */

.resumeai-badge {
    display: inline-flex;
    align-items: center;
    gap: 0.5rem;
    padding: 0.34rem 0.8rem;
    border-radius: 999px;
    background: rgba(37, 99, 235, 0.08);
    border: 1px solid rgba(37, 99, 235, 0.18);
    color: var(--resumeai-blue-dark);
    font-size: 0.76rem;
    font-weight: 700;
    letter-spacing: 0.01em;
}

.resumeai-badge i {
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: var(--resumeai-blue);
    display: inline-block;
}

.resumeai-headline {
    font-size: 2.9rem;
    line-height: 1.1;
    font-weight: 800;
    letter-spacing: -0.04em;
    color: var(--resumeai-ink);
    margin: 0.9rem 0 0;
}

.resumeai-headline em {
    font-style: normal;
    background: linear-gradient(92deg, #2563eb 10%, #7c5cf0 90%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
}

.resumeai-subtext {
    font-size: 1.02rem;
    line-height: 1.62;
    color: var(--resumeai-muted);
    max-width: 31rem;
    margin: 1rem 0 0;
}

.resumeai-subfoot {
    font-size: 0.94rem;
    line-height: 1.6;
    color: var(--resumeai-muted);
    max-width: 31rem;
    margin: 0.7rem 0 0;
}

/* -- buttons, scoped to the containers they are drawn into --------------- */

/* The gap between the supporting copy and the primary call to action is
   the one piece of spacing the reader feels rather than sees, so it is
   set on the container rather than left to the paragraph's margin. */
div[class~="st-key-resumeai-cta-primary"] {
    margin-top: 2.1rem;
}

div[class~="st-key-resumeai-cta-secondary"] {
    margin-top: 0.8rem;
}

div[class~="st-key-resumeai-cta-primary"] button,
div[class~="st-key-resumeai-nav-start"] button {
    background: linear-gradient(180deg, #2f6bf6, #2563eb);
    color: #ffffff;
    border: 1px solid var(--resumeai-blue);
    border-radius: 12px;
    padding: 0.66rem 1.35rem;
    min-width: 15.5rem;
    font-family: var(--resumeai-font);
    font-size: 0.98rem;
    font-weight: 700;
    letter-spacing: -0.01em;
    box-shadow: 0 16px 32px -18px rgba(37, 99, 235, 0.85);
    transition: transform 0.12s ease, box-shadow 0.12s ease;
}

div[class~="st-key-resumeai-cta-primary"] button:hover,
div[class~="st-key-resumeai-nav-start"] button:hover {
    color: #ffffff;
    background: linear-gradient(180deg, #3a74f7, #1d4ed8);
    border-color: var(--resumeai-blue-dark);
    transform: translateY(-1px);
    box-shadow: 0 20px 36px -18px rgba(37, 99, 235, 0.95);
}

div[class~="st-key-resumeai-cta-secondary"] button {
    background: var(--resumeai-surface);
    color: var(--resumeai-ink);
    border: 1px solid #dfe6f2;
    border-radius: 12px;
    padding: 0.66rem 1.35rem;
    min-width: 15.5rem;
    font-family: var(--resumeai-font);
    font-size: 0.98rem;
    font-weight: 600;
    letter-spacing: -0.01em;
    box-shadow: 0 10px 26px -20px rgba(15, 23, 42, 0.6);
    transition: transform 0.12s ease, border-color 0.12s ease;
}

div[class~="st-key-resumeai-cta-secondary"] button:hover {
    color: var(--resumeai-ink);
    background: #fbfcff;
    border-color: #c7d5ee;
    transform: translateY(-1px);
}

div[class~="st-key-resumeai-nav-start"] button {
    min-width: 0;
    width: auto !important;
    padding: 0.34rem 0.85rem;
    font-size: 0.84rem;
    border-radius: 9px;
}

/* -- hero layout --------------------------------------------------------- */

/* Top aligned rather than centred.  The illustration is a document, and
   a document that floats in the middle of its own column reads as a
   mistake; anchoring both columns to the same top edge is also what
   the reference does. */
div[class~="st-key-resumeai-hero"] [data-testid="stHorizontalBlock"] {
    align-items: flex-start;
    gap: 2.75rem;
}

/* -- hero visual --------------------------------------------------------- */

.resumeai-hero-visual {
    position: relative;
    padding: 1.5rem 0 2.6rem;
}

.resumeai-doc {
    position: relative;
    background: var(--resumeai-surface);
    border: 1px solid var(--resumeai-line);
    border-radius: 20px;
    padding: 1.4rem 1.5rem 1.5rem;
    box-shadow:
        0 30px 60px -30px rgba(15, 23, 42, 0.26),
        0 2px 8px -4px rgba(15, 23, 42, 0.08);
}

.resumeai-doc::before {
    content: "";
    position: absolute;
    inset: 0;
    border-radius: 20px;
    background: linear-gradient(160deg, rgba(37, 99, 235, 0.05),
        rgba(124, 92, 240, 0.04) 45%, transparent 70%);
    pointer-events: none;
}

.resumeai-doc-name {
    font-size: 1.12rem;
    font-weight: 800;
    letter-spacing: -0.02em;
    color: var(--resumeai-ink);
}

.resumeai-doc-meta {
    font-size: 0.76rem;
    color: var(--resumeai-muted);
    margin-top: 0.2rem;
}

.resumeai-doc-section {
    margin-top: 0.95rem;
}

.resumeai-doc-heading {
    font-size: 0.62rem;
    font-weight: 800;
    letter-spacing: 0.14em;
    color: var(--resumeai-blue);
    border-bottom: 1px solid var(--resumeai-line);
    padding-bottom: 0.3rem;
}

.resumeai-doc-row {
    display: flex;
    justify-content: space-between;
    font-size: 0.82rem;
    margin-top: 0.6rem;
    gap: 1rem;
}

.resumeai-doc-strong {
    font-weight: 700;
    color: var(--resumeai-ink);
}

.resumeai-doc-muted {
    color: var(--resumeai-muted);
    font-size: 0.74rem;
    white-space: nowrap;
}

.resumeai-doc-bullet {
    font-size: 0.79rem;
    color: #475569;
    line-height: 1.5;
    margin-top: 0.35rem;
    padding-left: 0.8rem;
    position: relative;
}

.resumeai-doc-bullet::before {
    content: "";
    position: absolute;
    left: 0;
    top: 0.52rem;
    width: 4px;
    height: 4px;
    border-radius: 50%;
    background: #c7d2fe;
}

.resumeai-doc-typing {
    display: inline-block;
    width: 88px;
    height: 8px;
    border-radius: 999px;
    background: linear-gradient(90deg, #dbe3f5 0%, #93b4fb 45%, #dbe3f5 90%);
    background-size: 200% 100%;
    animation: resumeai-shimmer 2.4s ease-in-out infinite;
    vertical-align: middle;
}

@keyframes resumeai-shimmer {
    0% { background-position: 120% 0; }
    100% { background-position: -20% 0; }
}

.resumeai-doc-skills {
    display: flex;
    flex-wrap: wrap;
    gap: 0.35rem;
    margin-top: 0.55rem;
}

.resumeai-doc-skill {
    font-size: 0.7rem;
    font-weight: 600;
    color: #3b4d6b;
    background: #f2f6ff;
    border: 1px solid #e0e9fb;
    border-radius: 999px;
    padding: 0.18rem 0.55rem;
}

.resumeai-float-card {
    position: absolute;
    left: 0;
    bottom: 0;
    display: flex;
    align-items: center;
    gap: 0.7rem;
    background: var(--resumeai-surface);
    border: 1px solid var(--resumeai-line);
    border-radius: 16px;
    padding: 0.7rem 0.95rem;
    box-shadow: 0 22px 44px -26px rgba(15, 23, 42, 0.35);
}

.resumeai-float-dot {
    width: 26px;
    height: 26px;
    border-radius: 9px;
    background: linear-gradient(140deg, #2563eb, #7c5cf0);
    flex: none;
}

.resumeai-float-title {
    display: block;
    font-size: 0.84rem;
    font-weight: 700;
    color: var(--resumeai-ink);
    line-height: 1.2;
}

.resumeai-float-text {
    display: block;
    font-size: 0.72rem;
    color: var(--resumeai-muted);
    margin-top: 0.15rem;
}

/* -- value propositions -------------------------------------------------- */

div[class~="st-key-resumeai-values"] {
    margin-top: 1.6rem;
    padding-top: 1.7rem;
    border-top: 1px solid var(--resumeai-line);
}

.resumeai-value-grid {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 1rem;
    margin-top: 0;
}

.resumeai-value-card {
    background: var(--resumeai-surface);
    border: 1px solid var(--resumeai-line);
    border-radius: 16px;
    padding: 0.95rem 1.05rem;
    box-shadow: 0 18px 40px -32px rgba(15, 23, 42, 0.35);
}

.resumeai-value-icon {
    width: 28px;
    height: 28px;
    border-radius: 9px;
    background: rgba(37, 99, 235, 0.08);
    border: 1px solid rgba(37, 99, 235, 0.14);
    display: flex;
    align-items: center;
    justify-content: center;
}

.resumeai-value-title {
    font-size: 0.94rem;
    font-weight: 700;
    color: var(--resumeai-ink);
    margin-top: 0.7rem;
}

.resumeai-value-text {
    font-size: 0.85rem;
    line-height: 1.5;
    color: var(--resumeai-muted);
    margin-top: 0.25rem;
}

/* -- how it works -------------------------------------------------------- */

div[class~="st-key-resumeai-steps"] {
    margin-top: 1.4rem;
    padding-top: 1.4rem;
    border-top: 1px solid var(--resumeai-line);
}

.resumeai-steps-heading {
    font-size: 0.78rem;
    font-weight: 800;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: var(--resumeai-blue);
    margin-bottom: 0.85rem;
}

.resumeai-steps-grid {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 1rem;
}

.resumeai-step-card {
    background: var(--resumeai-surface);
    border: 1px solid var(--resumeai-line);
    border-radius: 16px;
    padding: 0.95rem 1.05rem;
}

.resumeai-step-num {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 24px;
    height: 24px;
    border-radius: 8px;
    background: rgba(37, 99, 235, 0.1);
    color: var(--resumeai-blue-dark);
    font-size: 0.78rem;
    font-weight: 800;
}

.resumeai-step-title {
    font-size: 0.94rem;
    font-weight: 700;
    color: var(--resumeai-ink);
    margin-top: 0.55rem;
}

.resumeai-step-text {
    font-size: 0.84rem;
    line-height: 1.5;
    color: var(--resumeai-muted);
    margin-top: 0.2rem;
}

@media (max-width: 900px) {
    .resumeai-value-grid { grid-template-columns: 1fr; }
    .resumeai-steps-grid { grid-template-columns: 1fr; }
    .resumeai-headline { font-size: 2.2rem; }
    div[class~="st-key-resumeai-cta-primary"] button,
    div[class~="st-key-resumeai-cta-secondary"] button { min-width: 0; }
}
</style>
"""


def apply_landing_styles() -> None:
    """
    Draw the landing stylesheet.

    Called by ``render_home`` rather than by app.py so the page cannot be
    rendered without it.  Emitted only on this screen: the workspaces call
    ``styles.apply_custom_styles`` instead, and the two never share a run.
    """
    st.markdown(_LANDING_CSS, unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Page
# ---------------------------------------------------------------------------

def render_home(on_build, on_optimize) -> None:
    """
    Draw the landing page.

    ``on_build`` and ``on_optimize`` are called with no arguments when
    their button is pressed.  They are expected to switch the session's
    mode and redraw; this module neither knows nor stores what a mode is.

    No provider argument, deliberately.  Nothing on this screen needs a
    model, and asking for one would mean a candidate without an API key
    could not see the product at all.
    """
    apply_landing_styles()

    _draw_nav(on_build)
    _draw_hero(on_build, on_optimize)
    _draw_value_propositions()
    _draw_how_it_works()


def _draw_nav(on_build) -> None:
    """
    The navigation bar.

    The highlights are presentation labels, not buttons; "Get started" is
    the one real action in the bar and opens the builder.
    """
    with st.container(key="resumeai-nav"):
        brand, links, start = st.columns([1.1, 3.8, 0.9])

        with brand:
            st.markdown(
                f'<div class="resumeai-home resumeai-brand">'
                f'{BRAND[:-len(BRAND_ACCENT)]}'
                f"<span>{BRAND_ACCENT}</span></div>",
                unsafe_allow_html=True,
            )

        with links:
            items = " · ".join(
                f"<b>{link}</b>" if index == 0 else link
                for index, link in enumerate(NAV_LINKS)
            )
            st.markdown(
                f'<div class="resumeai-home resumeai-nav-links">{items}</div>',
                unsafe_allow_html=True,
            )

        with start:
            with st.container(key="resumeai-nav-start"):
                if st.button(GET_STARTED_CTA, use_container_width=True):
                    on_build()


def _draw_hero(on_build, on_optimize) -> None:
    """Badge, headline, the two calls to action, and the resume visual."""
    with st.container(key="resumeai-hero"):
        # Top aligned rather than centred: both columns start at the same
        # y, which is what keeps the headline off the vertical middle of
        # a column twice its own height.
        content, visual = st.columns(
            [1.02, 0.98], gap="large", vertical_alignment="top"
        )

        with content:
            st.markdown(
                '<div class="resumeai-home resumeai-badge">'
                f"<i></i>{BADGE}</div>",
                unsafe_allow_html=True,
            )

            st.markdown(
                '<div class="resumeai-home resumeai-headline">'
                f"{HEADLINE_TOP}<br><em>{HEADLINE_BOTTOM}</em></div>",
                unsafe_allow_html=True,
            )

            st.markdown(
                '<div class="resumeai-home resumeai-subtext">'
                f"{SUPPORTING_TEXT}</div>",
                unsafe_allow_html=True,
            )

            st.markdown(
                '<div class="resumeai-home resumeai-subfoot">'
                f"{SUPPORTING_FOOT}</div>",
                unsafe_allow_html=True,
            )

            with st.container(key="resumeai-cta-primary"):
                if st.button(
                    BUILD_CTA,
                    type="primary",
                    width="content",
                ):
                    on_build()

            with st.container(key="resumeai-cta-secondary"):
                if st.button(
                    OPTIMIZE_CTA,
                    width="content",
                ):
                    on_optimize()

        with visual:
            st.markdown(_hero_visual(), unsafe_allow_html=True)


def _draw_value_propositions() -> None:
    """The three promises, as a grid of cards below the hero."""
    with st.container(key="resumeai-values"):
        st.markdown(_value_grid(), unsafe_allow_html=True)


def _draw_how_it_works() -> None:
    """Compact 3-step overview strip below the value propositions."""
    with st.container(key="resumeai-steps"):
        st.markdown(_steps_strip(), unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Markup
# ---------------------------------------------------------------------------
#
# Everything below is written as indented, readable template literals and
# flattened by _flat() on the way out.
#
# The reason is not preference.  st.markdown parses its argument as
# Markdown even with unsafe_allow_html, and in Markdown a blank line ends
# a raw-HTML block while four spaces of leading indentation opens a
# literal code block.  A template literal indented the way anyone would
# naturally write one therefore arrives at the reader as an escaped
# <pre> of its own source: the document illustration used to render as a
# screenshot of HTML.  _flat() drops the blank lines and the indentation
# so the whole figure is one uninterrupted HTML block, and the file stays
# readable while the page stays markup.

_ICONS = (
    # A conversation, a checked document, and a spark.
    '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" '
    'stroke="#2563eb" stroke-width="2" stroke-linecap="round" '
    'stroke-linejoin="round"><path d="M21 12a8 8 0 0 1-8 8H7l-4 3V6a2 2 0 0 1 2-2h8a8 8 0 0 1 8 8z"/></svg>',
    '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" '
    'stroke="#2563eb" stroke-width="2" stroke-linecap="round" '
    'stroke-linejoin="round"><path d="M14 3v5h5"/><path d="M6 3h8l5 5v13H6z"/>'
    '<path d="M9 14l2 2 4-4"/></svg>',
    '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" '
    'stroke="#2563eb" stroke-width="2" stroke-linecap="round" '
    'stroke-linejoin="round"><path d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9z"/>'
    "</svg>",
)


def _flat(markup: str) -> str:
    """
    Return *markup* as one uninterrupted run of HTML.

    Strips every line's leading whitespace and drops the blank lines, so
    Markdown cannot find either a code block or an early end to the raw
    HTML block.  Indentation inside the document is carried by the CSS
    rather than by the source, which is why losing it here costs nothing
    visually.
    """
    lines = [line.strip() for line in markup.splitlines()]

    return "".join(line for line in lines if line)


def _value_grid() -> str:
    cards = "".join(
        f'<div class="resumeai-value-card">'
        f'<div class="resumeai-value-icon">{_ICONS[index % len(_ICONS)]}</div>'
        f'<div class="resumeai-value-title">{title}</div>'
        f'<div class="resumeai-value-text">{text}</div>'
        f"</div>"
        for index, (title, text) in enumerate(VALUE_PROPOSITIONS)
    )

    return _flat(f'<div class="resumeai-home resumeai-value-grid">{cards}</div>')


def _steps_strip() -> str:
    cards = "".join(
        f'<div class="resumeai-step-card">'
        f'<span class="resumeai-step-num">{num}</span>'
        f'<div class="resumeai-step-title">{title}</div>'
        f'<div class="resumeai-step-text">{text}</div>'
        f"</div>"
        for num, title, text in HOW_IT_WORKS_STEPS
    )

    return _flat(
        f'<div class="resumeai-home">'
        f'<div class="resumeai-steps-heading">How it works</div>'
        f'<div class="resumeai-steps-grid">{cards}</div>'
        f"</div>"
    )


def _hero_visual() -> str:
    """
    A static resume being written, in HTML and CSS.

    Drawn rather than illustrated on purpose: no image to ship, nothing to
    load, and it reuses nothing from the resume iframe the preview uses -
    these classes belong to the landing page alone, so the two stylesheets
    cannot bleed into each other.

    The shimmer on the last line is the whole point of the picture: a
    document that is nearly finished and still writing itself.
    """
    return _flat("""
<div class="resumeai-home resumeai-hero-visual">
  <div class="resumeai-doc">
    <div class="resumeai-doc-name">Ada Lovelace</div>
    <div class="resumeai-doc-meta">
      Backend Engineer &middot; ada@example.com &middot; Austin, TX
    </div>

    <div class="resumeai-doc-section">
      <div class="resumeai-doc-heading">EXPERIENCE</div>
      <div class="resumeai-doc-row">
        <span class="resumeai-doc-strong">Acme Corporation</span>
        <span class="resumeai-doc-muted">2023 &ndash; Present</span>
      </div>
      <div class="resumeai-doc-bullet">
        Led the billing migration with no customer downtime
      </div>
      <div class="resumeai-doc-bullet">
        Cut API latency by 40% across the platform
      </div>
      <div class="resumeai-doc-bullet">
        Shipped the reporting API to three new regions
      </div>
    </div>

    <div class="resumeai-doc-section">
      <div class="resumeai-doc-heading">SKILLS</div>
      <div class="resumeai-doc-skills">
        <span class="resumeai-doc-skill">Python</span>
        <span class="resumeai-doc-skill">FastAPI</span>
        <span class="resumeai-doc-skill">PostgreSQL</span>
        <span class="resumeai-doc-skill">AWS</span>
        <span class="resumeai-doc-skill">Docker</span>
        <span class="resumeai-doc-skill">Terraform</span>
      </div>
    </div>

    <div class="resumeai-doc-section">
      <div class="resumeai-doc-heading">EDUCATION</div>
      <div class="resumeai-doc-row">
        <span class="resumeai-doc-strong">BSc Mathematics</span>
        <span class="resumeai-doc-muted">2016 &ndash; 2020</span>
      </div>
    </div>

    <div class="resumeai-doc-section">
      <div class="resumeai-doc-heading">CERTIFICATIONS</div>
      <div class="resumeai-doc-row">
        <span class="resumeai-doc-strong">
          AWS Certified Cloud Practitioner
        </span>
        <span class="resumeai-doc-typing"></span>
      </div>
    </div>
  </div>

  <div class="resumeai-float-card">
    <span class="resumeai-float-dot"></span>
    <div>
      <div class="resumeai-float-title">Your resume is ready</div>
      <div class="resumeai-float-text">
        33 answers &middot; clean, ATS-friendly
      </div>
    </div>
  </div>
</div>
""")
