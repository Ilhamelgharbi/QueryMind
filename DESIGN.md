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
- API-backed generation is the default; LoRA fine-tuning is an optional local SQL-generation provider.
- `/fix` and `/explain` use the configured API provider and require its API key.
- Docker currently packages the API-backed app, not local model weights or fine-tuning dependencies.

## 3. Decisions already made

| Topic | Decision |
|---|---|
| Demo database | **Chinook (SQLite)**, file at `data/demo.db` |
| LLM | Groq or Gemini API; optional Qwen LoRA adapter for local SQL generation |
| Backend | FastAPI |
| Frontend | Streamlit chat UI |
| App evaluation | Execution accuracy on 40 hand-written Chinook questions |
| Fine-tuning evaluation | Base-versus-LoRA execution accuracy on Spider dev and Chinook |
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
  |- llm.py      API client or local LoRA inference
  |- engine.py   generate / fix / explain + retry loop
     |
SQLite (Chinook)

App evaluation: eval/evaluate.py runs eval_set.json through engine.generate
Fine-tuning: finetune/prepare_spider.py -> train.py -> evaluate.py
```

## 5. Contracts

### 5.1 Python interfaces

```python
llm.complete(prompt: str, provider: str | None = None) -> str

db.get_schema() -> dict[str, list[str]]
    # {"Customer": ["CustomerId", "FirstName", ...], ...}

db.run_select(sql: str) -> dict
    # {"columns": [...], "rows": [[...]], "error": str | None}

engine.generate(question: str, provider: str | None = None) -> GenerateResult
engine.fix(sql: str, error: str | None) -> FixResult
engine.explain(sql: str) -> ExplainResult
```

`GenerateResult`, `FixResult` and `ExplainResult` are Pydantic models defined in `app/models.py`. That file is the **single source of truth** for every JSON shape in 5.2: the engine returns these models and the API passes them through unchanged. FastAPI's `/docs` then documents the contract automatically.

All application settings (DB path, row cap, timeout, retries, provider, base model, adapter path, and generation limit) live in `app/config.py`.

### 5.2 API (JSON)

**GET `/health`**
```json
{ "status": "ok" }
```

**GET `/schema`**
```json
{ "tables": { "Customer": ["CustomerId", "FirstName", "Country"], "Invoice": ["InvoiceId", "Total"] } }
```

**POST `/generate`**
```json
// request
{ "question": "Which 5 customers spent the most?", "provider": "local" }
// response
{
  "sql": "SELECT ... LIMIT 5;",
  "columns": ["Name", "Total"],
  "rows": [["Helena", 49.62], ["Richard", 45.62]],
  "error": null,
  "retries": 0
}
```
`provider` is optional; it can select `local` or `api` for a single request. Without it, `GENERATE_PROVIDER` determines the default.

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
- Local generation uses the Spider LoRA adapter; only `/generate` supports the local provider.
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
|  |- streamlit_app.py  # chat UI
|- eval/
|  |- eval_set.json     # Chinook app benchmark
|  |- evaluate.py       # runs app-level evaluation
|- finetune/
|  |- common.py
|  |- prepare_spider.py
|  |- train.py
|  |- evaluate.py       # base-versus-adapter benchmark
|  |- data/             # downloaded/generated locally; git-ignored
|  |- models/           # local adapters/checkpoints; git-ignored
|  |- results/          # base.json and tuned.json summaries
|- data/
|  |- demo.db           # Chinook
|- tests/
|  |- test_db.py
|  |- test_engine.py
|  |- test_api.py
|  |- test_finetune.py
|  |- test_local_backend.py
|- Dockerfile, docker-compose.yml   # (C)
|- requirements.txt, pyproject.toml, .env.example, .gitignore
|- DESIGN.md, TASKS.md, CONTRIBUTING.md, README.md
```

Downloaded datasets and model weights are excluded from Git and Docker build contexts. The saved base/tuned evaluation JSON summaries are retained because the UI and documentation display their metrics.

## 7. Current implementation

- V1 API-backed SQL assistant, chat UI, Chinook evaluation, and Docker setup are present.
- V2 Spider preparation, LoRA training, evaluation, and optional local `/generate` are implemented.
- Current saved results are in `finetune/results/`; the app-level API evaluation is in `eval/results.md`.

## 8. Follow-up priorities

1. Add an opt-in real-weight model smoke test, separate from fast unit tests.
2. Measure and improve CPU inference speed while checking evaluation quality.
3. Decide whether local inference should be supported in Docker.

## 9. Out of scope

- Authentication, multi-user support, write queries (INSERT/UPDATE/DELETE).
- Support for databases other than Chinook.
