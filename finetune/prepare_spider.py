"""Build the training file from the official Spider download.

    python -m finetune.prepare_spider --spider-dir data/spider

Spider's own `chinook_1` database is excluded by default, so the Chinook demo
and its 40-question eval stay unseen by the model.
"""
import argparse
import json
from pathlib import Path

from finetune.common import build_prompt, schema_text, spider_schema


def build_examples(tables_json: list[dict], train_json: list[dict], exclude_dbs: set[str]):
    schemas = {entry["db_id"]: schema_text(spider_schema(entry)) for entry in tables_json}
    examples, removed = [], 0
    for item in train_json:
        if item["db_id"] in exclude_dbs:
            removed += 1
            continue
        examples.append(
            {
                "db_id": item["db_id"],
                "prompt": build_prompt(schemas[item["db_id"]], item["question"]),
                "completion": item["query"].strip().rstrip(";"),
            }
        )
    return examples, removed


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--spider-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path("finetune/data/train.jsonl"))
    parser.add_argument("--exclude-db", action="append", default=["chinook_1"])
    args = parser.parse_args()

    tables = json.loads((args.spider_dir / "tables.json").read_text(encoding="utf-8"))
    train = json.loads((args.spider_dir / "train_spider.json").read_text(encoding="utf-8"))
    dev = json.loads((args.spider_dir / "dev.json").read_text(encoding="utf-8"))

    examples, removed = build_examples(tables, train, set(args.exclude_db))
    leaked = {item["db_id"] for item in dev} & {example["db_id"] for example in examples}
    if leaked:
        raise ValueError(f"Dev databases also appear in training: {sorted(leaked)}")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8") as out:
        for example in examples:
            out.write(json.dumps(example, ensure_ascii=False) + "\n")
    print(f"Wrote {len(examples)} examples to {args.output}")
    print(f"Excluded {removed} examples from {sorted(set(args.exclude_db))}")
    print("No overlap between training and dev databases.")


if __name__ == "__main__":
    main()
