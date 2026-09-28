from ai_client import get_ai_response

from .ai_provider import AIProvider
from .prompt_builder import build_rewrite_prompt
from .rewrite_models import RewriteRequest, RewriteResult


class OllamaProvider(AIProvider):
    """
    AI provider backed by a local Ollama model.
    """

    def rewrite(
        self,
        request: RewriteRequest,
    ) -> RewriteResult:
        prompt = (
            request.original_text
            if request.raw_prompt
            else build_rewrite_prompt(request)
        )

        try:
            rewritten_text = get_ai_response(prompt)

            return RewriteResult(
                success=True,
                original_text=request.original_text,
                rewritten_text=rewritten_text,
                warnings=[],
                notes=[],
                error_message=None,
            )

        except RuntimeError as e:
            return RewriteResult(
                success=False,
                original_text=request.original_text,
                rewritten_text=None,
                warnings=[],
                notes=[],
                error_message=str(e),
            )