"""
Submission Repository — Async CRUD for submission and report persistence.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.persistence.models import (
    AnalysisEvent,
    FeedbackReport as FeedbackReportORM,
    Submission as SubmissionORM,
)


class SubmissionRepository:
    """All DB operations for submissions and their feedback reports."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    # ── Submissions ──────────────────────────────────────────────────

    async def create_submission(
        self,
        code: str,
        language: str = "python",
        student_level: str = "beginner",
        student_id: uuid.UUID | None = None,
        assignment_id: uuid.UUID | None = None,
        attempt_number: int = 1,
    ) -> SubmissionORM:
        submission = SubmissionORM(
            id=uuid.uuid4(),
            student_id=student_id,
            assignment_id=assignment_id,
            code=code,
            language=language,
            student_level=student_level,
            attempt_number=attempt_number,
            status="pending",
        )
        self._session.add(submission)
        await self._session.commit()
        await self._session.refresh(submission)
        return submission

    async def get_submission(self, submission_id: uuid.UUID) -> SubmissionORM | None:
        result = await self._session.execute(
            select(SubmissionORM).where(SubmissionORM.id == submission_id)
        )
        return result.scalar_one_or_none()

    async def update_status(
        self,
        submission_id: uuid.UUID,
        status: str,
        celery_task_id: str | None = None,
    ) -> None:
        values: dict[str, Any] = {"status": status}
        if celery_task_id:
            values["celery_task_id"] = celery_task_id
        if status == "completed":
            values["completed_at"] = datetime.now(timezone.utc)
        await self._session.execute(
            update(SubmissionORM)
            .where(SubmissionORM.id == submission_id)
            .values(**values)
        )
        await self._session.commit()

    # ── Reports ──────────────────────────────────────────────────────

    async def save_report(
        self,
        submission_id: uuid.UUID,
        report_data: dict[str, Any],
    ) -> FeedbackReportORM:
        """Upsert feedback report for a submission."""
        existing = await self._session.execute(
            select(FeedbackReportORM).where(
                FeedbackReportORM.submission_id == submission_id
            )
        )
        orm_report = existing.scalar_one_or_none()

        qs = report_data.get("quality_score", {})
        if orm_report is None:
            orm_report = FeedbackReportORM(
                id=uuid.uuid4(),
                submission_id=submission_id,
            )
            self._session.add(orm_report)

        orm_report.score_overall = qs.get("overall", 0)
        orm_report.score_maintainability = qs.get("maintainability", 0)
        orm_report.score_complexity = qs.get("complexity", 0)
        orm_report.score_security = qs.get("security", 0)
        orm_report.score_readability = qs.get("readability", 0)
        orm_report.score_ai_semantic = qs.get("ai_semantic", 50)
        orm_report.bugs = report_data.get("bugs", [])
        orm_report.code_smells = report_data.get("code_smells", [])
        orm_report.security_issues = report_data.get("security_issues", [])
        orm_report.suggestions = report_data.get("suggestions", [])
        orm_report.test_suggestions = report_data.get("test_suggestions", [])
        orm_report.ai_summary = report_data.get("ai_summary", "")
        orm_report.intent_analysis = report_data.get("intent_analysis", "")
        orm_report.intent_gap = report_data.get("intent_gap", "")
        orm_report.total_findings = report_data.get("total_findings", 0)
        orm_report.visible_findings = report_data.get("visible_findings", 3)
        orm_report.analysis_duration_ms = report_data.get("analysis_duration_ms", 0)
        orm_report.ai_available = report_data.get("ai_available", True)

        await self._session.commit()
        return orm_report

    async def get_report(self, submission_id: uuid.UUID) -> FeedbackReportORM | None:
        result = await self._session.execute(
            select(FeedbackReportORM).where(
                FeedbackReportORM.submission_id == submission_id
            )
        )
        return result.scalar_one_or_none()

    # ── Event Sourcing ────────────────────────────────────────────────

    async def append_event(
        self,
        submission_id: uuid.UUID,
        event_type: str,
        payload: dict[str, Any] | None = None,
        student_id: uuid.UUID | None = None,
    ) -> None:
        """Append an immutable analysis event. Never updates existing rows."""
        event = AnalysisEvent(
            submission_id=submission_id,
            student_id=student_id,
            event_type=event_type,
            payload=payload or {},
        )
        self._session.add(event)
        await self._session.commit()
