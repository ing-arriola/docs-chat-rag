from app.chunking import chunk_pages
from app.config import SAMPLE_PATH


def test_short_pages_keep_page_numbers_and_indexes():
    chunks = chunk_pages([(1, "Page one text."), (2, "Page two text.")])
    assert [chunk.page for chunk in chunks] == [1, 2]
    assert [chunk.chunk_index for chunk in chunks] == [0, 1]


def test_blank_and_empty_inputs_produce_nothing():
    assert chunk_pages([]) == []
    assert chunk_pages([(1, "   \n")]) == []


def test_long_text_splits_with_overlap_on_the_same_page():
    text = ("alpha beta gamma delta " * 80).strip()
    chunks = chunk_pages([(3, text)])
    assert len(chunks) >= 2
    assert all(chunk.page == 3 for chunk in chunks)
    tail = chunks[0].content[-60:]
    assert tail[:30] in chunks[1].content


def test_sample_note_splits_facts_apart():
    chunks = chunk_pages([(None, SAMPLE_PATH.read_text(encoding="utf-8"))])
    assert len(chunks) >= 4
    mara = [chunk for chunk in chunks if "Mara Ellison" in chunk.content]
    budget = [chunk for chunk in chunks if "1.8 million" in chunk.content]
    assert mara and budget
    assert mara[0].chunk_index != budget[0].chunk_index
