import pytest

from app import config, engine, llm


def test_default_path_is_unchanged(monkeypatch):
    """GENERATE_PROVIDER == LLM_PROVIDER: same prompt, same single-argument call as before."""
    monkeypatch.setattr(config, "GENERATE_PROVIDER", config.LLM_PROVIDER)
    calls = []

    def fake_complete(*args, **kwargs):
        calls.append((args, kwargs))
        return "SELECT COUNT(*) FROM Customer"

    monkeypatch.setattr(llm, "complete", fake_complete)
    result = engine.generate("How many customers?")

    assert result.error is None
    assert len(calls) == 1
    args, kwargs = calls[0]
    assert kwargs == {} and len(args) == 1
    assert "expert SQLite assistant" in args[0]


def test_local_provider_uses_training_prompt_and_skips_retries(monkeypatch):
    monkeypatch.setattr(config, "GENERATE_PROVIDER", "local")
    calls = []

    def fake_complete(prompt, provider=None):
        calls.append((prompt, provider))
        return "SELECT * FROM table_that_does_not_exist"

    monkeypatch.setattr(llm, "complete", fake_complete)
    result = engine.generate("How many customers?")

    assert len(calls) == 1  # no retry loop for the tuned model
    prompt, provider = calls[0]
    assert provider == "local"
    assert prompt.startswith("Task: Write one SQLite SELECT query")
    assert "Customer(" in prompt and prompt.endswith("SQL:")
    assert result.error and result.retries == 0


def test_request_can_pick_the_model_per_call(monkeypatch):
    """The UI sends provider=local|api; it overrides the server default."""
    seen = []
    monkeypatch.setattr(llm, "complete", lambda *a, **k: seen.append(k.get("provider")) or "SELECT 1")

    monkeypatch.setattr(config, "GENERATE_PROVIDER", "gemini")
    engine.generate("x", provider="local")
    monkeypatch.setattr(config, "GENERATE_PROVIDER", "local")
    engine.generate("x", provider="api")
    assert seen == ["local", None]  # "api" takes the original API path


def test_complete_routes_local_without_api_key(monkeypatch):
    monkeypatch.setattr(config, "LLM_API_KEY", "")
    monkeypatch.setattr(llm, "_complete_local", lambda prompt: "SELECT 1")
    assert llm.complete("x", provider="local") == "SELECT 1"


def test_missing_adapter_gives_clear_error(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "LOCAL_ADAPTER_PATH", tmp_path / "missing")
    monkeypatch.setattr(llm, "_local_state", None)
    with pytest.raises(FileNotFoundError, match="finetune_spider_colab"):
        llm._complete_local("prompt")


def test_info_endpoint_reports_models(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient

    from app.api import app

    monkeypatch.setattr(config, "GENERATE_PROVIDER", "local")
    monkeypatch.setattr(config, "LLM_API_KEY", "")
    monkeypatch.setattr(config, "LOCAL_ADAPTER_PATH", tmp_path)
    data = TestClient(app).get("/info").json()
    assert data["generate_default"] == "local"
    assert data["local_available"] is True
    assert data["api_key_configured"] is False


def test_generate_endpoint_accepts_provider(monkeypatch):
    from fastapi.testclient import TestClient

    from app.api import app

    monkeypatch.setattr(llm, "complete", lambda prompt, provider=None: "SELECT COUNT(*) FROM Customer")
    resp = TestClient(app).post("/generate", json={"question": "How many customers?", "provider": "local"})
    assert resp.status_code == 200 and resp.json()["error"] is None
