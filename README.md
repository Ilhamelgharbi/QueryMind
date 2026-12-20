# 🧠 QueryMind

**An AI assistant for SQL: ask in plain English, fix broken queries, understand any query.**

![Python](https://img.shields.io/badge/python-3.11-blue) ![FastAPI](https://img.shields.io/badge/API-FastAPI-009688) ![Streamlit](https://img.shields.io/badge/UI-Streamlit-FF4B4B) ![Docker](https://img.shields.io/badge/run-docker%20compose-2496ED) ![Tests](https://img.shields.io/badge/tests-pytest-green)

Analysts and junior developers often struggle to write, debug and understand SQL. QueryMind puts three tools in one chat window, on top of the [Chinook](https://github.com/lerocha/chinook-database) demo database:

| Feature | What it does |
|---|---|
| **Generate** | Turns a question into SQL, runs it, and shows the result. If the SQL fails, the error goes back to the model for up to 2 automatic retries. |
| **Fix** | Takes a broken query (and optionally its error) and returns a corrected one. |
| **Explain** | Explains an SQL query in plain language. |

<!-- Add screenshots to docs/ and uncomment:
![Chat demo](docs/demo.png)
-->

---

## Table of contents
1. [Quick start](#quick-start)
2. [Using QueryMind](#using-querymind)
3. [Architecture](#architecture)
4. [API reference](#api-reference)
5. [Safety](#safety)
6. [Evaluation](#evaluation)
7. [Configuration](#configuration)
8. [Tests](#tests)
9. [Project structure](#project-structure)
10. [Limitations](#limitations)
11. [Roadmap](#roadmap)
12. [Team and workflow](#team-and-workflow)

---

## Quick start

You need a free **Gemini** or **Groq** API key.

```bash
git clone https://github.com/Ilhamelgharbi/QueryMind.git
cd QueryMind
```

Create your `.env` file and add the key (it is git-ignored and never committed):

```bash
cp .env.example .env          # Windows PowerShell: copy .env.example .env
```

```env
LLM_PROVIDER=gemini           # gemini | groq
MODEL_NAME=gemini-3.5-flash-lite
LLM_API_KEY=your_key_here
```

### Option A: Docker (recommended)

```bash
docker compose up --build
```

- UI: http://localhost:8501
- API docs (Swagger): http://localhost:8000/docs

### Option B: local Python

```bash
python -m venv .venv
.venv\Scripts\activate         # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

python -m uvicorn app.api:app --reload      # terminal 1: API on :8000
streamlit run ui/streamlit_app.py           # terminal 2: UI on :8501
```

The Chinook database is already included in `data/demo.db`.

---

## Optional: fine-tuned local model

Besides Gemini/Groq, SQL generation can use the Spider-tuned local model. Install `finetune/requirements.txt` into the same virtual environment as the API, place the adapter in `finetune/models/qwen-spider/`, set `GENERATE_PROVIDER=local` in `.env`, then choose the model in the sidebar. `/fix` and `/explain` still use the configured API provider and need an API key. CPU inference can be slow. Setup and evaluation details: [`finetune/README.md`](finetune/README.md).

The standard Docker image is API-backed; it does not include local model weights or the fine-tuning dependencies.

---

## Using QueryMind

Everything happens in one chat. QueryMind decides what you want from what you type:

| You type | What happens |
|---|---|
| `Which 5 customers spent the most?` | **Generate**: shows the SQL and the result table |
| `SELECT Country, COUNT(*) FROM Customer GROUP BY Country;` | **Explain**: plain-language explanation |
| `/fix SELEC * FROM Customer` | **Fix**: corrected SQL and its result |
| `/explain SELECT ...` | **Explain** (explicit) |

Under each answer you also get an **Explain this SQL** button, a **CSV download**, and, when a query fails, a **Try to fix this** button that sends the failing SQL and its error to Fix.

**Example questions**
- How many customers are from Brazil?
- Which genre has the most tracks?
- What is the total revenue per country, highest first?
- Which customers have spent more than 40 in total?

---

## Architecture

```mermaid
flowchart TD
    UI["Streamlit chat UI"] -->|HTTP JSON| API["FastAPI<br/>/generate /fix /explain /schema /health"]
    API --> ENG["engine.py<br/>generate · fix · explain + retry loop"]
    ENG --> PR["prompts.py<br/>templates, schema injected"]
    ENG --> LLM["llm.py<br/>Gemini / Groq / local LoRA"]
    ENG --> DB["db.py<br/>schema loader + read-only executor"]
    DB --> SQL[("SQLite<br/>Chinook")]
    EVAL["eval/evaluate.py"] --> ENG
```

**Generate flow:** question → schema is injected into the prompt → LLM returns one SQL statement → the read-only executor runs it → if it errors, the error is sent back to the model (max 2 retries) → result returned.

Each module has one job and one owner:

| Module | Responsibility |
|---|---|
| `app/config.py` | All settings in one place (paths, row cap, timeout, retries, model) |
| `app/models.py` | Pydantic models: the single source of truth for every JSON shape |
| `app/db.py` | Schema loader and safe read-only SQL executor |
| `app/prompts.py` | Prompt templates for generate, fix and explain |
| `app/llm.py` | LLM client behind one function, `complete(prompt)`, so providers can be swapped |
| `app/engine.py` | Generate, fix and explain logic plus the retry loop |
| `app/api.py` | FastAPI routes and error handling |
| `ui/streamlit_app.py` | Chat interface |
| `eval/` | Evaluation set and runner |

---

## API reference

Interactive docs: `http://localhost:8000/docs`.

| Method | Route | Request | Response |
|---|---|---|---|
| GET | `/health` | none | `{"status": "ok"}` |
| GET | `/schema` | none | `{"tables": {"Customer": ["CustomerId", "..."]}}` |
| POST | `/generate` | `{"question": "..."}` | `{"sql", "columns", "rows", "error", "retries"}` |
| POST | `/fix` | `{"sql": "...", "error": "... or null"}` | `{"sql", "columns", "rows", "error"}` |
| POST | `/explain` | `{"sql": "..."}` | `{"explanation": "..."}` |

Errors on every route use the same shape: `{"error": "message", "detail": "optional"}`.

```bash
curl -X POST http://localhost:8000/generate \
  -H "Content-Type: application/json" \
  -d '{"question": "How many customers are from Brazil?"}'
```

---

## Safety

Model-written SQL is never trusted:

- **SELECT only.** The executor rejects `DROP`, `DELETE`, `UPDATE`, `INSERT` and multiple statements.
- **Read-only connection.** The database is opened in read-only mode as a second layer.
- **Limits.** Results are capped at 100 rows and every query has a timeout.
- **Secrets.** The API key lives in `.env`, which is git-ignored and excluded from the Docker image.

These rules are covered by tests (`tests/test_db.py`).

---

## Evaluation

**Metric:** execution accuracy. A prediction is correct when its result set equals the result set of the hand-written gold SQL.

**Set:** 40 hand-written Chinook questions: 14 easy (one table), 14 medium (joins), 12 hard (joins with grouping or subqueries).
**Model:** `gemini-3.5-flash-lite`. Full details and failure analysis are in [`eval/results.md`](eval/results.md).

| Difficulty | Run 1 (baseline) | Run 2 (after prompt refinement) |
|---|---:|---:|
| Easy | 14/14 (100%) | 14/14 (100%) |
| Medium | 13/14 (92.9%) | 14/14 (100%) |
| Hard | 10/12 (83.3%) | 12/12 (100%) |
| **Overall** | **37/40 (92.5%)** | **40/40 (100%)** |

> **How to read this score honestly.** Run 2 comes from prompt improvements and correcting one gold query (#39) after the first run, all on the same 40 questions and database. It measures the API-backed model on Chinook, not unseen schemas. The separate fine-tuning evaluation below reports Spider dev results.

Run it yourself:

```bash
python eval/evaluate.py --delay 4.5          # --delay avoids free-tier rate limits
python eval/evaluate.py --validate-gold      # check gold SQL only, no LLM calls
```

### Fine-tuned local model

These are execution accuracy and valid-SQL results from the first fine-tuning run (Qwen2.5-Coder-0.5B-Instruct + LoRA):

| Evaluation set | Base model | LoRA tuned |
|---|---:|---:|
| Spider dev execution accuracy (300 questions) | not valid yet* | 164/300 (54.7%) |
| Spider dev valid SQL | not valid yet* | 75.0% |
| Chinook execution accuracy (40 questions) | not valid yet* | 26/40 (65%) |
| Chinook valid SQL | not valid yet* | 77.5% |

*The first base-model run used a raw prompt and answered with an empty string, so it is not a fair baseline. It will be re-measured with the chat template.

The full per-question reports are in `finetune/results/base.json` and `finetune/results/tuned.json`. See [`finetune/README.md`](finetune/README.md) for the evaluation command and caveats.

---

## Configuration

All settings are in `app/config.py`; the model settings can be overridden from `.env`.

| Setting | Default | Meaning |
|---|---|---|
| `LLM_PROVIDER` | `gemini` | `gemini` or `groq` |
| `MODEL_NAME` | `gemini-3.5-flash-lite` | Model used by the provider |
| `LLM_API_KEY` | none | Your key (from `.env`) |
| `ROW_CAP` | `100` | Maximum rows returned |
| `QUERY_TIMEOUT_SECONDS` | `5` | Maximum query time |
| `MAX_RETRIES` | `2` | Automatic retries in `/generate` |
| `API_URL` | `http://127.0.0.1:8000` | Where the UI finds the API (set automatically in Docker) |

---

## Tests

```bash
python -m pytest
```

Tests cover the executor, engine, API routes, LLM routing, and fine-tuning data helpers. They do not download or load model weights. Real-model evaluation is a separate, slower command documented in [`finetune/README.md`](finetune/README.md).

---

## Project structure

```
QueryMind/
├── app/            config, models, db, prompts, llm, engine, api
├── ui/             streamlit_app.py (chat UI)
├── eval/           eval_set.json, evaluate.py, results.md
├── finetune/       Spider preparation, LoRA training and model evaluation
├── data/           demo.db (Chinook)
├── tests/          API, engine, database, LLM and fine-tuning helper tests
├── Dockerfile, docker-compose.yml, requirements.txt, .env.example
└── DESIGN.md, TASKS.md, CONTRIBUTING.md, README.md
```

Downloaded Spider data, base-model downloads and training checkpoints are git-ignored. The small LoRA adapter (`finetune/models/qwen-spider`) and the base/tuned evaluation JSON summaries are committed, because the app, the UI and the documentation use them. `DESIGN.md` explains the architecture and API contracts.

---

## Limitations

- Works on **one database** (Chinook). There is no database upload or connection screen.
- **Read-only:** no `INSERT`, `UPDATE` or `DELETE`, by design.
- Quality depends on the model and on free-tier rate limits; very ambiguous questions can produce a valid query that answers a different question.
- The evaluation is small (40 questions) and on a single known schema; see the note above.
- Local model inference is CPU-bound on machines without CUDA and can take several seconds per question. `/fix` and `/explain` still require an API key.
- No authentication or multi-user support.

---

## Roadmap

**V2: local fine-tuning is implemented.** The project includes Spider preparation, LoRA training, base-versus-tuned evaluation, and an optional local backend for SQL generation. The local model does not handle Fix or Explain. Current implementation and follow-up work are tracked in [`TASKS.md`](TASKS.md).

---

## Team and workflow

| Role | Responsibility | Person |
|---|---|---|
| A: Backend / Core | database executor, engine, API | Ilham El Gharbi |
| B: LLM / Evaluation | LLM client, prompts, evaluation | Boukhatem Mohammed |
| C: UI / DevOps / Docs | UI, Docker, documentation | Oussama Inchallah |

We use a simplified GitFlow: `main` (final), `develop` (integration) and short-lived `feature/*` branches merged by pull request. See [`CONTRIBUTING.md`](CONTRIBUTING.md).

## License

Add a license (for example MIT) before publishing.
