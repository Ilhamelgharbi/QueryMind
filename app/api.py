from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app import config, db, engine
from app.models import (ExplainRequest, ExplainResult, FixRequest, FixResult,
                        GenerateRequest, GenerateResult, InfoResult, SchemaResult)

app = FastAPI(title="QueryMind")


@app.exception_handler(Exception)
async def _unhandled(request: Request, exc: Exception):
    return JSONResponse(status_code=500, content={"error": "Internal error", "detail": str(exc)})


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}

@app.get("/info", response_model=InfoResult)
def info() -> InfoResult:
    key = config.LLM_API_KEY.strip()
    return InfoResult(
        generate_default="local" if config.GENERATE_PROVIDER.strip().lower() == "local" else "api",
        local_available=config.LOCAL_ADAPTER_PATH.is_dir(),
        api_key_configured=bool(key) and key != "your_key_here",
        api_provider=config.LLM_PROVIDER,
        api_model=config.MODEL_NAME,
        local_model=f"{config.LOCAL_BASE_MODEL} + LoRA (Spider)",
    )

@app.get("/schema", response_model=SchemaResult)
def schema() -> SchemaResult:
    return SchemaResult(tables=db.get_schema())

@app.post("/generate", response_model=GenerateResult)
def generate(req: GenerateRequest) -> GenerateResult:
    if req.provider is None:  # default path: exactly the original call
        return engine.generate(req.question)
    return engine.generate(req.question, req.provider)

@app.post("/fix", response_model=FixResult)
def fix(req: FixRequest) -> FixResult:
    return engine.fix(req.sql, req.error)

@app.post("/explain", response_model=ExplainResult)
def explain(req: ExplainRequest) -> ExplainResult:
    return engine.explain(req.sql)