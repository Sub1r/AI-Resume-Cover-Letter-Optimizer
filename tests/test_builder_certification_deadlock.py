"""
The certification deadlock: a certification with no name, and no way to
give it one.

A candidate who declines ``certifications.name`` while the section is
still unstarted is declining the whole section - that is what
``flow._stays_pending`` decides, and it is right, because nothing
exists yet for the answer to belong to.  Answering ``certifications.
issuer`` a moment later *does* create the entry.  The profile now holds a
certification with an issuer and no name, the name was marked asked
before the entry existed, and nothing asks it again:
``profile_missing_fields`` reported ``certifications[0].name`` for ever,
the screen offered "Add another certification", and answering that
created a *second* entry while the first stayed nameless.  The cycle
repeated and the resume never rendered.

Two things are being pinned down here, and they are deliberately
separate.

The data path - ``add_certification`` creates a ``ProfileCertification``,
``apply_answer`` writes the candidate's own words into that entry,
``profile_missing_fields`` stops reporting the name, and
``profile_is_complete`` agrees.  Those are the four claims the report
asks for, and they are checked on the layers that own them.

And the repair: the flow must not abandon an entry that still needs a
required answer, whether the gap comes from an answer that arrived
later (``flow._reopen_gaps``) or from another section's entry being
filled in between (``flow._stays_pending`` reading the profile rather
than the cursor).  The tests that would have caught the deadlock are
here as the flow, not as the UI, because that is where the decision is
made.

The last three run the real Streamlit builder through ``AppTest``,
because the parts that only exist once Streamlit is running - the
button, the form, the download buttons - cannot be asserted on from
anywhere else.
"""

import pathlib

from streamlit.testing.v1 import AppTest

from ats.builder import next_question, start_session, submit_answer
from ats.builder.completeness import (
    profile_is_complete,
    profile_missing_fields,
)
from ats.builder.flow import begin_entry
from ats.builder.models import (
    CandidateProfile,
    ProfileCertification,
    ProfileContact,
)
from ats.builder.questions import BOOL, BUILDER_QUESTIONS, question_for

FIXTURE = pathlib.Path(__file__).parent / "builder_ui_fixture.py"

CERT_NAME = "certifications.name"
CERT_ISSUER = "certifications.issuer"


def q(path: str):
    return question_for(path)


def sensible(question) -> object:
    """A valid answer for *question*, of the right type."""
    return True if question.value_kind == BOOL else "value"


def answer_until(session, path: str, answer=None) -> None:
    """
    Answer validly until *path* is the question on screen, then answer it
    with *answer* (a valid filler when none is given).

    Spelled out rather than imported because the interesting part of
    these tests is which question the flow is on, not the walking.
    """
    while True:
        step = next_question(session)

        assert step is not None, f"ran out of questions before {path}"

        if step.question.field_path == path:
            if answer is None:
                answer = sensible(step.question)

            submit_answer(session, step.question, answer)

            return

        submit_answer(session, step.question, sensible(step.question))


def complete_profile(*certifications: ProfileCertification) -> CandidateProfile:
    """
    The least profile that renders, plus whatever certifications the test
    is about.  Without the rest filled in, a missing certification name
    would be lost among every other missing field.
    """
    profile = CandidateProfile(
        contact=ProfileContact(
            full_name="Ada Lovelace",
            email="ada@example.test",
        ),
        target_role="Backend Developer",
        has_experience=False,
        skills=["Python"],
    )
    profile.certifications.extend(certifications)

    return profile


# ---------------------------------------------------------------------------
# The data path
# ---------------------------------------------------------------------------
#
# Requirement 1 to 4.  Each claim is made against the layer that owns it,
# because a test that passed every layer at once would not say which one
# broke.

def test_adding_a_certification_creates_a_profile_certification():
    """
    ``add_certification`` is explicit entry creation, and it is the only
    thing that may grow the list: an entry appearing by itself would make
    "which certification was that?" depend on the order questions
    happened to arrive in.
    """
    profile = start_session().profile

    entry = profile.add_certification()

    assert isinstance(entry, ProfileCertification)
    assert profile.certifications == [entry]


def test_answering_the_certification_name_writes_into_that_entry():
    session = start_session()
    entry = begin_entry(session, q(CERT_NAME))

    submit_answer(session, q(CERT_NAME), "AWS Cloud Practitioner")

    assert entry.name == "AWS Cloud Practitioner"
    assert session.profile.certifications == [entry]


def test_a_named_certification_is_not_reported_as_missing():
    profile = complete_profile(ProfileCertification(name="AWS"))

    assert "certifications[0].name" not in profile_missing_fields(profile)


def test_completeness_reflects_the_populated_certification():
    """
    Requirements 3 and 4 together, because "not reported" and "complete"
    are the same claim told from two ends, and a fix that only satisfied
    one of them would still strand the candidate.
    """
    profile = complete_profile(ProfileCertification(name="AWS"))

    assert profile_missing_fields(profile) == []
    assert profile_is_complete(profile) is True

    profile.certifications.append(ProfileCertification(name=""))

    assert profile_missing_fields(profile) == ["certifications[1].name"]
    assert profile_is_complete(profile) is False


def test_an_issuer_alone_does_not_name_a_certification():
    """
    The state the deadlock reached, stated plainly: an entry with an
    issuer and no name is genuinely incomplete, and completeness must
    keep saying so.  Nothing here may make it pass.
    """
    profile = complete_profile(ProfileCertification(issuer="Amazon"))

    assert profile_missing_fields(profile) == ["certifications[0].name"]
    assert profile_is_complete(profile) is False


def test_the_flow_and_the_checklist_read_one_rule_about_an_entry():
    """
    The fix reads what an entry still needs instead of restating it, so
    the two readers are checked against each other: whatever
    ``flow`` re-opens has to be exactly what the candidate is shown as
    missing.  Two copies of that rule would drift, and the drift would be
    invisible until a resume refused to render.
    """
    from ats.builder.completeness import (
        entry_missing_fields,
        first_incomplete_entry,
    )

    entry = ProfileCertification(issuer="Amazon")
    profile = complete_profile(ProfileCertification(name="AWS"), entry)

    assert entry_missing_fields("certifications", entry) == ["name"]
    assert first_incomplete_entry(profile, "certifications") is entry
    assert profile_missing_fields(profile) == ["certifications[1].name"]

    # A finished entry is nobody's outstanding business.
    assert first_incomplete_entry(
        complete_profile(ProfileCertification(name="AWS")), "certifications"
    ) is None


# ---------------------------------------------------------------------------
# The deadlock
# ---------------------------------------------------------------------------

def declined_name_then_answered_issuer():
    """
    The reported sequence, reduced to the flow: the name is declined
    while the section is unstarted, then the issuer is answered, which is
    what creates the entry.
    """
    session = start_session()

    answer_until(session, "has_experience", False)
    answer_until(session, CERT_NAME, "")
    answer_until(session, CERT_ISSUER, "Amazon")

    return session


def test_the_certification_name_is_asked_again_once_the_entry_exists():
    """
    The heart of it.  ``certifications.name`` was marked asked while
    nothing existed to hold it, so the flow has to un-mark it at the
    moment the entry appears - otherwise the candidate is shown a resume
    that is missing something and offered no question that could fill it.
    """
    session = declined_name_then_answered_issuer()

    assert CERT_NAME not in session.asked

    step = next_question(session)

    assert step is not None
    assert step.question.field_path == CERT_NAME


def test_the_outstanding_name_is_asked_against_the_entry_that_exists():
    session = declined_name_then_answered_issuer()
    entry = session.profile.certifications[0]

    step = next_question(session)

    assert step.entry is entry

    submit_answer(session, step.question, "AWS Cloud Practitioner")

    assert entry.name == "AWS Cloud Practitioner"
    assert session.profile.certifications == [entry]


def test_the_supplied_name_clears_the_missing_field():
    session = declined_name_then_answered_issuer()

    submit_answer(session, q(CERT_NAME), "AWS Cloud Practitioner")

    assert "certifications[0].name" not in profile_missing_fields(
        session.profile
    )
    assert profile_is_complete(session.profile) is True


def test_the_name_is_not_lost_when_another_section_is_opened_in_between():
    """
    The same deadlock reached the long way round, and the reason a
    cursor-based test would have missed it.

    Opening a section clears ``current_entry``, which is what the
    "Add another job" button does.  If "the candidate is inside a
    section" were the test for "this section has been started", the
    certification section would look empty again here, the declined name
    would be recorded as declining the whole section, and the flow would
    run dry with a nameless certification on the profile.  The profile
    records that the section was started, so the profile is what the flow
    reads.
    """
    session = declined_name_then_answered_issuer()

    session.current_entry = None  # as opening another section does

    assert session.profile.certifications[0].name == ""

    submit_answer(session, q(CERT_NAME), "")

    assert CERT_NAME not in session.asked
    assert next_question(session).question.field_path == CERT_NAME


def test_adding_a_certification_does_not_abandon_one_that_has_no_name():
    """
    What the "Add another certification" button used to do.  A second
    entry created here would take the candidate's name and leave the
    first certification nameless for ever, so the flow finishes the entry
    that needs an answer instead.
    """
    profile = complete_profile(ProfileCertification(issuer="Amazon"))
    session = start_session(profile=profile)

    entry = begin_entry(session, q(CERT_NAME))

    assert entry is profile.certifications[0]
    assert len(profile.certifications) == 1

    submit_answer(session, q(CERT_NAME), "AWS Cloud Practitioner")

    assert profile.certifications[0].name == "AWS Cloud Practitioner"
    assert profile_is_complete(profile) is True


# ---------------------------------------------------------------------------
# Semantics that had to survive the fix
# ---------------------------------------------------------------------------

def test_a_certification_section_can_still_be_declined_whole():
    """
    A candidate with no certifications must still be able to finish.  No
    entry means nothing for completeness to ask about, so declining stays
    a way of saying "none of these".
    """
    session = start_session()
    answer_until(session, "has_experience", False)
    answer_until(session, "skills", "Python, FastAPI")
    answer_until(session, "soft_skills", "Mentoring")

    for question in BUILDER_QUESTIONS:
        if question.field_path.startswith("certifications."):
            submit_answer(session, question, "")

    assert session.profile.certifications == []
    assert next_question(session) is None
    assert session.complete is True


def test_a_named_certification_is_asked_only_once():
    """
    The other half: re-opening a gap must not turn into asking for
    something already given, or the interview would never move on.  The
    question is settled by where the flow goes next, not by what the
    bookkeeping holds.
    """
    session = start_session()
    answer_until(session, "has_experience", False)
    answer_until(session, CERT_NAME, "AWS Cloud Practitioner")
    answer_until(session, CERT_ISSUER, "Amazon")

    step = next_question(session)

    assert step.question.field_path == "certifications.issued_date"

    session.current_entry = None
    submit_answer(session, q(CERT_NAME), "")

    assert session.profile.certifications[0].name == "AWS Cloud Practitioner"
    assert next_question(session).question.field_path == (
        "certifications.issued_date"
    )


def test_a_second_certification_is_still_created():
    """
    "Add another certification" has to keep working.  An entry that is
    finished is not resumed - a second one is created - or the button
    would stop meaning anything.
    """
    session = start_session()
    answer_until(session, "has_experience", False)
    answer_until(session, CERT_NAME, "AWS Cloud Practitioner")

    first = session.profile.certifications[0]
    session.current_entry = None  # as opening the section again does

    second = begin_entry(session, q(CERT_NAME))

    assert second is not first
    assert len(session.profile.certifications) == 2

    submit_answer(session, q(CERT_NAME), "Azure Administrator")

    assert session.profile.certifications[1].name == "Azure Administrator"


def test_the_other_sections_are_fixed_by_the_same_rule():
    """
    Nothing about this was ever about certifications.  A project whose
    name was declined and whose technologies were supplied afterwards
    deadlocked in exactly the same way, so the fix is checked where the
    report did not look.
    """
    session = start_session()
    answer_until(session, "has_experience", False)
    answer_until(session, "projects.name", "")
    submit_answer(session, q("projects.description"), "")
    submit_answer(session, q("projects.bullets"), "")
    submit_answer(session, q("projects.technologies"), "Docker")

    step = next_question(session)

    assert step.question.field_path == "projects.name"
    assert step.entry is session.profile.projects[0]

    submit_answer(session, step.question, "Task Manager")

    assert session.profile.projects[0].name == "Task Manager"
    assert "projects[0].name" not in profile_missing_fields(session.profile)


# ---------------------------------------------------------------------------
# The real Streamlit builder
# ---------------------------------------------------------------------------
#
# Driven through ``AppTest`` against the same fixture ``test_builder_ui``
# uses, because the click, the form and the download buttons only exist
# while Streamlit is running.

CERT_ANSWERS = {
    "contact.full_name": "Ada Lovelace",
    "contact.email": "ada@example.test",
    "target_role": "Backend Developer",
    "experiences.company": "Acme",
    "experiences.role": "Engineer",
    "experiences.start_date": "2023",
    "experiences.bullets": "Cut API latency by 40%",
    "experiences.technologies": "Python, Redis",
    "education.institution": "State University",
    "education.degree": "BSc Computer Science",
    "projects.name": "Task Manager",
    "projects.description": "A CRUD API for a small team",
    "skills": "Python, FastAPI",
    CERT_ISSUER: "Amazon",
    "certifications.issued_date": "March 2024",
    "certifications.credential_id": "ABC-123",
    CERT_NAME: "AWS Cloud Practitioner",
}


def boot():
    app = AppTest.from_file(str(FIXTURE), default_timeout=30)
    app.run()

    return app


def field(app) -> str:
    return app.text[0].value[len("FIELD="):]


def session(app):
    return app.session_state["builder_session"]


def downloads(app):
    return app.get("download_button")


def shown(app) -> str:
    return "\n".join(m.value for m in app.markdown)


def button(app, label):
    for widget in app.button:
        if widget.label == label:
            return widget

    raise AssertionError(
        f"no button {label!r}; page has {[b.label for b in app.button]}"
    )


def step(app, answer=None):
    """Answer the question on screen once."""
    answer = CERT_ANSWERS.get(field(app), "") if answer is None else answer

    if app.radio:
        app.radio[0].set_value(answer if answer in ("Yes", "No") else "No")
    elif app.text_area:
        app.text_area[0].set_value(answer)
    else:
        app.text_input[0].set_value(answer)

    app.run()
    app.button[0].click().run()

    return app


def walk_to(app, path, limit=45):
    """Answer validly until *path* is the question on screen."""
    for _ in range(limit):
        if field(app) == path:
            return app

        app = step(app)

    raise AssertionError(f"never reached {path!r}; stuck on {field(app)!r}")


def walk_all(app, limit=45):
    """Answer until the flow has no question left."""
    for _ in range(limit):
        if field(app) == "":
            return app

        app = step(app)

    raise AssertionError(f"flow never drained; stuck on {field(app)!r}")


def interrupted_certification():
    """
    A running app sitting on the question the deadlock could not reach:
    the name is declined while the section is unstarted, and the issuer is
    answered afterwards, which is what creates the entry.

    Note what the running app no longer allows.  Under the old behaviour
    this was where the interview stalled at 33 of 33 with a nameless
    certification; the flow now offers the name again, so the app cannot
    be parked in that state by answering.
    """
    app = boot()
    app = walk_to(app, "has_experience")
    app = step(app, answer="Yes")
    app = walk_to(app, CERT_NAME)
    app = step(app, answer="")
    app = step(app, answer="Amazon")

    return app


def test_the_builder_asks_the_certification_name_again():
    """
    Requirement 5, first half: the screen goes back to the name instead
    of stalling on a resume it says is missing one.
    """
    app = interrupted_certification()
    profile = session(app).profile

    assert field(app) == CERT_NAME
    assert len(profile.certifications) == 1
    assert profile.certifications[0].issuer == "Amazon"
    assert profile.certifications[0].name == ""
    assert "certifications[0].name" in profile_missing_fields(profile)
    assert session(app).complete is False


def test_the_builder_fills_the_certification_it_created():
    app = interrupted_certification()

    app = step(app, answer="AWS Cloud Practitioner")
    app = walk_all(app)

    profile = session(app).profile

    assert len(profile.certifications) == 1
    assert profile.certifications[0].name == "AWS Cloud Practitioner"
    assert profile_missing_fields(profile) == []
    assert profile_is_complete(profile) is True


def test_the_builder_can_add_a_certification_and_reach_the_preview():
    """
    Requirement 5, in full, and along the reported route: the candidate
    presses "Add another certification" from the screen that used to be
    stuck, and the resume becomes reachable.  Both certifications end up
    named, which is what the old cycle prevented.
    """
    app = interrupted_certification()
    app = step(app, answer="AWS Cloud Practitioner")
    app = walk_all(app)

    button(app, "Add another certification").click().run()
    app = step(app, answer="Azure Administrator AZ-104")
    app = walk_all(app)

    profile = session(app).profile

    assert [c.name for c in profile.certifications] == [
        "AWS Cloud Practitioner",
        "Azure Administrator AZ-104",
    ]
    assert field(app) == ""
    assert session(app).complete is True
    assert "Your resume" in shown(app)


def test_the_downloads_become_available_once_the_certification_is_named():
    """
    Requirement 6.  The downloads are the thing the candidate actually
    came for, so they are asserted by name and by extension rather than
    counted.
    """
    app = interrupted_certification()

    assert not [
        d for d in downloads(app) if d.label.startswith("Download resume")
    ]

    app = step(app, answer="AWS Cloud Practitioner")
    app = walk_all(app)

    pdf = next(d for d in downloads(app) if d.label == "Download resume (PDF)")
    html = next(d for d in downloads(app) if d.label == "Download resume (HTML)")

    assert pdf.label == "Download resume (PDF)"
    assert pdf.url.endswith(".pdf")
    assert html.label == "Download resume (HTML)"
    assert html.url.endswith(".html")
