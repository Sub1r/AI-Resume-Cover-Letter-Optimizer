from dataclasses import dataclass


@dataclass(slots=True)
class RewriteRequest:
    original_text: str
    rewrite_goal: str
    section: str


@dataclass(slots=True)
class RewriteResult:
    success: bool
    original_text: str
    rewritten_text: str | None
    warnings: list[str]
    notes: list[str]
    error_message: str | None