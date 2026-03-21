"""
Input Validator — Validates code submissions before analysis pipeline starts.
First line of defense: size, syntax, encoding.
"""
from __future__ import annotations

import ast
from dataclasses import dataclass


@dataclass
class ValidationResult:
    valid: bool
    error: str | None = None
    warnings: list[str] = None

    def __post_init__(self):
        if self.warnings is None:
            self.warnings = []

    @classmethod
    def ok(cls, warnings: list[str] | None = None) -> "ValidationResult":
        return cls(valid=True, warnings=warnings or [])

    @classmethod
    def fail(cls, error: str) -> "ValidationResult":
        return cls(valid=False, error=error)


class CodeValidator:
    """
    Validates incoming code submissions.
    Does NOT execute any code — pure analysis only.
    """

    MAX_SIZE_BYTES = 51_200      # 50 KB
    MAX_LINES = 2_000

    def validate(self, code: str, language: str = "python") -> ValidationResult:
        if not code or not code.strip():
            return ValidationResult.fail("Code cannot be empty.")

        # Size check
        if len(code.encode("utf-8")) > self.MAX_SIZE_BYTES:
            return ValidationResult.fail(
                f"Code exceeds maximum size of {self.MAX_SIZE_BYTES // 1024} KB."
            )

        # Line count check
        lines = code.splitlines()
        if len(lines) > self.MAX_LINES:
            return ValidationResult.fail(
                f"Code exceeds maximum of {self.MAX_LINES} lines."
            )

        warnings: list[str] = []

        # Language-specific syntax check
        if language == "python":
            try:
                ast.parse(code)
            except SyntaxError as exc:
                return ValidationResult.fail(
                    f"Syntax error at line {exc.lineno}: {exc.msg}"
                )

        # Warn about patterns (do NOT block — we want to analyze them)
        # Note: we NEVER execute code, so these are informational only
        risky_patterns = ["os.system(", "subprocess.call(", "eval(", "exec("]
        for pattern in risky_patterns:
            if pattern in code:
                warnings.append(
                    f"Potentially dangerous pattern detected: `{pattern}`. "
                    "Code will be analyzed but not executed."
                )

        return ValidationResult.ok(warnings=warnings)


# Singleton
validator = CodeValidator()
