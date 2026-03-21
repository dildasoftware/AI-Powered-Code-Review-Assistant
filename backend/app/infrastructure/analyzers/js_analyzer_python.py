import json
import logging
import subprocess
from pathlib import Path
from dataclasses import dataclass

from app.domain.entities import (
    Bug,
    CodeLocation,
    CodeSmell,
    ReviewContext,
    SecurityIssue,
    Severity,
    FindingSource,
)
from app.infrastructure.analyzers.ast_analyzer import ASTReport
from app.infrastructure.analyzers.security_scanner import SecurityReport
from app.infrastructure.analyzers.static_analyzer import StaticReport

logger = logging.getLogger(__name__)

JS_SCRIPT_PATH = Path(__file__).parent.parent.parent.parent / "js_tools" / "js_analyzer.js"

class JSAnalyzer:
    """
    Unified analyzer for JavaScript.
    Calls a single Node.js script that uses ESLint to generate static, ast, and security findings.
    """

    async def analyze(self, context: ReviewContext) -> tuple[ASTReport, StaticReport, SecurityReport]:
        ast_rep = ASTReport()
        static_rep = StaticReport()
        sec_rep = SecurityReport()

        if not JS_SCRIPT_PATH.exists():
            static_rep.error = "Node.js analyzer script not found"
            return ast_rep, static_rep, sec_rep

        try:
            # Run node.js script as a subprocess
            process = subprocess.run(
                ["node", str(JS_SCRIPT_PATH)],
                input=context.code,
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=10,
            )

            if process.returncode != 0 and not process.stdout.strip():
                static_rep.error = f"Node.js script failed: {process.stderr}"
                return ast_rep, static_rep, sec_rep

            # Parse exact last line or find JSON
            stdout_lines = process.stdout.strip().splitlines()
            output_json = None
            for line in reversed(stdout_lines):
                if line.startswith("{"):
                    try:
                        output_json = json.loads(line)
                        break
                    except json.JSONDecodeError:
                        continue

            if not output_json or output_json.get("status") != "success":
                static_rep.error = f"Node.js script parsing failed: {process.stderr} {process.stdout}"
                return ast_rep, static_rep, sec_rep

            report_data = output_json.get("report", {})
            metrics = report_data.get("metrics", {})
            ast_rep.total_lines = metrics.get("total_lines", 0)

            # Map Bugs
            for bug in report_data.get("bugs", []):
                static_rep.bugs.append(
                    Bug(
                        severity=Severity.HIGH,
                        location=CodeLocation(line=bug.get("line", 1), column=bug.get("column")),
                        title=bug.get("rule", "eslint error"),
                        description=bug.get("message", ""),
                        source=FindingSource.STATIC,
                        confidence=0.9,
                        fix_guidance="Check ESLint documentation for this rule."
                    )
                )

            # Map Smells
            for smell in report_data.get("code_smells", []):
                rule = smell.get("rule", "")
                smell_type = "high_complexity" if rule == "complexity" else (
                    "long_method" if rule == "max-lines-per-function" else (
                        "deep_nesting" if rule == "max-depth" else (
                            "magic_number" if rule == "no-magic-numbers" else "code_smell"
                        )
                    )
                )
                
                # Assign to AST report for structural issues, Static report for syntax smells
                smell_obj = CodeSmell(
                    smell_type=smell_type,
                    location=CodeLocation(line=smell.get("line", 1), column=smell.get("column")),
                    title=rule,
                    description=smell.get("message", ""),
                    source=FindingSource.STATIC,
                    confidence=0.85
                )

                if smell_type in ["high_complexity", "long_method", "deep_nesting", "magic_number"]:
                    ast_rep.code_smells.append(smell_obj)
                else:
                    static_rep.code_smells.append(smell_obj)

            # Map Security
            for sec in report_data.get("security_issues", []):
                sec_rep.issues.append(
                    SecurityIssue(
                        severity=Severity.HIGH,
                        location=CodeLocation(line=sec.get("line", 1), column=sec.get("column")),
                        title=f"Security/ESLint: {sec.get('rule')}",
                        description=sec.get("message", ""),
                        source=FindingSource.SECURITY,
                        confidence=0.9
                    )
                )

        except Exception as e:
            static_rep.error = f"JS Analyzer exception: {str(e)}"

        return ast_rep, static_rep, sec_rep
