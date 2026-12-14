"""Request dependencies: session header, database, and route limits."""

from __future__ import annotations

from fastapi import Header, HTTPException

from app.config import get_settings
from app.files import valid_session_id
from app.rate_limit import CHAT_LIMIT, UPLOAD_LIMIT, route_limiter
from app.store import ensure_database, touch_session

settings = get_settings()


def client_ip(request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[0].strip()[:64] or "unknown"
    client = getattr(request, "client", None)
    host = getattr(client, "host", None) if client else None
    return host or "unknown"


def require_session(x_session_id: str | None = Header(default=None)) -> str:
    if not x_session_id or not valid_session_id(x_session_id):
        raise HTTPException(
            status_code=400,
            detail="Send a valid X-Session-Id header (UUID).",
        )
    return x_session_id.lower()


def _ensure_database(session_id: str) -> str:
    if settings.atrium_testing:
        raise HTTPException(status_code=503, detail="The database is not ready yet.")
    try:
        # Neon free compute may be suspended. Wait here instead of failing the click.
        ensure_database(settings.database_url)
        touch_session(session_id)
    except Exception as exc:
        raise HTTPException(status_code=503, detail="The database is not ready yet.") from exc
    return session_id


def _limit(kind: str, session_id: str, limit: int, message: str) -> None:
    if settings.atrium_testing:
        return
    if not route_limiter.allow(f"{kind}:{session_id}", limit=limit, window_seconds=60):
        raise HTTPException(
            status_code=429,
            detail=message,
            headers={"Retry-After": "60"},
        )


def library_session(x_session_id: str | None = Header(default=None)) -> str:
    return _ensure_database(require_session(x_session_id))


def upload_session(x_session_id: str | None = Header(default=None)) -> str:
    session_id = require_session(x_session_id)
    _limit("upload", session_id, UPLOAD_LIMIT, "Too many uploads. Wait a minute and try again.")
    return _ensure_database(session_id)


def chat_session(x_session_id: str | None = Header(default=None)) -> str:
    session_id = require_session(x_session_id)
    _limit("chat", session_id, CHAT_LIMIT, "Too many questions. Wait a minute and try again.")
    return _ensure_database(session_id)
