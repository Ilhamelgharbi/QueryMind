"""Pydantic contracts: single source of truth for every JSON shape. (Owner: A)"""
from typing import Any

from pydantic import BaseModel


class GenerateRequest(BaseModel):
    question: str


class FixRequest(BaseModel):
    sql: str
    error: str | None = None


class ExplainRequest(BaseModel):
    sql: str


class GenerateResult(BaseModel):
    sql: str
    columns: list[str] = []
    rows: list[list[Any]] = []
    error: str | None = None
    retries: int = 0


class FixResult(BaseModel):
    sql: str
    columns: list[str] = []
    rows: list[list[Any]] = []
    error: str | None = None


class ExplainResult(BaseModel):
    explanation: str


class SchemaResult(BaseModel):
    tables: dict[str, list[str]]


class ErrorResult(BaseModel):
    error: str
    detail: str | None = None
