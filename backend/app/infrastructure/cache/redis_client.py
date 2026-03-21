"""
Redis Client — Cache + pub/sub for WebSocket progress events.
"""
from __future__ import annotations

import json
from typing import Any

import redis.asyncio as aioredis
import structlog

from app.core.config import settings

logger = structlog.get_logger(__name__)

# Singleton async Redis client
_redis_client: aioredis.Redis | None = None


async def get_redis() -> aioredis.Redis:
    global _redis_client
    if _redis_client is None:
        _redis_client = aioredis.from_url(
            settings.redis_url,
            encoding="utf-8",
            decode_responses=True,
            socket_connect_timeout=5,
            socket_timeout=5,
            retry_on_timeout=True,
        )
    return _redis_client


class RedisClient:
    """
    Typed async Redis wrapper.
    - Simple key/value cache (with TTL)
    - Pub/sub for WebSocket progress
    """

    async def get(self, key: str) -> str | None:
        try:
            r = await get_redis()
            return await r.get(key)
        except Exception as exc:
            logger.warning("redis_get_failed", key=key, error=str(exc))
            return None

    async def set(self, key: str, value: str, ttl_seconds: int = 3600) -> None:
        try:
            r = await get_redis()
            await r.set(key, value, ex=ttl_seconds)
        except Exception as exc:
            logger.warning("redis_set_failed", key=key, error=str(exc))

    async def get_json(self, key: str) -> Any | None:
        raw = await self.get(key)
        if raw is None:
            return None
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return None

    async def set_json(self, key: str, value: Any, ttl_seconds: int = 3600) -> None:
        await self.set(key, json.dumps(value, default=str), ttl_seconds)

    async def delete(self, key: str) -> None:
        try:
            r = await get_redis()
            await r.delete(key)
        except Exception as exc:
            logger.warning("redis_delete_failed", key=key, error=str(exc))

    async def publish_progress(self, submission_id: str, event: dict) -> None:
        """Publish a progress event for WebSocket subscribers."""
        try:
            r = await get_redis()
            channel = f"progress:{submission_id}"
            await r.publish(channel, json.dumps(event, default=str))
        except Exception as exc:
            logger.warning("redis_publish_failed", submission_id=submission_id, error=str(exc))

    async def health_check(self) -> bool:
        try:
            r = await get_redis()
            await r.ping()
            return True
        except Exception:
            return False


# Singleton
redis_client = RedisClient()
