import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

from ats.parser_helpers import extract_items_from_line


def test_extract_items_preserves_ci_cd():

    items = extract_items_from_line(
        "CI/CD, Docker"
    )

    assert "ci/cd" in items
    assert "docker" in items