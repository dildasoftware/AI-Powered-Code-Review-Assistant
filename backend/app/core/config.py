"""Application settings — loaded from environment variables."""
from __future__ import annotations

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # App
    app_name: str = "AI Code Review Assistant"
    version: str = "1.0.0"
    environment: str = "development"
    log_level: str = "INFO"

    # Database
    database_url: str = "postgresql+asyncpg://review_user:review_pass@localhost:5432/ai_review_db"

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # OpenAI
    openai_api_key: str = Field(default="", description="OpenAI API key")
    openai_model: str = "gpt-4o-mini"
    openai_max_tokens: int = 2000
    openai_temperature: float = 0.1

    # Ollama (Offline Fallback)
    ollama_base_url: str = "http://localhost:11434/v1"
    ollama_model: str = "mistral"  # Found on system

    # Auth
    secret_key: str = "change-this-in-production"
    access_token_expire_minutes: int = 60
    refresh_token_expire_days: int = 7

    # Code limits
    max_code_size_bytes: int = 51_200   # 50KB
    max_code_lines: int = 2_000

    # Circuit breaker thresholds
    ai_circuit_failure_threshold: int = 5
    ai_circuit_recovery_timeout_s: int = 60

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def is_development(self) -> bool:
        return self.environment == "development"


# Singleton — import this everywhere
settings = Settings()
