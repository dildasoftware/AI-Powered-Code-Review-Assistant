"""
Gamification Engine — Sprint 6A
XP calculation, badge unlocking, streak tracking.

Every time a student submits code, they earn XP based on:
- Finding bugs (they knew about them or not)
- Score improvement over baseline
- Number of issues fixed
- Code quality score achieved

Badges unlock permanently and are stored in-memory (DB in Sprint 6C).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Optional


# ── Badge definitions ──────────────────────────────────────────────────────────
@dataclass(frozen=True)
class Badge:
    id: str
    name: str
    description: str
    icon: str          # emoji
    color: str         # hex
    xp_reward: int
    rarity: str        # "common", "rare", "epic", "legendary"


ALL_BADGES: list[Badge] = [
    # Quality badges
    Badge("first_submit",    "İlk Adım",         "İlk kod analizini yaptın",                "🚀", "#6366f1", 50,  "common"),
    Badge("perfect_score",   "Mükemmeliyetçi",   "100/100 kalite skoru aldın",              "💎", "#f59e0b", 500, "legendary"),
    Badge("score_80",        "Kalite Ustası",     "80+ kalite skoru elde ettin",             "⭐", "#8b5cf6", 150, "rare"),
    Badge("score_90",        "Mükemmele Yakın",   "90+ kalite skoru elde ettin",             "🌟", "#f59e0b", 300, "epic"),
    # Security badges
    Badge("sec_hunter",      "Güvenlik Avcısı",   "İlk güvenlik açığını tespit ettin",       "🔒", "#ef4444", 100, "rare"),
    Badge("no_secrets",      "Sır Saklayan",      "Hardcoded secret olmayan kod yazdın",     "🛡️", "#22c55e", 80,  "common"),
    # Bug badges
    Badge("bug_hunter",      "Bug Avcısı",        "5+ bug tespit edildi ve düzeltildi",      "🐛", "#f97316", 120, "rare"),
    Badge("bug_free",        "Bug Yok!",          "Hiç bug olmayan kod yazdın",              "✅", "#22c55e", 200, "epic"),
    # Clean code badges
    Badge("clean_coder",     "Temiz Kodcu",       "Code smell olmayan kod yazdın",           "✨", "#06b6d4", 150, "rare"),
    Badge("readable",        "Okunabilir Kod",    "Readability skoru 100 olan kod yazdın",   "📖", "#8b5cf6", 100, "rare"),
    # Streak badges
    Badge("streak_3",        "3 Gün Serisi",      "3 gün üst üste analiz yaptın",           "🔥", "#f97316", 100, "common"),
    Badge("streak_7",        "Haftalık Seri",     "7 gün üst üste analiz yaptın",           "🔥", "#ef4444", 250, "epic"),
    # Improvement badges
    Badge("improver",        "Gelişim Odaklı",    "Bir kod parçasını 20 puan geliştirdin",   "📈", "#22c55e", 150, "rare"),
    Badge("socratic_user",   "Sokratçı",          "Socratic Tutor'ı 5 kez kullandın",        "🦉", "#8b5cf6", 80,  "common"),
]

BADGE_MAP = {b.id: b for b in ALL_BADGES}


# ── XP calculation ────────────────────────────────────────────────────────────
def calculate_xp(
    quality_score: int,
    bugs_found: int,
    security_issues: int,
    code_smells: int,
    previous_score: Optional[int] = None,
) -> int:
    """
    XP formula:
    - Base XP from quality score (0-50)
    - Bonus for findings (encourages awareness)
    - Improvement bonus (biggest motivator)
    """
    # Base: score / 2 (0–50 XP)
    base = max(5, quality_score // 2)

    # Findings awareness bonus
    findings_bonus = (bugs_found * 8) + (security_issues * 15) + (code_smells * 4)
    findings_bonus = min(50, findings_bonus)   # cap at 50

    # Improvement bonus (max 100 XP)
    improvement_bonus = 0
    if previous_score is not None:
        improvement = quality_score - previous_score
        if improvement > 0:
            improvement_bonus = min(100, int(improvement * 3))

    # Quality milestone bonus
    milestone_bonus = 0
    if quality_score >= 90:
        milestone_bonus = 50
    elif quality_score >= 80:
        milestone_bonus = 25
    elif quality_score >= 70:
        milestone_bonus = 10

    total = base + findings_bonus + improvement_bonus + milestone_bonus
    return max(10, total)   # minimum 10 XP always


# ── Badge checking ────────────────────────────────────────────────────────────
def check_badges(
    quality_score: int,
    bugs_found: int,
    security_issues: int,
    code_smells: int,
    readability_score: int,
    submission_count: int,
    socratic_count: int,
    previous_score: Optional[int],
    already_unlocked: set[str],
) -> list[Badge]:
    """Returns newly unlocked badges (not already in already_unlocked)."""
    newly_unlocked: list[Badge] = []

    def unlock(badge_id: str) -> None:
        if badge_id not in already_unlocked:
            badge = BADGE_MAP.get(badge_id)
            if badge:
                newly_unlocked.append(badge)
                already_unlocked.add(badge_id)

    # First submission
    if submission_count == 1:
        unlock("first_submit")

    # Score-based
    if quality_score == 100:
        unlock("perfect_score")
    if quality_score >= 90:
        unlock("score_90")
    if quality_score >= 80:
        unlock("score_80")

    # Bug-free
    if bugs_found == 0:
        unlock("bug_free")
    elif bugs_found >= 5:
        unlock("bug_hunter")

    # Security
    if security_issues > 0:
        unlock("sec_hunter")
    if security_issues == 0:
        unlock("no_secrets")

    # Clean code
    if code_smells == 0:
        unlock("clean_coder")

    # Readability
    if readability_score >= 100:
        unlock("readable")

    # Improvement
    if previous_score is not None and (quality_score - previous_score) >= 20:
        unlock("improver")

    # Socratic usage
    if socratic_count >= 5:
        unlock("socratic_user")

    return newly_unlocked


# ── Level system ──────────────────────────────────────────────────────────────
@dataclass
class LevelInfo:
    level: int
    title: str
    icon: str
    current_xp: int
    xp_for_next: int
    progress_pct: float   # 0-100


LEVEL_TITLES = [
    (0,    "Başlangıç",    "🌱"),
    (100,  "Öğrenen",      "📚"),
    (300,  "Gelişen",      "🔧"),
    (600,  "Deneyimli",    "⚡"),
    (1000, "Uzman",        "🏆"),
    (1500, "Usta",         "⭐"),
    (2500, "Bilge",        "🧠"),
    (4000, "Efsane",       "💎"),
]


def get_level_info(total_xp: int) -> LevelInfo:
    level = 0
    title = "Başlangıç"
    icon = "🌱"
    current_threshold = 0
    next_threshold = 100

    for i, (threshold, t, ic) in enumerate(LEVEL_TITLES):
        if total_xp >= threshold:
            level = i
            title = t
            icon = ic
            current_threshold = threshold
            next_threshold = LEVEL_TITLES[i + 1][0] if i + 1 < len(LEVEL_TITLES) else threshold + 2000
        else:
            break

    xp_in_level = total_xp - current_threshold
    xp_needed = next_threshold - current_threshold
    progress = min(100.0, (xp_in_level / xp_needed) * 100) if xp_needed > 0 else 100.0

    return LevelInfo(
        level=level,
        title=title,
        icon=icon,
        current_xp=total_xp,
        xp_for_next=next_threshold,
        progress_pct=round(progress, 1),
    )
