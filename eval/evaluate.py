"""Run eval_set.json through engine.generate, compare result sets, print accuracy. (Owner: B)"""
import argparse
from collections import Counter
from dataclasses import dataclass
import json
from pathlib import Path
import sqlite3
import sys
import time
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

DEFAULT_EVAL_SET = ROOT_DIR / "eval" / "eval_set.json"
DEFAULT_DB_PATH = ROOT_DIR / "data" / "demo.db"
DEFAULT_ROW_CAP = 100
DIFFICULTIES = ("easy", "medium", "hard")


@dataclass
class CaseOutcome:
    item_id: int
    difficulty: str
    question: str
    gold_sql: str
    pred_sql: str
    passed: bool
    retries: int = 0
    error: str | None = None


def normalize_value(value: Any) -> Any:
    """Normalize scalar values so int/float representation differences match."""
    if value is None or isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        as_float = float(value)
        if as_float.is_integer():
            return int(as_float)
        return round(as_float, 4)
    return value


def normalize_rows(rows: list[list[Any]] | list[tuple[Any, ...]]) -> list[tuple[Any, ...]]:
    """Normalize a result table into a list of comparable row tuples."""
    return [tuple(normalize_value(cell) for cell in row) for row in rows]


def results_match(
    pred_rows: list[list[Any]] | list[tuple[Any, ...]],
    gold_rows: list[list[Any]] | list[tuple[Any, ...]],
    ordered: bool = False,
) -> bool:
    """Return True if predicted and gold result sets are equivalent."""
    norm_pred = normalize_rows(pred_rows)
    norm_gold = normalize_rows(gold_rows)
    if ordered:
        return norm_pred == norm_gold
    return Counter(norm_pred) == Counter(norm_gold)


def run_gold_sql(
    sql: str, db_path: Path = DEFAULT_DB_PATH, row_cap: int = DEFAULT_ROW_CAP
) -> list[tuple[Any, ...]]:
    """Execute a gold SELECT query read-only against SQLite."""
    uri = f"file:{db_path.resolve()}?mode=ro"
    with sqlite3.connect(uri, uri=True) as conn:
        rows = conn.execute(sql).fetchmany(row_cap)
    return rows


def load_eval_set(path: Path = DEFAULT_EVAL_SET) -> list[dict[str, Any]]:
    """Load evaluation cases from JSON."""
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def validate_gold_set(
    eval_path: Path = DEFAULT_EVAL_SET, db_path: Path = DEFAULT_DB_PATH
) -> int:
    """Verify every gold_sql in eval_set.json executes cleanly and returns 1..100 rows."""
    items = load_eval_set(eval_path)
    failures = 0
    for item in items:
        try:
            rows = run_gold_sql(item["gold_sql"], db_path=db_path)
            if not rows:
                failures += 1
                print(f"[EMPTY] #{item['id']}: {item['question']}")
        except sqlite3.Error as exc:
            failures += 1
            print(f"[SQL ERROR] #{item['id']}: {exc}")
    print(f"Validated {len(items)} gold queries: {len(items) - failures}/{len(items)} OK.")
    return 1 if failures else 0


def _generate_with_rate_limit_retry(
    engine_mod: Any, question: str, max_rate_limit_retries: int = 2
) -> Any:
    """Call engine.generate, waiting and retrying if the LLM API returns HTTP 429."""
    for attempt in range(max_rate_limit_retries + 1):
        try:
            return engine_mod.generate(question)
        except RuntimeError as exc:
            if "(429)" in str(exc) and attempt < max_rate_limit_retries:
                print("    [rate-limit 429] Waiting 50s before retrying...", flush=True)
                time.sleep(50)
                continue
            raise


def evaluate(
    eval_path: Path = DEFAULT_EVAL_SET,
    db_path: Path = DEFAULT_DB_PATH,
    delay: float = 0.0,
) -> list[CaseOutcome]:
    """Run all eval questions through app.engine.generate and compare result sets."""
    from app import config, engine

    items = load_eval_set(eval_path)
    outcomes: list[CaseOutcome] = []

    for idx, item in enumerate(items, start=1):
        if idx > 1 and delay > 0:
            time.sleep(delay)

        item_id = int(item["id"])
        difficulty = str(item["difficulty"]).lower()
        question = str(item["question"])
        gold_sql = str(item["gold_sql"])

        gold_rows = run_gold_sql(
            gold_sql, db_path=db_path, row_cap=config.ROW_CAP
        )
        result = _generate_with_rate_limit_retry(engine, question)

        if result.error:
            outcome = CaseOutcome(
                item_id=item_id,
                difficulty=difficulty,
                question=question,
                gold_sql=gold_sql,
                pred_sql=result.sql,
                passed=False,
                retries=result.retries,
                error=result.error,
            )
            outcomes.append(outcome)
            print(f"[{idx:02d}/{len(items)}] FAIL [{difficulty}] #{item_id}: {result.error}", flush=True)
            continue

        ordered = "ORDER BY" in gold_sql.upper()
        matched = results_match(result.rows, gold_rows, ordered=ordered)
        outcome = CaseOutcome(
            item_id=item_id,
            difficulty=difficulty,
            question=question,
            gold_sql=gold_sql,
            pred_sql=result.sql,
            passed=matched,
            retries=result.retries,
            error=None if matched else "Result set mismatch",
        )
        outcomes.append(outcome)
        status = "PASS" if matched else "FAIL"
        print(f"[{idx:02d}/{len(items)}] {status} [{difficulty}] #{item_id} (retries={result.retries})", flush=True)

    return outcomes


def print_report(outcomes: list[CaseOutcome]) -> None:
    """Print accuracy by difficulty, overall accuracy, and failed cases."""
    print("\n=== QueryMind Evaluation Results ===")
    print(f"{'Difficulty':<12} {'Passed':>8} {'Total':>8} {'Accuracy':>10}")
    print("-" * 42)

    for diff in DIFFICULTIES:
        group = [o for o in outcomes if o.difficulty == diff]
        if not group:
            continue
        passed = sum(1 for o in group if o.passed)
        acc = (passed / len(group)) * 100
        print(f"{diff:<12} {passed:>8} {len(group):>8} {acc:>9.1f}%")

    total = len(outcomes)
    total_passed = sum(1 for o in outcomes if o.passed)
    overall_acc = (total_passed / total * 100) if total else 0.0
    print("-" * 42)
    print(f"{'Overall':<12} {total_passed:>8} {total:>8} {overall_acc:>9.1f}%")

    failures = [o for o in outcomes if not o.passed]
    if failures:
        print(f"\nFailed cases ({len(failures)}):")
        for f in failures:
            print(f"  #{f.item_id} [{f.difficulty}] {f.question}")
            print(f"    Reason:   {f.error}")
            print(f"    Pred SQL: {f.pred_sql}")
            print(f"    Gold SQL: {f.gold_sql}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate QueryMind SQL generation.")
    parser.add_argument(
        "--eval-set",
        type=Path,
        default=DEFAULT_EVAL_SET,
        help="Path to evaluation JSON file.",
    )
    parser.add_argument(
        "--validate-gold",
        action="store_true",
        help="Only validate gold_sql queries against data/demo.db without calling engine.generate.",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=0.0,
        help="Seconds to pause between questions (useful for free-tier RPM limits).",
    )
    args = parser.parse_args()

    if args.validate_gold:
        return validate_gold_set(eval_path=args.eval_set)

    try:
        outcomes = evaluate(eval_path=args.eval_set, delay=args.delay)
    except NotImplementedError:
        print(
            "Evaluation blocked: app/engine.py (generate) or app/db.py is not implemented yet.",
            file=sys.stderr,
        )
        return 1

    print_report(outcomes)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
