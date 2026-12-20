# QueryMind: project status and next steps

Checkboxes describe implementation status on the current branch; merging and release tagging are tracked separately.

## V1: API-backed SQL assistant

- [x] FastAPI routes for schema, generation, fix, and explanation
- [x] Read-only SQLite execution, query timeout, and row cap
- [x] Streamlit chat UI connected to the API
- [x] Chinook evaluation set and documented API results
- [x] Docker Compose setup
- [x] Automated API, engine, database, and LLM tests

## V2: Fine-tuned local SQL model

- [x] Spider preparation excludes Chinook from training
- [x] LoRA training pipeline and SQL-only training labels
- [x] Base-versus-tuned evaluation on Spider dev and Chinook (tuned scores are done; the baseline needs re-measuring with the chat template)
- [x] Optional local model backend for `/generate`
- [x] UI model selector and fine-tuning metrics
- [x] Unit tests for data preparation, prompt formatting, and local routing

## Follow-up

- [ ] Add an opt-in real-weight model smoke test, separate from fast unit tests
- [ ] Measure local inference latency and evaluate CPU quantization without losing SQL quality
- [ ] Decide whether Docker should support local inference; its current image excludes adapter weights and fine-tuning dependencies
- [ ] Verify a clean-clone setup and release documentation before tagging a version
