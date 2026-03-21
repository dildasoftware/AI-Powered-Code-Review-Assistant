"""
Circuit Breaker — Protects the AI layer from cascading failures.

States:
    CLOSED   → Normal operation. Failures counted.
    OPEN     → Too many failures. Reject all AI calls immediately.
    HALF_OPEN → Recovery probe. One trial call allowed.

If AI is unavailable, the system gracefully falls back to deterministic-only results.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Coroutine

import structlog

logger = structlog.get_logger(__name__)


class CircuitState(str, Enum):
    CLOSED = "closed"       # Normal — let requests through
    OPEN = "open"           # Tripped — reject all AI calls
    HALF_OPEN = "half_open" # Testing recovery — one probe allowed


class CircuitOpenError(Exception):
    """Raised when circuit is OPEN and AI call is blocked."""
    pass


@dataclass
class CircuitBreaker:
    """
    Generic circuit breaker for any async callable.
    Thread-safe for asyncio (single-threaded event loop).
    """
    failure_threshold: int = 5
    recovery_timeout_s: float = 60.0
    success_threshold: int = 2   # successes in HALF_OPEN to return to CLOSED

    # Runtime state
    _state: CircuitState = field(default=CircuitState.CLOSED, init=False)
    _failure_count: int = field(default=0, init=False)
    _success_count: int = field(default=0, init=False)
    _opened_at: float = field(default=0.0, init=False)

    @property
    def state(self) -> CircuitState:
        if self._state == CircuitState.OPEN:
            if time.monotonic() - self._opened_at >= self.recovery_timeout_s:
                logger.info("circuit_breaker_half_open")
                self._state = CircuitState.HALF_OPEN
                self._success_count = 0
        return self._state

    async def call(self, fn: Callable[..., Coroutine[Any, Any, Any]], *args, **kwargs) -> Any:
        current = self.state

        if current == CircuitState.OPEN:
            raise CircuitOpenError(
                f"AI circuit is OPEN. Retry after {self.recovery_timeout_s}s. "
                "Falling back to deterministic analysis only."
            )

        try:
            result = await fn(*args, **kwargs)
            self._on_success()
            return result
        except CircuitOpenError:
            raise
        except Exception as exc:
            self._on_failure(exc)
            raise

    def _on_success(self) -> None:
        if self._state == CircuitState.HALF_OPEN:
            self._success_count += 1
            if self._success_count >= self.success_threshold:
                logger.info("circuit_breaker_closed", after_failures=self._failure_count)
                self._state = CircuitState.CLOSED
                self._failure_count = 0
                self._success_count = 0
        else:
            self._failure_count = 0  # Reset on success in CLOSED

    def _on_failure(self, exc: Exception) -> None:
        self._failure_count += 1
        logger.warning(
            "circuit_breaker_failure",
            failure_count=self._failure_count,
            threshold=self.failure_threshold,
            error=str(exc),
        )
        if self._failure_count >= self.failure_threshold:
            self._state = CircuitState.OPEN
            self._opened_at = time.monotonic()
            logger.error(
                "circuit_breaker_opened",
                failure_count=self._failure_count,
                recovery_in_s=self.recovery_timeout_s,
            )
