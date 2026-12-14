"""Deterministic stand-in for BGE so storage tests do not download a model."""

from __future__ import annotations

import hashlib
import math
import re

from app.embeddings import EMBEDDING_DIM


def fake_vector(text: str) -> list[float]:
    vector = [0.0] * EMBEDDING_DIM
    for token in re.findall(r"[a-z0-9]+", text.lower()):
        digest = hashlib.sha256(token.encode()).digest()
        index = int.from_bytes(digest[:2], "big") % EMBEDDING_DIM
        sign = 1.0 if digest[2] % 2 == 0 else -1.0
        vector[index] += sign
    norm = math.sqrt(sum(value * value for value in vector)) or 1.0
    return [value / norm for value in vector]


class FakeEmbedder:
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [fake_vector(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return fake_vector(text)
