# Fine-tuning and local inference (Spider)

This folder contains Spider data preparation, LoRA training, and base-versus-tuned evaluation. The app can optionally use the adapter for SQL generation while continuing to query the Chinook database. `/fix` and `/explain` still use the configured API model.

## Why Spider

Spider has about 200 databases with questions and gold SQL (JOIN, GROUP BY,
subqueries). The model learns general SQL, not one schema. Dev databases never
appear in training, so the dev score measures unseen schemas. Spider's own
`chinook_1` is removed from training so the Chinook demo stays unseen too.

## Easiest: Colab notebook

Open `finetune/finetune_spider_colab.ipynb` in Google Colab, select a GPU runtime, and run the cells in order. The notebook clones the `feature/finetune` branch, prepares Spider, trains and evaluates the adapter, then offers a download and optional Google Drive backup. Its optional app section starts FastAPI and Streamlit; configure `LLM_API_KEY` through Colab Secrets for Fix/Explain and API-backed generation. Local fine-tuned generation does not need the key.

## Steps by hand (run from the repository root)

```bash
python -m pip install -r finetune/requirements.txt

# 1. Download Spider from https://yale-lily.github.io/spider and unzip it so that
#    data/spider/ contains tables.json, train_spider.json, dev.json, database/
python -m finetune.prepare_spider --spider-dir data/spider

# 2. Train a LoRA adapter (use a GPU, e.g. free Colab; CPU smoke test: --max-examples 200 --epochs 1)
python -m finetune.train --epochs 2

# 3. Compare base vs tuned (execution accuracy)
python -m finetune.evaluate --adapter none --spider-dir data/spider --save finetune/results/base.json
python -m finetune.evaluate --adapter finetune/models/qwen-spider --spider-dir data/spider --save finetune/results/tuned.json
```

Step 3 reports the Spider dev score (unseen schemas) and, with `--target both`
(default), the 40 Chinook questions. Use `--max-dev 200` for a quick run.

## Saved evaluation results

| Model | Spider dev execution / valid SQL | Chinook execution / valid SQL |
|---|---:|---:|
| Base | 7/300 (2.3%) / 4.0% | 0/40 (0%) / 0.0% |
| LoRA tuned | 152/300 (50.7%) / 72.0% | 24/40 (60%) / 70.0% |

These are the saved results in `results/base.json` and `results/tuned.json`. They are execution-accuracy measurements, not exact SQL-string matches.

## Design choices

- Model: `Qwen/Qwen2.5-Coder-0.5B-Instruct`, LoRA r=16 on all attention and MLP projections. Try `Qwen2.5-Coder-1.5B-Instruct` with `--base-model` if the GPU allows.
- Loss is computed on the SQL only, not on the prompt.
- The schema is written as `Table(col, col)` per line, the same format `app/engine.py` builds, so training and the app match.
- The training prompt lives in `finetune/common.py`, separate from `app/prompts.py`.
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

- **Hugging Face:** the notebook can upload the adapter (`HF_REPO`). Later: `huggingface-cli download USER/REPO --local-dir finetune/models/qwen-spider`.
- **Google Drive / folder link:** download the folder and place its files in `finetune/models/qwen-spider/`.
- **Offline:** set `INCLUDE_BASE_MODEL = True` in the export cell; the zip then carries the base model and `LOCAL_BASE_MODEL` points to it.
