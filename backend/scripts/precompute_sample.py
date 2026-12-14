"""Write backend/sample_docs/harbor-and-pine.embeddings.json.

Run from backend/ with the runtime environment installed:

    python scripts/precompute_sample.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.chunking import chunk_pages
from app.config import SAMPLE_PATH, SAMPLE_VECTORS_PATH
from app.embeddings import EMBEDDING_DIM, EMBEDDING_MODEL, default_embedder


def main() -> None:
    text = SAMPLE_PATH.read_text(encoding="utf-8")
    chunks = chunk_pages([(None, text)])
    vectors = default_embedder().embed_documents([chunk.content for chunk in chunks])
    payload = {
        "model": EMBEDDING_MODEL,
        "dim": EMBEDDING_DIM,
        "chunks": [
            {
                "content": chunk.content,
                "page": chunk.page,
                "chunk_index": chunk.chunk_index,
                "embedding": [round(value, 6) for value in vector],
            }
            for chunk, vector in zip(chunks, vectors, strict=True)
        ],
    }
    SAMPLE_VECTORS_PATH.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {len(chunks)} chunks to {SAMPLE_VECTORS_PATH}")


if __name__ == "__main__":
    main()
