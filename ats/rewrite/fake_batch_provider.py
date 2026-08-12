from .ai_provider import AIProvider
from .rewrite_models import RewriteRequest, RewriteResult


class FakeBatchProvider(AIProvider):
    """
    Fake provider used for testing batch rewriting.
    """

    def rewrite(
        self,
        request: RewriteRequest,
    ) -> RewriteResult:

        return RewriteResult(
            success=True,
            original_text=request.original_text,
            rewritten_text="""
[
    {
        "id": 1,
        "rewritten": "Improved recommendation 1."
    },
    {
        "id": 2,
        "rewritten": "Improved recommendation 2."
    }
]
""",
            warnings=[],
            notes=[],
            error_message=None,
        )