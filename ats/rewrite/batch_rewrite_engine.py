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
    ):
        self.provider = provider
        self.rewrite_style = rewrite_style


    def rewrite_report(
        self,
        report: ImprovementReport,
    ) -> ImprovementReport:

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

        request = BatchRewriteRequest(
            category=category,
            rewrite_goal=self.rewrite_style,
            items=[
                BatchRewriteItem(
                    id=i,
                    title=improvement.title,
                    issue=improvement.issue,
                    recommendation=improvement.recommendation,
                )
                for i, improvement in enumerate(
                    improvements,
                    start=1,
                )
            ],
        )

        print("=" * 80)
        print("CATEGORY:", category)

        for item in request.items:
            print(f"""
        ID: {item.id}

        TITLE:
        {item.title}

        ISSUE:
        {item.issue}

        RECOMMENDATION:
        {item.recommendation}
        """)

        print("=" * 80)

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

        print("=" * 80)
        print(result.rewritten_text)
        print("=" * 80)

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