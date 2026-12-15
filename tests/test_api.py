from fastapi.testclient import TestClient

from app import api
from app.models import ExplainResult, FixResult, GenerateResult

client = TestClient(api.app)


def test_health():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "provider": api.config.LLM_PROVIDER,
        "model": api.config.MODEL_NAME,
    }


def test_schema(monkeypatch):
    monkeypatch.setattr(api.db, "get_schema", lambda: {"Track": ["TrackId", "Name"]})

    response = client.get("/schema")

    assert response.status_code == 200
    assert response.json() == {"tables": {"Track": ["TrackId", "Name"]}}


def test_generate(monkeypatch):
    monkeypatch.setattr(
        api.engine,
        "generate",
        lambda question: GenerateResult(sql="SELECT 1", columns=["1"], rows=[[1]]),
    )

    response = client.post("/generate", json={"question": "Give me one"})

    assert response.status_code == 200
    assert response.json()["sql"] == "SELECT 1"
    assert response.json()["rows"] == [[1]]


def test_fix(monkeypatch):
    monkeypatch.setattr(
        api.engine,
        "fix",
        lambda sql, error: FixResult(sql="SELECT 1", columns=["1"], rows=[[1]]),
    )

    response = client.post("/fix", json={"sql": "SELEC 1", "error": "syntax error"})

    assert response.status_code == 200
    assert response.json()["sql"] == "SELECT 1"


def test_explain(monkeypatch):
    monkeypatch.setattr(
        api.engine,
        "explain",
        lambda sql: ExplainResult(explanation="Returns the number one."),
    )

    response = client.post("/explain", json={"sql": "SELECT 1"})

    assert response.status_code == 200
    assert response.json() == {"explanation": "Returns the number one."}


def test_generate_requires_question():
    response = client.post("/generate", json={})

    assert response.status_code == 422
