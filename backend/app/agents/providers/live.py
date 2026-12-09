"""Live LLM provider adapter supporting OpenAI, Google Gemini, and Anthropic behind one contract."""

from __future__ import annotations

import json
import re
import time
from typing import Any, TypeVar

from pydantic import BaseModel
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.agents.prompts import (
    DEVILS_ADVOCATE_SYSTEM_PROMPT,
    MASTERMIND_SYSTEM_PROMPT,
    WORKHORSE_SYSTEM_PROMPT,
    build_devils_advocate_user_prompt,
    build_mastermind_user_prompt,
    build_workhorse_user_prompt,
)
from app.agents.providers.base import AgentCallResult, EventBriefContext, LLMProvider
from app.core.config import Settings
from app.schemas.agents import DevilsAdvocateReport, MastermindBlueprint, WorkhorseDraft
from app.schemas.common import ExecutionMode

TModel = TypeVar("TModel", bound=BaseModel)


class ProviderExecutionError(RuntimeError):
    """Raised when an external LLM provider call fails or returns invalid structured JSON."""


def _extract_json_object(raw_text: str) -> dict[str, Any]:
    """Safely extract a JSON object from model output without arbitrary code execution."""
    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1)
    else:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end > start:
            cleaned = cleaned[start : end + 1]
    parsed = json.loads(cleaned)
    if not isinstance(parsed, dict):
        raise ValueError("Expected top-level JSON object from LLM.")
    return parsed


def _brief_to_dict(brief: EventBriefContext) -> dict[str, Any]:
    return {
        "name": brief.name,
        "event_type": brief.event_type,
        "event_date": brief.event_date,
        "start_time": brief.start_time,
        "end_time": brief.end_time,
        "budget_ceiling": brief.budget_ceiling,
        "currency": brief.currency,
        "expected_attendance": brief.expected_attendance,
        "venue_name": brief.venue_name,
        "venue_location": brief.venue_location,
        "venue_capacity": brief.venue_capacity,
        "description": brief.description,
        "additional_constraints": brief.additional_constraints,
        "requirements": brief.requirements,
    }


class LiveLLMProvider(LLMProvider):
    """Single-provider adapter with strict Pydantic output validation, timeouts, and retries."""

    execution_mode = ExecutionMode.LIVE_LLM

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.provider_name = settings.llm_provider
        self.model_name = settings.llm_model

    async def _call_provider(
        self,
        system_prompt: str,
        user_prompt: str,
        schema_cls: type[TModel],
    ) -> AgentCallResult:
        schema_hint = json.dumps(schema_cls.model_json_schema(), indent=None)
        full_system = f"{system_prompt}\n\nJSON Schema:\n{schema_hint}"

        @retry(
            stop=stop_after_attempt(self.settings.llm_max_retries + 1),
            wait=wait_exponential(multiplier=1, min=1, max=6),
            retry=retry_if_exception_type((TimeoutError, ConnectionError, ValueError)),
            reraise=True,
        )
        async def _attempt() -> tuple[str, int]:
            if self.provider_name == "openai":
                from openai import AsyncOpenAI

                client = AsyncOpenAI(
                    api_key=self.settings.llm_api_key,
                    timeout=self.settings.llm_timeout_seconds,
                )
                resp = await client.chat.completions.create(
                    model=self.model_name,
                    temperature=0.2,
                    response_format={"type": "json_object"},
                    messages=[
                        {"role": "system", "content": full_system},
                        {"role": "user", "content": user_prompt},
                    ],
                )
                content = resp.choices[0].message.content or "{}"
                tokens = int(getattr(resp.usage, "total_tokens", 0) or 0)
                return content, tokens

            if self.provider_name == "anthropic":
                from anthropic import AsyncAnthropic

                client = AsyncAnthropic(
                    api_key=self.settings.llm_api_key,
                    timeout=self.settings.llm_timeout_seconds,
                )
                resp = await client.messages.create(
                    model=self.model_name,
                    max_tokens=4096,
                    temperature=0.2,
                    system=full_system,
                    messages=[{"role": "user", "content": user_prompt}],
                )
                text_parts = [
                    getattr(block, "text", "") for block in resp.content if getattr(block, "type", "") == "text"
                ]
                tokens = int(
                    (getattr(resp.usage, "input_tokens", 0) or 0)
                    + (getattr(resp.usage, "output_tokens", 0) or 0)
                )
                return "\n".join(text_parts), tokens

            if self.provider_name == "gemini":
                from google import genai
                from google.genai import types

                client = genai.Client(api_key=self.settings.llm_api_key)
                resp = await client.aio.models.generate_content(
                    model=self.model_name,
                    contents=user_prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=full_system,
                        temperature=0.2,
                        response_mime_type="application/json",
                    ),
                )
                content = resp.text or "{}"
                usage = getattr(resp, "usage_metadata", None)
                tokens = int(getattr(usage, "total_token_count", 0) or 0)
                return content, tokens

            raise ProviderExecutionError(f"Unsupported LLM provider: {self.provider_name}")

        t0 = time.monotonic()
        try:
            raw_text, tokens = await _attempt()
            payload = _extract_json_object(raw_text)
            validated = schema_cls.model_validate(payload)
        except Exception as exc:
            raise ProviderExecutionError(
                f"Provider '{self.provider_name}' failed structured generation: {type(exc).__name__}"
            ) from exc

        elapsed_ms = int((time.monotonic() - t0) * 1000)
        estimated_cost = round(tokens * 0.000002, 6)
        return AgentCallResult(
            parsed=validated,
            tokens_used=tokens,
            estimated_cost_usd=estimated_cost,
            latency_ms=elapsed_ms,
            provider_name=self.provider_name,
            model_name=self.model_name,
            execution_mode=ExecutionMode.LIVE_LLM,
        )

    async def run_mastermind(self, brief: EventBriefContext) -> AgentCallResult:
        return await self._call_provider(
            MASTERMIND_SYSTEM_PROMPT,
            build_mastermind_user_prompt(_brief_to_dict(brief)),
            MastermindBlueprint,
        )

    async def run_workhorse(
        self,
        brief: EventBriefContext,
        blueprint: MastermindBlueprint,
        cycle_number: int,
        prior_draft: WorkhorseDraft | None = None,
        findings: list[dict[str, Any]] | None = None,
        validation_checks: list[dict[str, Any]] | None = None,
    ) -> AgentCallResult:
        return await self._call_provider(
            WORKHORSE_SYSTEM_PROMPT,
            build_workhorse_user_prompt(
                _brief_to_dict(brief),
                blueprint.model_dump(),
                prior_draft.model_dump() if prior_draft else None,
                findings,
                validation_checks,
            ),
            WorkhorseDraft,
        )

    async def run_devils_advocate(
        self,
        brief: EventBriefContext,
        blueprint: MastermindBlueprint,
        draft: WorkhorseDraft,
        validation_checks: list[dict[str, Any]],
        cycle_number: int,
    ) -> AgentCallResult:
        return await self._call_provider(
            DEVILS_ADVOCATE_SYSTEM_PROMPT,
            build_devils_advocate_user_prompt(
                _brief_to_dict(brief),
                blueprint.model_dump(),
                draft.model_dump(),
                validation_checks,
            ),
            DevilsAdvocateReport,
        )
