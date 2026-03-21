"""
Celery Tasks — Async analysis pipeline.

When a submission arrives:
1. FastAPI creates the DB record → returns {submission_id, status: "pending"}
2. Celery picks up the task → runs full analysis
3. Redis pub/sub → WebSocket pushes progress to client
4. Result stored in PostgreSQL

This means API response is instant (~50ms), analysis happens in background.
"""
from __future__ import annotations

import asyncio
import uuid
from typing import Any

import structlog

from app.infrastructure.jobs.celery_app import celery_app

logger = structlog.get_logger(__name__)


def _run_async(coro) -> Any:
    """Run an async coroutine inside a synchronous Celery task."""
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


@celery_app.task(
    name="app.infrastructure.jobs.tasks.run_analysis",
    bind=True,
    max_retries=2,
    default_retry_delay=10,
    acks_late=True,
)
def run_analysis(self, submission_id: str, context_data: dict) -> dict:
    """
    Main async analysis Celery task.
    Runs the complete pipeline and stores results in PostgreSQL.
    """
    return _run_async(_run_analysis_async(self, submission_id, context_data))


async def _run_analysis_async(task, submission_id: str, context_data: dict) -> dict:
    from app.core.orchestrator import ReviewOrchestrator
    from app.domain.entities import ReviewContext, StudentLevel
    from app.infrastructure.cache.redis_client import redis_client
    from app.infrastructure.cache.semantic_cache import semantic_cache
    from app.infrastructure.persistence.database import AsyncSessionLocal
    from app.infrastructure.persistence.repos.submission_repo import SubmissionRepository

    sub_id = uuid.UUID(submission_id)

    async with AsyncSessionLocal() as session:
        repo = SubmissionRepository(session)

        try:
            # Update status → processing
            await repo.update_status(sub_id, "processing")
            await redis_client.publish_progress(submission_id, {
                "status": "processing",
                "step": "validation",
                "progress": 10,
            })

            # Check semantic cache first
            code = context_data["code"]
            level = context_data.get("student_level", "beginner")
            cached = await semantic_cache.get(code, level)
            if cached:
                logger.info("semantic_cache_hit_task", submission_id=submission_id)
                await repo.save_report(sub_id, cached)
                await repo.update_status(sub_id, "completed")
                await redis_client.publish_progress(submission_id, {
                    "status": "completed",
                    "step": "cache_hit",
                    "progress": 100,
                })
                return cached

            # Build ReviewContext
            try:
                student_level = StudentLevel(level)
            except ValueError:
                student_level = StudentLevel.BEGINNER

            context = ReviewContext(
                submission_id=sub_id,
                code=code,
                language=context_data.get("language", "python"),
                student_level=student_level,
                assignment_goal=context_data.get("assignment_goal", ""),
                assignment_constraints=context_data.get("assignment_constraints", []),
                attempt_number=context_data.get("attempt_number", 1),
            )

            # Step-by-step progress updates
            await redis_client.publish_progress(submission_id, {
                "status": "processing",
                "step": "deterministic_analysis",
                "progress": 25,
            })

            # Run orchestrator
            orchestrator = ReviewOrchestrator()
            report = await orchestrator.run(context)

            await redis_client.publish_progress(submission_id, {
                "status": "processing",
                "step": "ai_review",
                "progress": 70,
            })

            # Serialize report to dict for storage
            report_data = _serialize_report(report)

            # Store in PostgreSQL
            await repo.save_report(sub_id, report_data)
            await repo.update_status(sub_id, "completed")

            # Cache result
            await semantic_cache.set(code, level, report_data)

            # Append event sourcing record
            await repo.append_event(
                submission_id=sub_id,
                event_type="analysis_completed",
                payload={
                    "score": report.quality_score.overall,
                    "total_findings": report.total_findings,
                    "ai_available": True,
                },
            )

            # Final progress
            await redis_client.publish_progress(submission_id, {
                "status": "completed",
                "step": "done",
                "progress": 100,
                "score": report.quality_score.overall,
            })

            logger.info("celery_task_completed", submission_id=submission_id)
            return report_data

        except Exception as exc:
            logger.error("celery_task_failed", submission_id=submission_id, error=str(exc))
            await repo.update_status(sub_id, "failed")
            await redis_client.publish_progress(submission_id, {
                "status": "failed",
                "error": str(exc),
                "progress": 0,
            })
            raise task.retry(exc=exc)


def _serialize_report(report) -> dict:
    """Convert FeedbackReport domain entity to JSON-serializable dict."""
    import uuid

    def _id(x):
        return str(x.id) if hasattr(x, "id") else str(uuid.uuid4())

    return {
        "submission_id": str(report.submission_id),
        "quality_score": {
            "overall": report.quality_score.overall,
            "maintainability": report.quality_score.maintainability,
            "complexity": report.quality_score.complexity,
            "security": report.quality_score.security,
            "readability": report.quality_score.readability,
            "ai_semantic": report.quality_score.ai_semantic,
            "grade": report.quality_score.grade(),
        },
        "bugs": [
            {
                "id": _id(b), "severity": b.severity.value, "line": b.location.line,
                "title": b.title, "description": b.description,
                "educational_explanation": b.educational_explanation,
                "fix_guidance": b.fix_guidance, "source": b.source.value,
                "confidence": round(b.confidence, 2), "confidence_tier": b.confidence_tier.value,
            }
            for b in report.bugs
        ],
        "code_smells": [
            {
                "id": _id(s), "type": s.smell_type, "line": s.location.line,
                "title": s.title, "description": s.description,
                "refactoring_hint": s.refactoring_hint, "source": s.source.value,
                "confidence": round(s.confidence, 2), "confidence_tier": s.confidence_tier.value,
            }
            for s in report.code_smells
        ],
        "security_issues": [
            {
                "id": _id(i), "severity": i.severity.value, "line": i.location.line,
                "title": i.title, "description": i.description,
                "vulnerability_simulation": i.vulnerability_simulation,
                "remediation": i.remediation, "source": i.source.value,
                "confidence": round(i.confidence, 2), "confidence_tier": i.confidence_tier.value,
            }
            for i in report.security_issues
        ],
        "suggestions": [
            {
                "id": _id(s), "category": s.category, "title": s.title,
                "description": s.description, "example": s.example,
                "source": s.source.value, "confidence": round(s.confidence, 2),
            }
            for s in report.suggestions
        ],
        "test_suggestions": [
            {"test_name": t.test_name, "description": t.description, "edge_case": t.edge_case}
            for t in report.test_suggestions
        ],
        "ai_summary": report.ai_summary,
        "intent_analysis": report.intent_analysis,
        "intent_gap": report.intent_gap,
        "total_findings": report.total_findings,
        "visible_findings": report.visible_findings,
        "analysis_duration_ms": report.analysis_duration_ms,
        "ai_available": True,
    }
