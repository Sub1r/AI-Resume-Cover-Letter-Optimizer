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
  * ``answers``     - a raw answer written to the field it belongs to
  * ``flow``        - which question comes next, and the one turn
  * ``interviewer`` - conversational wording for the flow's question
  * ``render``      - a CandidateProfile laid out as a document

``answers`` is the only module that writes to a profile.  The session
helpers stay pure bookkeeping, and the profile is not a place the model
gets to edit.  ``flow`` is the orchestration layer: it is the only place
the modules above are called together.  ``interviewer`` is the only
module that talks to a model, and it can only return wording.  ``render``
is pure: profile in, document out.
"""

from .answers import apply_answer
from .completeness import profile_is_complete, profile_missing_fields
from .flow import (
    NextQuestion,
    begin_entry,
    next_question,
    submit_answer,
    update_completion,
)
from .interviewer import (
    MAX_QUESTION_CHARS,
    MAX_QUESTION_LINES,
    InterviewResult,
    Interviewer,
)
from .render import (
    ResumeEntry,
    ResumeSection,
    render_resume_html,
    render_resume_pdf,
    render_resume_sections,
    render_resume_text,
)
from .models import (
    REPEATABLE_SECTIONS,
    SECTION_ADDER_NAMES,
    CandidateProfile,
    ProfileCertification,
    ProfileContact,
    ProfileEducation,
    ProfileExperience,
    ProfileProject,
)
from .questions import (
    BOOL,
    BUILDER_QUESTIONS,
    LINES,
    MULTI,
    TEXT,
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
from .storage import (
    deserialize_session,
    serialize_session,
)

__all__ = [
    "BOOL",
    "BUILDER_QUESTIONS",
    "BuilderQuestion",
    "BuilderSession",
    "CandidateProfile",
    "InterviewResult",
    "Interviewer",
    "LINES",
    "MAX_QUESTION_CHARS",
    "MAX_QUESTION_LINES",
    "MULTI",
    "NextQuestion",
    "ProfileCertification",
    "ProfileContact",
    "ProfileEducation",
    "ProfileExperience",
    "ProfileProject",
    "REPEATABLE_SECTIONS",
    "ResumeEntry",
    "ResumeSection",
    "SECTION_ADDER_NAMES",
    "TEXT",
    "apply_answer",
    "begin_entry",
    "mark_complete",
    "mark_question_asked",
    "next_question",
    "profile_is_complete",
    "profile_missing_fields",
    "question_for",
    "record_user_answer",
    "render_resume_html",
    "render_resume_pdf",
    "render_resume_sections",
    "render_resume_text",
    "deserialize_session",
    "serialize_session",
    "set_current_field",
    "start_session",
    "submit_answer",
    "update_completion",
]
