"""Turning a CandidateProfile into a document.

The interview collects facts; this module lays them out.  It is a pure
projection - profile in, structure out - and the project is deliberately
narrow: one ordered list of sections, with the candidate's own ordering
left exactly as they gave it.

Two rules shape everything here.

**No flattening.**  The profile is a typed tree, and it is walked as one.
Nothing is joined into a text blob and parsed back, because that is the
one step that could turn a formatting decision into a data error - a
stray ampersand, a missing delimiter - and the rest of this package
exists to keep facts in typed fields.  Section order, field order and
list order are all read off the structure.

**No sorting, no deduplicating, no parsing.**  ``skills`` and
``technologies`` are lists rather than sets precisely because the order
in them is something the candidate chose.  ``start_date`` is free text
like ``"summer 2023"`` and is never parsed, which also means experiences
can never be reordered by date: collection order is what gets rendered.
Duplicates the candidate typed are kept, because deduplicating would be
silently discarding something they said.

Formatting is presentation only and never writes back.  ``is_current``
being true displays the end date as "Present" here, on the way to the
page, and the profile is untouched by that - as it is by everything else
in this module.

The single ``list[ResumeSection]`` is the shared representation.  HTML
and PDF are two formatters over the same list, so the preview and the
download cannot drift apart, which is the failure
``ui_components.build_report_content`` already had to be written to
prevent on the optimizer side.
"""

from __future__ import annotations

from dataclasses import dataclass
from html import escape
from io import BytesIO

from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    HRFlowable,
    ListFlowable,
    ListItem,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
)

from .models import CandidateProfile

# Section kinds.  Four, because four shapes are all a resume needs: a
# block of text, a list of lines, a list of short tags, and a run of
# titled entries.  This is not a document framework and should not grow
# into one.
KIND_HEADER = "header"
KIND_TEXT = "text"
KIND_LINES = "lines"
KIND_TAGS = "tags"
KIND_ENTRIES = "entries"

SECTION_EXPERIENCE = "EXPERIENCE"
SECTION_EDUCATION = "EDUCATION"
SECTION_PROJECTS = "PROJECTS"
SECTION_SKILLS = "SKILLS"
SECTION_CERTIFICATIONS = "CERTIFICATIONS"
SECTION_SUMMARY = "PROFESSIONAL SUMMARY"

# The display stand-in for a role the candidate still holds.  Shown only
# when is_current is genuinely True - never as a stand-in for None,
# which means the question was never asked.
PRESENT = "Present"

# Plain ASCII separators.  A middot or en dash would look marginally
# nicer and would be one more character to survive both an HTML render
# and a ReportLab font encoding; neither earns that.
CONTACT_SEPARATOR = "  |  "
RANGE_SEPARATOR = " - "


@dataclass(frozen=True, slots=True)
class ResumeEntry:
    """
    One titled block inside a section: a job, a degree, a project.

    A job title and a project name are structurally the same thing to a
    renderer, which is why they share a type rather than each getting
    their own.
    """

    title: str = ""
    subtitle: str = ""
    details: tuple[str, ...] = ()
    lines: tuple[str, ...] = ()
    tags: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ResumeSection:
    """
    One rendered section.

    Only the field matching ``kind`` is meaningful; the rest stay empty
    so a formatter can switch on ``kind`` without inspecting four
    attributes in every branch.
    """

    heading: str
    kind: str
    text: str = ""
    lines: tuple[str, ...] = ()
    tags: tuple[str, ...] = ()
    entries: tuple[ResumeEntry, ...] = ()


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------


def _filled(value: object) -> bool:
    """Whether a value is worth showing. Whitespace is not content."""
    if isinstance(value, str):
        return value.strip() != ""

    if isinstance(value, (list, tuple, set)):
        return len(value) > 0

    return False


def _date_range(start: str, end: str, is_current: bool | None) -> str:
    """
    Display a date range without interpreting it.

    ``is_current`` is tri-state and the None case matters: it means the
    candidate was never asked, so the range is whatever they did say and
    nothing is invented in its place.
    """
    parts: list[str] = []

    if _filled(start):
        parts.append(start.strip())

    if is_current is True:
        parts.append(PRESENT)
    elif _filled(end):
        parts.append(end.strip())

    return RANGE_SEPARATOR.join(parts)


def _details(*candidates: object) -> tuple[str, ...]:
    """Keep the non-empty candidates, in the order given, as plain text."""
    return tuple(c.strip() for c in candidates if _filled(c) and
                 isinstance(c, str))


# ---------------------------------------------------------------------------
# Projection
# ---------------------------------------------------------------------------


def _header_section(profile: CandidateProfile) -> ResumeSection:
    contact = profile.contact

    lines: list[str] = []

    if _filled(profile.target_role):
        lines.append(profile.target_role.strip())

    contact_bits = _details(
        contact.email,
        contact.phone,
        contact.location,
    )

    if contact_bits:
        lines.append(CONTACT_SEPARATOR.join(contact_bits))

    return ResumeSection(
        heading="",
        kind=KIND_HEADER,
        text=contact.full_name.strip(),
        lines=tuple(lines),
        tags=_details(contact.linkedin, contact.website),
    )


def _summary_section(profile: CandidateProfile) -> ResumeSection | None:
    if not _filled(profile.summary):
        return None

    return ResumeSection(
        heading=SECTION_SUMMARY,
        kind=KIND_TEXT,
        text=profile.summary.strip(),
    )


def _experience_sections(
    profile: CandidateProfile,
) -> list[ResumeSection]:
    if not profile.experiences:
        return []

    entries = tuple(
        ResumeEntry(
            title=experience.company.strip(),
            subtitle=experience.role.strip(),
            details=_details(
                experience.location,
                _date_range(
                    experience.start_date,
                    experience.end_date,
                    experience.is_current,
                ),
            ),
            # Tuples of the lists as they are: no sorting, no dedupe.
            lines=tuple(experience.bullets),
            tags=tuple(experience.technologies),
        )
        for experience in profile.experiences
    )

    return [
        ResumeSection(
            heading=SECTION_EXPERIENCE,
            kind=KIND_ENTRIES,
            entries=entries,
        ),
    ]


def _education_sections(
    profile: CandidateProfile,
) -> list[ResumeSection]:
    if not profile.education:
        return []

    entries = tuple(
        ResumeEntry(
            title=entry.institution.strip(),
            subtitle=entry.degree.strip(),
            details=_details(
                entry.field_of_study,
                _date_range(entry.start_date, entry.end_date, None),
                entry.grade,
            ),
        )
        for entry in profile.education
    )

    return [
        ResumeSection(heading=SECTION_EDUCATION, kind=KIND_ENTRIES,
                      entries=entries),
    ]


def _project_sections(profile: CandidateProfile) -> list[ResumeSection]:
    if not profile.projects:
        return []

    # ProfileProject.role is deliberately unused.  The interview does not
    # collect it, so it is always empty in practice, and printing an
    # empty label would be worse than printing nothing.
    entries = tuple(
        ResumeEntry(
            title=project.name.strip(),
            subtitle=project.description.strip(),
            details=_details(project.link),
            lines=tuple(project.bullets),
            tags=tuple(project.technologies),
        )
        for project in profile.projects
    )

    return [
        ResumeSection(heading=SECTION_PROJECTS, kind=KIND_ENTRIES,
                      entries=entries),
    ]


def _skill_sections(profile: CandidateProfile) -> list[ResumeSection]:
    if not profile.skills:
        return []

    sections = [
        ResumeSection(
            heading=SECTION_SKILLS,
            kind=KIND_TAGS,
            text="Technical",
            tags=tuple(profile.skills),
        ),
    ]

    if profile.soft_skills:
        sections.append(
            ResumeSection(
                heading="",
                kind=KIND_TAGS,
                text="Soft skills",
                tags=tuple(profile.soft_skills),
            ),
        )

    return sections


def _certification_sections(
    profile: CandidateProfile,
) -> list[ResumeSection]:
    if not profile.certifications:
        return []

    entries = tuple(
        ResumeEntry(
            title=entry.name.strip(),
            subtitle=entry.issuer.strip(),
            details=_details(entry.issued_date, entry.credential_id),
        )
        for entry in profile.certifications
    )

    return [
        ResumeSection(heading=SECTION_CERTIFICATIONS, kind=KIND_ENTRIES,
                      entries=entries),
    ]


def render_resume_sections(profile: CandidateProfile) -> list[ResumeSection]:
    """
    Project a profile into the sections a resume is made of.

    The order is the one the interview collects in, which is also the
    conventional one - identity and intent, then summary, then
    experience, education, projects, skills, certifications.  A
    candidate reading their finished resume sees the same journey they
    took to fill it in.

    A section with nothing in it is left out entirely, rather than
    rendered as an empty heading.  A resume showing "CERTIFICATIONS"
    over nothing tells a reader the candidate has none, which is a
    statement they did not make.

    Read-only.  The profile is not modified, and the returned structure
    shares no mutable state with it.
    """
    sections: list[ResumeSection] = [_header_section(profile)]

    for candidate in (
        _summary_section(profile),
        *_experience_sections(profile),
        *_education_sections(profile),
        *_project_sections(profile),
        *_skill_sections(profile),
        *_certification_sections(profile),
    ):
        if candidate is not None:
            sections.append(candidate)

    return sections


# ---------------------------------------------------------------------------
# HTML
# ---------------------------------------------------------------------------

_STYLES = """
.resume {
  max-width: 760px;
  margin: 0 auto;
  padding: 32px 40px;
  font-family: Georgia, "Times New Roman", serif;
  font-size: 15px;
  line-height: 1.45;
  color: #1a1a1a;
}
.resume-header { margin-bottom: 20px; }
.resume-name {
  font-size: 30px;
  letter-spacing: 1px;
  margin: 0 0 6px 0;
}
.resume-target { font-size: 17px; margin: 0 0 6px 0; }
.resume-contact { font-size: 13px; margin: 0; }
.resume-links { font-size: 13px; margin: 4px 0 0 0; }
.resume-section { margin-top: 22px; }
.resume-heading {
  font-size: 13px;
  letter-spacing: 2px;
  border-bottom: 1px solid #1a1a1a;
  padding-bottom: 4px;
  margin: 0 0 12px 0;
}
.resume-summary { margin: 0; white-space: pre-line; }
.resume-entry { margin-bottom: 14px; }
.resume-entry:last-child { margin-bottom: 0; }
.resume-entry-title { font-size: 16px; margin: 0; }
.resume-entry-subtitle { font-size: 14px; margin: 0; }
.resume-entry-details { font-size: 13px; font-style: italic; margin: 2px 0 0 0; }
.resume-bullets { margin: 6px 0 0 0; padding-left: 20px; }
.resume-bullets li { margin-bottom: 3px; }
.resume-tags { font-size: 13px; margin: 6px 0 0 0; }
.resume-group { margin-top: 8px; }
.resume-group-label { font-weight: bold; }
"""


def _html_entry(entry: ResumeEntry) -> str:
    parts: list[str] = ['<article class="resume-entry">']

    if entry.title:
        parts.append(
            f'<p class="resume-entry-title">{escape(entry.title)}</p>'
        )

    if entry.subtitle:
        parts.append(
            '<p class="resume-entry-subtitle">'
            f"{escape(entry.subtitle)}</p>"
        )

    if entry.details:
        joined = "  |  ".join(escape(detail) for detail in entry.details)
        parts.append(f'<p class="resume-entry-details">{joined}</p>')

    if entry.lines:
        items = "".join(
            f"<li>{escape(line)}</li>" for line in entry.lines
        )
        parts.append(f'<ul class="resume-bullets">{items}</ul>')

    if entry.tags:
        joined = ", ".join(escape(tag) for tag in entry.tags)
        parts.append(f'<p class="resume-tags">Technologies: {joined}</p>')

    parts.append("</article>")

    return "".join(parts)


def _html_section(section: ResumeSection) -> str:
    parts: list[str] = ['<section class="resume-section">']

    if section.heading:
        parts.append(
            f'<h2 class="resume-heading">{escape(section.heading)}</h2>'
        )

    if section.kind == KIND_ENTRIES:
        parts.extend(_html_entry(entry) for entry in section.entries)

    elif section.kind == KIND_TAGS:
        label = (
            f'<span class="resume-group-label">'
            f"{escape(section.text)}: </span>"
            if section.text
            else ""
        )
        joined = ", ".join(escape(tag) for tag in section.tags)
        parts.append(
            f'<p class="resume-tags">{label}{joined}</p>'
        )

    else:
        if section.text:
            parts.append(
                f'<p class="resume-summary">{escape(section.text)}</p>'
            )

        for line in section.lines:
            parts.append(f"<p>{escape(line)}</p>")

    parts.append("</section>")

    return "".join(parts)


def render_resume_html(sections: list[ResumeSection]) -> str:
    """
    Render the sections as a single-column, ATS-safe HTML resume.

    Plain ``<header>``/``<section>``/``<article>``/``<p>``/``<ul>``
    elements and one contained stylesheet.  No tables, no columns, no
    images - all three are actively hostile to the applicant tracking
    systems this project is built around, and this output is meant to be
    pasted into ``st.html`` unchanged.

    Every profile value is HTML-escaped, so a company called
    ``Ampersand & Co`` cannot break the document or inject markup.
    """
    header = sections[0] if sections else None

    body: list[str] = []

    if header is not None and header.kind == KIND_HEADER:
        parts: list[str] = ['<header class="resume-header">']

        if header.text:
            parts.append(
                f'<h1 class="resume-name">{escape(header.text)}</h1>'
            )

        for index, line in enumerate(header.lines):
            css = "resume-target" if index == 0 else "resume-contact"
            parts.append(f'<p class="{css}">{escape(line)}</p>')

        if header.tags:
            joined = "  |  ".join(escape(tag) for tag in header.tags)
            parts.append(f'<p class="resume-links">{joined}</p>')

        parts.append("</header>")
        body.append("".join(parts))

    body.extend(
        _html_section(section)
        for section in (sections[1:] if header is not None else sections)
        if section.kind != KIND_HEADER
    )

    return (
        f"<style>{_STYLES}</style>"
        f'<div class="resume">{"".join(body)}</div>'
    )


# ---------------------------------------------------------------------------
# PDF
# ---------------------------------------------------------------------------


def _pdf_escape(text: str) -> str:
    """
    Escape for ReportLab's inline markup.

    Paragraph parses a small HTML-ish vocabulary, so a bare ``&`` or
    ``<`` in candidate text would be read as markup.  Only these three
    are meaningful here; everything else is passed through unchanged.
    """
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(
        ">", "&gt;"
    )


def _pdf_styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()

    return {
        "name": ParagraphStyle(
            "ResumeName", parent=base["Heading1"],
            fontName="Helvetica-Bold", fontSize=19, leading=22,
            spaceAfter=2, alignment=TA_LEFT,
        ),
        "target": ParagraphStyle(
            "ResumeTarget", parent=base["Normal"],
            fontName="Helvetica", fontSize=12, leading=15, spaceAfter=2,
            alignment=TA_LEFT,
        ),
        "contact": ParagraphStyle(
            "ResumeContact", parent=base["Normal"],
            fontName="Helvetica", fontSize=9, leading=12, spaceAfter=2,
            alignment=TA_LEFT,
        ),
        "heading": ParagraphStyle(
            "ResumeHeading", parent=base["Heading2"],
            fontName="Helvetica-Bold", fontSize=10.5, leading=13,
            spaceBefore=10, spaceAfter=4, alignment=TA_LEFT,
        ),
        "body": ParagraphStyle(
            "ResumeBody", parent=base["Normal"],
            fontName="Helvetica", fontSize=10, leading=13.5,
            alignment=TA_LEFT,
        ),
        "title": ParagraphStyle(
            "ResumeEntryTitle", parent=base["Normal"],
            fontName="Helvetica-Bold", fontSize=11, leading=14,
            spaceAfter=0, alignment=TA_LEFT,
        ),
        "subtitle": ParagraphStyle(
            "ResumeEntrySubtitle", parent=base["Normal"],
            fontName="Helvetica-Oblique", fontSize=10, leading=13,
            spaceAfter=0, alignment=TA_LEFT,
        ),
        "details": ParagraphStyle(
            "ResumeEntryDetails", parent=base["Normal"],
            fontName="Helvetica-Oblique", fontSize=9, leading=12,
            spaceAfter=2, alignment=TA_LEFT,
        ),
        "tags": ParagraphStyle(
            "ResumeTags", parent=base["Normal"],
            fontName="Helvetica", fontSize=9, leading=12, spaceAfter=3,
            alignment=TA_LEFT,
        ),
    }


def _pdf_header_flowables(
    section: ResumeSection,
    styles: dict[str, ParagraphStyle],
) -> list:
    flowables: list = []

    # A name of "Resume" rather than nothing, so an empty profile still
    # produces a valid one-page document instead of a blank sheet.
    flowables.append(
        Paragraph(
            _pdf_escape(section.text.strip() or "Resume"),
            styles["name"],
        )
    )

    for index, line in enumerate(section.lines):
        style = "target" if index == 0 else "contact"
        flowables.append(Paragraph(_pdf_escape(line), styles[style]))

    if section.tags:
        flowables.append(
            Paragraph(
                _pdf_escape("  |  ".join(section.tags)),
                styles["contact"],
            )
        )

    return flowables


def _pdf_entry_flowables(
    entry: ResumeEntry,
    styles: dict[str, ParagraphStyle],
) -> list:
    flowables: list = []

    if entry.title:
        flowables.append(
            Paragraph(_pdf_escape(entry.title), styles["title"])
        )

    if entry.subtitle:
        flowables.append(
            Paragraph(_pdf_escape(entry.subtitle), styles["subtitle"])
        )

    if entry.details:
        flowables.append(
            Paragraph(
                _pdf_escape("  |  ".join(entry.details)),
                styles["details"],
            )
        )

    if entry.lines:
        flowables.append(
            ListFlowable(
                [
                    ListItem(
                        Paragraph(_pdf_escape(line), styles["body"]),
                        leftIndent=12,
                    )
                    for line in entry.lines
                ],
                bulletType="bullet",
                start="circle",
                leftIndent=14,
                bulletFontSize=6,
            )
        )

    if entry.tags:
        flowables.append(
            Paragraph(
                f"<b>Technologies:</b> "
                f"{_pdf_escape(', '.join(entry.tags))}",
                styles["tags"],
            )
        )

    return flowables


def render_resume_pdf(sections: list[ResumeSection]) -> bytes:
    """
    Render the sections to PDF bytes.

    A formatter and nothing more: it reads the same ``ResumeSection``
    list the HTML preview reads, so it has no access to a profile and no
    opportunity to interpret one.  Everything about what appears on the
    page was decided by ``render_resume_sections``.

    Single column, standard letter, and it flows across pages on its own
    - ``SimpleDocTemplate`` handles the breaks, so a long career never
    needs a length check or a truncation here.
    """
    buffer = BytesIO()

    document = SimpleDocTemplate(
        buffer,
        pagesize=LETTER,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
        topMargin=0.7 * inch,
        bottomMargin=0.7 * inch,
        title="Resume",
        author="AI Resume Builder",
        # Reproducible output.  Without this ReportLab stamps a creation
        # time and a document ID into every file, so the same profile
        # yields different bytes on every call - which makes the PDF
        # impossible to assert on and impossible to cache.
        invariant=1,
    )

    styles = _pdf_styles()
    flowables: list = []

    if sections and sections[0].kind == KIND_HEADER:
        flowables.extend(_pdf_header_flowables(sections[0], styles))
        flowables.append(Spacer(1, 6))
        flowables.append(HRFlowable(width="100%"))
        rest = sections[1:]
    else:
        rest = sections

    for section in rest:
        if section.kind == KIND_HEADER:
            continue

        if section.heading:
            flowables.append(
                Paragraph(section.heading, styles["heading"])
            )
            flowables.append(HRFlowable(width="100%", thickness=0.5))

        if section.kind == KIND_ENTRIES:
            for entry in section.entries:
                flowables.extend(_pdf_entry_flowables(entry, styles))
                flowables.append(Spacer(1, 5))

        elif section.kind == KIND_TAGS:
            label = (
                f"<b>{_pdf_escape(section.text)}:</b> "
                if section.text
                else ""
            )
            flowables.append(
                Paragraph(
                    f"{label}{_pdf_escape(', '.join(section.tags))}",
                    styles["tags"],
                )
            )

        else:
            if section.text:
                flowables.append(
                    Paragraph(_pdf_escape(section.text), styles["body"])
                )

            for line in section.lines:
                flowables.append(
                    Paragraph(_pdf_escape(line), styles["body"])
                )

    document.build(flowables)

    buffer.seek(0)

    return buffer.getvalue()


def render_resume_text(sections: list[ResumeSection]) -> str:
    """
    Render the sections to plain text suitable for the ATS Analyzer.

    Reads the same ``ResumeSection`` list as HTML and PDF so what the
    candidate sends to the optimizer matches what they built.
    """
    blocks: list[str] = []

    for section in sections:
        if section.kind == KIND_HEADER:
            header_lines = []
            if section.text:
                header_lines.append(section.text)
            header_lines.extend(section.lines)
            if section.tags:
                header_lines.append("  |  ".join(section.tags))
            if header_lines:
                blocks.append("\n".join(header_lines))
            continue

        sec_lines: list[str] = []
        if section.heading:
            sec_lines.append(section.heading)

        if section.kind == KIND_ENTRIES:
            for entry in section.entries:
                if entry.title:
                    sec_lines.append(entry.title)
                if entry.subtitle:
                    sec_lines.append(entry.subtitle)
                if entry.details:
                    sec_lines.append("  |  ".join(entry.details))
                for line in entry.lines:
                    sec_lines.append(f"- {line}")
                if entry.tags:
                    sec_lines.append(f"Technologies: {', '.join(entry.tags)}")
                sec_lines.append("")

        elif section.kind == KIND_TAGS:
            joined = ", ".join(section.tags)
            if section.text:
                label = (
                    section.text
                    if section.text.lower().endswith("skills")
                    else f"{section.text} Skills"
                )
                sec_lines.append(label)
            sec_lines.append(joined)

        else:
            if section.text:
                sec_lines.append(section.text)
            sec_lines.extend(section.lines)

        text_block = "\n".join(sec_lines).strip()
        if text_block:
            blocks.append(text_block)

    return "\n\n".join(blocks)
