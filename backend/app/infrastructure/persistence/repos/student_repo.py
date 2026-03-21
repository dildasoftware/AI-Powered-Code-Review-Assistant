"""
Student Profile Repository — Adaptive pedagogy persistence.
Tracks error frequencies, score history, and student level evolution.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.entities import StudentProfile as DomainProfile, StudentLevel
from app.infrastructure.persistence.models import StudentProfile as ProfileORM


class StudentProfileRepository:
    """Read and write student adaptive profiles."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_profile(self, student_id: uuid.UUID) -> DomainProfile | None:
        result = await self._session.execute(
            select(ProfileORM).where(ProfileORM.student_id == student_id)
        )
        orm = result.scalar_one_or_none()
        if orm is None:
            return None
        return self._to_domain(orm)

    async def upsert_profile(
        self,
        student_id: uuid.UUID,
        error_title: str | None = None,
        new_score: int | None = None,
    ) -> None:
        """
        Update student profile after each submission:
        - Increment error frequency for specific issues
        - Append score to history (max 50 entries)
        - Auto-promote level based on score trend
        """
        result = await self._session.execute(
            select(ProfileORM).where(ProfileORM.student_id == student_id)
        )
        orm = result.scalar_one_or_none()

        if orm is None:
            orm = ProfileORM(
                id=uuid.uuid4(),
                student_id=student_id,
                level="beginner",
                error_frequencies={},
                score_history=[],
                strengths=[],
            )
            self._session.add(orm)

        # Update error frequency
        if error_title:
            freqs = dict(orm.error_frequencies or {})
            freqs[error_title] = freqs.get(error_title, 0) + 1
            orm.error_frequencies = freqs

        # Append score
        if new_score is not None:
            history = list(orm.score_history or [])
            history.append([datetime.now(timezone.utc).isoformat(), new_score])
            history = history[-50:]  # Keep last 50
            orm.score_history = history

            # Auto-promote level
            if len(history) >= 5:
                recent = [h[1] for h in history[-5:]]
                avg = sum(recent) / len(recent)
                if avg >= 80:
                    orm.level = "advanced"
                elif avg >= 60:
                    orm.level = "intermediate"
                else:
                    orm.level = "beginner"

        orm.submission_count = (orm.submission_count or 0) + 1
        await self._session.commit()

    def _to_domain(self, orm: ProfileORM) -> DomainProfile:
        try:
            level = StudentLevel(orm.level)
        except ValueError:
            level = StudentLevel.BEGINNER

        max_visible = {"beginner": 3, "intermediate": 5, "advanced": 8}.get(orm.level, 3)

        return DomainProfile(
            student_id=orm.student_id,
            level=level,
            error_frequencies=dict(orm.error_frequencies or {}),
            score_history=list(orm.score_history or []),
            strengths=list(orm.strengths or []),
            max_visible_issues=max_visible,
        )
