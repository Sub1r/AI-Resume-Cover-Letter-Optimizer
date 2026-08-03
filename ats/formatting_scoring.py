from .models import FormattingMetrics


def score_formatting(
    metrics: FormattingMetrics,
) -> int:
    """
    Score resume formatting out of 5 points.
    """

    score = 0

    # Contact information (1 point)
    if metrics.has_contact_info:
        score += 1

    # Section headers (2 points)
    if metrics.section_headers_found >= 4:
        score += 2
    elif metrics.section_headers_found >= 2:
        score += 1

    # Resume length (1 point)
    non_empty_lines = (
        metrics.total_lines - metrics.empty_lines
    )

    if non_empty_lines >= 15:
        score += 1

    # Whitespace usage (1 point)
    if (
        metrics.total_lines > 0
        and metrics.empty_lines / metrics.total_lines <= 0.30
    ):
        score += 1

    return score