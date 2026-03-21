"""
User Repository — F0-2 Faza 0

Dual-mode:
  - DB available  → PostgreSQL (User ORM model)
  - DB unavailable → in-memory dict (dev/fallback)

This design means the rest of the app never needs to know which mode is active.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

import bcrypt

from app.infrastructure.persistence.database import DB_AVAILABLE


# ── In-memory fallback store ─────────────────────────────────────────────────
_mem_users: dict[str, dict] = {}   # email → user_dict


def _hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode(), bcrypt.gensalt()).decode()


def _verify_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain.encode(), hashed.encode())


# ── Repository ────────────────────────────────────────────────────────────────

class UserRepository:
    """
    Unified user data access.
    Uses DB when available, falls back to in-memory.
    """

    def __init__(self, session=None):
        self._session = session   # AsyncSession | None

    async def create(
        self,
        email: str,
        username: str,
        password: str,
        role: str = "student",
    ) -> dict:
        """Create a new user. Raises ValueError if email already exists."""
        if await self.get_by_email(email):
            raise ValueError("Bu e-posta adresi zaten kayıtlı")

        hashed = _hash_password(password)

        if self._session and DB_AVAILABLE:
            return await self._db_create(email, username, hashed, role)
        else:
            return self._mem_create(email, username, hashed, role)

    async def get_by_email(self, email: str) -> Optional[dict]:
        if self._session and DB_AVAILABLE:
            return await self._db_get_by_email(email)
        return self._mem_get_by_email(email)

    async def authenticate(self, email: str, password: str) -> Optional[dict]:
        user = await self.get_by_email(email)
        if not user:
            return None
        if not _verify_password(password, user["hashed_password"]):
            return None
        return user

    # ── In-memory implementations ─────────────────────────────────

    def _mem_create(self, email: str, username: str, hashed: str, role: str) -> dict:
        user = {
            "id": str(uuid.uuid4()),
            "email": email,
            "username": username,
            "hashed_password": hashed,
            "role": role,
            "is_active": True,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        _mem_users[email] = user
        return user

    def _mem_get_by_email(self, email: str) -> Optional[dict]:
        return _mem_users.get(email)

    # ── PostgreSQL implementations ────────────────────────────────

    async def _db_create(
        self, email: str, username: str, hashed: str, role: str
    ) -> dict:
        from app.infrastructure.persistence.models import User
        from sqlalchemy import select

        user_id = uuid.uuid4()
        user = User(
            id=user_id,
            email=email,
            username=username,
            hashed_password=hashed,
            role=role,
        )
        self._session.add(user)
        await self._session.commit()
        await self._session.refresh(user)
        return self._orm_to_dict(user)

    async def _db_get_by_email(self, email: str) -> Optional[dict]:
        from app.infrastructure.persistence.models import User
        from sqlalchemy import select

        result = await self._session.execute(
            select(User).where(User.email == email)
        )
        user = result.scalar_one_or_none()
        return self._orm_to_dict(user) if user else None

    @staticmethod
    def _orm_to_dict(user) -> dict:
        return {
            "id": str(user.id),
            "email": user.email,
            "username": user.username,
            "hashed_password": user.hashed_password,
            "role": user.role,
            "is_active": user.is_active,
            "created_at": user.created_at.isoformat(),
        }
