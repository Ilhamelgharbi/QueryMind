# QueryMind

SQL assistant on the Chinook demo database: **generate** SQL from a question, **fix** broken SQL, **explain** SQL in plain language.

The text-to-SQL model is fine-tuned locally with LoRA. The app loads the saved adapter and does not need an LLM API key.

## Fine-tune locally

Use Python 3.10 or newer. Install the app dependencies and the separate ML dependencies (PyTorch, Transformers, PEFT, and Datasets):

```powershell
python -m pip install -r requirements.txt
python -m pip install -r requirements-ml.txt
```

Prepare a small WikiSQL subset for a first local run, then fine-tune the model:

```powershell
python -m training.prepare_wikisql --max-train 2000 --max-validation 200
python -m training.train --epochs 1
```

The scripts download the public WikiSQL dataset and the `google/flan-t5-small` base model. Training runs locally; CPU-only training works but may take a while. For final exam results, train on more examples and report the held-out results rather than treating this quick subset as a final score.

The trained adapter is saved under `models/querymind-wikisql/`, which is ignored by Git. Set `MODEL_ADAPTER_PATH` in `.env` only if you save it somewhere else. `.env.example` shows the defaults.
Training prints validation loss and exact-match accuracy. The Chinook execution evaluator can be run with `python -m eval.evaluate`; expand `eval/eval_set.json` before using its score as a meaningful project result.

## Run the app

Download Chinook SQLite to `data/demo.db`, then run the API from the repository root:

```powershell
python -m uvicorn app.api:app --reload
```

Open `http://127.0.0.1:8000/docs` to try the endpoints. `GET /health` works without loading the model; text generation loads the local model on its first request.
