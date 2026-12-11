"""generate / fix / explain + retry loop. (Owner: A)"""
from app.models import ExplainResult, FixResult, GenerateResult


def generate(question: str) -> GenerateResult:
    raise NotImplementedError


def fix(sql: str, error: str | None) -> FixResult:
    raise NotImplementedError


def explain(sql: str) -> ExplainResult:
    raise NotImplementedError
