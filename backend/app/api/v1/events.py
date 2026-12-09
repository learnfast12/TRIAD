"""Versioned Event Operations REST + SSE endpoints."""

from __future__ import annotations

import asyncio
import json
from datetime import date, timedelta
from decimal import Decimal
from typing import Any, Literal

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    Header,
    HTTPException,
    Query,
    Request,
    Response,
    status,
)
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.agents.orchestrator import run_triad_workflow
from app.agents.stream import event_bus
from app.api.deps import get_current_workspace_user, limiter
from app.core.config import Settings, get_settings
from app.db.models import (
    AgentReview,
    AgentRun,
    Event,
    IdempotencyRecord,
    PlanVersion,
    RevisionHistory,
    User,
    ValidationResult,
)
from app.db.session import get_db_session, get_session_factory
from app.schemas.common import PlanReadinessStatus, WorkflowState
from app.schemas.events import (
    AgentReviewOut,
    AgentRunOut,
    EventCreate,
    EventOut,
    EventPlanOut,
    EventRequirementCreate,
    EventUpdate,
    GeneratePlanRequest,
    GeneratePlanResponse,
    PlanPatchRequest,
    PlanVersionOut,
    RevisionHistoryOut,
    ValidationResultOut,
    ValidationSummaryOut,
    WhatIfSimulationRequest,
    WhatIfSimulationResponse,
)
from app.services.event_service import (
    create_event,
    get_event_owned,
    patch_plan_with_impact,
    revalidate_event_plan,
    serialize_event,
    serialize_plan,
    update_event_with_impact,
)
from app.services.export_service import (
    generate_csv_export,
    generate_json_export,
    generate_pdf_export,
)
from app.services.simulator_service import run_what_if_simulation

router = APIRouter(prefix="/events", tags=["events"])

# Tracks active async/sync generation event_ids to prevent concurrent duplicate LLM runs
_active_generations: set[str] = set()


async def _background_generate(
    event_id: str,
    settings: Settings,
    max_revision_rounds: int | None,
    seed_demo_flaws: bool,
) -> None:
    factory = get_session_factory()
    try:
        async with factory() as db:
            await run_triad_workflow(
                db=db,
                event_id=event_id,
                settings=settings,
                max_revision_rounds=max_revision_rounds,
                seed_demo_flaws=seed_demo_flaws,
            )
    finally:
        _active_generations.discard(event_id)


@router.post("", response_model=EventOut, status_code=status.HTTP_201_CREATED)
@limiter.limit("30/minute")
async def create_event_endpoint(
    request: Request,
    payload: EventCreate,
    user: User = Depends(get_current_workspace_user),
    db: AsyncSession = Depends(get_db_session),
) -> EventOut:
    """Create a new event brief with requirements and constraints."""
    event = await create_event(db, user.id, payload)
    return serialize_event(event)


@router.get("")
async def list_events_endpoint(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_workspace_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    """List events belonging to the authenticated workspace."""
    total_stmt = select(func.count(Event.id)).where(Event.owner_id == user.id)
    total = int((await db.execute(total_stmt)).scalar_one() or 0)

    stmt = (
        select(Event)
        .options(selectinload(Event.requirements))
        .where(Event.owner_id == user.id)
        .order_by(Event.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    items = (await db.execute(stmt)).scalars().all()
    return {
        "items": [serialize_event(ev) for ev in items],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.post("/demo/seed", response_model=EventOut, status_code=status.HTTP_201_CREATED)
async def seed_demo_event_endpoint(
    user: User = Depends(get_current_workspace_user),
    db: AsyncSession = Depends(get_db_session),
) -> EventOut:
    """Create the repeatable College Technical Summit demo scenario (200 guests, INR 75,000)."""
    demo_payload = EventCreate(
        name="College Technical Summit 2026",
        event_type="Technical Conference & Workshop Summit",
        event_date=date.today() + timedelta(days=30),
        start_time="09:00",
        end_time="17:30",
        timezone="Asia/Kolkata",
        budget_ceiling=Decimal("75000.00"),
        currency="INR",
        expected_attendance=200,
        venue_name="Main Academic Auditorium & Block B",
        venue_location="Engineering Campus",
        venue_capacity=240,
        description=(
            "Full-day student & industry technical summit featuring an opening keynote, "
            "cloud/AI hands-on workshop, networking lunch, and project expo."
        ),
        additional_constraints=(
            "Must include lunch and two tea breaks for all 200 attendees, printed badges, "
            "stage PA + projector rig, and minimum 10% contingency reserve."
        ),
        requirements=[
            EventRequirementCreate(
                category="catering",
                title="Lunch & two tea breaks for 200 attendees",
                description="Vegetarian and allergen-labeled lunch boxes plus morning/afternoon coffee.",
                priority="HARD_CONSTRAINT",  # type: ignore[arg-type]
                evidence_status="USER_PROVIDED",  # type: ignore[arg-type]
                is_resolved=True,
            ),
            EventRequirementCreate(
                category="av",
                title="Auditorium PA, 2 wireless mics & HD projection",
                description="Technical rehearsal required before doors open.",
                priority="HARD_CONSTRAINT",  # type: ignore[arg-type]
                evidence_status="USER_PROVIDED",  # type: ignore[arg-type]
                is_resolved=True,
            ),
            EventRequirementCreate(
                category="streaming",
                title="Optional session recording for student club archive",
                description="Nice-to-have if budget allows.",
                priority="SOFT_PREFERENCE",  # type: ignore[arg-type]
                evidence_status="USER_PROVIDED",  # type: ignore[arg-type]
                is_resolved=True,
            ),
        ],
    )
    event = await create_event(db, user.id, demo_payload, is_demo=True)
    return serialize_event(event)


@router.get("/{event_id}", response_model=EventOut)
async def get_event_endpoint(
    event_id: str,
    user: User = Depends(get_current_workspace_user),
    db: AsyncSession = Depends(get_db_session),
) -> EventOut:
    event = await get_event_owned(db, event_id, user.id)
    return serialize_event(event)


@router.patch("/{event_id}")
async def update_event_endpoint(
    event_id: str,
    payload: EventUpdate,
    user: User = Depends(get_current_workspace_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    """Update event requirements with Change Impact Intelligence and stale-validation marking."""
    updated, impacted = await update_event_with_impact(db, user.id, event_id, payload)
    return {
        "event": serialize_event(updated),
        "impacted_components": impacted,
        "validation_stale": updated.plan.validation_stale if updated.plan else False,
    }


@router.delete("/{event_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_event_endpoint(
    event_id: str,
    user: User = Depends(get_current_workspace_user),
    db: AsyncSession = Depends(get_db_session),
) -> Response:
    event = await get_event_owned(db, event_id, user.id)
    await db.delete(event)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{event_id}/plan", response_model=EventPlanOut)
async def get_event_plan_endpoint(
    event_id: str,
    user: User = Depends(get_current_workspace_user),
    db: AsyncSession = Depends(get_db_session),
) -> EventPlanOut:
    event = await get_event_owned(db, event_id, user.id, with_plan=True)
    if event.plan is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No plan has been generated for this event yet.",
        )
    return serialize_plan(event.plan)


@router.post("/{event_id}/plan/generate", response_model=GeneratePlanResponse)
@limiter.limit("15/minute")
async def generate_event_plan_endpoint(
    request: Request,
    event_id: str,
    background_tasks: BackgroundTasks,
    payload: GeneratePlanRequest = GeneratePlanRequest(),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    user: User = Depends(get_current_workspace_user),
    db: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> GeneratePlanResponse:
    """Trigger the bounded Mastermind -> Workhorse -> Validator -> Devil's Advocate workflow."""
    event = await get_event_owned(db, event_id, user.id)

    if idempotency_key:
        existing_idem = (
            await db.execute(
                select(IdempotencyRecord).where(
                    IdempotencyRecord.idempotency_key == idempotency_key,
                    IdempotencyRecord.event_id == event_id,
                )
            )
        ).scalar_one_or_none()
        if existing_idem is not None:
            return GeneratePlanResponse(**existing_idem.response_body_json)

    if event.id in _active_generations:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A plan generation run is already in progress for this event.",
        )

    _active_generations.add(event.id)
    if payload.run_async:
        event.workflow_state = WorkflowState.RECEIVED.value
        event.status = "PLANNING"
        await db.commit()
        background_tasks.add_task(
            _background_generate,
            event.id,
            settings,
            payload.max_revision_rounds,
            payload.seed_demo_flaws,
        )
        return GeneratePlanResponse(
            event_id=event.id,
            correlation_id="pending",
            workflow_state=WorkflowState.RECEIVED,
            readiness_status=None,
            execution_mode=settings.effective_execution_mode,  # type: ignore[arg-type]
            cycles_executed=0,
            message="Multi-agent workflow started in background; subscribe to stream or poll agent-runs.",
        )

    try:
        res = await run_triad_workflow(
            db=db,
            event_id=event.id,
            settings=settings,
            max_revision_rounds=payload.max_revision_rounds,
            seed_demo_flaws=payload.seed_demo_flaws,
        )
    finally:
        _active_generations.discard(event.id)

    response_model = GeneratePlanResponse(
        event_id=res.event_id,
        correlation_id=res.correlation_id,
        workflow_state=res.workflow_state,
        readiness_status=res.readiness_status,
        execution_mode=res.execution_mode,
        cycles_executed=res.cycles_executed,
        message=res.message,
    )

    if idempotency_key:
        db.add(
            IdempotencyRecord(
                idempotency_key=idempotency_key,
                event_id=event.id,
                endpoint="plan/generate",
                response_status=200,
                response_body_json=response_model.model_dump(mode="json"),
            )
        )
        await db.commit()

    return response_model


@router.patch("/{event_id}/plan", response_model=EventPlanOut)
async def patch_event_plan_endpoint(
    event_id: str,
    payload: PlanPatchRequest,
    user: User = Depends(get_current_workspace_user),
    db: AsyncSession = Depends(get_db_session),
) -> EventPlanOut:
    """Apply user edits to schedule, budget, checklist, or contingency with version tracking."""
    plan = await patch_plan_with_impact(db, user.id, event_id, payload)
    return serialize_plan(plan)


@router.post("/{event_id}/revalidate", response_model=EventPlanOut)
async def revalidate_event_plan_endpoint(
    event_id: str,
    user: User = Depends(get_current_workspace_user),
    db: AsyncSession = Depends(get_db_session),
) -> EventPlanOut:
    """Re-run deterministic validation on the current plan and clear stale markers."""
    event = await get_event_owned(db, event_id, user.id, with_plan=True)
    plan = await revalidate_event_plan(db, event)
    return serialize_plan(plan)


@router.get("/{event_id}/agent-runs", response_model=list[AgentRunOut])
async def get_agent_runs_endpoint(
    event_id: str,
    user: User = Depends(get_current_workspace_user),
    db: AsyncSession = Depends(get_db_session),
) -> list[AgentRunOut]:
    """Return actual persisted agent execution telemetry for this event."""
    await get_event_owned(db, event_id, user.id)
    stmt = (
        select(AgentRun)
        .where(AgentRun.event_id == event_id)
        .order_by(AgentRun.started_at.asc())
    )
    runs = (await db.execute(stmt)).scalars().all()
    return list(runs)


@router.get("/{event_id}/stream")
async def stream_agent_activity_endpoint(
    event_id: str,
    request: Request,
    user: User = Depends(get_current_workspace_user),
    db: AsyncSession = Depends(get_db_session),
) -> StreamingResponse:
    """Server-Sent Events stream emitting genuine workflow transitions and agent runs."""
    event = await get_event_owned(db, event_id, user.id)

    async def event_generator():
        queue = event_bus.subscribe(event.id)
        try:
            initial = {
                "type": "snapshot",
                "event_id": event.id,
                "payload": {
                    "workflow_state": event.workflow_state,
                    "status": event.status,
                    "current_version": event.current_version,
                },
            }
            yield f"data: {json.dumps(initial)}\n\n"
            while True:
                if await request.is_disconnected():
                    break
                try:
                    msg = await asyncio.wait_for(queue.get(), timeout=15.0)
                    yield f"data: {json.dumps(msg)}\n\n"
                except TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            event_bus.unsubscribe(event.id, queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive"},
    )


@router.get("/{event_id}/validation", response_model=ValidationSummaryOut)
async def get_validation_endpoint(
    event_id: str,
    user: User = Depends(get_current_workspace_user),
    db: AsyncSession = Depends(get_db_session),
) -> ValidationSummaryOut:
    """Return deterministic validation results and Devil's Advocate findings."""
    event = await get_event_owned(db, event_id, user.id, with_plan=True)

    checks = (
        await db.execute(
            select(ValidationResult)
            .where(ValidationResult.event_id == event.id)
            .order_by(ValidationResult.status.asc(), ValidationResult.check_code.asc())
        )
    ).scalars().all()

    reviews = (
        await db.execute(
            select(AgentReview)
            .where(AgentReview.event_id == event.id)
            .order_by(AgentReview.cycle_number.desc(), AgentReview.created_at.asc())
        )
    ).scalars().all()

    unverified: list[str] = []
    if event.plan:
        for b in event.plan.budget_items:
            if b.evidence_status in {"AI_ESTIMATED", "UNVERIFIED", "REQUIRES_CONFIRMATION"}:
                unverified.append(f"{b.item_name} ({b.evidence_status})")
    if event.venue_capacity is None:
        unverified.append("Venue capacity not confirmed")

    readiness = (
        PlanReadinessStatus(event.plan.readiness_status)
        if event.plan
        else PlanReadinessStatus.BLOCKED
    )
    return ValidationSummaryOut(
        event_id=event.id,
        plan_version=event.plan.version_number if event.plan else None,
        readiness_status=readiness,
        is_stale=event.plan.validation_stale if event.plan else False,
        validated_at=event.plan.last_validated_at if event.plan else None,
        passed_count=sum(1 for c in checks if c.status == "PASS"),
        warning_count=sum(1 for c in checks if c.status == "WARNING"),
        hard_fail_count=sum(1 for c in checks if c.status == "HARD_FAIL"),
        unverified_assumptions=unverified,
        checks=[ValidationResultOut.model_validate(c) for c in checks],
        reviews=[AgentReviewOut.model_validate(r) for r in reviews],
    )


@router.post("/{event_id}/simulate", response_model=WhatIfSimulationResponse)
async def simulate_event_endpoint(
    event_id: str,
    payload: WhatIfSimulationRequest,
    user: User = Depends(get_current_workspace_user),
    db: AsyncSession = Depends(get_db_session),
) -> WhatIfSimulationResponse:
    """Run a non-destructive What-If simulation using actual recalculation and validation logic."""
    event = await get_event_owned(
        db, event_id, user.id, with_plan=True, with_validation=True
    )
    return run_what_if_simulation(event, payload)


@router.get("/{event_id}/versions", response_model=list[PlanVersionOut])
async def get_versions_endpoint(
    event_id: str,
    user: User = Depends(get_current_workspace_user),
    db: AsyncSession = Depends(get_db_session),
) -> list[PlanVersionOut]:
    await get_event_owned(db, event_id, user.id)
    versions = (
        await db.execute(
            select(PlanVersion)
            .where(PlanVersion.event_id == event_id)
            .order_by(PlanVersion.version_number.desc())
        )
    ).scalars().all()
    return list(versions)


@router.get("/{event_id}/revisions", response_model=list[RevisionHistoryOut])
async def get_revisions_endpoint(
    event_id: str,
    user: User = Depends(get_current_workspace_user),
    db: AsyncSession = Depends(get_db_session),
) -> list[RevisionHistoryOut]:
    await get_event_owned(db, event_id, user.id)
    revs = (
        await db.execute(
            select(RevisionHistory)
            .where(RevisionHistory.event_id == event_id)
            .order_by(RevisionHistory.created_at.desc())
        )
    ).scalars().all()
    return list(revs)


@router.get("/{event_id}/export")
async def export_event_pack_endpoint(
    event_id: str,
    format: Literal["pdf", "csv", "json"] = Query(default="pdf"),
    user: User = Depends(get_current_workspace_user),
    db: AsyncSession = Depends(get_db_session),
) -> Response:
    """Export the full Event Execution Pack in PDF, CSV, or JSON."""
    event = await get_event_owned(
        db, event_id, user.id, with_plan=True, with_validation=True, with_reviews=True
    )

    safe_slug = "".join(c if c.isalnum() or c in "-_" else "_" for c in event.name.lower())[:40]
    if format == "csv":
        content = generate_csv_export(event)
        return Response(
            content=content,
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{safe_slug}_execution_pack.csv"'},
        )
    if format == "json":
        payload = generate_json_export(event)
        return Response(
            content=json.dumps(payload, indent=2),
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="{safe_slug}_execution_pack.json"'},
        )

    pdf_bytes = generate_pdf_export(event)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{safe_slug}_execution_pack.pdf"'},
    )
