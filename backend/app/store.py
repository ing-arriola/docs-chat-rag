"""Postgres + pgvector storage scoped by browser session."""

from __future__ import annotations

import logging
import threading
from typing import Protocol
from uuid import UUID, uuid4

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from app.embeddings import EMBEDDING_DIM, default_embedder
from app.models import ChunkDraft, DocumentRecord, Hit
from app.retry import call_with_retry

log = logging.getLogger(__name__)

# Cosine distance on L2-normalized embeddings. `<=>` is pgvector's cosine operator.
SEARCH_SQL = """
SELECT
    c.document_id,
    d.filename,
    c.content,
    c.page,
    c.chunk_index,
    (1 - (c.embedding <=> %s::vector)) AS score
FROM chunks c
JOIN documents d ON d.id = c.document_id
WHERE c.session_id = %s
ORDER BY c.embedding <=> %s::vector
LIMIT %s
"""

SCHEMA = (
    "CREATE EXTENSION IF NOT EXISTS vector",
    """
    CREATE TABLE IF NOT EXISTS sessions (
        id TEXT PRIMARY KEY,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        last_seen_at TIMESTAMPTZ NOT NULL DEFAULT now()
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS documents (
        id UUID PRIMARY KEY,
        session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
        filename TEXT NOT NULL,
        size_bytes INTEGER NOT NULL,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now()
    )
    """,
    "CREATE INDEX IF NOT EXISTS documents_session_idx ON documents (session_id, created_at DESC)",
    """
    CREATE TABLE IF NOT EXISTS chunks (
        id UUID PRIMARY KEY,
        document_id UUID NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
        session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
        content TEXT NOT NULL,
        page INTEGER,
        chunk_index INTEGER NOT NULL,
        embedding vector(384) NOT NULL
    )
    """,
    "CREATE INDEX IF NOT EXISTS chunks_session_idx ON chunks (session_id)",
    "CREATE INDEX IF NOT EXISTS chunks_document_idx ON chunks (document_id)",
    "CREATE INDEX IF NOT EXISTS sessions_last_seen_idx ON sessions (last_seen_at)",
)

HNSW_SQL = """
CREATE INDEX IF NOT EXISTS chunks_embedding_hnsw
ON chunks USING hnsw (embedding vector_cosine_ops)
"""


class Embedder(Protocol):
    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...

    def embed_query(self, text: str) -> list[float]: ...


class DocumentLimitError(Exception):
    def __init__(self, limit: int) -> None:
        self.limit = limit
        super().__init__(f"session document limit {limit}")


_pool: ConnectionPool | None = None
_pool_lock = threading.Lock()


def database_ready() -> bool:
    return _pool is not None


def init_pool(database_url: str) -> None:
    with _pool_lock:
        _init_pool_locked(database_url)


def _init_pool_locked(database_url: str) -> None:
    global _pool
    if _pool is not None:
        return
    if not database_url:
        raise RuntimeError("DATABASE_URL is not set")
    url = database_url.replace("postgres://", "postgresql://", 1)
    pool = ConnectionPool(
        conninfo=url,
        min_size=1,
        max_size=4,
        timeout=20,
        # Neon closes idle sockets. Recycle them first, and ping before checkout.
        max_idle=60,
        max_lifetime=10 * 60,
        check=ConnectionPool.check_connection,
        kwargs={"prepare_threshold": None, "connect_timeout": 10},
        configure=_configure,
        open=True,
    )
    _pool = pool


def close_pool() -> None:
    global _pool
    with _pool_lock:
        if _pool is not None:
            _pool.close()
            _pool = None


def ensure_database(database_url: str) -> None:
    """Open the pool, waiting through a Neon cold start instead of failing at once.

    `/health` does not call this. The keep-warm ping must not wake Neon.
    """

    def attempt() -> None:
        with _pool_lock:
            created = _pool is None
            _init_pool_locked(database_url)
            if created:
                _migrate_locked()
        _ping()

    call_with_retry(attempt, on_error=close_pool)


def _ping() -> None:
    with _connection() as conn:
        conn.execute("SELECT 1")


def _configure(conn: object) -> None:
    from pgvector.psycopg import register_vector

    register_vector(conn)  # type: ignore[arg-type]


def _connection():
    if _pool is None:
        raise RuntimeError("Database is not configured.")
    return _pool.connection()


def migrate() -> None:
    with _pool_lock:
        _migrate_locked()


def _migrate_locked() -> None:
    with _connection() as conn:
        for statement in SCHEMA:
            conn.execute(statement)
        try:
            conn.execute(HNSW_SQL)
        except Exception:
            log.warning("hnsw index was not created", exc_info=True)


def _touch(conn, session_id: str) -> None:
    conn.execute(
        """
        INSERT INTO sessions (id) VALUES (%s)
        ON CONFLICT (id) DO UPDATE SET last_seen_at = now()
        """,
        (session_id,),
    )


def touch_session(session_id: str) -> None:
    with _connection() as conn:
        _touch(conn, session_id)


def _row_to_document(row: dict) -> DocumentRecord:
    return DocumentRecord(
        id=row["id"],
        filename=row["filename"],
        size_bytes=row["size_bytes"],
        chunk_count=int(row["chunk_count"]),
        created_at=row["created_at"],
    )


def list_documents(session_id: str) -> list[DocumentRecord]:
    with _connection() as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            SELECT d.id, d.filename, d.size_bytes, d.created_at,
                   COUNT(c.id) AS chunk_count
            FROM documents d
            LEFT JOIN chunks c ON c.document_id = d.id
            WHERE d.session_id = %s
            GROUP BY d.id
            ORDER BY d.created_at DESC
            """,
            (session_id,),
        )
        rows = cur.fetchall()
    return [_row_to_document(row) for row in rows]


def find_by_filename(session_id: str, filename: str) -> DocumentRecord | None:
    with _connection() as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            SELECT d.id, d.filename, d.size_bytes, d.created_at,
                   COUNT(c.id) AS chunk_count
            FROM documents d
            LEFT JOIN chunks c ON c.document_id = d.id
            WHERE d.session_id = %s AND d.filename = %s
            GROUP BY d.id
            ORDER BY d.created_at DESC
            LIMIT 1
            """,
            (session_id, filename),
        )
        row = cur.fetchone()
    return _row_to_document(row) if row else None


def count_documents(session_id: str) -> int:
    with _connection() as conn:
        row = conn.execute(
            "SELECT COUNT(*) FROM documents WHERE session_id = %s",
            (session_id,),
        ).fetchone()
    return int(row[0]) if row else 0


def insert_document(
    session_id: str,
    filename: str,
    size_bytes: int,
    chunks: list[ChunkDraft],
    *,
    max_documents: int,
    embedder: Embedder | None = None,
) -> DocumentRecord:
    embedder = embedder or default_embedder()
    vectors = embedder.embed_documents([chunk.content for chunk in chunks])
    return insert_prepared(
        session_id,
        filename,
        size_bytes,
        chunks,
        vectors,
        max_documents=max_documents,
    )


def insert_prepared(
    session_id: str,
    filename: str,
    size_bytes: int,
    chunks: list[ChunkDraft],
    vectors: list[list[float]],
    *,
    max_documents: int,
) -> DocumentRecord:
    """Store chunks whose vectors were computed earlier. Does not embed."""
    if len(vectors) != len(chunks):
        raise RuntimeError("Embedding count did not match the chunk count.")
    for vector in vectors:
        if len(vector) != EMBEDDING_DIM:
            raise RuntimeError(f"Expected {EMBEDDING_DIM}-dimensional embeddings.")

    document_id = uuid4()
    with _connection() as conn:
        _touch(conn, session_id)
        conn.execute("SELECT id FROM sessions WHERE id = %s FOR UPDATE", (session_id,))
        count_row = conn.execute(
            "SELECT COUNT(*) FROM documents WHERE session_id = %s",
            (session_id,),
        ).fetchone()
        if int(count_row[0]) >= max_documents:
            raise DocumentLimitError(max_documents)
        created = conn.execute(
            """
            INSERT INTO documents (id, session_id, filename, size_bytes)
            VALUES (%s, %s, %s, %s)
            RETURNING created_at
            """,
            (document_id, session_id, filename, size_bytes),
        ).fetchone()
        with conn.cursor() as cur:
            cur.executemany(
                """
                INSERT INTO chunks (
                    id, document_id, session_id, content, page, chunk_index, embedding
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s::vector)
                """,
                [
                    (
                        uuid4(),
                        document_id,
                        session_id,
                        chunk.content,
                        chunk.page,
                        chunk.chunk_index,
                        vector,
                    )
                    for chunk, vector in zip(chunks, vectors, strict=True)
                ],
            )
    created_at = created[0]
    return DocumentRecord(
        id=document_id,
        filename=filename,
        size_bytes=size_bytes,
        chunk_count=len(chunks),
        created_at=created_at,
    )


def delete_document(session_id: str, document_id: UUID) -> bool:
    with _connection() as conn:
        cur = conn.execute(
            "DELETE FROM documents WHERE id = %s AND session_id = %s",
            (document_id, session_id),
        )
        return cur.rowcount > 0


def search(
    session_id: str,
    query: str,
    *,
    k: int = 5,
    embedder: Embedder | None = None,
) -> list[Hit]:
    embedder = embedder or default_embedder()
    vector = embedder.embed_query(query)
    if len(vector) != EMBEDDING_DIM:
        raise RuntimeError(f"Expected {EMBEDDING_DIM}-dimensional embeddings.")
    with _connection() as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute(SEARCH_SQL, (vector, session_id, vector, k))
        rows = cur.fetchall()
    return [
        Hit(
            document_id=row["document_id"],
            filename=row["filename"],
            content=row["content"],
            page=row["page"],
            chunk_index=row["chunk_index"],
            score=float(row["score"]),
        )
        for row in rows
    ]


def delete_expired(ttl_hours: int) -> int:
    try:
        return _delete_expired(ttl_hours)
    except (psycopg.OperationalError, psycopg.InterfaceError):
        # The pooled connection can already be closed when this runs after a long idle.
        log.warning("session cleanup lost its database connection; retrying")
        return _delete_expired(ttl_hours)


def _delete_expired(ttl_hours: int) -> int:
    with _connection() as conn:
        cur = conn.execute(
            "DELETE FROM sessions WHERE last_seen_at < now() - make_interval(hours => %s)",
            (ttl_hours,),
        )
        return cur.rowcount
