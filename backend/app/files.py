"""Session ids and upload names."""

from __future__ import annotations

import re
from pathlib import Path

SESSION_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$",
    re.IGNORECASE,
)
ALLOWED_EXTENSIONS = {".pdf", ".txt", ".md", ".markdown"}


def valid_session_id(value: str) -> bool:
    return bool(SESSION_RE.fullmatch(value.strip()))


def safe_filename(name: str | None) -> str:
    base = Path(name or "").name.replace("\x00", "").replace("\\", "_")
    cleaned = re.sub(r"[^A-Za-z0-9._ -]+", "_", base).strip(" ")
    if cleaned in {"", ".", ".."}:
        return "document"
    return cleaned[:180]


def extension_of(name: str) -> str:
    return Path(name).suffix.lower()
