"""HTTP payloads."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class DocumentOut(BaseModel):
    id: UUID
    filename: str
    size_bytes: int
    chunk_count: int
    created_at: datetime


class HistoryTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=4000)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    history: list[HistoryTurn] = Field(default_factory=list, max_length=8)


class SourceOut(BaseModel):
    document_id: UUID
    filename: str
    page: int | None
    chunk_index: int
    snippet: str
    score: float


class HealthOut(BaseModel):
    status: Literal["ok", "degraded"]
    database: Literal["ok", "error", "skipped"]
    model: Literal["ready", "loading", "error", "skipped"]
    embedding_model: str
    llm: str
    max_upload_mb: int
    session_ttl_hours: int
