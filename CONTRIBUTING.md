# Contributing to QueryMind

## Workflow

Use short-lived branches and pull requests:

1. Branch from the current `develop` branch using `feature/<name>` or `fix/<name>`.
2. Keep commits focused and bring `develop` up to date before opening a PR.
3. Merge reviewed work into `develop`; merge a tested release into `main`.

Do not commit directly to shared `main` or `develop` branches.

## Setup

From the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

For local fine-tuning or local model inference, install the optional dependencies into the same environment used to run the API:

```powershell
python -m pip install -r finetune\requirements.txt
```

The adapter weights and downloaded Spider dataset are local artifacts; they are not required for API-backed development.

## Validation

Run the fast, model-independent suite before opening a PR:

```powershell
python -m pytest
```

These tests should not download model weights or call a paid API. Use the evaluation commands in [finetune/README.md](finetune/README.md) for slower real-model checks. Run the Chinook API evaluation with `python eval\evaluate.py` only when an API key is configured; it makes real model requests.

## Where changes belong

| Area | Responsibility |
|---|---|
| `app/` | API, SQL execution, model routing, prompts |
| `ui/` | Streamlit chat interface |
| `finetune/` | Spider preparation, LoRA training and model evaluation |
| `eval/` | App-level Chinook evaluation set and runner |
| `tests/` | Fast automated unit and API tests |

Keep actual-weight model smoke tests separate from the default unit suite because they are slow and need local model files.

## Code and documentation

- Prefer small changes that fit the existing module responsibility.
- Add or update tests for behavior changes.
- Keep setup commands and metrics in the relevant README up to date.
- Update `DESIGN.md` when API contracts or architecture decisions change.
- Use commit prefixes such as `feat:`, `fix:`, `test:`, `docs:` and `chore:`.

## Secrets and generated files

- Put credentials in `.env`; never commit it. Keep `.env.example` free of secrets.
-- Do not commit downloaded Spider data, base-model weights, training checkpoints, or local virtual environments. The small LoRA adapter in `finetune/models/qwen-spider/` is the one exception.
- The baseline and tuned evaluation JSON files are kept because the UI and documentation use their published metrics.
