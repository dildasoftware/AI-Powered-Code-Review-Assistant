"""
Prompt Builder — Constructs versioned, structured prompts for each LLM call type.

Senior principle: LLM gets structured JSON context (from AST + static), NOT raw code alone.
This reduces tokens, improves accuracy, and minimizes hallucination.

Prompt types:
  - review   : Full code analysis with deterministic context injected
  - intent   : Phase 1 — what was the student trying to do?
  - socratic : Guiding question based on student's question + submission context
  - validate : Second-opinion pass for low-confidence AI findings
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.infrastructure.analyzers.ast_analyzer import ASTReport
    from app.infrastructure.analyzers.security_scanner import SecurityReport
    from app.infrastructure.analyzers.static_analyzer import StaticReport

from app.domain.entities import ReviewContext, StudentLevel
from app.infrastructure.ai.llm_client import get_prompt


# ── JSON Schema sent to LLM for main review ──────────────────────────────────
_REVIEW_OUTPUT_SCHEMA = {
    "bugs": [
        {
            "title": "string — kısa başlık",
            "description": "string — hatanın ne olduğu",
            "line": "integer",
            "severity": "critical|high|medium|low",
            "educational_explanation": "string — bu durumun NEDEN önemli olduğu (eğitici)",
            "fix_guidance": "string — NASIL düzeltileceği (öğrenci seviyesine uygun)",
            "learning_connection": "string — ilgili programlama kavramı ile bağdaştırma",
            "confidence": "float 0.0-1.0 — ne kadar eminsiniz?",
        }
    ],
    "code_smells": [
        {
            "type": "long_method|god_class|duplicate_code|naming_convention|high_complexity|dead_code|magic_number|deep_nesting",
            "title": "string",
            "description": "string",
            "line": "integer",
            "refactoring_hint": "string — yeniden düzenleme (refactoring) ipucu",
            "confidence": "float 0.0-1.0",
        }
    ],
    "suggestions": [
        {
            "category": "performance|readability|best_practice|test_coverage",
            "title": "string",
            "description": "string",
            "example": "string — öneriyi gösteren kısa kod örneği",
            "confidence": "float 0.0-1.0",
        }
    ],
    "test_suggestions": [
        {
            "test_name": "string",
            "description": "string — bu testin neyi doğrulaması gerektiği",
            "edge_case": "boolean",
        }
    ],
    "semantic_score": "integer 0-100 — genel semantik kalite değerlendirmen",
    "ai_summary": "string — öğrenci için 2-3 cümlelik eğitici özet (TÜRKÇE)",
    "refactored_code": "string — kodun tüm hataları düzeltilmiş, en iyi hali",
}

# ── JSON Schema for intent analysis ──────────────────────────────────────────
_INTENT_OUTPUT_SCHEMA = {
    "detected_approach": "string — öğrencinin uygulamaya çalıştığı algoritma/yöntem",
    "conceptual_gap": "string | null — niyet ile ödev hedefi arasındaki kavramsal fark",
    "implementation_gap": "string | null — hedef anlaşıldı ancak uygulama hatalı",
    "most_important_concept": "string — ele alınması gereken en önemli tek kavram",
    "intent_summary": "string — 1-2 cümlelik sade dilli özet (ZORUNLU TÜRKÇE)",
}


@dataclass
class PromptBuilder:
    """Builds structured LLM prompts. Each method returns (system, user) tuple."""

    # ── Main Review Prompt ────────────────────────────────────────────────────

    def build_review_prompt(
        self,
        context: ReviewContext,
        ast_report: "ASTReport",
        static_report: "StaticReport",
        security_report: "SecurityReport",
    ) -> tuple[str, str]:
        system = get_prompt("system_review")
        if not system:
            system = self._fallback_system_review()

        # Build rich user prompt with ALL context (not just raw code)
        user = f"""# KOD GÖZDEN GEÇİRME TALEBİ
 
## Öğrenci Bağlamı
- **Seviye**: {str(context.student_level)}
- **Ödev Hedefi**: {context.assignment_goal or "Genel Python kod iyileştirmesi"}
- **Ödev Kısıtları**: {", ".join(context.assignment_constraints) or "Belirtilmedi"}
- **Deneme Sayısı**: {context.attempt_number}
 
## Önceden Hesaplanmış Statik Analiz Sonuçları
Bunlar DETERMINISTIK gerçeklerdir. Analiziniz bunlarla tutarlı OLMALIDIR.
 
### AST Metrikleri
```json
{json.dumps(ast_report.to_llm_context(), indent=2)}
```
 
### Statik Analiz (pylint + flake8)
```json
{json.dumps(static_report.to_llm_context(), indent=2)}
```
 
### Güvenlik Taraması (bandit)
```json
{json.dumps(security_report.to_llm_context(), indent=2)}
```
 
## Kaynak Kod
```python
{context.code}
```
 
## Göreviniz
1. Statik analizi ve kendi semantik anlayışınızı birleştirerek kodu analiz edin.
2. Her bulgu için ne kadar emin olduğunuza bağlı olarak güven (confidence) değerini ayarlayın.
3. Eğer statik analiz bir sorun bulduysa, bunu onayla veya detaylandır — ancak ASLA GÖRMEZDEN GELME.
4. Çapraz referans: Eğer statik analizde olmayan bir sorun raporlarsan, güven değerini düşür.
5. Her küçük sorunu listelemek yerine eğitici değere öncelik ver.
6. 1-3 adet anlamlı test önerisi oluştur.
7. TÜM açıklamalar ve özetler TÜRKÇE olmalıdır.
8. `refactored_code` alanında, öğrencinin kodunu tüm bulguları giderecek şekilde profesyonelce yeniden düzenleyin.
 
## Çıktı Formatı (KESİNLİKLE TÜRKÇE VE JSON, markdown içermez):
```json
{json.dumps(_REVIEW_OUTPUT_SCHEMA, indent=2)}
```
"""
        user = "LÜTFEN TÜM CEVAPLARI TÜRKÇE OLARAK VER.\n\n" + user
        return system, user

    # ── Intent Analysis Prompt ────────────────────────────────────────────────

    def build_intent_prompt(self, context: ReviewContext) -> tuple[str, str]:
        system = (
            "Programlama ödevlerinde öğrenci niyetini anlama konusunda uzmansın. "
            "Görevin, öğrencinin YAPMAYA ÇALIŞTIĞI ŞEY ile gerçekte yaptığı arasındaki farkı belirlemektir. "
            "Net ve kısa ol. Çıktı geçerli bir JSON olmalıdır. TÜM METİNLER TÜRKÇE OLMALIDIR."
        )
        user = f"""## Ödev Hedefi
{context.assignment_goal or "Kod kalitesini geliştir"}
 
## Öğrencinin Kodu (Deneme #{context.attempt_number})
```python
{context.code}
```
 
Öğrencinin neyi amaçladığını ve neyi uyguladığını analiz et.
Çıktı formatı (ZORUNLU TÜRKÇE):
```json
{json.dumps(_INTENT_OUTPUT_SCHEMA, indent=2)}
```
"""
        user = "LÜTFEN TÜM ANALİZLERİ TÜRKÇE OLARAK YAP.\n\n" + user
        return system, user

    # ── Socratic Dialogue Prompt ──────────────────────────────────────────────

    def build_socratic_prompt(
        self,
        student_question: str,
        context: ReviewContext,
        conversation_history: list[dict],
    ) -> tuple[str, str]:
        system = get_prompt("system_socratic")
        if not system:
            system = self._fallback_system_socratic()

        # Build conversation history as readable text
        history_text = ""
        for turn in conversation_history[-6:]:  # Last 3 exchanges only (token efficiency)
            role = "Student" if turn["role"] == "user" else "Tutor"
            history_text += f"\n{role}: {turn['content']}"

        user = f"""## Context
- Assignment: {context.assignment_goal or "Python code improvement"}
- Student Level: {str(context.student_level)}

## Submitted Code ({context.language})
```python
{context.code[:1000]}{"..." if len(context.code) > 1000 else ""}
```

## Conversation So Far
{history_text or "(No previous exchanges)"}

## Student's Latest Question
{student_question}

Ask exactly ONE Socratic guiding question at the very end of your response. 
Crucially: Before asking the question, you MUST provide a friendly, encouraging, and detailed explanation of the concept being asked. Use emojis and a warm tone as instructed in your system prompt. Do not give the answer or the code fix.
"""
        return system, user

    # ── Low-Confidence Validation Prompt ─────────────────────────────────────

    def build_validation_prompt(
        self, finding_title: str, finding_description: str, code: str
    ) -> tuple[str, str]:
        system = (
            "You are a rigorous code reviewer performing a second-opinion check. "
            "Be highly skeptical. Only confirm if you are very sure. "
            "Output must be valid JSON."
        )
        user = f"""A previous analysis reported this finding:
- Title: {finding_title}
- Description: {finding_description}

However, this was NOT confirmed by static analysis tools.

Code:
```python
{code[:2000]}
```

Re-evaluate with HIGH skepticism. Is this finding valid?

Output JSON:
{{"confirmed": true|false, "confidence": 0.0-1.0, "reasoning": "brief explanation"}}
"""
        return system, user

    # ── Fallback prompts (if files not found) ────────────────────────────────

    def _fallback_system_review(self) -> str:
        return (
            "You are a senior software architect and educator reviewing student code. "
            "Be precise, educational, and never hallucinate. Output valid JSON only."
        )

    def _fallback_system_socratic(self) -> str:
        return (
            "You are a Socratic programming tutor. "
            "Ask guiding questions only. Never give direct solutions."
        )
