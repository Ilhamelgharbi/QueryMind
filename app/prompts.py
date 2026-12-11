"""Prompt templates, schema injected. One SQL statement, no fences. (Owner: B only)"""

GENERATE_TEMPLATE = "TODO {schema} {question}"
FIX_TEMPLATE = "TODO {schema} {sql} {error}"
EXPLAIN_TEMPLATE = "TODO {sql}"
