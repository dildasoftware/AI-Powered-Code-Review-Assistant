"""
Socratic Chat API — Multi-turn Socratic dialogue endpoint.
POST /api/v1/socratic/ask

This is what separates us from every competitor:
Instead of saying "Your recursion has no base case",
the AI asks: "What should happen when n equals 0?"
"""
from __future__ import annotations

from fastapi import APIRouter, status
from pydantic import BaseModel, Field

from app.core.circuit_breaker import CircuitOpenError
from app.core.config import settings
from app.domain.entities import ReviewContext, StudentLevel
from app.infrastructure.ai.llm_client import LLMClient
from app.infrastructure.ai.prompt_builder import PromptBuilder

router = APIRouter(prefix="/socratic", tags=["socratic"])

_llm = LLMClient()
_prompt_builder = PromptBuilder()

# ── Deterministic Socratic hints (no API key fallback) ─────────────────
# These are rule-based guiding questions for common Python issues.
# Ordered from conceptual → diagnostic → structural.
_DETERMINISTIC_HINTS: list[list[str]] = [
    # Hint level 0 — conceptual
    [
        "Fonksiyonun en küçük geçerli girdi için ne döndürmesi gerekir?",
        "Sonsuz döngü veya özyineleme durumunda programın nasıl durması gerektiğini düşündün mü?",
        "Bu problemi elle adım adım çözseydin, ne zaman dururdun?",
    ],
    # Hint level 1 — diagnostic
    [
        "Fonksiyonun her çağrıda problemi küçültüyor mu? Nasıl küçülüyor?",
        "Kodunu n=0 veya n=1 için kafanda çalıştırır mısın — ne olur?",
        "Hangi satırda fonksiyonun kendini çağırdığını görüyorsun?",
    ],
    # Hint level 2 — structural
    [
        "Taban durumu (base case) nedir ve kodunda nerede tanımlanmış?",
        "Özyinelemeli fonksiyonun iki parçası olmalı: taban durumu ve özyinelemeli çağrı. Hangisi eksik?",
        "if n == 0 veya if n == 1 gibi bir kontrol eklersen ne değişir?",
    ],
]


class ConversationTurn(BaseModel):
    role: str = Field(..., pattern="^(user|assistant)$")
    content: str = Field(..., max_length=2000)


class SocraticRequest(BaseModel):
    code: str = Field(..., description="The code being discussed")
    assignment_goal: str = Field(default="", max_length=500)
    student_level: StudentLevel = Field(default=StudentLevel.BEGINNER)
    student_question: str = Field(
        ...,
        min_length=3,
        max_length=1000,
        description="What the student is asking about"
    )
    language: str = Field(default="python", description="Programming language of the code")
    conversation_history: list[ConversationTurn] = Field(
        default_factory=list,
        max_length=20,
        description="Previous turns in this session"
    )


class SocraticResponse(BaseModel):
    question: str
    hint_level: int
    ai_available: bool = True


def _get_deterministic_hint(turn_count: int, question_lower: str, code: str, request_lang: str) -> str:
    """
    Rule-based Socratic response when AI is not available.
    Analyzes code structure for common issues to give better fallback hints.
    """
    hint_level = min(2, turn_count // 2)
    code_lower = code.lower()

    # Pattern Detection
    has_recursion = "factorial" in code_lower or "def " in code_lower and code_lower.count("(") > 1 # very simple heuristic
    has_hardcoded_secrets = "password =" in code_lower or "secret =" in code_lower or "api_key" in code_lower
    has_input = "input(" in code_lower
    has_complex_nesting = "for " in code_lower and "if " in code_lower and code_lower.count("    ") > 4

    # 1. Broaden keyword patterns
    recursion_keywords = ["özyineleme", "recursion", "çalışmıyor", "sonsuz", "infinite", "base case", "taban"]
    security_keywords = ["şifre", "password", "güvenlik", "secret", "key"]
    complexity_keywords = ["yavaş", "slow", "complexity", "karmaşıklık", "optimize"]
    conceptual_keywords = {
        "print": {
            "python": "Python'da 'print()', ekrana yazı yazdırmak için kullanılan temel bir fonksiyondur. Değişkenlerin değerini görmek için çok işine yarar.",
            "javascript": "JavaScript'te 'console.log()', ekrana veya konsola çıktı vermek için kullanılır. Hata ayıklarken en büyük yardımcındır."
        },
        "if": {
            "python": "'if' ifadesi, kodunun belli şartlara göre karar vermesini sağlar. Eğer şartın doğruysa, altındaki kod bloğu çalışır.",
            "javascript": "JavaScript'te 'if', mantıksal kararlar almanızı sağlayan kontrol yapısıdır."
        },
        "def": {
            "python": "'def', yeni bir fonksiyon tanımlamanı sağlar. Tekrar eden işleri tek bir isim altında toplamak için mükemmeldir.",
            "javascript": "JavaScript'te fonksiyonlar 'function' anahtar kelimesiyle veya 'const name = () => {}' (arrow function) ile tanımlanır."
        }
    }

    # 2. Check for conceptual questions FIRST
    for key, lang_map in conceptual_keywords.items():
        if key in question_lower:
            ans = lang_map.get(request_lang.lower(), lang_map["python"])
            return f"{ans} Sence bu yapıyı şu anki kodunda daha etkili nasıl kullanabiliriz?"

    # 3. Prioritize based on student question
    if any(kw in question_lower for kw in recursion_keywords):
        hints = _DETERMINISTIC_HINTS[hint_level]
        return hints[turn_count % len(hints)]
    
    if any(kw in question_lower for kw in security_keywords):
        return "Kodunda sabit (hardcoded) değerler var mı? Bu değerlerin dışarıdan okunması mümkün olabilir mi?"

    # 4. If question is generic, guide based on discovered code patterns
    if has_recursion and "if " not in code:
        return "Özyinelemeli bir fonksiyonun durması için (base case) neye ihtiyacı vardır? Kodunda bir kontrol görüyor musun?"
    
    if has_hardcoded_secrets:
        return "Gerçek bir uygulamada şifreleri doğrudan kodun içine yazmak ne gibi riskler doğurur? Bunları güvenli bir şekilde nasıl saklayabiliriz?"

    if has_complex_nesting:
        return "Kodun çok fazla iç içe geçmiş (nested) görünüyor. Bunu daha küçük, okunabilir parçalara bölmek mantıklı olabilir mi?"

    # 5. Final default
    return _DETERMINISTIC_HINTS[hint_level][turn_count % len(_DETERMINISTIC_HINTS[hint_level])]


@router.post(
    "/ask",
    response_model=SocraticResponse,
    status_code=status.HTTP_200_OK,
    summary="Get a Socratic guiding question",
    description=(
        "Instead of giving the answer, the AI asks a guiding question "
        "to help the student discover the solution themselves."
    ),
)
async def ask_socratic(request: SocraticRequest) -> SocraticResponse:
    import uuid

    turn_count = len(request.conversation_history)
    hint_level = min(2, turn_count // 3)
    question_lower = request.student_question.lower()

    # ── AI Socratic mode ───────────────────────────────────────────────
    context = ReviewContext(
        submission_id=uuid.uuid4(),
        code=request.code,
        language=request.language,
        student_level=request.student_level,
        assignment_goal=request.assignment_goal,
    )

    history = [t.model_dump() for t in request.conversation_history]

    try:
        if not _llm or not _prompt_builder:
             return SocraticResponse(
                question=_get_deterministic_hint(turn_count, question_lower, request.code, request.language),
                hint_level=hint_level,
                ai_available=False,
            )

        system, user = _prompt_builder.build_socratic_prompt(
            student_question=request.student_question,
            context=context,
            conversation_history=history,
        )
        response_text = await _llm.complete_text(
            system_prompt=system,
            user_prompt=user,
            prompt_type="socratic",
            submission_id=str(context.submission_id),
        )

        return SocraticResponse(
            question=response_text.strip(),
            hint_level=hint_level,
            ai_available=True,
        )

    except Exception as e:
        import structlog
        log = structlog.get_logger(__name__)
        log.error("socratic_ai_failed_triggering_fallback", error=str(e), exc_info=True)
        # Graceful fallback — never show a 503 error to the student
        return SocraticResponse(
            question=_get_deterministic_hint(turn_count, question_lower, request.code, request.language),
            hint_level=hint_level,
            ai_available=False,
        )

