import structlog
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.terminal_service import TerminalService

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/terminal", tags=["Terminal"])
terminal_service = TerminalService()

@router.websocket("/{workspace_id}")
async def terminal_endpoint(websocket: WebSocket, workspace_id: str):
    """Provides an interactive TTY session connected to the workspace's Docker container."""
    try:
        await terminal_service.connect(websocket, workspace_id)
    except WebSocketDisconnect:
        logger.info("terminal_disconnected", workspace_id=workspace_id)
    except Exception as e:
        logger.error("terminal_error", workspace_id=workspace_id, error=str(e))
