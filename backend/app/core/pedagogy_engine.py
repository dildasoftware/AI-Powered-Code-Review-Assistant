"""
Pedagogy Engine — Adaptive, educational feedback generation.

Responsibilities:
1. Adjust feedback TONE based on student level
2. Apply COGNITIVE LOAD GOVERNOR — don't overwhelm beginners
3. Detect RECURRING PATTERNS from student history
4. Generate SOCRATIC QUESTIONS instead of direct answers
5. Build adaptive summary using Bloom's Taxonomy levels

This is what separates our tool from every competitor.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

import structlog

from app.domain.entities import (
    Bug,
    CodeSmell,
    FeedbackReport,
    SecurityIssue,
    StudentLevel,
    StudentProfile,
    Suggestion,
)

if TYPE_CHECKING:
    pass

logger = structlog.get_logger(__name__)

# Max visible issues per student level (cognitive load theory)
_MAX_VISIBLE: dict[StudentLevel, int] = {
    StudentLevel.BEGINNER: 3,
    StudentLevel.INTERMEDIATE: 5,
    StudentLevel.ADVANCED: 8,
}

# Issue priority weights — what matters most for learning
_PRIORITY_WEIGHTS = {
    "severity_critical": 100,
    "severity_high": 80,
    "severity_medium": 60,
    "severity_low": 30,
    "source_combined": 30,  # bonus: both AI + static confirmed
    "source_static": 20,
    "source_ai": 10,
    "recurring_issue": 25,  # extra priority if student keeps making this mistake
    "educational_value": 15,  # bugs with rich explanations get a boost
}


@dataclass
class PedagogyEngine:
    """
    Post-processor that orders, prioritizes, and contextualizes findings
    based on student profile and pedagogical best practices.
    """

    def apply(
        self,
        report: FeedbackReport,
        profile: StudentProfile | None,
    ) -> FeedbackReport:
        """
        Main entry point. Returns modified report with:
        - Prioritized visibility
        - Personalized messaging flags
        - Recurring issue annotations
        """
        level = report.context.student_level if report.context else StudentLevel.BEGINNER
        max_visible = _MAX_VISIBLE[level]

        # 1. Tag recurring issues (if history exists)
        if profile:
            self._tag_recurring_issues(report, profile)

        # 2. Score + sort all findings
        scored_bugs = sorted(
            report.bugs,
            key=lambda b: self._score_bug(b, profile),
            reverse=True
        )
        scored_smells = sorted(
            report.code_smells,
            key=lambda s: self._score_smell(s, profile),
            reverse=True
        )

        report.bugs = scored_bugs
        report.code_smells = scored_smells

        # 3. Apply cognitive load governor
        total = (
            len(report.bugs)
            + len(report.code_smells)
            + len(report.security_issues)
            + len(report.suggestions)
        )
        report.total_findings = total
        report.visible_findings = min(max_visible, total)

        logger.info(
            "pedagogy_engine_applied",
            student_level=level.value,
            max_visible=max_visible,
            total_findings=total,
            visible=report.visible_findings,
        )
        return report

    def _score_bug(self, bug: Bug, profile: StudentProfile | None) -> float:
        score = 0.0

        # Severity weight
        score += _PRIORITY_WEIGHTS.get(f"severity_{bug.severity.value}", 30)

        # Source corroboration
        score += _PRIORITY_WEIGHTS.get(f"source_{bug.source.value}", 10)

        # Educational richness
        if bug.educational_explanation:
            score += _PRIORITY_WEIGHTS["educational_value"]

        # Recurring issue boost
        if profile and bug.title in profile.error_frequencies:
            score += _PRIORITY_WEIGHTS["recurring_issue"]

        # Confidence multiplier
        score *= bug.confidence

        return score

    def _score_smell(self, smell: CodeSmell, profile: StudentProfile | None) -> float:
        score = 40.0  # Base for smells
        score += _PRIORITY_WEIGHTS.get(f"source_{smell.source.value}", 10)
        if profile and smell.title in profile.error_frequencies:
            score += _PRIORITY_WEIGHTS["recurring_issue"]
        score *= smell.confidence
        return score

    def _tag_recurring_issues(
        self,
        report: FeedbackReport,
        profile: StudentProfile,
    ) -> None:
        """
        If a student repeatedly makes the same mistake,
        annotate it and bump priority for the teacher dashboard.
        """
        for bug in report.bugs:
            freq = profile.error_frequencies.get(bug.title, 0)
            if freq >= 3:
                bug.educational_explanation = (
                    f"⚠️ TEKRAR EDEN SORUN ({freq} kez görüldü): "
                    + bug.educational_explanation
                )
                logger.info(
                    "recurring_issue_flagged",
                    title=bug.title,
                    frequency=freq,
                )

    def generate_adaptive_summary(
        self,
        report: FeedbackReport,
        ai_summary: str,
        profile: StudentProfile | None,
    ) -> str:
        """
        Produces a personalized preamble before the AI summary.
        Acknowledges progress if student improved, flags patterns if recurring.
        """
        level = report.context.student_level if report.context else StudentLevel.BEGINNER
        score = report.quality_score.overall
        parts: list[str] = []

        # Greet by level
        if level == StudentLevel.BEGINNER:
            parts.append("İyi deneme! Birlikte geliştirelim.")
        elif level == StudentLevel.INTERMEDIATE:
            parts.append("Analizin tamamlandı. İşte bulgular:")
        else:
            parts.append("Code review tamamlandı.")

        # Progress acknowledgement
        if profile and profile.score_history:
            last_score = profile.score_history[-1][1] if profile.score_history else 0
            delta = score - last_score
            if delta > 5:
                parts.append(f"📈 Önceki analize göre +{delta} puan gelişme!")
            elif delta < -5:
                parts.append(f"Bu sefer dikkat edilmesi gereken birkaç yeni alan var.")

        # Recurring warning
        if profile:
            recurring = [
                t for t, f in profile.error_frequencies.items() if f >= 3
            ]
            if recurring:
                top = recurring[0]
                parts.append(f"💡 Tekrar eden sorun: '{top}' — bu konuya odaklan.")

        parts.append(ai_summary)
        return " ".join(parts)
