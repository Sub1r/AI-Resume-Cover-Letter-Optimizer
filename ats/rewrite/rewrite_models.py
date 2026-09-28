from dataclasses import dataclass


@dataclass(slots=True)
class RewriteRequest:
    original_text: str
    rewrite_goal: str
    section: str
    # When True, original_text is already a complete provider-ready prompt
    # and must not be wrapped by the provider's prompt builder.
    raw_prompt: bool = False


@dataclass(slots=True)
class RewriteResult:
    success: bool
    original_text: str
    rewritten_text: str | None
    warnings: list[str]
    notes: list[str]
    error_message: str | None