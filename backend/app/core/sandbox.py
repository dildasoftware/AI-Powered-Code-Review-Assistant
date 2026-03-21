import asyncio
import tempfile
import os
import time
import structlog
import subprocess
from typing import Dict, Any

try:
    import docker
    DOCKER_AVAILABLE = True
except ImportError:
    DOCKER_AVAILABLE = False

logger = structlog.get_logger(__name__)

class SandboxService:
    """
    Executes student code in an isolated environment.
    Priority 1: Docker (Secure isolation)
    Priority 2: Subprocess (Local fallback)
    """
    
    def __init__(self, timeout: int = 5):
        self.timeout = timeout
        self.client = None
        if DOCKER_AVAILABLE:
            try:
                self.client = docker.from_env()
                # Check if Docker is actually responsive
                self.client.ping()
            except Exception as e:
                logger.warning("docker_ping_failed", error=str(e))
                self.client = None

    async def run_code(self, code: str, language: str) -> Dict[str, Any]:
        """Runs the code and returns the execution result."""
        lang = language.lower()
        start_time = time.time()
        
        # ── Polyfills (Input Handling) ─────────────────────────────
        if lang == "python":
            wrapped_code = f"def input(msg=''):\n    print(msg, end='', flush=True)\n    raise EOFError('INTERACTIVE_INPUT_REQUIRED')\n\n{code}"
            filename = "solution.py"
        elif lang == "javascript":
            wrapped_code = f"const prompt = (msg) => {{ console.log(msg); throw new Error('INTERACTIVE_INPUT_REQUIRED'); }};\nconst alert = (msg) => console.log('[ALERT]: ' + msg);\n\n{code}"
            filename = "solution.js"
        else:
            return self._error_result(f"Language {language} is not supported.", lang)

        # ── 1. Try Docker Execution (Preferred) ────────────────────
        result = None
        # TEMPORARILY DISABLED DOCKER TO DEBUG API HANG
        # if self.client:
        #     try:
        #         result = await self._run_in_docker(wrapped_code, lang, filename, start_time)
        #     except Exception as e:
        #         logger.error("docker_execution_failed", error=str(e))
        #         # Fall through to subprocess

        # ── 2. Fallback to Subprocess (Local) ──────────────────────
        if not result:
            result = await self._run_in_subprocess(wrapped_code, lang, filename, start_time)

        # ── 3. Format Interactive Execution ────────────────────────
        out_str = str(result.get("output", ""))
        err_str = str(result.get("error", ""))
        if "INTERACTIVE_INPUT_REQUIRED" in out_str or "INTERACTIVE_INPUT_REQUIRED" in err_str:
            run_cmd = "python main.py" if lang == "python" else "node main.js"
            msg = f"\n\n[Sistem]: Analiz panelinde klavye girişi yapılamaz.\nBu kodu oynamak/test etmek için üstteki '💬 Terminal' butonuna tıklayıp '{run_cmd}' komutunu çalıştırınız."
            
            # Clean up the output string to strip ugly stacktraces
            clean_out = out_str.split("INTERACTIVE_INPUT_REQUIRED")[0].replace("EOFError: ", "").replace("Error: ", "")
            
            result["success"] = False
            result["output"] = clean_out.strip() + msg
            result["error"] = ""

        return result

    async def _run_in_docker(self, code: str, lang: str, filename: str, start_time: float) -> Dict[str, Any]:
        """Runs code inside a secure Docker container."""
        image = "python:3.11-alpine" if lang == "python" else "node:18-alpine"
        command = f"python /tmp/{filename}" if lang == "python" else f"node /tmp/{filename}"

        def _exec():
            # Standard Alpine images are small and reliable
            container = self.client.containers.run(
                image,
                command=["/bin/sh", "-c", f"echo \"$CODE\" > /tmp/{filename} && {command}"],
                volumes={tempfile.gettempdir(): {'bind': '/tmp', 'mode': 'rw'}},
                environment={"CODE": code},
                network_mode="none",
                mem_limit="128m",
                cpu_quota=50000,
                cpu_period=100000,
                remove=True,
                stdout=True,
                stderr=True,
                timeout=self.timeout
            )
            return container.decode('utf-8')

        try:
            output = await asyncio.to_thread(_exec)
            duration = int((time.time() - start_time) * 1000)
            return {
                "success": True,
                "output": output,
                "error": "",
                "exit_code": 0,
                "duration_ms": duration,
                "language": lang,
                "provider": "docker"
            }
        except Exception as e:
            # If it's a timeout or specific docker error
            err_msg = str(e)
            if "timeout" in err_msg.lower():
                return self._timeout_result(lang)
            raise # Let it fallback to subprocess

    async def _run_in_subprocess(self, code: str, lang: str, filename: str, start_time: float) -> Dict[str, Any]:
        """Local legacy execution (Fallback)."""
        logger.info("sandbox_using_subprocess_fallback")
        with tempfile.TemporaryDirectory() as tmpdir:
            file_path = os.path.join(tmpdir, filename)
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(code)

            cmd = ["python", file_path] if lang == "python" else ["node", file_path]
            
            def _run():
                return subprocess.run(cmd, capture_output=True, text=True, timeout=self.timeout)

            try:
                process = await asyncio.to_thread(_run)
                duration = int((time.time() - start_time) * 1000)
                return {
                    "success": process.returncode == 0,
                    "output": process.stdout,
                    "error": process.stderr,
                    "exit_code": process.returncode,
                    "duration_ms": duration,
                    "language": lang,
                    "provider": "subprocess"
                }
            except subprocess.TimeoutExpired:
                return self._timeout_result(lang)
            except Exception as e:
                return self._error_result(str(e), lang)

    def _timeout_result(self, lang: str) -> Dict[str, Any]:
        return {
            "success": False,
            "output": "",
            "error": f"Execution timed out after {self.timeout}s",
            "exit_code": 124,
            "duration_ms": self.timeout * 1000,
            "language": lang
        }

    def _error_result(self, msg: str, lang: str) -> Dict[str, Any]:
        return {
            "success": False,
            "output": "",
            "error": f"Sandbox Error: {msg}",
            "exit_code": 1,
            "duration_ms": 0,
            "language": lang
        }
