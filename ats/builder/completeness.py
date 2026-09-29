"""Deterministic completeness checking.

Two functions, and a narrow job each:

    profile_missing_fields(profile) -> list[str]
    profile_is_complete(profile) -> bool

Both are pure.  They read a profile, they return an answer, and the
profile they were handed is bit-for-bit unchanged afterwards - including
a partially filled one.  A completeness check that quietly tidied up the
thing it was checking would be impossible to test and impossible to
trust.

The governing rule is that this module is deliberately *lenient*.  Its
job is to stop a candidate rendering a resume that is missing something
they plainly meant to supply, not to judge the profile.  Anything
optional stays optional:

    phone, LinkedIn, website, location, grade, project link,
    certification issuer, credential ID, soft skills, and every
    experience date bar company and role

Over-validating here is the expensive kind of wrong.  A completeness
rule the candidate cannot see the reason for just reads as the tool not
believing them.

Ordering is fixed and positional, so the same profile always produces
the same list in the same order - which is what makes the result
displayable as a checklist and comparable across runs.
"""

from __future__ import annotations

from .models import CandidateProfile

# Reported in this order when absent.  Contact and intent first because
# without them there is nothing else worth asking about.
MISSING_FULL_NAME = "contact.full_name"
MISSING_EMAIL = "contact.email"
MISSING_TARGET_ROLE = "target_role"
MISSING_EXPERIENCE_ANSWER = "has_experience"
MISSING_EXPERIENCE_ENTRY = "experiences"
MISSING_SKILLS = "skills"

# A field counts as filled when it holds something other than
# whitespace.  "" and "   " are the same answer, and treating them
# differently would make the result depend on a keystroke.
_EMPTY = ""


def _filled(value: object) -> bool:
    if isinstance(value, str):
        return value.strip() != _EMPTY
    if isinstance(value, (list, set, tuple, dict)):
        return len(value) > 0
    return bool(value)


def _experience_problems(profile: CandidateProfile) -> list[str]:
    """
    What is wrong with the experience section.

    Three cases, in order:

      * nobody has said yet whether they have experience.  Until then
        there is no gap to report, because the answer might be "no".
      * they said no.  That is a complete answer, and contributes
        nothing.
      * they said yes.  Then the section must hold at least one entry
        that identifies a role, and each entry that exists must say
        which company and which role.

    company and role are the whole of "meaningful" here.  Dates are not
    required, because a candidate who cannot remember an end date still
    has a real job, and refusing to render it helps nobody.
    """
    if profile.has_experience is None:
        return [MISSING_EXPERIENCE_ANSWER]

    if not profile.has_experience:
        return []

    if not profile.experiences:
        return [MISSING_EXPERIENCE_ENTRY]

    missing: list[str] = []
    for index, experience in enumerate(profile.experiences):
        if not _filled(experience.company):
            missing.append(f"experiences[{index}].company")
        if not _filled(experience.role):
            missing.append(f"experiences[{index}].role")

    return missing


def profile_missing_fields(profile: CandidateProfile) -> list[str]:
    """
    Return the required information still missing from *profile*.

    Paths are dotted (``contact.email``) for a top-level field and
    indexed (``experiences[0].company``) for an entry in a repeatable
    section, so the result can be shown to a candidate as a checklist
    without a second formatting step.

    A section that is only partly started is reported against.  A
    candidate who typed an institution but not a degree is mid-entry,
    and the missing degree is the useful thing to tell them.
    """
    missing: list[str] = []

    if not _filled(profile.contact.full_name):
        missing.append(MISSING_FULL_NAME)

    if not _filled(profile.contact.email):
        missing.append(MISSING_EMAIL)

    if not _filled(profile.target_role):
        missing.append(MISSING_TARGET_ROLE)

    missing.extend(_experience_problems(profile))

    if not _filled(profile.skills):
        missing.append(MISSING_SKILLS)

    for index, entry in enumerate(profile.education):
        if not _filled(entry.institution):
            missing.append(f"education[{index}].institution")
        if not _filled(entry.degree):
            missing.append(f"education[{index}].degree")

    for index, entry in enumerate(profile.projects):
        if not _filled(entry.name):
            missing.append(f"projects[{index}].name")
        if not _filled(entry.description):
            missing.append(f"projects[{index}].description")

    # Certifications are checked on name only.  A candidate who typed
    # the name of a credential has recorded the fact that matters; the
    # issuer and ID are details they may not have to hand.
    for index, entry in enumerate(profile.certifications):
        if not _filled(entry.name):
            missing.append(f"certifications[{index}].name")

    return missing


def profile_is_complete(profile: CandidateProfile) -> bool:
    """
    Whether *profile* holds everything required to render a resume.

    Defined in terms of profile_missing_fields rather than separately, so
    the two can never disagree about what "complete" means.
    """
    return not profile_missing_fields(profile)
