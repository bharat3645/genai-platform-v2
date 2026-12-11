"""Tests for the SQL-service safety layers (no database or LLM needed)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))  # sql-service/
sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)))  # services/

import pytest  # noqa: E402

from main import validate_sql_safety  # noqa: E402


def outer_limit(sql: str):
    import sqlglot

    node = sqlglot.parse_one(sql, read="postgres").args.get("limit")
    return None if node is None else int(node.expression.this)


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT * FROM users",
        "SELECT * FROM users WHERE id IN (SELECT id FROM users LIMIT 5)",
        "SELECT * FROM users WHERE note = 'LIMIT 5'",
        "SELECT * FROM users LIMIT 50000",
        "SELECT * FROM users LIMIT ALL",
    ],
)
def test_outer_query_is_always_bounded(sql):
    r = validate_sql_safety(sql)
    assert r["safe"]
    assert outer_limit(r["modified_sql"]) == 1000


def test_small_limit_is_kept():
    r = validate_sql_safety("SELECT id FROM users LIMIT 10")
    assert r["safe"] and outer_limit(r["modified_sql"]) == 10
    assert "note" not in r["layers"]["limit"]


@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM users",
        "WITH d AS (DELETE FROM users RETURNING *) SELECT * FROM d",
        "SELECT 1; DROP TABLE users",
        "SELECT 1; SELECT 2",
        "DROP TABLE users",
        "",
    ],
)
def test_rejected(sql):
    assert not validate_sql_safety(sql)["safe"]


def test_column_names_containing_keywords_are_allowed():
    assert validate_sql_safety("SELECT updated_at, created_at FROM users")["safe"]
