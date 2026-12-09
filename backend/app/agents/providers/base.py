"""Provider-independent LLM adapter interface."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from app.schemas.agents import DevilsAdvocateReport, MastermindBlueprint, WorkhorseDraft
from app.schemas.common import ExecutionMode


@dataclass(frozen=True)
class AgentCallResult:
    parsed: Any
    tokens_used: int = 0
    estimated_cost_usd: float = 0.0
    latency_ms: int = 0
    provider_name: str = "demo"
    model_name: str = "deterministic-fixture-v1"
    execution_mode: ExecutionMode = ExecutionMode.DEMO_FIXTURE


@dataclass(frozen=True)
class EventBriefContext:
    event_id: str
    name: str
    event_type: str
    event_date: str
    start_time: str
    end_time: str
    budget_ceiling: float
    currency: str
    expected_attendance: int
    venue_name: str | None
    venue_location: str | None
    venue_capacity: int | None
    description: str | None
    additional_constraints: str | None
    requirements: list[dict[str, Any]] = field(default_factory=list)
    seed_demo_flaws: bool = True


class LLMProvider(ABC):
    """Abstract adapter allowing OpenAI, Gemini, Anthropic, or Demo mode behind one contract."""

    provider_name: str
    model_name: str
    execution_mode: ExecutionMode

    @abstractmethod
    async def run_mastermind(self, brief: EventBriefContext) -> AgentCallResult:
        """Analyze event requirements and return a MastermindBlueprint."""

    @abstractmethod
    async def run_workhorse(
        self,
        brief: EventBriefContext,
        blueprint: MastermindBlueprint,
        cycle_number: int,
        prior_draft: WorkhorseDraft | None = None,
        findings: list[dict[str, Any]] | None = None,
        validation_checks: list[dict[str, Any]] | None = None,
    ) -> AgentCallResult:
        """Generate or revise a WorkhorseDraft."""

    @abstractmethod
    async def run_devils_advocate(
        self,
        brief: EventBriefContext,
        blueprint: MastermindBlueprint,
        draft: WorkhorseDraft,
        validation_checks: list[dict[str, Any]],
        cycle_number: int,
    ) -> AgentCallResult:
        """Independently review WorkhorseDraft and return a DevilsAdvocateReport."""
