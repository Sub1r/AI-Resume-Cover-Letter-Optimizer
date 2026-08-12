from .prompt_constants import REWRITE_SYSTEM_RULES
from .rewrite_models import RewriteRequest


def build_rewrite_prompt(
    request: RewriteRequest,
) -> str:
    return f"""
{REWRITE_SYSTEM_RULES}

Resume Section:
{request.section}

Rewrite Goal:
{request.rewrite_goal}

Original Text:
{request.original_text}
""".strip()