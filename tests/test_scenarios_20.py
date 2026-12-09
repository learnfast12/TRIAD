"""20+ repeatable event scenarios, provider failure tests, and Workhorse-only vs TRIAD comparison."""

from __future__ import annotations

import asyncio
from datetime import date, timedelta
from typing import Any

import pytest
from app.agents.orchestrator import run_triad_workflow
from app.agents.providers.base import AgentCallResult, EventBriefContext, LLMProvider
from app.core.config import get_settings
from app.db.session import get_session_factory
from app.schemas.agents import (
    DevilsAdvocateReport,
    MastermindBlueprint,
    ReviewFindingDraft,
    WorkhorseDraft,
)
from app.schemas.common import (
    ExecutionMode,
    PlanReadinessStatus,
    Severity,
    WorkflowState,
)


def _future_date(days: int = 30) -> str:
    return (date.today() + timedelta(days=days)).isoformat()


SCENARIOS = [
    ("01_college_tech_summit_demo", "College Technical Summit", "Conference", 200, 75000, "INR", 240, True, "FINALIZED", "READY_WITH_WARNINGS"),
    ("02_corporate_ai_symposium", "Enterprise AI Symposium", "Conference", 150, 120000, "INR", 200, True, "FINALIZED", "READY_WITH_WARNINGS"),
    ("03_campus_hackathon", "24h Campus Hackathon", "Hackathon", 120, 60000, "INR", 150, True, "FINALIZED", "READY_WITH_WARNINGS"),
    ("04_startup_demo_day", "Startup Pitch & Demo Day", "Networking", 100, 50000, "INR", 120, True, "FINALIZED", "READY_WITH_WARNINGS"),
    ("05_usd_developer_meetup", "Cloud Native Meetup", "Meetup", 80, 5000, "USD", 100, True, "FINALIZED", "READY_WITH_WARNINGS"),
    ("06_unconfirmed_venue_cap", "Annual Alumni Gala", "Gala", 180, 95000, "INR", None, True, "FINALIZED", "READY_WITH_WARNINGS"),
    ("07_impossible_budget_200_guests", "Zero-Margin Summit", "Conference", 200, 10000, "INR", 250, True, "BLOCKED", "BLOCKED"),
    ("08_impossible_budget_500_guests", "Mega Fest Tiny Budget", "Festival", 500, 25000, "INR", 600, True, "BLOCKED", "BLOCKED"),
    ("09_venue_capacity_exceeded", "Overbooked Auditorium", "Seminar", 300, 150000, "INR", 200, True, "BLOCKED", "BLOCKED"),
    ("10_high_attendance_1000", "City Tech Expo", "Expo", 1000, 450000, "INR", 1200, True, "FINALIZED", "READY_WITH_WARNINGS"),
    ("11_high_attendance_5000_blocked", "Stadium Concert Underfunded", "Concert", 5000, 200000, "INR", 5500, True, "BLOCKED", "BLOCKED"),
    ("12_small_executive_roundtable", "CTO Executive Roundtable", "Workshop", 25, 25000, "INR", 35, True, "FINALIZED", "READY_WITH_WARNINGS"),
    ("13_usd_workshop_tight_budget", "Design Sprint Workshop", "Workshop", 40, 2800, "USD", 50, True, "FINALIZED", "READY_WITH_WARNINGS"),
    ("14_no_seeded_flaws_clean_cycle1", "Clean Baseline Seminar", "Seminar", 120, 70000, "INR", 150, False, "FINALIZED", "READY_WITH_WARNINGS"),
    ("15_eur_product_launch", "SaaS Product Launch", "Launch", 140, 9000, "EUR", 180, True, "FINALIZED", "READY_WITH_WARNINGS"),
    ("16_charity_fundraiser", "Community Charity Dinner", "Fundraiser", 220, 110000, "INR", 250, True, "FINALIZED", "READY_WITH_WARNINGS"),
    ("17_academic_poster_session", "Research Poster Colloquium", "Academic", 90, 40000, "INR", 110, True, "FINALIZED", "READY_WITH_WARNINGS"),
    ("18_venue_near_capacity_warning", "Tight Hall Townhall", "Townhall", 195, 90000, "INR", 200, True, "FINALIZED", "READY_WITH_WARNINGS"),
    ("19_micro_budget_impossible_usd", "Impossible USD Conf", "Conference", 150, 500, "USD", 200, True, "BLOCKED", "BLOCKED"),
    ("20_medium_career_fair", "Engineering Career Fair", "Career Fair", 350, 180000, "INR", 400, True, "FINALIZED", "READY_WITH_WARNINGS"),
]


@pytest.mark.parametrize(
    "scenario_id,name,event_type,guests,budget,currency,venue_cap,seed_flaws,expected_wf,expected_readiness",
    SCENARIOS,
)
def test_20_event_scenarios(
    client,
    scenario_id: str,
    name: str,
    event_type: str,
    guests: int,
    budget: float,
    currency: str,
    venue_cap: int | None,
    seed_flaws: bool,
    expected_wf: str,
    expected_readiness: str,
):
    create_resp = client.post(
        "/api/v1/events",
        json={
            "name": f"{name} ({scenario_id})",
            "event_type": event_type,
            "event_date": _future_date(30),
            "start_time": "09:00",
            "end_time": "17:30",
            "budget_ceiling": budget,
            "currency": currency,
            "expected_attendance": guests,
            "venue_name": "Test Venue",
            "venue_capacity": venue_cap,
        },
    )
    assert create_resp.status_code == 201
    event_id = create_resp.json()["id"]

    gen_resp = client.post(
        f"/api/v1/events/{event_id}/plan/generate",
        json={"seed_demo_flaws": seed_flaws, "run_async": False},
    )
    assert gen_resp.status_code == 200
    data = gen_resp.json()
    assert data["workflow_state"] == expected_wf
    assert data["readiness_status"] == expected_readiness
    assert data["execution_mode"] == "demo_fixture"

    if seed_flaws and expected_wf == "FINALIZED":
        assert data["cycles_executed"] >= 2
        val_resp = client.get(f"/api/v1/events/{event_id}/validation")
        assert val_resp.status_code == 200
        reviews = val_resp.json()["reviews"]
        assert any(r["resolution_status"] == "RESOLVED" for r in reviews)


def test_workhorse_only_vs_full_triad_comparison(client):
    """Verify full TRIAD catches and resolves flaws that Workhorse cycle 1 alone misses."""
    create_resp = client.post(
        "/api/v1/events",
        json={
            "name": "TRIAD vs Workhorse-Only Benchmark",
            "event_type": "Technical Summit",
            "event_date": _future_date(30),
            "budget_ceiling": 75000,
            "currency": "INR",
            "expected_attendance": 200,
            "venue_capacity": 240,
        },
    )
    event_id = create_resp.json()["id"]

    wh_only = client.post(
        f"/api/v1/events/{event_id}/plan/generate",
        json={"max_revision_rounds": 1, "seed_demo_flaws": True},
    )
    assert wh_only.status_code == 200
    assert wh_only.json()["readiness_status"] == "BLOCKED"
    assert wh_only.json()["workflow_state"] == "BLOCKED"

    full_triad = client.post(
        f"/api/v1/events/{event_id}/plan/generate",
        json={"max_revision_rounds": 3, "seed_demo_flaws": True},
    )
    assert full_triad.status_code == 200
    assert full_triad.json()["workflow_state"] == "FINALIZED"
    assert full_triad.json()["readiness_status"] == "READY_WITH_WARNINGS"
    assert full_triad.json()["cycles_executed"] == 2


class _FailingProvider(LLMProvider):
    provider_name = "broken-provider"
    model_name = "broken-model"
    execution_mode = ExecutionMode.LIVE_LLM

    async def run_mastermind(self, brief: EventBriefContext) -> AgentCallResult:
        raise TimeoutError("Simulated upstream LLM timeout")

    async def run_workhorse(self, *args, **kwargs) -> AgentCallResult:
        raise RuntimeError("Should not run")

    async def run_devils_advocate(self, *args, **kwargs) -> AgentCallResult:
        raise RuntimeError("Should not run")


class _StubbornlyFlawedProvider(LLMProvider):
    """Simulates malformed/stubborn Workhorse that fails to fix issues across all 3 cycles."""

    provider_name = "stubborn-provider"
    model_name = "stubborn-v1"
    execution_mode = ExecutionMode.LIVE_LLM

    async def run_mastermind(self, brief: EventBriefContext) -> AgentCallResult:
        from app.agents.providers.demo import DeterministicDemoProvider

        return await DeterministicDemoProvider().run_mastermind(brief)

    async def run_workhorse(
        self,
        brief: EventBriefContext,
        blueprint: MastermindBlueprint,
        cycle_number: int,
        prior_draft: WorkhorseDraft | None = None,
        findings: list[dict[str, Any]] | None = None,
        validation_checks: list[dict[str, Any]] | None = None,
    ) -> AgentCallResult:
        from app.agents.providers.demo import DeterministicDemoProvider

        forced_brief = EventBriefContext(**{**brief.__dict__, "seed_demo_flaws": True})
        return await DeterministicDemoProvider().run_workhorse(
            forced_brief, blueprint, cycle_number=1
        )

    async def run_devils_advocate(
        self,
        brief: EventBriefContext,
        blueprint: MastermindBlueprint,
        draft: WorkhorseDraft,
        validation_checks: list[dict[str, Any]],
        cycle_number: int,
    ) -> AgentCallResult:
        return AgentCallResult(
            parsed=DevilsAdvocateReport(
                approved=False,
                overall_assessment="Critical flaws remain unresolved.",
                findings=[
                    ReviewFindingDraft(
                        finding_code="DA-PERSISTENT",
                        severity=Severity.CRITICAL,
                        affected_component="budget",
                        title="Persistent Unfixed Catering & Overlap",
                        evidence="Catering and schedule conflicts remain.",
                        explanation="Cannot finalize unsafe plan.",
                        suggested_correction="Fix catering and overlap.",
                    )
                ],
                unverified_assumptions=[],
            ),
            provider_name=self.provider_name,
            model_name=self.model_name,
            execution_mode=self.execution_mode,
        )


def test_provider_timeout_transitions_to_failed_safely(client):
    create_resp = client.post(
        "/api/v1/events",
        json={
            "name": "Provider Timeout Test",
            "event_type": "Seminar",
            "event_date": _future_date(15),
            "budget_ceiling": 50000,
            "currency": "INR",
            "expected_attendance": 100,
        },
    )
    event_id = create_resp.json()["id"]

    async def _run():
        factory = get_session_factory()
        async with factory() as db:
            return await run_triad_workflow(
                db=db,
                event_id=event_id,
                settings=get_settings(),
                provider_override=_FailingProvider(),
            )

    res = asyncio.run(_run())
    assert res.workflow_state == WorkflowState.FAILED

    runs_resp = client.get(f"/api/v1/events/{event_id}/agent-runs")
    assert runs_resp.status_code == 200
    runs = runs_resp.json()
    assert len(runs) == 1
    assert runs[0]["status"] == "FAILED"
    assert "timeout" in (runs[0]["error_message"] or "").lower()


def test_bounded_correction_cycles_terminate_blocked(client):
    create_resp = client.post(
        "/api/v1/events",
        json={
            "name": "Bounded Cycle Termination Test",
            "event_type": "Conference",
            "event_date": _future_date(20),
            "budget_ceiling": 75000,
            "currency": "INR",
            "expected_attendance": 200,
            "venue_capacity": 240,
        },
    )
    event_id = create_resp.json()["id"]

    async def _run():
        factory = get_session_factory()
        async with factory() as db:
            return await run_triad_workflow(
                db=db,
                event_id=event_id,
                settings=get_settings(),
                max_revision_rounds=3,
                provider_override=_StubbornlyFlawedProvider(),
            )

    res = asyncio.run(_run())
    assert res.workflow_state == WorkflowState.BLOCKED
    assert res.readiness_status == PlanReadinessStatus.BLOCKED
    assert res.cycles_executed == 3

    val_resp = client.get(f"/api/v1/events/{event_id}/validation")
    reviews = val_resp.json()["reviews"]
    assert any(r["resolution_status"] == "UNRESOLVED" for r in reviews)
