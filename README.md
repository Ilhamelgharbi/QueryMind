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
    ENG --> LLM["llm.py<br/>Gemini / Groq client"]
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

> **How to read this score honestly.** Run 2 comes from a first round of prompt improvements and from correcting one gold query (#39) after the first run, all on the same 40 questions and the same database. It shows the app works well on Chinook. It does **not** show how the model behaves on unseen schemas. Version 2 of the project measures that (see [Roadmap](#roadmap)).

Run it yourself:

```bash
python eval/evaluate.py --delay 4.5          # --delay avoids free-tier rate limits
python eval/evaluate.py --validate-gold      # check gold SQL only, no LLM calls
```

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
pytest
```

Tests cover the executor (non-SELECT refusal, row cap), the engine retry loop, the API routes, the LLM client and the evaluation runner. The LLM is mocked, so tests need no API key.

---

## Project structure

```
QueryMind/
├── app/            config, models, db, prompts, llm, engine, api
├── ui/             streamlit_app.py (chat UI)
├── eval/           eval_set.json, evaluate.py, results.md
├── data/           demo.db (Chinook)
├── tests/          test_db, test_engine, test_api, test_llm_and_eval
├── Dockerfile, docker-compose.yml, requirements.txt, .env.example
└── DESIGN.md, TASKS.md, CONTRIBUTING.md, README.md
```

`DESIGN.md` explains the design decisions and contracts.

---

## Limitations

- Works on **one database** (Chinook). There is no database upload or connection screen.
- **Read-only:** no `INSERT`, `UPDATE` or `DELETE`, by design.
- Quality depends on the model and on free-tier rate limits; very ambiguous questions can produce a valid query that answers a different question.
- The evaluation is small (40 questions) and on a single known schema; see the note above.
- No authentication or multi-user support.

---

## Roadmap

**v2: fine-tuning experiment.** Fine-tune a small open model with QLoRA to generate SQL, fix broken SQL and explain queries, then compare it with the same pretrained model on **unseen schemas** (Spider databases), measuring execution accuracy, syntax validity and fix success rate. The plan is in `DESIGN.md` and `TASKS.md`.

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