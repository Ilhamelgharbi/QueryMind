"""Run eval_set.json through engine.generate, compare result sets, print accuracy. (Owner: B)"""
import json
from collections import Counter, defaultdict
from pathlib import Path

from app import db, engine


def _same_rows(left: list[list], right: list[list]) -> bool:
    def encode(rows):
        return Counter(
            json.dumps(row, sort_keys=True, default=str) for row in rows
        )

    return encode(left) == encode(right)


def evaluate(cases: list[dict]) -> dict[str, tuple[int, int]]:
    scores: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for case in cases:
        expected = db.run_select(case["gold_sql"])
        if expected["error"]:
            raise ValueError(
                f"Invalid gold SQL for case {case.get('id')}: {expected['error']}"
            )

        result = engine.generate(case["question"])
        correct = not result.error and _same_rows(result.rows, expected["rows"])
        difficulty = case.get("difficulty", "unspecified")
        scores[difficulty][0] += int(correct)
        scores[difficulty][1] += 1
    return {difficulty: tuple(counts) for difficulty, counts in scores.items()}


def main() -> None:
    eval_path = Path(__file__).with_name("eval_set.json")
    with eval_path.open(encoding="utf-8") as source:
        cases = json.load(source)
    if not cases:
        raise ValueError(f"No evaluation examples found in {eval_path}")

    scores = evaluate(cases)
    total_correct = sum(correct for correct, _ in scores.values())
    total_cases = sum(total for _, total in scores.values())
    print(
        f"Execution accuracy: {total_correct}/{total_cases} "
        f"({total_correct / total_cases:.1%})"
    )
    for difficulty, (correct, total) in sorted(scores.items()):
        print(f"{difficulty}: {correct}/{total} ({correct / total:.1%})")


if __name__ == "__main__":
    main()
