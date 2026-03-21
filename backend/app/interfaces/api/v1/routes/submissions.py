"""
Submissions API — Sprint 1 endpoint.
POST /api/v1/submissions  → runs deterministic analysis pipeline, returns FeedbackReport.
"""
from __future__ import annotations

import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from app.core.rate_limit import SafeRateLimiter as RateLimiter

import dataclasses
import json

from app.core.orchestrator import ReviewOrchestrator
from app.core.validator import validator
from app.domain.entities import (
    ReviewContext,
    StudentLevel,
)
from app.infrastructure.persistence.database import get_db_session
from app.infrastructure.persistence.repositories.submission_repository import SubmissionRepository

router = APIRouter(prefix="/submissions", tags=["submissions"])

# One orchestrator instance (stateless, safe to reuse)
_orchestrator = ReviewOrchestrator()


# ── Request / Response models ────────────────────────────────────────────────

class SubmissionRequest(BaseModel):
    client_submission_id: str | None = Field(default=None, description="Optional client-generated UUID for WebSocket tracking")
    code: str = Field(..., description="Source code to analyze")
    language: str = Field(default="python", description="Programming language")
    student_level: str = Field(
        default="beginner",
        description="Student's experience level — affects feedback depth and visibility"
    )
    assignment_goal: str | None = Field(
        default="",
        max_length=1500,
        description="What this code is supposed to accomplish"
    )
    assignment_constraints: list[str] | None = Field(
        default_factory=list,
        description="Requirements like 'use recursion', 'O(log n) complexity'"
    )
    attempt_number: int | None = Field(default=1, description="Which attempt this is")


class FindingResponse(BaseModel):
    id: str
    severity: str | None = None
    type: str
    line: int
    title: str
    description: str
    educational_explanation: str = ""
    fix_guidance: str = ""
    source: str
    confidence: float
    confidence_tier: str


class QualityScoreResponse(BaseModel):
    overall: int
    maintainability: int
    complexity: int
    security: int
    readability: int
    ai_semantic: int
    grade: str


class TestSuggestionResponse(BaseModel):
    test_name: str
    description: str
    edge_case: bool = False


class SubmissionResponse(BaseModel):
    submission_id: str
    status: str
    quality_score: QualityScoreResponse
    bugs: list[FindingResponse]
    code_smells: list[FindingResponse]
    security_issues: list[FindingResponse]
    suggestions: list[FindingResponse]
    test_suggestions: list[TestSuggestionResponse] = []
    visible_findings: int
    total_findings: int
    analysis_duration_ms: int
    ai_summary: str = ""
    intent_analysis: str = ""
    intent_gap: str = ""
    refactored_code: str = ""
    ai_available: bool = True
    execution_result: dict | None = None
    warnings: list[str] = []


# ── Endpoint ─────────────────────────────────────────────────────────────────

@router.post(
    "",
    response_model=SubmissionResponse,
    status_code=status.HTTP_200_OK,
    summary="Submit code for analysis",
    description=(
        "Runs AST parsing, static analysis (pylint + flake8), "
        "and security scanning (bandit) on the submitted code. "
        "Returns a structured feedback report with quality score."
    ),
    dependencies=[Depends(RateLimiter(times=5, seconds=60))]
)
async def create_submission(
    request: SubmissionRequest,
    session=Depends(get_db_session),
) -> SubmissionResponse:
    repo = SubmissionRepository(session)

    # ── Step 1: Validate input ───────────────────────────────────────
    validation = validator.validate(request.code, request.language)
    if not validation.valid:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"error": "Invalid code submission", "reason": validation.error},
        )

    # ── Step 2: Record submission ─────────────────────────────────────
    # Optional: If you had JWT auth in place, student_id would come from token.
    # For now, leaving None.
    sub_id = await repo.create_submission(
        student_id=None,
        code=request.code,
        language=request.language,
        submission_id=request.client_submission_id,
    )
    await repo.log_event(sub_id, "pipeline_started", {"language": request.language})

    # ── Step 3: Build context ────────────────────────────────────────
    context = ReviewContext(
        submission_id=uuid.UUID(sub_id),
        code=request.code,
        language=request.language,
        student_level=request.student_level,
        assignment_goal=request.assignment_goal,
        assignment_constraints=request.assignment_constraints,
        attempt_number=request.attempt_number,
    )

    # ── Step 4: Run analysis pipeline ───────────────────────────────
    try:
        report = await _orchestrator.run(context)
        await repo.update_status(sub_id, "completed")
    except Exception as e:
        logger.error("analysis_pipeline_failed", error=str(e), submission_id=sub_id)
        await repo.update_status(sub_id, "failed")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error": "Analysis failed", "details": str(e)}
        )

    # ── Step 5: Save report ──────────────────────────────────────────
    try:
        def _serialize_dto(obj_list):
            if not obj_list: return []
            return json.loads(json.dumps([dataclasses.asdict(x) for x in obj_list], default=str))

        exec_res_dict = None
        if report.execution_result:
            exec_res_dict = dataclasses.asdict(report.execution_result)

        report_dict = {
            "score_overall": getattr(report.quality_score, 'overall', 0),
            "score_maintainability": getattr(report.quality_score, 'maintainability', 0),
            "score_complexity": getattr(report.quality_score, 'complexity', 0),
            "score_security": getattr(report.quality_score, 'security', 0),
            "score_readability": getattr(report.quality_score, 'readability', 0),
            "score_ai_semantic": getattr(report.quality_score, 'ai_semantic', 0),
            "bugs": _serialize_dto(report.bugs),
            "code_smells": _serialize_dto(report.code_smells),
            "security_issues": _serialize_dto(report.security_issues),
            "suggestions": _serialize_dto(report.suggestions),
            "test_suggestions": _serialize_dto(getattr(report, "test_suggestions", [])),
            "ai_summary": getattr(report, "ai_summary", ""),
            "intent_analysis": getattr(report, "intent_analysis", ""),
            "intent_gap": getattr(report, "intent_gap", ""),
            "total_findings": getattr(report, 'total_findings', 0),
            "analysis_duration_ms": getattr(report, 'analysis_duration_ms', 0),
            "ai_available": getattr(report, "ai_available", True),
            "execution_result": exec_res_dict,
        }
        await repo.save_report(sub_id, report_dict)
        await repo.log_event(sub_id, "pipeline_completed", {"duration_ms": report.analysis_duration_ms})
    except Exception as e:
        logger.error("persistence_failed", error=str(e), submission_id=sub_id)
        # We don't necessarily want to fail the whole request if just saving fails,
        # but for now let's be strict to fix the root cause.
        pass


    # ── Step 6: Serialize response ───────────────────────────────────
    return SubmissionResponse(
        submission_id=str(report.submission_id),
        status="completed",
        quality_score=QualityScoreResponse(
            overall=report.quality_score.overall,
            maintainability=report.quality_score.maintainability,
            complexity=report.quality_score.complexity,
            security=report.quality_score.security,
            readability=report.quality_score.readability,
            ai_semantic=report.quality_score.ai_semantic,
            grade=report.quality_score.grade(),
        ),
        bugs=[
            FindingResponse(
                id=str(b.id),
                severity=b.severity.value if hasattr(b.severity, 'value') else str(b.severity),
                type="bug",
                line=b.location.line,
                title=b.title,
                description=b.description,
                educational_explanation=b.educational_explanation,
                fix_guidance=b.fix_guidance,
                source=b.source.value if hasattr(b.source, 'value') else str(b.source),
                confidence=round(b.confidence, 2),
                confidence_tier=b.confidence_tier.value if hasattr(b.confidence_tier, 'value') else str(b.confidence_tier),
            )
            for b in report.bugs
        ],
        code_smells=[
            FindingResponse(
                id=str(s.id),
                severity=None,
                type="code_smell",
                line=s.location.line,
                title=s.title,
                description=s.description,
                educational_explanation="",
                fix_guidance=s.refactoring_hint,
                source=s.source.value if hasattr(s.source, 'value') else str(s.source),
                confidence=round(s.confidence, 2),
                confidence_tier=s.confidence_tier.value if hasattr(s.confidence_tier, 'value') else str(s.confidence_tier),
            )
            for s in report.code_smells
        ],
        security_issues=[
            FindingResponse(
                id=str(i.id),
                severity=i.severity.value if hasattr(i.severity, 'value') else str(i.severity),
                type="security",
                line=i.location.line,
                title=i.title,
                description=i.description + (
                    f"\n\n⚠️ Vulnerability simulation: {i.vulnerability_simulation}"
                    if i.vulnerability_simulation else ""
                ),
                educational_explanation=i.vulnerability_simulation,
                fix_guidance=i.remediation,
                source=i.source.value if hasattr(i.source, 'value') else str(i.source),
                confidence=round(i.confidence, 2),
                confidence_tier=i.confidence_tier.value if hasattr(i.confidence_tier, 'value') else str(i.confidence_tier),
            )
            for i in report.security_issues
        ],
        suggestions=[
            FindingResponse(
                id=str(s.id),
                severity=None,
                type="suggestion",
                line=s.location.line if s.location else 0,
                title=s.title,
                description=s.description,
                educational_explanation=s.example,
                fix_guidance="",
                source=s.source.value if hasattr(s.source, 'value') else str(s.source),
                confidence=round(s.confidence, 2),
                confidence_tier=s.confidence_tier.value if hasattr(s.confidence_tier, 'value') else str(s.confidence_tier),
            )
            for s in report.suggestions
        ],
        test_suggestions=[
            TestSuggestionResponse(
                test_name=t.test_name,
                description=t.description,
                edge_case=t.edge_case,
            )
            for t in getattr(report, "test_suggestions", [])
        ],
        visible_findings=report.visible_findings,
        total_findings=report.total_findings,
        analysis_duration_ms=report.analysis_duration_ms,
        ai_summary=getattr(report, "ai_summary", "") or "",
        intent_analysis=getattr(report, "intent_analysis", "") or "",
        intent_gap=getattr(report, "intent_gap", "") or "",
        ai_available=getattr(report, "ai_available", True),
        refactored_code=getattr(report, "refactored_code", ""),
        execution_result=dataclasses.asdict(report.execution_result) if getattr(report, "execution_result", None) else None,
        warnings=validation.warnings,
    )


# ── History Endpoints ─────────────────────────────────────────────────────────

class HistoryItem(BaseModel):
    submission_id: str
    language: str
    status: str
    created_at: str
    score_overall: int
    total_findings: int


class HistoryResponse(BaseModel):
    items: list[HistoryItem]
    total: int


class ReportDetailResponse(BaseModel):
    submission_id: str
    language: str
    code: str
    status: str
    created_at: str
    report: dict | None = None
    execution_result: dict | None = None


@router.get(
    "/history",
    response_model=HistoryResponse,
    status_code=status.HTTP_200_OK,
    summary="Get past code review history",
    description="Returns a list of all past code submissions and their analysis summary.",
)
async def get_history(
    session=Depends(get_db_session),
) -> HistoryResponse:
    repo = SubmissionRepository(session)
    items = await repo.get_student_history(student_id=None)
    return HistoryResponse(
        items=[HistoryItem(**i) for i in items],
        total=len(items),
    )


@router.get(
    "/{submission_id}",
    response_model=ReportDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Get full report for a submission",
    description="Returns the submitted code and complete analysis report for a given submission ID.",
)
async def get_submission_report(
    submission_id: str,
    session=Depends(get_db_session),
) -> ReportDetailResponse:
    repo = SubmissionRepository(session)
    data = await repo.get_full_report(submission_id)
    if not data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "NOT_FOUND", "message": "Submission not found"},
        )
    sub = data["submission"]
    return ReportDetailResponse(
        submission_id=sub.get("id") or submission_id,
        language=sub["language"],
        code=sub.get("code", ""),
        status=sub["status"],
        created_at=sub["created_at"],
        report=data.get("report"),
        execution_result=data.get("report", {}).get("execution_result") if data.get("report") else None,
    )
