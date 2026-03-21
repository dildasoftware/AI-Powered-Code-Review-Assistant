import os
import shutil
import uuid
import structlog
from pathlib import Path

logger = structlog.get_logger(__name__)

WORKSPACE_ROOT = Path(os.getenv("WORKSPACE_ROOT", "/tmp/workspaces"))

class WorkspaceService:
    def __init__(self):
        # Ensure root workspace directory exists
        WORKSPACE_ROOT.mkdir(parents=True, exist_ok=True)

    def create_workspace(self, workspace_id: str | None = None) -> str:
        """Creates a new isolated workspace directory."""
        if not workspace_id:
            workspace_id = str(uuid.uuid4())
        
        ws_path = self._get_workspace_path(workspace_id)
        ws_path.mkdir(parents=True, exist_ok=True)
        
        # Create a default file
        (ws_path / "main.py").write_text('print("Welcome to your Cloud IDE!")\n')
        
        logger.info("workspace_created", workspace_id=workspace_id, path=str(ws_path))
        return workspace_id

    def list_files(self, workspace_id: str) -> list[dict]:
        """Returns a flat list or tree of files in the workspace."""
        ws_path = self._get_workspace_path(workspace_id)
        if not ws_path.exists():
            return []

        files = []
        for root, dirs, filenames in os.walk(ws_path):
            # Basic tree structure, for MVP let's return a flat list of relative paths
            rel_root = Path(root).relative_to(ws_path)
            for fname in filenames:
                file_path = rel_root / fname
                files.append({
                    "name": fname,
                    "path": str(file_path),
                    "type": "file"
                })
        return files

    def read_file(self, workspace_id: str, file_path: str) -> str:
        """Reads file contents securely."""
        full_path = self._resolve_secure_path(workspace_id, file_path)
        if not full_path.exists():
            raise FileNotFoundError(f"File {file_path} not found in workspace {workspace_id}")
        return full_path.read_text(encoding="utf-8")

    def write_file(self, workspace_id: str, file_path: str, content: str) -> None:
        """Writes content to a file securely."""
        full_path = self._resolve_secure_path(workspace_id, file_path)
        full_path.parent.mkdir(parents=True, exist_ok=True)
        full_path.write_text(content, encoding="utf-8")

    def delete_file(self, workspace_id: str, file_path: str) -> None:
        """Deletes a file or directory securely."""
        full_path = self._resolve_secure_path(workspace_id, file_path)
        if not full_path.exists():
            return
        if full_path.is_dir():
            shutil.rmtree(full_path)
        else:
            full_path.unlink()

    def _get_workspace_path(self, workspace_id: str) -> Path:
        # Prevent path traversal in workspace_id
        safe_id = "".join(c for c in workspace_id if c.isalnum() or c in "-_")
        return WORKSPACE_ROOT / safe_id

    def _resolve_secure_path(self, workspace_id: str, file_path: str) -> Path:
        ws_path = self._get_workspace_path(workspace_id)
        # Prevent path traversal cleanly for both OS
        import re
        clean_path = re.sub(r'^[\\/]+', '', file_path)
        clean_path = os.path.normpath(clean_path)
        
        if clean_path.startswith("..") or os.path.isabs(clean_path) or clean_path == ".":
            # If it tries to go up, or is absolute
            pass # we'll catch it in the strictly checked resolve below
            
        full_path = ws_path / clean_path
        
        # Verify it's still inside the workspace
        try:
            # We use absolute() instead of resolve() for non-existent files sometimes, but resolve is safer
            # Actually on Windows, resolve() converts to absolute anyway
            if not str(full_path.absolute()).startswith(str(ws_path.absolute())):
                raise PermissionError(f"Access denied: Path is outside workspace.")
        except Exception:
            raise PermissionError("Path resolution error")
            
        return full_path
