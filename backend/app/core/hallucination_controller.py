"""
Hallucination Controller — 4-layer validation system.

Principle: An AI finding is only trusted as much as it's corroborated.
Each layer can reduce confidence. Findings below 0.40 are filtered out entirely.

Layer 1: Did static analysis also find this?  → confirm or penalize
Layer 2: Does the AST structure support this?  → confirm
Layer 3: Did AI express self-doubt?           → check confidence value
Layer 4: Is this a known hallucination pattern? → hard penalty

Evidence accumulates: "static_confirmed", "ast_confirmed", "ai_certain"
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import structlog

from app.domain.entities import Bug, CodeSmell, ConfidenceTier, FindingSource
from app.infrastructure.analyzers.ast_analyzer import ASTReport
from app.infrastructure.analyzers.static_analyzer import StaticReport

logger = structlog.get_logger(__name__)

# Known hallucination patterns — AI sometimes claims these incorrectly
_HALLUCINATION_PATTERNS: list[tuple[str, str]] = [
    # (regex on title+description, reason)
    (r"circular import", "Often incorrectly flagged without full module context"),
    (r"memory leak", "Python has GC; rarely a leak in student code"),
    (r"thread.?safe", "Hallucinated concurrency issues in single-threaded scripts"),
    (r"sql injection", "AI often reports this without seeing actual DB queries"),
]


@dataclass
class ValidatedFinding:
    original: Bug | CodeSmell
    final_confidence: float
    confidence_tier: ConfidenceTier
    evidence: list[str] = field(default_factory=list)
    filtered: bool = False


class HallucinationController:
    """
    Validates AI findings against deterministic analysis.
    Returns list of ValidatedFindings with adjusted confidences.
    """

    STATIC_CORROBORATION_BOOST = 1.0    # Multiplier: confirmed by static → trust fully
    NO_STATIC_CORROBORATION_PENALTY = 0.55  # 45% penalty if not in static report
    AST_CORROBORATION_BOOST = 1.0
    NO_AST_CORROBORATION_PENALTY = 0.80
    LOW_AI_SELF_CONFIDENCE_PENALTY = 0.65
    KNOWN_HALLUCINATION_PENALTY = 0.25
    FILTER_THRESHOLD = 0.40

    def validate_bugs(
        self,
        ai_bugs: list[Bug],
        static_report: StaticReport,
        ast_report: ASTReport,
    ) -> list[Bug]:
        """Returns only validated bugs, with adjusted confidence."""
        validated = []

        for bug in ai_bugs:
            result = self._validate_finding(bug, static_report, ast_report)
            if not result.filtered:
                bug.confidence = result.final_confidence
                bug.confidence_tier = result.confidence_tier
                bug.evidence = result.evidence
                # Mark source as COMBINED if static also found it
                if "static_confirmed" in result.evidence:
                    bug.source = FindingSource.COMBINED
                validated.append(bug)
            else:
                logger.debug(
                    "ai_bug_filtered_by_hallucination_controller",
                    title=bug.title,
                    line=bug.location.line,
                    final_confidence=result.final_confidence,
                )

        logger.info(
            "hallucination_controller_bugs",
            input_count=len(ai_bugs),
            output_count=len(validated),
            filtered_count=len(ai_bugs) - len(validated),
        )
        return validated

    def validate_smells(
        self,
        ai_smells: list[CodeSmell],
        static_report: StaticReport,
        ast_report: ASTReport,
    ) -> list[CodeSmell]:
        validated = []
        for smell in ai_smells:
            result = self._validate_finding(smell, static_report, ast_report)
            if not result.filtered:
                smell.confidence = result.final_confidence
                smell.confidence_tier = result.confidence_tier
                if "static_confirmed" in result.evidence:
                    smell.source = FindingSource.COMBINED
                validated.append(smell)
        return validated

    def _validate_finding(
        self,
        finding: Bug | CodeSmell,
        static_report: StaticReport,
        ast_report: ASTReport,
    ) -> ValidatedFinding:
        confidence = finding.confidence
        # Safer access to evidence in case it's missing on some types
        evidence: list[str] = list(getattr(finding, "evidence", []))

        # ── Layer 1: Static analysis cross-check ─────────────────────
        line = finding.location.line
        if static_report.has_issue_at_line(line):
            evidence.append("static_confirmed")
            # No penalty — static found it too
        else:
            confidence *= self.NO_STATIC_CORROBORATION_PENALTY
            evidence.append("static_not_confirmed")

        # ── Layer 2: AST structural corroboration ─────────────────────
        if isinstance(finding, CodeSmell):
            ast_supported = self._check_ast_supports_smell(finding, ast_report)
            if ast_supported:
                evidence.append("ast_confirmed")
            else:
                confidence *= self.NO_AST_CORROBORATION_PENALTY

        # ── Layer 3: AI self-confidence ───────────────────────────────
        if finding.confidence < 0.60:
            confidence *= self.LOW_AI_SELF_CONFIDENCE_PENALTY
            evidence.append("ai_low_confidence")
        else:
            evidence.append("ai_certain")

        # ── Layer 4: Known hallucination pattern detection ────────────
        text = f"{finding.title} {finding.description}".lower()
        for pattern, reason in _HALLUCINATION_PATTERNS:
            if re.search(pattern, text):
                confidence *= self.KNOWN_HALLUCINATION_PENALTY
                evidence.append(f"known_hallucination_pattern: {reason}")
                logger.warning(
                    "known_hallucination_pattern_detected",
                    title=finding.title,
                    pattern=pattern,
                )
                break  # One pattern match is enough

        # ── Final decision ────────────────────────────────────────────
        confidence = max(0.0, min(1.0, confidence))
        filtered = confidence < self.FILTER_THRESHOLD
        tier = self._get_tier(confidence)

        return ValidatedFinding(
            original=finding,
            final_confidence=round(confidence, 3),
            confidence_tier=tier,
            evidence=evidence,
            filtered=filtered,
        )

    def _check_ast_supports_smell(
        self, smell: CodeSmell, ast_report: ASTReport
    ) -> bool:
        """Check if AST data corroborates the smell type."""
        if smell.smell_type == "long_method":
            return any(f["line"] == smell.location.line for f in ast_report.long_functions)
        if smell.smell_type == "magic_number":
            return any(m["line"] == smell.location.line for m in ast_report.magic_numbers)
        if smell.smell_type == "deep_nesting":
            return any(d["line"] == smell.location.line for d in ast_report.deeply_nested)
        if smell.smell_type == "dead_code":
            return bool(ast_report.unused_imports)
        return True  # Other smell types: trust AI

    @staticmethod
    def _get_tier(confidence: float) -> ConfidenceTier:
        if confidence >= 0.85:
            return ConfidenceTier.HIGH
        if confidence >= 0.60:
            return ConfidenceTier.MEDIUM
        if confidence >= 0.40:
            return ConfidenceTier.LOW
        return ConfidenceTier.FILTERED
