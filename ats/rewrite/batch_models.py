from dataclasses import dataclass


@dataclass
class BatchRewriteItem:
    id: int
    title: str
    issue: str
    recommendation: str


@dataclass
class BatchRewriteRequest:
    category: str
    items: list[BatchRewriteItem]
    rewrite_goal: str