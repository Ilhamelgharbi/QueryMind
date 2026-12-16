from app import engine
from app.models import ExplainResult, FixResult, GenerateResult




def test_generate_ok(monkeypatch):
    monkeypatch.setattr(engine.config, "GENERATE_PROVIDER", "api")
    monkeypatch.setattr(engine.llm, "complete", lambda p: "```sql\nSELECT COUNT(*) FROM Customer;\n```")
    r = engine.generate("how many customers?")
    assert r.error is None and r.retries == 0 and r.rows

def test_retry_then_success(monkeypatch):
    monkeypatch.setattr(engine.config, "GENERATE_PROVIDER", "api")
    answers = iter(["SELEC 1", "SELECT 1"])
    monkeypatch.setattr(engine.llm, "complete", lambda p: next(answers))
    r = engine.generate("x")
    assert r.error is None and r.retries == 1

def test_gives_up_after_max_retries(monkeypatch):
    monkeypatch.setattr(engine.config, "GENERATE_PROVIDER", "api")
    monkeypatch.setattr(engine.llm, "complete", lambda p: "SELEC 1")
    r = engine.generate("x")
    assert r.error and r.retries == 2