"""Precomputed vectors for the bundled sample note.

Generating these once avoids embedding nine chunks on Render's free CPU
every time a visitor clicks "Load the sample note".
"""

from __future__ import annotations

import json

from app.chunking import chunk_pages
from app.config import SAMPLE_PATH, SAMPLE_VECTORS_PATH
from app.embeddings import EMBEDDING_DIM, EMBEDDING_MODEL
from app.models import ChunkDraft


def prepared_sample() -> tuple[bytes, list[ChunkDraft], list[list[float]]] | None:
    """Return the note bytes and stored vectors, or None if the artifact is missing."""
    if not SAMPLE_VECTORS_PATH.is_file() or not SAMPLE_PATH.is_file():
        return None
    payload = json.loads(SAMPLE_VECTORS_PATH.read_text(encoding="utf-8"))
    if payload.get("model") != EMBEDDING_MODEL or payload.get("dim") != EMBEDDING_DIM:
        return None
    chunks: list[ChunkDraft] = []
    vectors: list[list[float]] = []
    for row in payload["chunks"]:
        vector = [float(value) for value in row["embedding"]]
        if len(vector) != EMBEDDING_DIM:
            return None
        chunks.append(
            ChunkDraft(
                content=row["content"],
                page=row["page"],
                chunk_index=int(row["chunk_index"]),
            )
        )
        vectors.append(vector)
    current = chunk_pages([(None, SAMPLE_PATH.read_text(encoding="utf-8"))])
    if [(c.content, c.page, c.chunk_index) for c in current] != [
        (c.content, c.page, c.chunk_index) for c in chunks
    ]:
        return None
    return SAMPLE_PATH.read_bytes(), chunks, vectors
