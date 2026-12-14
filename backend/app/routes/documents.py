"""Upload, list, and delete session documents."""

from __future__ import annotations

import asyncio
import logging
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Request, Response, UploadFile

from app.chunking import chunk_pages
from app.config import SAMPLE_FILENAME, SAMPLE_PATH, get_settings
from app.deps import library_session, upload_session
from app.files import ALLOWED_EXTENSIONS, extension_of, safe_filename
from app.models import DocumentRecord
from app.parsing import parse_document
from app.sample_index import prepared_sample
from app.schemas import DocumentOut
from app.store import (
    DocumentLimitError,
    delete_document,
    find_by_filename,
    insert_document,
    insert_prepared,
    list_documents,
)

log = logging.getLogger(__name__)
router = APIRouter(prefix="/documents", tags=["documents"])
settings = get_settings()


def _out(document: DocumentRecord) -> DocumentOut:
    return DocumentOut(
        id=document.id,
        filename=document.filename,
        size_bytes=document.size_bytes,
        chunk_count=document.chunk_count,
        created_at=document.created_at,
    )


def _require_model(request: Request) -> None:
    if request.app.state.model_ready:
        return
    if request.app.state.model_error:
        raise HTTPException(status_code=503, detail="The embedding model failed to load.")
    raise HTTPException(
        status_code=503,
        detail="The embedding model is still loading. Try again in a few seconds.",
    )


def _index(session_id: str, filename: str, data: bytes) -> DocumentOut:
    try:
        pages = parse_document(filename, data)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    chunks = chunk_pages(pages)
    if not chunks:
        raise HTTPException(status_code=400, detail="No readable text found in that file.")
    if len(chunks) > settings.max_chunks_per_file:
        raise HTTPException(
            status_code=400,
            detail="That document is too long for this demo. Try a shorter file.",
        )
    try:
        document = insert_document(
            session_id,
            filename,
            len(data),
            chunks,
            max_documents=settings.max_documents_per_session,
        )
    except DocumentLimitError as exc:
        raise HTTPException(
            status_code=400,
            detail=f"This session already has {exc.limit} documents. Delete one to add another.",
        ) from exc
    except RuntimeError as exc:
        log.exception("failed to index %s", filename)
        raise HTTPException(
            status_code=503,
            detail="Could not embed that file. The model may still be loading.",
        ) from exc
    log.info("indexed %s (%s chunks, %s bytes)", filename, document.chunk_count, len(data))
    return _out(document)


@router.get("", response_model=list[DocumentOut])
def get_documents(session_id: str = Depends(library_session)) -> list[DocumentOut]:
    return [_out(document) for document in list_documents(session_id)]


@router.post("", response_model=DocumentOut)
async def upload_document(
    request: Request,
    file: UploadFile = File(...),
    session_id: str = Depends(upload_session),
) -> DocumentOut:
    filename = safe_filename(file.filename)
    if extension_of(filename) not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail="Upload a PDF, .txt, or .md file.")
    data = await file.read(settings.max_upload_bytes + 1)
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"Files must be {settings.max_upload_mb} MB or smaller.",
        )
    if not data:
        raise HTTPException(status_code=400, detail="That file is empty.")
    _require_model(request)
    return await asyncio.to_thread(_index, session_id, filename, data)


@router.post("/sample", response_model=DocumentOut)
async def load_sample(
    request: Request,
    session_id: str = Depends(upload_session),
) -> DocumentOut:
    existing = await asyncio.to_thread(find_by_filename, session_id, SAMPLE_FILENAME)
    if existing:
        return _out(existing)
    prepared = prepared_sample()
    if prepared is not None:
        data, chunks, vectors = prepared
        try:
            document = await asyncio.to_thread(
                insert_prepared,
                session_id,
                SAMPLE_FILENAME,
                len(data),
                chunks,
                vectors,
                max_documents=settings.max_documents_per_session,
            )
        except DocumentLimitError as exc:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"This session already has {exc.limit} documents. "
                    "Delete one to add another."
                ),
            ) from exc
        log.info("loaded precomputed sample (%s chunks)", document.chunk_count)
        return _out(document)
    if not SAMPLE_PATH.is_file():
        raise HTTPException(status_code=500, detail="The sample document is missing on the server.")
    _require_model(request)
    data = SAMPLE_PATH.read_bytes()
    return await asyncio.to_thread(_index, session_id, SAMPLE_FILENAME, data)


@router.delete("/{document_id}", status_code=204)
def remove_document(
    document_id: UUID,
    session_id: str = Depends(library_session),
) -> Response:
    if not delete_document(session_id, document_id):
        raise HTTPException(status_code=404, detail="Document not found in this session.")
    return Response(status_code=204)
