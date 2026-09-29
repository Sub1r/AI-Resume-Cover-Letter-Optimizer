"""
Deterministic validation of AI-generated analysis output.

VERSION 1 is DETECTION-ONLY.  It reports what looks unsupported; it
never rewrites, deletes, redacts, or replaces AI text.

The validator is pure: no I/O, no network, no model calls, no Streamlit.
It only compares AI prose against evidence the deterministic ATS engine
already produced.

Known vocabulary comes from SKILL_TO_CATEGORY, which the codebase
describes as a temporary, incomplete mapping.  Only high-confidence
experiential claims about technologies inside that vocabulary are
reported, so recall is deliberately limited.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from ats.models import ATSResult
from ats.normalization import normalize_text
from ats.parser_constants import RESUME_SECTION_HEADERS
from ats.parser_helpers import detect_section_header
from ats.skill_categorizer import SKILL_TO_CATEGORY


# ---------------------------------------------------------------------------
# Findings
# ---------------------------------------------------------------------------

REASON_SCORE_MISMATCH = "ats_score_mismatch"
REASON_SCORE_CONTRIBUTION = "speculative_score_contribution"
REASON_UNVERIFIED_TECHNOLOGY = "unverified_technology"
REASON_UNVERIFIED_METRIC = "unverified_metric"
REASON_INTERVIEW_PRESUPPOSITION = "unsupported_interview_presupposition"


SECTION_ATS_SCORE = "ATS Score Explanation"
SECTION_STRONG_MATCHES = "Strong Matches"
SECTION_MISSING_SKILLS = "Missing Skills or Keywords"
SECTION_IMPROVEMENT_SUGGESTIONS = "Resume Improvement Suggestions"
SECTION_COVER_LETTER = "Tailored Cover Letter"
SECTION_INTERVIEW_QUESTIONS = "Interview Preparation Questions"


# Sections whose text describes gaps or conditional guidance.  Claims there
# are about things the candidate does *not* yet have, so an "unverified
# technology" reading is almost always wrong.
_GAP_OR_GUIDANCE_SECTIONS = frozenset({
    SECTION_MISSING_SKILLS,
    SECTION_IMPROVEMENT_SUGGESTIONS,
})

@dataclass(frozen=True)
class ValidationFinding:
    section: str
    reason: str
    evidence: str


@dataclass(frozen=True)
class ValidationResult:
    findings: tuple[ValidationFinding, ...] = ()

    @property
    def is_valid(self) -> bool:
        return not self.findings


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

_LIST_MARKER = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+")
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")
_EVIDENCE_MAX = 200


def _sentences(text: str) -> list[str]:
    """
    Split section text into sentence-like units for rule matching.

    List markers ("1.", "-", "•") are stripped first so ordinary
    numbering never reaches the numeric rules.
    """
    units: list[str] = []

    for raw_line in text.splitlines():
        line = _LIST_MARKER.sub("", raw_line).strip()

        if not line:
            continue

        for part in _SENTENCE_SPLIT.split(line):
            part = part.strip()

            if part:
                units.append(part)

    return units


def _evidence(sentence: str) -> str:
    if len(sentence) <= _EVIDENCE_MAX:
        return sentence

    return sentence[:_EVIDENCE_MAX].rstrip() + "…"


def _lower(text: str) -> str:
    """
    Case-folded view used only where the ATS normalizer discards the
    character a rule needs.

    normalize_text() removes "%" (it is outside the permitted separator
    set), so metric extraction has to run against case-folded original
    text.  This is deliberately not a second normalizer: no synonym,
    separator, or unicode handling is duplicated here.
    """
    return text.lower()


def _token_pattern(term: str) -> str:
    """
    Build a whitespace-tolerant regex for a multi-word or slashed term.
    """
    parts = [re.escape(part) for part in term.split()]

    return r"[\s/.+#-]*".join(parts)


def _experiential_resume_text(resume_text: str) -> str:
    """
    Return the resume text that can establish *experiential* evidence.

    The certifications block is deliberately excluded.  A certification
    is a narrow credential, not proof of hands-on use: "AWS Cloud
    Practitioner" must not make "deployed applications to AWS" look
    supported.  The skills block is retained, since a skill listed by
    the candidate is itself a claim of proficiency.
    """
    lines: list[str] = []
    current_section: str | None = None

    for raw_line in resume_text.splitlines():
        line = raw_line.strip()

        if not line:
            continue

        header = detect_section_header(line, RESUME_SECTION_HEADERS)

        if header:
            current_section = header
            continue

        if current_section == "certifications":
            continue

        lines.append(line)

    return " ".join(lines)


# ---------------------------------------------------------------------------
# Rule 1 / 2 - ATS score integrity and contribution speculation
# ---------------------------------------------------------------------------

_SCORE_OUT_OF_100 = re.compile(r"\b(\d{1,3})\s*/\s*100\b")

# A number preceded by "by" is a delta ("increases the score by 4 points"),
# not an assertion of the score itself, so it must not be harvested here.
_SCORE_CONTEXT = re.compile(
    r"\b(?:ats\s+score|match\s+score|score|scored)\b[^.]{0,40}?"
    r"(?<!by )\b(\d{1,3})\b"
)

_CONTRIBUTION_PATTERNS = (
    r"\beach\s+(?:matched\s+)?keyword\b[^.]{0,40}?\b(?:adds?|contributes?)\b",
    r"\b(?:missing|absent|absent\s+from)\s+(?:the\s+)?(?:resume\s+)?keywords?\b"
    r"[^.]{0,40}?\bsubtracts?\b",
    r"\b(?:adds?|contributes?|subtracts?|deducts?)\s+\d+\s*points?\b",
    r"\b\d+\s*points?\s+(?:to|from)\s+(?:the\s+)?(?:ats\s+|match\s+)?score\b",
    r"\bscore\b[^.]{0,40}?\b(?:increases?|reduces?|decreases?|adds?|subtracts?)\b"
    r"[^.]{0,40}?\bby\s+\d+",
    r"\b(?:increases?|reduces?|decreases?|adds?|subtracts?)\b[^.]{0,30}?"
    r"\b(?:ats\s+|match\s+)?score\b[^.]{0,30}?\bby\s+\d+",
    r"\bweights?\b[^.]{0,40}?\bscore\b",
    r"\bper\s+(?:keyword|skill|word)\b",

    # Qualitative claims that a skill/keyword moved the score, with no
    # point arithmetic.  Observed in real Groq output: "The absence of
    # these exact keywords reduces the overall match percentage, pulling
    # the score down from a possible perfect 100."
    #
    # These patterns are deliberately score-specific.  A generic
    # "absence/missing + reduces/lowers" rule was tried and removed: it
    # also matched ordinary consequence claims such as "The absence of
    # Docker reduces your competitiveness", which is not an ATS-score
    # claim and does not belong under this reason.
    r"\b(?:reduces?|reducing|lowers?|lowering|decreases?|decreasing)\b"
    r"[^.]{0,30}?\b(?:match|ats|overall)\b[^.]{0,20}?"
    r"\b(?:percentage|percent|score)\b",
    r"\b(?:pulls?|pulling|pushes?|pushing)\s+the\s+score\s+(?:down|up)\b",
)

# A number qualified as hypothetical is not an asserted score.
# Observed: "pulling the score down from a possible perfect 100".
_SCORE_HYPOTHETICAL = re.compile(
    r"\b(?:possible|possibility|perfect|perfection|maximum|max|ideal|best"
    r"|potential|full|top|ceiling|flawless|up\s+to)\s*$"
)

_SCORE_QUALIFIER_WINDOW = 32


def _precedes_with_hypothetical(text: str, start: int) -> bool:
    """
    Return True when the text just before ``start`` qualifies the number
    as hypothetical ("a possible perfect 100"), rather than asserting it.
    """
    window = text[max(0, start - _SCORE_QUALIFIER_WINDOW):start]

    return bool(_SCORE_HYPOTHETICAL.search(window))


def _score_numbers(sentence: str) -> set[int]:
    numbers = {
        int(match.group(1))
        for match in _SCORE_OUT_OF_100.finditer(sentence)
        if not _precedes_with_hypothetical(sentence, match.start(1))
    }
    numbers.update(
        int(match.group(1))
        for match in _SCORE_CONTEXT.finditer(sentence)
        if not _precedes_with_hypothetical(sentence, match.start(1))
    )

    return numbers


def _is_score_sentence(sentence: str) -> bool:
    return bool(_score_numbers(sentence))


# ---------------------------------------------------------------------------
# Rule 3 - invented technology in an experiential claim
# ---------------------------------------------------------------------------

_EXPERIENTIAL_CLAIM_PATTERNS = (
    r"experience\s+with",
    r"used",
    r"worked\s+with",
    r"built",
    r"implemented",
    r"developed",
    r"deployed",
    r"configured",
)

_CLAIM_GAP = r"[^.]{0,60}?"


# ---------------------------------------------------------------------------
# Rule 4 - unsupported metric / achievement claims
# ---------------------------------------------------------------------------

# No trailing \b after the percent sign: "%" is a non-word character, so a
# following space or period would never satisfy a word boundary and every
# percentage would be missed.
_PERCENTAGE_METRIC = re.compile(r"\b(\d{1,3}(?:\.\d+)?)\s*(?:%|percent)")

_MULTIPLIER_METRIC = re.compile(
    r"\b(\d+(?:\.\d+)?)\s*x\s+(?:faster|speedup|faster\s+than|improvement)\b"
)

_DURATION_METRIC = re.compile(
    r"\b(one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|\d{1,2})"
    r"\s+(?:weeks?|months?|days?|hours?)\s+"
    r"(?:ahead\s+of|earlier\s+than|less\s+than|sooner\s+than|before|faster\s+than)"
)

_OUTCOME_NOUNS = (
    "improvement",
    "improve",
    "improving",
    "faster",
    "reduction",
    "reduce",
    "reduced",
    "reducing",
    "decrease",
    "decreased",
    "decreasing",
    "increase",
    "increased",
    "increasing",
    "saved",
    "saving",
    "savings",
    "boost",
    "accuracy",
    "coverage",
    "conversion",
    "uptime",
    "quicker",
    "productivity",
    "performance",
    "revenue",
    "efficiency",
    "throughput",
)


# ---------------------------------------------------------------------------
# Rule 5 - interview question presupposition
# ---------------------------------------------------------------------------

_PRESUPPOSITION_PATTERNS = (
    r"\byour\s+experience\s+with\b",
    r"\byou\s+mentioned\s+(?:using|building|working|deploying)\b",
    r"\bdescribe\s+the\s+[^.]{0,60}?\byou\s+built\b",
    r"\bhow\s+did\s+you\s+implement\b",
    r"\bwhat\s+approach\s+did\s+you\s+use\s+with\b",
)


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def validate_ai_sections(
    sections: dict[str, str],
    ats_result: ATSResult,
    resume_text: str,
) -> ValidationResult:
    """
    Inspect parsed AI sections for high-confidence factual risk.

    Detection only: the input ``sections`` mapping is never modified and
    no AI text is altered.  ``resume_text`` is the candidate's own raw
    resume, used as the evidence baseline.
    """
    supported_technologies = _supported_technologies(resume_text)
    supported_metrics = _supported_metrics(resume_text)

    findings: list[ValidationFinding] = []

    for section, content in sections.items():
        if not isinstance(content, str) or not content.strip():
            continue

        for sentence in _sentences(content):
            normalized = normalize_text(sentence)

            findings.extend(
                _check_score_integrity(
                    section, sentence, normalized, ats_result
                )
            )
            findings.extend(
                _check_score_contribution(section, sentence, normalized)
            )

            if (
                section not in _GAP_OR_GUIDANCE_SECTIONS
                and section != SECTION_INTERVIEW_QUESTIONS
            ):
                # Interview questions are exempt from the experiential
                # technology rule on purpose: its claim patterns ("worked
                # with", "used") match hedged questions such as "Have you
                # worked with Kubernetes before?", which are legitimate.
                # Rule 5 covers the real risk in that section.
                findings.extend(
                    _check_technology_claims(
                        section,
                        sentence,
                        normalized,
                        supported_technologies,
                    )
                )

            findings.extend(
                _check_metrics(
                    section,
                    sentence,
                    _lower(sentence),
                    supported_metrics,
                )
            )

            if section == SECTION_INTERVIEW_QUESTIONS:
                findings.extend(
                    _check_interview_presupposition(section, sentence, normalized)
                )

    return ValidationResult(findings=tuple(findings))


# ---------------------------------------------------------------------------
# Rule implementations
# ---------------------------------------------------------------------------

def _supported_technologies(resume_text: str) -> set[str]:
    """
    Known technologies the resume establishes through actual experience.
    """
    experiential = normalize_text(_experiential_resume_text(resume_text))

    return {
        technology
        for technology in SKILL_TO_CATEGORY
        if re.search(_token_pattern(technology), experiential)
    }


def _check_score_integrity(
    section: str,
    sentence: str,
    normalized: str,
    ats_result: ATSResult,
) -> list[ValidationFinding]:
    for number in _score_numbers(normalized):
        if number != ats_result.ats_score:
            return [
                ValidationFinding(
                    section=section,
                    reason=REASON_SCORE_MISMATCH,
                    evidence=_evidence(sentence),
                )
            ]

    return []


def _check_score_contribution(
    section: str,
    sentence: str,
    normalized: str,
) -> list[ValidationFinding]:
    for pattern in _CONTRIBUTION_PATTERNS:
        if re.search(pattern, normalized):
            return [
                ValidationFinding(
                    section=section,
                    reason=REASON_SCORE_CONTRIBUTION,
                    evidence=_evidence(sentence),
                )
            ]

    return []


def _check_technology_claims(
    section: str,
    sentence: str,
    normalized: str,
    supported_technologies: set[str],
) -> list[ValidationFinding]:
    findings: list[ValidationFinding] = []
    reported: set[str] = set()

    for technology in SKILL_TO_CATEGORY:
        if technology in supported_technologies:
            continue

        if technology in reported:
            continue

        token = _token_pattern(technology)

        for claim in _EXPERIENTIAL_CLAIM_PATTERNS:
            pattern = rf"\b{claim}\b{_CLAIM_GAP}{token}\b"

            if re.search(pattern, normalized):
                reported.add(technology)
                findings.append(
                    ValidationFinding(
                        section=section,
                        reason=REASON_UNVERIFIED_TECHNOLOGY,
                        evidence=_evidence(sentence),
                    )
                )
                break

    return findings


def _check_metrics(
    section: str,
    sentence: str,
    lowered: str,
    supported_metrics: set[str],
) -> list[ValidationFinding]:
    # An ATS score statement is not an achievement metric.
    if _is_score_sentence(normalize_text(sentence)):
        return []

    metrics = _extract_metrics(lowered)

    if not metrics:
        return []

    # A bare percentage only counts as an outcome claim when it reads like
    # one; otherwise it is too weak to report.
    if all(metric.endswith("%") for metric in metrics):
        if not any(noun in lowered for noun in _OUTCOME_NOUNS):
            return []

    for metric in metrics:
        if metric in supported_metrics:
            continue

        return [
            ValidationFinding(
                section=section,
                reason=REASON_UNVERIFIED_METRIC,
                evidence=_evidence(sentence),
            )
        ]

    return []


def _extract_metrics(text: str) -> list[str]:
    """
    Pull quantitative outcome metrics out of case-folded text.
    """
    metrics: list[str] = []

    for match in _PERCENTAGE_METRIC.finditer(text):
        metrics.append(f"{match.group(1)}%")

    for match in _MULTIPLIER_METRIC.finditer(text):
        metrics.append(f"{match.group(1)}x")

    for match in _DURATION_METRIC.finditer(text):
        metrics.append(f"{match.group(1)} weeks")

    return metrics


def _supported_metrics(resume_text: str) -> set[str]:
    """
    Metrics the resume itself asserts, so a faithful restatement of a real
    figure is not reported.
    """
    return set(_extract_metrics(_lower(resume_text)))


def _check_interview_presupposition(
    section: str,
    sentence: str,
    normalized: str,
) -> list[ValidationFinding]:
    for pattern in _PRESUPPOSITION_PATTERNS:
        if re.search(pattern, normalized):
            return [
                ValidationFinding(
                    section=section,
                    reason=REASON_INTERVIEW_PRESUPPOSITION,
                    evidence=_evidence(sentence),
                )
            ]

    return []
