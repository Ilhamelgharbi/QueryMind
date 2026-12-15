"""Pure helpers for routing chat input to QueryMind API actions."""

import re


_SQL_START = re.compile(r"^\s*(select|with)\b", re.IGNORECASE)


def is_sql_input(text: str) -> bool:
    """Return whether text starts with a supported SQL query."""
    return bool(_SQL_START.match(text))


def parse_message(text: str) -> dict[str, str | None]:
    """Classify a chat message as generate, fix, or explain."""
    value = text.strip()
    lowered = value.lower()
    command, separator, argument = value.partition(" ")
    if command.lower() == "/fix":
        return {
            "text": value,
            "intent": "fix",
            "sql": argument.strip() if separator else "",
            "error": None,
        }
    if command.lower() == "/explain":
        return {
            "text": value,
            "intent": "explain",
            "sql": argument.strip() if separator else "",
            "error": None,
        }
    if lowered.startswith("/fix\n"):
        return {
            "text": value,
            "intent": "fix",
            "sql": value[4:].strip(),
            "error": None,
        }
    if lowered.startswith("/explain\n"):
        return {
            "text": value,
            "intent": "explain",
            "sql": value[8:].strip(),
            "error": None,
        }
    if is_sql_input(value):
        return {"text": value, "intent": "explain", "sql": value, "error": None}
    return {"text": value, "intent": "generate", "sql": "", "error": None}


def build_api_request(job: dict) -> tuple[str, dict[str, str | None]]:
    """Build the endpoint and JSON body for a classified chat action."""
    intent = job.get("intent")
    if intent == "generate":
        return "/generate", {"question": job["text"]}
    if intent == "fix":
        return "/fix", {"sql": job["sql"], "error": job.get("error")}
    if intent == "explain":
        return "/explain", {"sql": job["sql"]}
    raise ValueError(f"Unsupported chat intent: {intent!r}")
