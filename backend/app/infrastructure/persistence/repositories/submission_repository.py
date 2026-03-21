"""
Submission Repository — F0-3 Faza 0

Dual-mode:
  - DB available  → PostgreSQL (Submission, FeedbackReport, AnalysisEvent models)
  - DB unavailable → in-memory list (dev/fallback)
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

from app.infrastructure.persistence.database import DB_AVAILABLE


# ── In-memory fallback stores ────────────────────────────────────────────────
_mem_submissions: dict[str, dict] = {}
_mem_reports: dict[str, dict] = {}
_mem_events: list[dict] = []


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# ── Repository ────────────────────────────────────────────────────────────────

class SubmissionRepository:
    def __init__(self, session=None):
        self._session = session

    # ──────────────────────────────────────────────────────────────────────────
    # Submissions
    # ──────────────────────────────────────────────────────────────────────────

    async def create_submission(self, student_id: str | None, code: str, language: str, submission_id: str | None = None) -> str:
        """Creates a submission record and returns its ID."""
        if self._session and DB_AVAILABLE:
            return await self._db_create_submission(student_id, code, language, submission_id)
        return self._mem_create_submission(student_id, code, language, submission_id)

    async def update_status(self, submission_id: str, status: str) -> None:
        """Updates submission status (pending -> processing -> completed)."""
        if self._session and DB_AVAILABLE:
            await self._db_update_status(submission_id, status)
        else:
            self._mem_update_status(submission_id, status)

    # ──────────────────────────────────────────────────────────────────────────
    # Events (for real-time and analytics)
    # ──────────────────────────────────────────────────────────────────────────

    async def log_event(self, submission_id: str, event_type: str, payload: dict) -> None:
        if self._session and DB_AVAILABLE:
            await self._db_log_event(submission_id, event_type, payload)
        else:
            self._mem_log_event(submission_id, event_type, payload)

    # ──────────────────────────────────────────────────────────────────────────
    # Feedback Reports
    # ──────────────────────────────────────────────────────────────────────────

    async def save_report(self, submission_id: str, report_data: dict) -> None:
        if self._session and DB_AVAILABLE:
            await self._db_save_report(submission_id, report_data)
        else:
            self._mem_save_report(submission_id, report_data)

    # ──────────────────────────────────────────────────────────────────────────
    # Analytics Read
    # ──────────────────────────────────────────────────────────────────────────

    async def get_all_reports(self) -> list[dict]:
        """Returns all reports for generating analytics."""
        if self._session and DB_AVAILABLE:
            return await self._db_get_all_reports()
        return self._mem_get_all_reports()

    async def get_student_history(self, student_id: str | None) -> list[dict]:
        """Returns history of submissions for a specific student (or all if None)."""
        if self._session and DB_AVAILABLE:
            return await self._db_get_student_history(student_id)
        return self._mem_get_student_history(student_id)

    async def get_full_report(self, submission_id: str) -> dict | None:
        """Returns the full submission and its feedback report."""
        if self._session and DB_AVAILABLE:
            return await self._db_get_full_report(submission_id)
        return self._mem_get_full_report(submission_id)

    # ── In-Memory Implementations ─────────────────────────────────────────────

    def _mem_create_submission(self, student_id: str | None, code: str, language: str, submission_id: str | None = None) -> str:
        sub_id = submission_id or str(uuid.uuid4())
        _mem_submissions[sub_id] = {
            "id": sub_id,
            "student_id": student_id,
            "code": code,
            "language": language,
            "status": "pending",
            "created_at": _utcnow_iso(),
            "completed_at": None,
        }
        return sub_id

    def _mem_update_status(self, submission_id: str, status: str) -> None:
        if submission_id in _mem_submissions:
            _mem_submissions[submission_id]["status"] = status
            if status in ("completed", "failed"):
                _mem_submissions[submission_id]["completed_at"] = _utcnow_iso()

    def _mem_log_event(self, submission_id: str, event_type: str, payload: dict) -> None:
        _mem_events.append({
            "submission_id": submission_id,
            "event_type": event_type,
            "payload": payload,
            "created_at": _utcnow_iso(),
        })

    def _mem_save_report(self, submission_id: str, report_data: dict) -> None:
        _mem_reports[submission_id] = {
            "id": str(uuid.uuid4()),
            "submission_id": submission_id,
            "submission_id": submission_id,
            "created_at": _utcnow_iso(),
            **report_data,
            "execution_result": report_data.get("execution_result")
        }

    def _mem_get_all_reports(self) -> list[dict]:
        return list(_mem_reports.values())

    def _mem_get_student_history(self, student_id: str | None) -> list[dict]:
        res = []
        for sub_id, sub in _mem_submissions.items():
            if student_id is None or sub["student_id"] == student_id:
                rep = _mem_reports.get(sub_id, {})
                res.append({
                    "submission_id": sub_id,
                    "language": sub["language"],
                    "status": sub["status"],
                    "created_at": sub["created_at"],
                    "score_overall": rep.get("score_overall", 0),
                    "total_findings": rep.get("total_findings", 0),
                })
        return sorted(res, key=lambda x: x["created_at"], reverse=True)

    def _mem_get_full_report(self, submission_id: str) -> dict | None:
        sub = _mem_submissions.get(submission_id)
        if not sub:
            return None
        rep = _mem_reports.get(submission_id)
        return {
            "submission": sub,
            "report": rep
        }

    # ── DB Implementations ────────────────────────────────────────────────────

    async def _db_create_submission(self, student_id: str | None, code: str, language: str, submission_id: str | None = None) -> str:
        from app.infrastructure.persistence.models import Submission
        sub_id = uuid.UUID(submission_id) if submission_id else uuid.uuid4()
        s_id_uuid = uuid.UUID(student_id) if student_id else None
        
        sub = Submission(
            id=sub_id,
            student_id=s_id_uuid,
            code=code,
            language=language,
            status="pending"
        )
        self._session.add(sub)
        await self._session.commit()
        return str(sub_id)

    async def _db_update_status(self, submission_id: str, status: str) -> None:
        from sqlalchemy import update
        from app.infrastructure.persistence.models import Submission
        
        values = {"status": status}
        if status in ("completed", "failed"):
            values["completed_at"] = datetime.now(timezone.utc)
            
        await self._session.execute(
            update(Submission)
            .where(Submission.id == uuid.UUID(submission_id))
            .values(**values)
        )
        await self._session.commit()

    async def _db_log_event(self, submission_id: str, event_type: str, payload: dict) -> None:
        from app.infrastructure.persistence.models import AnalysisEvent
        ev = AnalysisEvent(
            submission_id=uuid.UUID(submission_id),
            event_type=event_type,
            payload=payload
        )
        self._session.add(ev)
        await self._session.commit()

    async def _db_save_report(self, submission_id: str, report_data: dict) -> None:
        from app.infrastructure.persistence.models import FeedbackReport
        
        report = FeedbackReport(
            id=uuid.uuid4(),
            submission_id=uuid.UUID(submission_id),
            score_overall=report_data.get("score_overall", 0),
            score_maintainability=report_data.get("score_maintainability", 0),
            score_complexity=report_data.get("score_complexity", 0),
            score_security=report_data.get("score_security", 0),
            score_readability=report_data.get("score_readability", 0),
            score_ai_semantic=report_data.get("score_ai_semantic", 50),
            bugs=report_data.get("bugs", []),
            code_smells=report_data.get("code_smells", []),
            security_issues=report_data.get("security_issues", []),
            suggestions=report_data.get("suggestions", []),
            test_suggestions=report_data.get("test_suggestions", []),
            ai_summary=report_data.get("ai_summary", ""),
            intent_analysis=report_data.get("intent_analysis", ""),
            intent_gap=report_data.get("intent_gap", ""),
            total_findings=report_data.get("total_findings", 0),
            analysis_duration_ms=report_data.get("analysis_duration_ms", 0),
            ai_available=report_data.get("ai_available", True),
            execution_result=report_data.get("execution_result"),
        )
        self._session.add(report)
        await self._session.commit()

    async def _db_get_all_reports(self) -> list[dict]:
        from sqlalchemy import select
        from app.infrastructure.persistence.models import FeedbackReport
        
        result = await self._session.execute(select(FeedbackReport))
        reports = result.scalars().all()
        
        res = []
        for r in reports:
            res.append({
                "submission_id": str(r.submission_id),
                "score_overall": r.score_overall,
                "score_maintainability": r.score_maintainability,
                "score_complexity": r.score_complexity,
                "score_security": r.score_security,
                "score_readability": r.score_readability,
                "score_ai_semantic": r.score_ai_semantic,
                "bugs": r.bugs,
                "code_smells": r.code_smells,
                "security_issues": r.security_issues,
                "suggestions": r.suggestions,
                "test_suggestions": r.test_suggestions,
                "ai_summary": r.ai_summary,
                "total_findings": r.total_findings,
                "created_at": r.created_at.isoformat(),
            })
        return res

    async def _db_get_student_history(self, student_id: str | None) -> list[dict]:
        from sqlalchemy import select
        from sqlalchemy.orm import joinedload
        from app.infrastructure.persistence.models import Submission
        
        stmt = select(Submission).options(joinedload(Submission.report)).order_by(Submission.created_at.desc())
        if student_id:
            stmt = stmt.where(Submission.student_id == uuid.UUID(student_id))
            
        result = await self._session.execute(stmt)
        submissions = result.scalars().all()
        
        res = []
        for s in submissions:
            rep = s.report
            res.append({
                "submission_id": str(s.id),
                "language": s.language,
                "status": s.status,
                "created_at": s.created_at.isoformat(),
                "score_overall": rep.score_overall if rep else 0,
                "total_findings": rep.total_findings if rep else 0,
            })
        return res

    async def _db_get_full_report(self, submission_id: str) -> dict | None:
        from sqlalchemy import select
        from sqlalchemy.orm import joinedload
        from app.infrastructure.persistence.models import Submission
        
        stmt = select(Submission).options(joinedload(Submission.report)).where(Submission.id == uuid.UUID(submission_id))
        result = await self._session.execute(stmt)
        s = result.scalars().first()
        
        if not s:
            return None
            
        rep = s.report
        report_data = None
        if rep:
            report_data = {
                "score_overall": rep.score_overall,
                "score_maintainability": rep.score_maintainability,
                "score_complexity": rep.score_complexity,
                "score_security": rep.score_security,
                "score_readability": rep.score_readability,
                "score_ai_semantic": rep.score_ai_semantic,
                "bugs": rep.bugs,
                "code_smells": rep.code_smells,
                "security_issues": rep.security_issues,
                "suggestions": rep.suggestions,
                "test_suggestions": rep.test_suggestions,
                "ai_summary": rep.ai_summary,
                "total_findings": rep.total_findings,
                "execution_result": rep.execution_result,
            }
            
        return {
            "submission": {
                "id": str(s.id),
                "language": s.language,
                "code": s.code,
                "status": s.status,
                "created_at": s.created_at.isoformat(),
            },
            "report": report_data
        }
