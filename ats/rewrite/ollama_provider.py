from ai_client import OllamaTextGenerator, TextGenerator

from .ai_provider import AIProvider
from .prompt_builder import build_rewrite_prompt
from .rewrite_models import RewriteRequest, RewriteResult


class OllamaProvider(AIProvider):
    """
    AI provider backed by a local Ollama model.

    All model communication is delegated to a TextGenerator, so the
    provider only owns prompt construction and result mapping.
    """

    def __init__(
        self,
        generator: TextGenerator | None = None,
    ):
        self.generator = (
            generator if generator is not None else OllamaTextGenerator()
        )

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
            rewritten_text = self.generator.generate(prompt)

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
