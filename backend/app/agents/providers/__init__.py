"""LLM provider factory."""

from __future__ import annotations

from app.agents.providers.base import LLMProvider
from app.agents.providers.demo import DeterministicDemoProvider
from app.agents.providers.live import LiveLLMProvider
from app.core.config import Settings


def get_llm_provider(settings: Settings) -> LLMProvider:
    """Return configured live LLM provider or deterministic demo provider."""
    if settings.is_live_llm_configured:
        return LiveLLMProvider(settings)
    return DeterministicDemoProvider()
