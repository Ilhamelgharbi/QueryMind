"""Shared helpers for the fine-tuning experiment. No heavy imports here."""
import json
import re
import sqlite3
import time
from collections import Counter, defaultdict
from pathlib import Path

DEFAULT_BASE_MODEL = "Qwen/Qwen2.5-Coder-0.5B-Instruct"

# Training has its own prompt on purpose: tuning app/prompts.py for the API
# models must never change what the adapter was trained on.
PROMPT_TEMPLATE = (
    "Task: Write one SQLite SELECT query that answers the question. "
    "Use only the tables and columns in the schema. Return SQL only.\n"
    "Schema:\n{schema}\n"
    "Question: {question}\n"
    "SQL:"
)


def build_prompt(schema: str, question: str) -> str:
    return PROMPT_TEMPLATE.format(schema=schema, question=question)


def schema_text(tables: dict[str, list[str]]) -> str:
    """Same format as app/engine.py: one `Table(col, col)` line per table."""
    return "\n".join(f"{table}({', '.join(cols)})" for table, cols in tables.items())


def spider_schema(entry: dict) -> dict[str, list[str]]:
    """Turn one tables.json entry into {"Table": ["col", ...]}."""
    names = entry["table_names_original"]
    tables: dict[str, list[str]] = {name: [] for name in names}
    for table_index, column in entry["column_names_original"]:
        if table_index >= 0:  # index -1 is the "*" pseudo column
            tables[names[table_index]].append(column)
    return tables


_FENCE = re.compile(r"```(?:sql)?\s*(.*?)```", re.IGNORECASE | re.DOTALL)
_STARTS_WITH_SQL = re.compile(r"\s*(select|with)\b", re.IGNORECASE)
_FIRST_SELECT = re.compile(r"\bselect\b", re.IGNORECASE)


def extract_sql(text: str) -> str:
    """Keep only the first SQL statement of a model answer.

    Handles plain SQL (the tuned model), ``` fences and chatty answers (the base model).
    """
    text = text.strip()
    fenced = _FENCE.search(text)
    if fenced:
        text = fenced.group(1).strip()
    elif text.startswith("```"):  # unterminated fence
        text = text.split("\n", 1)[1] if "\n" in text else ""
    if not _STARTS_WITH_SQL.match(text):
        first = _FIRST_SELECT.search(text)
        if first:
            text = text[first.start():]
    return text.split(";", 1)[0].strip()


def run_query(db_path, sql: str, timeout_seconds: float = 5.0, row_limit: int = 10_000):
    """Run one read-only query. Return (rows, None) or (None, error message)."""
    sql = sql.strip().rstrip(";").strip()
    if not sql:
        return None, "Empty query."
    if sql.split(None, 1)[0].upper() not in ("SELECT", "WITH"):
        return None, "Only SELECT queries are allowed."

    deadline = time.monotonic() + timeout_seconds
    try:
        conn = sqlite3.connect(Path(db_path).resolve().as_uri() + "?mode=ro", uri=True)
    except sqlite3.Error as exc:
        return None, str(exc)
    try:
        conn.text_factory = lambda raw: raw.decode("utf-8", errors="replace")
        conn.set_progress_handler(lambda: time.monotonic() > deadline, 10_000)
        rows = conn.execute(sql).fetchmany(row_limit)
        return [list(row) for row in rows], None
    except Exception as exc:  # sqlite3.Error and odd model output
        return None, str(exc)
    finally:
        conn.close()


def same_rows(left, right) -> bool:
    """Compare two result sets ignoring row order."""
    def encode(rows):
        return Counter(json.dumps(row, default=str) for row in rows)

    return encode(left) == encode(right)


def evaluate_cases(cases: list[dict], predictions: list[str]) -> dict:
    """Execution accuracy. Each case needs: db_path, gold_sql, question, group."""
    groups: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    details = []
    valid = correct = skipped = 0
    for case, predicted in zip(cases, predictions):
        gold_rows, gold_error = run_query(case["db_path"], case["gold_sql"])
        if gold_error:
            skipped += 1  # broken gold query: not the model's fault
            continue
        rows, error = run_query(case["db_path"], predicted)
        ok = error is None and same_rows(rows, gold_rows)
        valid += error is None
        correct += ok
        groups[case["group"]][0] += ok
        groups[case["group"]][1] += 1
        details.append(
            {
                "question": case["question"],
                "gold_sql": case["gold_sql"],
                "predicted_sql": predicted,
                "correct": ok,
                "error": error,
            }
        )
    total = len(details)
    return {
        "total": total,
        "correct": correct,
        "valid": valid,
        "skipped_bad_gold": skipped,
        "execution_accuracy": correct / total if total else 0.0,
        "valid_sql_rate": valid / total if total else 0.0,
        "by_group": {name: tuple(counts) for name, counts in sorted(groups.items())},
        "details": details,
    }
