"""Split parsed pages into retrieval chunks, keeping page numbers."""

from __future__ import annotations

from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.models import ChunkDraft

CHUNK_SIZE = 900
CHUNK_OVERLAP = 150


def chunk_pages(pages: list[tuple[int | None, str]]) -> list[ChunkDraft]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    drafts: list[ChunkDraft] = []
    index = 0
    for page, text in pages:
        for part in splitter.split_text(text):
            cleaned = part.strip()
            if not cleaned:
                continue
            drafts.append(ChunkDraft(content=cleaned, page=page, chunk_index=index))
            index += 1
    return drafts
