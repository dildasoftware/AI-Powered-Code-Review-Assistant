"""
Response Parser — Validates and converts LLM JSON output into domain entities.

This is where hallucination prevention begins at the schema level:
- Pydantic validates every field type
- Confidence values are clamped to [0, 1]
- Unknown fields are stripped
- Missing required fields fall back to safe defaults
"""
from __future__ import annotations

import uuid
from typing import Any, Literal

import structlog
from pydantic import BaseModel, Field, field_validator, model_validator

from app.domain.entities import (
    Bug,
    CodeLocation,
    CodeSmell,
    ConfidenceTier,
    FindingSource,
    Severity,
    Suggestion,
    TestSuggestion,
)

logger = structlog.get_logger(__name__)


# ── Pydantic models for LLM output validation ────────────────────────────────

class LLMBug(BaseModel):
    title: str = Field(default="Untitled bug", max_length=200)
    description: str = Field(default="", max_length=1000)
    line: int = Field(default=1, ge=1)
    severity: str = Field(default="medium")
    educational_explanation: str = Field(default="", max_length=1000)
    fix_guidance: str = Field(default="", max_length=1000)
    learning_connection: str = Field(default="", max_length=500)
    confidence: float = Field(default=0.7)

    @field_validator("confidence")
    @classmethod
    def clamp_confidence(cls, v: float) -> float:
        return max(0.0, min(1.0, v))

    @field_validator("severity")
    @classmethod
    def validate_severity(cls, v: str) -> str:
        allowed = {"critical", "high", "medium", "low", "info"}
        return v.lower() if v.lower() in allowed else "medium"


class LLMCodeSmell(BaseModel):
    type: str = Field(default="naming_convention")
    title: str = Field(default="Code smell", max_length=200)
    description: str = Field(default="", max_length=1000)
    line: int = Field(default=1, ge=1)
    refactoring_hint: str = Field(default="", max_length=500)
    confidence: float = Field(default=0.7)

    @field_validator("confidence")
    @classmethod
    def clamp_confidence(cls, v: float) -> float:
        return max(0.0, min(1.0, v))

    @field_validator("type")
    @classmethod
    def validate_type(cls, v: str) -> str:
        allowed = {
            "long_method", "god_class", "duplicate_code", "naming_convention",
            "high_complexity", "dead_code", "magic_number", "deep_nesting",
            "long_parameter_list"
        }
        return v if v in allowed else "naming_convention"


class LLMSuggestion(BaseModel):
    category: str = Field(default="best_practice")
    title: str = Field(default="Suggestion", max_length=200)
    description: str = Field(default="", max_length=1000)
    example: str = Field(default="", max_length=500)
    confidence: float = Field(default=0.7)

    @field_validator("confidence")
    @classmethod
    def clamp_confidence(cls, v: float) -> float:
        return max(0.0, min(1.0, v))


class LLMTestSuggestion(BaseModel):
    test_name: str = Field(default="test_function", max_length=100)
    description: str = Field(default="", max_length=500)
    edge_case: bool = Field(default=False)


class LLMReviewResponse(BaseModel):
    bugs: list[LLMBug] = Field(default_factory=list)
    code_smells: list[LLMCodeSmell] = Field(default_factory=list)
    suggestions: list[LLMSuggestion] = Field(default_factory=list)
    test_suggestions: list[LLMTestSuggestion] = Field(default_factory=list)
    semantic_score: int = Field(default=50, ge=0, le=100)
    ai_summary: str = Field(default="", max_length=1000)
    refactored_code: str = Field(default="")

    @model_validator(mode="before")
    @classmethod
    def cap_lists(cls, data: dict) -> dict:
        """Prevent LLM from returning 50 findings — cap each list."""
        if isinstance(data, dict):
            for key in ("bugs", "code_smells", "suggestions", "test_suggestions"):
                val = data.get(key)
                if isinstance(val, list):
                    data[key] = val[:10]  # Max 10 per category
        return data


def _get_confidence_tier(confidence: float) -> ConfidenceTier:
    if confidence >= 0.85:
        return ConfidenceTier.HIGH
    if confidence >= 0.60:
        return ConfidenceTier.MEDIUM
    if confidence >= 0.40:
        return ConfidenceTier.LOW
    return ConfidenceTier.FILTERED


# ── Main Parser ───────────────────────────────────────────────────────────────

class ResponseParser:
    """
    Converts raw LLM dict into validated domain entities.
    Invalid/missing fields get safe defaults — never raises.
    """

    def parse_review(self, raw: dict[str, Any]) -> LLMReviewResponse:
        """Parse main review response. Returns safe defaults on any error."""
        try:
            return LLMReviewResponse.model_validate(raw)
        except Exception as exc:
            logger.warning("llm_response_parse_failed", error=str(exc), raw_keys=list(raw.keys()))
            return LLMReviewResponse()  # All-default safe response

    def to_bugs(self, parsed: LLMReviewResponse) -> list[Bug]:
        bugs = []
        for item in parsed.bugs:
            confidence_tier = _get_confidence_tier(item.confidence)
            if confidence_tier == ConfidenceTier.FILTERED:
                logger.debug("llm_bug_filtered", title=item.title, confidence=item.confidence)
                continue
            bugs.append(
                Bug(
                    severity=Severity(item.severity),
                    location=CodeLocation(line=item.line),
                    title=item.title,
                    description=item.description,
                    educational_explanation=item.educational_explanation,
                    fix_guidance=item.fix_guidance,
                    learning_connection=item.learning_connection,
                    source=FindingSource.AI,
                    confidence=item.confidence,
                    confidence_tier=confidence_tier,
                    evidence=["ai_detected"],
                )
            )
        return bugs

    def to_code_smells(self, parsed: LLMReviewResponse) -> list[CodeSmell]:
        smells = []
        for item in parsed.code_smells:
            confidence_tier = _get_confidence_tier(item.confidence)
            if confidence_tier == ConfidenceTier.FILTERED:
                continue
            smells.append(
                CodeSmell(
                    smell_type=item.type,
                    location=CodeLocation(line=item.line),
                    title=item.title,
                    description=item.description,
                    refactoring_hint=item.refactoring_hint,
                    source=FindingSource.AI,
                    confidence=item.confidence,
                    confidence_tier=confidence_tier,
                )
            )
        return smells

    def to_suggestions(self, parsed: LLMReviewResponse) -> list[Suggestion]:
        return [
            Suggestion(
                category=item.category,
                title=item.title,
                description=item.description,
                example=item.example,
                source=FindingSource.AI,
                confidence=item.confidence,
                confidence_tier=_get_confidence_tier(item.confidence),
            )
            for item in parsed.suggestions
            if _get_confidence_tier(item.confidence) != ConfidenceTier.FILTERED
        ]

    def to_test_suggestions(self, parsed: LLMReviewResponse) -> list[TestSuggestion]:
        return [
            TestSuggestion(
                test_name=item.test_name,
                description=item.description,
                edge_case=item.edge_case,
            )
            for item in parsed.test_suggestions
        ]
