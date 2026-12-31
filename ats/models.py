from __future__ import annotations

from dataclasses import dataclass, field

@dataclass
class SkillMatch:
    matched: set[str] = field(default_factory=set)
    missing: set[str] = field(default_factory=set)
    score: float = 0.0

@dataclass
class CategoryMatch:
    category: str
    matched: set[str] = field(default_factory=set)
    missing: set[str] = field(default_factory=set)
    score: float = 0.0

@dataclass
class ATSResult:
    ats_score: int = 0

    matched_skills: list[str] = field(default_factory=list)
    missing_skills: list[str] = field(default_factory=list)

    section_scores: dict[str, int] = field(default_factory=dict)

    category_matches: dict[str, CategoryMatch] = field(default_factory=dict)

    experience_years: int = 0
    required_experience_years: int = 0

    resume: Resume | None = None
    skill_match: SkillMatch | None = None
    soft_skill_match: SkillMatch | None = None
    formatting_metrics: FormattingMetrics | None = None

@dataclass
class JobDescription:
    required_skills: set[str] = field(default_factory=set)
    preferred_skills: set[str] = field(default_factory=set)

    required_skill_categories: dict[str, set[str]] = field(default_factory=dict)
    preferred_skill_categories: dict[str, set[str]] = field(default_factory=dict)

    responsibilities: set[str] = field(default_factory=set)
    required_education: set[str] = field(default_factory=set)

@dataclass
class Experience:
    company: str = ""
    role: str = ""
    start_date: str = ""
    end_date: str = ""
    start_month: int | None = None
    end_month: int | None = None

@dataclass
class Education:
    degree: str = ""
    institution: str = ""
    field: str = ""

@dataclass
class Certification:
    name: str = ""
    issuer: str = ""

@dataclass
class Project:
    name: str = ""
    description: str = ""
    technologies: set[str] = field(default_factory=set)

@dataclass
class Resume:
    skills: set[str] = field(default_factory=set)
    skill_categories: dict[str, set[str]] = field(default_factory=dict)
    sections: dict[str, str] = field(default_factory=dict)

    experiences: list[Experience] = field(default_factory=list)

    projects: list[Project] = field(default_factory=list)

    education: list[Education] = field(default_factory=list)

    certifications: list[Certification] = field(default_factory=list)

@dataclass
class FormattingMetrics:
    """
    Basic formatting metrics extracted from a resume.
    """

    has_contact_info: bool

    section_headers_found: int

    total_lines: int

    empty_lines: int
