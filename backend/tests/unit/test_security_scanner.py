"""
Unit Tests — Security Scanner
Tests that security findings are correctly detected.
"""
from __future__ import annotations

import pytest

from app.domain.entities import ReviewContext, StudentLevel
from app.infrastructure.analyzers.security_scanner import SecurityScanner


def make_context(code: str) -> ReviewContext:
    return ReviewContext(code=code, language="python", student_level=StudentLevel.BEGINNER)


@pytest.fixture
def scanner():
    return SecurityScanner()


@pytest.mark.asyncio
async def test_hardcoded_password_detected(scanner):
    code = 'password = "supersecret123"\n'
    report = await scanner.analyze(make_context(code))
    assert len(report.issues) >= 1
    titles = [i.title.lower() for i in report.issues]
    assert any("credential" in t or "secret" in t or "password" in t for t in titles)


@pytest.mark.asyncio
async def test_hardcoded_api_key_detected(scanner):
    code = 'api_key = "sk-abcdefghijklmnop"\n'
    report = await scanner.analyze(make_context(code))
    assert len(report.issues) >= 1


@pytest.mark.asyncio
async def test_clean_code_no_security_issues(scanner):
    code = (
        "import os\n"
        "api_key = os.environ.get('API_KEY')\n"
        "if not api_key:\n"
        "    raise ValueError('API_KEY not set')\n"
    )
    report = await scanner.analyze(make_context(code))
    # Should have zero or very few issues
    critical = [i for i in report.issues if i.severity.value == "critical"]
    assert len(critical) == 0


@pytest.mark.asyncio
async def test_vulnerability_simulation_populated(scanner):
    code = 'password = "hunter2"\n'
    report = await scanner.analyze(make_context(code))
    # At least one finding should have a vulnerability simulation
    with_sim = [i for i in report.issues if i.vulnerability_simulation]
    assert len(with_sim) >= 1


@pytest.mark.asyncio
async def test_scanner_never_raises(scanner):
    # Totally broken code should still return a report
    report = await scanner.analyze(make_context("!!!not python at all!!!"))
    assert report is not None
