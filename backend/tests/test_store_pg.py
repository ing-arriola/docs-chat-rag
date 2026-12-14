"""pgvector round trip. Skipped unless DATABASE_URL points at Postgres."""

from __future__ import annotations

import os
from uuid import uuid4

import pytest
from app.models import ChunkDraft
from app.store import (
    close_pool,
    delete_document,
    delete_expired,
    init_pool,
    insert_document,
    list_documents,
    migrate,
    search,
)
from tests.fakes import FakeEmbedder

pytestmark = pytest.mark.skipif(
    not os.getenv("DATABASE_URL"),
    reason="set DATABASE_URL to run pgvector tests",
)


@pytest.fixture
def database():
    close_pool()
    init_pool(os.environ["DATABASE_URL"])
    migrate()
    yield
    close_pool()


def test_search_is_scoped_to_the_session(database):
    del database
    embedder = FakeEmbedder()
    session_a = str(uuid4())
    session_b = str(uuid4())
    mara = ChunkDraft(
        content="The head archivist is Mara Ellison, in the role since 2016.",
        page=2,
        chunk_index=0,
    )
    bell = ChunkDraft(
        content="The wharf bell rings at noon and the floor is swept.",
        page=None,
        chunk_index=0,
    )
    try:
        first = insert_document(
            session_a,
            "people.md",
            120,
            [mara],
            max_documents=15,
            embedder=embedder,
        )
        insert_document(
            session_b,
            "hours.md",
            80,
            [bell],
            max_documents=15,
            embedder=embedder,
        )
        hits = search(session_a, "Who is the head archivist?", k=3, embedder=embedder)
        assert hits
        assert hits[0].filename == "people.md"
        assert hits[0].page == 2
        assert "Mara" in hits[0].content
        assert all(hit.filename != "hours.md" for hit in hits)

        other = search(session_b, "Who is the head archivist?", k=3, embedder=embedder)
        assert other
        assert all("Mara" not in hit.content for hit in other)

        assert delete_document(session_b, first.id) is False
        assert list_documents(session_a)
        assert delete_document(session_a, first.id) is True
        assert list_documents(session_a) == []
    finally:
        from app.store import _connection

        with _connection() as conn:
            conn.execute(
                "DELETE FROM sessions WHERE id IN (%s, %s)",
                (session_a, session_b),
            )


def test_expired_sessions_are_removed(database):
    del database
    embedder = FakeEmbedder()
    old_session = str(uuid4())
    fresh_session = str(uuid4())
    draft = ChunkDraft(content="A reader's card is 40 dollars a year.", page=None, chunk_index=0)
    try:
        insert_document(
            old_session,
            "fees.md",
            40,
            [draft],
            max_documents=15,
            embedder=embedder,
        )
        insert_document(
            fresh_session,
            "fees.md",
            40,
            [draft],
            max_documents=15,
            embedder=embedder,
        )
        from app.store import _connection

        with _connection() as conn:
            conn.execute(
                """
                UPDATE sessions
                SET last_seen_at = now() - make_interval(hours => %s)
                WHERE id = %s
                """,
                (72, old_session),
            )
        removed = delete_expired(24)
        assert removed >= 1
        assert list_documents(old_session) == []
        assert len(list_documents(fresh_session)) == 1
    finally:
        from app.store import _connection

        with _connection() as conn:
            conn.execute(
                "DELETE FROM sessions WHERE id IN (%s, %s)",
                (old_session, fresh_session),
            )
