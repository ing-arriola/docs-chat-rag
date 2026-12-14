from uuid import uuid4

from app.citations import citation_label, format_context, snippet
from app.models import Hit


def test_labels_use_page_or_chunk():
    assert citation_label("maps.pdf", 3, 0) == "maps.pdf, p. 3"
    assert citation_label("note.md", None, 0) == "note.md, chunk 1"


def test_snippet_collapses_whitespace_and_truncates():
    assert snippet("one   \n  two") == "one two"
    long = "word " * 200
    short = snippet(long, limit=40)
    assert short.endswith("…")
    assert len(short) <= 40


def test_context_block_carries_the_label():
    hit = Hit(
        document_id=uuid4(),
        filename="maps.pdf",
        content="The room opens at 10:00.",
        page=2,
        chunk_index=4,
        score=0.5,
    )
    text = format_context([hit])
    assert "[maps.pdf, p. 2]" in text
    assert "The room opens at 10:00." in text
    assert format_context([]) == "No passages were retrieved."
