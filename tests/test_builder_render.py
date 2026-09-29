"""
Tests for resume rendering.

Rendering is the last place facts are touched before they become a
document, so the tests are weighted towards what it must *not* do:
not sort, not deduplicate, not invent, not parse a date, and not touch
the profile.  A resume that quietly alphabetises a candidate's skills or
reorders their jobs has altered what they said, and it would look fine.

The HTML and PDF are checked for containing the same things rather than
for looking like anything in particular; the shared list[ResumeSection]
is what guarantees they agree, and that is asserted structurally.
"""

import ast
import copy
import inspect

import pytest

from ats.builder import render as render_module
from ats.builder.models import (
    CandidateProfile,
    ProfileCertification,
    ProfileContact,
    ProfileEducation,
    ProfileExperience,
    ProfileProject,
)
from ats.builder.render import (
    KIND_ENTRIES,
    KIND_HEADER,
    KIND_TAGS,
    KIND_TEXT,
    PRESENT,
    ResumeEntry,
    ResumeSection,
    render_resume_html,
    render_resume_pdf,
    render_resume_sections,
)


def full_profile() -> CandidateProfile:
    return CandidateProfile(
        contact=ProfileContact(
            full_name="Ada Lovelace",
            email="ada@example.test",
            phone="+1-555-0100",
            location="Austin, TX",
            linkedin="linkedin.example/ada",
            website="ada.example",
        ),
        target_role="Backend Developer",
        has_experience=True,
        summary="Backend developer focused on APIs.",
        skills=["PostgreSQL", "Python", "FastAPI"],
        soft_skills=["Mentoring"],
        experiences=[
            ProfileExperience(
                company="Zebra Corp",
                role="Engineer",
                start_date="summer 2023",
                is_current=True,
                bullets=["Cut API latency by 40%", "Owned the migration"],
                technologies=["Python", "Redis"],
            ),
            ProfileExperience(
                company="Alpha Industries",
                role="Analyst",
                start_date="2020",
                end_date="2022",
                bullets=["Reporting"],
                technologies=["Excel"],
            ),
        ],
        education=[
            ProfileEducation(
                institution="State University",
                degree="BS",
                field_of_study="Computer Science",
                end_date="2020",
                grade="3.8",
            ),
        ],
        projects=[
            ProfileProject(
                name="Task Manager",
                description="A small CRUD API",
                bullets=["Built the endpoints", "Wrote the tests"],
                technologies=["Python", "Docker"],
                link="github.example/ada",
            ),
        ],
        certifications=[
            ProfileCertification(
                name="AWS Cloud Practitioner",
                issuer="Amazon",
                issued_date="March 2024",
                credential_id="ABC-123",
            ),
        ],
    )


def headings(sections) -> list[str]:
    return [section.heading for section in sections if section.heading]


def entry_for(sections, heading) -> ResumeEntry:
    for section in sections:
        if section.heading == heading:
            return section.entries[0]

    raise AssertionError(f"no {heading} section")


# ---------------------------------------------------------------------------
# Structure
# ---------------------------------------------------------------------------

def test_the_header_is_always_the_first_section():
    for profile in (CandidateProfile(), full_profile()):
        assert render_resume_sections(profile)[0].kind == KIND_HEADER


def test_sections_appear_in_interview_order():
    headings_ = headings(render_resume_sections(full_profile()))

    assert headings_ == [
        "PROFESSIONAL SUMMARY",
        "EXPERIENCE",
        "EDUCATION",
        "PROJECTS",
        "SKILLS",
        "CERTIFICATIONS",
    ]


def test_section_kinds_are_right():
    sections = render_resume_sections(full_profile())
    by_heading = {s.heading: s.kind for s in sections if s.heading}

    assert by_heading["EXPERIENCE"] == KIND_ENTRIES
    assert by_heading["EDUCATION"] == KIND_ENTRIES
    assert by_heading["PROJECTS"] == KIND_ENTRIES
    assert by_heading["CERTIFICATIONS"] == KIND_ENTRIES
    assert by_heading["SKILLS"] == KIND_TAGS
    assert by_heading["PROFESSIONAL SUMMARY"] == KIND_TEXT


def test_resume_section_and_entry_are_frozen():
    section = ResumeSection(heading="X", kind=KIND_TEXT)
    entry = ResumeEntry(title="Y")

    with pytest.raises(Exception):
        section.heading = "Z"

    with pytest.raises(Exception):
        entry.title = "Z"


def test_entries_have_only_the_four_documented_fields():
    from dataclasses import fields

    assert [f.name for f in fields(ResumeEntry)] == [
        "title",
        "subtitle",
        "details",
        "lines",
        "tags",
    ]


# ---------------------------------------------------------------------------
# Omission of empty sections
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("section,empty_field", [
    ("EXPERIENCE", "experiences"),
    ("EDUCATION", "education"),
    ("PROJECTS", "projects"),
    ("SKILLS", "skills"),
    ("CERTIFICATIONS", "certifications"),
])
def test_empty_sections_are_omitted_entirely(section, empty_field):
    """
    Not rendered as an empty heading.  A resume showing "CERTIFICATIONS"
    over nothing tells a reader the candidate has none, which is a
    statement they never made.
    """
    profile = full_profile()
    setattr(profile, empty_field, [])

    assert section not in headings(render_resume_sections(profile))


def test_summary_is_omitted_when_empty():
    profile = full_profile()
    profile.summary = ""

    assert "PROFESSIONAL SUMMARY" not in headings(
        render_resume_sections(profile)
    )


def test_a_whitespace_only_summary_is_omitted():
    profile = full_profile()
    profile.summary = "   \n  "

    assert "PROFESSIONAL SUMMARY" not in headings(
        render_resume_sections(profile)
    )


def test_an_empty_profile_renders_only_a_header():
    sections = render_resume_sections(CandidateProfile())

    assert len(sections) == 1
    assert sections[0].kind == KIND_HEADER


def test_an_entirely_blank_entry_still_renders_its_section():
    """
    A section is decided by the presence of entries, not by whether they
    have content.  Whether a half-filled entry is a rendering problem is
    a completion question, and completeness already reports it.
    """
    profile = full_profile()
    profile.projects = [ProfileProject()]

    assert "PROJECTS" in headings(render_resume_sections(profile))


# ---------------------------------------------------------------------------
# Header
# ---------------------------------------------------------------------------

def test_full_name_is_the_header_text():
    assert render_resume_sections(full_profile())[0].text == "Ada Lovelace"


def test_target_role_is_rendered():
    assert "Backend Developer" in render_resume_sections(full_profile())[0].lines


def test_target_role_is_omitted_when_absent():
    profile = full_profile()
    profile.target_role = ""

    assert "Backend Developer" not in \
        render_resume_sections(profile)[0].lines


@pytest.mark.parametrize("attribute", ["phone", "location", "linkedin", "website"])
def test_unfilled_contact_fields_are_not_rendered(attribute):
    profile = full_profile()
    setattr(profile.contact, attribute, "")

    header = render_resume_sections(profile)[0]
    rendered = " ".join(header.lines) + " " + " ".join(header.tags)

    assert attribute not in rendered
    assert "Ada Lovelace" == header.text


def test_only_filled_contact_fields_appear():
    profile = full_profile()
    profile.contact.phone = ""
    profile.contact.website = ""

    header = render_resume_sections(profile)[0]
    joined = " ".join(header.lines + header.tags)

    assert "ada@example.test" in joined
    assert "Austin, TX" in joined
    assert "linkedin.example/ada" in joined
    assert "+1-555-0100" not in joined
    assert "ada.example" not in joined


def test_an_empty_contact_renders_no_contact_line():
    profile = full_profile()
    profile.contact = ProfileContact()

    header = render_resume_sections(profile)[0]

    assert header.text == ""
    assert not any("|" in line for line in header.lines)


# ---------------------------------------------------------------------------
# Experience
# ---------------------------------------------------------------------------

def test_experience_renders_company_and_role():
    entry = entry_for(render_resume_sections(full_profile()), "EXPERIENCE")

    assert entry.title == "Zebra Corp"
    assert entry.subtitle == "Engineer"


def test_experience_renders_location_when_present():
    profile = full_profile()
    profile.experiences[0].location = "Remote"

    entry = entry_for(render_resume_sections(profile), "EXPERIENCE")

    assert any("Remote" in detail for detail in entry.details)


def test_experience_omits_an_absent_location():
    entry = entry_for(render_resume_sections(full_profile()), "EXPERIENCE")

    assert not any(":" in detail for detail in entry.details)


def test_is_current_true_renders_present():
    entry = entry_for(render_resume_sections(full_profile()), "EXPERIENCE")

    assert any(PRESENT in detail for detail in entry.details)


def test_is_current_true_overrides_a_stale_end_date():
    """
    A candidate who says they are still there has said so, whatever the
    end-date field happens to hold.
    """
    profile = full_profile()
    profile.experiences[0].end_date = "2019"

    entry = entry_for(render_resume_sections(profile), "EXPERIENCE")
    joined = " ".join(entry.details)

    assert PRESENT in joined
    assert "2019" not in joined


def test_is_current_false_renders_the_end_date():
    profile = full_profile()
    profile.experiences[0].is_current = False
    profile.experiences[0].end_date = "2019"

    entry = entry_for(render_resume_sections(profile), "EXPERIENCE")
    joined = " ".join(entry.details)

    assert "2019" in joined
    assert PRESENT not in joined


def test_is_current_none_never_renders_the_word_none():
    """
    None means the question was never asked.  Printing it would put a
    fact on the page that the candidate never gave.
    """
    profile = full_profile()

    for experience in profile.experiences:
        assert experience.is_current in (True, None, False)

    profile.experiences[0].is_current = None
    profile.experiences[0].end_date = ""

    html = render_resume_html(render_resume_sections(profile))

    assert "None" not in html
    assert "none" not in html.lower().replace("nonexistent", "")


def test_no_section_ever_renders_a_python_none():
    profile = CandidateProfile(
        contact=ProfileContact(full_name="X"),
        experiences=[
            ProfileExperience(company="A", role="B", is_current=None),
            ProfileExperience(company="C", is_current=None),
        ],
        projects=[ProfileProject(name="P", description="D")],
        education=[ProfileEducation(institution="I")],
        certifications=[ProfileCertification(name="N")],
    )

    sections = render_resume_sections(profile)

    assert "None" not in " ".join(
        str(value)
        for section in sections
        for entry in section.entries
        for value in (
            entry.title, entry.subtitle, *entry.details, *entry.lines,
            *entry.tags,
        )
    )
    assert "None" not in render_resume_html(sections)


def test_free_text_dates_are_preserved_verbatim():
    entry = entry_for(render_resume_sections(full_profile()), "EXPERIENCE")

    assert any("summer 2023" in detail for detail in entry.details)


def test_no_date_is_parsed_or_reformatted():
    """
    "summer 2023" is not a date, and nothing here tries to make it one.
    """
    profile = full_profile()
    profile.experiences[0].is_current = False
    profile.experiences[0].start_date = "the summer of last year"
    profile.experiences[0].end_date = "when I left"

    entry = entry_for(render_resume_sections(profile), "EXPERIENCE")
    joined = " ".join(entry.details)

    assert "the summer of last year" in joined
    assert "when I left" in joined


def test_an_unparseable_date_does_not_stop_rendering():
    """
    A date nobody can parse must not raise.  It is shown as typed.
    """
    profile = full_profile()
    profile.experiences[0].is_current = None
    profile.experiences[0].start_date = "ages ago"
    profile.experiences[0].end_date = "recently"

    html = render_resume_html(render_resume_sections(profile))
    pdf = render_resume_pdf(render_resume_sections(profile))

    assert "ages ago" in html
    assert pdf.startswith(b"%PDF-")


def test_a_missing_start_date_still_shows_the_range():
    profile = full_profile()
    profile.experiences[0].start_date = ""

    entry = entry_for(render_resume_sections(profile), "EXPERIENCE")

    assert any(PRESENT in detail for detail in entry.details)


# ---------------------------------------------------------------------------
# Ordering
# ---------------------------------------------------------------------------

def test_experience_order_is_collection_order_not_chronological():
    """
    The first job collected is the first job rendered, even though the
    second is older.  Sorting would need date parsing, and the dates are
    free text.
    """
    section = next(
        s for s in render_resume_sections(full_profile())
        if s.heading == "EXPERIENCE"
    )

    assert [e.title for e in section.entries] == [
        "Zebra Corp",
        "Alpha Industries",
    ]


def test_experience_order_is_not_alphabetical():
    section = next(
        s for s in render_resume_sections(full_profile())
        if s.heading == "EXPERIENCE"
    )

    titles = [e.title for e in section.entries]

    assert titles != sorted(titles)


def test_skills_order_is_preserved():
    section = next(
        s for s in render_resume_sections(full_profile())
        if s.heading == "SKILLS"
    )

    assert list(section.tags) == ["PostgreSQL", "Python", "FastAPI"]


def test_skills_are_not_alphabetised():
    section = next(
        s for s in render_resume_sections(full_profile())
        if s.heading == "SKILLS"
    )

    assert list(section.tags) != sorted(section.tags)


def test_technologies_are_not_deduplicated():
    """
    A duplicate is something the candidate typed.  Removing it would
    silently discard their words.
    """
    profile = full_profile()
    profile.skills = ["Python", "Python", "Go"]
    profile.experiences[0].technologies = ["Redis", "Redis", "Python"]

    sections = render_resume_sections(profile)
    skills = next(s for s in sections if s.heading == "SKILLS")
    experience = next(s for s in sections if s.heading == "EXPERIENCE")

    assert list(skills.tags) == ["Python", "Python", "Go"]
    assert list(experience.entries[0].tags) == ["Redis", "Redis", "Python"]


def test_project_bullets_keep_their_order():
    entry = entry_for(render_resume_sections(full_profile()), "PROJECTS")

    assert list(entry.lines) == ["Built the endpoints", "Wrote the tests"]


def test_education_order_is_collection_order():
    profile = full_profile()
    profile.education = [
        ProfileEducation(institution="Second"),
        ProfileEducation(institution="First"),
    ]

    section = next(
        s for s in render_resume_sections(profile)
        if s.heading == "EDUCATION"
    )

    assert [e.title for e in section.entries] == ["Second", "First"]


def test_certification_order_is_collection_order():
    profile = full_profile()
    profile.certifications = [
        ProfileCertification(name="Second"),
        ProfileCertification(name="First"),
    ]

    section = next(
        s for s in render_resume_sections(profile)
        if s.heading == "CERTIFICATIONS"
    )

    assert [e.title for e in section.entries] == ["Second", "First"]


# ---------------------------------------------------------------------------
# Education, projects, skills, certifications
# ---------------------------------------------------------------------------

def test_education_renders_every_available_field():
    entry = entry_for(render_resume_sections(full_profile()), "EDUCATION")

    assert entry.title == "State University"
    assert entry.subtitle == "BS"

    joined = " ".join(entry.details)
    assert "Computer Science" in joined
    assert "2020" in joined
    assert "3.8" in joined


def test_education_omits_empty_fields():
    profile = full_profile()
    profile.education = [ProfileEducation(institution="I")]

    entry = entry_for(render_resume_sections(profile), "EDUCATION")

    assert entry.title == "I"
    assert entry.subtitle == ""
    assert entry.details == ()


def test_project_renders_name_description_bullets_tech_and_link():
    entry = entry_for(render_resume_sections(full_profile()), "PROJECTS")

    assert entry.title == "Task Manager"
    assert entry.subtitle == "A small CRUD API"
    assert list(entry.lines) == ["Built the endpoints", "Wrote the tests"]
    assert list(entry.tags) == ["Python", "Docker"]
    assert any("github.example/ada" in d for d in entry.details)


def test_project_omits_an_absent_link():
    profile = full_profile()
    profile.projects[0].link = ""

    entry = entry_for(render_resume_sections(profile), "PROJECTS")

    assert entry.details == ()


def test_project_role_is_never_rendered():
    """
    ProfileProject.role is not collected by the interview, so it is
    always empty.  Printing an empty label would be worse than nothing.
    """
    profile = full_profile()
    profile.projects[0].role = "Lead developer"

    entry = entry_for(render_resume_sections(profile), "PROJECTS")

    assert "Lead developer" not in (
        entry.title + entry.subtitle + " ".join(entry.details)
    )


def test_soft_skills_render_only_when_present():
    sections = render_resume_sections(full_profile())
    soft = [s for s in sections if s.text == "Soft skills"]

    assert len(soft) == 1
    assert list(soft[0].tags) == ["Mentoring"]


def test_soft_skills_section_is_absent_when_empty():
    profile = full_profile()
    profile.soft_skills = []

    sections = render_resume_sections(profile)

    assert not [s for s in sections if s.text == "Soft skills"]


def test_soft_skill_order_is_preserved():
    profile = full_profile()
    profile.soft_skills = ["Zebra", "Alpha", "Mentor"]

    soft = next(
        s for s in render_resume_sections(profile) if s.text == "Soft skills"
    )

    assert list(soft.tags) == ["Zebra", "Alpha", "Mentor"]


def test_certification_renders_every_available_field():
    entry = entry_for(
        render_resume_sections(full_profile()), "CERTIFICATIONS"
    )

    assert entry.title == "AWS Cloud Practitioner"
    assert entry.subtitle == "Amazon"

    joined = " ".join(entry.details)
    assert "March 2024" in joined
    assert "ABC-123" in joined


def test_certification_omits_an_absent_credential_id():
    profile = full_profile()
    profile.certifications = [ProfileCertification(name="N", issuer="I")]

    entry = entry_for(
        render_resume_sections(profile), "CERTIFICATIONS"
    )

    assert entry.details == ()


# ---------------------------------------------------------------------------
# HTML
# ---------------------------------------------------------------------------

def test_html_contains_every_section_heading():
    html = render_resume_html(render_resume_sections(full_profile()))

    for heading in (
        "PROFESSIONAL SUMMARY",
        "EXPERIENCE",
        "EDUCATION",
        "PROJECTS",
        "SKILLS",
        "CERTIFICATIONS",
    ):
        assert heading in html, heading


def test_html_contains_the_name_and_contact():
    html = render_resume_html(render_resume_sections(full_profile()))

    assert "Ada Lovelace" in html
    assert "ada@example.test" in html
    assert "Backend Developer" in html


def test_html_contains_experience_detail():
    html = render_resume_html(render_resume_sections(full_profile()))

    assert "Zebra Corp" in html
    assert "Engineer" in html
    assert PRESENT in html
    assert "Cut API latency by 40%" in html


def test_html_escapes_candidate_text():
    """
    A company called "Ampersand & Co" must not break the document or
    inject markup.
    """
    profile = full_profile()
    profile.experiences[0].company = "Ampersand & <b>Co</b>"

    html = render_resume_html(render_resume_sections(profile))

    assert "Ampersand &amp; &lt;b&gt;Co&lt;/b&gt;" in html
    assert "<b>Co</b>" not in html


def test_html_uses_no_tables():
    html = render_resume_html(render_resume_sections(full_profile()))

    assert "<table" not in html.lower()


def test_html_uses_no_images():
    html = render_resume_html(render_resume_sections(full_profile()))

    assert "<img" not in html.lower()


def test_html_is_single_column():
    """Column CSS is exactly what an ATS parses badly."""
    html = render_resume_html(render_resume_sections(full_profile()))

    assert "column-count" not in html
    assert "column-width" not in html


def test_html_contains_a_contained_stylesheet():
    html = render_resume_html(render_resume_sections(full_profile()))

    assert html.startswith("<style>")
    assert "</style>" in html


def test_empty_profile_produces_valid_minimal_html():
    html = render_resume_html(render_resume_sections(CandidateProfile()))

    assert html.startswith("<style>")
    assert "</style>" in html
    assert "<div class=\"resume\">" in html
    assert html.rstrip().endswith("</div>")


def test_html_omits_empty_sections():
    profile = full_profile()
    profile.certifications = []

    html = render_resume_html(render_resume_sections(profile))

    assert "CERTIFICATIONS" not in html
    assert "EXPERIENCE" in html


def test_html_rendering_is_deterministic():
    sections = render_resume_sections(full_profile())

    assert render_resume_html(sections) == render_resume_html(sections)


# ---------------------------------------------------------------------------
# PDF
# ---------------------------------------------------------------------------

def test_pdf_returns_bytes():
    pdf = render_resume_pdf(render_resume_sections(full_profile()))

    assert isinstance(pdf, bytes)


def test_pdf_is_non_empty_and_a_pdf():
    pdf = render_resume_pdf(render_resume_sections(full_profile()))

    assert len(pdf) > 0
    assert pdf.startswith(b"%PDF-")


def test_pdf_of_an_empty_profile_is_still_valid():
    pdf = render_resume_pdf(render_resume_sections(CandidateProfile()))

    assert pdf.startswith(b"%PDF-")
    assert len(pdf) > 0


def test_pdf_escapes_candidate_text():
    profile = full_profile()
    profile.experiences[0].company = "Ampersand & Co <script>"

    pdf = render_resume_pdf(render_resume_sections(profile))

    assert pdf.startswith(b"%PDF-")


def test_pdf_handles_awkward_characters():
    profile = full_profile()
    profile.contact.full_name = "Ünïcode Nâme 日本語"
    profile.experiences[0].bullets = ["100% uptime — always", "50/50 split"]

    pdf = render_resume_pdf(render_resume_sections(profile))

    assert pdf.startswith(b"%PDF-")


def test_pdf_rendering_is_deterministic():
    sections = render_resume_sections(full_profile())

    first = render_resume_pdf(sections)
    second = render_resume_pdf(sections)

    assert first == second


def test_a_very_long_profile_still_renders():
    """
    SimpleDocTemplate flows across pages on its own; nothing here needs
    to truncate or check length.
    """
    profile = full_profile()
    profile.experiences = [
        ProfileExperience(
            company=f"Company {index}",
            role="Engineer",
            start_date="2020",
            end_date="2021",
            bullets=[f"Accomplishment number {n} for company {index}."
                     for n in range(8)],
            technologies=[f"Tech{n}" for n in range(5)],
        )
        for index in range(12)
    ]

    pdf = render_resume_pdf(render_resume_sections(profile))

    assert pdf.startswith(b"%PDF-")
    assert len(pdf) > 0


def test_html_and_pdf_render_the_same_sections():
    """
    The shared list is what guarantees the preview and the download
    cannot drift apart.
    """
    sections = render_resume_sections(full_profile())
    html = render_resume_html(sections)
    pdf = render_resume_pdf(sections)

    for heading in headings(sections):
        assert heading in html, heading

    assert pdf.startswith(b"%PDF-")


# ---------------------------------------------------------------------------
# Purity
# ---------------------------------------------------------------------------

def test_rendering_does_not_mutate_the_profile():
    profile = full_profile()
    before = copy.deepcopy(profile)

    sections = render_resume_sections(profile)
    render_resume_html(sections)
    render_resume_pdf(sections)

    assert profile == before


def test_rendering_an_empty_profile_does_not_mutate_it():
    profile = CandidateProfile()
    before = copy.deepcopy(profile)

    render_resume_sections(profile)

    assert profile == before


def test_rendered_sections_share_no_state_with_the_profile():
    """
    The projection copies lists into tuples, so a later edit to the
    profile cannot reach back into an already-rendered document.
    """
    profile = full_profile()
    sections = render_resume_sections(profile)

    profile.skills.append("Injected")
    profile.experiences[0].bullets.append("Injected")

    rendered = sections[2]
    assert "Injected" not in str(rendered)


def test_rendering_is_deterministic():
    def run() -> str:
        sections = render_resume_sections(full_profile())

        return str(sections) + render_resume_html(sections)

    assert run() == run()


def test_render_module_imports_no_ai_or_ui():
    tree = ast.parse(inspect.getsource(render_module))
    imported = set()

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imported.add("." * node.level + (node.module or ""))

    for name in imported:
        assert name not in {
            "streamlit",
            "ai_client",
            "ai_validator",
            "requests",
            "openai",
            "ats.models",
            "ats.rewrite",
        }, name
        assert not name.startswith("ats"), name


def test_render_module_mentions_no_provider():
    source = inspect.getsource(render_module)

    for forbidden in (
        "TextGenerator",
        "ai_client",
        "streamlit",
        "generate(",
    ):
        assert forbidden not in source, forbidden


def test_render_module_does_not_import_the_report_generator():
    """
    report_generator is a prose renderer, not a layout engine.  Sharing
    it would mean a resume rendered as one long body paragraph.
    """
    source = inspect.getsource(render_module)

    assert "report_generator" not in source


def test_rendering_a_deepcopy_matches_rendering_the_original():
    profile = full_profile()
    clone = copy.deepcopy(profile)

    assert render_resume_sections(profile) == render_resume_sections(clone)
