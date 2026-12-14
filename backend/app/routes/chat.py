"""Streaming answers grounded in the caller's documents."""

from __future__ import annotations

import asyncio
import json
import logging

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse

from app.chain import build_answer_chain, get_llm, prepare_inputs, to_messages
from app.citations import snippet
from app.config import get_settings
from app.deps import chat_session
from app.models import Hit
from app.schemas import ChatRequest, SourceOut
from app.store import count_documents, search

log = logging.getLogger(__name__)
router = APIRouter(tags=["chat"])
settings = get_settings()


def _sse(event: str, payload: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(payload)}\n\n"


def _source(hit: Hit) -> dict:
    return SourceOut(
        document_id=hit.document_id,
        filename=hit.filename,
        page=hit.page,
        chunk_index=hit.chunk_index,
        snippet=snippet(hit.content),
        score=round(float(hit.score), 4),
    ).model_dump(mode="json")


def _retrieve(session_id: str, message: str) -> list[Hit] | None:
    if count_documents(session_id) == 0:
        return None
    return search(session_id, message, k=5)


@router.post("/chat")
async def chat(
    body: ChatRequest,
    request: Request,
    session_id: str = Depends(chat_session),
) -> StreamingResponse:
    message = body.message.strip()
    if not message:
        raise HTTPException(status_code=400, detail="Write a question first.")
    if not settings.groq_api_key:
        raise HTTPException(status_code=503, detail="GROQ_API_KEY is not configured on the server.")
    if not request.app.state.model_ready:
        detail = (
            "The embedding model failed to load."
            if request.app.state.model_error
            else "The embedding model is still loading. Try again in a few seconds."
        )
        raise HTTPException(status_code=503, detail=detail)

    hits = await asyncio.to_thread(_retrieve, session_id, message)
    if hits is None:
        raise HTTPException(
            status_code=400,
            detail="Upload a document first, or load the sample note.",
        )
    log.info("chat session=%s hits=%s", session_id[:8], len(hits))
    prepared = prepare_inputs(message, to_messages(body.history), hits)

    async def events():
        yield _sse("sources", {"sources": [_source(hit) for hit in hits]})
        try:
            chain = build_answer_chain(get_llm())
            async for token in chain.astream(prepared):
                if token:
                    yield _sse("token", {"text": token})
            yield _sse("done", {})
        except Exception:
            log.exception("generation failed")
            yield _sse(
                "error",
                {
                    "message": (
                        "The model request failed. Check GROQ_API_KEY and GROQ_MODEL, "
                        "then try again."
                    )
                },
            )

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
