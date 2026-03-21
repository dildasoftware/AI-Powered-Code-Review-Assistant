"""
Database session management — async SQLAlchemy engine.

Design:
  - DB_AVAILABLE flag set on startup by checking connection.
  - If DB is reachable → full persistence mode.
  - If DB is down      → graceful fallback (in-memory), logs warning.
  - Never crashes the application due to DB issues.
"""
from __future__ import annotations

import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings

logger = logging.getLogger(__name__)

# ── Engine ────────────────────────────────────────────────────────────────────
engine = create_async_engine(
    settings.database_url,
    pool_size=5,
    max_overflow=10,
    pool_pre_ping=True,
    pool_recycle=3600,
    echo=False,  # Set True to debug SQL
    connect_args={"server_settings": {"application_name": "ai_code_review"}},
)

AsyncSessionLocal = async_sessionmaker(
    engine,
    expire_on_commit=False,
    class_=AsyncSession,
)

# ── DB availability flag ──────────────────────────────────────────────────────
DB_AVAILABLE: bool = False


async def check_db_connection() -> bool:
    """
    Probe the database connection. Called on startup.
    Sets DB_AVAILABLE global flag.
    """
    global DB_AVAILABLE
    try:
        async with engine.begin() as conn:
            await conn.execute(__import__("sqlalchemy").text("SELECT 1"))
        DB_AVAILABLE = True
        logger.info("✅ PostgreSQL bağlantısı kuruldu")
    except Exception as e:
        DB_AVAILABLE = False
        logger.warning(f"⚠️  PostgreSQL bağlanamadı — in-memory mod aktif. Hata: {e}")
    return DB_AVAILABLE


async def init_db() -> None:
    """
    Create all tables if they don't exist.
    Called on startup when DB is available.
    Alembic handles schema migrations in production.
    """
    if not DB_AVAILABLE:
        return
    try:
        from app.infrastructure.persistence.models import Base
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        logger.info("✅ DB tabloları oluşturuldu / doğrulandı")
    except Exception as e:
        logger.error(f"DB init hatası: {e}")


# ── Session dependency ────────────────────────────────────────────────────────
async def get_db_session() -> AsyncGenerator[Optional[AsyncSession], None]:
    """
    FastAPI dependency.
    Yields a real AsyncSession if DB is available, else yields None.
    Endpoints must handle None gracefully.
    """
    if not DB_AVAILABLE:
        yield None
        return

    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
