"""Event, Change-Impact, Plan Patching, and Revalidation services."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.security import validate_prompt_input
from app.db.base import utc_now
from app.db.models import (
    BudgetItem,
    ChecklistTask,
    Event,
    EventPlan,
    EventRequirement,
    PlanVersion,
    RevisionHistory,
    ScheduleItem,
    TaskDependency,
    ValidationResult,
)
from app.schemas.events import EventCreate, EventOut, EventPlanOut, EventUpdate, PlanPatchRequest
from app.validation.engine import ValidationInputEvent, validate_event_plan_deterministically


def _guard_text_fields(values: list[str]) -> None:
    for val in values:
        if not val:
            continue
        res = validate_prompt_input(val)
        if not res.is_safe:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Input rejected by safety policy ({', '.join(res.matched_rules)}).",
            )


async def get_event_owned(
    db: AsyncSession,
    event_id: str,
    owner_id: str,
    with_plan: bool = False,
    with_validation: bool = False,
    with_reviews: bool = False,
) -> Event:
    """Fetch an event enforcing strict tenant/workspace ownership."""
    stmt = select(Event).options(selectinload(Event.requirements)).where(
        Event.id == event_id,
        Event.owner_id == owner_id,
    )
    if with_plan:
        stmt = stmt.options(
            selectinload(Event.plan).selectinload(EventPlan.schedule_items),
            selectinload(Event.plan).selectinload(EventPlan.budget_items),
            selectinload(Event.plan).selectinload(EventPlan.checklist_tasks),
            selectinload(Event.plan).selectinload(EventPlan.task_dependencies),
            selectinload(Event.plan).selectinload(EventPlan.resources),
            selectinload(Event.plan).selectinload(EventPlan.risks),
        )
    if with_validation:
        stmt = stmt.options(selectinload(Event.validation_results))
    if with_reviews:
        stmt = stmt.options(selectinload(Event.agent_reviews))
    event = (await db.execute(stmt)).scalar_one_or_none()
    if event is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Event not found.")
    return event


def serialize_event(event: Event) -> EventOut:
    return EventOut(
        id=event.id,
        name=event.name,
        event_type=event.event_type,
        event_date=event.event_date,
        start_time=event.start_time,
        end_time=event.end_time,
        timezone=event.timezone,
        budget_ceiling=float(event.budget_ceiling),
        currency=event.currency,
        expected_attendance=event.expected_attendance,
        venue_name=event.venue_name,
        venue_location=event.venue_location,
        venue_capacity=event.venue_capacity,
        description=event.description,
        additional_constraints=event.additional_constraints,
        status=event.status,
        workflow_state=event.workflow_state,
        current_version=event.current_version,
        is_demo=event.is_demo,
        created_at=event.created_at,
        updated_at=event.updated_at,
        requirements=list(event.requirements),
    )


def serialize_plan(plan: EventPlan) -> EventPlanOut:
    id_to_code = {t.id: t.task_code for t in plan.checklist_tasks}
    deps_by_task: dict[str, list[str]] = {}
    for dep in plan.task_dependencies:
        dep_code = id_to_code.get(dep.depends_on_task_id)
        if dep_code:
            deps_by_task.setdefault(dep.task_id, []).append(dep_code)

    tasks_out = []
    for t in plan.checklist_tasks:
        tasks_out.append(
            {
                "id": t.id,
                "task_code": t.task_code,
                "title": t.title,
                "description": t.description,
                "priority": t.priority,
                "assigned_role": t.assigned_role,
                "due_offset_hours": t.due_offset_hours,
                "due_date_label": t.due_date_label,
                "acceptance_criteria": t.acceptance_criteria,
                "status": t.status,
                "evidence_status": t.evidence_status,
                "depends_on_codes": sorted(deps_by_task.get(t.id, [])),
            }
        )

    return EventPlanOut(
        id=plan.id,
        event_id=plan.event_id,
        version_number=plan.version_number,
        readiness_status=plan.readiness_status,
        execution_mode=plan.execution_mode,
        summary=plan.summary,
        blueprint_json=plan.blueprint_json,
        contingency_percent=plan.contingency_percent,
        contingency_amount=float(plan.contingency_amount),
        estimated_subtotal=float(plan.estimated_subtotal),
        estimated_total=float(plan.estimated_total),
        remaining_balance=float(plan.remaining_balance),
        validation_stale=plan.validation_stale,
        last_validated_at=plan.last_validated_at,
        schedule_items=sorted(plan.schedule_items, key=lambda s: s.sort_order),
        budget_items=[
            {
                "id": b.id,
                "category": b.category,
                "item_name": b.item_name,
                "quantity": b.quantity,
                "unit": b.unit,
                "unit_cost": float(b.unit_cost),
                "total_cost": float(b.total_cost),
                "is_variable_per_guest": b.is_variable_per_guest,
                "evidence_status": b.evidence_status,
                "notes": b.notes,
            }
            for b in plan.budget_items
        ],
        checklist_tasks=tasks_out,
        resources=list(plan.resources),
        risks=list(plan.risks),
    )


async def create_event(
    db: AsyncSession, owner_id: str, payload: EventCreate, is_demo: bool = False
) -> Event:
    _guard_text_fields(
        [
            payload.name,
            payload.event_type,
            payload.venue_name or "",
            payload.venue_location or "",
            payload.description or "",
            payload.additional_constraints or "",
            *[f"{r.title} {r.description}" for r in payload.requirements],
        ]
    )

    event = Event(
        owner_id=owner_id,
        name=payload.name.strip(),
        event_type=payload.event_type.strip(),
        event_date=payload.event_date,
        start_time=payload.start_time,
        end_time=payload.end_time,
        timezone=payload.timezone,
        budget_ceiling=payload.budget_ceiling,
        currency=payload.currency.upper(),
        expected_attendance=payload.expected_attendance,
        venue_name=payload.venue_name,
        venue_location=payload.venue_location,
        venue_capacity=payload.venue_capacity,
        description=payload.description,
        additional_constraints=payload.additional_constraints,
        status="DRAFT",
        workflow_state="RECEIVED",
        current_version=0,
        is_demo=is_demo,
    )
    db.add(event)
    await db.flush()

    for req in payload.requirements:
        db.add(
            EventRequirement(
                event_id=event.id,
                category=req.category,
                title=req.title,
                description=req.description,
                priority=req.priority.value,
                evidence_status=req.evidence_status.value,
                is_resolved=req.is_resolved,
            )
        )

    await db.commit()
    return await get_event_owned(db, event.id, owner_id)


async def revalidate_event_plan(db: AsyncSession, event: Event) -> EventPlan:
    """Recalculate totals and run deterministic validation against persisted plan state."""
    if event.plan is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No generated plan exists yet for this event.",
        )

    plan = event.plan
    id_to_code = {t.id: t.task_code for t in plan.checklist_tasks}
    deps_by_task: dict[str, list[str]] = {}
    for dep in plan.task_dependencies:
        dep_code = id_to_code.get(dep.depends_on_task_id)
        if dep_code:
            deps_by_task.setdefault(dep.task_id, []).append(dep_code)

    ordered_schedule = sorted(plan.schedule_items, key=lambda s: s.sort_order)
    schedule_dicts = [
        {
            "title": s.title,
            "track": s.track,
            "start_time": s.start_time,
            "end_time": s.end_time,
            "duration_minutes": s.duration_minutes,
        }
        for s in ordered_schedule
    ]
    budget_dicts = [
        {
            "category": b.category,
            "item_name": b.item_name,
            "quantity": b.quantity,
            "unit": b.unit,
            "unit_cost": float(b.unit_cost),
            "total_cost": float(b.total_cost),
            "evidence_status": b.evidence_status,
        }
        for b in plan.budget_items
    ]
    checklist_dicts = [
        {
            "task_code": t.task_code,
            "title": t.title,
            "description": t.description,
            "depends_on": deps_by_task.get(t.id, []),
        }
        for t in plan.checklist_tasks
    ]
    resource_dicts = [
        {
            "resource_name": r.resource_name,
            "category": r.category,
            "required_quantity": r.required_quantity,
            "allocated_quantity": r.allocated_quantity,
        }
        for r in plan.resources
    ]

    val_input = ValidationInputEvent(
        event_id=event.id,
        name=event.name,
        event_type=event.event_type,
        event_date=event.event_date,
        start_time=event.start_time,
        end_time=event.end_time,
        budget_ceiling=Decimal(str(event.budget_ceiling)),
        currency=event.currency,
        expected_attendance=event.expected_attendance,
        venue_capacity=event.venue_capacity,
        unresolved_hard_constraints=[
            r.title
            for r in event.requirements
            if r.priority == "HARD_CONSTRAINT" and not r.is_resolved
        ],
        unresolved_requirements=[
            r.title
            for r in event.requirements
            if r.priority == "UNRESOLVED_REQUIREMENT" or not r.is_resolved
        ],
    )

    output = validate_event_plan_deterministically(
        event=val_input,
        contingency_percent=plan.contingency_percent,
        schedule_items=schedule_dicts,
        budget_items=budget_dicts,
        checklist_tasks=checklist_dicts,
        resources=resource_dicts,
    )

    for idx, s in enumerate(ordered_schedule):
        conflict = output.schedule_conflict_indices.get(idx)
        s.has_conflict = conflict is not None
        s.conflict_note = conflict

    plan.estimated_subtotal = output.estimated_subtotal
    plan.contingency_amount = output.contingency_amount
    plan.estimated_total = output.estimated_total
    plan.remaining_balance = output.remaining_balance
    plan.readiness_status = output.readiness_status.value
    plan.validation_stale = False
    plan.last_validated_at = utc_now()
    event.status = output.readiness_status.value

    await db.execute(delete(ValidationResult).where(ValidationResult.event_id == event.id))
    for check in output.checks:
        db.add(
            ValidationResult(
                event_id=event.id,
                plan_version=plan.version_number,
                check_code=check.check_code,
                category=check.category,
                status=check.status.value,
                is_stale=False,
                message=check.message,
                details_json=check.details,
                validated_at=utc_now(),
            )
        )

    await db.commit()
    refreshed = await get_event_owned(db, event.id, event.owner_id, with_plan=True)
    assert refreshed.plan is not None
    return refreshed.plan


async def update_event_with_impact(
    db: AsyncSession,
    owner_id: str,
    event_id: str,
    payload: EventUpdate,
) -> tuple[Event, list[str]]:
    """Update event constraints, identify impacted components, and mark validation stale."""
    event = await get_event_owned(db, event_id, owner_id, with_plan=True)
    _guard_text_fields(
        [
            payload.name or "",
            payload.event_type or "",
            payload.venue_name or "",
            payload.venue_location or "",
            payload.description or "",
            payload.additional_constraints or "",
        ]
    )

    changed_fields: list[dict[str, Any]] = []
    impacted: set[str] = set()

    field_impact_map = {
        "expected_attendance": ["budget", "resources", "catering", "venue", "validation"],
        "budget_ceiling": ["budget", "validation"],
        "start_time": ["schedule", "validation"],
        "end_time": ["schedule", "validation"],
        "venue_capacity": ["venue", "validation"],
        "venue_name": ["venue"],
        "venue_location": ["venue"],
        "event_date": ["schedule", "checklist"],
        "name": ["overview"],
        "event_type": ["overview"],
        "description": ["overview"],
        "additional_constraints": ["constraints", "validation"],
    }

    updates = payload.model_dump(exclude_unset=True, exclude={"requirements"})
    for field_name, new_val in updates.items():
        old_val = getattr(event, field_name)
        if str(old_val) != str(new_val):
            changed_fields.append(
                {
                    "field": field_name,
                    "previous": float(old_val) if isinstance(old_val, Decimal) else str(old_val),
                    "new": float(new_val) if isinstance(new_val, Decimal) else str(new_val),
                }
            )
            setattr(event, field_name, new_val)
            impacted.update(field_impact_map.get(field_name, ["validation"]))

    if payload.requirements is not None:
        await db.execute(delete(EventRequirement).where(EventRequirement.event_id == event.id))
        for req in payload.requirements:
            db.add(
                EventRequirement(
                    event_id=event.id,
                    category=req.category,
                    title=req.title,
                    description=req.description,
                    priority=req.priority.value,
                    evidence_status=req.evidence_status.value,
                    is_resolved=req.is_resolved,
                )
            )
        changed_fields.append(
            {
                "field": "requirements",
                "previous": len(event.requirements),
                "new": len(payload.requirements),
            }
        )
        impacted.update(["constraints", "validation"])

    if changed_fields and event.plan is not None:
        # Recalculate variable per-guest budget items if attendance changed
        if "expected_attendance" in updates:
            for item in event.plan.budget_items:
                if item.is_variable_per_guest:
                    item.quantity = float(event.expected_attendance)
                    item.total_cost = Decimal(str(item.quantity)) * item.unit_cost
                    item.evidence_status = "SYSTEM_CALCULATED"
            for res in event.plan.resources:
                if any(k in res.resource_name.lower() for k in ("chair", "seat", "meal", "catering")):
                    res.required_quantity = float(event.expected_attendance)

        event.plan.validation_stale = True
        val_rows = (
            await db.execute(select(ValidationResult).where(ValidationResult.event_id == event.id))
        ).scalars().all()
        for row in val_rows:
            row.is_stale = True

        prev_v = event.current_version
        next_v = prev_v + 1
        event.current_version = next_v
        event.plan.version_number = next_v

        db.add(
            PlanVersion(
                event_id=event.id,
                version_number=next_v,
                readiness_status=event.plan.readiness_status,
                snapshot_json={
                    "version": next_v,
                    "readiness_status": event.plan.readiness_status,
                    "validation_stale": True,
                    "changed_fields": changed_fields,
                },
                change_summary="Event requirements updated; validation marked stale pending recheck.",
                created_by="user",
            )
        )
        db.add(
            RevisionHistory(
                event_id=event.id,
                from_version=prev_v,
                to_version=next_v,
                actor="user",
                change_reason="Event requirements modified by user.",
                changed_fields_json=changed_fields,
                impacted_components_json=sorted(impacted),
                triggered_revalidation=False,
            )
        )

    await db.commit()
    updated = await get_event_owned(db, event.id, owner_id, with_plan=True)
    return updated, sorted(impacted)


async def patch_plan_with_impact(
    db: AsyncSession,
    owner_id: str,
    event_id: str,
    payload: PlanPatchRequest,
) -> EventPlan:
    """Apply targeted user edits to schedule, budget, checklist, or contingency with versioning."""
    event = await get_event_owned(db, event_id, owner_id, with_plan=True)
    if event.plan is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Plan not generated yet.")

    plan = event.plan
    changed_fields: list[dict[str, Any]] = []
    impacted: set[str] = set()

    if payload.contingency_percent is not None and payload.contingency_percent != plan.contingency_percent:
        changed_fields.append(
            {
                "field": "contingency_percent",
                "previous": plan.contingency_percent,
                "new": payload.contingency_percent,
            }
        )
        plan.contingency_percent = payload.contingency_percent
        impacted.update(["budget", "validation"])

    sched_by_id = {s.id: s for s in plan.schedule_items}
    for s_upd in payload.schedule_updates:
        row = sched_by_id.get(s_upd.id)
        if row is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Schedule item {s_upd.id} not found.",
            )
        for attr in ("title", "track", "start_time", "end_time", "owner_role"):
            new_val = getattr(s_upd, attr)
            if new_val is not None and new_val != getattr(row, attr):
                changed_fields.append(
                    {"field": f"schedule.{row.title}.{attr}", "previous": getattr(row, attr), "new": new_val}
                )
                setattr(row, attr, new_val)
                impacted.update(["schedule", "validation"])
        # Recompute duration_minutes when start/end changed
        try:
            sh, sm = row.start_time.split(":")
            eh, em = row.end_time.split(":")
            row.duration_minutes = (int(eh) * 60 + int(em)) - (int(sh) * 60 + int(sm))
        except Exception:
            pass

    budget_by_id = {b.id: b for b in plan.budget_items}
    for b_upd in payload.budget_updates:
        row = budget_by_id.get(b_upd.id)
        if row is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Budget item {b_upd.id} not found.",
            )
        if b_upd.item_name is not None and b_upd.item_name != row.item_name:
            changed_fields.append(
                {"field": f"budget.{row.item_name}.item_name", "previous": row.item_name, "new": b_upd.item_name}
            )
            row.item_name = b_upd.item_name
        if b_upd.quantity is not None and b_upd.quantity != row.quantity:
            changed_fields.append(
                {"field": f"budget.{row.item_name}.quantity", "previous": row.quantity, "new": b_upd.quantity}
            )
            row.quantity = b_upd.quantity
            impacted.update(["budget", "catering", "validation"])
        if b_upd.unit_cost is not None and Decimal(str(b_upd.unit_cost)) != row.unit_cost:
            changed_fields.append(
                {
                    "field": f"budget.{row.item_name}.unit_cost",
                    "previous": float(row.unit_cost),
                    "new": b_upd.unit_cost,
                }
            )
            row.unit_cost = Decimal(str(b_upd.unit_cost))
            impacted.update(["budget", "validation"])
        if b_upd.evidence_status is not None and b_upd.evidence_status.value != row.evidence_status:
            changed_fields.append(
                {
                    "field": f"budget.{row.item_name}.evidence_status",
                    "previous": row.evidence_status,
                    "new": b_upd.evidence_status.value,
                }
            )
            row.evidence_status = b_upd.evidence_status.value
            impacted.add("validation")
        row.total_cost = Decimal(str(row.quantity)) * row.unit_cost

    task_by_id = {t.id: t for t in plan.checklist_tasks}
    for t_upd in payload.checklist_updates:
        row = task_by_id.get(t_upd.id)
        if row is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Checklist task {t_upd.id} not found.",
            )
        if t_upd.status is not None and t_upd.status != row.status:
            changed_fields.append(
                {"field": f"checklist.{row.task_code}.status", "previous": row.status, "new": t_upd.status}
            )
            row.status = t_upd.status
            impacted.add("checklist")
        if t_upd.priority is not None and t_upd.priority.value != row.priority:
            changed_fields.append(
                {"field": f"checklist.{row.task_code}.priority", "previous": row.priority, "new": t_upd.priority.value}
            )
            row.priority = t_upd.priority.value
            impacted.add("checklist")
        if t_upd.assigned_role is not None and t_upd.assigned_role != row.assigned_role:
            changed_fields.append(
                {
                    "field": f"checklist.{row.task_code}.assigned_role",
                    "previous": row.assigned_role,
                    "new": t_upd.assigned_role,
                }
            )
            row.assigned_role = t_upd.assigned_role
            impacted.add("checklist")

    if changed_fields:
        prev_v = event.current_version
        next_v = prev_v + 1
        event.current_version = next_v
        plan.version_number = next_v
        plan.validation_stale = True

        db.add(
            RevisionHistory(
                event_id=event.id,
                from_version=prev_v,
                to_version=next_v,
                actor="user",
                change_reason=payload.change_reason,
                changed_fields_json=changed_fields,
                impacted_components_json=sorted(impacted) or ["plan"],
                triggered_revalidation=payload.revalidate_immediately,
            )
        )
        await db.commit()

        if payload.revalidate_immediately:
            event = await get_event_owned(db, event_id, owner_id, with_plan=True)
            plan = await revalidate_event_plan(db, event)

        event = await get_event_owned(db, event_id, owner_id, with_plan=True)
        assert event.plan is not None
        db.add(
            PlanVersion(
                event_id=event.id,
                version_number=event.current_version,
                readiness_status=event.plan.readiness_status,
                snapshot_json={
                    "version": event.current_version,
                    "readiness_status": event.plan.readiness_status,
                    "estimated_total": float(event.plan.estimated_total),
                    "remaining_balance": float(event.plan.remaining_balance),
                    "changed_fields": changed_fields,
                },
                change_summary=payload.change_reason,
                created_by="user",
            )
        )
        await db.commit()

    refreshed = await get_event_owned(db, event_id, owner_id, with_plan=True)
    assert refreshed.plan is not None
    return refreshed.plan
