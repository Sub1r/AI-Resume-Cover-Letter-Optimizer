"""Foundation for the AI Resume Builder.

The builder collects facts from a candidate through a conversational
interview and stores them in a :class:`CandidateProfile`, which becomes
the source of truth for anything generated later.  The LLM's role is
bounded to asking questions; it never owns a resume fact.

This sub-package is intentionally independent of the ATS engine: it
imports its own models and nothing from ``ats.models``.  Builder
profiles are the write model of a person; ``ats.models`` is the read
model of a document, and the two are kept apart deliberately.
"""

from .models import (
    CandidateProfile,
    ProfileCertification,
    ProfileContact,
    ProfileEducation,
    ProfileExperience,
    ProfileProject,
)
from .session import (
    BuilderSession,
    mark_complete,
    mark_question_asked,
    record_user_answer,
    set_current_field,
    start_session,
)

__all__ = [
    "BuilderSession",
    "CandidateProfile",
    "ProfileCertification",
    "ProfileContact",
    "ProfileEducation",
    "ProfileExperience",
    "ProfileProject",
    "mark_complete",
    "mark_question_asked",
    "record_user_answer",
    "set_current_field",
    "start_session",
]
