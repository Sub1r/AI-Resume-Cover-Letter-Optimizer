"""Strongly typed inputs accepted by the recommendation generator."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RecommendationFinding:
    """Base type for normalized recommendation findings."""


@dataclass(frozen=True, slots=True)
class SkillFinding(RecommendationFinding):
    """A skill identified by ATS analysis as missing or insufficiently evidenced."""

    skill: str


@dataclass(frozen=True, slots=True)
class ExperienceGapFinding(RecommendationFinding):
    """An ATS finding that relevant experience coverage is incomplete."""

    candidate_years: int
    required_years: int


@dataclass(frozen=True, slots=True)
class MissingEducationFinding(RecommendationFinding):
    """An ATS finding that an education requirement is not represented."""


@dataclass(frozen=True, slots=True)
class MissingCertificationFinding(RecommendationFinding):
    """An ATS finding that a certification requirement is not represented."""


@dataclass(frozen=True, slots=True)
class FormattingFinding(RecommendationFinding):
    """An ATS finding that resume formatting may impair parsing."""

    issue_type: str


@dataclass(frozen=True, slots=True)
class SoftSkillFinding(RecommendationFinding):
    """An ATS finding that a soft skill needs factual evidence."""

    missing_skills: tuple[str, ...]
