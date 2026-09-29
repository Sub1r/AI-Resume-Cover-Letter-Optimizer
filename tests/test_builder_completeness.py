"""
Tests for deterministic completeness checking.

The property that matters most here is not any individual rule - it is
that the answer is a pure function of the profile.  Same profile, same
answer, in the same order, every time, with nothing written back.  A
completeness check that mutated the thing it inspected would make a
rendered resume depend on whether someone looked at it first.
"""

import copy

import pytest

from ats.builder.completeness import (
    MISSING_EMAIL,
    MISSING_EXPERIENCE_ANSWER,
    MISSING_EXPERIENCE_ENTRY,
    MISSING_FULL_NAME,
    MISSING_SKILLS,
    MISSING_TARGET_ROLE,
    profile_is_complete,
    profile_missing_fields,
)
from ats.builder.models import (
    CandidateProfile,
    ProfileCertification,
    ProfileContact,
    ProfileEducation,
    ProfileExperience,
    ProfileProject,
)


def minimal_complete_profile() -> CandidateProfile:
    """The least that should pass, and nothing more."""
    return CandidateProfile(
        contact=ProfileContact(
            full_name="Ada Lovelace",
            email="ada@example.test",
        ),
        target_role="Backend Developer",
        has_experience=False,
        skills={"Python"},
    )


# ---------------------------------------------------------------------------
# Empty profile
# ---------------------------------------------------------------------------

def test_empty_profile_reports_every_required_field():
    missing = profile_missing_fields(CandidateProfile())

    assert missing == [
        MISSING_FULL_NAME,
        MISSING_EMAIL,
        MISSING_TARGET_ROLE,
        MISSING_EXPERIENCE_ANSWER,
        MISSING_SKILLS,
    ]


def test_empty_profile_is_not_complete():
    assert profile_is_complete(CandidateProfile()) is False


def test_required_fields_are_named_in_a_readable_order():
    """
    Contact and intent first: without them there is nothing worth asking
    about.  The order is part of the contract, since the result is
    displayable as a checklist.
    """
    missing = profile_missing_fields(CandidateProfile())

    assert missing.index(MISSING_FULL_NAME) < missing.index(MISSING_EMAIL)
    assert missing.index(MISSING_EMAIL) < missing.index(MISSING_TARGET_ROLE)
    assert missing.index(MISSING_TARGET_ROLE) < missing.index(
        MISSING_EXPERIENCE_ANSWER
    )


# ---------------------------------------------------------------------------
# Complete minimal profile
# ---------------------------------------------------------------------------

def test_complete_minimal_profile_passes():
    profile = minimal_complete_profile()

    assert profile_missing_fields(profile) == []
    assert profile_is_complete(profile) is True


def test_explicitly_no_experience_counts_as_complete():
    """
    "I have no work experience" is an answer, not a gap.  Refusing to
    complete a profile because a section is empty is the classic way a
    completeness check becomes a tax on the candidate.
    """
    profile = minimal_complete_profile()
    profile.has_experience = False

    assert profile_is_complete(profile) is True


def test_experience_raises_no_error_when_the_list_is_empty():
    profile = minimal_complete_profile()
    profile.has_experience = False
    profile.experiences = []

    assert profile_is_complete(profile) is True


def test_adding_optional_detail_keeps_a_profile_complete():
    """
    Optional contact detail plus fully named entries in every optional
    section.  A profile with more in it must never be *less* complete.
    """
    profile = minimal_complete_profile()
    profile.contact.phone = "+1-555-0100"
    profile.contact.location = "Austin, TX"
    profile.contact.linkedin = "linkedin.example/ada"
    profile.contact.website = "ada.example"
    profile.education = [
        ProfileEducation(institution="SU", degree="BS", grade="4.0"),
    ]
    profile.projects = [
        ProfileProject(
            name="App",
            description="Does things",
            link="github.example/ada",
        ),
    ]
    profile.certifications = [
        ProfileCertification(name="AWS", credential_id="ABC-123"),
    ]
    profile.soft_skills = {"Communication"}

    assert profile_is_complete(profile) is True


@pytest.mark.parametrize("attribute", ["grade", "field_of_study"])
def test_leaving_education_optional_fields_blank_passes(attribute):
    assert getattr(ProfileEducation(), attribute) == ""

    profile = minimal_complete_profile()
    profile.education = [ProfileEducation(institution="SU", degree="BS")]

    assert profile_is_complete(profile) is True


@pytest.mark.parametrize("attribute", ["link", "role", "technologies"])
def test_leaving_project_optional_fields_blank_passes(attribute):
    assert getattr(ProfileProject(), attribute) in ("", set())

    profile = minimal_complete_profile()
    profile.projects = [ProfileProject(name="App", description="Does things")]

    assert profile_is_complete(profile) is True


@pytest.mark.parametrize("attribute", ["credential_id", "issuer", "issued_date"])
def test_leaving_certification_optional_fields_blank_passes(attribute):
    assert getattr(ProfileCertification(), attribute) == ""

    profile = minimal_complete_profile()
    profile.certifications = [ProfileCertification(name="AWS")]

    assert profile_is_complete(profile) is True


def test_an_entry_with_only_optional_fields_is_still_incomplete():
    """
    The boundary.  Optional fields never block a profile that is
    otherwise complete, but they do not stand in for the required ones
    of an entry that has been started.
    """
    profile = minimal_complete_profile()
    profile.education = [ProfileEducation(grade="4.0", field_of_study="CS")]
    profile.projects = [ProfileProject(link="github.example/ada")]

    assert profile_missing_fields(profile) == [
        "education[0].institution",
        "education[0].degree",
        "projects[0].name",
        "projects[0].description",
    ]


# ---------------------------------------------------------------------------
# Optional contact fields never block completion
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("attribute", [
    "phone",
    "location",
    "linkedin",
    "website",
])
def test_optional_contact_fields_do_not_block_completion(attribute):
    profile = minimal_complete_profile()

    assert getattr(profile.contact, attribute) == ""
    assert profile_is_complete(profile) is True


def test_an_email_alone_is_not_enough_for_contact():
    """
    The counterpart: the two contact fields that are required are still
    required.
    """
    profile = minimal_complete_profile()
    profile.contact.full_name = ""

    assert MISSING_FULL_NAME in profile_missing_fields(profile)

    profile.contact.full_name = "Ada Lovelace"
    profile.contact.email = ""

    assert MISSING_EMAIL in profile_missing_fields(profile)


@pytest.mark.parametrize("attribute,value", [
    ("grade", ""),
    ("credential_id", ""),
    ("link", ""),
])
def test_optional_detail_never_blocks_completion(attribute, value):
    """Explicitly named in the spec as things that must not be required."""
    owners = {
        "grade": ProfileEducation,
        "credential_id": ProfileCertification,
        "link": ProfileProject,
    }

    assert getattr(owners[attribute](), attribute) == value


# ---------------------------------------------------------------------------
# Experience requirement
# ---------------------------------------------------------------------------

def test_unanswered_experience_is_missing():
    profile = minimal_complete_profile()
    profile.has_experience = None

    assert profile_missing_fields(profile) == [MISSING_EXPERIENCE_ANSWER]


def test_yes_without_an_entry_is_missing():
    profile = minimal_complete_profile()
    profile.has_experience = True

    assert profile_missing_fields(profile) == [MISSING_EXPERIENCE_ENTRY]


def test_yes_with_an_entry_passes():
    profile = minimal_complete_profile()
    profile.has_experience = True
    profile.experiences = [ProfileExperience(company="Acme", role="Developer")]

    assert profile_is_complete(profile) is True


def test_an_entry_missing_company_is_reported_with_its_index():
    profile = minimal_complete_profile()
    profile.has_experience = True
    profile.experiences = [ProfileExperience(role="Developer")]

    assert profile_missing_fields(profile) == ["experiences[0].company"]


def test_an_entry_missing_role_is_reported_with_its_index():
    profile = minimal_complete_profile()
    profile.has_experience = True
    profile.experiences = [ProfileExperience(company="Acme")]

    assert profile_missing_fields(profile) == ["experiences[0].role"]


def test_an_empty_entry_is_reported_in_full():
    profile = minimal_complete_profile()
    profile.has_experience = True
    profile.experiences = [ProfileExperience()]

    assert profile_missing_fields(profile) == [
        "experiences[0].company",
        "experiences[0].role",
    ]


def test_multiple_entries_are_reported_by_position():
    profile = minimal_complete_profile()
    profile.has_experience = True
    profile.experiences = [
        ProfileExperience(company="Acme", role="Developer"),
        ProfileExperience(role="Analyst"),
        ProfileExperience(),
    ]

    assert profile_missing_fields(profile) == [
        "experiences[1].company",
        "experiences[2].company",
        "experiences[2].role",
    ]


def test_experience_dates_are_not_required():
    """
    Over-validating is the expensive kind of wrong.  A candidate who
    cannot recall an end date still has a real job, and refusing to
    render it helps nobody.
    """
    profile = minimal_complete_profile()
    profile.has_experience = True
    profile.experiences = [
        ProfileExperience(company="Acme", role="Developer"),
    ]

    assert profile_is_complete(profile) is True


def test_a_current_role_needs_no_end_date():
    profile = minimal_complete_profile()
    profile.has_experience = True
    profile.experiences = [
        ProfileExperience(
            company="Acme",
            role="Developer",
            is_current=True,
        ),
    ]

    assert profile_is_complete(profile) is True


def test_experience_entries_are_ignored_when_they_said_no():
    """
    Slightly odd, but deliberate: an explicit "no" is a complete answer,
    and leftover entries are not the checker's business to argue with.
    """
    profile = minimal_complete_profile()
    profile.has_experience = False
    profile.experiences = [ProfileExperience()]

    assert profile_is_complete(profile) is True


# ---------------------------------------------------------------------------
# Partial education and project entries
# ---------------------------------------------------------------------------

def test_education_without_an_institution_is_detected():
    profile = minimal_complete_profile()
    profile.education = [ProfileEducation(degree="BS")]

    assert profile_missing_fields(profile) == ["education[0].institution"]


def test_education_without_a_degree_is_detected():
    profile = minimal_complete_profile()
    profile.education = [ProfileEducation(institution="SU")]

    assert profile_missing_fields(profile) == ["education[0].degree"]


def test_an_empty_education_entry_is_detected():
    profile = minimal_complete_profile()
    profile.education = [ProfileEducation()]

    assert profile_missing_fields(profile) == [
        "education[0].institution",
        "education[0].degree",
    ]


def test_a_fully_named_education_entry_passes():
    profile = minimal_complete_profile()
    profile.education = [ProfileEducation(institution="SU", degree="BS")]

    assert profile_is_complete(profile) is True


def test_no_education_at_all_is_fine():
    """Not everyone has a degree, and none is not a defect."""
    assert minimal_complete_profile().education == []
    assert profile_is_complete(minimal_complete_profile()) is True


def test_project_without_a_name_is_detected():
    profile = minimal_complete_profile()
    profile.projects = [ProfileProject(description="Does things")]

    assert profile_missing_fields(profile) == ["projects[0].name"]


def test_project_without_a_description_is_detected():
    profile = minimal_complete_profile()
    profile.projects = [ProfileProject(name="App")]

    assert profile_missing_fields(profile) == ["projects[0].description"]


def test_an_empty_project_entry_is_detected():
    profile = minimal_complete_profile()
    profile.projects = [ProfileProject()]

    assert profile_missing_fields(profile) == [
        "projects[0].name",
        "projects[0].description",
    ]


def test_a_named_and_described_project_passes():
    profile = minimal_complete_profile()
    profile.projects = [ProfileProject(name="App", description="Does things")]

    assert profile_is_complete(profile) is True


def test_partial_entries_in_several_sections_are_all_reported():
    profile = minimal_complete_profile()
    profile.education = [ProfileEducation(degree="BS")]
    profile.projects = [ProfileProject(name="App")]

    assert profile_missing_fields(profile) == [
        "education[0].institution",
        "projects[0].description",
    ]


def test_whitespace_is_not_a_value():
    """
    "" and "   " are the same non-answer.  Treating them differently
    would make the result depend on a keystroke.
    """
    profile = minimal_complete_profile()
    profile.contact.full_name = "   "

    assert MISSING_FULL_NAME in profile_missing_fields(profile)

    profile.education = [ProfileEducation(institution="  ", degree="BS")]
    assert "education[0].institution" in profile_missing_fields(profile)


# ---------------------------------------------------------------------------
# Skills
# ---------------------------------------------------------------------------

def test_missing_skills_is_reported():
    profile = minimal_complete_profile()
    profile.skills = set()

    assert profile_missing_fields(profile) == [MISSING_SKILLS]


def test_soft_skills_alone_do_not_satisfy_skills():
    profile = minimal_complete_profile()
    profile.skills = set()
    profile.soft_skills = {"Communication"}

    assert profile_missing_fields(profile) == [MISSING_SKILLS]


def test_soft_skills_are_never_required():
    profile = minimal_complete_profile()
    profile.soft_skills = set()

    assert profile_is_complete(profile) is True


# ---------------------------------------------------------------------------
# Certifications
# ---------------------------------------------------------------------------

def test_a_named_certification_passes():
    profile = minimal_complete_profile()
    profile.certifications = [ProfileCertification(name="AWS Cloud")]

    assert profile_is_complete(profile) is True


def test_an_unnamed_certification_is_detected():
    profile = minimal_complete_profile()
    profile.certifications = [ProfileCertification(issuer="Amazon")]

    assert profile_missing_fields(profile) == ["certifications[0].name"]


# ---------------------------------------------------------------------------
# Determinism and purity
# ---------------------------------------------------------------------------

def test_repeated_calls_return_equal_results():
    profile = minimal_complete_profile()
    profile.education = [ProfileEducation(degree="BS")]

    results = [profile_missing_fields(profile) for _ in range(10)]

    assert all(result == results[0] for result in results)


def test_repeated_calls_return_the_same_order():
    profile = CandidateProfile()
    profile.education = [ProfileEducation(degree="BS")]
    profile.projects = [ProfileProject(name="App")]

    first = profile_missing_fields(profile)
    second = profile_missing_fields(profile)

    assert first == second


def test_a_second_profile_with_the_same_content_agrees():
    first = minimal_complete_profile()
    second = copy.deepcopy(first)

    assert profile_missing_fields(first) == profile_missing_fields(second)


def test_equivalent_profiles_reach_the_same_verdict():
    first = minimal_complete_profile()
    second = minimal_complete_profile()

    assert profile_is_complete(first) == profile_is_complete(second) is True


def test_the_empty_profile_always_reports_the_same_thing():
    results = {tuple(profile_missing_fields(CandidateProfile()))
               for _ in range(10)}

    assert len(results) == 1


def test_profile_is_complete_agrees_with_missing_fields():
    profile = minimal_complete_profile()
    profile.projects = [ProfileProject(name="App")]

    assert profile_is_complete(profile) is (
        not profile_missing_fields(profile)
    )


def test_checking_does_not_mutate_the_profile():
    profile = minimal_complete_profile()
    profile.has_experience = True
    profile.experiences = [ProfileExperience(company="Acme")]
    profile.education = [ProfileEducation(degree="BS")]
    profile.projects = [ProfileProject(name="App")]

    before = copy.deepcopy(profile)

    profile_missing_fields(profile)
    profile_is_complete(profile)

    assert profile == before


def test_checking_an_empty_profile_does_not_mutate_it():
    profile = CandidateProfile()
    before = copy.deepcopy(profile)

    profile_missing_fields(profile)
    profile_is_complete(profile)

    assert profile == before


def test_checking_does_not_mutate_even_when_incomplete():
    profile = CandidateProfile()
    profile.education = [ProfileEducation()]
    profile.projects = [ProfileProject(name="App")]

    before = copy.deepcopy(profile)

    missing = profile_missing_fields(profile)

    assert missing  # it really was incomplete
    assert profile == before


def test_checking_twice_does_not_accumulate_changes():
    profile = CandidateProfile()
    profile.experiences = [ProfileExperience()]

    first = profile_missing_fields(profile)
    second = profile_missing_fields(profile)

    assert first == second
    assert len(profile.experiences) == 1


def test_missing_fields_is_a_new_list_each_call():
    profile = CandidateProfile()

    first = profile_missing_fields(profile)
    first.append("tampered")

    assert "tampered" not in profile_missing_fields(profile)


# ---------------------------------------------------------------------------
# No AI, no UI, no mutation
# ---------------------------------------------------------------------------

def test_completeness_module_source_mentions_no_provider_or_ui():
    import inspect

    from ats.builder import completeness

    source = inspect.getsource(completeness)

    for forbidden in (
        "ai_client",
        "TextGenerator",
        "requests",
        "streamlit",
        "openai",
        "anthropic",
    ):
        assert forbidden not in source, forbidden


def test_completeness_module_imports_nothing_external():
    import ast
    import inspect

    from ats.builder import completeness

    tree = ast.parse(inspect.getsource(completeness))
    imported = set()

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            # Relative import: level > 0, so module is "models".
            imported.add("." * node.level + (node.module or ""))

    assert imported == {"__future__", ".models"}


def test_completeness_only_reads_the_profile():
    """
    The checker's contract in one test: it accepts a profile and answers
    about it, and takes no session, prompt, or provider.
    """
    import inspect

    for function in (profile_missing_fields, profile_is_complete):
        parameters = list(inspect.signature(function).parameters)

        assert parameters == ["profile"]
