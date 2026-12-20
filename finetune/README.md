# Fine-tuning and local inference (Spider)

This folder contains Spider data preparation, LoRA training, and base-versus-tuned evaluation. The app can optionally use the adapter for SQL generation while continuing to query the Chinook database. `/fix` and `/explain` still use the configured API model.

## Why Spider

Spider has about 200 databases with questions and gold SQL (JOIN, GROUP BY,
subqueries). The model learns general SQL, not one schema. Dev databases never
appear in training, so the dev score measures unseen schemas. Spider's own
`chinook_1` is removed from training so the Chinook demo stays unseen too.

## Easiest: Colab notebooks

- `finetune/finetune_spider_colab.ipynb` runs the whole experiment on a Colab GPU: data, baseline, training with validation and early stopping, evaluation, and export of the adapter. Set `SMOKE_TEST = True` first for a quick dry run. If Colab disconnects, set `RESUME = True` and run it again (checkpoints are kept on Google Drive).
- `finetune/run_app_colab.ipynb` starts the FastAPI backend and the Streamlit UI with the adapter and gives a public link.

## Steps by hand (run from the repository root)

```bash
python -m pip install -r finetune/requirements.txt

# 1. Download Spider from https://yale-lily.github.io/spider and unzip it so that
#    data/spider/ contains tables.json, train_spider.json, dev.json, database/
#    --val-dbs 10 holds out 10 whole databases for validation (early stopping)
python -m finetune.prepare_spider --spider-dir data/spider --val-dbs 10

# 2. Baseline: the base model gets its chat template (a fair "before" score)
python -m finetune.evaluate --adapter none --spider-dir data/spider --save finetune/results/base.json

# 3. Train a LoRA adapter (use a GPU, e.g. free Colab; CPU smoke test: --max-examples 200 --epochs 1)
#    Validation, early stopping, best checkpoint, seed. Add --resume to continue after an interruption.
python -m finetune.train --epochs 3 --seed 42

# 4. Score the tuned model
python -m finetune.evaluate --adapter finetune/models/qwen-spider --spider-dir data/spider --save finetune/results/tuned.json
```

Step 4 reports the Spider dev score (unseen schemas) and, with `--target both`
(default), the 40 Chinook questions. Use `--max-dev 200` for a quick run.
Training also writes `run_info.json` and `training_log.json` next to the adapter.

## Saved evaluation results

| Model | Spider dev execution / valid SQL | Chinook execution / valid SQL |
|---|---:|---:|
| Base | 7/300 (2.3%) / 4.0% | 0/40 (0%) / 0.0% |
| LoRA tuned | 152/300 (50.7%) / 72.0% | 24/40 (60%) / 70.0% |

These are the saved results in `results/base.json` and `results/tuned.json`. **The Base row was measured before the baseline fix** (the raw prompt made the chat model answer with an empty string), so it is not a valid comparison. Re-run step 2 above with the current `evaluate.py` to get a valid baseline. They are execution-accuracy measurements, not exact SQL-string matches.

## Design choices

- Model: `Qwen/Qwen2.5-Coder-0.5B-Instruct`, LoRA r=16 on all attention and MLP projections. Try `Qwen2.5-Coder-1.5B-Instruct` with `--base-model` if the GPU allows.
- Loss is computed on the SQL only, not on the prompt.
- The schema is written as `Table(col, col)` per line, the same format `app/engine.py` builds, so training and the app match.
- The training prompt lives in `finetune/common.py`, separate from `app/prompts.py`.
- The tuned model is evaluated with the format it was trained on; the base model with its chat template, and SQL is extracted from fenced or chatty answers.
- Validation uses whole held-out databases, so validation loss measures generalization to new schemas. Spider dev and Chinook are used only for the final report.
- Metric: execution accuracy (same rows as the gold SQL, order ignored), not string match.
- CPU inference is noticeably slower than API inference; use a CUDA-capable GPU for training and faster local generation where available.

## Using the tuned model in the app (Chinook stays the database)

1. Put the adapter in `finetune/models/qwen-spider/` (from the notebook zip, Hugging Face or a Drive folder).
2. Install both dependency sets into the same active environment as the API: `python -m pip install -r requirements.txt -r finetune/requirements.txt`
3. In `.env`: `GENERATE_PROVIDER=local` (optional: `LOCAL_ADAPTER_PATH`, `LOCAL_BASE_MODEL`, which can be a folder inside the project for offline use). No `LLM_API_KEY` is needed for Ask.
4. Start the API and the UI. The UI sidebar lets you choose per question between the fine-tuned model and the API model.

`/generate` uses the tuned model; `/fix` and `/explain` always use the API (`LLM_PROVIDER`) and need `LLM_API_KEY`.
`GET /info` tells the UI which models are available. `POST /generate` accepts an optional `"provider": "local" | "api"`.

To use the API model for SQL generation, remove `GENERATE_PROVIDER` from `.env` or set it to `api`; the app then uses `LLM_PROVIDER`.
`python eval/evaluate.py` scores whichever provider is active on the 40 Chinook questions.

## Getting the model somewhere else

- **Hugging Face:** upload the folder with `huggingface-cli upload USER/REPO finetune/models/qwen-spider .`, and later download it with `huggingface-cli download USER/REPO --local-dir finetune/models/qwen-spider`.
- **Google Drive / folder link:** the fine-tuning notebook saves the adapter under `MyDrive/querymind/export/qwen-spider`; copy its files to `finetune/models/qwen-spider/`.
- **Offline:** download `Qwen/Qwen2.5-Coder-0.5B-Instruct` into a folder and point `LOCAL_BASE_MODEL` to it.
