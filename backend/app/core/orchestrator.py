"""
Review Orchestrator — Coordinates the full analysis pipeline.

Sprint 2 Flow:
    ReviewContext
        → [parallel] AST + Static + Security analyzers  (deterministic)
        → AI Reasoner (intent + review + hallucination validation)
        → merge + deduplicate all findings
        → compute composite quality score (with AI semantic score)
        → PedagogyEngine (adaptive ordering + cognitive load)
        → FeedbackReport
"""
from __future__ import annotations

import asyncio
import time

import structlog

from app.core.pedagogy_engine import PedagogyEngine
from app.core.sandbox import SandboxService
from app.domain.entities import (
    Bug,
    CodeLocation,
    CodeSmell,
    ExecutionResult,
    FeedbackReport,
    FindingSource,
    QualityScore,
    ReviewContext,
)
from app.infrastructure.ai.ai_reasoner import AIReasoner
from app.infrastructure.analyzers.ast_analyzer import ASTAnalyzer, ASTReport
from app.infrastructure.analyzers.js_analyzer_python import JSAnalyzer
from app.infrastructure.analyzers.security_scanner import SecurityReport, SecurityScanner
from app.infrastructure.analyzers.static_analyzer import StaticAnalyzer, StaticReport
from app.interfaces.api.v1.routes.ws import manager as ws_manager

logger = structlog.get_logger(__name__)


class ReviewOrchestrator:
    """
    Full pipeline coordinator.
    Each stage is independently fault-tolerant.
    """

    def __init__(self) -> None:
        self._ast_analyzer = ASTAnalyzer()
        self._static_analyzer = StaticAnalyzer()
        self._security_scanner = SecurityScanner()
        self._js_analyzer = JSAnalyzer()
        self._ai_reasoner = AIReasoner()
        self._pedagogy_engine = PedagogyEngine()
        self._sandbox_service = SandboxService()

    async def run(self, context: ReviewContext) -> FeedbackReport:
        start = time.perf_counter()
        sub_id = str(context.submission_id)
        log = logger.bind(submission_id=sub_id)
        log.info("review_pipeline_started", language=context.language)

        await ws_manager.broadcast_progress(sub_id, "Code Analysis & Execution", 15)

        # ── Step 1: Deterministic analyzers & Execution (parallel) ────
        if context.language == "javascript":
            # JS execution integration can be added here
            execution_task = self._sandbox_service.run_code(context.code, context.language)
            ast_task = self._js_analyzer.analyze(context)
            
            # Since _js_analyzer.analyze returns 3 values as a tuple, we handle it carefully
            results = await asyncio.gather(ast_task, execution_task)
            (ast_report, static_report, security_report), execution_result_raw = results
        else:
            ast_report, static_report, security_report, execution_result_raw = await asyncio.gather(
                self._safe_ast(context),
                self._safe_static(context),
                self._safe_security(context),
                self._sandbox_service.run_code(context.code, context.language)
            )
        
        # Convert raw execution dict to entity
        execution_result = ExecutionResult(
            success=execution_result_raw.get("success", False),
            output=execution_result_raw.get("output", ""),
            error=execution_result_raw.get("error", ""),
            exit_code=execution_result_raw.get("exit_code", 0),
            duration_ms=execution_result_raw.get("duration_ms", 0),
            timed_out=execution_result_raw.get("exit_code") == 124,
            language=context.language
        )

        log.info(
            "deterministic_done",
            ast_smells=len(ast_report.code_smells),
            static_bugs=len(static_report.bugs),
            security_issues=len(security_report.issues),
        )

        await ws_manager.broadcast_progress(sub_id, "AI Reasoning & Verification", 45)

        # ── Step 2: AI Reasoning Layer ───────────────────────────────
        ai_result = await self._ai_reasoner.analyze(
            context, ast_report, static_report, security_report
        )
        # Ensure ai_result is NEVER None
        if not ai_result:
            from app.infrastructure.ai.reasoner import AIResult
            ai_result = AIResult(ai_summary="Sistem geçici olarak meşgul, temel analiz yapıldı.", semantic_score=50, bugs=[], code_smells=[])

        log.info(
            "ai_layer_done",
            ai_available=getattr(ai_result, 'ai_available', False),
            ai_bugs=len(getattr(ai_result, 'bugs', [])),
            ai_smells=len(getattr(ai_result, 'code_smells', [])),
            semantic_score=getattr(ai_result, 'semantic_score', 50),
        )

        await ws_manager.broadcast_progress(sub_id, "Synthesizing Findings", 75)

        # ── Step 3: Synthesize all findings ─────────────────────────
        report = self._synthesize(
            context, ast_report, static_report, security_report, ai_result, execution_result
        )
        report.ai_summary = ai_result.ai_summary or "Analiz tamamlandı."
        report.intent_analysis = getattr(ai_result.intent, 'intent_summary', "Niyet analizi yapılamadı.")
        report.intent_gap = getattr(ai_result.intent, 'conceptual_gap', "")
        report.refactored_code = getattr(ai_result, 'refactored_code', "")


        # ── Step 4: Quality score (with real AI semantic score) ──────
        report.quality_score = self._compute_score(
            ast_report, static_report, security_report,
            ai_semantic=ai_result.semantic_score,
        )

        await ws_manager.broadcast_progress(sub_id, "Pedagogy Engine (Adaptive Feedback)", 90)

        # ── Step 5: Pedagogy Engine (ordering + cognitive load) ──────
        profile = context.student_profile
        report = self._pedagogy_engine.apply(report, profile)
        report.ai_summary = self._pedagogy_engine.generate_adaptive_summary(
            report, ai_result.ai_summary, profile
        )

        elapsed = int((time.perf_counter() - start) * 1000)
        report.analysis_duration_ms = elapsed

        log.info(
            "review_pipeline_complete",
            total_findings=getattr(report, 'total_findings', 0),
            visible=getattr(report, 'visible_findings', 0),
            quality_score=getattr(getattr(report, 'quality_score', None), 'overall', 0),
            duration_ms=elapsed,
        )
        return report

    # ── Safe wrappers ─────────────────────────────────────────────────

    async def _safe_ast(self, ctx: ReviewContext) -> ASTReport:
        try:
            return await self._ast_analyzer.analyze(ctx)
        except Exception as exc:
            logger.warning("ast_failed", error=str(exc))
            return ASTReport.empty()

    async def _safe_static(self, ctx: ReviewContext) -> StaticReport:
        try:
            return await self._static_analyzer.analyze(ctx)
        except Exception as exc:
            logger.warning("static_failed", error=str(exc))
            return StaticReport.empty()

    async def _safe_security(self, ctx: ReviewContext) -> SecurityReport:
        try:
            return await self._security_scanner.analyze(ctx)
        except Exception as exc:
            logger.warning("security_failed", error=str(exc))
            return SecurityReport.empty()

    # ── Merge + Deduplicate ───────────────────────────────────────────

    def _synthesize(self, context, ast, static, security, ai, execution) -> FeedbackReport:
        report = FeedbackReport(
            submission_id=context.submission_id,
            context=context,
            execution_result=execution
        )

        # Deterministic findings
        report.code_smells.extend(ast.code_smells)
        report.bugs.extend(static.bugs)
        report.code_smells.extend(static.code_smells)
        report.security_issues.extend(security.issues)

        # AI findings (already hallucination-validated)
        report.bugs.extend(ai.bugs)
        report.code_smells.extend(ai.code_smells)
        report.suggestions.extend(ai.suggestions)
        report.test_suggestions.extend(ai.test_suggestions)

        # Deduplicate
        report.bugs = self._dedup(report.bugs, lambda b: (b.severity, b.location.line, b.title[:30]))
        report.code_smells = self._dedup(report.code_smells, lambda s: (s.smell_type, s.location.line))

        return report

    def _dedup(self, items, key_fn):
        seen = set()
        result = []
        for item in items:
            k = key_fn(item)
            if k not in seen:
                seen.add(k)
                result.append(item)
        return result

    # ── Quality Scoring ───────────────────────────────────────────────

    def _compute_score(self, ast, static, security, ai_semantic: int = 50) -> QualityScore:
        complexity_score = max(0, 100 - int(ast.cyclomatic_complexity * 8))
        mi = ast.maintainability_index
        maintainability_score = int(mi) if 0 <= mi <= 100 else 50
        security_deductions = sum(
            {"critical": 30, "high": 20, "medium": 10, "low": 5}.get(i.severity.value, 0)
            for i in security.issues
        )
        security_score = max(0, 100 - security_deductions)
        readability_score = int(static.pylint_score * 10)

        weights = {
            "maintainability": 0.25, "complexity": 0.20,
            "security": 0.25, "readability": 0.15, "ai_semantic": 0.15,
        }
        overall = int(
            maintainability_score * weights["maintainability"]
            + complexity_score * weights["complexity"]
            + security_score * weights["security"]
            + readability_score * weights["readability"]
            + ai_semantic * weights["ai_semantic"]
        )
        return QualityScore(
            overall=overall,
            maintainability=maintainability_score,
            complexity=complexity_score,
            security=security_score,
            readability=readability_score,
            ai_semantic=ai_semantic,
        )
