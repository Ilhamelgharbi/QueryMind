"""generate / fix / explain + retry loop. (Owner: A)"""
import re

from app import db, llm, prompts
from app.config import MAX_RETRIES
from app.models import ExplainResult, FixResult, GenerateResult

_FENCE = re.compile(r"^```(?:sql)?\s*|\s*```$", re.IGNORECASE)


def _clean_sql(text: str) -> str:
    """Strip markdown fences and whitespace from the model output."""
    return _FENCE.sub("", text.strip()).strip()


def _schema_text() -> str:
    return "\n".join(f"{t}({', '.join(cols)})" for t, cols in db.get_schema().items())


def _ask_sql(prompt: str) -> str:
    return _clean_sql(llm.complete(prompt))


def generate(question: str) -> GenerateResult:
    schema = _schema_text()
    sql = _ask_sql(prompts.GENERATE_TEMPLATE.format(schema=schema, question=question))
    result = db.run_select(sql)
    retries = 0
    while result["error"] and retries < MAX_RETRIES:
        retries += 1
        sql = _ask_sql(prompts.FIX_TEMPLATE.format(schema=schema, sql=sql, error=result["error"]))
        result = db.run_select(sql)
    return GenerateResult(
        sql=sql, columns=result["columns"], rows=result["rows"],
        error=result["error"], retries=retries,
    )


def fix(sql: str, error: str | None) -> FixResult:
    schema = _schema_text()
    error = error or db.run_select(sql)["error"] or "The query does not answer the question."
    fixed = _ask_sql(prompts.FIX_TEMPLATE.format(schema=schema, sql=sql, error=error))
    result = db.run_select(fixed)
    return FixResult(sql=fixed, columns=result["columns"], rows=result["rows"], error=result["error"])


def explain(sql: str) -> ExplainResult:
    return ExplainResult(explanation=llm.complete(prompts.EXPLAIN_TEMPLATE.format(sql=sql)).strip())