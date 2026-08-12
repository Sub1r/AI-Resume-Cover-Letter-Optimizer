import json

from .batch_models import BatchRewriteRequest
from .prompt_constants import REWRITE_SYSTEM_RULES


def build_batch_rewrite_prompt(
    request: BatchRewriteRequest,
) -> str:

    items = [
        {
            "id": item.id,
            "text": item.original_text,
        }
        for item in request.items
    ]

    items_json = json.dumps(
        items,
        indent=2,
    )

    return f"""
{REWRITE_SYSTEM_RULES}

You are rewriting multiple resume recommendations.

Category:
{request.category}

Rewrite Goal:
{request.rewrite_goal}

Rules:

- Rewrite each recommendation independently.
- Never merge recommendations.
- Never invent information.
- Preserve the original meaning.
- Preserve the IDs.
- Preserve the order.
- Return ONLY valid JSON.
- Return exactly one rewritten recommendation for every input.

Input:

{items_json}

Return JSON in this format:

[
  {{
    "id": 1,
    "rewritten": "..."
  }}
]
""".strip()