"""What-If Event Simulator using real deterministic recalculation and validation."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from fastapi import HTTPException, status

from app.db.models import Event
from app.schemas.common import PlanReadinessStatus
from app.schemas.events import (
    SimulationSnapshotMetrics,
    WhatIfSimulationRequest,
    WhatIfSimulationResponse,
)
from app.validation.engine import ValidationInputEvent, validate_event_plan_deterministically


def _to_minutes(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def _minutes_to_hhmm(mins: int) -> str:
    mins = max(0, min(23 * 60 + 59, mins))
    return f"{mins // 60:02d}:{mins % 60:02d}"


def run_what_if_simulation(event: Event, req: WhatIfSimulationRequest) -> WhatIfSimulationResponse:
    """Compute real recalculated budget, resources, schedule, and validation deltas without mutating DB."""
    if event.plan is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Generate an initial event plan before running What-If simulations.",
        )

    plan = event.plan
    base_guests = event.expected_attendance
    sim_guests = req.expected_attendance or base_guests
    sim_budget_ceiling = req.budget_ceiling or Decimal(str(event.budget_ceiling))
    sim_contingency = (
        req.contingency_percent if req.contingency_percent is not None else plan.contingency_percent
    )
    sim_venue_cap = req.venue_capacity if req.venue_capacity is not None else event.venue_capacity

    # Baseline metrics
    base_catering = 0.0
    base_seating = 0.0
    for r in plan.resources:
        if "catering" in r.resource_name.lower() or "meal" in r.resource_name.lower():
            base_catering = max(base_catering, r.allocated_quantity)
        if "seat" in r.resource_name.lower() or "chair" in r.resource_name.lower():
            base_seating = max(base_seating, r.allocated_quantity)

    base_val_rows = event.validation_results
    base_hard_fails = sum(1 for v in base_val_rows if v.status == "HARD_FAIL")
    base_warnings = sum(1 for v in base_val_rows if v.status == "WARNING")

    baseline_metrics = SimulationSnapshotMetrics(
        expected_attendance=base_guests,
        budget_ceiling=float(event.budget_ceiling),
        estimated_subtotal=float(plan.estimated_subtotal),
        contingency_amount=float(plan.contingency_amount),
        estimated_total=float(plan.estimated_total),
        remaining_balance=float(plan.remaining_balance),
        catering_portions=base_catering or float(base_guests),
        seating_allocated=base_seating or float(base_guests),
        readiness_status=PlanReadinessStatus(plan.readiness_status),
        hard_fail_count=base_hard_fails,
        warning_count=base_warnings,
    )

    # Simulated budget recalculation
    sim_budget_dicts: list[dict[str, Any]] = []
    impacted_budget_items: list[dict[str, Any]] = []
    scale_ratio = sim_guests / max(1, base_guests)

    for b in plan.budget_items:
        qty = b.quantity
        unit_cost = float(b.unit_cost)
        is_meal = any(k in (b.category + " " + b.item_name).lower() for k in ("catering", "meal", "food"))

        if is_meal and req.include_meals is False:
            new_qty = 0.0
        elif b.is_variable_per_guest:
            new_qty = round(qty * scale_ratio, 2)
        else:
            new_qty = qty

        new_total = round(new_qty * unit_cost, 2)
        old_total = float(b.total_cost)
        sim_budget_dicts.append(
            {
                "category": b.category,
                "item_name": b.item_name,
                "quantity": new_qty,
                "unit": b.unit,
                "unit_cost": unit_cost,
                "total_cost": new_total,
                "evidence_status": b.evidence_status,
            }
        )
        if abs(new_total - old_total) > 0.01 or abs(new_qty - qty) > 0.01:
            impacted_budget_items.append(
                {
                    "item_name": b.item_name,
                    "baseline_qty": qty,
                    "simulated_qty": new_qty,
                    "baseline_total": old_total,
                    "simulated_total": new_total,
                    "delta": round(new_total - old_total, 2),
                }
            )

    if req.include_live_streaming is True:
        stream_cost = 6500.0 if event.currency.upper() == "INR" else 450.0
        sim_budget_dicts.append(
            {
                "category": "AV & Production",
                "item_name": "Simulated Live-Streaming & Broadcast Rig",
                "quantity": 1.0,
                "unit": "package",
                "unit_cost": stream_cost,
                "total_cost": stream_cost,
                "evidence_status": "SYSTEM_CALCULATED",
            }
        )
        impacted_budget_items.append(
            {
                "item_name": "Simulated Live-Streaming & Broadcast Rig",
                "baseline_qty": 0.0,
                "simulated_qty": 1.0,
                "baseline_total": 0.0,
                "simulated_total": stream_cost,
                "delta": stream_cost,
            }
        )

    # Simulated resources recalculation
    sim_resource_dicts: list[dict[str, Any]] = []
    impacted_resources: list[dict[str, Any]] = []
    sim_catering = 0.0
    sim_seating = 0.0

    for r in plan.resources:
        name_l = r.resource_name.lower()
        new_req = r.required_quantity
        new_alloc = r.allocated_quantity
        if "seat" in name_l or "chair" in name_l:
            new_req = float(sim_guests)
            new_alloc = float(sim_guests)
            sim_seating = new_alloc
        elif "catering" in name_l or "meal" in name_l:
            if req.include_meals is False:
                new_req = 0.0
                new_alloc = 0.0
            else:
                new_req = float(sim_guests)
                new_alloc = float(sim_guests)
            sim_catering = new_alloc
        elif "volunteer" in name_l or "marshal" in name_l or "staff" in name_l:
            new_req = float(max(4, round(sim_guests / 25)))
            new_alloc = new_req

        sim_resource_dicts.append(
            {
                "resource_name": r.resource_name,
                "category": r.category,
                "required_quantity": new_req,
                "allocated_quantity": new_alloc,
            }
        )
        if abs(new_alloc - r.allocated_quantity) > 0.01:
            impacted_resources.append(
                {
                    "resource_name": r.resource_name,
                    "baseline_allocated": r.allocated_quantity,
                    "simulated_allocated": new_alloc,
                    "unit": r.unit,
                    "delta": round(new_alloc - r.allocated_quantity, 2),
                }
            )

    # Schedule duration adjustment if duration_hours overridden
    sim_start = event.start_time or "09:00"
    sim_end = event.end_time or "18:00"
    schedule_impact_notes: list[str] = []
    if req.duration_hours is not None:
        sim_end = _minutes_to_hhmm(_to_minutes(sim_start) + int(req.duration_hours * 60))
        schedule_impact_notes.append(
            f"Event window adjusted to {sim_start}-{sim_end} ({req.duration_hours:.1f}h)."
        )
    if sim_guests > base_guests * 1.25:
        schedule_impact_notes.append(
            f"Attendance +{sim_guests - base_guests} guests increases check-in & catering queue pressure; "
            "extend registration and lunch buffers by 15 minutes."
        )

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

    id_to_code = {t.id: t.task_code for t in plan.checklist_tasks}
    deps_by_task: dict[str, list[str]] = {}
    for dep in plan.task_dependencies:
        dep_code = id_to_code.get(dep.depends_on_task_id)
        if dep_code:
            deps_by_task.setdefault(dep.task_id, []).append(dep_code)

    checklist_dicts = [
        {
            "task_code": t.task_code,
            "title": t.title,
            "description": t.description,
            "depends_on": deps_by_task.get(t.id, []),
        }
        for t in plan.checklist_tasks
    ]

    sim_val_input = ValidationInputEvent(
        event_id=event.id,
        name=event.name,
        event_type=event.event_type,
        event_date=event.event_date,
        start_time=sim_start,
        end_time=sim_end,
        budget_ceiling=sim_budget_ceiling,
        currency=event.currency,
        expected_attendance=sim_guests,
        venue_capacity=sim_venue_cap,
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

    sim_val = validate_event_plan_deterministically(
        event=sim_val_input,
        contingency_percent=sim_contingency,
        schedule_items=schedule_dicts,
        budget_items=sim_budget_dicts,
        checklist_tasks=checklist_dicts,
        resources=sim_resource_dicts,
    )

    simulated_metrics = SimulationSnapshotMetrics(
        expected_attendance=sim_guests,
        budget_ceiling=float(sim_budget_ceiling),
        estimated_subtotal=float(sim_val.estimated_subtotal),
        contingency_amount=float(sim_val.contingency_amount),
        estimated_total=float(sim_val.estimated_total),
        remaining_balance=float(sim_val.remaining_balance),
        catering_portions=sim_catering,
        seating_allocated=sim_seating,
        readiness_status=sim_val.readiness_status,
        hard_fail_count=sim_val.hard_fail_count,
        warning_count=sim_val.warning_count,
    )

    risk_changes: list[str] = []
    if simulated_metrics.readiness_status != baseline_metrics.readiness_status:
        risk_changes.append(
            f"Readiness shifts from {baseline_metrics.readiness_status.value} to {simulated_metrics.readiness_status.value}."
        )
    if simulated_metrics.remaining_balance < 0:
        risk_changes.append(
            f"Budget overrun of {event.currency} {abs(simulated_metrics.remaining_balance):,.2f} blocks execution."
        )
    if sim_venue_cap is not None and sim_guests > sim_venue_cap:
        risk_changes.append(
            f"Attendance ({sim_guests}) exceeds venue capacity ({sim_venue_cap})."
        )
    if not risk_changes:
        risk_changes.append("No new blocking operational risks introduced under simulated inputs.")

    deltas = {
        "attendance_delta": float(sim_guests - base_guests),
        "budget_ceiling_delta": float(sim_budget_ceiling) - float(event.budget_ceiling),
        "subtotal_delta": round(
            simulated_metrics.estimated_subtotal - baseline_metrics.estimated_subtotal, 2
        ),
        "total_cost_delta": round(
            simulated_metrics.estimated_total - baseline_metrics.estimated_total, 2
        ),
        "remaining_balance_delta": round(
            simulated_metrics.remaining_balance - baseline_metrics.remaining_balance, 2
        ),
    }

    return WhatIfSimulationResponse(
        event_id=event.id,
        is_simulation=True,
        baseline=baseline_metrics,
        simulated=simulated_metrics,
        deltas=deltas,
        impacted_budget_items=impacted_budget_items,
        impacted_resources=impacted_resources,
        schedule_impact_notes=schedule_impact_notes,
        risk_changes=risk_changes,
        validation_checks=[
            {
                "check_code": c.check_code,
                "category": c.category,
                "status": c.status.value,
                "message": c.message,
                "details": c.details,
            }
            for c in sim_val.checks
        ],
    )
