import sqlite3

from finetune.common import (
    build_prompt,
    evaluate_cases,
    extract_sql,
    run_query,
    same_rows,
    schema_text,
    spider_schema,
)
from finetune.prepare_spider import build_examples
from finetune.train import build_example_ids

TABLES = [
    {
        "db_id": "pets",
        "table_names_original": ["Pet", "Owner"],
        "column_names_original": [[-1, "*"], [0, "id"], [0, "name"], [1, "id"], [1, "city"]],
    },
    {
        "db_id": "chinook_1",
        "table_names_original": ["Album"],
        "column_names_original": [[-1, "*"], [0, "Title"]],
    },
]


def test_spider_schema_matches_app_format():
    assert schema_text(spider_schema(TABLES[0])) == "Pet(id, name)\nOwner(id, city)"


def test_build_examples_excludes_chinook():
    train = [
        {"db_id": "pets", "question": "How many pets?", "query": "SELECT count(*) FROM Pet;"},
        {"db_id": "chinook_1", "question": "How many albums?", "query": "SELECT count(*) FROM Album"},
    ]
    examples, removed = build_examples(TABLES, train, {"chinook_1"})
    assert removed == 1
    assert [example["db_id"] for example in examples] == ["pets"]
    assert examples[0]["completion"] == "SELECT count(*) FROM Pet"
    assert examples[0]["prompt"] == build_prompt("Pet(id, name)\nOwner(id, city)", "How many pets?")


def test_prompt_masking_only_trains_on_sql():
    encoded = build_example_ids([1, 2, 3], [4, 5], eos_id=9, max_length=10)
    assert encoded["input_ids"] == [1, 2, 3, 4, 5, 9]
    assert encoded["labels"] == [-100, -100, -100, 4, 5, 9]
    assert build_example_ids([1, 2, 3], [4, 5], eos_id=9, max_length=5) is None


def test_extract_sql_keeps_first_statement():
    assert extract_sql("```sql\nSELECT 1;\n```") == "SELECT 1"
    assert extract_sql(" SELECT a FROM t; SELECT b FROM t") == "SELECT a FROM t"


def test_same_rows_ignores_order():
    assert same_rows([[1], [2]], [[2], [1]])
    assert not same_rows([[1]], [[1], [1]])


def test_execution_accuracy(tmp_path):
    db_path = tmp_path / "t.sqlite"
    with sqlite3.connect(db_path) as conn:
        conn.execute("CREATE TABLE Pet (id INTEGER, name TEXT)")
        conn.executemany("INSERT INTO Pet VALUES (?, ?)", [(1, "Rex"), (2, "Tom")])

    assert run_query(db_path, "")[1] == "Empty query."
    assert run_query(db_path, "DELETE FROM Pet")[1] == "Only SELECT queries are allowed."

    cases = [
        {"question": "q", "gold_sql": "SELECT name FROM Pet", "db_path": db_path, "group": "g"}
        for _ in range(3)
    ]
    summary = evaluate_cases(
        cases, ["SELECT name FROM Pet ORDER BY id DESC", "SELECT nope FROM Pet", "SELECT id FROM Pet"]
    )
    assert summary["total"] == 3
    assert summary["correct"] == 1
    assert summary["valid"] == 2
    assert summary["by_group"] == {"g": (1, 3)}


# ---- fine-tuning improvements: robust SQL extraction, validation split, fair baseline ----
from finetune.common import extract_sql as _extract_sql
from finetune.evaluate import format_prompts, resolve_prompt_format
from finetune.prepare_spider import split_by_db


def test_extract_sql_handles_chatty_base_model_answers():
    assert _extract_sql("Here is the query:\n```sql\nSELECT name FROM Pet;\n```\nHope it helps!") == "SELECT name FROM Pet"
    assert _extract_sql("Sure! SELECT count(*) FROM Pet; That counts pets.") == "SELECT count(*) FROM Pet"
    assert _extract_sql("WITH t AS (SELECT 1) SELECT * FROM t;") == "WITH t AS (SELECT 1) SELECT * FROM t"
    assert _extract_sql("```sql\nSELECT 1") == "SELECT 1"
    assert _extract_sql("") == ""


def test_split_by_db_holds_out_whole_databases():
    examples = [{"db_id": f"db{i % 6}", "prompt": "p", "completion": "c"} for i in range(60)]
    train, validation = split_by_db(examples, 2, seed=1)
    assert len(train) + len(validation) == 60
    assert {e["db_id"] for e in train}.isdisjoint({e["db_id"] for e in validation})
    assert len({e["db_id"] for e in validation}) == 2
    assert split_by_db(examples, 2, seed=1) == (train, validation)  # repeatable
    assert split_by_db(examples, 0) == (examples, [])


def test_baseline_gets_chat_template_and_adapter_gets_training_format():
    assert resolve_prompt_format("none", "auto") == "chat"
    assert resolve_prompt_format("finetune/models/qwen-spider", "auto") == "raw"
    assert resolve_prompt_format("none", "raw") == "raw"

    class FakeTokenizer:
        def apply_chat_template(self, messages, tokenize, add_generation_prompt):
            assert tokenize is False and add_generation_prompt is True
            return f"<user>{messages[0]['content']}</user><assistant>"

    assert format_prompts(FakeTokenizer(), ["q"], "chat") == ["<user>q</user><assistant>"]
    assert format_prompts(FakeTokenizer(), ["q"], "raw") == ["q"]
