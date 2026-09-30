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

        /* -- Light text inside the panes -------------------------------- */

        /* The dark theme sets the page text colour on .stApp, so every
           element this workspace draws inherits it and would otherwise
           come out dark-on-light.  It is restated once here rather than on
           each rule below.

           This block comes *first* among the text rules, and that is load
           bearing.  ``div[class~="st-key-resumeai-builder"] p`` and
           ``div[class~="st-key-resumeai-interview"] p`` have identical
           specificity, so whichever is written later is the one that
           applies - and while this block sat at the end of the sheet it
           silently beat every pane rule, which is why the interview's
           muted ``#64748b`` and the "Required" mark both measured as
           ``#334155``.  As the base layer it now does the job it is
           named for: a default the panes override, rather than a ceiling
           they cannot. */

        div[class~="st-key-resumeai-builder"] p,
        div[class~="st-key-resumeai-builder"] li,
        div[class~="st-key-resumeai-builder"] label {
            color: #334155;
        }

        div[class~="st-key-resumeai-builder"] strong {
            color: #0f172a;
        }

        /* -- The rail --------------------------------------------------- */

        div[class~="st-key-resumeai-nav"] {
            background: transparent;
            border-right: 1px solid rgba(15, 23, 42, 0.08);
            padding-right: 1rem;
        }

        /* The divider between the rail and the interview, drawn on the
           wrapper that holds the rail rather than on the rail itself.

           The rail is about 500px of content in a row the interview and
           the document make 760px tall.  Streamlit stretches the rail's
           *column* to the row's height, but leaves the layout wrapper
           inside that column at its content height - so a border drawn on
           the rail stopped a third of the way down the panel and the rail
           read as a separate card rather than as the left edge of the
           same row.

           The wrapper is the one element that directly contains the rail,
           which is what ``:has(> ...)`` selects: there is no class on it
           to hang a rule on, and it is a Streamlit internal rather than a
           handle this app owns.  ``flex: 1 0 auto`` grows it into the
           stretched column, and the border on the rail then runs the full
           height of the row.

           The wrapper is matched by its child rather than by a class, so
           it stays inside the builder frame: nothing outside this screen
           contains a ``st-key-resumeai-nav`` element. */
        div[class~="st-key-resumeai-builder"] div:has(> div[class~="st-key-resumeai-nav"]) {
            flex: 1 0 auto;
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

        /* The recorded-so-far counts, under the progress bar, so they read as
           the same block of status rather than as content.

           This used to be ``p:not(:first-child)``, which never matched:
           Streamlit wraps every markdown body in its own element container,
           so a rail paragraph is *always* the first child of its own parent
           and ``:not(:first-child)`` was always false.  The counts are not
           paragraphs at all - ``_draw_summary`` writes a markdown list, so
           they arrive as ``li`` - and the progress label is not text the
           stylesheet can reach as a paragraph either.  Targeting the list is
           what the rule was reaching for. */
        div[class~="st-key-resumeai-nav"] ul {
            margin: 0.55rem 0 0 0;
            padding-left: 0.95rem;
        }

        div[class~="st-key-resumeai-nav"] li {
            font-size: 0.82rem;
            color: #64748b;
            line-height: 1.6;
        }

        /* The progress bar: thin, blue, and quiet. */
        div[class~="st-key-resumeai-nav"] .stProgress {
            margin: 0.9rem 0 0.2rem 0;
            font-size: 0.82rem;
            color: #64748b;
        }

        div[class~="st-key-resumeai-nav"] .stProgress [role="progressbar"] > div > div {
            background: #2563eb;
        }

        /* -- The conversation ------------------------------------------- */

        /* Two keyed containers above the live question: who is asking, and
           what the candidate has already said.

           The identity is text and nothing else.  No avatar, no image, no
           markup: ``st.markdown`` escapes its HTML and this stylesheet is
           never handed raw HTML, so a glyph would have to be a real
           character in a markdown body and a picture would have to be an
           asset.  Two lines in the pane's own visual language establish the
           presence at a fraction of the width an avatar column would take
           from a 391px pane, and the width matters - the 2x2 control grid
           below is already close to its narrowest. */
        div[class~="st-key-resumeai-identity"] p {
            margin: 0 0 0.1rem 0;
            color: #0f172a;
        }

        div[class~="st-key-resumeai-identity"] strong {
            color: #0f172a;
            font-size: 0.95rem;
            font-weight: 700;
            letter-spacing: -0.01em;
        }

        /* The role line - the caption Streamlit draws second, and reached by
           its position rather than by ``p:last-child``, which cannot work
           here.  Streamlit wraps each of the two bodies in its own element
           container, so *both* paragraphs are the last child of their own
           parent and a ``:last-child`` rule matches the name as well: it
           came out reading "RESUMEAI" rather than "ResumeAI".  There is no
           class on the caption to hang a rule on either - it renders as a
           bare paragraph - so it is addressed as the second element. */
        div[class~="st-key-resumeai-identity"] > div:nth-child(2) p {
            color: #94a3b8;
            font-size: 0.72rem;
            font-weight: 600;
            letter-spacing: 0.05em;
            text-transform: uppercase;
            margin: 0;
        }

        /* The history.  Bounded height with its own scrollbar, so the
           pane does not grow with the interview: 33 turns at 40px each
           would be 1300px of answer beside a 560px resume, and the page
           would start scrolling again - which is the thing the preview
           height was reduced to stop.  The turns shown are the same four
           the interviewer is given as recent context, and older ones are
           counted in one line above.

            ``flex: 0 0 auto`` is load-bearing, on the block *and* on the
            wrapper Streamlit puts around it.  Every keyed container is
            handed ``flex: 1 1 0%%`` - a basis of zero plus permission to
            shrink - and the wrapper around it is a flex column that shrinks
            too, so left alone the block was measured at 18px whatever it
            held.  The wrapper has no class to hang a rule on, so it is
            reached by the child it directly contains - the same shape the
            rail divider uses, and the same reason.

            The height is a fixed 11rem rather than ``max-height`` over a
            content height, and that is a measured result rather than a
            preference.  Sizing the box from its content does not work here
            however it is spelled: with ``max-height``, with ``height:
            fit-content``, and with ``height: auto`` the block came back
            16px - one bubble's padding and border - short of its own
            content at every turn count tried, and the turn it cut was
            always the newest one.  Padding the box, dropping the trailing
            margin, and letting the overflow show all left the same 16px
            gap, because the shortfall is imposed from outside the element
            rather than computed inside it.  An explicit height is the one
            form the surrounding layout cannot compress, and with it all
            bubbles measured fully visible from one turn through seven.  A
            steady panel height is the better behaviour anyway: the log
            does not resize under the candidate as answers accumulate. */
        div[class~="st-key-resumeai-transcript"] {
            flex: 0 0 auto;
            height: 11rem;
            overflow-y: auto;
            margin: 0.5rem 0 0.75rem 0;
        }

        div[class~="st-key-resumeai-builder"] div:has(> div[class~="st-key-resumeai-transcript"]) {
            flex: 0 0 auto;
        }

        /* And on each turn inside it.  The block is a flex column and every
           turn is wrapped in an element container that Streamlit also
           allows to shrink, so the same rule is repeated at the third
           level rather than assumed to follow from the two above it. */
        div[class~="st-key-resumeai-transcript"] > div {
            flex: 0 0 auto;
        }

        /* One bubble per turn, right-biased so the assistant's side of the
           pane stays on the left and the candidate's stays on the right.
           ``pre-wrap`` is load-bearing rather than cosmetic: a one-per-line
           answer is recorded verbatim, newlines included, and without this
           it would collapse into one run of text and quietly lose the
           candidate's own line breaks.  ``overflow-wrap`` handles the
           unbroken strings - a long email or URL - that have nowhere to
           wrap otherwise. */
        div[class~="st-key-resumeai-transcript"] p {
            white-space: pre-wrap;
            overflow-wrap: anywhere;
            color: #334155;
            font-size: 0.85rem;
            line-height: 1.4;
            background: #f1f5f9;
            border: 1px solid rgba(15, 23, 42, 0.07);
            border-radius: 12px;
            padding: 0.4rem 0.6rem;
            margin: 0 0 0.35rem 0;
            max-width: 88%;
            margin-left: auto;
        }

        div[class~="st-key-resumeai-transcript"] p:last-child {
            margin-bottom: 0;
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

        /* The section eyebrow the question opens with, and the question
           itself.  Both are hung off keyed containers rather than off a
           tag name.

           They used to be ``h3 em`` and ``h3 strong``, and matched nothing:
           ``st.markdown`` emits ``<p><em>`` and ``<p><strong>``, so neither
           the eyebrow nor the question picked up its styling and both drew
           as ordinary 16px body text.  A keyed container is the same
           handle the panes and the nav labels already use, and it cannot
           drift when the markdown changes shape. */

        /* The eyebrow: small, blue, uppercase - a label, not a heading. */
        div[class~="st-key-resumeai-eyebrow"] p {
            margin: 0 0 0.35rem 0;
        }

        div[class~="st-key-resumeai-eyebrow"] em {
            color: #2563eb;
            font-size: 0.72rem;
            font-style: normal;
            font-weight: 700;
            letter-spacing: 0.09em;
            text-transform: uppercase;
        }

        /* The question, which is the one prominent thing on the panel. */
        div[class~="st-key-resumeai-question"] p {
            margin: 0 0 0.2rem 0;
        }

        div[class~="st-key-resumeai-question"] strong {
            color: #0f172a;
            font-size: 1.22rem;
            font-weight: 700;
            line-height: 1.35;
            letter-spacing: -0.01em;
        }

        /* "Required", sitting with the question rather than under the input
           it belongs to.  A quiet mark, not a warning. */
        div[class~="st-key-resumeai-required"] p {
            margin: 0;
            color: #94a3b8;
            font-size: 0.72rem;
            font-weight: 600;
            letter-spacing: 0.06em;
            text-transform: uppercase;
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
            font-size: 0.8rem !important;
            font-weight: 600 !important;
            line-height: 1.25 !important;

            /* Streamlit's default vertical padding puts a one-line
               secondary control at 52px, which for a 2x2 grid is four tall
               controls pushing the rest of the panel down for no reason.
               These are utility buttons; they stay clickable at 42px. */
            padding: 0.45rem 0.5rem !important;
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

            /* Tighter on the sides than the other panes, and deliberately
               so.  Every pixel of horizontal padding here comes straight
               off the document: the renderer caps the resume at 760px and
               pads it 40px inside that, so the frame's width is what
               decides whether the resume reads as a page or as a narrow
               column of text.  The vertical padding is unchanged. */
            padding: 1.25rem 0.75rem 1.25rem 0.75rem;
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
        </style>
        """,
        unsafe_allow_html=True
    )
