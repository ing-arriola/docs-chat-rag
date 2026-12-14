"""Atrium API. Embeddings stay local; the language model is Groq."""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app import __version__
from app.config import get_settings
from app.deps import client_ip
from app.embeddings import get_embeddings
from app.rate_limit import IP_LIMIT, IP_WINDOW_SECONDS, ip_limiter
from app.routes import chat, documents, health
from app.store import close_pool, database_ready, delete_expired, init_pool, migrate

settings = get_settings()
log = logging.getLogger(__name__)

OPEN_PATHS = {"/", "/health", "/docs", "/openapi.json", "/redoc"}


def _connect_database() -> None:
    init_pool(settings.database_url)
    migrate()


async def _warm_model(app: FastAPI) -> None:
    try:
        await asyncio.to_thread(get_embeddings)
    except asyncio.CancelledError:
        raise
    except Exception:
        log.exception("embedding model failed to load")
        app.state.model_error = "failed"
        return
    app.state.model_ready = True
    app.state.model_error = None
    log.info("embedding model ready")


async def _database_loop(app: FastAPI) -> None:
    while True:
        if not app.state.db_ready:
            if not settings.database_url:
                log.error("DATABASE_URL is not set")
                await asyncio.sleep(30)
                continue
            try:
                await asyncio.to_thread(_connect_database)
            except asyncio.CancelledError:
                raise
            except Exception:
                log.exception("database init failed")
                app.state.db_ready = False
                await asyncio.sleep(30)
                continue
            app.state.db_ready = True
            log.info("database ready")
        try:
            removed = await asyncio.to_thread(delete_expired, settings.session_ttl_hours)
            if removed:
                log.info("removed %s expired sessions", removed)
            await asyncio.sleep(15 * 60)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("session cleanup failed")
            app.state.db_ready = database_ready()
            await asyncio.sleep(60)


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.db_ready = False
    app.state.model_ready = False
    app.state.model_error = None
    if settings.atrium_testing:
        yield
        return
    model_task = asyncio.create_task(_warm_model(app))
    database_task = asyncio.create_task(_database_loop(app))
    try:
        yield
    finally:
        model_task.cancel()
        database_task.cancel()
        close_pool()


def create_app() -> FastAPI:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    app = FastAPI(
        title="Atrium",
        summary="Session-scoped RAG. Answers come only from documents in the caller's session.",
        version=__version__,
        lifespan=lifespan,
    )
    app.state.db_ready = False
    app.state.model_ready = False
    app.state.model_error = None

    @app.middleware("http")
    async def guard(request: Request, call_next):
        path = request.url.path
        if (
            not settings.atrium_testing
            and request.method != "OPTIONS"
            and path not in OPEN_PATHS
        ):
            if not ip_limiter.allow(
                client_ip(request),
                limit=IP_LIMIT,
                window_seconds=IP_WINDOW_SECONDS,
            ):
                return JSONResponse(
                    {"detail": "Too many requests. Wait a moment and try again."},
                    status_code=429,
                    headers={"Retry-After": "60"},
                )
        if request.method == "POST" and path == "/documents":
            raw_length = request.headers.get("content-length")
            if raw_length and raw_length.isdigit():
                allowed = settings.max_upload_bytes + (256 * 1024)
                if int(raw_length) > allowed:
                    return JSONResponse(
                        {"detail": f"Files must be {settings.max_upload_mb} MB or smaller."},
                        status_code=413,
                    )
        if path == "/chat":
            raw_length = request.headers.get("content-length")
            if raw_length and raw_length.isdigit() and int(raw_length) > 200_000:
                return JSONResponse({"detail": "Request is too large."}, status_code=413)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "DENY"
        return response

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origin_list,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "X-Session-Id"],
        max_age=600,
    )
    app.include_router(health.router)
    app.include_router(documents.router)
    app.include_router(chat.router)
    return app


app = create_app()
