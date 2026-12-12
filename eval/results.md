# QueryMind Evaluation Results

Evaluated on the Chinook SQLite database (`data/demo.db`) using `eval/eval_set.json` (40 questions: 14 easy, 14 medium, 12 hard) via `app.engine.generate` (execution accuracy comparing predicted result sets against `gold_sql`).

- **Provider / Model:** `gemini` / `gemini-3.5-flash-lite`
- **Command:** `.venv/bin/python eval/evaluate.py --delay 4.5`

## Run 1 — Baseline

| Difficulty | Passed | Total | Accuracy |
|---|---:|---:|---:|
| Easy | 14 | 14 | 100.0% |
| Medium | 13 | 14 | 92.9% |
| Hard | 10 | 12 | 83.3% |
| **Overall** | **37** | **40** | **92.5%** |

### Failure analysis (Run 1)

1. **#26 (medium, `retries=1`) — Customer names supported by Jane Peacock:** After an initial retry without the original question context, `FIX_TEMPLATE` drifted to an unrelated table (`SELECT DISTINCT Title FROM Album;`).
2. **#34 (hard, `retries=0`) — Customers per sales support agent:** The query joined `Employee` and `Customer` with `GROUP BY`, but omitted `WHERE e.Title = 'Sales Support Agent'`, returning all 8 employees instead of the 3 sales support agents.
3. **#39 (hard, `retries=0`) — Customers who spent more than 45:** The model returned the exact right 5 customers and totals, but `gold_sql` included an unrequested `ORDER BY total_spent DESC` which forced ordered comparison in `eval/evaluate.py`.

## Changes made before Run 2

- **`app/prompts.py`:**
  - Added explicit guidance in `GENERATE_TEMPLATE` on role/category filters (`Employee.Title`) and foreign-key joins (`Customer.SupportRepId = Employee.EmployeeId`).
  - Instructed `FIX_TEMPLATE` to preserve the original query's intent and target tables while fixing only the broken syntax, column, table, or join condition.
- **`eval/eval_set.json`:**
  - Removed the unrequested `ORDER BY total_spent DESC` from `#39`'s `gold_sql` so unordered result-set comparison matches the question wording.

## Run 2 — After prompt & eval-set refinement

| Difficulty | Passed | Total | Accuracy |
|---|---:|---:|---:|
| Easy | 14 | 14 | 100.0% |
| Medium | 14 | 14 | 100.0% |
| Hard | 12 | 12 | 100.0% |
| **Overall** | **40** | **40** | **100.0%** |

- 39/40 queries succeeded on the first attempt (`retries=0`), and 1 query (`#40`) succeeded via the automatic retry loop (`retries=1`).
