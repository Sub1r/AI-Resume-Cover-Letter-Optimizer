"""
Tests for the builder's profile models.

These models are the source of truth for generated resume content, so
the properties that matter are: every field starts empty, supplied
values are retained exactly as given, and no two instances ever share a
mutable collection.
"""

from dataclasses import fields

import pytest

from ats import models as ats_models
from ats.builder.models import (
    CandidateProfile,
    ProfileCertification,
    ProfileContact,
    ProfileEducation,
    ProfileExperience,
    ProfileProject,
)


ITEM_MODELS = (
    ProfileContact,
    ProfileExperience,
    ProfileEducation,
    ProfileProject,
    ProfileCertification,
)


# ---------------------------------------------------------------------------
# Declared shape
# ---------------------------------------------------------------------------

def test_profile_contact_fields():
    assert [f.name for f in fields(ProfileContact)] == [
        "full_name",
        "email",
        "phone",
        "location",
        "linkedin",
        "website",
    ]


def test_profile_experience_fields():
    assert [f.name for f in fields(ProfileExperience)] == [
        "company",
        "role",
        "start_date",
        "end_date",
        "is_current",
        "location",
        "bullets",
        "technologies",
    ]


def test_profile_education_fields():
    assert [f.name for f in fields(ProfileEducation)] == [
        "institution",
        "degree",
        "field_of_study",
        "start_date",
        "end_date",
        "grade",
    ]


def test_profile_project_fields():
    assert [f.name for f in fields(ProfileProject)] == [
        "name",
        "description",
        "role",
        "start_date",
        "end_date",
        "technologies",
        "link",
        "bullets",
    ]


def test_profile_certification_fields():
    assert [f.name for f in fields(ProfileCertification)] == [
        "name",
        "issuer",
        "issued_date",
        "credential_id",
    ]


def test_candidate_profile_fields():
    assert [f.name for f in fields(CandidateProfile)] == [
        "contact",
        "target_role",
        "has_experience",
        "summary",
        "skills",
        "soft_skills",
        "experiences",
        "projects",
        "education",
        "certifications",
    ]


# ---------------------------------------------------------------------------
# Default empty state
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("model", ITEM_MODELS)
def test_item_model_defaults_are_empty(model):
    item = model()

    for field in fields(item):
        value = getattr(item, field.name)

        # Empty means the type's own empty value.  The one exception is
        # a tri-state bool, where None is the meaningful "not answered"
        # rather than a missing value.
        if field.name == "is_current":
            assert value is None, field.name
            continue

        assert value is not None, field.name

        if isinstance(value, (list, set, dict)):
            assert value == type(value)(), field.name
        elif isinstance(value, bool):
            assert value is False, field.name
        else:
            assert value == "", field.name


def test_candidate_profile_defaults_are_empty():
    profile = CandidateProfile()

    assert profile.contact == ProfileContact()
    assert profile.target_role == ""
    assert profile.summary == ""
    assert profile.skills == []
    assert profile.soft_skills == []
    assert profile.experiences == []
    assert profile.projects == []
    assert profile.education == []
    assert profile.certifications == []


def test_has_experience_defaults_to_none():
    """
    Tri-state on purpose.  A plain False would make "never asked" look
    exactly like "no experience", and completeness could never tell an
    unstarted interview from a finished one.
    """
    assert CandidateProfile().has_experience is None


@pytest.mark.parametrize("value", [True, False])
def test_has_experience_accepts_an_explicit_answer(value):
    assert CandidateProfile(has_experience=value).has_experience is value


def test_candidate_profile_contains_every_section():
    profile = CandidateProfile()

    for section in (
        "contact",
        "target_role",
        "has_experience",
        "summary",
        "skills",
        "soft_skills",
        "experiences",
        "projects",
        "education",
        "certifications",
    ):
        assert hasattr(profile, section)


def test_is_current_defaults_to_none():
    """
    Tri-state, for the same reason as has_experience.  A False default
    would record "never asked" as "explicitly left this job", which is a
    fact the candidate never gave.
    """
    assert ProfileExperience().is_current is None


@pytest.mark.parametrize("value", [True, False])
def test_is_current_retains_an_explicit_answer(value):
    experience = ProfileExperience(is_current=value)

    assert experience.is_current is value


def test_is_current_keeps_none_when_not_supplied():
    experience = ProfileExperience(company="Acme")

    assert experience.is_current is None


# ---------------------------------------------------------------------------
# default_factory independence
# ---------------------------------------------------------------------------

def test_candidate_profile_instances_do_not_share_collections():
    first = CandidateProfile()
    second = CandidateProfile()

    first.skills.append("python")
    first.soft_skills.append("Communication")
    first.experiences.append(ProfileExperience(company="Acme"))
    first.education.append(ProfileEducation(degree="BS"))
    first.projects.append(ProfileProject(name="app"))
    first.certifications.append(ProfileCertification(name="AWS"))

    assert second.skills == []
    assert second.soft_skills == []
    assert second.experiences == []
    assert second.education == []
    assert second.projects == []
    assert second.certifications == []


def test_collection_fields_are_lists_not_sets():
    """
    Ordering is a fact about what the candidate said.  A set would
    discard it, and the rendered resume would depend on hash ordering.
    """
    profile = CandidateProfile()
    experience = ProfileExperience()
    project = ProfileProject()

    assert isinstance(profile.skills, list)
    assert isinstance(profile.soft_skills, list)
    assert isinstance(experience.technologies, list)
    assert isinstance(project.technologies, list)


def test_candidate_profile_contacts_are_not_shared():
    first = CandidateProfile()
    second = CandidateProfile()

    first.contact.full_name = "Ada Lovelace"

    assert second.contact.full_name == ""


def test_experience_collections_are_not_shared():
    first = ProfileExperience()
    second = ProfileExperience()

    first.bullets.append("Shipped a service")
    first.technologies.append("Python")

    assert second.bullets == []
    assert second.technologies == []


def test_project_collections_are_not_shared():
    first = ProfileProject()
    second = ProfileProject()

    first.bullets.append("Built it")
    first.technologies.append("Docker")

    assert second.bullets == []
    assert second.technologies == []


# ---------------------------------------------------------------------------
# Supplied values are retained
# ---------------------------------------------------------------------------

def test_contact_retains_supplied_values():
    contact = ProfileContact(
        full_name="Ada Lovelace",
        email="ada@example.test",
        phone="+1-555-0100",
        location="Austin, TX",
        linkedin="linkedin.example/ada",
        website="ada.example",
    )

    assert contact.full_name == "Ada Lovelace"
    assert contact.email == "ada@example.test"
    assert contact.phone == "+1-555-0100"
    assert contact.location == "Austin, TX"
    assert contact.linkedin == "linkedin.example/ada"
    assert contact.website == "ada.example"


def test_experience_retains_supplied_values():
    experience = ProfileExperience(
        company="Acme",
        role="Backend Developer",
        start_date="summer 2023",
        end_date="present",
        is_current=True,
        location="Remote",
        bullets=["Cut API latency by 40%"],
        technologies=["Python", "FastAPI"],
    )

    assert experience.company == "Acme"
    assert experience.role == "Backend Developer"
    assert experience.is_current is True
    assert experience.bullets == ["Cut API latency by 40%"]
    assert experience.technologies == ["Python", "FastAPI"]


def test_education_retains_supplied_values():
    education = ProfileEducation(
        institution="State University",
        degree="BS",
        field_of_study="Computer Science",
        start_date="2019",
        end_date="2023",
        grade="3.8",
    )

    assert education.institution == "State University"
    assert education.degree == "BS"
    assert education.field_of_study == "Computer Science"
    assert education.grade == "3.8"


def test_project_retains_supplied_values():
    project = ProfileProject(
        name="Task Manager",
        description="A CRUD API",
        role="Solo developer",
        start_date="2024",
        end_date="2024",
        technologies=["Python"],
        link="github.example/ada/task-manager",
        bullets=["Built CRUD endpoints"],
    )

    assert project.name == "Task Manager"
    assert project.link == "github.example/ada/task-manager"
    assert project.bullets == ["Built CRUD endpoints"]


def test_certification_retains_supplied_values():
    certification = ProfileCertification(
        name="AWS Cloud Practitioner",
        issuer="Amazon",
        issued_date="March 2024",
        credential_id="ABC-123",
    )

    assert certification.name == "AWS Cloud Practitioner"
    assert certification.issuer == "Amazon"
    assert certification.issued_date == "March 2024"
    assert certification.credential_id == "ABC-123"


def test_candidate_profile_retains_a_fully_populated_profile():
    profile = CandidateProfile(
        contact=ProfileContact(full_name="Ada Lovelace"),
        target_role="Backend Developer",
        has_experience=True,
        summary="Backend developer.",
        skills=["Python"],
        soft_skills=["Communication"],
        experiences=[ProfileExperience(company="Acme")],
        projects=[ProfileProject(name="Task Manager")],
        education=[ProfileEducation(degree="BS")],
        certifications=[ProfileCertification(name="AWS")],
    )

    assert profile.contact.full_name == "Ada Lovelace"
    assert profile.target_role == "Backend Developer"
    assert profile.has_experience is True
    assert profile.summary == "Backend developer."
    assert profile.skills == ["Python"]
    assert profile.soft_skills == ["Communication"]
    assert len(profile.experiences) == 1
    assert len(profile.projects) == 1
    assert len(profile.education) == 1
    assert len(profile.certifications) == 1


# ---------------------------------------------------------------------------
# Dates stay strings
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("model", (
    ProfileExperience,
    ProfileEducation,
    ProfileProject,
    ProfileCertification,
))
def test_dates_are_stored_verbatim_as_strings(model):
    """A conversational answer is not a date; nothing here parses it."""
    date_fields = [
        f.name for f in fields(model) if f.name.endswith("_date")
    ]

    assert date_fields, f"{model.__name__} has no date field to check"

    for name in date_fields:
        value = "summer of last year"
        instance = model(**{name: value})

        assert getattr(instance, name) == value
        assert isinstance(getattr(instance, name), str)


def test_non_numeric_date_does_not_raise():
    experience = ProfileExperience(start_date="summer 2023", end_date="now")

    assert experience.start_date == "summer 2023"
    assert experience.end_date == "now"


# ---------------------------------------------------------------------------
# Separation from the ATS models
# ---------------------------------------------------------------------------

def test_builder_does_not_reuse_ats_models():
    """
    The two domains are deliberately distinct: ats.models is a read model
    of a document, the builder is a write model of a person.
    """
    builder_types = {
        ProfileContact,
        ProfileExperience,
        ProfileEducation,
        ProfileProject,
        ProfileCertification,
    }

    assert builder_types.isdisjoint({
        ats_models.Experience,
        ats_models.Education,
        ats_models.Project,
        ats_models.Certification,
    })


def test_ats_experience_cannot_hold_accomplishments():
    """
    Concrete reason the builder cannot reuse it: the ATS model has
    nowhere to put a bullet, which is the substance of a resume.
    """
    ats_field_names = {f.name for f in fields(ats_models.Experience)}

    assert "bullets" not in ats_field_names
    assert "technologies" not in ats_field_names


def test_ats_experience_years_still_requires_numeric_dates():
    """
    Sharing a date type with ats.experience would let a conversational
    answer crash the ATS engine, which calls int() on its date strings.
    """
    from ats.experience import calculate_experience_years

    result = calculate_experience_years(
        [ats_models.Experience(start_date="summer 2023", end_date="now")]
    )

    assert result == 0


def test_builder_experience_is_structurally_duck_type_compatible():
    """
    FINDING, recorded rather than prevented.

    ats.experience.calculate_experience_years reads .start_date and
    .end_date by duck typing, so a ProfileExperience can be passed to it
    by mistake and will not raise - it will quietly return a year count
    derived from conversational date strings, or 0 if they are not
    numeric.

    Nothing in Builder v1 does this. The test exists so the boundary is
    visible: if a later step tries to score a builder profile directly,
    this is the failure it will hit instead of a clear type error.
    """
    from ats.experience import calculate_experience_years

    numeric = calculate_experience_years(
        [ProfileExperience(start_date="2022", end_date="2025")]
    )
    non_numeric = calculate_experience_years(
        [ProfileExperience(start_date="summer 2023", end_date="now")]
    )

    assert numeric == 3
    assert non_numeric == 0


# ---------------------------------------------------------------------------
# Explicit entry creation
# ---------------------------------------------------------------------------

ADDERS = (
    ("add_experience", "experiences", ProfileExperience),
    ("add_education", "education", ProfileEducation),
    ("add_project", "projects", ProfileProject),
    ("add_certification", "certifications", ProfileCertification),
)


@pytest.mark.parametrize("method,attribute,model", ADDERS)
def test_adders_append_and_return_a_new_entry(method, attribute, model):
    profile = CandidateProfile()

    entry = getattr(profile, method)()

    assert isinstance(entry, model)
    assert getattr(profile, attribute) == [entry]


@pytest.mark.parametrize("method,attribute,model", ADDERS)
def test_adders_return_the_entry_that_was_appended(method, attribute, model):
    """
    Identity, not just equality: the caller has to be able to hand the
    exact object to apply_answer and have it land in the right place.
    """
    profile = CandidateProfile()

    entry = getattr(profile, method)()

    assert getattr(profile, attribute)[0] is entry


@pytest.mark.parametrize("method,attribute,model", ADDERS)
def test_adders_return_blank_entries(method, attribute, model):
    profile = CandidateProfile()

    entry = getattr(profile, method)()

    assert entry == model()


@pytest.mark.parametrize("method,attribute,model", ADDERS)
def test_adders_do_not_reuse_entries(method, attribute, model):
    profile = CandidateProfile()

    first = getattr(profile, method)()
    second = getattr(profile, method)()

    assert first is not second
    assert len(getattr(profile, attribute)) == 2


def test_adders_append_rather_than_replace():
    profile = CandidateProfile()

    profile.add_experience()
    profile.add_experience()
    profile.add_project()

    assert len(profile.experiences) == 2
    assert len(profile.projects) == 1
    assert len(profile.education) == 0
    assert len(profile.certifications) == 0


def test_adders_do_not_touch_other_sections():
    profile = CandidateProfile()

    profile.add_experience()

    assert profile.projects == []
    assert profile.education == []
    assert profile.certifications == []


def test_a_new_entry_does_not_share_collections_with_the_next():
    profile = CandidateProfile()

    first = profile.add_experience()
    second = profile.add_experience()

    first.technologies.append("Python")
    first.bullets.append("Shipped it")

    assert second.technologies == []
    assert second.bullets == []


def test_adding_does_not_mutate_an_existing_entry():
    profile = CandidateProfile()
    first = profile.add_experience()
    first.company = "Acme"

    profile.add_experience()

    assert first.company == "Acme"


# ---------------------------------------------------------------------------
# Model behaviour
# ---------------------------------------------------------------------------

def test_profiles_compare_by_value():
    assert CandidateProfile() == CandidateProfile()
    assert ProfileContact() == ProfileContact()


def test_profiles_are_not_frozen():
    """Builder models are still being filled in."""
    profile = CandidateProfile()

    profile.summary = "Updated later"

    assert profile.summary == "Updated later"
