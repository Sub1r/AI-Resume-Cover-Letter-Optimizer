"""Unit tests for pure builder draft serialization and restoration."""

import json

import pytest

from ats.builder import (
    BuilderSession,
    CandidateProfile,
    ProfileCertification,
    ProfileContact,
    ProfileEducation,
    ProfileExperience,
    ProfileProject,
    deserialize_session,
    serialize_session,
    start_session,
    update_completion,
)
from ats.builder.storage import SCHEMA_VERSION


def _rich_session(has_experience: bool | None = True, is_current: bool | None = True) -> BuilderSession:
    profile = CandidateProfile(
        contact=ProfileContact(
            full_name="Ada Lovelace",
            email="ada@example.test",
            phone="+1-555-0100",
            location="London, UK",
            linkedin="linkedin.com/in/ada",
            website="ada.dev",
        ),
        target_role="Backend Engineer",
        has_experience=has_experience,
        summary="Built analytical software.",
        skills=["Python", "FastAPI", "PostgreSQL"],
        soft_skills=["Mentoring", "Communication"],
        experiences=[
            ProfileExperience(
                company="Acme Corp",
                role="Lead Engineer",
                start_date="2022",
                end_date="" if is_current else "2024",
                is_current=is_current,
                location="Remote",
                bullets=["Cut latency by 40%", "Led platform migration"],
                technologies=["Python", "Docker"],
            ),
            ProfileExperience(
                company="Beta Ltd",
                role="Developer",
                start_date="2020",
                end_date="2022",
                is_current=False,
                location="Austin, TX",
                bullets=["Built internal tools"],
                technologies=["SQLite"],
            ),
        ],
        projects=[
            ProfileProject(
                name="Analytical Engine",
                description="Computation engine",
                role="Creator",
                start_date="2021",
                end_date="2022",
                technologies=["Python"],
                link="https://example.test/engine",
                bullets=["Published algorithm notes"],
            )
        ],
        education=[
            ProfileEducation(
                institution="University of London",
                degree="BSc",
                field_of_study="Mathematics",
                start_date="2016",
                end_date="2020",
                grade="First Class",
            )
        ],
        certifications=[
            ProfileCertification(
                name="AWS Cloud Practitioner",
                issuer="Amazon",
                issued_date="2023",
                credential_id="CERT-123",
            )
        ],
    )
    session = BuilderSession(
        profile=profile,
        transcript=[
            {"role": "user", "content": "Ada Lovelace"},
            {"role": "user", "content": "True"},
            {"role": "user", "content": ""},
        ],
        current_field_path="skills",
        asked={"contact.full_name", "contact.email", "has_experience"},
        complete=False,
        current_entry=profile.experiences[0],
    )
    update_completion(session)
    return session


@pytest.mark.parametrize("has_experience", [None, True, False])
@pytest.mark.parametrize("is_current", [None, True, False])
def test_round_trip_preserves_tristate_and_nested_entries(has_experience, is_current):
    original = _rich_session(has_experience=has_experience, is_current=is_current)

    raw = serialize_session(original)
    parsed_json = json.loads(raw)
    assert parsed_json["schema_version"] == SCHEMA_VERSION
    assert parsed_json["asked"] == sorted(original.asked)

    restored = deserialize_session(raw)

    assert restored.profile == original.profile
    assert restored.profile.has_experience is has_experience
    assert restored.profile.experiences[0].is_current is is_current
    assert restored.profile.experiences[1].is_current is False
    assert restored.transcript == original.transcript
    assert restored.asked == original.asked
    assert restored.current_field_path == original.current_field_path
    assert restored.current_entry is None

    expected = BuilderSession(
        profile=original.profile,
        transcript=list(original.transcript),
        asked=set(original.asked),
        current_field_path=original.current_field_path,
        complete=False,
    )
    update_completion(expected)
    assert restored.complete is expected.complete


def test_empty_session_round_trip():
    empty = start_session()
    restored = deserialize_session(serialize_session(empty))

    assert restored.profile == CandidateProfile()
    assert restored.transcript == []
    assert restored.asked == set()
    assert restored.current_field_path == ""
    assert restored.complete is False
    assert restored.current_entry is None


def test_deserialize_recomputes_completion_deterministically():
    session = _rich_session(has_experience=True, is_current=True)
    payload = json.loads(serialize_session(session))
    # Force stale/incomplete flag and wipe required email.
    payload["complete"] = True
    payload["profile"]["contact"]["email"] = ""

    restored = deserialize_session(json.dumps(payload))
    assert restored.complete is False


@pytest.mark.parametrize(
    "bad_input",
    [
        "{not valid json",
        "[]",
        "{}",
        json.dumps({"schema_version": 2, "profile": {}, "transcript": [], "asked": [], "current_field_path": "", "complete": False}),
        json.dumps({"schema_version": True, "profile": {}, "transcript": [], "asked": [], "current_field_path": "", "complete": False}),
        json.dumps({"schema_version": 1, "profile": "bad", "transcript": [], "asked": [], "current_field_path": "", "complete": False}),
        json.dumps({"schema_version": 1, "profile": {"has_experience": "yes"}, "transcript": [], "asked": [], "current_field_path": "", "complete": False}),
        json.dumps({"schema_version": 1, "profile": {"skills": [123]}, "transcript": [], "asked": [], "current_field_path": "", "complete": False}),
        json.dumps({"schema_version": 1, "profile": {"experiences": [{"is_current": "true"}]}, "transcript": [], "asked": [], "current_field_path": "", "complete": False}),
        json.dumps({"schema_version": 1, "profile": {}, "transcript": [{"role": "user"}], "asked": [], "current_field_path": "", "complete": False}),
        json.dumps({"schema_version": 1, "profile": {}, "transcript": [], "asked": "contact.email", "current_field_path": "", "complete": False}),
        json.dumps({"schema_version": 1, "profile": {}, "transcript": [], "asked": [], "current_field_path": 99, "complete": False}),
        json.dumps({"schema_version": 1, "profile": {}, "transcript": [], "asked": [], "current_field_path": "", "complete": "yes"}),
    ],
)
def test_deserialize_rejects_malformed_or_invalid_inputs(bad_input):
    with pytest.raises(ValueError):
        deserialize_session(bad_input)


def test_deserialize_rejects_non_string():
    with pytest.raises(ValueError):
        deserialize_session(None)  # type: ignore[arg-type]
