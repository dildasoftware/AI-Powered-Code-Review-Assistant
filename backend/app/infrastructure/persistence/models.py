"""
SQLAlchemy 2.0 async ORM Models — PostgreSQL schema.

Event sourcing pattern: analysis_events table is append-only.
This gives us full history of every finding across all submissions.

Tables:
    users           → Students and teachers
    assignments     → Teacher-created assignments
    submissions     → Student code submissions (one per analysis run)
    feedback_reports → Stored analysis results (JSONB for flexibility)
    analysis_events → Immutable event log (event sourcing)
    student_profiles → Adaptive profile per student
    llm_cost_events  → Token + cost log for every LLM call
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    BigInteger, Boolean, Column, DateTime, Float, ForeignKey,
    Integer, String, Text, UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, relationship


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    """All models share this base."""
    pass


# ──────────────────────────────────────────────────────────────────
# Users
# ──────────────────────────────────────────────────────────────────

class User(Base):
    __tablename__ = "users"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String(255), unique=True, nullable=False, index=True)
    username = Column(String(100), unique=True, nullable=False)
    hashed_password = Column(String(128), nullable=False)
    role = Column(String(20), nullable=False, default="student")  # student|teacher|admin
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)

    # Relationships
    submissions = relationship("Submission", back_populates="student", lazy="dynamic")
    profile = relationship("StudentProfile", back_populates="student", uselist=False)


# ──────────────────────────────────────────────────────────────────
# Assignments
# ──────────────────────────────────────────────────────────────────

class Assignment(Base):
    __tablename__ = "assignments"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    teacher_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    title = Column(String(255), nullable=False)
    goal = Column(Text, default="")
    constraints = Column(JSONB, default=list)   # e.g. ["use recursion", "O(n) complexity"]
    language = Column(String(50), default="python")
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow)

    submissions = relationship("Submission", back_populates="assignment", lazy="dynamic")


# ──────────────────────────────────────────────────────────────────
# Submissions
# ──────────────────────────────────────────────────────────────────

class Submission(Base):
    __tablename__ = "submissions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    student_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    assignment_id = Column(UUID(as_uuid=True), ForeignKey("assignments.id"), nullable=True)
    code = Column(Text, nullable=False)
    language = Column(String(50), default="python")
    student_level = Column(String(20), default="beginner")
    attempt_number = Column(Integer, default=1)

    # Status: pending | processing | completed | failed
    status = Column(String(20), default="pending", nullable=False, index=True)
    celery_task_id = Column(String(255), nullable=True)     # Celery task tracking

    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    student = relationship("User", back_populates="submissions")
    assignment = relationship("Assignment", back_populates="submissions")
    report = relationship("FeedbackReport", back_populates="submission", uselist=False)
    events = relationship("AnalysisEvent", back_populates="submission", lazy="dynamic")


# ──────────────────────────────────────────────────────────────────
# Feedback Reports
# ──────────────────────────────────────────────────────────────────

class FeedbackReport(Base):
    __tablename__ = "feedback_reports"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    submission_id = Column(
        UUID(as_uuid=True), ForeignKey("submissions.id"),
        nullable=False, unique=True, index=True
    )

    # Quality scores
    score_overall = Column(Integer, default=0)
    score_maintainability = Column(Integer, default=0)
    score_complexity = Column(Integer, default=0)
    score_security = Column(Integer, default=0)
    score_readability = Column(Integer, default=0)
    score_ai_semantic = Column(Integer, default=50)

    # All findings stored as JSONB for flexibility
    bugs = Column(JSONB, default=list)
    code_smells = Column(JSONB, default=list)
    security_issues = Column(JSONB, default=list)
    suggestions = Column(JSONB, default=list)
    test_suggestions = Column(JSONB, default=list)

    # AI layer output
    ai_summary = Column(Text, default="")
    intent_analysis = Column(Text, default="")
    intent_gap = Column(Text, default="")

    # Stats
    total_findings = Column(Integer, default=0)
    visible_findings = Column(Integer, default=3)
    analysis_duration_ms = Column(Integer, default=0)
    ai_available = Column(Boolean, default=True)
    execution_result = Column(JSONB, nullable=True)

    created_at = Column(DateTime(timezone=True), default=_utcnow)

    submission = relationship("Submission", back_populates="report")


# ──────────────────────────────────────────────────────────────────
# Analysis Events (Event Sourcing — append only)
# ──────────────────────────────────────────────────────────────────

class AnalysisEvent(Base):
    """
    Immutable event log. Never update or delete rows.
    Enables: historical queries, trend analysis, teacher dashboard.
    """
    __tablename__ = "analysis_events"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    submission_id = Column(UUID(as_uuid=True), ForeignKey("submissions.id"), nullable=False, index=True)
    student_id = Column(UUID(as_uuid=True), nullable=True, index=True)
    event_type = Column(String(50), nullable=False)   # pipeline_started|analyzer_done|ai_done|completed
    payload = Column(JSONB, default=dict)              # Event-specific data
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    submission = relationship("Submission", back_populates="events")


# ──────────────────────────────────────────────────────────────────
# Student Profiles (Adaptive Pedagogy)
# ──────────────────────────────────────────────────────────────────

class StudentProfile(Base):
    __tablename__ = "student_profiles"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    student_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, unique=True, index=True)
    level = Column(String(20), default="beginner")
    error_frequencies = Column(JSONB, default=dict)   # {"missing_base_case": 5}
    score_history = Column(JSONB, default=list)        # [[timestamp, score], ...]
    strengths = Column(JSONB, default=list)
    submission_count = Column(Integer, default=0)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)

    student = relationship("User", back_populates="profile")


# ──────────────────────────────────────────────────────────────────
# LLM Cost Events
# ──────────────────────────────────────────────────────────────────

class LLMCostEvent(Base):
    """Every LLM call is costed here. No exceptions."""
    __tablename__ = "llm_cost_events"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    submission_id = Column(UUID(as_uuid=True), nullable=True, index=True)
    model = Column(String(50), nullable=False)
    prompt_type = Column(String(50), nullable=False)   # review|intent|socratic|validate
    tokens_in = Column(Integer, default=0)
    tokens_out = Column(Integer, default=0)
    cost_usd = Column(Float, default=0.0)
    duration_ms = Column(Integer, default=0)
    created_at = Column(DateTime(timezone=True), default=_utcnow)
