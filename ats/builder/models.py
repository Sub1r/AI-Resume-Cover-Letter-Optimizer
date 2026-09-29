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

    # True when the candidate said they still hold the role.  Kept
    # alongside end_date because "I still work there" is what a person
    # says, and rendering it truthfully requires knowing it separately
    # from the absence of an end date.
    is_current: bool = False

    location: str = ""
    bullets: list[str] = field(default_factory=list)
    technologies: set[str] = field(default_factory=set)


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
    technologies: set[str] = field(default_factory=set)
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
    skills: set[str] = field(default_factory=set)
    soft_skills: set[str] = field(default_factory=set)
    experiences: list[ProfileExperience] = field(default_factory=list)
    projects: list[ProfileProject] = field(default_factory=list)
    education: list[ProfileEducation] = field(default_factory=list)
    certifications: list[ProfileCertification] = field(default_factory=list)
