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

        rewrites = parse_batch_response(
            result.rewritten_text,
        )

        new_improvements = []

        for index, improvement in enumerate(
            improvements,
            start=1,
        ):

            rewritten = rewrites.get(index)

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