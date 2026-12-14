"""Local BGE embeddings. The query prefix is not applied to passages."""

from __future__ import annotations

import os
import threading
from typing import Any

# bge-small-en-v1.5 expects this prefix on short queries only, not on passages.
EMBEDDING_MODEL = "BAAI/bge-small-en-v1.5"
EMBEDDING_DIM = 384
QUERY_PROMPT = "Represent this sentence for searching relevant passages: "

os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

_model: Any = None
_lock = threading.Lock()


def get_embeddings() -> Any:
    global _model
    if _model is None:
        from langchain_huggingface import HuggingFaceEmbeddings

        cache_folder = os.environ.get("HF_HOME") or None
        _model = HuggingFaceEmbeddings(
            model_name=EMBEDDING_MODEL,
            cache_folder=cache_folder,
            model_kwargs={"device": "cpu"},
            encode_kwargs={"normalize_embeddings": True},
            query_encode_kwargs={
                "prompt": QUERY_PROMPT,
                "normalize_embeddings": True,
            },
            show_progress=False,
        )
    return _model


def _plain(vector: Any) -> list[float]:
    return [float(value) for value in vector]


class LocalEmbedder:
    """Thread-safe wrapper around the shared HuggingFaceEmbeddings instance."""

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        model = get_embeddings()
        vectors: list[list[float]] = []
        with _lock:
            for start in range(0, len(texts), 32):
                batch = model.embed_documents(texts[start : start + 32])
                vectors.extend(_plain(vector) for vector in batch)
        return vectors

    def embed_query(self, text: str) -> list[float]:
        model = get_embeddings()
        with _lock:
            return _plain(model.embed_query(text))


_embedder = LocalEmbedder()


def default_embedder() -> LocalEmbedder:
    return _embedder
