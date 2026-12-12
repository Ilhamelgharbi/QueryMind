"""Prompt templates, schema injected. One SQL statement, no fences. (Owner: B only)"""

GENERATE_TEMPLATE = (
    "Task: Generate one valid SQLite SELECT query for the question. "
    "Use only the tables and columns in the schema. Return SQL only.\n"
    "Question: {question}\n"
    "Schema: {schema}\n"
    "SQL:"
)
FIX_TEMPLATE = (
    "Task: Correct the SQLite query using only the schema. Return SQL only.\n"
    "Schema: {schema}\n"
    "Query: {sql}\n"
    "Error: {error}\n"
    "Corrected SQL:"
)
EXPLAIN_TEMPLATE = (
    "Task: Explain this SQL query in plain language. Return only the explanation.\n"
    "SQL: {sql}\n"
    "Explanation:"
)
