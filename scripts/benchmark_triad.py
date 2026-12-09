"""Repeatable benchmark script measuring TRIAD vs Workhorse-only across 20 scenarios."""

from __future__ import annotations

import asyncio
import os
import statistics
import sys
import tempfile
import time
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.agents.orchestrator import run_triad_workflow  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import get_engine, get_session_factory, reset_engine_cache  # noqa: E402
from app.schemas.events import EventCreate  # noqa: E402
from app.services.event_service import create_event  # noqa: E402
from app.api.deps import get_or_create_guest_user  # noqa: E402

BENCHMARK_CASES = [
    ("Tech Summit", "Conference", 200, 75000, "INR", 240),
    ("AI Symposium", "Conference", 150, 120000, "INR", 200),
    ("Campus Hackathon", "Hackathon", 120, 60000, "INR", 150),
    ("Startup Demo Day", "Networking", 100, 50000, "INR", 120),
    ("Cloud Meetup", "Meetup", 80, 5000, "USD", 100),
    ("Alumni Gala", "Gala", 180, 95000, "INR", None),
    ("Zero-Margin Summit", "Conference", 200, 10000, "INR", 250),
    ("Underfunded Fest", "Festival", 500, 25000, "INR", 600),
    ("Overbooked Seminar", "Seminar", 300, 150000, "INR", 200),
    ("City Tech Expo", "Expo", 1000, 450000, "INR", 1200),
    ("Underfunded Concert", "Concert", 5000, 200000, "INR", 5500),
    ("CTO Roundtable", "Workshop", 25, 25000, "INR", 35),
    ("Design Sprint", "Workshop", 40, 2800, "USD", 50),
    ("Baseline Seminar", "Seminar", 120, 70000, "INR", 150),
    ("EUR Product Launch", "Launch", 140, 9000, "EUR", 180),
    ("Charity Dinner", "Fundraiser", 220, 110000, "INR", 250),
    ("Research Colloquium", "Academic", 90, 40000, "INR", 110),
    ("Tight Hall Townhall", "Townhall", 195, 90000, "INR", 200),
    ("Impossible USD Conf", "Conference", 150, 500, "USD", 200),
    ("Career Fair", "Career Fair", 350, 180000, "INR", 400),
]


async def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["TRIAD_ENV"] = "test"
        os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{tmp}/bench.db"
        os.environ["TRIAD_LLM_MODE"] = "demo"
        get_settings.cache_clear()
        reset_engine_cache()

        engine = get_engine()
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        factory = get_session_factory()
        settings = get_settings()

        wh_only_ready = 0
        triad_ready = 0
        latencies_ms: list[float] = []

        async with factory() as db:
            user = await get_or_create_guest_user(db)
            for name, etype, guests, budget, curr, cap in BENCHMARK_CASES:
                ev = await create_event(
                    db,
                    user.id,
                    EventCreate(
                        name=name,
                        event_type=etype,
                        event_date=date.today() + timedelta(days=30),
                        budget_ceiling=budget,
                        currency=curr,
                        expected_attendance=guests,
                        venue_capacity=cap,
                    ),
                )
                r1 = await run_triad_workflow(db, ev.id, settings, max_revision_rounds=1, seed_demo_flaws=True)
                if r1.readiness_status and r1.readiness_status.value in {"READY", "READY_WITH_WARNINGS"}:
                    wh_only_ready += 1

                t0 = time.perf_counter()
                r2 = await run_triad_workflow(db, ev.id, settings, max_revision_rounds=3, seed_demo_flaws=True)
                latencies_ms.append((time.perf_counter() - t0) * 1000)
                if r2.readiness_status and r2.readiness_status.value in {"READY", "READY_WITH_WARNINGS"}:
                    triad_ready += 1

        await engine.dispose()
        print(f"Scenarios tested: {len(BENCHMARK_CASES)}")
        print(f"Workhorse-only (1 cycle, seeded flaws) non-blocked: {wh_only_ready}/{len(BENCHMARK_CASES)}")
        print(f"Full TRIAD (<=3 cycles) non-blocked: {triad_ready}/{len(BENCHMARK_CASES)}")
        print(f"Mean orchestration latency: {statistics.mean(latencies_ms):.1f} ms")


if __name__ == "__main__":
    asyncio.run(main())
