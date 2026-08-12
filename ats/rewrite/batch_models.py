from dataclasses import dataclass


@dataclass
class BatchRewriteItem:
    id: int
    original_text: str


@dataclass
class BatchRewriteRequest:
    category: str
    items: list[BatchRewriteItem]
    rewrite_goal: str