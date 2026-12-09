"""Environment-validated application configuration."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from pydantic import BaseModel, Field, field_validator

# Load .env from repo root or backend directory if present (never override explicit env vars)
_ROOT_ENV = Path(__file__).resolve().parents[3] / ".env"
_LOCAL_ENV = Path(__file__).resolve().parents[2] / ".env"
if _ROOT_ENV.exists():
    load_dotenv(_ROOT_ENV, override=False)
if _LOCAL_ENV.exists():
    load_dotenv(_LOCAL_ENV, override=False)


class Settings(BaseModel):
    """Typed, validated runtime settings for TRIAD backend."""

    env: Literal["development", "test", "production"] = "development"
    app_name: str = "TRIAD"
    log_level: str = "INFO"
    database_url: str = "sqlite+aiosqlite:///./triad_local.db"
    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:3000", "http://127.0.0.1:3000"]
    )
    secret_key: str = "dev-only-insecure-secret-key-change-in-production-32bytes"  # noqa: S105
    allow_guest_workspace: bool = True
    rate_limit_per_minute: int = Field(default=120, ge=5, le=10000)

    # LLM configuration
    llm_mode: Literal["demo", "live"] = "demo"
    llm_provider: Literal["openai", "gemini", "anthropic"] = "openai"
    llm_model: str = "gpt-4o-mini"
    llm_api_key: str = ""
    llm_timeout_seconds: int = Field(default=45, ge=5, le=180)
    llm_max_retries: int = Field(default=2, ge=0, le=5)
    max_revision_rounds: int = Field(default=3, ge=1, le=5)

    @field_validator("secret_key")
    @classmethod
    def validate_secret_key(cls, v: str, info) -> str:
        env = info.data.get("env", "development")
        if env == "production" and (
            len(v) < 32 or "replace-with" in v or "dev-only" in v
        ):
            raise ValueError(
                "TRIAD_SECRET_KEY must be at least 32 characters and non-default in production."
            )
        return v

    @property
    def is_live_llm_configured(self) -> bool:
        return self.llm_mode == "live" and bool(self.llm_api_key.strip())

    @property
    def effective_execution_mode(self) -> Literal["live_llm", "demo_fixture"]:
        return "live_llm" if self.is_live_llm_configured else "demo_fixture"

    @property
    def sync_database_url(self) -> str:
        url = self.database_url
        if url.startswith("sqlite+aiosqlite:///"):
            return url.replace("sqlite+aiosqlite:///", "sqlite:///")
        if url.startswith("postgresql+asyncpg://"):
            return url.replace("postgresql+asyncpg://", "postgresql+psycopg://")
        return url


def _parse_cors(raw: str | None) -> list[str]:
    if not raw:
        return ["http://localhost:3000", "http://127.0.0.1:3000"]
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Build and cache validated settings from environment variables."""
    return Settings(
        env=os.getenv("TRIAD_ENV", "development").lower(),  # type: ignore[arg-type]
        app_name=os.getenv("TRIAD_APP_NAME", "TRIAD"),
        log_level=os.getenv("TRIAD_LOG_LEVEL", "INFO").upper(),
        database_url=os.getenv("DATABASE_URL", "sqlite+aiosqlite:///./triad_local.db"),
        cors_origins=_parse_cors(os.getenv("TRIAD_CORS_ORIGINS")),
        secret_key=os.getenv(
            "TRIAD_SECRET_KEY",
            "dev-only-insecure-secret-key-change-in-production-32bytes",
        ),
        allow_guest_workspace=os.getenv("TRIAD_ALLOW_GUEST_WORKSPACE", "true").lower()
        in {"1", "true", "yes"},
        rate_limit_per_minute=int(os.getenv("TRIAD_RATE_LIMIT_PER_MINUTE", "120")),
        llm_mode=os.getenv("TRIAD_LLM_MODE", "demo").lower(),  # type: ignore[arg-type]
        llm_provider=os.getenv("TRIAD_LLM_PROVIDER", "openai").lower(),  # type: ignore[arg-type]
        llm_model=os.getenv("TRIAD_LLM_MODEL", "gpt-4o-mini"),
        llm_api_key=os.getenv("TRIAD_LLM_API_KEY", ""),
        llm_timeout_seconds=int(os.getenv("TRIAD_LLM_TIMEOUT_SECONDS", "45")),
        llm_max_retries=int(os.getenv("TRIAD_LLM_MAX_RETRIES", "2")),
        max_revision_rounds=int(os.getenv("TRIAD_MAX_REVISION_ROUNDS", "3")),
    )
