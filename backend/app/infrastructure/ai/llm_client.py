"""
LLM Client — Async OpenAI wrapper with retry, circuit breaker, and cost tracking.

Senior design decisions:
- Uses structured output (JSON mode) to prevent format drift
- Exponential backoff on transient errors (429, 503)
- Circuit breaker prevents cascade failures
- Every call is costed and logged
"""
from __future__ import annotations

import asyncio
import json
import time
from pathlib import Path
from typing import Any

import structlog
from openai import AsyncOpenAI, RateLimitError, APIStatusError, APIConnectionError

from app.core.circuit_breaker import CircuitBreaker, CircuitOpenError
from app.core.config import settings
from app.infrastructure.ai.cost_tracker import cost_tracker

logger = structlog.get_logger(__name__)
# Prompt cache reload trigger

# Shared circuit breaker for all LLM calls
_circuit_breaker = CircuitBreaker(
    failure_threshold=settings.ai_circuit_failure_threshold,
    recovery_timeout_s=settings.ai_circuit_recovery_timeout_s,
)

# Prompt directory
_PROMPT_DIR = Path(__file__).parent.parent.parent.parent / "prompts" / "v1"


def _load_prompt(filename: str) -> str:
    """Load a prompt template from the versioned prompts directory."""
    path = _PROMPT_DIR / filename
    if not path.exists():
        logger.warning("prompt_file_not_found", path=str(path))
        return ""
    return path.read_text(encoding="utf-8").strip()


# Cached prompt templates
_PROMPTS: dict[str, str] = {}


def get_prompt(name: str) -> str:
    """Get cached prompt template by name (without .txt extension)."""
    if name not in _PROMPTS:
        _PROMPTS[name] = _load_prompt(f"{name}.txt")
    return _PROMPTS[name]


class LLMClient:
    """
    Async OpenAI client with all production-grade safety:
    - Circuit breaker (fail fast when AI is down)
    - Exponential backoff (retry on transient errors)
    - Cost tracking (every token logged)
    - Structured JSON output (no format drift)
    """

    MAX_RETRIES = 3
    BASE_BACKOFF_S = 1.0

    def __init__(self) -> None:
        if settings.openai_api_key and settings.openai_api_key.strip():
            logger.info("llm_client_init", provider="openai", model=settings.openai_model)
            self._client = AsyncOpenAI(api_key=settings.openai_api_key)
            self._model = settings.openai_model
            self._is_ollama = False
        else:
            logger.info("llm_client_init", provider="ollama", model=settings.ollama_model, url=settings.ollama_base_url)
            # Ollama provides an OpenAI-compatible /v1 endpoint
            self._client = AsyncOpenAI(
                base_url=settings.ollama_base_url,
                api_key="ollama",  # required by SDK but ignored by Ollama
            )
            self._model = settings.ollama_model
            self._is_ollama = True

    async def complete(
        self,
        system_prompt: str,
        user_prompt: str,
        prompt_type: str = "unknown",
        submission_id: str = "",
        json_mode: bool = True,
    ) -> dict[str, Any]:
        """
        Call the LLM via circuit breaker + retry logic.
        Returns parsed JSON dict.
        Raises CircuitOpenError if circuit is tripped.
        """
        async def _call() -> dict[str, Any]:
            return await self._call_with_retry(
                system_prompt, user_prompt, prompt_type, submission_id, json_mode
            )

        return await _circuit_breaker.call(_call)

    async def _call_with_retry(
        self,
        system_prompt: str,
        user_prompt: str,
        prompt_type: str,
        submission_id: str,
        json_mode: bool,
    ) -> dict[str, Any]:
        last_exc: Exception | None = None

        for attempt in range(self.MAX_RETRIES):
            try:
                start = time.perf_counter()

                kwargs: dict[str, Any] = {
                    "model": self._model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "max_tokens": settings.openai_max_tokens,
                    "temperature": settings.openai_temperature,
                }
                if json_mode:
                    if self._is_ollama:
                        # Some versions of Ollama /v1 endpoint require specific JSON handling
                        # but standard OpenAI schema usually works.
                        kwargs["response_format"] = {"type": "json_object"}
                    else:
                        kwargs["response_format"] = {"type": "json_object"}

                response = await self._client.chat.completions.create(**kwargs)

                elapsed_ms = int((time.perf_counter() - start) * 1000)
                usage = response.usage

                # Record cost
                await cost_tracker.record(
                    model=self._model,
                    prompt_type=prompt_type,
                    tokens_in=usage.prompt_tokens if usage else 0,
                    tokens_out=usage.completion_tokens if usage else 0,
                    duration_ms=elapsed_ms,
                    submission_id=submission_id,
                )

                content = response.choices[0].message.content or "{}"
                
                # Robust JSON extraction for Ollama (handles preambles and markdown)
                content = content.strip()
                if "```json" in content:
                    content = content.split("```json", 1)[1].split("```", 1)[0].strip()
                elif "```" in content:
                    # Find content between the first and second triple backticks
                    parts = content.split("```")
                    if len(parts) >= 3:
                        content = parts[1].strip()
                    else:
                        content = parts[-1].strip()
                
                # Final safety: find the first { and last }
                try:
                    start_idx = content.find("{")
                    end_idx = content.rfind("}")
                    if start_idx != -1 and end_idx != -1:
                        content = content[start_idx:end_idx + 1]
                    return json.loads(content)
                except json.JSONDecodeError:
                    # Log raw content for debugging if it still fails
                    logger.error("llm_json_decode_failed", raw_content=content[:500])
                    raise

            except RateLimitError as exc:
                last_exc = exc
                wait = self.BASE_BACKOFF_S * (2 ** attempt)
                logger.warning(
                    "llm_rate_limit",
                    attempt=attempt + 1,
                    wait_s=wait,
                    submission_id=submission_id,
                )
                await asyncio.sleep(wait)

            except APIConnectionError as exc:
                last_exc = exc
                wait = self.BASE_BACKOFF_S * (2 ** attempt)
                logger.warning(
                    "llm_connection_error",
                    attempt=attempt + 1,
                    wait_s=wait,
                    error=str(exc),
                )
                await asyncio.sleep(wait)

            except (APIStatusError, json.JSONDecodeError) as exc:
                # Non-retryable (bad request or unparseable response)
                logger.error("llm_non_retryable_error", error=str(exc))
                raise

        # All retries exhausted
        logger.error("llm_all_retries_exhausted", attempts=self.MAX_RETRIES)
        raise last_exc or RuntimeError("LLM call failed after all retries")

    async def complete_text(
        self,
        system_prompt: str,
        user_prompt: str,
        prompt_type: str = "unknown",
        submission_id: str = "",
    ) -> str:
        """
        Non-JSON call for Socratic dialogue (free text response).
        """
        async def _call():
            start = time.perf_counter()
            response = await self._client.chat.completions.create(
                model=self._model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                max_tokens=600,          # Socratic replies are short
                temperature=0.4,          # Slightly more creative for Socratic tone
            )
            elapsed_ms = int((time.perf_counter() - start) * 1000)
            usage = response.usage
            await cost_tracker.record(
                model=self._model,
                prompt_type=prompt_type,
                tokens_in=usage.prompt_tokens if usage else 0,
                tokens_out=usage.completion_tokens if usage else 0,
                duration_ms=elapsed_ms,
                submission_id=submission_id,
            )
            return response.choices[0].message.content or ""

        return await _circuit_breaker.call(_call)
