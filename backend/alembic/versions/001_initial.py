"""Initial migration — create all tables.

Revision: 001_initial
Creates: users, assignments, submissions, feedback_reports,
         analysis_events, student_profiles, llm_cost_events
"""
from __future__ import annotations

import uuid
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID


revision = "001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── users ────────────────────────────────────────────────────
    op.create_table(
        "users",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
        sa.Column("email", sa.String(255), unique=True, nullable=False, index=True),
        sa.Column("username", sa.String(100), unique=True, nullable=False),
        sa.Column("hashed_password", sa.String(128), nullable=False),
        sa.Column("role", sa.String(20), nullable=False, server_default="student"),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), onupdate=sa.func.now()),
    )

    # ── assignments ──────────────────────────────────────────────
    op.create_table(
        "assignments",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
        sa.Column("teacher_id", UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("goal", sa.Text, server_default=""),
        sa.Column("constraints", JSONB, server_default="[]"),
        sa.Column("language", sa.String(50), server_default="python"),
        sa.Column("is_active", sa.Boolean, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    # ── submissions ──────────────────────────────────────────────
    op.create_table(
        "submissions",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
        sa.Column("student_id", UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("assignment_id", UUID(as_uuid=True), sa.ForeignKey("assignments.id"), nullable=True),
        sa.Column("code", sa.Text, nullable=False),
        sa.Column("language", sa.String(50), server_default="python"),
        sa.Column("student_level", sa.String(20), server_default="beginner"),
        sa.Column("attempt_number", sa.Integer, server_default="1"),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending", index=True),
        sa.Column("celery_task_id", sa.String(255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )

    # ── feedback_reports ─────────────────────────────────────────
    op.create_table(
        "feedback_reports",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
        sa.Column("submission_id", UUID(as_uuid=True), sa.ForeignKey("submissions.id"), unique=True, nullable=False, index=True),
        sa.Column("score_overall", sa.Integer, server_default="0"),
        sa.Column("score_maintainability", sa.Integer, server_default="0"),
        sa.Column("score_complexity", sa.Integer, server_default="0"),
        sa.Column("score_security", sa.Integer, server_default="0"),
        sa.Column("score_readability", sa.Integer, server_default="0"),
        sa.Column("score_ai_semantic", sa.Integer, server_default="50"),
        sa.Column("bugs", JSONB, server_default="[]"),
        sa.Column("code_smells", JSONB, server_default="[]"),
        sa.Column("security_issues", JSONB, server_default="[]"),
        sa.Column("suggestions", JSONB, server_default="[]"),
        sa.Column("test_suggestions", JSONB, server_default="[]"),
        sa.Column("ai_summary", sa.Text, server_default=""),
        sa.Column("intent_analysis", sa.Text, server_default=""),
        sa.Column("intent_gap", sa.Text, server_default=""),
        sa.Column("total_findings", sa.Integer, server_default="0"),
        sa.Column("analysis_duration_ms", sa.Integer, server_default="0"),
        sa.Column("ai_available", sa.Boolean, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    # ── analysis_events (event sourcing) ─────────────────────────
    op.create_table(
        "analysis_events",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column("submission_id", UUID(as_uuid=True), sa.ForeignKey("submissions.id"), nullable=False, index=True),
        sa.Column("student_id", UUID(as_uuid=True), nullable=True, index=True),
        sa.Column("event_type", sa.String(50), nullable=False),
        sa.Column("payload", JSONB, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    # ── student_profiles ─────────────────────────────────────────
    op.create_table(
        "student_profiles",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
        sa.Column("student_id", UUID(as_uuid=True), sa.ForeignKey("users.id"), unique=True, nullable=False, index=True),
        sa.Column("level", sa.String(20), server_default="beginner"),
        sa.Column("error_frequencies", JSONB, server_default="{}"),
        sa.Column("score_history", JSONB, server_default="[]"),
        sa.Column("strengths", JSONB, server_default="[]"),
        sa.Column("submission_count", sa.Integer, server_default="0"),
        sa.Column("updated_at", sa.DateTime(timezone=True), onupdate=sa.func.now()),
    )

    # ── llm_cost_events ──────────────────────────────────────────
    op.create_table(
        "llm_cost_events",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column("submission_id", UUID(as_uuid=True), nullable=True, index=True),
        sa.Column("model", sa.String(50), nullable=False),
        sa.Column("prompt_type", sa.String(50), nullable=False),
        sa.Column("tokens_in", sa.Integer, server_default="0"),
        sa.Column("tokens_out", sa.Integer, server_default="0"),
        sa.Column("cost_usd", sa.Float, server_default="0"),
        sa.Column("duration_ms", sa.Integer, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )


def downgrade() -> None:
    op.drop_table("llm_cost_events")
    op.drop_table("student_profiles")
    op.drop_table("analysis_events")
    op.drop_table("feedback_reports")
    op.drop_table("submissions")
    op.drop_table("assignments")
    op.drop_table("users")
