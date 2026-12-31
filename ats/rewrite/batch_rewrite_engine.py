import logging

from ats.improvement.improvement_models import (
    Improvement,
    ImprovementReport,
)

from .ai_provider import AIProvider
from .batch_models import (
    BatchRewriteItem,
    BatchRewriteRequest,
)
from .batch_prompt_builder import (
    build_batch_rewrite_prompt,
)
from .batch_response_parser import (
    parse_batch_response,
)
from .grouping import (
    group_improvements_by_category,
)
from .rewrite_models import (
    RewriteRequest,
)
from .rewrite_styles import RewriteStyle


logger = logging.getLogger(__name__)


# Phrases that mark a recommendation as conditional or qualifying.
# When the original recommendation contains one of these phrases and the
# rewritten recommendation contains none, the rewrite is rejected and the
# original is preserved.  Case-insensitive matching is applied at runtime.
_CONDITIONAL_PHRASES: frozenset[str] = frozenset([
    "if you have",
    "only if",
    "if applicable",
    "when applicable",
    "where applicable",
    "if accurate",
    "only when",
    "provided that",
    "if it is accurate",
    "where accurate",
    "when appropriate",
    "if appropriate",
])


def _has_conditional(text: str) -> bool:
    """Return True if *text* contains at least one conditional phrase."""
    lowered = text.lower()
    return any(phrase in lowered for phrase in _CONDITIONAL_PHRASES)


class BatchRewriteEngine:

    def __init__(
        self,
        provider: AIProvider,
        rewrite_style: RewriteStyle = RewriteStyle.PROFESSIONAL,
        consolidate_categories: bool = False,
    ):
        self.provider = provider
        self.rewrite_style = rewrite_style
        self.consolidate_categories = consolidate_categories


    def rewrite_report(
        self,
        report: ImprovementReport,
    ) -> ImprovementReport:

        if self.consolidate_categories:
            if not report.improvements:
                return ImprovementReport(improvements=[])

            return ImprovementReport(
                improvements=self._rewrite_batch(
                    "All Categories",
                    list(report.improvements),
                    include_category=True,
                )
            )

        grouped = group_improvements_by_category(report)

        new_improvements = []

        for category, improvements in grouped.items():

            new_improvements.extend(
                self._rewrite_category(
                    category,
                    improvements,
                )
            )

        return ImprovementReport(
            improvements=new_improvements,
        )

    def _rewrite_category(
        self,
        category: str,
        improvements: list[Improvement],
    ) -> list[Improvement]:

        return self._rewrite_batch(
            category,
            improvements,
            include_category=False,
        )

    def _rewrite_batch(
        self,
        category: str,
        improvements: list[Improvement],
        *,
        include_category: bool = False,
    ) -> list[Improvement]:

        request = BatchRewriteRequest(
            category=category,
            rewrite_goal=self.rewrite_style,
            items=[
                BatchRewriteItem(
                    id=i,
                    title=improvement.title,
                    issue=improvement.issue,
                    recommendation=improvement.recommendation,
                    category=improvement.category if include_category else None,
                )
                for i, improvement in enumerate(
                    improvements,
                    start=1,
                )
            ],
        )

        logger.debug(
            "Batch-rewriting category %s (%d items)",
            category,
            len(request.items),
        )

        prompt = build_batch_rewrite_prompt(request)

        rewrite_request = RewriteRequest(
            original_text=prompt,
            rewrite_goal=request.rewrite_goal,
            section=request.category,
            raw_prompt=True,
        )

        result = self.provider.rewrite(
            rewrite_request,
        )

        logger.debug(
            "Batch rewrite for category %s finished (success=%s)",
            category,
            result.success,
        )

        if (
            not result.success
            or result.rewritten_text is None
        ):
            return improvements

        try:
            rewrites = parse_batch_response(
                result.rewritten_text,
            )
        except ValueError:
            return improvements

        new_improvements = []

        for index, improvement in enumerate(
            improvements,
            start=1,
        ):

            rewritten = rewrites.get(index)

            # Safety net: if the original recommendation contains a
            # conditional/qualifying phrase and the rewrite contains none,
            # the rewrite has dropped a load-bearing condition.  Fall back
            # to the original rather than publishing advice that is more
            # assertive than intended.
            if (
                rewritten is not None
                and _has_conditional(improvement.recommendation)
                and not _has_conditional(rewritten)
            ):
                rewritten = None

            recommendation = (
                rewritten
                if rewritten is not None
                else improvement.recommendation
            )

            new_improvements.append(
                Improvement(
                    category=improvement.category,
                    title=improvement.title,
                    issue=improvement.issue,
                    recommendation=recommendation,
                    priority=improvement.priority,
                )
            )

        return new_improvements