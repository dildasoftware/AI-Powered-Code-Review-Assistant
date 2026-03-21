"""
FastAPI Application — Entry point.
Sets up middleware, routers, lifecycle events, and health endpoints.
"""
from __future__ import annotations

from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import redis.asyncio as redis
from fastapi_limiter import FastAPILimiter

from app.core.config import settings
from app.interfaces.api.v1.router import api_router

logger = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown lifecycle."""
    logger.info(
        "starting_application",
        app=settings.app_name,
        version=settings.version,
        environment=settings.environment,
    )

    # ── Database startup ──────────────────────────────────────────
    try:
        from app.infrastructure.persistence.database import (
            check_db_connection,
            init_db,
        )
        await check_db_connection()
        await init_db()   # Creates tables if DB is available
    except Exception as e:
        logger.warning("db_startup_skipped", reason=str(e))

    # ── Redis Rate Limiting Startup ────────────────────────────────
    try:
        redis_conn = redis.from_url(
            settings.redis_url, 
            encoding="utf-8", 
            decode_responses=True,
            socket_connect_timeout=2
        )
        await FastAPILimiter.init(redis_conn)
        logger.info("rate_limiter_ready")
    except Exception as e:
        logger.warning("rate_limiter_skipped", reason=str(e))

    logger.info("application_ready")
    yield
    try:
        await FastAPILimiter.close()
    except Exception:
        pass
    logger.info("shutting_down_application")


def create_application() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version=settings.version,
        description="AI-Powered Code Review Assistant for Education",
        docs_url="/docs" if not settings.is_production else None,
        redoc_url="/redoc" if not settings.is_production else None,
        lifespan=lifespan,
    )

    # ── CORS ──────────────────────────────────────────────────────
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:3000", "http://localhost:5173", "*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── Global exception handler ──────────────────────────────────
    @app.exception_handler(Exception)
    async def global_exception_handler(request: Request, exc: Exception):
        import traceback
        tb = traceback.format_exc()
        logger.error("unhandled_exception", path=str(request.url), error=str(exc))
        return JSONResponse(
            status_code=500,
            content={"code": "INTERNAL_ERROR", "message": f"Beklenmeyen bir hata oluştu: {str(exc)}\n\n{tb}"}
        )

    # ── Routes ────────────────────────────────────────────────────
    app.include_router(api_router, prefix="/api/v1")

    # ── System endpoints ──────────────────────────────────────────
    @app.get("/health", tags=["system"])
    async def health():
        from app.infrastructure.persistence.database import DB_AVAILABLE
        return {
            "status": "healthy",
            "version": settings.version,
            "database": "connected" if DB_AVAILABLE else "fallback_mode",
        }

    @app.get("/readiness", tags=["system"])
    async def readiness():
        from app.infrastructure.persistence.database import DB_AVAILABLE
        return {
            "status": "ready",
            "db": DB_AVAILABLE,
            "mode": "production" if DB_AVAILABLE else "development_fallback",
        }

    return app


app = create_application()
