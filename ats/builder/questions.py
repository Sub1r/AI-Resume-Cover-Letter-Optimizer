"""The initial builder interview, written down in order.

This module is the *specification* of the interview, and nothing more.
It holds no state, reads no profile, and talks to no model.  Its one job
is to answer "what gets asked, in what order, and does the answer
block completion" in a form a reader can check by eye and a test can
assert on.

Deliberately not here:

  * an LLM interviewer.  That step will consume this list; it does not
    get to define it.
  * dynamic branching.  There is no "if they said no, skip section 3".
    The flow is one flat ordered list, so the sequence a candidate sees
    is readable and testable.  Branching is a later change that can be
    made against a known-good baseline.
  * a path parser.  ``experiences.company`` is a label, not something
    this module resolves.  Deciding what a path means is the future
    answers layer's job.

The ``experiences.``/``education.`` style prefix names the *section*, not
an index.  Each of those sections is a repeatable list, so the actual
path once a candidate is on their second job needs an index this
deliberately flat format does not carry.  The prefix plus field name
still corresponds to a real ``CandidateProfile`` field, which is what the
tests check.
"""

from __future__ import annotations

from dataclasses import dataclass

# Section names.  Plain strings, because these are labels for a reader
# and a log line, not a type that needs enforcing.
SECTION_PERSONAL = "personal"
SECTION_TARGET_ROLE = "target_role"
SECTION_EXPERIENCE = "experience"
SECTION_EDUCATION = "education"
SECTION_PROJECTS = "projects"
SECTION_SKILLS = "skills"
SECTION_CERTIFICATIONS = "certifications"

SECTIONS = (
    SECTION_PERSONAL,
    SECTION_TARGET_ROLE,
    SECTION_EXPERIENCE,
    SECTION_EDUCATION,
    SECTION_PROJECTS,
    SECTION_SKILLS,
    SECTION_CERTIFICATIONS,
)


@dataclass(frozen=True, slots=True)
class BuilderQuestion:
    """
    One question in the initial interview.

    ``required`` means: if the candidate has anything at all in this
    section, an unanswered required question keeps the profile
    incomplete.  For a question outside a repeatable section - a contact
    field, say - it simply means the answer is needed.

    The section-qualified reading matters for the repeatable sections.  A
    candidate with one half-filled education entry has *started* the
    section, so ``education.degree`` is now required of them; a
    candidate with no education entries at all is never asked it.
    ``completeness.profile_missing_fields`` is where that rule lives.
    """

    field_path: str
    question: str
    required: bool
    section: str


BUILDER_QUESTIONS: tuple[BuilderQuestion, ...] = (
    # 1. Personal information ------------------------------------------
    BuilderQuestion(
        "contact.full_name",
        "What is your full name?",
        True,
        SECTION_PERSONAL,
    ),
    BuilderQuestion(
        "contact.email",
        "What email address should we use?",
        True,
        SECTION_PERSONAL,
    ),
    BuilderQuestion(
        "contact.phone",
        "Do you want a phone number on the resume?",
        False,
        SECTION_PERSONAL,
    ),
    BuilderQuestion(
        "contact.location",
        "What city and country are you based in?",
        False,
        SECTION_PERSONAL,
    ),
    BuilderQuestion(
        "contact.linkedin",
        "Do you have a LinkedIn profile to include?",
        False,
        SECTION_PERSONAL,
    ),
    BuilderQuestion(
        "contact.website",
        "Do you have a portfolio or website to include?",
        False,
        SECTION_PERSONAL,
    ),

    # 2. Target role -----------------------------------------------------
    BuilderQuestion(
        "target_role",
        "What job title are you targeting?",
        True,
        SECTION_TARGET_ROLE,
    ),

    # 3. Work experience -------------------------------------------------
    # The yes/no first: it is what lets completeness accept "no
    # experience" as a finished answer rather than a gap.
    BuilderQuestion(
        "has_experience",
        "Do you have any work experience to include?",
        True,
        SECTION_EXPERIENCE,
    ),
    BuilderQuestion(
        "experiences.company",
        "Which company did you work for?",
        True,
        SECTION_EXPERIENCE,
    ),
    BuilderQuestion(
        "experiences.role",
        "What was your role there?",
        True,
        SECTION_EXPERIENCE,
    ),
    BuilderQuestion(
        "experiences.location",
        "Where was that job based?",
        False,
        SECTION_EXPERIENCE,
    ),
    BuilderQuestion(
        "experiences.start_date",
        "When did you start?",
        True,
        SECTION_EXPERIENCE,
    ),
    BuilderQuestion(
        "experiences.is_current",
        "Are you still working there?",
        True,
        SECTION_EXPERIENCE,
    ),
    # Only meaningful for a past role, so optional.  Required=True on
    # end_date would make every current job permanently incomplete.
    BuilderQuestion(
        "experiences.end_date",
        "When did you leave?",
        False,
        SECTION_EXPERIENCE,
    ),
    BuilderQuestion(
        "experiences.bullets",
        "What did you actually do there? Please describe a few "
        "things you accomplished and how you did them.",
        True,
        SECTION_EXPERIENCE,
    ),
    BuilderQuestion(
        "experiences.technologies",
        "Which technologies did you use in that job?",
        False,
        SECTION_EXPERIENCE,
    ),

    # 4. Education -------------------------------------------------------
    BuilderQuestion(
        "education.institution",
        "Which school or university did you attend?",
        True,
        SECTION_EDUCATION,
    ),
    BuilderQuestion(
        "education.degree",
        "What did you study, and what qualification did you get?",
        True,
        SECTION_EDUCATION,
    ),
    BuilderQuestion(
        "education.field_of_study",
        "What was your field of study?",
        False,
        SECTION_EDUCATION,
    ),
    BuilderQuestion(
        "education.start_date",
        "When did you start studying?",
        False,
        SECTION_EDUCATION,
    ),
    BuilderQuestion(
        "education.end_date",
        "When did you finish?",
        False,
        SECTION_EDUCATION,
    ),
    BuilderQuestion(
        "education.grade",
        "Do you want a grade or GPA on the resume?",
        False,
        SECTION_EDUCATION,
    ),

    # 5. Projects --------------------------------------------------------
    BuilderQuestion(
        "projects.name",
        "What is the project called?",
        True,
        SECTION_PROJECTS,
    ),
    BuilderQuestion(
        "projects.description",
        "What does the project do?",
        True,
        SECTION_PROJECTS,
    ),
    BuilderQuestion(
        # bullets, not role.  "What did you contribute" is a question
        # about work done, and ProfileProject.bullets is the
        # user-stated accomplishments list - the same shape as
        # experiences.bullets.  ProfileProject.role stays unasked and is
        # left available for a later question about a job title within
        # the project.
        "projects.bullets",
        "What was your contribution to this project? Please describe "
        "a few things you built or accomplished.",
        False,
        SECTION_PROJECTS,
    ),
    BuilderQuestion(
        "projects.technologies",
        "Which technologies did you build it with?",
        False,
        SECTION_PROJECTS,
    ),
    BuilderQuestion(
        "projects.link",
        "Is there a link to the project?",
        False,
        SECTION_PROJECTS,
    ),

    # 6. Skills ----------------------------------------------------------
    BuilderQuestion(
        "skills",
        "Which technical skills do you want to highlight?",
        True,
        SECTION_SKILLS,
    ),
    BuilderQuestion(
        "soft_skills",
        "Do any soft skills stand out, like mentoring or communication?",
        False,
        SECTION_SKILLS,
    ),

    # 7. Certifications --------------------------------------------------
    BuilderQuestion(
        "certifications.name",
        "What is the name of the certification?",
        True,
        SECTION_CERTIFICATIONS,
    ),
    BuilderQuestion(
        "certifications.issuer",
        "Who issued it?",
        False,
        SECTION_CERTIFICATIONS,
    ),
    BuilderQuestion(
        "certifications.issued_date",
        "When did you get it?",
        False,
        SECTION_CERTIFICATIONS,
    ),
    BuilderQuestion(
        "certifications.credential_id",
        "Is there a credential ID you want to list?",
        False,
        SECTION_CERTIFICATIONS,
    ),
)


def question_for(field_path: str) -> BuilderQuestion | None:
    """
    Look up the question for a field path, or None if there is none.

    Plain dict lookup.  This module has no notion of a path grammar, so
    this cannot resolve a dynamic path like ``experiences[2].role`` -
    and pretending otherwise would be the first step toward the parser
    this file is trying not to grow.
    """
    for question in BUILDER_QUESTIONS:
        if question.field_path == field_path:
            return question

    return None
