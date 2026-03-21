"""
AST Analyzer — Deterministic structural analysis of Python code.
Uses Python's built-in `ast` module + radon for complexity.
Returns structured data consumed by the Orchestrator.
"""
from __future__ import annotations

import ast
import hashlib
import textwrap
from collections import defaultdict
from dataclasses import dataclass, field

import radon.complexity as radon_cc
import radon.metrics as radon_metrics
from radon.visitors import ComplexityVisitor

from app.domain.entities import (
    CodeLocation,
    CodeSmell,
    FindingSource,
    ReviewContext,
)


@dataclass
class ASTReport:
    """Structured output of the AST analyzer."""

    # Structural metrics
    total_lines: int = 0
    total_functions: int = 0
    total_classes: int = 0
    average_function_length: float = 0.0
    max_function_length: int = 0
    max_nesting_depth: int = 0
    cyclomatic_complexity: float = 0.0
    maintainability_index: float = 0.0

    # Findings
    code_smells: list[CodeSmell] = field(default_factory=list)

    # Raw metrics (passed to LLM as structured context)
    functions: list[dict] = field(default_factory=list)
    classes: list[dict] = field(default_factory=list)
    imports: list[str] = field(default_factory=list)
    unused_imports: list[str] = field(default_factory=list)
    long_functions: list[dict] = field(default_factory=list)
    deeply_nested: list[dict] = field(default_factory=list)
    magic_numbers: list[dict] = field(default_factory=list)

    # For cross-checking / deduplication
    error: str | None = None

    @classmethod
    def empty(cls) -> "ASTReport":
        return cls(error="AST analysis skipped")

    def to_llm_context(self) -> dict:
        """Compact structured dict to inject into LLM prompt (not raw code)."""
        return {
            "metrics": {
                "lines": self.total_lines,
                "functions": self.total_functions,
                "classes": self.total_classes,
                "avg_function_length": round(self.average_function_length, 1),
                "max_nesting_depth": self.max_nesting_depth,
                "cyclomatic_complexity": round(self.cyclomatic_complexity, 1),
                "maintainability_index": round(self.maintainability_index, 1),
            },
            "issues": {
                "long_functions": self.long_functions,
                "deeply_nested": self.deeply_nested,
                "unused_imports": self.unused_imports,
                "magic_numbers": self.magic_numbers,
            },
            "structure": {
                "functions": [f["name"] for f in self.functions],
                "classes": [c["name"] for c in self.classes],
                "imports": self.imports,
            },
        }


class _NestingDepthVisitor(ast.NodeVisitor):
    """Computes maximum nesting depth in a Python AST."""

    def __init__(self):
        self.max_depth = 0
        self._current_depth = 0
        self._nesting_locations: list[dict] = []

    def _visit_block(self, node: ast.AST):
        self._current_depth += 1
        if self._current_depth > self.max_depth:
            self.max_depth = self._current_depth
        if self._current_depth >= 4:  # Threshold for "deeply nested"
            self._nesting_locations.append({
                "depth": self._current_depth,
                "line": getattr(node, "lineno", 0),
            })
        self.generic_visit(node)
        self._current_depth -= 1

    visit_If = _visit_block
    visit_For = _visit_block
    visit_While = _visit_block
    visit_With = _visit_block
    visit_Try = _visit_block
    visit_ExceptHandler = _visit_block


class _ImportVisitor(ast.NodeVisitor):
    """Tracks import statements and usage."""

    def __init__(self):
        self.imported_names: list[str] = []
        self.used_names: set[str] = set()

    def visit_Import(self, node: ast.Import):
        for alias in node.names:
            name = alias.asname or alias.name.split(".")[0]
            self.imported_names.append(name)

    def visit_ImportFrom(self, node: ast.ImportFrom):
        for alias in node.names:
            name = alias.asname or alias.name
            self.imported_names.append(name)

    def visit_Name(self, node: ast.Name):
        self.used_names.add(node.id)

    def visit_Attribute(self, node: ast.Attribute):
        if isinstance(node.value, ast.Name):
            self.used_names.add(node.value.id)
        self.generic_visit(node)


class ASTAnalyzer:
    """
    Analyzes Python code using the AST module and radon.
    Returns an ASTReport — never raises an exception.
    """

    LONG_FUNCTION_THRESHOLD = 30    # lines
    MAGIC_NUMBER_THRESHOLD = True   # any unjustified numeric literal
    ALLOWED_MAGIC_NUMBERS = {0, 1, -1, 2, 100}  # commonly acceptable

    async def analyze(self, context: ReviewContext) -> ASTReport:
        """Main entry point. Returns ASTReport.empty() on any failure."""
        try:
            return self._run(context.code)
        except SyntaxError as exc:
            return ASTReport(
                error=f"Syntax error at line {exc.lineno}: {exc.msg}",
            )
        except Exception as exc:
            return ASTReport(error=f"AST analysis failed: {exc}")

    def _run(self, code: str) -> ASTReport:
        tree = ast.parse(code)
        report = ASTReport()
        lines = code.splitlines()
        report.total_lines = len(lines)

        # ── Functions ────────────────────────────────────────────────
        functions = []
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                end = getattr(node, "end_lineno", node.lineno)
                length = end - node.lineno + 1
                fn_info = {
                    "name": node.name,
                    "line": node.lineno,
                    "length": length,
                    "args": len(node.args.args),
                }
                functions.append(fn_info)
                if length > self.LONG_FUNCTION_THRESHOLD:
                    report.long_functions.append(fn_info)
                    report.code_smells.append(
                        CodeSmell(
                            smell_type="long_method",
                            location=CodeLocation(line=node.lineno),
                            title=f"Long function: `{node.name}`",
                            description=(
                                f"`{node.name}` is {length} lines long "
                                f"(threshold: {self.LONG_FUNCTION_THRESHOLD})."
                            ),
                            refactoring_hint="Consider breaking this into smaller, single-responsibility functions.",
                            source=FindingSource.AST,
                            confidence=1.0,
                        )
                    )

        report.functions = functions
        report.total_functions = len(functions)
        if functions:
            lengths = [f["length"] for f in functions]
            report.average_function_length = sum(lengths) / len(lengths)
            report.max_function_length = max(lengths)

        # ── Classes ──────────────────────────────────────────────────
        classes = []
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                method_count = sum(
                    1 for n in ast.walk(node)
                    if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
                )
                classes.append({"name": node.name, "line": node.lineno, "methods": method_count})
                if method_count > 15:
                    report.code_smells.append(
                        CodeSmell(
                            smell_type="god_class",
                            location=CodeLocation(line=node.lineno),
                            title=f"God class: `{node.name}`",
                            description=f"`{node.name}` has {method_count} methods. Consider splitting responsibilities.",
                            refactoring_hint="Apply Single Responsibility Principle.",
                            source=FindingSource.AST,
                            confidence=0.9,
                        )
                    )
        report.classes = classes
        report.total_classes = len(classes)

        # ── Imports ──────────────────────────────────────────────────
        import_visitor = _ImportVisitor()
        import_visitor.visit(tree)
        report.imports = import_visitor.imported_names
        unused = [
            name for name in import_visitor.imported_names
            if name not in import_visitor.used_names
        ]
        report.unused_imports = unused
        for name in unused:
            report.code_smells.append(
                CodeSmell(
                    smell_type="dead_code",
                    location=CodeLocation(line=1),
                    title=f"Unused import: `{name}`",
                    description=f"Import `{name}` is never used in the code.",
                    refactoring_hint="Remove unused imports to keep the code clean.",
                    source=FindingSource.AST,
                    confidence=0.95,
                )
            )

        # ── Nesting Depth ────────────────────────────────────────────
        nesting_visitor = _NestingDepthVisitor()
        nesting_visitor.visit(tree)
        report.max_nesting_depth = nesting_visitor.max_depth
        report.deeply_nested = nesting_visitor._nesting_locations
        for loc in nesting_visitor._nesting_locations:
            report.code_smells.append(
                CodeSmell(
                    smell_type="deep_nesting",
                    location=CodeLocation(line=loc["line"]),
                    title=f"Deep nesting (depth {loc['depth']})",
                    description=f"Nesting level {loc['depth']} detected. High nesting reduces readability.",
                    refactoring_hint="Use early returns, guard clauses, or extract to separate functions.",
                    source=FindingSource.AST,
                    confidence=0.95,
                )
            )

        # ── Magic Numbers ────────────────────────────────────────────
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
                if node.value not in self.ALLOWED_MAGIC_NUMBERS:
                    report.magic_numbers.append({
                        "value": node.value,
                        "line": getattr(node, "lineno", 0),
                    })
                    report.code_smells.append(
                        CodeSmell(
                            smell_type="magic_number",
                            location=CodeLocation(line=getattr(node, "lineno", 0)),
                            title=f"Magic number: `{node.value}`",
                            description=f"The literal `{node.value}` has no explanation.",
                            refactoring_hint="Replace with a named constant: `MAX_RETRIES = 3`",
                            source=FindingSource.AST,
                            confidence=0.75,
                        )
                    )

        # ── Cyclomatic Complexity (radon) ────────────────────────────
        try:
            blocks = radon_cc.cc_visit(code)
            if blocks:
                complexities = [b.complexity for b in blocks]
                report.cyclomatic_complexity = sum(complexities) / len(complexities)
        except Exception:
            pass

        # ── Maintainability Index (radon) ────────────────────────────
        try:
            mi = radon_metrics.mi_visit(code, multi=True)
            report.maintainability_index = mi
        except Exception:
            pass

        return report
