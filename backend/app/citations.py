"""Labels and context blocks shown to the model and the UI."""

from __future__ import annotations

import re

from app.models import Hit


def citation_label(filename: str, page: int | None, chunk_index: int) -> str:
    if page is not None:
        return f"{filename}, p. {page}"
    return f"{filename}, chunk {chunk_index + 1}"


def snippet(text: str, limit: int = 420) -> str:
    compact = re.sub(r"\s+", " ", text).strip()
    if len(compact) <= limit:
        return compact
    return compact[: limit - 1].rstrip() + "…"


def format_context(hits: list[Hit]) -> str:
    if not hits:
        return "No passages were retrieved."
    blocks: list[str] = []
    for hit in hits:
        label = citation_label(hit.filename, hit.page, hit.chunk_index)
        blocks.append(f"[{label}]\n{hit.content}")
    return "\n\n".join(blocks)
