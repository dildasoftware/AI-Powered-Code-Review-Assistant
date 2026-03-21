"""
Unit Tests — AST Analyzer
Tests that the AST analyzer correctly detects code smells.
"""
from __future__ import annotations

import asyncio

import pytest

from app.domain.entities import ReviewContext, StudentLevel
from app.infrastructure.analyzers.ast_analyzer import ASTAnalyzer


@pytest.fixture
def analyzer():
    return ASTAnalyzer()


@pytest.fixture
def base_context():
    return ReviewContext(
        code="",
        language="python",
        student_level=StudentLevel.BEGINNER,
    )


def make_context(code: str) -> ReviewContext:
    return ReviewContext(code=code, language="python", student_level=StudentLevel.BEGINNER)


# ── Tests ─────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_empty_code_returns_empty_report(analyzer):
    report = await analyzer.analyze(make_context("x = 1\n"))
    assert report.error is None
    assert report.total_lines == 1


@pytest.mark.asyncio
async def test_syntax_error_returns_error_report(analyzer):
    report = await analyzer.analyze(make_context("def foo(\n    return 1"))
    assert report.error is not None
    assert "Syntax error" in report.error


@pytest.mark.asyncio
async def test_long_function_detected(analyzer):
    # Create a function that exceeds the threshold (30 lines)
    long_fn = "def long_function():\n" + "\n".join(
        f"    x{i} = {i}" for i in range(35)
    )
    report = await analyzer.analyze(make_context(long_fn))
    long = [s for s in report.code_smells if s.smell_type == "long_method"]
    assert len(long) >= 1
    assert "long_function" in long[0].title


@pytest.mark.asyncio
async def test_unused_import_detected(analyzer):
    code = "import os\nimport sys\n\nprint(sys.version)\n"
    report = await analyzer.analyze(make_context(code))
    assert "os" in report.unused_imports
    assert "sys" not in report.unused_imports


@pytest.mark.asyncio
async def test_magic_number_detected(analyzer):
    code = "result = value * 42\n"
    report = await analyzer.analyze(make_context(code))
    magic_lines = [m["value"] for m in report.magic_numbers]
    assert 42 in magic_lines


@pytest.mark.asyncio
async def test_allowed_magic_numbers_not_flagged(analyzer):
    code = "if count == 0:\n    return -1\n"
    report = await analyzer.analyze(make_context(code))
    # 0 and -1 are allowed
    magic_values = [m["value"] for m in report.magic_numbers]
    assert 0 not in magic_values
    assert -1 not in magic_values


@pytest.mark.asyncio
async def test_deep_nesting_detected(analyzer):
    code = (
        "def f():\n"
        "    if True:\n"
        "        for i in range(10):\n"
        "            while True:\n"
        "                if True:\n"
        "                    x = 1\n"
    )
    report = await analyzer.analyze(make_context(code))
    assert report.max_nesting_depth >= 4
    assert len(report.deeply_nested) >= 1


@pytest.mark.asyncio
async def test_function_count(analyzer):
    code = "def a(): pass\ndef b(): pass\ndef c(): pass\n"
    report = await analyzer.analyze(make_context(code))
    assert report.total_functions == 3


@pytest.mark.asyncio
async def test_class_count(analyzer):
    code = "class A:\n    pass\nclass B:\n    pass\n"
    report = await analyzer.analyze(make_context(code))
    assert report.total_classes == 2


@pytest.mark.asyncio
async def test_report_never_raises_on_malformed_code(analyzer):
    # Should return an error report, not raise
    report = await analyzer.analyze(make_context("@@@invalid python @@@"))
    # Either succeeds or returns error — never raises
    assert report is not None
