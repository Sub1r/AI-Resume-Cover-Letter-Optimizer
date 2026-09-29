"""Foundation for the AI Resume Builder.

The builder collects facts from a candidate through a conversational
interview and stores them in a :class:`CandidateProfile`, which becomes
the source of truth for anything generated later.  The LLM's role is
bounded to asking questions; it never owns a resume fact.

This sub-package is intentionally independent of the ATS engine: it
imports its own models and nothing from ``ats.models``.  Builder
profiles are the write model of a person; ``ats.models`` is the read
model of a document, and the two are kept apart deliberately.

Layers, in the order they are meant to be read:

  * ``models``      - the facts a candidate has stated
  * ``session``     - what has been asked, what has been said
  * ``questions``   - the ordered interview specification
  * ``completeness``- what is still required, judged deterministically
"""

from .completeness import profile_is_complete, profile_missing_fields
from .models import (
    CandidateProfile,
    ProfileCertification,
    ProfileContact,
    ProfileEducation,
    ProfileExperience,
    ProfileProject,
)
from .questions import (
    BUILDER_QUESTIONS,
    BuilderQuestion,
    question_for,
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
    "BUILDER_QUESTIONS",
    "BuilderQuestion",
    "BuilderSession",
    "CandidateProfile",
    "ProfileCertification",
    "ProfileContact",
    "ProfileEducation",
    "ProfileExperience",
    "ProfileProject",
    "mark_complete",
    "mark_question_asked",
    "profile_is_complete",
    "profile_missing_fields",
    "question_for",
    "record_user_answer",
    "set_current_field",
    "start_session",
]
