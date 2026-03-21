"""
Security Scanner — Runs Bandit + custom pattern detection.
Includes Vulnerability Simulation: not just "there's a risk" but "here's what an attacker could do."
Never raises — returns SecurityReport.empty() on failure.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from app.domain.entities import (
    CodeLocation,
    FindingSource,
    ReviewContext,
    SecurityIssue,
    Severity,
)


@dataclass
class SecurityReport:
    issues: list[SecurityIssue] = field(default_factory=list)
    error: str | None = None

    @classmethod
    def empty(cls) -> "SecurityReport":
        return cls(error="Security scan skipped or failed")

    def to_llm_context(self) -> dict:
        return {
            "issue_count": len(self.issues),
            "issues": [
                {
                    "line": i.location.line,
                    "title": i.title,
                    "severity": str(i.severity),
                    "cwe": i.cwe_id,
                }
                for i in self.issues
            ],
        }


# ── Hardcoded secret patterns ────────────────────────────────────────────────

_SECRET_PATTERNS: list[tuple[str, str, str]] = [
    # (regex, title, cwe)
    (r'(?i)(password|passwd|secret|api_key|apikey)\s*=\s*["\'][^"\']{4,}["\']',
     "Hardcoded credential", "CWE-798"),
    (r'(?i)token\s*=\s*["\'][A-Za-z0-9_\-]{10,}["\']',
     "Hardcoded token", "CWE-798"),
    (r'(?i)BEGIN\s+(RSA|EC|DSA|OPENSSH)\s+PRIVATE KEY',
     "Private key in source code", "CWE-321"),
]

# ── Bandit severity → our domain severity ────────────────────────────────────
_BANDIT_SEVERITY = {"HIGH": Severity.HIGH, "MEDIUM": Severity.MEDIUM, "LOW": Severity.LOW}

# ── Vulnerability simulations by CWE / bandit test ID ───────────────────────
_VULN_SIMULATIONS: dict[str, str] = {
    "B608": (
        "If exploited via SQL injection, an attacker could craft input like "
        "` ' OR '1'='1 ` to bypass authentication or dump your entire database."
    ),
    "B301": (
        "Unpickling untrusted data can execute arbitrary code. "
        "An attacker could send a malicious pickle payload and gain remote code execution."
    ),
    "B307": (
        "Using `eval()` on user input allows arbitrary Python execution. "
        "An attacker could run `__import__('os').system('rm -rf /')` on your server."
    ),
    "CWE-798": (
        "If this credential is exposed (e.g., pushed to GitHub), "
        "an attacker can use it immediately to access your systems or third-party services."
    ),
}


class SecurityScanner:
    """
    Runs Bandit and custom regex patterns.
    Adds vulnerability simulation to each finding.
    """

    async def analyze(self, context: ReviewContext) -> SecurityReport:
        try:
            return await self._run(context.code)
        except Exception as exc:
            return SecurityReport(error=f"Security scan failed: {exc}")

    async def _run(self, code: str) -> SecurityReport:
        report = SecurityReport()

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".py", delete=False, encoding="utf-8"
        ) as f:
            f.write(code)
            temp_path = f.name

        try:
            bandit_issues = self._run_bandit(temp_path)
            custom_issues = self._run_custom_patterns(code)
        finally:
            Path(temp_path).unlink(missing_ok=True)

        report.issues.extend(bandit_issues)
        report.issues.extend(custom_issues)
        return report

    def _run_bandit(self, path: str) -> list[SecurityIssue]:
        try:
            result = subprocess.run(
                [
                    sys.executable, "-m", "bandit",
                    "-f", "json",
                    "-q",
                    path,
                ],
                capture_output=True,
                text=True,
                timeout=30,
            )
            raw = result.stdout.strip()
            if not raw:
                return []
            data = json.loads(raw)
            issues = []
            for r in data.get("results", []):
                test_id: str = r.get("test_id", "")
                severity = _BANDIT_SEVERITY.get(r.get("issue_severity", "LOW"), Severity.LOW)
                line: int = r.get("line_number", 1)
                description: str = r.get("issue_text", "")
                sim = _VULN_SIMULATIONS.get(test_id, "")
                issues.append(
                    SecurityIssue(
                        severity=severity,
                        cwe_id=r.get("issue_cwe", {}).get("id"),
                        location=CodeLocation(line=line),
                        title=r.get("test_name", "Security Issue").replace("_", " ").title(),
                        description=description,
                        vulnerability_simulation=sim,
                        remediation=r.get("more_info", "Review Bandit documentation for remediation."),
                        source=FindingSource.SECURITY,
                        confidence=0.9,
                    )
                )
            return issues
        except (subprocess.TimeoutExpired, json.JSONDecodeError, Exception):
            return []

    def _run_custom_patterns(self, code: str) -> list[SecurityIssue]:
        issues = []
        lines = code.splitlines()
        for line_num, line_content in enumerate(lines, start=1):
            for pattern, title, cwe in _SECRET_PATTERNS:
                if re.search(pattern, line_content):
                    sim = _VULN_SIMULATIONS.get(cwe, "")
                    issues.append(
                        SecurityIssue(
                            severity=Severity.CRITICAL,
                            cwe_id=cwe,
                            location=CodeLocation(line=line_num),
                            title=title,
                            description=f"Potential hardcoded secret detected at line {line_num}.",
                            vulnerability_simulation=sim,
                            remediation="Move secrets to environment variables or a secrets manager.",
                            source=FindingSource.SECURITY,
                            confidence=0.85,
                        )
                    )
        return issues
