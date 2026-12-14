"""Turn an upload into page-tagged text."""

from __future__ import annotations

import io

from app.files import ALLOWED_EXTENSIONS, extension_of

MAX_PDF_PAGES = 200


def parse_document(filename: str, data: bytes) -> list[tuple[int | None, str]]:
    extension = extension_of(filename)
    if extension not in ALLOWED_EXTENSIONS:
        raise ValueError("Upload a PDF, .txt, or .md file.")
    if extension == ".pdf":
        return _parse_pdf(data)
    if b"\x00" in data:
        raise ValueError("That text file looks binary.")
    text = data.decode("utf-8", errors="replace").strip()
    if not text:
        return []
    return [(None, text)]


def _parse_pdf(data: bytes) -> list[tuple[int | None, str]]:
    from pypdf import PdfReader

    try:
        reader = PdfReader(io.BytesIO(data))
    except Exception as exc:
        raise ValueError("Could not read that PDF.") from exc
    if getattr(reader, "is_encrypted", False):
        raise ValueError("Encrypted PDFs are not supported.")
    page_count = len(reader.pages)
    if page_count > MAX_PDF_PAGES:
        raise ValueError(f"PDFs are limited to {MAX_PDF_PAGES} pages in this demo.")
    pages: list[tuple[int | None, str]] = []
    for number, page in enumerate(reader.pages, start=1):
        try:
            text = page.extract_text() or ""
        except Exception as exc:
            raise ValueError(f"Could not read page {number} of that PDF.") from exc
        cleaned = text.strip()
        if cleaned:
            pages.append((number, cleaned))
    return pages
