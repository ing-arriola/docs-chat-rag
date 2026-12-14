"""Local BGE embeddings via fastembed (ONNX). No PyTorch.

bge-small-en-v1.5 is 384 dimensions. Queries use the model card prefix;
passages do not. fastembed applies that prefix in ``query_embed``.
"""

from __future__ import annotations

import os
import threading
from typing import Any

EMBEDDING_MODEL = "BAAI/bge-small-en-v1.5"
EMBEDDING_DIM = 384
QUERY_PROMPT = "Represent this sentence for searching relevant passages: "
EMBED_BATCH = 16

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("ORT_NUM_THREADS", "1")

_model: Any = None
_lock = threading.Lock()


def get_embeddings() -> Any:
    """Load the ONNX session once. Safe to call from a background thread."""
    global _model
    if _model is None:
        from fastembed import TextEmbedding

        cache_dir = os.environ.get("FASTEMBED_CACHE_PATH") or None
        _model = TextEmbedding(
            model_name=EMBEDDING_MODEL,
            cache_dir=cache_dir,
            threads=1,
            providers=["CPUExecutionProvider"],
        )
        # Open the session during warmup so the first upload is not the one that pays for it.
        # parallel=None stays in-process. parallel>=1 forks workers and would double the RSS.
        next(_model.embed(["warmup"], batch_size=1, parallel=None))
    return _model


def _plain(vector: Any) -> list[float]:
    return [float(value) for value in vector]


class LocalEmbedder:
    """One embedding at a time, in small batches, so a 512 MB instance stays up."""

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        model = get_embeddings()
        vectors: list[list[float]] = []
        with _lock:
            for start in range(0, len(texts), EMBED_BATCH):
                batch = texts[start : start + EMBED_BATCH]
                for vector in model.embed(batch, batch_size=EMBED_BATCH, parallel=None):
                    plain = _plain(vector)
                    if len(plain) != EMBEDDING_DIM:
                        raise RuntimeError(
                            f"Expected {EMBEDDING_DIM}-dimensional embeddings, got {len(plain)}."
                        )
                    vectors.append(plain)
        return vectors

    def embed_query(self, text: str) -> list[float]:
        model = get_embeddings()
        with _lock:
            # fastembed's query_embed does not add the BGE instruction, so we do.
            vector = next(model.embed([QUERY_PROMPT + text], batch_size=1, parallel=None))
            plain = _plain(vector)
        if len(plain) != EMBEDDING_DIM:
            raise RuntimeError(
                f"Expected {EMBEDDING_DIM}-dimensional embeddings, got {len(plain)}."
            )
        return plain


_embedder = LocalEmbedder()


def default_embedder() -> LocalEmbedder:
    return _embedder
