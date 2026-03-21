"""
Static Analyzer — Runs pylint + flake8 and parses their output.
All results are converted to domain entities.
Never raises — returns StaticReport.empty() on failure.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from app.domain.entities import (
    Bug,
    CodeLocation,
    CodeSmell,
    FindingSource,
    ReviewContext,
    Severity,
)


@dataclass
class StaticReport:
    bugs: list[Bug] = field(default_factory=list)
    code_smells: list[CodeSmell] = field(default_factory=list)
    pylint_score: float = 10.0  # pylint scores 0–10
    raw_pylint: list[dict] = field(default_factory=list)
    raw_flake8: list[dict] = field(default_factory=list)
    error: str | None = None

    @classmethod
    def empty(cls) -> "StaticReport":
        return cls(error="Static analysis skipped or failed")

    def has_issue_at_line(self, line: int) -> bool:
        """Used by LLM hallucination controller to cross-check."""
        all_lines = (
            [b.location.line for b in self.bugs]
            + [s.location.line for s in self.code_smells]
        )
        return line in all_lines

    def to_llm_context(self) -> dict:
        return {
            "pylint_score": self.pylint_score,
            "bug_count": len(self.bugs),
            "smell_count": len(self.code_smells),
            "bugs": [
                {
                    "line": b.location.line,
                    "title": b.title,
                    "severity": b.severity.value,
                }
                for b in self.bugs
            ],
            "code_smells": [
                {
                    "line": s.location.line,
                    "title": s.title,
                    "type": s.smell_type,
                }
                for s in self.code_smells
            ],
        }


# ── Pylint message categories → our domain ──────────────────────────────────

_PYLINT_SEVERITY_MAP: dict[str, Severity] = {
    "E": Severity.HIGH,    # Error
    "F": Severity.CRITICAL,  # Fatal
    "W": Severity.MEDIUM,  # Warning
    "C": Severity.LOW,     # Convention
    "R": Severity.LOW,     # Refactor
    "I": Severity.INFO,    # Info
}

_SMELL_MESSAGE_IDS = {
    "C0301",  # line-too-long
    "C0302",  # too-many-lines
    "W0611",  # unused-import
    "R0201",  # no-self-use
    "R0902",  # too-many-instance-attributes
    "R0903",  # too-few-public-methods
    "R0912",  # too-many-branches
    "R0914",  # too-many-locals
    "R0915",  # too-many-statements
    "C0116",  # missing-function-docstring
    "C0115",  # missing-class-docstring
    "C0114",  # missing-module-docstring
    "W0107",  # unnecessary-pass
    "R0801",  # duplicate-code
}


class StaticAnalyzer:
    """Runs pylint and flake8, parses output, returns StaticReport."""

    async def analyze(self, context: ReviewContext) -> StaticReport:
        try:
            return await self._run(context.code)
        except Exception as exc:
            return StaticReport(error=f"Static analysis failed: {exc}")

    async def _run(self, code: str) -> StaticReport:
        report = StaticReport()

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".py", delete=False, encoding="utf-8"
        ) as f:
            f.write(code)
            temp_path = f.name

        try:
            pylint_results = self._run_pylint(temp_path)
            flake8_results = self._run_flake8(temp_path)
        finally:
            Path(temp_path).unlink(missing_ok=True)

        report.raw_pylint = pylint_results
        report.raw_flake8 = flake8_results

        # Parse pylint score
        for item in pylint_results:
            if item.get("type") == "score":
                try:
                    report.pylint_score = float(item.get("score", 10.0))
                except (TypeError, ValueError):
                    pass

        # Parse pylint messages
        for item in pylint_results:
            if item.get("type") != "message":
                continue
            msg_id: str = item.get("message-id", "")
            category: str = item.get("type", "W")
            line: int = item.get("line", 1)
            message: str = item.get("message", "")
            symbol: str = item.get("symbol", "")
            severity = _PYLINT_SEVERITY_MAP.get(category[0].upper() if category else "W", Severity.MEDIUM)

            if msg_id in _SMELL_MESSAGE_IDS:
                report.code_smells.append(
                    CodeSmell(
                        smell_type="naming_convention" if category == "C" else "naming_convention",
                        location=CodeLocation(line=line),
                        title=symbol.replace("-", " ").title(),
                        description=message,
                        refactoring_hint=f"Fix pylint rule: {symbol}",
                        source=FindingSource.STATIC,
                        confidence=0.95,
                    )
                )
            elif category[0].upper() in ("E", "F"):
                report.bugs.append(
                    Bug(
                        severity=severity,
                        location=CodeLocation(line=line),
                        title=symbol.replace("-", " ").title() if symbol else message[:60],
                        description=message,
                        educational_explanation=f"pylint rule `{symbol}` ({msg_id}) flagged this.",
                        fix_guidance="Review the error at the indicated line.",
                        source=FindingSource.STATIC,
                        confidence=0.95,
                    )
                )

        # Parse flake8 messages (format: "path:line:col: CODE message")
        for item in flake8_results:
            line = item.get("line", 1)
            code = item.get("code", "")
            message = item.get("text", "")
            # E/W errors are bugs/smells
            if code.startswith("E"):
                report.bugs.append(
                    Bug(
                        severity=Severity.MEDIUM,
                        location=CodeLocation(line=line),
                        title=f"flake8 {code}",
                        description=message,
                        fix_guidance="Fix the style/syntax issue indicated.",
                        source=FindingSource.STATIC,
                        confidence=0.9,
                    )
                )
            elif code.startswith(("W", "C", "F")):
                report.code_smells.append(
                    CodeSmell(
                        smell_type="naming_convention",
                        location=CodeLocation(line=line),
                        title=f"flake8 {code}",
                        description=message,
                        source=FindingSource.STATIC,
                        confidence=0.85,
                    )
                )

        return report

    def _run_pylint(self, path: str) -> list[dict]:
        """Run pylint with JSON reporter."""
        try:
            result = subprocess.run(
                [
                    sys.executable, "-m", "pylint",
                    "--output-format=json",
                    "--score=yes",
                    "--disable=all",
                    "--enable=E,F,W,C,R",
                    path,
                ],
                capture_output=True,
                text=True,
                timeout=30,
            )
            # pylint exits non-zero for any issues — that's expected
            raw_output = result.stdout.strip()
            if not raw_output:
                return []
            data = json.loads(raw_output)
            # Wrap in our format
            messages = [
                {
                    "type": "message",
                    "message-id": m.get("message-id", ""),
                    "type": m.get("type", "W"),
                    "line": m.get("line", 1),
                    "message": m.get("message", ""),
                    "symbol": m.get("symbol", ""),
                }
                for m in data
                if isinstance(m, dict)
            ]
            # Extract score from stderr
            score_line = next(
                (l for l in result.stderr.splitlines() if "Your code has been rated" in l),
                None,
            )
            if score_line:
                # "Your code has been rated at 7.50/10"
                try:
                    score_str = score_line.split("at ")[1].split("/")[0]
                    messages.append({"type": "score", "score": float(score_str)})
                except (IndexError, ValueError):
                    pass
            return messages
        except (subprocess.TimeoutExpired, json.JSONDecodeError, Exception):
            return []

    def _run_flake8(self, path: str) -> list[dict]:
        """Run flake8 with parseable output."""
        try:
            result = subprocess.run(
                [
                    sys.executable, "-m", "flake8",
                    "--format=%(path)s:%(row)d:%(col)d:%(code)s:%(text)s",
                    "--max-line-length=100",
                    path,
                ],
                capture_output=True,
                text=True,
                timeout=30,
            )
            findings = []
            for line in result.stdout.splitlines():
                parts = line.split(":", 4)
                if len(parts) >= 5:
                    try:
                        findings.append({
                            "line": int(parts[1]),
                            "col": int(parts[2]),
                            "code": parts[3].strip(),
                            "text": parts[4].strip(),
                        })
                    except ValueError:
                        continue
            return findings
        except (subprocess.TimeoutExpired, Exception):
            return []
