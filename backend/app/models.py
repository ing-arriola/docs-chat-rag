"""Plain records shared by storage, retrieval, and the LCEL chain."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True)
class ChunkDraft:
    content: str
    page: int | None
    chunk_index: int


@dataclass(frozen=True)
class DocumentRecord:
    id: UUID
    filename: str
    size_bytes: int
    chunk_count: int
    created_at: datetime


@dataclass(frozen=True)
class Hit:
    document_id: UUID
    filename: str
    content: str
    page: int | None
    chunk_index: int
    score: float
