import asyncio
import os
import structlog
from pathlib import Path
from fastapi import WebSocket, WebSocketDisconnect
try:
    import docker
    DOCKER_AVAILABLE = True
except ImportError:
    DOCKER_AVAILABLE = False

logger = structlog.get_logger(__name__)

WORKSPACE_ROOT = Path(os.getenv("WORKSPACE_ROOT", "/tmp/workspaces"))
DOCKER_IMAGE = "codereview-sandbox:latest"

class TerminalService:
    def __init__(self):
        self.client = None
        if DOCKER_AVAILABLE:
            try:
                self.client = docker.from_env()
                self.client.ping()
            except Exception as e:
                logger.warning("docker_unavailable_terminal", error=str(e))
                self.client = None

    def _ensure_container(self, workspace_id: str):
        if not self.client:
            raise RuntimeError("Docker is not available")
            
        container_name = f"workspace_{workspace_id}"
        
        try:
            container = self.client.containers.get(container_name)
            if container.status != "running":
                container.start()
            return container
        except docker.errors.NotFound:
            # Mount the workspace dir into /app
            ws_path = WORKSPACE_ROOT / workspace_id
            ws_path.mkdir(parents=True, exist_ok=True)
            
            # Start a long-running container
            container = self.client.containers.run(
                image=DOCKER_IMAGE,
                name=container_name,
                command="tail -f /dev/null",  # Keeps it alive
                detach=True,
                tty=True,
                working_dir="/app",
                volumes={
                    str(ws_path.absolute()): {'bind': '/app', 'mode': 'rw'}
                },
                mem_limit="256m",
                # Don't strictly disable network yet if we want them to npm install, 
                # but for safety we could. Let's leave it default for a true IDE experience.
            )
            return container

    async def connect(self, websocket: WebSocket, workspace_id: str):
        """Connects a WebSocket to an interactive shell in the workspace container."""
        await websocket.accept()
        
        if not self.client:
            await self._connect_local_subprocess(websocket, workspace_id)
            return

    async def _connect_local_subprocess(self, websocket: WebSocket, workspace_id: str):
        """Fallback local terminal using standard subprocess and threads for Windows compatibility."""
        import platform
        import subprocess
        
        ws_path = WORKSPACE_ROOT / workspace_id
        ws_path.mkdir(parents=True, exist_ok=True)
        shell_cmd = ["cmd.exe"] if platform.system() == "Windows" else ["/bin/bash"]

        try:
            # PTY simulation with standard pipes
            process = subprocess.Popen(
                shell_cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                cwd=str(ws_path),
                bufsize=0, # Unbuffered
                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0) if platform.system() == "Windows" else 0
            )
            
            await websocket.send_text(f"\x1b[33m[*] Sistemde Docker bulunamadı. Yerel terminal ({shell_cmd[0]}) başlatıldı...\x1b[0m\r\n\r\n")

            async def read_from_pty():
                loop = asyncio.get_event_loop()
                while True:
                    try:
                        # Read 1 byte at a time or in small chunks natively to avoid block-buffering deadlocks
                        data = await loop.run_in_executor(None, process.stdout.read, 1024)
                        if not data:
                            break
                        text = data.decode('utf-8', errors='replace')
                        text = text.replace('\r\n', '\n').replace('\n', '\r\n')
                        await websocket.send_text(text)
                    except Exception as e:
                        logger.warning("local_pty_read_error", error=str(e))
                        break

            async def write_to_pty():
                try:
                    while True:
                        data = await websocket.receive_text()
                        if process.stdin:
                            process.stdin.write(data.encode('utf-8'))
                            process.stdin.flush()
                except WebSocketDisconnect:
                    pass
                except Exception as e:
                    logger.warning("local_pty_write_error", error=str(e))

            read_task = asyncio.create_task(read_from_pty())
            write_task = asyncio.create_task(write_to_pty())
            
            done, pending = await asyncio.wait(
                [read_task, write_task],
                return_when=asyncio.FIRST_COMPLETED
            )
            
            for task in pending:
                task.cancel()
                
            if process.poll() is None:
                process.terminate()

        except Exception as e:
            logger.error("local_terminal_failed", error=str(e))
            try:
                await websocket.send_text(f"\r\n[Hata] Yerel terminal başlatılamadı: {str(e)}\r\n")
                await websocket.close()
            except:
                pass


        try:
            container = self._ensure_container(workspace_id)
            
            # Create an exec instance
            # We use sh because alpine might not have bash
            exec_instance = self.client.api.exec_create(
                container.id,
                cmd=["/bin/sh"],
                stdin=True,
                stdout=True,
                stderr=True,
                tty=True
            )
            
            # Get the socket connected to the exec instance
            sock = self.client.api.exec_start(
                exec_instance["Id"],
                detach=False,
                tty=True,
                socket=True
            )
            
            # Set socket to non-blocking
            sock._sock.setblocking(False)
            
            async def read_from_pty():
                loop = asyncio.get_event_loop()
                while True:
                    try:
                        # Yield to event loop, wait for data
                        data = await loop.sock_recv(sock._sock, 1024)
                        if not data:
                            break
                        await websocket.send_text(data.decode('utf-8', errors='replace'))
                    except Exception as e:
                        logger.warning("pty_read_error", error=str(e))
                        break
            
            async def write_to_pty():
                loop = asyncio.get_event_loop()
                try:
                    while True:
                        data = await websocket.receive_text()
                        await loop.sock_sendall(sock._sock, data.encode('utf-8'))
                except WebSocketDisconnect:
                    pass
                except Exception as e:
                    logger.warning("pty_write_error", error=str(e))

            # Run both tasks concurrently
            read_task = asyncio.create_task(read_from_pty())
            write_task = asyncio.create_task(write_to_pty())
            
            done, pending = await asyncio.wait(
                [read_task, write_task],
                return_when=asyncio.FIRST_COMPLETED
            )
            
            for task in pending:
                task.cancel()
                
        except Exception as e:
            logger.error("terminal_session_failed", error=str(e))
            try:
                await websocket.send_text(f"\r\nERROR: {str(e)}\r\n")
                await websocket.close()
            except:
                pass
        finally:
            try:
                # sock.close() is handled by docker-py or GC usually, but good to be safe
                sock.close()
            except:
                pass
