"""Pure JSON serialization for saving and restoring builder drafts.

No Streamlit, no AI, and no ``ats.models`` imports: only stdlib ``json``
and ``dataclasses`` plus the builder's own write-model classes.
"""

from __future__ import annotations

from dataclasses import asdict
import json

from .flow import update_completion
from .models import (
    CandidateProfile,
    ProfileCertification,
    ProfileContact,
    ProfileEducation,
    ProfileExperience,
    ProfileProject,
)
from .session import BuilderSession


SCHEMA_VERSION = 1

_REQUIRED_TOP_LEVEL_KEYS = frozenset({
    "schema_version",
    "profile",
    "transcript",
    "asked",
    "current_field_path",
    "complete",
})


def _require_dict(value: object, name: str) -> dict:
    if not isinstance(value, dict):
        raise ValueError(f"Expected '{name}' to be a JSON object.")
    return value


def _require_str(value: object, name: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"Expected '{name}' to be a string.")
    return value


def _require_bool(value: object, name: str) -> bool:
    if not isinstance(value, bool):
        raise ValueError(f"Expected '{name}' to be a boolean.")
    return value


def _require_opt_bool(value: object, name: str) -> bool | None:
    if value is not None and not isinstance(value, bool):
        raise ValueError(f"Expected '{name}' to be a boolean or null.")
    return value


def _require_str_list(value: object, name: str) -> list[str]:
    if not isinstance(value, list) or not all(
        isinstance(item, str) for item in value
    ):
        raise ValueError(f"Expected '{name}' to be a list of strings.")
    return list(value)


def _deserialize_contact(raw: object) -> ProfileContact:
    data = _require_dict(raw, "profile.contact")
    return ProfileContact(
        full_name=_require_str(data.get("full_name", ""), "contact.full_name"),
        email=_require_str(data.get("email", ""), "contact.email"),
        phone=_require_str(data.get("phone", ""), "contact.phone"),
        location=_require_str(data.get("location", ""), "contact.location"),
        linkedin=_require_str(data.get("linkedin", ""), "contact.linkedin"),
        website=_require_str(data.get("website", ""), "contact.website"),
    )


def _deserialize_experiences(raw: object) -> list[ProfileExperience]:
    if not isinstance(raw, list):
        raise ValueError("Expected 'profile.experiences' to be a list.")

    entries: list[ProfileExperience] = []
    for idx, item in enumerate(raw):
        data = _require_dict(item, f"profile.experiences[{idx}]")
        entries.append(
            ProfileExperience(
                company=_require_str(
                    data.get("company", ""), f"experiences[{idx}].company"
                ),
                role=_require_str(
                    data.get("role", ""), f"experiences[{idx}].role"
                ),
                start_date=_require_str(
                    data.get("start_date", ""),
                    f"experiences[{idx}].start_date",
                ),
                end_date=_require_str(
                    data.get("end_date", ""), f"experiences[{idx}].end_date"
                ),
                is_current=_require_opt_bool(
                    data.get("is_current"), f"experiences[{idx}].is_current"
                ),
                location=_require_str(
                    data.get("location", ""), f"experiences[{idx}].location"
                ),
                bullets=_require_str_list(
                    data.get("bullets", []), f"experiences[{idx}].bullets"
                ),
                technologies=_require_str_list(
                    data.get("technologies", []),
                    f"experiences[{idx}].technologies",
                ),
            )
        )
    return entries


def _deserialize_education(raw: object) -> list[ProfileEducation]:
    if not isinstance(raw, list):
        raise ValueError("Expected 'profile.education' to be a list.")

    entries: list[ProfileEducation] = []
    for idx, item in enumerate(raw):
        data = _require_dict(item, f"profile.education[{idx}]")
        entries.append(
            ProfileEducation(
                institution=_require_str(
                    data.get("institution", ""),
                    f"education[{idx}].institution",
                ),
                degree=_require_str(
                    data.get("degree", ""), f"education[{idx}].degree"
                ),
                field_of_study=_require_str(
                    data.get("field_of_study", ""),
                    f"education[{idx}].field_of_study",
                ),
                start_date=_require_str(
                    data.get("start_date", ""),
                    f"education[{idx}].start_date",
                ),
                end_date=_require_str(
                    data.get("end_date", ""), f"education[{idx}].end_date"
                ),
                grade=_require_str(
                    data.get("grade", ""), f"education[{idx}].grade"
                ),
            )
        )
    return entries


def _deserialize_projects(raw: object) -> list[ProfileProject]:
    if not isinstance(raw, list):
        raise ValueError("Expected 'profile.projects' to be a list.")

    entries: list[ProfileProject] = []
    for idx, item in enumerate(raw):
        data = _require_dict(item, f"profile.projects[{idx}]")
        entries.append(
            ProfileProject(
                name=_require_str(
                    data.get("name", ""), f"projects[{idx}].name"
                ),
                description=_require_str(
                    data.get("description", ""),
                    f"projects[{idx}].description",
                ),
                role=_require_str(
                    data.get("role", ""), f"projects[{idx}].role"
                ),
                start_date=_require_str(
                    data.get("start_date", ""),
                    f"projects[{idx}].start_date",
                ),
                end_date=_require_str(
                    data.get("end_date", ""), f"projects[{idx}].end_date"
                ),
                technologies=_require_str_list(
                    data.get("technologies", []),
                    f"projects[{idx}].technologies",
                ),
                link=_require_str(
                    data.get("link", ""), f"projects[{idx}].link"
                ),
                bullets=_require_str_list(
                    data.get("bullets", []), f"projects[{idx}].bullets"
                ),
            )
        )
    return entries


def _deserialize_certifications(raw: object) -> list[ProfileCertification]:
    if not isinstance(raw, list):
        raise ValueError("Expected 'profile.certifications' to be a list.")

    entries: list[ProfileCertification] = []
    for idx, item in enumerate(raw):
        data = _require_dict(item, f"profile.certifications[{idx}]")
        entries.append(
            ProfileCertification(
                name=_require_str(
                    data.get("name", ""), f"certifications[{idx}].name"
                ),
                issuer=_require_str(
                    data.get("issuer", ""), f"certifications[{idx}].issuer"
                ),
                issued_date=_require_str(
                    data.get("issued_date", ""),
                    f"certifications[{idx}].issued_date",
                ),
                credential_id=_require_str(
                    data.get("credential_id", ""),
                    f"certifications[{idx}].credential_id",
                ),
            )
        )
    return entries


def _deserialize_transcript(raw: object) -> list[dict[str, str]]:
    if not isinstance(raw, list):
        raise ValueError("Expected 'transcript' to be a list.")

    turns: list[dict[str, str]] = []
    for idx, item in enumerate(raw):
        data = _require_dict(item, f"transcript[{idx}]")
        if "role" not in data or "content" not in data:
            raise ValueError(
                f"Expected 'transcript[{idx}]' to contain 'role' and 'content'."
            )
        turns.append({
            "role": _require_str(data["role"], f"transcript[{idx}].role"),
            "content": _require_str(
                data["content"], f"transcript[{idx}].content"
            ),
        })
    return turns


def serialize_session(session: BuilderSession) -> str:
    """
    Serialize a :class:`BuilderSession` to pretty-printed UTF-8 JSON.
    """
    payload = {
        "schema_version": SCHEMA_VERSION,
        "profile": asdict(session.profile),
        "transcript": [
            {"role": turn["role"], "content": turn["content"]}
            for turn in session.transcript
        ],
        "asked": sorted(session.asked),
        "current_field_path": session.current_field_path,
        "complete": bool(session.complete),
    }
    return json.dumps(payload, indent=2, ensure_ascii=False)


def deserialize_session(raw_json: str) -> BuilderSession:
    """
    Strictly validate and reconstruct a :class:`BuilderSession` from JSON.

    Sets ``current_entry=None`` and recomputes completion deterministically
    via :func:`update_completion`.
    """
    if not isinstance(raw_json, str):
        raise ValueError("Draft JSON must be a string.")

    try:
        data = json.loads(raw_json)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Malformed draft JSON: {exc.msg}") from exc

    root = _require_dict(data, "draft")

    missing = sorted(_REQUIRED_TOP_LEVEL_KEYS - set(root))
    if missing:
        raise ValueError(
            f"Draft JSON is missing required field(s): {', '.join(missing)}."
        )

    version = root["schema_version"]
    if isinstance(version, bool) or version != SCHEMA_VERSION:
        raise ValueError(
            f"Unsupported draft schema_version: {version!r} "
            f"(expected {SCHEMA_VERSION})."
        )

    profile_data = _require_dict(root["profile"], "profile")
    profile = CandidateProfile(
        contact=_deserialize_contact(profile_data.get("contact", {})),
        target_role=_require_str(
            profile_data.get("target_role", ""), "profile.target_role"
        ),
        has_experience=_require_opt_bool(
            profile_data.get("has_experience"), "profile.has_experience"
        ),
        summary=_require_str(
            profile_data.get("summary", ""), "profile.summary"
        ),
        skills=_require_str_list(
            profile_data.get("skills", []), "profile.skills"
        ),
        soft_skills=_require_str_list(
            profile_data.get("soft_skills", []), "profile.soft_skills"
        ),
        experiences=_deserialize_experiences(
            profile_data.get("experiences", [])
        ),
        projects=_deserialize_projects(profile_data.get("projects", [])),
        education=_deserialize_education(profile_data.get("education", [])),
        certifications=_deserialize_certifications(
            profile_data.get("certifications", [])
        ),
    )

    transcript = _deserialize_transcript(root["transcript"])
    asked = set(_require_str_list(root["asked"], "asked"))
    current_field_path = _require_str(
        root["current_field_path"], "current_field_path"
    )
    complete = _require_bool(root["complete"], "complete")

    session = BuilderSession(
        profile=profile,
        transcript=transcript,
        asked=asked,
        current_field_path=current_field_path,
        complete=complete,
        current_entry=None,
    )
    update_completion(session)
    return session
