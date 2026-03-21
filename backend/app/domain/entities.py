"""
Domain Entities — Core business objects.
No external dependencies allowed in this layer.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Literal


# ──────────────────────────────────────────────
# Value Objects
# ──────────────────────────────────────────────

class Severity(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class StudentLevel(str, Enum):
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"


class FindingSource(str, Enum):
    AST = "ast"
    STATIC = "static"
    SECURITY = "security"
    AI = "ai"
    COMBINED = "combined"  # Static + AI corroborated


class ConfidenceTier(str, Enum):
    HIGH = "high"        # >= 0.85 — show prominently
    MEDIUM = "medium"    # 0.60–0.84 — show with warning
    LOW = "low"          # 0.40–0.59 — show as "uncertain"
    FILTERED = "filtered"  # < 0.40 — do not show user


@dataclass(frozen=True)
class CodeLocation:
    line: int
    column: int | None = None
    end_line: int | None = None

    def __str__(self) -> str:
        if self.end_line and self.end_line != self.line:
            return f"Line {self.line}–{self.end_line}"
        return f"Line {self.line}"


# ──────────────────────────────────────────────
# Core Finding Entities
# ──────────────────────────────────────────────

@dataclass
class Bug:
    id: uuid.UUID = field(default_factory=uuid.uuid4)
    severity: Severity = Severity.MEDIUM
    location: CodeLocation = field(default_factory=lambda: CodeLocation(line=1))
    title: str = ""
    description: str = ""                   # What is wrong
    educational_explanation: str = ""       # Why it matters (Bloom L2)
    fix_guidance: str = ""                  # How to fix (level-adjusted)
    learning_connection: str = ""           # Deeper concept link (Bloom L4)
    source: FindingSource = FindingSource.STATIC
    confidence: float = 1.0                 # 0.0–1.0
    confidence_tier: ConfidenceTier = ConfidenceTier.HIGH
    evidence: list[str] = field(default_factory=list)  # What confirms this


@dataclass
class CodeSmell:
    id: uuid.UUID = field(default_factory=uuid.uuid4)
    smell_type: Literal[
        "long_method", "god_class", "duplicate_code",
        "naming_convention", "high_complexity", "dead_code",
        "magic_number", "deep_nesting", "long_parameter_list"
    ] = "naming_convention"
    location: CodeLocation = field(default_factory=lambda: CodeLocation(line=1))
    title: str = ""
    description: str = ""
    refactoring_hint: str = ""
    source: FindingSource = FindingSource.AST
    confidence: float = 1.0
    confidence_tier: ConfidenceTier = ConfidenceTier.HIGH
    evidence: list[str] = field(default_factory=list)


@dataclass
class SecurityIssue:
    id: uuid.UUID = field(default_factory=uuid.uuid4)
    severity: Severity = Severity.HIGH
    cwe_id: str | None = None               # e.g. "CWE-89" for SQL injection
    location: CodeLocation = field(default_factory=lambda: CodeLocation(line=1))
    title: str = ""
    description: str = ""
    vulnerability_simulation: str = ""     # "If exploited, attacker could..."
    remediation: str = ""
    source: FindingSource = FindingSource.SECURITY
    confidence: float = 1.0
    confidence_tier: ConfidenceTier = ConfidenceTier.HIGH
    evidence: list[str] = field(default_factory=list)


@dataclass
class Suggestion:
    id: uuid.UUID = field(default_factory=uuid.uuid4)
    category: Literal["performance", "readability", "best_practice", "test_coverage"] = "best_practice"
    location: CodeLocation | None = None
    title: str = ""
    description: str = ""
    example: str = ""                       # Code example
    source: FindingSource = FindingSource.AI
    confidence: float = 0.8
    confidence_tier: ConfidenceTier = ConfidenceTier.MEDIUM


@dataclass
class TestSuggestion:
    """Suggested unit test for the submitted code."""
    id: uuid.UUID = field(default_factory=uuid.uuid4)
    test_name: str = ""
    description: str = ""
    test_code_hint: str = ""               # Not full test — hint to encourage writing it
    edge_case: bool = False


# ──────────────────────────────────────────────
# Quality Score
# ──────────────────────────────────────────────

@dataclass
class QualityScore:
    overall: int = 0                       # 0–100 composite
    maintainability: int = 0               # Maintainability Index
    complexity: int = 0                    # Cyclomatic complexity derived
    security: int = 0                      # Security cleanliness
    readability: int = 0                   # Naming + structure
    ai_semantic: int = 0                   # LLM semantic evaluation

    def grade(self) -> str:
        if self.overall >= 90: return "A"
        if self.overall >= 80: return "B"
        if self.overall >= 70: return "C"
        if self.overall >= 60: return "D"
        return "F"


@dataclass
class ExecutionResult:
    """Captured output of code execution in a sandbox."""
    success: bool = False
    output: str = ""                       # stdout
    error: str = ""                        # stderr / exception
    exit_code: int = 0
    duration_ms: int = 0
    timed_out: bool = False
    language: str = "python"



# ──────────────────────────────────────────────
# Context & Profile
# ──────────────────────────────────────────────

@dataclass
class StudentProfile:
    student_id: uuid.UUID = field(default_factory=uuid.uuid4)
    level: StudentLevel = StudentLevel.BEGINNER
    # Recurring error frequency map: {"missing_base_case": 5}
    error_frequencies: dict[str, int] = field(default_factory=dict)
    # Score history: [(timestamp_iso, score)]
    score_history: list[tuple[str, int]] = field(default_factory=list)
    strengths: list[str] = field(default_factory=list)
    # Max issues to show (cognitive load governor)
    max_visible_issues: int = 3


@dataclass
class ReviewContext:
    """
    Passed to every layer of the pipeline.
    Carries ALL contextual info so each analyzer can be fully informed.
    """
    submission_id: uuid.UUID = field(default_factory=uuid.uuid4)
    code: str = ""
    language: str = "python"
    student_level: StudentLevel = StudentLevel.BEGINNER
    assignment_goal: str = ""
    assignment_constraints: list[str] = field(default_factory=list)
    student_profile: StudentProfile | None = None
    attempt_number: int = 1
    created_at: datetime = field(default_factory=datetime.utcnow)


# ──────────────────────────────────────────────
# Final Report Aggregate
# ──────────────────────────────────────────────

@dataclass
class FeedbackReport:
    id: uuid.UUID = field(default_factory=uuid.uuid4)
    submission_id: uuid.UUID = field(default_factory=uuid.uuid4)
    context: ReviewContext | None = None
    bugs: list[Bug] = field(default_factory=list)
    code_smells: list[CodeSmell] = field(default_factory=list)
    security_issues: list[SecurityIssue] = field(default_factory=list)
    suggestions: list[Suggestion] = field(default_factory=list)
    test_suggestions: list[TestSuggestion] = field(default_factory=list)
    quality_score: QualityScore = field(default_factory=QualityScore)
    intent_analysis: str = ""              # What the student was trying to do
    intent_gap: str = ""                   # Gap between intent and goal
    ai_summary: str = ""                   # Human-readable overall summary
    refactored_code: str = ""              # AI-suggested "ideal" version of the code
    # Pagination for cognitive load governor
    visible_findings: int = 3
    total_findings: int = 0
    created_at: datetime = field(default_factory=datetime.utcnow)
    analysis_duration_ms: int = 0
    execution_result: ExecutionResult | None = None

    def all_findings(self) -> list[Bug | CodeSmell | SecurityIssue | Suggestion]:
        return [*self.bugs, *self.code_smells, *self.security_issues, *self.suggestions]
