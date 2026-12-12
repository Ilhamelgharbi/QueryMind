"""Download WikiSQL and write schema-aware JSONL files for fine-tuning."""
import argparse
import json
from pathlib import Path
from typing import Any

from app import prompts

_AGGREGATIONS = ("", "MAX", "MIN", "COUNT", "SUM", "AVG")
_OPERATORS = ("=", ">", "<", "LIKE")


def _quote_identifier(identifier: str) -> str:
    return '"' + identifier.replace('"', '""') + '"'


def _quote_value(value: Any) -> str:
    return "'" + str(value).replace("'", "''") + "'"


def _conditions(conditions: Any) -> list[tuple[int, int, Any]]:
    if isinstance(conditions, dict):
        indexes = conditions.get("column_index", [])
        operators = conditions.get("operator_index", [])
        values = conditions.get("condition", [])
        return list(zip(indexes, operators, values))
    return [tuple(condition) for condition in conditions]


def row_to_example(row: dict[str, Any]) -> dict[str, str]:
    headers = row["header"]
    table_name = row.get("name") or "table"
    selected_index = int(row["sel"])
    aggregation_index = int(row["agg"])
    if not 0 <= selected_index < len(headers):
        raise ValueError(f"Selected column index is invalid: {selected_index}")
    if not 0 <= aggregation_index < len(_AGGREGATIONS):
        raise ValueError(f"Aggregation index is invalid: {aggregation_index}")

    selected_column = _quote_identifier(headers[selected_index])
    aggregation = _AGGREGATIONS[aggregation_index]
    selection = (
        f"{aggregation}({selected_column})" if aggregation else selected_column
    )
    sql = f"SELECT {selection} FROM {_quote_identifier(table_name)}"

    where_parts = []
    for column_index, operator_index, value in _conditions(row["conds"]):
        column_index = int(column_index)
        operator_index = int(operator_index)
        if not 0 <= column_index < len(headers):
            raise ValueError(f"Condition column index is invalid: {column_index}")
        if not 0 <= operator_index < len(_OPERATORS):
            raise ValueError(f"Condition operator index is invalid: {operator_index}")

        operator = _OPERATORS[operator_index]
        if operator == "LIKE":
            value = f"%{value}%"
        where_parts.append(
            f"{_quote_identifier(headers[column_index])} "
            f"{operator} {_quote_value(value)}"
        )
    if where_parts:
        sql += " WHERE " + " AND ".join(where_parts)

    schema = f"{table_name}({', '.join(headers)})"
    return {
        "question": str(row["question"]),
        "schema": schema,
        "sql": sql + ";",
    }


def _write_split(rows, output_path: Path, limit: int) -> int:
    rows = rows.shuffle(seed=42)
    if limit > 0:
        rows = rows.select(range(min(limit, len(rows))))

    count = 0
    with output_path.open("w", encoding="utf-8") as output:
        for row in rows:
            example = row_to_example(row)
            output.write(json.dumps(example, ensure_ascii=False) + "\n")
            count += 1
    return count


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("data/wikisql"))
    parser.add_argument("--max-train", type=int, default=2000)
    parser.add_argument("--max-validation", type=int, default=200)
    args = parser.parse_args()
    if args.max_train < 0 or args.max_validation < 0:
        parser.error("sample limits must be zero (all rows) or a positive integer")

    try:
        from datasets import load_dataset
    except ImportError as exc:
        raise RuntimeError(
            "Install the ML dependencies with "
            "`python -m pip install -r requirements-ml.txt`."
        ) from exc

    dataset = load_dataset("Salesforce/wikisql", trust_remote_code=True)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    train_count = _write_split(
        dataset["train"], args.output_dir / "train.jsonl", args.max_train
    )
    validation_split = "validation" if "validation" in dataset else "dev"
    validation_count = _write_split(
        dataset[validation_split],
        args.output_dir / "validation.jsonl",
        args.max_validation,
    )
    print(
        f"Prepared {train_count} training and {validation_count} validation examples "
        f"in {args.output_dir}"
    )


if __name__ == "__main__":
    main()
