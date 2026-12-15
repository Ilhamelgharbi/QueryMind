# QueryMind: Design Document

> Single source of truth for the team. If code and this file disagree, fix one of them the same day.

## 1. What we are building

QueryMind is an SQL assistant on top of a demo database. It does three things:

1. **Generate**: natural-language question to SQL, runs it, returns the result.
2. **Fix**: takes a broken SQL query (and its error) and returns a corrected one.
3. **Explain**: takes an SQL query and explains it in plain language.

Bonus: `/generate` self-corrects. If the first SQL fails, the error is sent back to the model for up to 2 retries.

## 2. Constraints

- Free tools only (Groq or Gemini free tier, Colab, SQLite, Streamlit).
- Simple, clean code with clear separation of concerns.
- Works end to end by the end of the weekend.
- CV-ready: measured accuracy, Dockerized API, clean README.
- Fine-tuning (LoRA) is **optional**. The base version uses a free LLM API.

## 3. Decisions already made

| Topic | Decision |
|---|---|
| Demo database | **Chinook (SQLite)**, file at `data/demo.db` |
| LLM | Free API (Groq or Gemini), behind `llm.complete()` so it can be swapped |
| Backend | FastAPI |
| Frontend | Streamlit |
| Evaluation | Execution accuracy on 30 to 50 hand-written Chinook questions |
| Packaging | Docker + docker-compose |
| Git workflow | Simplified GitFlow: `main`, `develop`, `feature/*` (see `CONTRIBUTING.md`) |

## 4. Architecture

```
Streamlit UI
     |
FastAPI backend
  |- POST /generate
  |- POST /fix
  |- POST /explain
  |- GET  /schema
  |- GET  /health
     |
Core engine
  |- config.py   all settings in one place (paths, limits, model)
  |- models.py   Pydantic contracts (source of truth)
  |- db.py       schema loader + safe read-only executor
  |- prompts.py  prompt templates (schema injected)
  |- llm.py      LLM client
  |- engine.py   generate / fix / explain + retry loop
     |
SQLite (Chinook)

Evaluation: eval/evaluate.py runs eval_set.json through engine.generate
```

## 5. Contracts

### 5.1 Python interfaces

```python
llm.complete(prompt: str) -> str

db.get_schema() -> dict[str, list[str]]
    # {"Customer": ["CustomerId", "FirstName", ...], ...}

db.run_select(sql: str) -> dict
    # {"columns": [...], "rows": [[...]], "error": str | None}

engine.generate(question: str) -> GenerateResult
engine.fix(sql: str, error: str | None) -> FixResult
engine.explain(sql: str) -> ExplainResult
```

`GenerateResult`, `FixResult` and `ExplainResult` are Pydantic models defined in `app/models.py`. That file is the **single source of truth** for every JSON shape in 5.2: the engine returns these models and the API passes them through unchanged. FastAPI's `/docs` then documents the contract automatically.

All settings (DB path, row cap, timeout, max retries, model name) live in `app/config.py`. No magic numbers elsewhere.

### 5.2 API (JSON)

**GET `/health`**
```json
{ "status": "ok", "provider": "groq", "model": "openai/gpt-oss-20b" }
```
Returns the configured LLM provider and model name for UI status display. It never returns the API key.

**GET `/schema`**
```json
{ "tables": { "Customer": ["CustomerId", "FirstName", "Country"], "Invoice": ["InvoiceId", "Total"] } }
```

**POST `/generate`**
```json
// request
{ "question": "Which 5 customers spent the most?" }
// response
{
  "sql": "SELECT ... LIMIT 5;",
  "columns": ["Name", "Total"],
  "rows": [["Helena", 49.62], ["Richard", 45.62]],
  "error": null,
  "retries": 0
}
```

**POST `/fix`**
```json
// request
{ "sql": "SELEC * FROM Customer", "error": "near \"SELEC\": syntax error" }
// response
{ "sql": "SELECT * FROM Customer;", "columns": ["..."], "rows": [["..."]], "error": null }
```

**POST `/explain`**
```json
// request
{ "sql": "SELECT Country, COUNT(*) FROM Customer GROUP BY Country;" }
// response
{ "explanation": "Counts how many customers there are in each country." }
```

**Error format (all endpoints)**
```json
{ "error": "message", "detail": "optional technical info" }
```

### 5.3 Evaluation set format (`eval/eval_set.json`)

```json
[
  {
    "id": 1,
    "difficulty": "easy",
    "question": "How many customers are from Brazil?",
    "gold_sql": "SELECT COUNT(*) FROM Customer WHERE Country = 'Brazil';"
  }
]
```

Difficulty levels: `easy` (one table), `medium` (join), `hard` (join + group by / subquery).
A prediction counts as correct if its result set equals the gold result set.

### 5.4 Global rules

- SQL returned by the model is **one statement, no markdown fences**.
- Only `SELECT` is allowed. The executor rejects anything else.
- Results capped at 100 rows, with a query timeout.
- Max **2** automatic retries in `/generate`.
- API key lives in `.env` (never committed). Provide `.env.example`.

## 6. Repo structure

```
querymind/
|- app/
|  |- __init__.py
|  |- config.py       # all settings (A)
|  |- models.py       # Pydantic contracts, source of truth (A)
|  |- db.py           # schema loader + safe executor (A)
|  |- engine.py       # generate / fix / explain + retry loop (A)
|  |- api.py          # FastAPI routes (A)
|  |- llm.py          # LLM client (B)
|  |- prompts.py      # prompt templates (B only)
|- ui/
|  |- streamlit_app.py  # (C)
|- eval/
|  |- eval_set.json     # (B)
|  |- evaluate.py       # (B)
|- data/
|  |- demo.db           # Chinook
|- tests/
|  |- test_db.py        # (A)
|  |- test_engine.py    # (A)
|  |- test_api.py       # (C)
|- Dockerfile, docker-compose.yml   # (C)
|- requirements.txt, pyproject.toml, .env.example, .gitignore
|- DESIGN.md, TASKS.md, CONTRIBUTING.md, README.md
```

Rules: one owner per file (the owner edits it, others open a PR or ask). `eval/results.md` is created only once there are real numbers. A `finetune/` folder is created only if fine-tuning is actually started.

## 7. Timeline (weekend)

| When | Goal |
|---|---|
| Sat morning | Repo + branches, contracts agreed, Chinook in `data/`, everyone starts |
| Sat evening | A + B integrated, `/generate` works end to end |
| Sun morning | `/fix`, `/explain`, UI connected, evaluation run |
| Sun afternoon | Docker, README, demo, optional LoRA |

## 8. Priority if time runs short

1. `generate` working end to end
2. Simple UI
3. `fix` and `explain`
4. Evaluation score
5. Docker + README
6. Fine-tuning (only if everything else is done)

## 9. Out of scope

- Authentication, multi-user support, write queries (INSERT/UPDATE/DELETE).
- Support for databases other than Chinook.
