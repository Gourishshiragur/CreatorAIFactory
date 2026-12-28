from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import router as api_router
from app.config import ensure_storage_dirs, get_settings
from app.database.session import init_db, session_scope
from app.logging_config import configure_logging
from app.services.bootstrap import seed_defaults
from app.services.scheduler import BackgroundScheduler

logger = logging.getLogger(__name__)
scheduler = BackgroundScheduler()


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    ensure_storage_dirs()
    cfg = get_settings()
    cfg.enforce_zero_budget()
    init_db()
    with session_scope() as db:
        seed_defaults(db)
    if cfg.caif_enable_embedded_worker:
        await scheduler.start()
        logger.info("CAIF embedded persistent scheduler started (concurrency=1, INR 0 mode).")
    try:
        yield
    finally:
        if cfg.caif_enable_embedded_worker:
            await scheduler.stop()
            logger.info("CAIF embedded scheduler stopped cleanly.")


def create_app() -> FastAPI:
    cfg = get_settings()
    app = FastAPI(
        title="Creator AI Factory (CAIF)",
        description="Strict ₹0 hybrid local + free-cloud agentic AI content production & publishing platform.",
        version="1.0.0",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(api_router)
    app.mount("/media-files", StaticFiles(directory=str(cfg.media_dir)), name="media-files")

    @app.exception_handler(Exception)
    async def _unhandled_exception_handler(request: Request, exc: Exception):
        logger.exception("Unhandled exception on %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=500,
            content={
                "detail": f"{type(exc).__name__}: {str(exc)[:300]}",
                "error_type": type(exc).__name__,
                "path": request.url.path,
            },
        )

    return app


app = create_app()
