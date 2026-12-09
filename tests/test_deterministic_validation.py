"""Unit tests for the pure-Python Deterministic Validation Engine."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from app.schemas.common import CheckStatus, PlanReadinessStatus
from app.validation.engine import (
    ValidationInputEvent,
    validate_event_plan_deterministically,
)


def _base_event(**overrides) -> ValidationInputEvent:
    data = {
        "event_id": "evt-1",
        "name": "Tech Summit",
        "event_type": "Conference",
        "event_date": date.today() + timedelta(days=30),
        "start_time": "09:00",
        "end_time": "17:00",
        "budget_ceiling": Decimal("75000.00"),
        "currency": "INR",
        "expected_attendance": 200,
        "venue_capacity": 240,
        "unresolved_hard_constraints": [],
        "unresolved_requirements": [],
    }
    data.update(overrides)
    return ValidationInputEvent(**data)


def _valid_payload():
    schedule = [
        {"title": "Check-in", "track": "Registration", "start_time": "09:00", "end_time": "10:00", "duration_minutes": 60},
        {"title": "Keynote", "track": "Main Stage", "start_time": "10:00", "end_time": "11:30", "duration_minutes": 90},
        {"title": "Lunch", "track": "Dining", "start_time": "12:00", "end_time": "13:00", "duration_minutes": 60},
    ]
    budget = [
        {"category": "Venue", "item_name": "Hall", "quantity": 1, "unit": "booking", "unit_cost": 12000, "total_cost": 12000, "evidence_status": "EXTERNALLY_VERIFIED"},
        {"category": "Catering", "item_name": "Lunch Plates", "quantity": 200, "unit": "plates", "unit_cost": 180, "total_cost": 36000, "evidence_status": "EXTERNALLY_VERIFIED"},
    ]
    checklist = [
        {"task_code": "T-01", "title": "Registration Desk Setup", "description": "Check-in badges", "depends_on": []},
        {"task_code": "T-02", "title": "AV Soundcheck & Rehearsal", "description": "Test projector and mics", "depends_on": ["T-01"]},
        {"task_code": "T-03", "title": "Safety & Emergency Exit Check", "description": "First aid and marshals", "depends_on": ["T-01"]},
        {"task_code": "T-04", "title": "Post-event Teardown & Cleanup", "description": "Pack AV gear", "depends_on": ["T-02", "T-03"]},
    ]
    resources = [
        {"resource_name": "Guest Seating Chairs", "category": "Venue", "required_quantity": 200, "allocated_quantity": 200},
        {"resource_name": "Catering Meal Servings", "category": "Catering", "required_quantity": 200, "allocated_quantity": 200},
    ]
    return schedule, budget, checklist, resources


def test_valid_plan_passes_all_checks():
    sched, bud, chk, res = _valid_payload()
    out = validate_event_plan_deterministically(_base_event(), 10.0, sched, bud, chk, res)
    assert out.readiness_status == PlanReadinessStatus.READY
    assert out.hard_fail_count == 0
    assert out.warning_count == 0
    assert out.estimated_subtotal == Decimal("48000.00")
    assert out.contingency_amount == Decimal("4800.00")
    assert out.estimated_total == Decimal("52800.00")
    assert out.remaining_balance == Decimal("22200.00")


def test_budget_arithmetic_mismatch_hard_fails():
    sched, bud, chk, res = _valid_payload()
    bud[1]["total_cost"] = 10000  # Claims 10,000 instead of 200 * 180 = 36,000
    out = validate_event_plan_deterministically(_base_event(), 10.0, sched, bud, chk, res)
    assert out.readiness_status == PlanReadinessStatus.BLOCKED
    codes = {c.check_code: c.status for c in out.checks}
    assert codes["BUDGET_LINE_ARITHMETIC"] == CheckStatus.HARD_FAIL


def test_budget_ceiling_overrun_hard_fails():
    sched, bud, chk, res = _valid_payload()
    out = validate_event_plan_deterministically(
        _base_event(budget_ceiling=Decimal("40000.00")), 10.0, sched, bud, chk, res
    )
    assert out.readiness_status == PlanReadinessStatus.BLOCKED
    codes = {c.check_code: c.status for c in out.checks}
    assert codes["BUDGET_CEILING"] == CheckStatus.HARD_FAIL


def test_low_contingency_hard_fails_and_warns():
    sched, bud, chk, res = _valid_payload()
    out_fail = validate_event_plan_deterministically(_base_event(), 3.0, sched, bud, chk, res)
    assert {c.check_code: c.status for c in out_fail.checks}["CONTINGENCY_ADEQUACY"] == CheckStatus.HARD_FAIL

    out_warn = validate_event_plan_deterministically(_base_event(), 7.5, sched, bud, chk, res)
    assert {c.check_code: c.status for c in out_warn.checks}["CONTINGENCY_ADEQUACY"] == CheckStatus.WARNING


def test_schedule_overlap_same_track_hard_fails():
    sched, bud, chk, res = _valid_payload()
    sched.append(
        {"title": "Workshop", "track": "Main Stage", "start_time": "11:00", "end_time": "12:00", "duration_minutes": 60}
    )
    out = validate_event_plan_deterministically(_base_event(), 10.0, sched, bud, chk, res)
    assert out.readiness_status == PlanReadinessStatus.BLOCKED
    assert {c.check_code: c.status for c in out.checks}["SCHEDULE_OVERLAPS"] == CheckStatus.HARD_FAIL
    assert len(out.schedule_conflict_indices) >= 2


def test_dependency_cycle_hard_fails():
    sched, bud, chk, res = _valid_payload()
    chk[0]["depends_on"] = ["T-02"]  # T-01 <-> T-02 cycle
    out = validate_event_plan_deterministically(_base_event(), 10.0, sched, bud, chk, res)
    assert out.readiness_status == PlanReadinessStatus.BLOCKED
    assert {c.check_code: c.status for c in out.checks}["TASK_DEPENDENCY_DAG"] == CheckStatus.HARD_FAIL


def test_venue_capacity_overflow_and_missing():
    sched, bud, chk, res = _valid_payload()
    out_over = validate_event_plan_deterministically(_base_event(venue_capacity=150), 10.0, sched, bud, chk, res)
    assert out_over.readiness_status == PlanReadinessStatus.BLOCKED
    assert {c.check_code: c.status for c in out_over.checks}["VENUE_CAPACITY"] == CheckStatus.HARD_FAIL

    out_none = validate_event_plan_deterministically(_base_event(venue_capacity=None), 10.0, sched, bud, chk, res)
    assert out_none.readiness_status == PlanReadinessStatus.READY_WITH_WARNINGS
    assert {c.check_code: c.status for c in out_none.checks}["VENUE_CAPACITY"] == CheckStatus.WARNING


def test_catering_and_seating_shortfall_hard_fail():
    sched, bud, chk, res = _valid_payload()
    bud[1]["quantity"] = 120
    bud[1]["total_cost"] = 120 * 180
    res[0]["allocated_quantity"] = 150
    res[1]["allocated_quantity"] = 120
    out = validate_event_plan_deterministically(_base_event(), 10.0, sched, bud, chk, res)
    codes = {c.check_code: c.status for c in out.checks}
    assert codes["CATERING_QUANTITIES"] == CheckStatus.HARD_FAIL
    assert codes["RESOURCE_SUFFICIENCY"] == CheckStatus.HARD_FAIL
    assert out.readiness_status == PlanReadinessStatus.BLOCKED


def test_missing_safety_checklist_hard_fails():
    sched, bud, chk, res = _valid_payload()
    chk_no_safety = [t for t in chk if t["task_code"] != "T-03"]
    out = validate_event_plan_deterministically(_base_event(), 10.0, sched, bud, chk_no_safety, res)
    assert {c.check_code: c.status for c in out.checks}["CHECKLIST_COMPLETENESS"] == CheckStatus.HARD_FAIL
