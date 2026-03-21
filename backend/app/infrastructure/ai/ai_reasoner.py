"""
AI Reasoner — Orchestrates the full AI layer for a single submission.

This wraps: LLM Client + Prompt Builder + Response Parser + Hallucination Controller
It is the single interface the Orchestrator calls for AI analysis.

Returns AILayerResult — a clean summary of what AI found (post-validation).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import structlog

from app.core.circuit_breaker import CircuitOpenError
from app.core.hallucination_controller import HallucinationController
from app.domain.entities import (
    Bug,
    CodeSmell,
    ReviewContext,
    Suggestion,
    TestSuggestion,
)
from app.infrastructure.ai.llm_client import LLMClient
from app.infrastructure.ai.prompt_builder import PromptBuilder
from app.infrastructure.ai.response_parser import ResponseParser
from app.infrastructure.analyzers.ast_analyzer import ASTReport
from app.infrastructure.analyzers.security_scanner import SecurityReport
from app.infrastructure.analyzers.static_analyzer import StaticReport

logger = structlog.get_logger(__name__)


@dataclass
class IntentAnalysis:
    detected_approach: str = ""
    conceptual_gap: str | None = None
    implementation_gap: str | None = None
    most_important_concept: str = ""
    intent_summary: str = ""


@dataclass
class AILayerResult:
    bugs: list[Bug] = field(default_factory=list)
    code_smells: list[CodeSmell] = field(default_factory=list)
    suggestions: list[Suggestion] = field(default_factory=list)
    test_suggestions: list[TestSuggestion] = field(default_factory=list)
    semantic_score: int = 50
    ai_summary: str = ""
    refactored_code: str = ""
    intent: IntentAnalysis = field(default_factory=IntentAnalysis)
    ai_available: bool = True

    @classmethod
    def unavailable(cls) -> "AILayerResult":
        """Returned when circuit is OPEN or AI call fails."""
        return cls(
            ai_available=False,
            ai_summary=(
                "Yapay zeka analizi şu anda kullanılamıyor. "
                "Aşağıda kurallara dayalı (sözdizimi ve güvenlik) analiz sonuçları gösterilmektedir."
            ),
        )


class AIReasoner:
    """
    Coordinates the AI analysis pipeline:
    1. Intent Analysis (what was the student trying to do?)
    2. Main Review (with static context injected)
    3. Hallucination validation
    """

    def __init__(self) -> None:
        self._llm = LLMClient()
        self._prompt_builder = PromptBuilder()
        self._parser = ResponseParser()
        self._hallucination_controller = HallucinationController()

    async def analyze(
        self,
        context: ReviewContext,
        ast_report: ASTReport,
        static_report: StaticReport,
        security_report: SecurityReport,
    ) -> AILayerResult:
        """
        Full AI analysis. Returns AILayerResult.unavailable() gracefully
        if the circuit is open or any unrecoverable error occurs.
        """
        from app.core.config import settings

        # ── No API key & No Local AI configured → skip AI, use deterministic only ──
        if not settings.openai_api_key and not settings.ollama_base_url:
            logger.info(
                "ai_skipped_no_api_key",
                message="No AI credentials/urls set — running deterministic analysis only.",
            )
            return AILayerResult(
                ai_available=False,
                ai_summary=(
                    "🔧 Deterministik Analiz Modu: AST + pylint/flake8 + bandit "
                    "ile kod incelendi. AI modu için OpenAI veya Ollama yapılandırması gerekli."
                ),
                semantic_score=50,
            )

        try:
            return await self._run(context, ast_report, static_report, security_report)
        except CircuitOpenError as exc:
            logger.warning("ai_circuit_open", reason=str(exc))
            return AILayerResult.unavailable()
        except Exception as exc:
            logger.error("ai_layer_failed", error=str(exc))
            return AILayerResult.unavailable()


    async def _run(
        self,
        context: ReviewContext,
        ast_report: ASTReport,
        static_report: StaticReport,
        security_report: SecurityReport,
    ) -> AILayerResult:
        submission_id = str(context.submission_id)

        # ── Phase 1: Intent Analysis ─────────────────────────────────
        intent = IntentAnalysis()
        if context.assignment_goal:
            try:
                system, user = self._prompt_builder.build_intent_prompt(context)
                raw_intent = await self._llm.complete(
                    system_prompt=system,
                    user_prompt=user,
                    prompt_type="intent",
                    submission_id=submission_id,
                )
                intent = IntentAnalysis(
                    detected_approach=raw_intent.get("detected_approach", ""),
                    conceptual_gap=raw_intent.get("conceptual_gap"),
                    implementation_gap=raw_intent.get("implementation_gap"),
                    most_important_concept=raw_intent.get("most_important_concept", ""),
                    intent_summary=raw_intent.get("intent_summary", ""),
                )
                logger.info(
                    "intent_analysis_complete",
                    detected=intent.detected_approach[:60] if intent.detected_approach else "",
                )
            except CircuitOpenError:
                raise
            except Exception as exc:
                logger.warning("intent_analysis_failed", error=str(exc))
                # Non-fatal — continue with main review

        # ── Phase 2: Main Review ─────────────────────────────────────
        system, user = self._prompt_builder.build_review_prompt(
            context, ast_report, static_report, security_report
        )
        raw_review = await self._llm.complete(
            system_prompt=system,
            user_prompt=user,
            prompt_type="review",
            submission_id=submission_id,
        )

        parsed = self._parser.parse_review(raw_review)

        # ── Phase 3: Hallucination Validation ────────────────────────
        raw_bugs = self._parser.to_bugs(parsed)
        raw_smells = self._parser.to_code_smells(parsed)

        validated_bugs = self._hallucination_controller.validate_bugs(
            raw_bugs, static_report, ast_report
        )
        validated_smells = self._hallucination_controller.validate_smells(
            raw_smells, static_report, ast_report
        )

        logger.info(
            "ai_reasoning_complete",
            raw_bugs=len(raw_bugs),
            validated_bugs=len(validated_bugs),
            raw_smells=len(raw_smells),
            validated_smells=len(validated_smells),
            semantic_score=parsed.semantic_score,
        )

        return AILayerResult(
            bugs=validated_bugs,
            code_smells=validated_smells,
            suggestions=self._parser.to_suggestions(parsed),
            test_suggestions=self._parser.to_test_suggestions(parsed),
            semantic_score=parsed.semantic_score,
            ai_summary=getattr(parsed, 'ai_summary', ""),
            refactored_code=getattr(parsed, 'refactored_code', ""),
            intent=intent,
            ai_available=True,
        )
