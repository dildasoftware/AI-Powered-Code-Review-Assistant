"""
Domain Interfaces — Abstract contracts.
Infrastructure must implement these. Domain knows nothing about infrastructure.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.domain.entities import (
        ReviewContext,
        FeedbackReport,
        StudentProfile,
    )


class IAnalyzer(ABC):
    """Base interface for all code analyzers."""

    @abstractmethod
    async def analyze(self, context: "ReviewContext") -> dict:
        """
        Analyze the code in context and return a structured dict.
        Must never raise — return empty dict on failure.
        """
        ...


class ILLMClient(ABC):
    """Interface for Large Language Model interactions."""

    @abstractmethod
    async def complete(
        self,
        system_prompt: str,
        user_prompt: str,
        response_schema: dict | None = None,
    ) -> dict:
        """
        Call the LLM and return parsed JSON response.
        Raises LLMUnavailableError if circuit is open.
        """
        ...


class IStudentRepository(ABC):
    """Persistence contract for student data."""

    @abstractmethod
    async def get_profile(self, student_id: str) -> "StudentProfile | None":
        ...

    @abstractmethod
    async def save_profile(self, profile: "StudentProfile") -> None:
        ...


class IReportRepository(ABC):
    """Persistence contract for analysis reports."""

    @abstractmethod
    async def save_report(self, report: "FeedbackReport") -> None:
        ...

    @abstractmethod
    async def get_report(self, report_id: str) -> "FeedbackReport | None":
        ...


class ICacheClient(ABC):
    """Cache abstraction."""

    @abstractmethod
    async def get(self, key: str) -> str | None:
        ...

    @abstractmethod
    async def set(self, key: str, value: str, ttl_seconds: int = 3600) -> None:
        ...
