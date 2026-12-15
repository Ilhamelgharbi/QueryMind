"""Unit tests for Streamlit chat routing and API request construction."""

import pytest

from ui.chat_helpers import build_api_request, is_sql_input, parse_message


@pytest.mark.parametrize(
    ("text", "intent", "sql"),
    [
        ("How many customers are from Brazil?", "generate", ""),
        ("  SELECT * FROM Customer;", "explain", "SELECT * FROM Customer;"),
        ("WITH totals AS (SELECT 1) SELECT * FROM totals", "explain",
         "WITH totals AS (SELECT 1) SELECT * FROM totals"),
        ("/FiX  SELEC * FROM Customer", "fix", "SELEC * FROM Customer"),
        ("/explain SELECT * FROM Track", "explain", "SELECT * FROM Track"),
        ("/fix\nSELEC * FROM Track", "fix", "SELEC * FROM Track"),
        ("/explain", "explain", ""),
        ("/fixation should stay a question", "generate", ""),
    ],
)
def test_parse_message_routes_input(text, intent, sql):
    result = parse_message(text)

    assert result["intent"] == intent
    assert result["sql"] == sql


@pytest.mark.parametrize(
    ("job", "expected"),
    [
        (
            {"intent": "generate", "text": "Count customers"},
            ("/generate", {"question": "Count customers"}),
        ),
        (
            {"intent": "fix", "sql": "SELEC 1", "error": "syntax error"},
            ("/fix", {"sql": "SELEC 1", "error": "syntax error"}),
        ),
        (
            {"intent": "explain", "sql": "SELECT 1"},
            ("/explain", {"sql": "SELECT 1"}),
        ),
    ],
)
def test_build_api_request(job, expected):
    assert build_api_request(job) == expected


def test_build_api_request_rejects_unknown_intent():
    with pytest.raises(ValueError, match="Unsupported chat intent"):
        build_api_request({"intent": "unknown"})


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("SELECT 1", True),
        ("  with sample as (select 1) select * from sample", True),
        ("selective question", False),
        ("How many tracks?", False),
    ],
)
def test_is_sql_input(text, expected):
    assert is_sql_input(text) is expected
