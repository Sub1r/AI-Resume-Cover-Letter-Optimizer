from ats.improvement.improvement_models import (
    Improvement,
    ImprovementReport,
)

from .ai_provider import AIProvider
from .rewrite_models import RewriteRequest


class RewriteEngine:
    def __init__(
        self,
        provider: AIProvider,
    ):
        self.provider = provider

    def rewrite_report(
        self,
        report: ImprovementReport,
    ) -> ImprovementReport:

        rewritten = []

        for improvement in report.improvements:

            request = RewriteRequest(
                original_text=improvement.recommendation,
                rewrite_goal="Professional",
                section=improvement.category,
            )

            result = self.provider.rewrite(request)

            rewritten.append(
                Improvement(
                    category=improvement.category,
                    title=improvement.title,
                    issue=improvement.issue,
                    recommendation=(
                        result.rewritten_text
                        if result.success
                        else improvement.recommendation
                    ),
                    priority=improvement.priority,
                )
            )

        return ImprovementReport(
            improvements=rewritten,
        )