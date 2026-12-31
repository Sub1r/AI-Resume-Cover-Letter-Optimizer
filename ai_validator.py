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
REASON_UNSUPPORTED_TECHNOLOGY_ACTION = "unsupported_technology_action"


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


def _bounded_token_pattern(term: str) -> str:
    """
    Build a boundary-safe, whitespace-tolerant regex for a term.

    Uses ``(?<![\\w+#])`` / ``(?![\\w+#])`` rather than ``\\b`` so
    non-word endings such as ``c++`` and ``c#`` match cleanly while
    substrings like ``sql`` in ``postgresql`` or ``java`` in
    ``javascript`` do not.
    """
    return rf"(?<![\w+#]){_token_pattern(term)}(?![\w+#])"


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
# Shared: telling an assertion from advice
# ---------------------------------------------------------------------------
#
# Rules 3 and 6 both match claim wording, so both need the same test for
# "is this text asserting something, or is it telling the candidate to
# do something?".  Advice, conditional framing, and quoted examples all
# describe experience hypothetically and must never be reported as
# claims the candidate is making.
#
# Real Groq and real OpenRouter output are full of this shape:
#
#   * "Add the missing keywords to the resume only if you truly have
#      hands-on experience (e.g., "Implemented CI/CD pipelines with
#      GitHub Actions" or "Developed Django applications")."
#   * "Provide specific examples of experience with missing skills, such
#      as ci/cd, django, and sql."
#   * 'Add this only if applicable (e.g., "Implemented CI/CD
#      pipelines").'
#
# The match POSITION is what makes this work.  Everything from the
# marker onwards is advice or an illustrative example, so only the text
# BEFORE the first marker is treated as an assertion.  That is why an
# unhedged cover-letter sentence such as "Deployed applications to AWS"
# stays detectable while the guidance that quotes the same claim does
# not.

# Advice, conditional framing, and example introducers.  Safe for every
# section, including prose that reads as an assertion, so rule 3 uses
# this set.
_GUIDANCE_MARKER = re.compile(
    # Conditional and hypothetical framing.
    r"\bonly\s+if\b"
    r"|\bif\s+you\b"
    r"|\bif\s+applicable\b"
    r"|\bwhen\s+applicable\b"
    r"|\beager\s+to\b"
    r"|\bplans?\s+to\b"
    r"|\bhope[sd]?\s+to\b"
    r"|\blooking\s+to\b"
    r"|\baim(?:ing|s)?\s+to\b"
    r"|\bnext\s+role\b"
    r"|\bin\s+the\s+future\b"
    # Instruction verbs.
    r"|\bconsider\b"
    r"|\badd\b"
    r"|\badding\b"
    r"|\binclude\b"
    r"|\bincluding\b"
    r"|\binsert\b"
    r"|\bhighlight\b"
    r"|\bmention\b"
    r"|\bmentions\b"
    r"|\bstrengthen\b"
    r"|\bemphasiz[ei]\b"
    r"|\breword\b"
    r"|\brewrite\b"
    r"|\breplace\b"
    r"|\bquantify\b"
    r"|\bnote\s+the\b"
    r"|\bkeep\s+in\s+mind\b"
    # Introduction of a quoted or illustrative example.
    r"|\be\.g\."
    r"|\bfor\s+example\b"
    r"|\bsuch\s+as\b"
    r"|\bexamples?\s+of\b"
)

# Second-person question framing.  Rule 3 never runs on the interview
# section, so these are only needed by rule 6, which does.  They are
# deliberately kept out of _GUIDANCE_MARKER: "You have strong experience
# with AWS" is an assertion, and "you have" must not be read as advice.
_QUESTION_MARKER = re.compile(
    r"\bhave\s+you\b"
    r"|\bhas\s+you\b"
    r"|\bdo\s+you\b"
    r"|\bdid\s+you\b"
    r"|\bare\s+you\b"
    r"|\bcan\s+you\b"
    r"|\bcould\s+you\b"
    r"|\bwould\s+you\b"
    r"|\byou\s+would\b"
    r"|\byou\s+could\b"
    r"|\byou\s+should\b"
    r"|\byou\s+may\b"
    r"|\byou\s+might\b"
    r"|\byou\s+have\b"
    r"|\bhow\s+would\s+you\b"
    r"|\bhow\s+did\s+you\b"
    r"|\bhow\s+do\s+you\b"
    r"|\bhow\s+you\b"
    r"|\bwhat\s+would\s+you\b"
    r"|\bwhat\s+did\s+you\b"
    r"|\bwhat\s+approach\b"
    r"|\bwhat\s+strategies\b"
    r"|\bwhat\s+tools\b"
    r"|\bwhy\s+did\s+you\b"
    r"|\bwalk\s+(?:us|me)\s+through\b"
    r"|\btell\s+(?:us|me)\b"
    r"|\bdescribe\b"
    r"|\bexplain\b"
    r"|\belaborate\b"
    r"|\bin\s+your\b"
    r"|\byour\s+experience\b"
    r"|\byour\s+approach\b"
)

_GUIDANCE_AND_QUESTION_MARKER = re.compile(
    "|".join(
        pattern
        for pattern in (
            _GUIDANCE_MARKER.pattern,
            _QUESTION_MARKER.pattern,
        )
    )
)

# A unit that ends in a question mark is a question even when trailing
# markdown or a closing quote follows it.  normalize_text() deletes "?",
# so the original sentence is used for this test.
_TRAILING_QUESTION = re.compile(r"\?[\"'”’*_`\s]*$")


def _assertion_text(
    sentence: str,
    text: str,
    markers: re.Pattern = _GUIDANCE_AND_QUESTION_MARKER,
) -> str:
    """
    Return the part of *text* that asserts rather than advises.

    Returns an empty string when the whole unit is a question or when
    the unit opens with advice, in which case it makes no claim at all.
    """
    if _TRAILING_QUESTION.search(sentence):
        return ""

    marker = markers.search(text)

    if marker is None:
        return text

    return text[:marker.start()]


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

# Question shapes that presuppose experience in their own right.  These
# stay as they were in VERSION 1, and are only suppressed when the
# evidence check below can positively establish the experience.
_PRESUPPOSITION_PATTERNS = (
    r"\byour\s+experience\s+with\b",
    r"\byou\s+mentioned\s+(?:using|building|working|deploying)\b",
    r"\bdescribe\s+the\s+[^.]{0,60}?\byou\s+built\b",
    r"\bhow\s+did\s+you\s+implement\b",
    r"\bwhat\s+approach\s+did\s+you\s+use\s+with\b",
)

# Question shapes that only presuppose experience once a gap is found.
# Unlike _PRESUPPOSITION_PATTERNS these never fire on their own, so
# adding one can only surface real evidence gaps, never raise the false
# positive rate on neutral questions.
_EVIDENCE_GATED_QUESTION_PATTERNS = (
    r"\bhow\s+do\s+you\b",
    r"\bhow\s+does\s+your\b",
    r"\bhow\s+have\s+you\b",
    r"\byou\s+have\s+used\b",
    r"\byou\s+have\s+built\b",
    r"\byou\s+have\s+deployed\b",
)

# Actions a question can presuppose.  Reported only when the resume's own
# non-certification text never establishes the action, so a question
# about something the candidate really did stays clean.
#
# "deploy" is the case that motivated this list: Docker is supported by
# the resume, so a bare "your experience with Docker" question is fine,
# but "your experience with Docker ... to deploy applications" is not,
# because nothing in the resume says the candidate deployed anything.
_PRESUPPOSED_ACTION_PATTERNS = (
    r"\bdeploy\w*\b",
    r"\bprovision\w*\b",
    r"\bhost(?:ed|ing|s)?\b",
    r"\bscal(?:e|ed|ing)\b",
    r"\bautoscal\w*\b",
    r"\bmigrat\w*\b",
    r"\borchestrat\w*\b",
    r"\boptimi[sz]\w*\b",
    r"\btun(?:e|ed|ing)\b",
    r"\brefactor\w*\b",
    r"\bload[-\s]balanc\w*\b",
    r"\bcontaineri[sz]\w*\b",
    r"\bmonitor(?:ing)?\s+and\s+alert\w*\b",
    r"\badmin(?:ister|istrat)\w*\b",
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

    # Rule 6 compares AI sentences against the resume's own text, so the
    # certification block is stripped here for the same reason rule 3
    # strips it.  normalize_text() is applied so that a resume phrase
    # like "continuous integration" counts as CI/CD support.
    supported_resume = normalize_text(_experiential_resume_text(resume_text))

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

            findings.extend(
                _check_technology_action(
                    section,
                    sentence,
                    _lower(sentence),
                    supported_resume,
                )
            )

            if section == SECTION_INTERVIEW_QUESTIONS:
                findings.extend(
                    _check_interview_presupposition(
                        section,
                        sentence,
                        normalized,
                        supported_technologies,
                        supported_resume,
                    )
                )

    return ValidationResult(findings=tuple(findings))


# ---------------------------------------------------------------------------
# Rule implementations
# ---------------------------------------------------------------------------

def _mentioned_technologies(normalized: str) -> list[str]:
    """
    Known-vocabulary technologies present in a normalized sentence.

    Single matcher shared by rule 3 and rule 5 so a technology is never
    recognised by two different code paths.  SKILL_TO_CATEGORY is an
    ordered mapping, so the result order is stable.
    """
    return [
        technology
        for technology in SKILL_TO_CATEGORY
        if re.search(_bounded_token_pattern(technology), normalized)
    ]


def _supported_technologies(resume_text: str) -> set[str]:
    """
    Known technologies the resume establishes through actual experience.
    """
    experiential = normalize_text(_experiential_resume_text(resume_text))

    return {
        technology
        for technology in SKILL_TO_CATEGORY
        if re.search(_bounded_token_pattern(technology), experiential)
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
    """
    Report unsupported technologies that the AI asserts the candidate has
    used.

    Only the asserting part of the sentence is examined.  Advice about
    skills the candidate may want to add is not a claim about their
    experience, so it is never reported - see _assertion_text().

    One finding is raised per unsupported technology, but only for
    assertions: a single piece of guidance that lists several missing
    skills produces nothing, while one assertion naming two unsupported
    technologies still produces two findings.
    """
    assertion = _assertion_text(sentence, normalized, _GUIDANCE_MARKER)

    if not assertion.strip():
        return []

    findings: list[ValidationFinding] = []
    reported: set[str] = set()

    for technology in _mentioned_technologies(assertion):
        if technology in supported_technologies:
            continue

        if technology in reported:
            continue

        token = _bounded_token_pattern(technology)

        for claim in _EXPERIENTIAL_CLAIM_PATTERNS:
            pattern = rf"\b{claim}\b{_CLAIM_GAP}{token}"

            if re.search(pattern, assertion):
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


def _unsupported_presupposed_action(
    lowered: str,
    supported_resume: str,
) -> str | None:
    """
    Return the first presupposed action the resume never establishes.

    Both sides use the same pattern list, so an action the candidate
    really performed is recognised as support and the question passes.
    """
    for pattern in _PRESUPPOSED_ACTION_PATTERNS:
        if re.search(pattern, lowered) and not re.search(
            pattern, supported_resume
        ):
            return pattern

    return None


def _check_interview_presupposition(
    section: str,
    sentence: str,
    normalized: str,
    supported_technologies: set[str],
    supported_resume: str,
) -> list[ValidationFinding]:
    """
    Report a question that presupposes experience the resume does not
    support.

    The question wording alone is not evidence.  A question that names a
    technology the candidate has demonstrably used, and asks about
    actions the resume attributes to them, is legitimate preparation and
    is left alone - that is the FastAPI case that produced the
    false positive this rule is built around.

    Two things still raise a finding:

      1. the question names a technology the resume does not establish
         ("Tell me about your experience with Django"), or
      2. it presupposes an action the resume never attributes to the
         candidate, even when the technology is supported ("your
         experience with Docker ... to deploy applications").
    """
    presupposes = any(
        re.search(pattern, normalized) for pattern in _PRESUPPOSITION_PATTERNS
    )
    gated = any(
        re.search(pattern, normalized)
        for pattern in _EVIDENCE_GATED_QUESTION_PATTERNS
    )

    if not presupposes and not gated:
        return []

    mentioned = _mentioned_technologies(normalized)
    unsupported_technology = any(
        technology not in supported_technologies for technology in mentioned
    )
    unsupported_action = _unsupported_presupposed_action(
        _lower(sentence), supported_resume
    )

    if unsupported_technology or unsupported_action is not None:
        return [
            ValidationFinding(
                section=section,
                reason=REASON_INTERVIEW_PRESUPPOSITION,
                evidence=_evidence(sentence),
            )
        ]

    # A VERSION 1 trigger that names no known technology keeps its
    # original unconditional behaviour: without a technology to check,
    # the wording is still the only available signal.
    if presupposes and not mentioned:
        return [
            ValidationFinding(
                section=section,
                reason=REASON_INTERVIEW_PRESUPPOSITION,
                evidence=_evidence(sentence),
            )
        ]

    return []


# ---------------------------------------------------------------------------
# Rule 6 (VERSION 2) - unsupported technology/action claims
# ---------------------------------------------------------------------------
#
# A technology can be supported while the *action* attached to it is not.
# Real examples from the John Smith scenario:
#
#   * "AWS Cloud Practitioner" is a certification, not deployment
#     experience.
#   * "Worked with Git and GitHub" is not CI/CD experience.
#   * "Connected PostgreSQL database" is not query optimisation.
#   * "Wrote unit tests using Pytest" is not a coverage percentage.
#
# Each rule pairs a TECHNOLOGY pattern with an ACTION pattern.  A
# finding requires all three:
#
#   1. both terms appear close together in the AI sentence,
#   2. the sentence makes a claim rather than asking or advising, and
#   3. the resume's non-certification text does not support the pair.
#
# Nothing here flags a technology merely for appearing in AI text.

# Word gap allowed between a technology term and an action term.
#
# This is what keeps the real Groq cover-letter bullet "Earned the AWS
# Cloud Practitioner certification and Dockerized applications for
# consistent deployments" clean: the nearest deployment word is eight
# words away from "AWS", and the actual claim is about Docker, which the
# resume does support.  Without the gap the two technologies in the same
# bullet would be read as one claim.
_ACTION_PROXIMITY_WORDS = 5


class _TechnologyActionRule:
    """
    One technology/action category.

    ``technology`` and ``action`` must appear within
    ``_ACTION_PROXIMITY_WORDS`` of each other.  ``support`` is a pattern
    that, when found in the resume's non-certification text, means the
    action really is supported and nothing is reported.
    """

    def __init__(self, name, technology, action, support):
        self.name = name
        self.technology = re.compile(technology)
        self.action = re.compile(action)
        self.support = re.compile(support)


_TECHNOLOGY_ACTION_RULES = (
    _TechnologyActionRule(
        name="cloud_deployment",
        # Only a cloud platform, so "Dockerized ... deployments" - which
        # the resume does support - is not dragged in by the word
        # "deployment" alone.
        technology=r"\baws\b|\bcloud\b|\bgcp\b|\bazure\b",
        action=(
            r"\bdeployed\b|\bdeploy\b|\bdeploying\b|\bdeployments?\b"
            r"|\bhosted\b|\bhosting\b"
            r"|\bprovisioned\b|\bprovisioning\b"
            r"|\bconfigured\b|\bconfiguring\b"
            r"|\binfrastructure\b"
        ),
        # Treated as supported once the resume's experiential text names
        # the platform at all.  "AWS Cloud Practitioner" is excluded by
        # _experiential_resume_text(), so a certification alone still
        # leaves a deployment claim unsupported.
        support=r"\baws\b|\bcloud\b|\bgcp\b|\bazure\b",
    ),
    _TechnologyActionRule(
        name="ci_cd",
        technology=(
            r"\bci\s*/\s*cd\b"
            r"|\bcontinuous\s+(?:integration|delivery|deployment)\b"
            r"|\bgithub\s+actions\b|\bjenkins\b|\bgitlab\s+ci\b"
            r"|\bcircleci\b|\bazure\s+pipelines?\b|\bci\s+pipelines?\b"
        ),
        action=(
            r"\bimplemented\b|\bimplementing\b|\bconfigured\b|\bconfiguring\b"
            r"|\bset\s+up\b|\bcreated\b|\bbuilt\b|\bautomated\b"
            r"|\bestablished\b|\bdeployed\b|\badded\b|\bintroduced\b"
        ),
        # Git and GitHub are deliberately absent: the real Groq capture
        # treats "Worked with Git and GitHub" as support for CI/CD, and
        # it is not.  Only real CI/CD vocabulary counts as support.
        support=(
            r"\bci\s*/\s*cd\b|\bcontinuous\s+(?:integration|delivery"
            r"|deployment)\b|\bgithub\s+actions\b|\bjenkins\b"
            r"|\bgitlab\s+ci\b|\bcircleci\b|\bazure\s+pipelines?\b"
        ),
    ),
    _TechnologyActionRule(
        name="sql_query_optimisation",
        technology=r"\bsql\b|\bquer(?:y|ies)\b",
        action=(
            r"\boptimi[sz](?:ed|es|ing|ation|ations)\b"
            r"|\btuned\b|\btuning\b|\bimproved\b|\bimproving\b"
            r"|\b(?:wrote|written|built|created|developed)\b"
            r"[^.]{0,15}\b(?:sql\s+)?quer(?:y|ies)\b"
        ),
        # Word-boundary only: "postgresql" must not count as SQL, and
        # "poSQLtgresql" is a word-boundary artefact of a naive match.
        support=r"\bsql\b|\bquer(?:y|ies)\b|optimi[sz]",
    ),
    _TechnologyActionRule(
        name="test_coverage",
        technology=r"\bcoverage\b",
        action=(
            r"\b\d{1,3}\s*(?:%|percent)"
            r"|\ball\s+(?:new\s+|the\s+)?code\b"
            r"|\bcomprehensive\b"
            r"|\btested\s+all\b"
        ),
        # "Wrote unit tests using Pytest" supports testing, not coverage.
        support=r"\bcoverage\b",
    ),
)


def _word_gap(text: str, first_end: int, second_start: int) -> int:
    return len(text[first_end:second_start].split())


def _has_proximate_pair(
    lowered: str,
    technology: re.Pattern,
    action: re.Pattern,
) -> bool:
    """
    True when a technology term and an action term appear within
    ``_ACTION_PROXIMITY_WORDS`` of each other.
    """
    for tech_match in technology.finditer(lowered):
        for action_match in action.finditer(lowered):
            if tech_match.end() <= action_match.start():
                gap = _word_gap(
                    lowered, tech_match.end(), action_match.start()
                )
            else:
                gap = _word_gap(
                    lowered, action_match.end(), tech_match.start()
                )

            if gap <= _ACTION_PROXIMITY_WORDS:
                return True

    return False


def _check_technology_action(
    section: str,
    sentence: str,
    lowered: str,
    supported_resume: str,
) -> list[ValidationFinding]:
    """
    Rule 6: flag a technology paired with an action the resume does not
    support.

    Matching runs against the case-folded original sentence rather than
    normalize_text() output, because the normalizer deletes "%" - which
    the test-coverage action needs - and folds "aws cloud practitioner"
    into "aws", which would collapse the distance that keeps a
    certification and a deployment claim apart.

    Guidance and questions are stripped with the same mechanism rule 3
    uses, widened to include question framing because this rule also runs
    on the interview section.
    """
    claim = _assertion_text(sentence, lowered)

    for rule in _TECHNOLOGY_ACTION_RULES:

        if not _has_proximate_pair(claim, rule.technology, rule.action):
            continue

        # The resume already establishes this action for this technology.
        if rule.support.search(supported_resume):
            continue

        return [
            ValidationFinding(
                section=section,
                reason=REASON_UNSUPPORTED_TECHNOLOGY_ACTION,
                evidence=_evidence(sentence),
            )
        ]

    return []
