import pytest

from ats.normalization import normalize_text


@pytest.mark.parametrize("value", ["PostgreSQL", "Postgre SQL", "Postgres SQL", "Postgres"])
def test_normalize_postgresql_variants(value):
    assert normalize_text(value) == "postgresql"


def test_normalize_sql_does_not_lose_database_specificity():
    assert normalize_text("SQL") == "sql"


def test_normalize_preserves_dotted_js_frameworks_and_maps_standalone_js():
    assert normalize_text("Node.js") == "node.js"
    assert normalize_text("Next.js") == "next.js"
    assert normalize_text("JS") == "javascript"
    assert normalize_text("TS") == "typescript"
