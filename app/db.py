"""Schema loader + safe read-only executor. (Owner: A)"""


def get_schema() -> dict[str, list[str]]:
    """Return {"Table": ["col1", "col2", ...]} read from SQLite."""
    raise NotImplementedError


def run_select(sql: str) -> dict:
    """SELECT only, one statement, row cap, timeout.
    Return {"columns": [...], "rows": [[...]], "error": str | None}."""
    raise NotImplementedError
