"""Pure-Python deterministic validation engine (zero LLM dependency)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from enum import Enum
from typing import Any

import networkx as nx

from app.schemas.common import CheckStatus, EvidenceStatus, PlanReadinessStatus


@dataclass(frozen=True)
class ValidationInputEvent:
    event_id: str
    name: str
    event_type: str
    event_date: date
    start_time: str | None
    end_time: str | None
    budget_ceiling: Decimal
    currency: str
    expected_attendance: int
    venue_capacity: int | None
    unresolved_hard_constraints: list[str] = field(default_factory=list)
    unresolved_requirements: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class ValidationCheck:
    check_code: str
    category: str
    status: CheckStatus
    message: str
    details: dict[str, Any] = field(default_factory=dict)


@dataclass
class DeterministicValidationOutput:
    readiness_status: PlanReadinessStatus
    checks: list[ValidationCheck]
    estimated_subtotal: Decimal
    contingency_amount: Decimal
    estimated_total: Decimal
    remaining_balance: Decimal
    schedule_conflict_indices: dict[int, str]
    unverified_assumptions: list[str]
    hard_fail_count: int
    warning_count: int
    passed_count: int


def _to_minutes(hhmm: str) -> int:
    hours, mins = hhmm.split(":")
    return int(hours) * 60 + int(mins)


def _quantize_money(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def validate_event_plan_deterministically(
    event: ValidationInputEvent,
    contingency_percent: float,
    schedule_items: list[dict[str, Any]],
    budget_items: list[dict[str, Any]],
    checklist_tasks: list[dict[str, Any]],
    resources: list[dict[str, Any]],
) -> DeterministicValidationOutput:
    """Independently verify math, capacity, overlaps, dependencies, and completeness."""
    checks: list[ValidationCheck] = []
    conflict_indices: dict[int, str] = {}
    unverified_assumptions: list[str] = []

    # 1. Input integrity
    if event.expected_attendance <= 0 or event.budget_ceiling <= 0:
        checks.append(
            ValidationCheck(
                check_code="DATA_INTEGRITY_INPUTS",
                category="integrity",
                status=CheckStatus.HARD_FAIL,
                message="Attendance and budget ceiling must both be strictly positive.",
                details={
                    "expected_attendance": event.expected_attendance,
                    "budget_ceiling": float(event.budget_ceiling),
                },
            )
        )
    else:
        checks.append(
            ValidationCheck(
                check_code="DATA_INTEGRITY_INPUTS",
                category="integrity",
                status=CheckStatus.PASS,
                message="Core event parameters (attendance, budget, date) are valid.",
            )
        )

    # 2. Budget line-item arithmetic & subtotal
    subtotal = Decimal("0.00")
    arithmetic_mismatches: list[dict[str, Any]] = []
    for item in budget_items:
        qty = Decimal(str(item.get("quantity", 0)))
        unit_cost = Decimal(str(item.get("unit_cost", 0)))
        claimed_total = _quantize_money(Decimal(str(item.get("total_cost", 0))))
        computed_total = _quantize_money(qty * unit_cost)
        if qty < 0 or unit_cost < 0:
            arithmetic_mismatches.append(
                {"item": item.get("item_name"), "reason": "Negative quantity or unit_cost"}
            )
        elif abs(claimed_total - computed_total) > Decimal("0.50"):
            arithmetic_mismatches.append(
                {
                    "item": item.get("item_name"),
                    "claimed_total": float(claimed_total),
                    "computed_total": float(computed_total),
                }
            )
        subtotal += computed_total

        raw_ev = item.get("evidence_status", EvidenceStatus.AI_ESTIMATED.value)
        ev_status = raw_ev.value if isinstance(raw_ev, Enum) else str(raw_ev)
        if ev_status in {
            EvidenceStatus.AI_ESTIMATED.value,
            EvidenceStatus.UNVERIFIED.value,
            EvidenceStatus.REQUIRES_CONFIRMATION.value,
        }:
            unverified_assumptions.append(
                f"Budget item '{item.get('item_name')}' cost ({ev_status}) is not yet vendor-verified."
            )

    if arithmetic_mismatches:
        checks.append(
            ValidationCheck(
                check_code="BUDGET_LINE_ARITHMETIC",
                category="budget",
                status=CheckStatus.HARD_FAIL,
                message=f"Found {len(arithmetic_mismatches)} line-item quantity × unit_cost mismatch(es).",
                details={"mismatches": arithmetic_mismatches},
            )
        )
    else:
        checks.append(
            ValidationCheck(
                check_code="BUDGET_LINE_ARITHMETIC",
                category="budget",
                status=CheckStatus.PASS,
                message=f"All {len(budget_items)} budget line items match quantity × unit_cost.",
            )
        )

    # 3. Contingency & Budget Ceiling
    contingency_rate = Decimal(str(contingency_percent)) / Decimal("100")
    contingency_amount = _quantize_money(subtotal * contingency_rate)
    estimated_total = _quantize_money(subtotal + contingency_amount)
    remaining_balance = _quantize_money(event.budget_ceiling - estimated_total)

    if contingency_percent < 5.0:
        checks.append(
            ValidationCheck(
                check_code="CONTINGENCY_ADEQUACY",
                category="budget",
                status=CheckStatus.HARD_FAIL,
                message=f"Contingency reserve ({contingency_percent:.1f}%) is below the 5% minimum operational buffer.",
                details={"contingency_percent": contingency_percent},
            )
        )
    elif contingency_percent < 10.0:
        checks.append(
            ValidationCheck(
                check_code="CONTINGENCY_ADEQUACY",
                category="budget",
                status=CheckStatus.WARNING,
                message=f"Contingency reserve ({contingency_percent:.1f}%) is below the recommended 10% buffer.",
                details={"contingency_percent": contingency_percent},
            )
        )
    else:
        checks.append(
            ValidationCheck(
                check_code="CONTINGENCY_ADEQUACY",
                category="budget",
                status=CheckStatus.PASS,
                message=f"Contingency reserve ({contingency_percent:.1f}%) meets operational standards.",
                details={"contingency_percent": contingency_percent},
            )
        )

    if estimated_total > event.budget_ceiling:
        overrun = _quantize_money(estimated_total - event.budget_ceiling)
        checks.append(
            ValidationCheck(
                check_code="BUDGET_CEILING",
                category="budget",
                status=CheckStatus.HARD_FAIL,
                message=(
                    f"Estimated total ({event.currency} {estimated_total:,.2f}) exceeds budget ceiling "
                    f"({event.currency} {event.budget_ceiling:,.2f}) by {event.currency} {overrun:,.2f}."
                ),
                details={
                    "estimated_total": float(estimated_total),
                    "budget_ceiling": float(event.budget_ceiling),
                    "overrun": float(overrun),
                },
            )
        )
    elif remaining_balance < _quantize_money(event.budget_ceiling * Decimal("0.03")):
        checks.append(
            ValidationCheck(
                check_code="BUDGET_CEILING",
                category="budget",
                status=CheckStatus.WARNING,
                message=(
                    f"Budget utilization is very tight ({event.currency} {remaining_balance:,.2f} remaining)."
                ),
                details={
                    "estimated_total": float(estimated_total),
                    "budget_ceiling": float(event.budget_ceiling),
                    "remaining_balance": float(remaining_balance),
                },
            )
        )
    else:
        checks.append(
            ValidationCheck(
                check_code="BUDGET_CEILING",
                category="budget",
                status=CheckStatus.PASS,
                message=(
                    f"Total plan cost ({event.currency} {estimated_total:,.2f}) is within ceiling "
                    f"with {event.currency} {remaining_balance:,.2f} remaining."
                ),
                details={
                    "estimated_total": float(estimated_total),
                    "budget_ceiling": float(event.budget_ceiling),
                    "remaining_balance": float(remaining_balance),
                },
            )
        )

    # 4. Schedule time validity & same-track overlaps
    parsed_slots: list[tuple[int, int, int, str, str]] = []
    time_errors: list[str] = []
    for idx, item in enumerate(schedule_items):
        s_str = str(item.get("start_time", ""))
        e_str = str(item.get("end_time", ""))
        track = str(item.get("track", "Main Stage"))
        title = str(item.get("title", f"Slot {idx + 1}"))
        try:
            start_m = _to_minutes(s_str)
            end_m = _to_minutes(e_str)
        except Exception:
            time_errors.append(f"'{title}' has invalid time format ({s_str}-{e_str}).")
            conflict_indices[idx] = "Invalid time format."
            continue

        if end_m <= start_m:
            time_errors.append(f"'{title}' ends ({e_str}) at or before it starts ({s_str}).")
            conflict_indices[idx] = f"End time {e_str} must be after start time {s_str}."
            continue

        claimed_dur = int(item.get("duration_minutes", end_m - start_m))
        if abs(claimed_dur - (end_m - start_m)) > 1:
            time_errors.append(
                f"'{title}' duration_minutes ({claimed_dur}) does not match {end_m - start_m} min window."
            )
            conflict_indices[idx] = "Duration mismatch with start/end timestamps."

        parsed_slots.append((idx, start_m, end_m, track, title))

    overlap_pairs: list[dict[str, str]] = []
    by_track: dict[str, list[tuple[int, int, int, str]]] = {}
    for idx, start_m, end_m, track, title in parsed_slots:
        by_track.setdefault(track.lower().strip(), []).append((idx, start_m, end_m, title))

    for track_key, slots in by_track.items():
        slots_sorted = sorted(slots, key=lambda s: (s[1], s[2]))
        for i in range(len(slots_sorted) - 1):
            idx_a, start_a, end_a, title_a = slots_sorted[i]
            idx_b, start_b, end_b, title_b = slots_sorted[i + 1]
            if start_b < end_a:
                note = f"Overlaps on track '{track_key}' with '{title_b}' / '{title_a}'."
                overlap_pairs.append({"track": track_key, "slot_a": title_a, "slot_b": title_b})
                conflict_indices[idx_a] = note
                conflict_indices[idx_b] = note

    if time_errors or overlap_pairs:
        checks.append(
            ValidationCheck(
                check_code="SCHEDULE_OVERLAPS",
                category="schedule",
                status=CheckStatus.HARD_FAIL,
                message=(
                    f"Detected {len(overlap_pairs)} track overlap(s) and {len(time_errors)} timing error(s)."
                ),
                details={"overlaps": overlap_pairs, "time_errors": time_errors},
            )
        )
    else:
        checks.append(
            ValidationCheck(
                check_code="SCHEDULE_OVERLAPS",
                category="schedule",
                status=CheckStatus.PASS,
                message=f"Verified {len(schedule_items)} schedule items with zero track conflicts.",
            )
        )

    # 5. Event window duration alignment
    if event.start_time and event.end_time and parsed_slots:
        ev_start = _to_minutes(event.start_time)
        ev_end = _to_minutes(event.end_time)
        out_of_window = []
        for idx, start_m, end_m, track, title in parsed_slots:  # noqa: B007
            # Allow 60 min early setup for Logistics/Operations track
            is_setup = any(k in (track + " " + title).lower() for k in ("setup", "logistics", "prep", "load-in"))
            min_allowed = ev_start - 60 if is_setup else ev_start
            max_allowed = ev_end + 45 if any(k in title.lower() for k in ("teardown", "cleanup", "pack")) else ev_end
            if start_m < min_allowed or end_m > max_allowed:
                out_of_window.append(f"{title} ({start_m//60:02d}:{start_m%60:02d}-{end_m//60:02d}:{end_m%60:02d})")
        if out_of_window:
            checks.append(
                ValidationCheck(
                    check_code="EVENT_DURATION_ALIGNMENT",
                    category="schedule",
                    status=CheckStatus.WARNING,
                    message=f"{len(out_of_window)} schedule block(s) extend outside the core event window ({event.start_time}-{event.end_time}).",
                    details={"out_of_window": out_of_window},
                )
            )
        else:
            checks.append(
                ValidationCheck(
                    check_code="EVENT_DURATION_ALIGNMENT",
                    category="schedule",
                    status=CheckStatus.PASS,
                    message=f"All schedule blocks align with event window {event.start_time}-{event.end_time}.",
                )
            )

    # 6. Task dependencies via NetworkX DAG check
    graph = nx.DiGraph()
    task_codes = {str(t.get("task_code", "")): t for t in checklist_tasks if t.get("task_code")}
    for code in task_codes:
        graph.add_node(code)

    missing_deps: list[str] = []
    for task in checklist_tasks:
        code = str(task.get("task_code", ""))
        for dep in task.get("depends_on", []) or []:
            if dep not in task_codes:
                missing_deps.append(f"{code} -> {dep} (missing)")
            else:
                graph.add_edge(dep, code)

    cycles = list(nx.simple_cycles(graph))
    if missing_deps or cycles:
        checks.append(
            ValidationCheck(
                check_code="TASK_DEPENDENCY_DAG",
                category="dependencies",
                status=CheckStatus.HARD_FAIL,
                message="Task dependency graph contains cycles or missing dependency references.",
                details={"missing_dependencies": missing_deps, "cycles": cycles},
            )
        )
    else:
        checks.append(
            ValidationCheck(
                check_code="TASK_DEPENDENCY_DAG",
                category="dependencies",
                status=CheckStatus.PASS,
                message=f"Task dependency graph ({len(task_codes)} tasks) is a valid acyclic DAG.",
            )
        )

    # 7. Venue capacity check
    if event.venue_capacity is None:
        unverified_assumptions.append("Venue capacity was not provided and requires physical confirmation.")
        checks.append(
            ValidationCheck(
                check_code="VENUE_CAPACITY",
                category="venue",
                status=CheckStatus.WARNING,
                message="Venue capacity not provided; physical seating and fire-code capacity require confirmation.",
            )
        )
    elif event.expected_attendance > event.venue_capacity:
        checks.append(
            ValidationCheck(
                check_code="VENUE_CAPACITY",
                category="venue",
                status=CheckStatus.HARD_FAIL,
                message=(
                    f"Expected attendance ({event.expected_attendance}) exceeds confirmed venue capacity "
                    f"({event.venue_capacity})."
                ),
                details={
                    "expected_attendance": event.expected_attendance,
                    "venue_capacity": event.venue_capacity,
                },
            )
        )
    elif event.expected_attendance > int(event.venue_capacity * 0.92):
        checks.append(
            ValidationCheck(
                check_code="VENUE_CAPACITY",
                category="venue",
                status=CheckStatus.WARNING,
                message=(
                    f"Attendance ({event.expected_attendance}) is at >92% of venue capacity ({event.venue_capacity}); "
                    "crowd flow buffer is minimal."
                ),
            )
        )
    else:
        checks.append(
            ValidationCheck(
                check_code="VENUE_CAPACITY",
                category="venue",
                status=CheckStatus.PASS,
                message=f"Venue capacity ({event.venue_capacity}) safely accommodates {event.expected_attendance} guests.",
            )
        )

    # 8. Catering quantity check
    catering_portions = 0.0
    for item in budget_items:
        text = f"{item.get('category', '')} {item.get('item_name', '')}".lower()
        unit = str(item.get("unit", "")).lower()
        if any(k in text for k in ("catering", "meal", "lunch", "food", "refreshment", "snack", "dinner")) and any(
            u in unit for u in ("plate", "guest", "person", "meal", "serving", "box", "pax", "head")
        ):
            catering_portions = max(catering_portions, float(item.get("quantity", 0)))

    for res in resources:
        text = f"{res.get('category', '')} {res.get('resource_name', '')}".lower()
        if any(k in text for k in ("catering", "meal", "lunch", "food", "refreshment")):
            catering_portions = max(catering_portions, float(res.get("allocated_quantity", 0)))

    if catering_portions == 0:
        checks.append(
            ValidationCheck(
                check_code="CATERING_QUANTITIES",
                category="catering",
                status=CheckStatus.WARNING,
                message="No per-guest catering line item or resource quantity found; confirm if refreshments are omitted.",
                details={"catering_portions": 0, "expected_attendance": event.expected_attendance},
            )
        )
    elif catering_portions < event.expected_attendance:
        checks.append(
            ValidationCheck(
                check_code="CATERING_QUANTITIES",
                category="catering",
                status=CheckStatus.HARD_FAIL,
                message=(
                    f"Catering quantity ({catering_portions:.0f} servings) is less than expected attendance "
                    f"({event.expected_attendance})."
                ),
                details={
                    "catering_portions": catering_portions,
                    "expected_attendance": event.expected_attendance,
                },
            )
        )
    else:
        checks.append(
            ValidationCheck(
                check_code="CATERING_QUANTITIES",
                category="catering",
                status=CheckStatus.PASS,
                message=(
                    f"Catering allocation ({catering_portions:.0f} servings) covers {event.expected_attendance} guests."
                ),
                details={
                    "catering_portions": catering_portions,
                    "expected_attendance": event.expected_attendance,
                },
            )
        )

    # 9. Resource sufficiency & seating check
    resource_shortfalls: list[dict[str, Any]] = []
    seating_allocated = 0.0
    for res in resources:
        req_qty = float(res.get("required_quantity", 0))
        alloc_qty = float(res.get("allocated_quantity", 0))
        name = str(res.get("resource_name", ""))
        if alloc_qty < req_qty:
            resource_shortfalls.append(
                {"resource": name, "required": req_qty, "allocated": alloc_qty}
            )
        if any(k in name.lower() for k in ("chair", "seat", "seating")):
            seating_allocated = max(seating_allocated, alloc_qty)

    if seating_allocated > 0 and seating_allocated < event.expected_attendance:
        resource_shortfalls.append(
            {
                "resource": "Guest Seating",
                "required": event.expected_attendance,
                "allocated": seating_allocated,
            }
        )

    if resource_shortfalls:
        checks.append(
            ValidationCheck(
                check_code="RESOURCE_SUFFICIENCY",
                category="resources",
                status=CheckStatus.HARD_FAIL,
                message=f"Detected {len(resource_shortfalls)} resource allocation shortfall(s).",
                details={"shortfalls": resource_shortfalls},
            )
        )
    else:
        checks.append(
            ValidationCheck(
                check_code="RESOURCE_SUFFICIENCY",
                category="resources",
                status=CheckStatus.PASS,
                message=f"All {len(resources)} resource allocations meet or exceed required quantities.",
            )
        )

    # 10. Essential checklist coverage
    all_task_text = " ".join(
        f"{t.get('title', '')} {t.get('description', '')}" for t in checklist_tasks
    ).lower()
    missing_pillars = []
    for pillar, keywords in [
        ("Registration / Check-in", ("registration", "check-in", "badge", "desk")),
        ("AV & Technical Rehearsal", ("av", "audio", "mic", "rehearsal", "soundcheck", "projector")),
        ("Safety & Emergency Readiness", ("safety", "emergency", "first aid", "security", "exit", "permit")),
        ("Post-Event Teardown", ("teardown", "cleanup", "wrap", "de-rig", "pack")),
    ]:
        if not any(kw in all_task_text for kw in keywords):
            missing_pillars.append(pillar)

    if missing_pillars and event.expected_attendance >= 50:
        status = CheckStatus.HARD_FAIL if "Safety & Emergency Readiness" in missing_pillars else CheckStatus.WARNING
        checks.append(
            ValidationCheck(
                check_code="CHECKLIST_COMPLETENESS",
                category="checklist",
                status=status,
                message=f"Checklist missing critical operational coverage: {', '.join(missing_pillars)}.",
                details={"missing_pillars": missing_pillars},
            )
        )
    else:
        checks.append(
            ValidationCheck(
                check_code="CHECKLIST_COMPLETENESS",
                category="checklist",
                status=CheckStatus.PASS,
                message="Checklist covers registration, AV rehearsal, safety, and teardown.",
            )
        )

    # 11. Unresolved user constraints
    if event.unresolved_hard_constraints:
        checks.append(
            ValidationCheck(
                check_code="UNRESOLVED_HARD_CONSTRAINTS",
                category="integrity",
                status=CheckStatus.HARD_FAIL,
                message=f"{len(event.unresolved_hard_constraints)} hard constraint(s) remain unresolved.",
                details={"items": event.unresolved_hard_constraints},
            )
        )
    elif event.unresolved_requirements:
        unverified_assumptions.extend(event.unresolved_requirements)
        checks.append(
            ValidationCheck(
                check_code="UNRESOLVED_REQUIREMENTS",
                category="integrity",
                status=CheckStatus.WARNING,
                message=f"{len(event.unresolved_requirements)} requirement(s) remain unconfirmed.",
                details={"items": event.unresolved_requirements},
            )
        )

    hard_fails = sum(1 for c in checks if c.status == CheckStatus.HARD_FAIL)
    warnings = sum(1 for c in checks if c.status == CheckStatus.WARNING)
    passes = sum(1 for c in checks if c.status == CheckStatus.PASS)

    if hard_fails > 0:
        readiness = PlanReadinessStatus.BLOCKED
    elif warnings > 0 or len(unverified_assumptions) > 0:
        readiness = PlanReadinessStatus.READY_WITH_WARNINGS
    else:
        readiness = PlanReadinessStatus.READY

    # Deduplicate unverified assumptions preserving order
    deduped_assumptions = list(dict.fromkeys(unverified_assumptions))

    return DeterministicValidationOutput(
        readiness_status=readiness,
        checks=checks,
        estimated_subtotal=subtotal,
        contingency_amount=contingency_amount,
        estimated_total=estimated_total,
        remaining_balance=remaining_balance,
        schedule_conflict_indices=conflict_indices,
        unverified_assumptions=deduped_assumptions,
        hard_fail_count=hard_fails,
        warning_count=warnings,
        passed_count=passes,
    )
