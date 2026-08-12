from abc import ABC, abstractmethod

from .rewrite_models import RewriteRequest, RewriteResult


class AIProvider(ABC):
    """
    Base contract for every AI rewrite provider.

    Every provider must accept a RewriteRequest and
    return a RewriteResult.
    """

    @abstractmethod
    def rewrite(
        self,
        request: RewriteRequest,
    ) -> RewriteResult:
        """
        Rewrite the supplied text.
        """
        raise NotImplementedError