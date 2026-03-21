"""
WebSocket — Real-time analysis progress stream.
ws://host/api/v1/ws/progress/{submission_id}

Client connects → subscribes to Redis pub/sub channel → receives real-time progress.

Progress event format:
{
    "status": "processing" | "completed" | "failed",
    "step": "validation" | "deterministic_analysis" | "ai_review" | "done",
    "progress": 0-100,
    "score": 75  (only in final "completed" event)
}
"""
from __future__ import annotations

import asyncio
import json

import structlog
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.infrastructure.cache.redis_client import get_redis

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/ws", tags=["websocket"])

TIMEOUT_S = 180   # Max 3 minutes for a single analysis


@router.websocket("/progress/{submission_id}")
async def ws_progress(websocket: WebSocket, submission_id: str):
    """
    Subscribe to real-time progress for a specific submission.
    Closes automatically when analysis completes or times out.
    """
    await websocket.accept()
    log = logger.bind(submission_id=submission_id)
    log.info("ws_client_connected")

    try:
        r = await get_redis()
        pubsub = r.pubsub()
        channel = f"progress:{submission_id}"
        await pubsub.subscribe(channel)

        start = asyncio.get_event_loop().time()

        async for message in pubsub.listen():
            # Timeout guard
            if asyncio.get_event_loop().time() - start > TIMEOUT_S:
                await websocket.send_json({"status": "timeout", "progress": 0})
                break

            if message["type"] != "message":
                continue

            try:
                data = json.loads(message["data"])
            except (json.JSONDecodeError, TypeError):
                continue

            await websocket.send_json(data)
            log.info("ws_event_sent", step=data.get("step"), progress=data.get("progress"))

            # Close when terminal state reached
            if data.get("status") in ("completed", "failed"):
                break

        await pubsub.unsubscribe(channel)
        await pubsub.aclose()

    except WebSocketDisconnect:
        log.info("ws_client_disconnected")
    except Exception as exc:
        log.error("ws_error", error=str(exc))
        try:
            await websocket.send_json({"status": "error", "message": str(exc)})
        except Exception:
            pass
    finally:
        try:
            await websocket.close()
        except Exception:
            pass
