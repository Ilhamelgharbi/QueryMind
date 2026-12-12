"""Prompt templates, schema injected. One SQL statement, no fences. (Owner: B only)"""
import re

GENERATE_TEMPLATE = """You are an expert SQLite assistant. Given the database schema below, write a single valid SQLite SELECT query that answers the user's question.

Rules:
- Output ONLY the SQL query.
- Write exactly ONE SELECT statement (read-only; never use INSERT, UPDATE, DELETE, DROP, or multiple statements).
- Do NOT wrap the query in markdown code fences (no ``` or ```sql).
- Do NOT include explanations, comments, or extra text before or after the SQL.
- Use only the exact table and column names from the schema below.
- Pay careful attention to role/category filters mentioned in the question (for example, filtering Employee.Title when asked about a specific job role such as sales support agent) and foreign-key relationships (such as Customer.SupportRepId = Employee.EmployeeId).
- Use valid SQLite syntax (e.g., strftime('%Y', col) for dates, LIMIT for top-N, || for string concatenation).

Database schema:
{schema}

Question: {question}
SQL:"""

FIX_TEMPLATE = """You are an expert SQLite debugger. Fix the broken SQLite SELECT query below using the provided database schema and error message.

Rules:
- Output ONLY the corrected SQL query.
- Write exactly ONE SELECT statement (read-only; never use INSERT, UPDATE, DELETE, DROP, or multiple statements).
- Do NOT wrap the query in markdown code fences (no ``` or ```sql).
- Do NOT include explanations, comments, or extra text before or after the SQL.
- Use only the exact table and column names from the schema below.
- Preserve the original query's intent and target tables; fix only the broken syntax, column, table, or join condition.

Database schema:
{schema}

Broken SQL:
{sql}

Error:
{error}

Corrected SQL:"""

EXPLAIN_TEMPLATE = """You are a helpful SQL assistant. Explain the following SQLite query in clear, concise plain English for a non-technical user.

Describe what data it retrieves, any filtering conditions, joins, groupings, sorting, or limits in 1 to 3 short sentences. Do not output SQL code fences.

SQL:
{sql}

Explanation:"""

_FENCE_RE = re.compile(r"^```(?:sql|sqlite)?\s*\n?(.*?)\n?```$", re.IGNORECASE | re.DOTALL)
_PREFIX_RE = re.compile(r"^(?:sql|query|corrected sql)\s*:\s*", re.IGNORECASE)


def format_schema(schema: dict[str, list[str]] | str) -> str:
    """Format a {table: [columns]} schema mapping into readable prompt text."""
    if isinstance(schema, str):
        return schema.strip()
    lines = [
        f"- {table}({', '.join(columns)})"
        for table, columns in sorted(schema.items())
    ]
    return "\n".join(lines)


def clean_sql(raw: str) -> str:
    """Strip accidental markdown fences or label prefixes from LLM SQL output."""
    text = raw.strip()
    fenced = _FENCE_RE.match(text)
    if fenced:
        text = fenced.group(1).strip()
    else:
        # Handle partially wrapped code fences if the model omitted a closing/opening fence
        text = re.sub(r"^```(?:sql|sqlite)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)
    text = _PREFIX_RE.sub("", text.strip()).strip()
    return text


def build_generate_prompt(schema: dict[str, list[str]] | str, question: str) -> str:
    """Build the SQL generation prompt with the database schema injected."""
    return GENERATE_TEMPLATE.format(
        schema=format_schema(schema),
        question=question.strip(),
    )


def build_fix_prompt(
    schema: dict[str, list[str]] | str, sql: str, error: str | None = None
) -> str:
    """Build the SQL fix prompt with schema, broken SQL, and optional error."""
    error_text = (error or "").strip() or "No error message provided."
    return FIX_TEMPLATE.format(
        schema=format_schema(schema),
        sql=sql.strip(),
        error=error_text,
    )


def build_explain_prompt(sql: str) -> str:
    """Build the plain-English SQL explanation prompt."""
    return EXPLAIN_TEMPLATE.format(sql=sql.strip())
