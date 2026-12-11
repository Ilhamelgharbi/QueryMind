"""Schema loader + safe read-only executor. (Owner: A)"""
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from app.config import DB_PATH, QUERY_TIMEOUT_SECONDS, ROW_CAP

ALLOWED_STATEMENTS = ("SELECT", "WITH")
PROGRESS_STEPS = 10_000  # how often SQLite calls the timeout check


@contextmanager
def _connect() -> Iterator[sqlite3.Connection]:
    """Read-only connection, always closed. mode=ro: SQLite itself refuses writes."""
    uri = Path(DB_PATH).resolve().as_uri() + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    try:
        yield conn
    finally:
        conn.close()


def _result(columns=None, rows=None, error=None, truncated=False) -> dict:
    """The only place that builds the result dict, so its shape never drifts."""
    return {
        "columns": columns or [],
        "rows": rows or [],
        "error": error,
        "truncated": truncated,
    }


def _normalize(sql: str) -> str:
    return sql.strip().rstrip(";").strip()


def _validate(sql: str) -> str | None:
    """Return an error message if sql is not a SELECT/WITH query, else None."""
    if not sql:
        return "Empty query."
    if sql.split(None, 1)[0].upper() not in ALLOWED_STATEMENTS:
        return "Only SELECT queries are allowed."
    return None


def _friendly(error: Exception) -> str:
    message = str(error)
    return "Query timed out." if "interrupted" in message else message


def get_schema() -> dict[str, list[str]]:
    """Return {"Table": ["col1", "col2", ...]} read from SQLite."""
    query = (
        "SELECT m.name, p.name "
        "FROM sqlite_master AS m, pragma_table_info(m.name) AS p "
        "WHERE m.type = 'table' AND m.name NOT LIKE 'sqlite_%' "
        "ORDER BY m.name, p.cid"
    )
    schema: dict[str, list[str]] = {}
    with _connect() as conn:
        for table, column in conn.execute(query):
            schema.setdefault(table, []).append(column)
    return schema


def run_select(sql: str) -> dict:
    """One read-only query with a row cap and a timeout. Never raises.
    Return {"columns": [...], "rows": [[...]], "error": str | None, "truncated": bool}."""
    sql = _normalize(sql)
    error = _validate(sql)
    if error:
        return _result(error=error)

    deadline = time.monotonic() + QUERY_TIMEOUT_SECONDS
    try:
        with _connect() as conn:
            conn.set_progress_handler(lambda: time.monotonic() > deadline, PROGRESS_STEPS)
            cursor = conn.execute(sql)
            columns = [d[0] for d in cursor.description or []]
            fetched = cursor.fetchmany(ROW_CAP + 1)  # one extra row detects truncation
    except (sqlite3.Error, sqlite3.Warning) as e:
        return _result(error=_friendly(e))

    return _result(
        columns=columns,
        rows=[list(r) for r in fetched[:ROW_CAP]],
        truncated=len(fetched) > ROW_CAP,
    )