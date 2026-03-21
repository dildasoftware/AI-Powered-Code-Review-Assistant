import structlog
from fastapi import APIRouter, HTTPException, Path, Body

from app.core.workspace import WorkspaceService

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/workspaces", tags=["Workspace"])
workspace_service = WorkspaceService()


@router.post("", summary="Create a new workspace")
async def create_workspace():
    """Initializes a new workspace and returns its ID."""
    try:
        ws_id = workspace_service.create_workspace()
        return {"workspace_id": ws_id}
    except Exception as e:
        logger.error("workspace_creation_failed", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to create workspace")


@router.get("/{workspace_id}/files", summary="List files in a workspace")
async def list_files(workspace_id: str = Path(...)):
    """Returns a flat list of files in the workspace."""
    try:
        files = workspace_service.list_files(workspace_id)
        return {"files": files}
    except Exception as e:
        logger.error("workspace_list_failed", workspace_id=workspace_id, error=str(e))
        raise HTTPException(status_code=500, detail="Failed to list workspace files")


@router.get("/{workspace_id}/file", summary="Read a specific file")
async def read_file(workspace_id: str = Path(...), filepath: str = ""):
    """Reads the contents of a file."""
    if not filepath:
        raise HTTPException(status_code=400, detail="Query parameter 'filepath' is required")
    try:
        content = workspace_service.read_file(workspace_id, filepath)
        return {"content": content}
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="File not found")
    except PermissionError:
        raise HTTPException(status_code=403, detail="Access denied")
    except Exception as e:
        logger.error("workspace_read_failed", workspace_id=workspace_id, filepath=filepath, error=str(e))
        raise HTTPException(status_code=500, detail="Failed to read file")


@router.put("/{workspace_id}/file", summary="Write to a specific file")
async def write_file(
    workspace_id: str = Path(...),
    filepath: str = Body(..., embed=True),
    content: str = Body(..., embed=True)
):
    """Writes content to a file. Creates it if it doesn't exist."""
    try:
        workspace_service.write_file(workspace_id, filepath, content)
        return {"status": "success"}
    except PermissionError:
        raise HTTPException(status_code=403, detail="Access denied")
    except Exception as e:
        logger.error("workspace_write_failed", workspace_id=workspace_id, filepath=filepath, error=str(e))
        raise HTTPException(status_code=500, detail="Failed to write file")


@router.delete("/{workspace_id}/file", summary="Delete a specific file")
async def delete_file(
    workspace_id: str = Path(...),
    filepath: str = Body(..., embed=True)
):
    """Deletes a file or directory."""
    try:
        workspace_service.delete_file(workspace_id, filepath)
        return {"status": "success"}
    except PermissionError:
        raise HTTPException(status_code=403, detail="Access denied")
    except Exception as e:
        logger.error("workspace_delete_failed", workspace_id=workspace_id, filepath=filepath, error=str(e))
        raise HTTPException(status_code=500, detail="Failed to delete file")
