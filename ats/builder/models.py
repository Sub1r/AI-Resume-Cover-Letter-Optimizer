"""Structured facts a candidate has actually stated.

These models are the source of truth for Builder v1.  Resume content is
written *from* a CandidateProfile, never by a model inventing it, so
every field here exists to hold something the candidate said.

They are deliberately NOT the ATS models.  ``ats.models`` is the read
model of a *document*: the ATS ``Experience`` carries only a company, a
role and two string dates, because that is all the deterministic parser
recovers from flat text.  A CandidateProfile is the write model of a
*person* and must hold accomplishments, technologies, and the difference
between "ended" and "current" - none of which a parser produces.

Dates are stored exactly as the candidate stated them ("summer 2023",
"now") and are never parsed here.  ``ats.experience`` calls ``int()`` on
its own date strings, so sharing a type with that package would let a
conversational answer reach the ATS engine.

The ``Profile`` prefix keeps the two domains legible: an accidental
import of the ATS model instead of the builder model is obvious in a
traceback rather than silent.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class ProfileContact:
    """
    How the candidate can be reached.
    """

    full_name: str = ""
    email: str = ""
    phone: str = ""
    location: str = ""
    linkedin: str = ""
    website: str = ""


@dataclass
class ProfileExperience:
    """
    A role the candidate held.

    ``bullets`` are accomplishments the candidate stated, in their own
    words.  They are the substance of a resume and are never synthesised.
    """

    company: str = ""
    role: str = ""
    start_date: str = ""
    end_date: str = ""

    # Tri-state, for the same reason as CandidateProfile.has_experience:
    #   None  - not asked, or not answered
    #   True  - the candidate said they still hold the role
    #   False - the candidate said they have left it
    # A plain False would record "never asked" as "explicitly left",
    # which is a fact the candidate never gave.  Combined with an empty
    # end_date it is the only thing that can say whether a role is
    # current, so a False default would let the renderer state something
    # untrue.
    is_current: bool | None = None

    location: str = ""
    bullets: list[str] = field(default_factory=list)

    # A list, not a set.  The candidate chose this order, and a resume
    # has to render it back in that order; a set would discard it and
    # make the rendered document depend on hash ordering.
    technologies: list[str] = field(default_factory=list)


@dataclass
class ProfileEducation:
    """
    A qualification the candidate holds.
    """

    institution: str = ""
    degree: str = ""
    field_of_study: str = ""
    start_date: str = ""
    end_date: str = ""
    grade: str = ""


@dataclass
class ProfileProject:
    """
    Something the candidate built, outside or alongside employment.
    """

    name: str = ""
    description: str = ""
    role: str = ""
    start_date: str = ""
    end_date: str = ""
    technologies: list[str] = field(default_factory=list)
    link: str = ""
    bullets: list[str] = field(default_factory=list)


@dataclass
class ProfileCertification:
    """
    A credential the candidate holds.

    Separate from ProfileExperience on purpose: a certification is
    evidence of the credential, not of hands-on work with it.
    """

    name: str = ""
    issuer: str = ""
    issued_date: str = ""
    credential_id: str = ""


@dataclass
class CandidateProfile:
    """
    Everything a candidate has stated about themselves.

    The profile is the single source of truth for the builder.  A later
    generation step reads this structure; the LLM's role is bounded to
    collecting the facts that land here.

    Field order mirrors the interview order, so reading top to bottom is
    the order the candidate is asked in.
    """

    contact: ProfileContact = field(default_factory=ProfileContact)

    # The role the candidate is aiming at.  Not a fact about their
    # history, which is why it lives here rather than in ProfileContact.
    target_role: str = ""

    # Tri-state, and the tri-state is the point:
    #   None  - not asked yet, or not answered
    #   True  - has experience, and the entries below are expected
    #   False - explicitly said they have none
    # A plain bool default of False would make "never asked" look
    # identical to "no experience", and an empty resume would be
    # indistinguishable from a complete one.
    has_experience: bool | None = None

    summary: str = ""

    # Lists, not sets: see ProfileExperience.technologies.  Order is a
    # fact about what the candidate said, so it is preserved rather than
    # discarded at collection time.
    skills: list[str] = field(default_factory=list)
    soft_skills: list[str] = field(default_factory=list)
    experiences: list[ProfileExperience] = field(default_factory=list)
    projects: list[ProfileProject] = field(default_factory=list)
    education: list[ProfileEducation] = field(default_factory=list)
    certifications: list[ProfileCertification] = field(default_factory=list)

    # Explicit entry creation.
    #
    # These exist so that adding a job, project, qualification or
    # credential is always a visible act by the caller.  The answer
    # layer must never create an entry on its own: a list that grew
    # invisibly during answer application would make "which job was
    # that?" depend on the order questions happened to arrive in, and
    # the candidate could not be shown a list they did not know they
    # had started building.

    def add_experience(self) -> ProfileExperience:
        """
        Append a blank experience and return it, so the caller can fill
        it in and then refer to that specific entry.
        """
        entry = ProfileExperience()
        self.experiences.append(entry)

        return entry

    def add_education(self) -> ProfileEducation:
        """
        Append a blank education entry and return it.
        """
        entry = ProfileEducation()
        self.education.append(entry)

        return entry

    def add_project(self) -> ProfileProject:
        """
        Append a blank project and return it.
        """
        entry = ProfileProject()
        self.projects.append(entry)

        return entry

    def add_certification(self) -> ProfileCertification:
        """
        Append a blank certification and return it.
        """
        entry = ProfileCertification()
        self.certifications.append(entry)

        return entry


# The four kinds of entry a repeatable section can be made of.
Entry = (
    ProfileExperience | ProfileEducation | ProfileProject | ProfileCertification
)

# The repeatable sections of a profile, and the entry type each holds.
#
# This lives here rather than in the flow or the answer layer because it
# describes the shape of the profile itself.  Two copies of this table
# would eventually disagree, and they would disagree silently - writing a
# fact into the wrong list is exactly the failure the builder exists to
# prevent.
REPEATABLE_SECTIONS: dict[str, type] = {
    "experiences": ProfileExperience,
    "education": ProfileEducation,
    "projects": ProfileProject,
    "certifications": ProfileCertification,
}

# The explicit creator for each repeatable section, named here only so
# an error message or a flow can point at the right call.
SECTION_ADDER_NAMES: dict[str, str] = {
    "experiences": "add_experience",
    "education": "add_education",
    "projects": "add_project",
    "certifications": "add_certification",
}
