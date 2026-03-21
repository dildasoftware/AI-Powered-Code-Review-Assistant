"""
WebSocket progress tracking — F0-5 Faza 0

Provides a WebSocket endpoint that frontend clients can connect to.
When an analysis is running, the orchestrator broadcasts progress events.
"""
from __future__ import annotations

import asyncio
import json
from typing import Dict, List

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

router = APIRouter(prefix="/ws", tags=["websocket"])


class ConnectionManager:
    def __init__(self):
        # Map submission_id to a list of active websocket connections
        self.active_connections: Dict[str, List[WebSocket]] = {}

    async def connect(self, websocket: WebSocket, submission_id: str):
        await websocket.accept()
        if submission_id not in self.active_connections:
            self.active_connections[submission_id] = []
        self.active_connections[submission_id].append(websocket)

    def disconnect(self, websocket: WebSocket, submission_id: str):
        if submission_id in self.active_connections:
            if websocket in self.active_connections[submission_id]:
                self.active_connections[submission_id].remove(websocket)
            if not self.active_connections[submission_id]:
                del self.active_connections[submission_id]

    async def broadcast_progress(self, submission_id: str, step: str, progress: int):
        if submission_id in self.active_connections:
            message = json.dumps({"step": step, "progress": progress})
            disconnected = []
            for connection in self.active_connections[submission_id]:
                try:
                    await connection.send_text(message)
                except Exception:
                    disconnected.append(connection)
            
            for d in disconnected:
                self.disconnect(d, submission_id)


manager = ConnectionManager()


@router.websocket("/progress/{submission_id}")
async def websocket_progress_endpoint(websocket: WebSocket, submission_id: str):
    await manager.connect(websocket, submission_id)
    try:
        while True:
            # Keep connection alive
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket, submission_id)
    except Exception:
        manager.disconnect(websocket, submission_id)
