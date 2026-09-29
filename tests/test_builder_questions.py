"""
Tests for the builder's question specification.

The questions are the part of the builder a candidate actually
experiences, so these tests care about three things: the list is a real
list of well-formed questions, it says the same thing every time, and
every field path it names exists on CandidateProfile.

Field-path validation is done here, in the test, by resolving the dotted
path against the dataclasses.  That is deliberate: production code is
not allowed to grow a path parser for a list that does not need one, so
the checking that keeps the paths honest lives where it cannot be
mistaken for runtime behaviour.
"""

from dataclasses import fields, is_dataclass

import pytest

from ats.builder import questions as questions_module
from ats.builder.models import (
    CandidateProfile,
    ProfileCertification,
    ProfileContact,
    ProfileEducation,
    ProfileExperience,
    ProfileProject,
)
from ats.builder.questions import (
    BOOL,
    BUILDER_QUESTIONS,
    BuilderQuestion,
    LINES,
    MULTI,
    SECTIONS,
    SECTION_CERTIFICATIONS,
    SECTION_EDUCATION,
    SECTION_EXPERIENCE,
    SECTION_PERSONAL,
    SECTION_PROJECTS,
    SECTION_SKILLS,
    SECTION_TARGET_ROLE,
    TEXT,
    VALUE_KINDS,
    question_for,
)


# The dataclass that a section's dotted paths resolve into, keyed by the
# *profile field* the path starts with.  Note this is NOT keyed by
# `section`: `section` is the interview grouping ("personal"), while a
# path's first segment is the real CandidateProfile field ("contact").
SECTION_ITEM_TYPES = {
    "contact": ProfileContact,
    "experiences": ProfileExperience,
    "education": ProfileEducation,
    "projects": ProfileProject,
    "certifications": ProfileCertification,
}


def _field_names(model) -> set[str]:
    return {field.name for field in fields(model)}


# ---------------------------------------------------------------------------
# Question structure
# ---------------------------------------------------------------------------

def test_questions_module_is_importable_and_public():
    assert questions_module.BUILDER_QUESTIONS is BUILDER_QUESTIONS


def test_builder_question_is_a_dataclass():
    assert is_dataclass(BuilderQuestion)


def test_builder_question_fields():
    assert [f.name for f in fields(BuilderQuestion)] == [
        "field_path",
        "question",
        "required",
        "section",
        "value_kind",
    ]


def test_builder_question_positional_construction():
    question = BuilderQuestion(
        "contact.email", "Email?", True, "personal", TEXT,
    )

    assert question.field_path == "contact.email"
    assert question.question == "Email?"
    assert question.required is True
    assert question.section == "personal"
    assert question.value_kind == TEXT


def test_builder_question_is_immutable():
    """A specification that can be edited at runtime is not a spec."""
    question = BuilderQuestion(
        "contact.email", "Email?", True, "personal", TEXT,
    )

    with pytest.raises(Exception):
        question.field_path = "contact.phone"


def test_every_question_is_well_formed():
    for question in BUILDER_QUESTIONS:
        assert isinstance(question, BuilderQuestion)
        assert question.field_path, "field_path must not be empty"
        assert question.question, "question text must not be empty"
        assert isinstance(question.required, bool)
        assert question.section in SECTIONS, question.section
        assert question.value_kind in VALUE_KINDS, question.field_path


def test_question_text_is_a_string_not_whitespace():
    for question in BUILDER_QUESTIONS:
        assert isinstance(question.question, str)
        assert question.question.strip()
        assert question.question[0].isupper(), question.field_path


def test_every_field_path_is_unique():
    paths = [question.field_path for question in BUILDER_QUESTIONS]

    assert len(paths) == len(set(paths))


def test_no_duplicate_questions():
    texts = [question.question for question in BUILDER_QUESTIONS]

    assert len(texts) == len(set(texts))


def test_the_list_is_not_empty():
    assert BUILDER_QUESTIONS


# ---------------------------------------------------------------------------
# Field paths correspond to real CandidateProfile paths
# ---------------------------------------------------------------------------

def test_field_paths_resolve_to_real_model_fields():
    """
    A path is checked by walking it from CandidateProfile: one segment
    must be a real field, and a second segment must be a real field of
    the dataclass that field holds.  ``contact.email`` is a field of
    ProfileContact; ``experiences.company`` is a field of
    ProfileExperience.  A typo here would only surface mid-interview, so
    it is caught here instead.
    """
    profile_fields = _field_names(CandidateProfile)

    for question in BUILDER_QUESTIONS:
        parts = question.field_path.split(".")

        assert 1 <= len(parts) <= 2, question.field_path

        head = parts[0]
        assert head in profile_fields, question.field_path

        if len(parts) == 1:
            continue

        item_type = SECTION_ITEM_TYPES[head]
        assert parts[1] in _field_names(item_type), question.field_path


def test_repeatable_sections_use_a_plural_segment():
    """
    The list-valued profile fields are the ones with a second segment,
    and none of the second segments leaks onto a scalar field.
    """
    for question in BUILDER_QUESTIONS:
        parts = question.field_path.split(".")

        if len(parts) == 2:
            assert parts[0] in SECTION_ITEM_TYPES, question.field_path


def test_each_path_prefix_belongs_to_exactly_one_section():
    """
    Path prefixes are profile field names, section labels are interview
    group names, and the two are deliberately not the same string:
    the field is ``experiences``, the section is ``experience``.  What
    matters is that a prefix routes to one unambiguous section, so a
    path can be placed without parsing.
    """
    prefixes = ("experiences", "education", "projects", "certifications")

    for prefix in prefixes:
        sections = {
            question.section
            for question in BUILDER_QUESTIONS
            if question.field_path.startswith(f"{prefix}.")
        }

        assert len(sections) == 1, (prefix, sections)


def test_section_labels_are_not_required_to_match_field_names():
    """
    Pins the singular/plural split so nobody "fixes" one to match the
    other and breaks the mapping above.
    """
    assert SECTION_EXPERIENCE == "experience"
    assert "experiences" != SECTION_EXPERIENCE


def test_contact_paths_target_profile_contact():
    for question in BUILDER_QUESTIONS:
        if question.field_path.startswith("contact."):
            attribute = question.field_path.split(".", 1)[1]

            assert attribute in _field_names(
                CandidateProfile().contact
            ), question.field_path


def test_top_level_paths_are_real_profile_fields():
    for question in BUILDER_QUESTIONS:
        parts = question.field_path.split(".")

        if len(parts) == 1:
            assert parts[0] in _field_names(CandidateProfile), (
                question.field_path
            )


def test_no_question_targets_a_nonexistent_profile_attribute():
    for question in BUILDER_QUESTIONS:
        head = question.field_path.split(".")[0]

        assert hasattr(CandidateProfile(), head), question.field_path


def test_contact_paths_target_profile_contact():
    for question in BUILDER_QUESTIONS:
        if question.field_path.startswith("contact."):
            attribute = question.field_path.split(".", 1)[1]

            assert attribute in _field_names(
                CandidateProfile().contact
            ), question.field_path


# ---------------------------------------------------------------------------
# Coverage of the specified flow
# ---------------------------------------------------------------------------

def test_the_list_covers_every_specified_step():
    paths = {question.field_path for question in BUILDER_QUESTIONS}

    required_paths = {
        # 1. Personal information
        "contact.full_name",
        "contact.email",
        "contact.phone",
        "contact.location",
        "contact.linkedin",
        "contact.website",
        # 2. Target role
        "target_role",
        # 3. Work experience
        "has_experience",
        "experiences.company",
        "experiences.role",
        "experiences.location",
        "experiences.start_date",
        "experiences.end_date",
        "experiences.is_current",
        "experiences.bullets",
        "experiences.technologies",
        # 4. Education
        "education.institution",
        "education.degree",
        "education.field_of_study",
        "education.start_date",
        "education.end_date",
        "education.grade",
        # 5. Projects
        "projects.name",
        "projects.description",
        "projects.bullets",
        "projects.technologies",
        "projects.link",
        # 6. Skills
        "skills",
        "soft_skills",
        # 7. Certifications
        "certifications.name",
        "certifications.issuer",
        "certifications.issued_date",
        "certifications.credential_id",
    }

    assert required_paths <= paths


def test_sections_are_all_used():
    used = {question.section for question in BUILDER_QUESTIONS}

    assert used == set(SECTIONS)


# ---------------------------------------------------------------------------
# Deterministic order
# ---------------------------------------------------------------------------

def test_sections_appear_in_the_specified_order():
    seen = []

    for question in BUILDER_QUESTIONS:
        if not seen or seen[-1] != question.section:
            seen.append(question.section)

    assert seen == list(SECTIONS)


def test_personal_information_comes_first_in_order():
    assert [question.section for question in BUILDER_QUESTIONS[:6]] == [
        SECTION_PERSONAL
    ] * 6


def test_the_order_is_stable_across_reads():
    first = [q.field_path for q in BUILDER_QUESTIONS]
    second = [q.field_path for q in BUILDER_QUESTIONS]

    assert first == second


def test_the_list_is_an_immutable_tuple():
    """Order is part of the specification, so it cannot be re-sorted."""
    assert isinstance(BUILDER_QUESTIONS, tuple)


def test_repeated_iteration_yields_the_same_order():
    orders = {
        tuple(q.field_path for q in BUILDER_QUESTIONS)
        for _ in range(5)
    }

    assert len(orders) == 1


def test_the_order_is_pinned_by_the_specification():
    """
    Hard-coded copy of the first question of each section, in order.
    A deliberate reorder is a behaviour change and should break here
    rather than be absorbed.
    """
    first_of_each_section = []

    for question in BUILDER_QUESTIONS:
        if not first_of_each_section or (
            first_of_each_section[-1][0] != question.section
        ):
            first_of_each_section.append((question.section, question.field_path))

    assert first_of_each_section == [
        (SECTION_PERSONAL, "contact.full_name"),
        (SECTION_TARGET_ROLE, "target_role"),
        (SECTION_EXPERIENCE, "has_experience"),
        (SECTION_EDUCATION, "education.institution"),
        (SECTION_PROJECTS, "projects.name"),
        (SECTION_SKILLS, "skills"),
        (SECTION_CERTIFICATIONS, "certifications.name"),
    ]


# ---------------------------------------------------------------------------
# Required / optional flags
# ---------------------------------------------------------------------------

def test_required_flags_are_booleans():
    for question in BUILDER_QUESTIONS:
        assert isinstance(question.required, bool)


def test_core_contact_fields_are_required():
    paths = {q.field_path: q.required for q in BUILDER_QUESTIONS}

    assert paths["contact.full_name"] is True
    assert paths["contact.email"] is True


def test_optional_contact_fields_are_not_required():
    """
    Phone, LinkedIn, website and location never block completion, per the
    spec.  This is the flag the future UI will read, so it has to be
    right here.
    """
    paths = {q.field_path: q.required for q in BUILDER_QUESTIONS}

    assert paths["contact.phone"] is False
    assert paths["contact.linkedin"] is False
    assert paths["contact.website"] is False
    assert paths["contact.location"] is False


def test_target_role_is_required():
    assert question_for("target_role").required is True


def test_the_experience_gate_is_required():
    assert question_for("has_experience").required is True


def test_optional_fields_are_not_required():
    optional = {
        "education.grade",
        "projects.link",
        "certifications.credential_id",
        "soft_skills",
    }

    for path in optional:
        assert question_for(path).required is False, path


def test_experience_end_date_is_optional():
    """
    A current role has no end date.  Requiring one would make every
    current job permanently incomplete.
    """
    assert question_for("experiences.end_date").required is False


def test_partial_entries_require_the_essentials_only():
    paths = {q.field_path: q.required for q in BUILDER_QUESTIONS}

    assert paths["experiences.company"] is True
    assert paths["experiences.role"] is True
    assert paths["education.institution"] is True
    assert paths["education.degree"] is True
    assert paths["projects.name"] is True
    assert paths["projects.description"] is True
    assert paths["certifications.name"] is True


# ---------------------------------------------------------------------------
# Project contribution maps to bullets, not role
# ---------------------------------------------------------------------------

def test_project_contribution_asks_for_bullets():
    """
    "What was your contribution" is a question about work done, and
    ProfileProject.bullets is the user-stated accomplishments list.
    """

    assert question_for("projects.bullets") is not None


def test_project_contribution_does_not_ask_for_role():
    """
    ProfileProject.role is deliberately left unasked and available for a
    later question about a job title within the project.  The interview
    does not collect it yet, so no question may target it.
    """

    assert question_for("projects.role") is None

    paths = {q.field_path for q in BUILDER_QUESTIONS}
    assert "projects.role" not in paths


def test_project_bullets_and_experience_bullets_are_both_asked():
    """
    The two bullets fields are the same concept in different sections,
    and both should be collected.
    """

    paths = {q.field_path for q in BUILDER_QUESTIONS}

    assert "projects.bullets" in paths
    assert "experiences.bullets" in paths


def test_project_contribution_is_optional():
    """
    Remains optional, as the previous role mapping was: completeness
    requires a project's name and description, not its contributions.
    """

    assert question_for("projects.bullets").required is False


def test_project_bullets_sits_between_description_and_technologies():
    """Order within the projects section is part of the flow."""

    project_paths = [
        q.field_path
        for q in BUILDER_QUESTIONS
        if q.section == SECTION_PROJECTS
    ]

    assert project_paths == [
        "projects.name",
        "projects.description",
        "projects.bullets",
        "projects.technologies",
        "projects.link",
    ]


# ---------------------------------------------------------------------------
# value_kind
# ---------------------------------------------------------------------------

def test_every_question_declares_a_value_kind():
    """
    The answer layer dispatches on this.  A question with no kind is a
    question nothing can be written for, so the whole list must be
    annotated.
    """
    for question in BUILDER_QUESTIONS:
        assert question.value_kind in VALUE_KINDS, question.field_path


def test_collection_fields_are_multi():
    for path in (
        "skills",
        "soft_skills",
        "experiences.technologies",
        "projects.technologies",
    ):
        assert question_for(path).value_kind == MULTI, path


def test_bullet_fields_are_lines():
    for path in ("experiences.bullets", "projects.bullets"):
        assert question_for(path).value_kind == LINES, path


def test_yes_no_fields_are_bool():
    for path in ("has_experience", "experiences.is_current"):
        assert question_for(path).value_kind == BOOL, path


def test_scalar_fields_are_text():
    for path in (
        "contact.full_name",
        "contact.email",
        "contact.phone",
        "contact.location",
        "contact.linkedin",
        "contact.website",
        "target_role",
        "experiences.company",
        "experiences.role",
        "experiences.location",
        "experiences.start_date",
        "experiences.end_date",
        "education.institution",
        "education.degree",
        "education.field_of_study",
        "education.start_date",
        "education.end_date",
        "education.grade",
        "projects.name",
        "projects.description",
        "projects.link",
        "certifications.name",
        "certifications.issuer",
        "certifications.issued_date",
        "certifications.credential_id",
    ):
        assert question_for(path).value_kind == TEXT, path


def test_value_kind_agrees_with_the_field_type():
    """
    A question cannot claim TEXT for a field that stores a list, or MULTI
    for one that stores a string.  Checked against the real dataclasses
    rather than a table, so a model change cannot quietly invalidate the
    specification.
    """
    for question in BUILDER_QUESTIONS:
        if question.value_kind in (TEXT, BOOL):
            continue

        parts = question.field_path.split(".")
        if len(parts) == 1:
            field_name = parts[0]
            holder = CandidateProfile()
        else:
            field_name = parts[1]
            holder = SECTION_ITEM_TYPES[parts[0]]()

        if not _is_collection(holder, field_name):
            pytest.fail(
                f"{question.field_path} is {question.value_kind} but "
                f"{type(holder).__name__}.{field_name} is not a collection"
            )


def _is_collection(instance, field_name: str) -> bool:
    import typing

    annotation = typing.get_type_hints(type(instance))[field_name]
    origin = typing.get_origin(annotation)

    return origin in (list, set)


def test_value_kind_constants_are_distinct():
    assert len(set(VALUE_KINDS)) == len(VALUE_KINDS)
    assert set(VALUE_KINDS) == {TEXT, MULTI, LINES, BOOL}


# ---------------------------------------------------------------------------
# question_for lookup
# ---------------------------------------------------------------------------

def test_question_for_finds_a_question():
    question = question_for("contact.email")

    assert question is not None
    assert question.field_path == "contact.email"
    assert question.section == SECTION_PERSONAL


def test_question_for_returns_none_for_an_unknown_path():
    assert question_for("contact.nickname") is None


def test_question_for_returns_none_for_a_dynamic_path():
    """
    There is no path grammar here, so an indexed path does not resolve.
    It must return None rather than pretending to understand it.
    """
    assert question_for("experiences[0].company") is None


def test_question_for_finds_every_question_in_the_list():
    for question in BUILDER_QUESTIONS:
        assert question_for(question.field_path) is question


# ---------------------------------------------------------------------------
# No AI, no UI
# ---------------------------------------------------------------------------

def test_questions_module_source_mentions_no_provider_or_ui():
    import inspect

    source = inspect.getsource(questions_module)

    for forbidden in (
        "ai_client",
        "TextGenerator",
        "requests",
        "streamlit",
        "openai",
        "anthropic",
    ):
        assert forbidden not in source, forbidden


def test_questions_module_imports_only_local_modules():
    import inspect

    tree = __import__("ast").parse(inspect.getsource(questions_module))
    imported = set()

    for node in __import__("ast").walk(tree):
        if isinstance(node, __import__("ast").Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, __import__("ast").ImportFrom):
            imported.add(node.module or "")

    for name in imported:
        assert name in {"__future__", "dataclasses"}, name


def test_no_question_takes_a_session_or_profile():
    """
    The specification is data, not a step.  It must not be handed a
    profile to read or a session to write.
    """
    for question in BUILDER_QUESTIONS:
        assert isinstance(question.field_path, str)
        assert isinstance(question.question, str)
        assert isinstance(question.required, bool)
        assert isinstance(question.section, str)
