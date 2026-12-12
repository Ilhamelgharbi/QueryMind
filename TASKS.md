# QueryMind: Tasks

Tick a box (`[x]`) when the work is merged into `develop`. Names go in the table below.

| Role | Person | Branches |
|---|---|---|
| **A ilham elgharbi : Backend / Core** | _name_ | `feature/db-executor`, `feature/engine`, `feature/api` |
| **B: LLM / Evaluation** | _name_ | `feature/llm-client`, `feature/prompts`, `feature/evaluation` |
| **C: UI / DevOps / Docs** | _name_ | `feature/ui`, `feature/docker`, `feature/docs` |

## First 2 hours (everyone)

- [ ] Create the GitHub repo with `main` and `develop` (simplified GitFlow)
- [ ] Add `data/demo.db` (Chinook) and commit it
- [ ] Agree on `DESIGN.md` contracts (section 5)
- [ ] Create `.env.example`, `.gitignore`, `requirements.txt`
- [ ] B gets a free Groq or Gemini API key and shares the setup steps

## Person A: Backend and core

- [ ] `app/db.py`: `get_schema()` reads tables and columns from SQLite
- [ ] `app/db.py`: `run_select()` is read-only, SELECT only, timeout, 100-row cap
- [ ] `app/config.py`: all settings in one place
- [ ] `app/models.py`: Pydantic schemas matching `DESIGN.md` (source of truth)
- [ ] `app/engine.py`: `generate()` (prompt, LLM, execute)
- [ ] `app/engine.py`: retry loop (max 2, error fed back to the LLM)
- [ ] `app/engine.py`: `fix()` and `explain()`
- [ ] `app/api.py`: `/health`, `/schema`, `/generate`, `/fix`, `/explain`, with error handling
- [ ] `tests/test_db.py`: executor refuses DROP / DELETE / UPDATE / multiple statements
- [ ] `tests/test_engine.py`

**Done when:** all 5 routes work in Swagger (`/docs`) and the executor refuses non-SELECT statements.

## Person B: LLM and evaluation

- [ ] `training/prepare_wikisql.py`: prepare schema-aware WikiSQL train/validation examples
- [ ] `training/train.py`: LoRA fine-tune `google/flan-t5-small` and save the adapter locally
- [ ] `app/llm.py`: load the trained adapter for local inference without an API key
- [ ] Use the same prompt format for training and app inference
- [ ] Evaluate on held-out examples and the Chinook demo set; report limitations
- [ ] Record model settings, training/validation loss, and results in the README
- [ ] Optional: log experiments in MLflow

**Done when:** a fine-tuned adapter can be loaded by the app locally and evaluation results are documented.

## Person C: UI, DevOps, docs

- [ ] `ui/streamlit_app.py` skeleton with **mocked** responses (3 tabs: Ask, Fix, Explain)
- [ ] Schema viewer in the sidebar and example questions from Chinook
- [ ] Connect the UI to the real API once A's routes work
- [ ] Display the SQL, result table, explanation, and errors clearly
- [ ] `tests/test_api.py`
- [ ] `Dockerfile` and `docker-compose.yml` (API + UI)
- [ ] `CONTRIBUTING.md` and `README.md` (problem, architecture, setup, usage, results, limits)
- [ ] Screenshots, a short demo video, presentation slides

**Done when:** `docker compose up` starts everything and the README lets a stranger run it.

## Dependencies

| Needs | From | Workaround meanwhile |
|---|---|---|
| `llm.complete` | B, to A | B delivers a basic working version within the first 2 hours; A can stub it |
| Response format | A, to C | C builds against mocks matching `DESIGN.md` |
| `engine.generate` | A, to B's evaluation | B writes the eval script early and runs it when the engine is ready |

## Final checklist (before delivery)

- [ ] `develop` merged into `main` by pull request and tagged `v1.0`
- [ ] Evaluation score written in `eval/results.md` and in the README
- [ ] README has an architecture diagram and run instructions
- [ ] No API key committed
- [ ] Demo works from a fresh clone
- [ ] 2 or 3 CV bullet points written with real numbers
