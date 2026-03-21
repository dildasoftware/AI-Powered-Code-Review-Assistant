"""
Cost Tracker — Logs every LLM call's token usage and estimated cost.
Prevents budget surprises in production.
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timezone

import structlog

logger = structlog.get_logger(__name__)

# GPT-4o-mini pricing as of 2025 (USD per 1M tokens)
_PRICING: dict[str, dict[str, float]] = {
    "gpt-4o-mini": {"input": 0.15, "output": 0.60},
    "gpt-4o": {"input": 2.50, "output": 10.00},
    "gpt-4-turbo": {"input": 10.00, "output": 30.00},
}


@dataclass
class LLMCallRecord:
    model: str
    prompt_type: str          # "review", "socratic", "intent", "validation"
    tokens_in: int
    tokens_out: int
    cost_usd: float
    duration_ms: int
    submission_id: str
    timestamp: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


class CostTracker:
    """
    Tracks LLM usage across calls.
    In Sprint 3, this will persist to PostgreSQL.
    For now: in-memory + structured logging.
    """

    def __init__(self) -> None:
        self._records: list[LLMCallRecord] = []
        self._lock = asyncio.Lock()

    async def record(
        self,
        model: str,
        prompt_type: str,
        tokens_in: int,
        tokens_out: int,
        duration_ms: int,
        submission_id: str = "",
    ) -> LLMCallRecord:
        pricing = _PRICING.get(model, {"input": 0.15, "output": 0.60})
        cost = (tokens_in * pricing["input"] + tokens_out * pricing["output"]) / 1_000_000

        record = LLMCallRecord(
            model=model,
            prompt_type=prompt_type,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            cost_usd=round(cost, 8),
            duration_ms=duration_ms,
            submission_id=submission_id,
        )

        async with self._lock:
            self._records.append(record)

        logger.info(
            "llm_call_recorded",
            model=model,
            prompt_type=prompt_type,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            cost_usd=record.cost_usd,
            duration_ms=duration_ms,
            submission_id=submission_id,
        )
        return record

    def total_cost_usd(self) -> float:
        return round(sum(r.cost_usd for r in self._records), 6)

    def total_tokens(self) -> int:
        return sum(r.tokens_in + r.tokens_out for r in self._records)


# Process-level singleton
cost_tracker = CostTracker()
