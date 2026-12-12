import pytest

from app import config, llm
from training.prepare_wikisql import row_to_example
from training.train import _normalized_sql, read_jsonl


def test_wikisql_row_becomes_schema_aware_sql():
    example = row_to_example(
        {
            "question": "How many people are from France?",
            "header": ["Name", "Country"],
            "name": "table_42",
            "sel": 0,
            "agg": 3,
            "conds": {
                "column_index": [1],
                "operator_index": [0],
                "condition": ["France"],
            },
        }
    )

    assert example == {
        "question": "How many people are from France?",
        "schema": "table_42(Name, Country)",
        "sql": 'SELECT COUNT("Name") FROM "table_42" WHERE "Country" = \'France\';',
    }


def test_read_jsonl_rejects_missing_training_fields(tmp_path):
    path = tmp_path / "bad.jsonl"
    path.write_text('{"question":"How many?"}\n', encoding="utf-8")

    with pytest.raises(ValueError, match="'schema'"):
        read_jsonl(path)


def test_sql_normalization_preserves_case_sensitive_literals():
    assert _normalized_sql(" SELECT  name FROM Track; ") == "select name from track"
    assert _normalized_sql("SELECT name FROM Track WHERE city = 'France'") != (
        _normalized_sql("SELECT name FROM Track WHERE city = 'france'")
    )


def test_local_inference_explains_missing_adapter(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "LLM_BACKEND", "local")
    monkeypatch.setattr(config, "MODEL_ADAPTER_PATH", tmp_path / "missing")

    with pytest.raises(FileNotFoundError, match="training.train"):
        llm.complete("Generate SQL")
