"""Liveness for the browser and for Render's health check."""

from __future__ import annotations

from fastapi import APIRouter, Request

from app.config import get_settings
from app.embeddings import EMBEDDING_MODEL
from app.schemas import HealthOut

router = APIRouter(tags=["health"])
settings = get_settings()


@router.get("/", include_in_schema=False)
def root() -> dict[str, str]:
    return {"name": "Atrium", "health": "/health", "docs": "/docs"}


@router.get("/health", response_model=HealthOut)
def health(request: Request) -> HealthOut:
    if settings.atrium_testing:
        database = "skipped"
        model = "skipped"
        status = "ok"
    else:
        database = "ok" if request.app.state.db_ready else "error"
        if request.app.state.model_ready:
            model = "ready"
        elif request.app.state.model_error:
            model = "error"
        else:
            model = "loading"
        status = "ok" if database == "ok" and model != "error" else "degraded"
    return HealthOut(
        status=status,
        database=database,
        model=model,
        embedding_model=EMBEDDING_MODEL,
        llm=settings.groq_model,
        max_upload_mb=settings.max_upload_mb,
        session_ttl_hours=settings.session_ttl_hours,
    )
