from dataclasses import dataclass


@dataclass
class BatchRewriteItem:
    id: int
    title: str
    issue: str
    recommendation: str
    category: str | None = None


@dataclass
class BatchRewriteRequest:
    category: str
    items: list[BatchRewriteItem]
    rewrite_goal: str