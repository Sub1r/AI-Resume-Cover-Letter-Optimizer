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

# The fields an entry of a repeatable section must hold before that
# section counts as finished.
#
# One declaration, read from two places.  ``profile_missing_fields``
# reports these as the gaps in an entry, and ``flow`` reads the same
# table so the interview cannot decide an entry is finished on a
# different rule from the one the candidate is shown.  Two copies of
# this would drift, and the drift would be invisible: the flow would
# walk past a field the completeness check still reports missing.
#
# Deliberately narrower than the questions marked ``required`` in the
# question script.  A start date, a grade, a credential ID: a candidate
# may not have one, and insisting would strand them on a question they
# cannot answer.
#
# Certifications are here on name alone.  A candidate who typed the name
# of a credential has recorded the fact that matters; the issuer and ID
# are details they may not have to hand.
_REQUIRED_ENTRY_FIELDS: dict[str, tuple[str, ...]] = {
    "experiences": ("company", "role"),
    "education": ("institution", "degree"),
    "projects": ("name", "description"),
    "certifications": ("name",),
}


def _filled(value: object) -> bool:
    if isinstance(value, str):
        return value.strip() != _EMPTY
    if isinstance(value, (list, set, tuple, dict)):
        return len(value) > 0
    return bool(value)


def entry_missing_fields(section: str, entry: object) -> list[str]:
    """
    The required fields of *section* that *entry* does not hold a value
    for, in the order ``profile_missing_fields`` would report them.

    Per entry rather than per profile, because "started" is an entry's
    state: a section with no entries has nothing to report and nothing
    to finish.
    """
    return [
        name
        for name in _REQUIRED_ENTRY_FIELDS[section]
        if not _filled(getattr(entry, name))
    ]


def first_incomplete_entry(profile: CandidateProfile, section: str):
    """
    The first entry in *section* that is still missing something
    required, or None when the section holds no unfinished entry.

    This is the question ``flow`` asks when it is about to start another
    entry: an entry that still needs an answer has to be finished
    before a new one is worth creating.  Answered by reading the same
    table ``profile_missing_fields`` reports from, so the interview and
    the checklist cannot disagree about which entries are done.
    """
    for entry in getattr(profile, section):
        if entry_missing_fields(section, entry):
            return entry

    return None


def _entry_problems(profile: CandidateProfile, section: str) -> list[str]:
    """Every entry gap in *section*, as indexed field paths."""
    return [
        f"{section}[{index}].{name}"
        for index, entry in enumerate(getattr(profile, section))
        for name in entry_missing_fields(section, entry)
    ]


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

    return _entry_problems(profile, "experiences")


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

    # One call per section, in the order the interview asks them.  The
    # experience section is not here: it has already been reported above,
    # behind the gate, and the same table read the entries it checked.
    missing.extend(_entry_problems(profile, "education"))
    missing.extend(_entry_problems(profile, "projects"))
    missing.extend(_entry_problems(profile, "certifications"))

    return missing


def profile_is_complete(profile: CandidateProfile) -> bool:
    """
    Whether *profile* holds everything required to render a resume.

    Defined in terms of profile_missing_fields rather than separately, so
    the two can never disagree about what "complete" means.
    """
    return not profile_missing_fields(profile)
