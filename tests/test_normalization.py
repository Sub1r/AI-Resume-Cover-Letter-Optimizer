import pytest

from ats.normalization import normalize_text


@pytest.mark.parametrize("value", ["PostgreSQL", "Postgre SQL", "Postgres SQL", "Postgres"])
def test_normalize_postgresql_variants(value):
    assert normalize_text(value) == "postgresql"


def test_normalize_sql_does_not_lose_database_specificity():
    assert normalize_text("SQL") == "sql"
