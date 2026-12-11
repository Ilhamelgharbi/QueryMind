# (Owner: A) executor must refuse DROP / DELETE / UPDATE / multiple statements
from app.db import run_select, get_schema

def test_drop_is_rejected():
    assert run_select("DROP TABLE Customer")["error"]

def test_write_inside_cte_is_blocked_by_readonly():
    assert run_select("WITH x AS (SELECT 1) DELETE FROM Customer")["error"]

def test_semicolon_in_string_is_allowed():
    assert run_select("SELECT 'a;b'")["error"] is None

def test_two_statements_rejected():
    assert run_select("SELECT 1; SELECT 2")["error"]

def test_schema_has_tables():
    assert "Track" in get_schema()