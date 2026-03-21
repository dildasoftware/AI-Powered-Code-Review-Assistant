"""
Gamification API — Sprint 6A
POST /api/v1/gamification/xp  → Calculate XP and check badge unlocks
GET  /api/v1/gamification/badges → List all available badges
"""
from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel, Field
from typing import Optional

from app.core.gamification import (
    ALL_BADGES,
    Badge,
    calculate_xp,
    check_badges,
    get_level_info,
)

router = APIRouter(prefix="/gamification", tags=["gamification"])

# In-memory user XP store (DB in Sprint 6C)
_user_xp: dict[str, int] = {}
_user_badges: dict[str, set[str]] = {}
_user_submissions: dict[str, int] = {}
_user_socratic: dict[str, int] = {}
_user_last_score: dict[str, Optional[int]] = {}


# ── Pydantic models ───────────────────────────────────────────────────────────
class XPRequest(BaseModel):
    user_id: str = Field(default="anonymous")
    quality_score: int = Field(..., ge=0, le=100)
    bugs_found: int = Field(default=0, ge=0)
    security_issues: int = Field(default=0, ge=0)
    code_smells: int = Field(default=0, ge=0)
    readability_score: int = Field(default=0, ge=0, le=100)
    socratic_used: bool = Field(default=False)


class BadgeInfo(BaseModel):
    id: str
    name: str
    description: str
    icon: str
    color: str
    xp_reward: int
    rarity: str


class LevelInfoResponse(BaseModel):
    level: int
    title: str
    icon: str
    current_xp: int
    xp_for_next: int
    progress_pct: float


class XPResponse(BaseModel):
    xp_earned: int
    total_xp: int
    level_info: LevelInfoResponse
    newly_unlocked_badges: list[BadgeInfo]
    leveled_up: bool
    submission_count: int


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post(
    "/xp",
    response_model=XPResponse,
    summary="Analiz XP kazanımı ve rozet kontrolü",
)
async def earn_xp(req: XPRequest) -> XPResponse:
    uid = req.user_id

    # Init user data
    if uid not in _user_xp:
        _user_xp[uid] = 0
        _user_badges[uid] = set()
        _user_submissions[uid] = 0
        _user_socratic[uid] = 0
        _user_last_score[uid] = None

    # Track submission count
    _user_submissions[uid] += 1
    if req.socratic_used:
        _user_socratic[uid] += 1

    # Calculate XP
    xp = calculate_xp(
        quality_score=req.quality_score,
        bugs_found=req.bugs_found,
        security_issues=req.security_issues,
        code_smells=req.code_smells,
        previous_score=_user_last_score[uid],
    )

    # Level before
    old_level = get_level_info(_user_xp[uid]).level

    # Apply XP
    _user_xp[uid] += xp
    _user_last_score[uid] = req.quality_score

    # Level after
    new_level_info = get_level_info(_user_xp[uid])
    leveled_up = new_level_info.level > old_level

    # Check badges
    newly_unlocked = check_badges(
        quality_score=req.quality_score,
        bugs_found=req.bugs_found,
        security_issues=req.security_issues,
        code_smells=req.code_smells,
        readability_score=req.readability_score,
        submission_count=_user_submissions[uid],
        socratic_count=_user_socratic[uid],
        previous_score=_user_last_score[uid],
        already_unlocked=_user_badges[uid],
    )

    # Add badge XP rewards
    for badge in newly_unlocked:
        _user_xp[uid] += badge.xp_reward
        new_level_info = get_level_info(_user_xp[uid])

    return XPResponse(
        xp_earned=xp + sum(b.xp_reward for b in newly_unlocked),
        total_xp=_user_xp[uid],
        level_info=LevelInfoResponse(
            level=new_level_info.level,
            title=new_level_info.title,
            icon=new_level_info.icon,
            current_xp=new_level_info.current_xp,
            xp_for_next=new_level_info.xp_for_next,
            progress_pct=new_level_info.progress_pct,
        ),
        newly_unlocked_badges=[
            BadgeInfo(
                id=b.id, name=b.name, description=b.description,
                icon=b.icon, color=b.color, xp_reward=b.xp_reward, rarity=b.rarity,
            )
            for b in newly_unlocked
        ],
        leveled_up=leveled_up,
        submission_count=_user_submissions[uid],
    )


@router.get(
    "/badges",
    response_model=list[BadgeInfo],
    summary="Tüm rozetlerin listesi",
)
async def list_all_badges() -> list[BadgeInfo]:
    return [
        BadgeInfo(
            id=b.id, name=b.name, description=b.description,
            icon=b.icon, color=b.color, xp_reward=b.xp_reward, rarity=b.rarity,
        )
        for b in ALL_BADGES
    ]


@router.get(
    "/profile/{user_id}",
    summary="Kullanıcı profil özeti",
)
async def get_profile(user_id: str) -> dict:
    uid = user_id
    if uid not in _user_xp:
        return {"xp": 0, "level": 0, "badges": [], "submissions": 0}

    level = get_level_info(_user_xp[uid])
    return {
        "xp": _user_xp[uid],
        "level": level.level,
        "level_title": level.title,
        "level_icon": level.icon,
        "progress_pct": level.progress_pct,
        "xp_for_next": level.xp_for_next,
        "badges": list(_user_badges[uid]),
        "submissions": _user_submissions.get(uid, 0),
    }
