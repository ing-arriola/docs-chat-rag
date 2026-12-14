from app.chunking import chunk_pages
from app.config import SAMPLE_PATH
from app.embeddings import EMBEDDING_DIM
from app.sample_index import prepared_sample


def test_prepared_sample_matches_the_note_and_skips_embedding():
    prepared = prepared_sample()
    assert prepared is not None
    raw, chunks, vectors = prepared
    assert raw == SAMPLE_PATH.read_bytes()
    expected = chunk_pages([(None, SAMPLE_PATH.read_text(encoding="utf-8"))])
    assert [(c.content, c.page, c.chunk_index) for c in chunks] == [
        (c.content, c.page, c.chunk_index) for c in expected
    ]
    assert len(vectors) == len(chunks)
    assert all(len(vector) == EMBEDDING_DIM for vector in vectors)
    assert any("Mara Ellison" in chunk.content for chunk in chunks)
    assert any("1.8 million" in chunk.content for chunk in chunks)
