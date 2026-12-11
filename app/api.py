"""FastAPI routes. (Owner: A)"""
from fastapi import FastAPI

app = FastAPI(title="QueryMind")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}

# TODO (A): /schema, /generate, /fix, /explain using app/models.py
