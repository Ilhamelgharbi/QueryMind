from app.models import GenerateResult
from eval import evaluate as eval_module


def test_evaluate_compares_result_rows_without_requiring_order(monkeypatch):
    monkeypatch.setattr(
        eval_module.db,
        "run_select",
        lambda sql: {"rows": [[1], [2]], "error": None},
    )
    monkeypatch.setattr(
        eval_module.engine,
        "generate",
        lambda question: GenerateResult(sql="SELECT value", rows=[[2], [1]]),
    )

    assert eval_module.evaluate(
        [{"id": 1, "difficulty": "easy", "question": "q", "gold_sql": "SELECT 1"}]
    ) == {"easy": (1, 1)}
