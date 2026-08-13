from enum import StrEnum


class RewriteStyle(StrEnum):
    """
    Supported rewrite styles for AI recommendations.
    """

    PROFESSIONAL = "Professional"
    CONCISE = "Concise"
    ATS_OPTIMIZED = "ATS Optimized"
    FRIENDLY = "Friendly"
    EXECUTIVE = "Executive"