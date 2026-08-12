from .ai_provider import AIProvider
from .rewrite_models import RewriteRequest, RewriteResult


class FakeAIProvider(AIProvider):
    """
    Fake AI provider used for testing the rewrite pipeline.

    Always returns a successful deterministic rewrite.
    """

    def rewrite(
        self,
        request: RewriteRequest,
    ) -> RewriteResult:
        return RewriteResult(
            success=True,
            original_text=request.original_text,
            rewritten_text=f"{request.original_text} (Fake Rewrite)",
            warnings=[],
            notes=[],
            error_message=None,
        )