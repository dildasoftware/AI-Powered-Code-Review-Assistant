"""
Authentication routes — F0-2 Faza 0

Dual-mode auth:
 - DB available  → UserRepository with PostgreSQL
 - DB unavailable → UserRepository with in-memory fallback

JWT token generation is always the same regardless of storage backend.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from jose import jwt
from pydantic import BaseModel, EmailStr, Field
from app.core.rate_limit import SafeRateLimiter as RateLimiter

from app.core.config import settings
from app.infrastructure.persistence.database import get_db_session
from app.infrastructure.persistence.repositories.user_repository import UserRepository

router = APIRouter(prefix="/auth", tags=["auth"])

# ── JWT helpers ───────────────────────────────────────────────────────────────
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24      # 24 hours
REFRESH_TOKEN_EXPIRE_DAYS = 7


def _create_token(data: dict, expires_delta: timedelta) -> str:
    payload = data.copy()
    payload["exp"] = datetime.now(timezone.utc) + expires_delta
    return jwt.encode(payload, settings.secret_key, algorithm=ALGORITHM)


def _create_access_token(user_id: str, email: str, role: str) -> str:
    return _create_token(
        {"sub": user_id, "email": email, "role": role, "type": "access"},
        timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES),
    )


def _create_refresh_token(user_id: str) -> str:
    return _create_token(
        {"sub": user_id, "type": "refresh"},
        timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS),
    )


# ── Pydantic schemas ──────────────────────────────────────────────────────────
class RegisterRequest(BaseModel):
    email: EmailStr
    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=8, max_length=100)
    role: str = Field(default="student", pattern="^(student|teacher)$")


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: dict


class RefreshRequest(BaseModel):
    refresh_token: str


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Yeni kullanıcı kaydı",
    dependencies=[Depends(RateLimiter(times=5, seconds=60))]
)
async def register(
    req: RegisterRequest,
    session=Depends(get_db_session),
) -> TokenResponse:
    repo = UserRepository(session)
    try:
        user = await repo.create(
            email=req.email,
            username=req.username,
            password=req.password,
            role=req.role,
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "EMAIL_TAKEN", "message": str(e)},
        )

    access = _create_access_token(user["id"], user["email"], user["role"])
    refresh = _create_refresh_token(user["id"])

    return TokenResponse(
        access_token=access,
        refresh_token=refresh,
        user={
            "id": user["id"],
            "email": user["email"],
            "username": user["username"],
            "role": user["role"],
        },
    )


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Giriş yap",
    dependencies=[Depends(RateLimiter(times=10, seconds=60))]
)
async def login(
    req: LoginRequest,
    session=Depends(get_db_session),
) -> TokenResponse:
    repo = UserRepository(session)
    user = await repo.authenticate(req.email, req.password)

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "INVALID_CREDENTIALS", "message": "E-posta veya şifre hatalı"},
        )

    access = _create_access_token(user["id"], user["email"], user["role"])
    refresh = _create_refresh_token(user["id"])

    return TokenResponse(
        access_token=access,
        refresh_token=refresh,
        user={
            "id": user["id"],
            "email": user["email"],
            "username": user["username"],
            "role": user["role"],
        },
    )


@router.post(
    "/refresh",
    response_model=dict,
    summary="Access token yenile",
)
async def refresh_token(req: RefreshRequest) -> dict:
    try:
        payload = jwt.decode(req.refresh_token, settings.secret_key, algorithms=[ALGORITHM])
        if payload.get("type") != "refresh":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={"code": "INVALID_TOKEN", "message": "Geçersiz refresh token"},
            )
        user_id = payload["sub"]
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "TOKEN_EXPIRED", "message": "Token süresi dolmuş"},
        )

    new_access = _create_token(
        {"sub": user_id, "type": "access"},
        timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES),
    )
    return {"access_token": new_access, "token_type": "bearer"}


@router.get("/me", summary="Mevcut kullanıcı bilgisi")
async def get_me(session=Depends(get_db_session)) -> dict:
    """Placeholder — real implementation needs JWT middleware."""
    return {"message": "JWT middleware sprinte entegre edilecek"}
