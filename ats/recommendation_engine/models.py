"""Shared data models for recommendation rules, templates, and generation."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Mapping


@dataclass(frozen=True, slots=True)
class RecommendationContext:
    """Fact-only values available when rendering a recommendation template."""

    attributes: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class RecommendationTemplate:
    """Reusable wording for one specific recommendation scenario."""

    key: str
    category: str
    title: str
    message: str
    actions: tuple[str, ...] = ()

    def render(self, context: RecommendationContext | None = None) -> str:
        """Render wording using only the supplied fact-only context values."""

        values = context.attributes if context is not None else {}
        return self.message.format(**values)


@dataclass(frozen=True, slots=True)
class Recommendation:
    """Structured recommendation ready for a future rewrite layer."""

    template_key: str
    category: str
    title: str
    content: str
    actions: tuple[str, ...] = ()
