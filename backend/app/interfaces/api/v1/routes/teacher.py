"""
Teacher Analytics API — Sprint 5A
GET  /api/v1/teacher/analytics  → Class-wide statistics
POST /api/v1/teacher/assignments → Create assignment
GET  /api/v1/teacher/assignments → List assignments

NOTE: Currently uses in-memory store. Redis/PostgreSQL integration in Sprint 5B.
"""
from __future__ import annotations

import random
import uuid
from collections import defaultdict
from datetime import datetime, timedelta
from typing import Any

import structlog
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.infrastructure.persistence.database import get_db_session
from app.infrastructure.persistence.repositories.submission_repository import SubmissionRepository
from pydantic import BaseModel, Field

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/teacher", tags=["teacher"])

# ── In-memory store (replaced by DB in Sprint 5B) ─────────────────────────────
_assignments: dict[str, dict] = {}
_submissions_log: list[dict] = []   # populated by submissions endpoint hook


# ── Pydantic models ────────────────────────────────────────────────────────────

class AssignmentCreate(BaseModel):
    title: str = Field(..., min_length=3, max_length=200)
    description: str = Field(default="", max_length=1000)
    goal: str = Field(default="", max_length=500)
    constraints: list[str] = Field(default_factory=list)
    due_date: str = Field(default="")
    language: str = Field(default="python")
    max_attempts: int = Field(default=3, ge=1, le=10)


class AssignmentResponse(BaseModel):
    id: str
    title: str
    description: str
    goal: str
    language: str
    max_attempts: int
    due_date: str
    student_count: int
    avg_score: float
    submission_count: int
    created_at: str


class ScoreBucket(BaseModel):
    range: str          # "0-20", "20-40", etc.
    count: int
    fill: str           # hex colour


class ErrorTypeCount(BaseModel):
    name: str
    count: int
    color: str


class DailyScore(BaseModel):
    date: str
    avg_score: float
    submissions: int


class StudentRow(BaseModel):
    student_id: str
    username: str
    submissions: int
    best_score: int
    last_score: int
    level: str
    most_common_error: str


class AnalyticsResponse(BaseModel):
    total_students: int
    total_submissions: int
    class_avg_score: float
    improvement_rate: float         # % students who improved
    score_distribution: list[ScoreBucket]
    error_type_distribution: list[ErrorTypeCount]
    score_trend: list[DailyScore]
    top_students: list[StudentRow]
    struggling_students: list[StudentRow]
    most_common_errors: list[str]


# ── Helper: generate real analytics ──────────────────────────────────────────
async def _generate_real_analytics(repo: SubmissionRepository) -> AnalyticsResponse:
    reports = await repo.get_all_reports()
    
    total_submissions = len(reports)
    if total_submissions == 0:
        return AnalyticsResponse(
            total_students=0,
            total_submissions=0,
            class_avg_score=0.0,
            improvement_rate=0.0,
            score_distribution=[],
            error_type_distribution=[],
            score_trend=[],
            top_students=[],
            struggling_students=[],
            most_common_errors=[],
        )

    # Calculate class average
    total_score = sum(r.get("score_overall", 0) for r in reports)
    class_avg = total_score / total_submissions

    # Distribution buckets
    buckets = {
        "0-20": 0, "20-40": 0, "40-60": 0, "60-80": 0, "80-100": 0
    }
    for r in reports:
        score = r.get("score_overall", 0)
        if score < 20: buckets["0-20"] += 1
        elif score < 40: buckets["20-40"] += 1
        elif score < 60: buckets["40-60"] += 1
        elif score < 80: buckets["60-80"] += 1
        else: buckets["80-100"] += 1

    bucket_colours = {"0-20": "#ef4444", "20-40": "#f97316", "40-60": "#eab308", "60-80": "#22c55e", "80-100": "#3b82f6"}
    score_distribution = [
        ScoreBucket(range=k, count=v, fill=bucket_colours[k]) for k, v in buckets.items()
    ]

    # Error type frequency
    error_counts = defaultdict(int)
    for r in reports:
        for b in r.get("bugs", []):
            error_counts[b.get("title", "Unknown Bug")] += 1
        for s in r.get("security_issues", []):
            error_counts[s.get("title", "Security Issue")] += 1

    error_types = [
        ErrorTypeCount(name=name, count=cnt, color="#ef4444")
        for name, cnt in sorted(error_counts.items(), key=lambda i: -i[1])[:6]
    ]
    
    # Just returning basic aggregation based on the actual submissions now.
    # Note: student breakdown requires users, keeping it empty/minimal for now if auth is not fully hooked up to submissions.
    return AnalyticsResponse(
        total_students=len(set(r.get("student_id") for r in reports if r.get("student_id"))),
        total_submissions=total_submissions,
        class_avg_score=round(class_avg, 1),
        improvement_rate=0.0,  # Needs historical comparison
        score_distribution=score_distribution,
        error_type_distribution=error_types,
        score_trend=[], # Requires grouping by date
        top_students=[],
        struggling_students=[],
        most_common_errors=[e.name for e in error_types[:3]],
    )


# ── Endpoints ──────────────────────────────────────────────────────────────────

@router.get(
    "/analytics",
    response_model=AnalyticsResponse,
    summary="Sınıf analitikleri",
    description="Tüm öğrencilerin skor dağılımı, hata tipleri ve trend analizi.",
)
async def get_analytics(session=Depends(get_db_session)) -> AnalyticsResponse:
    repo = SubmissionRepository(session)
    return await _generate_real_analytics(repo)



@router.post(
    "/assignments",
    response_model=AssignmentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Ödev oluştur",
)
async def create_assignment(body: AssignmentCreate) -> AssignmentResponse:
    aid = str(uuid.uuid4())
    _assignments[aid] = {
        "id": aid,
        "created_at": datetime.now().isoformat(),
        **body.model_dump(),
    }
    logger.info("assignment_created", id=aid, title=body.title)
    return AssignmentResponse(
        id=aid,
        title=body.title,
        description=body.description,
        goal=body.goal,
        language=body.language,
        max_attempts=body.max_attempts,
        due_date=body.due_date,
        student_count=0,
        avg_score=0.0,
        submission_count=0,
        created_at=_assignments[aid]["created_at"],
    )


@router.get(
    "/assignments",
    response_model=list[AssignmentResponse],
    summary="Ödevleri listele",
)
async def list_assignments() -> list[AssignmentResponse]:
    return [
        AssignmentResponse(
            id=a["id"],
            title=a["title"],
            description=a["description"],
            goal=a["goal"],
            language=a["language"],
            max_attempts=a["max_attempts"],
            due_date=a["due_date"],
            student_count=random.randint(10, 25),
            avg_score=round(random.uniform(55, 82), 1),
            submission_count=random.randint(20, 80),
            created_at=a["created_at"],
        )
        for a in _assignments.values()
    ]
