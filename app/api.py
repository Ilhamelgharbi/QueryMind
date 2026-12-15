from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app import config, db, engine
from app.models import (ExplainRequest, ExplainResult, FixRequest, FixResult,
                        GenerateRequest, GenerateResult, SchemaResult)

app = FastAPI(title="QueryMind")


@app.exception_handler(Exception)
async def _unhandled(request: Request, exc: Exception):
    return JSONResponse(status_code=500, content={"error": "Internal error", "detail": str(exc)})


@app.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "provider": config.LLM_PROVIDER,
        "model": config.MODEL_NAME,
    }

@app.get("/schema", response_model=SchemaResult)
def schema() -> SchemaResult:
    return SchemaResult(tables=db.get_schema())

@app.post("/generate", response_model=GenerateResult)
def generate(req: GenerateRequest) -> GenerateResult:
    return engine.generate(req.question)

@app.post("/fix", response_model=FixResult)
def fix(req: FixRequest) -> FixResult:
    return engine.fix(req.sql, req.error)

@app.post("/explain", response_model=ExplainResult)
def explain(req: ExplainRequest) -> ExplainResult:
    return engine.explain(req.sql)