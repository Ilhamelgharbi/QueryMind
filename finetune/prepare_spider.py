"""Build the training file from the official Spider download.

    python -m finetune.prepare_spider --spider-dir data/spider

Spider's own `chinook_1` database is excluded by default, so the Chinook demo
and its 40-question eval stay unseen by the model.

With --val-dbs N, N whole databases are held out of training and written to
val.jsonl. Validation loss on them measures how well the model handles schemas
it has never seen (this is what early stopping and "best checkpoint" use).
"""
import argparse
import json
import random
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


def split_by_db(examples: list[dict], n_val_dbs: int, seed: int = 42):
    """Hold out whole databases for validation. Returns (train, validation)."""
    if n_val_dbs <= 0:
        return examples, []
    databases = sorted({example["db_id"] for example in examples})
    if n_val_dbs >= len(databases):
        raise ValueError(f"--val-dbs {n_val_dbs} must be smaller than the {len(databases)} training databases")
    random.Random(seed).shuffle(databases)
    held_out = set(databases[:n_val_dbs])
    train = [example for example in examples if example["db_id"] not in held_out]
    validation = [example for example in examples if example["db_id"] in held_out]
    return train, validation


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as out:
        for row in rows:
            out.write(json.dumps(row, ensure_ascii=False) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--spider-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path("finetune/data/train.jsonl"))
    parser.add_argument("--exclude-db", action="append", default=["chinook_1"])
    parser.add_argument("--val-dbs", type=int, default=0, help="databases held out for validation (0 = none)")
    parser.add_argument("--val-output", type=Path, help="default: val.jsonl next to --output")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    val_output = args.val_output or args.output.parent / "val.jsonl"

    tables = json.loads((args.spider_dir / "tables.json").read_text(encoding="utf-8"))
    train = json.loads((args.spider_dir / "train_spider.json").read_text(encoding="utf-8"))
    dev = json.loads((args.spider_dir / "dev.json").read_text(encoding="utf-8"))

    examples, removed = build_examples(tables, train, set(args.exclude_db))
    leaked = {item["db_id"] for item in dev} & {example["db_id"] for example in examples}
    if leaked:
        raise ValueError(f"Dev databases also appear in training: {sorted(leaked)}")

    train_rows, val_rows = split_by_db(examples, args.val_dbs, args.seed)
    write_jsonl(args.output, train_rows)
    if val_rows:
        write_jsonl(val_output, val_rows)
    else:
        val_output.unlink(missing_ok=True)  # never leave a stale validation file behind
    print(f"Wrote {len(train_rows)} training examples to {args.output}")
    if val_rows:
        held = sorted({row["db_id"] for row in val_rows})
        print(f"Wrote {len(val_rows)} validation examples from {len(held)} held-out databases to {val_output}")
    print(f"Excluded {removed} examples from {sorted(set(args.exclude_db))}")
    print("No overlap between training and dev databases.")


if __name__ == "__main__":
    main()
