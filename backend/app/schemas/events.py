"""API request and response schemas for TRIAD."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.common import (
    CheckStatus,
    EvidenceStatus,
    ExecutionMode,
    PlanReadinessStatus,
    RequirementPriority,
    ResolutionStatus,
    Severity,
    WorkflowState,
)


class EventRequirementCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: str = Field(default="general", min_length=2, max_length=80)
    title: str = Field(min_length=2, max_length=200)
    description: str = Field(default="", max_length=1000)
    priority: RequirementPriority = RequirementPriority.HARD_CONSTRAINT
    evidence_status: EvidenceStatus = EvidenceStatus.USER_PROVIDED
    is_resolved: bool = True


class EventRequirementOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    event_id: str
    category: str
    title: str
    description: str
    priority: str
    evidence_status: str
    is_resolved: bool


class EventCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=3, max_length=200)
    event_type: str = Field(min_length=2, max_length=100)
    event_date: date
    start_time: str | None = Field(default="09:00", pattern=r"^\d{2}:\d{2}$")
    end_time: str | None = Field(default="18:00", pattern=r"^\d{2}:\d{2}$")
    timezone: str = Field(default="Asia/Kolkata", min_length=2, max_length=64)
    budget_ceiling: Decimal = Field(gt=0, le=Decimal("1000000000"))
    currency: str = Field(default="INR", min_length=3, max_length=8)
    expected_attendance: int = Field(gt=0, le=500000)
    venue_name: str | None = Field(default=None, max_length=200)
    venue_location: str | None = Field(default=None, max_length=250)
    venue_capacity: int | None = Field(default=None, gt=0, le=500000)
    description: str | None = Field(default=None, max_length=2500)
    additional_constraints: str | None = Field(default=None, max_length=2000)
    requirements: list[EventRequirementCreate] = Field(default_factory=list, max_length=50)

    @field_validator("end_time")
    @classmethod
    def validate_time_window(cls, v: str | None, info) -> str | None:
        start = info.data.get("start_time")
        if v is not None and start is not None and v <= start:
            raise ValueError("end_time must be later than start_time on the event day.")
        return v


class EventUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=3, max_length=200)
    event_type: str | None = Field(default=None, min_length=2, max_length=100)
    event_date: date | None = None
    start_time: str | None = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    end_time: str | None = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    budget_ceiling: Decimal | None = Field(default=None, gt=0, le=Decimal("1000000000"))
    expected_attendance: int | None = Field(default=None, gt=0, le=500000)
    venue_name: str | None = Field(default=None, max_length=200)
    venue_location: str | None = Field(default=None, max_length=250)
    venue_capacity: int | None = Field(default=None, gt=0, le=500000)
    description: str | None = Field(default=None, max_length=2500)
    additional_constraints: str | None = Field(default=None, max_length=2000)
    requirements: list[EventRequirementCreate] | None = Field(default=None, max_length=50)


class EventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    event_type: str
    event_date: date
    start_time: str | None
    end_time: str | None
    timezone: str
    budget_ceiling: float
    currency: str
    expected_attendance: int
    venue_name: str | None
    venue_location: str | None
    venue_capacity: int | None
    description: str | None
    additional_constraints: str | None
    status: str
    workflow_state: str
    current_version: int
    is_demo: bool
    created_at: datetime
    updated_at: datetime
    requirements: list[EventRequirementOut] = Field(default_factory=list)


class ScheduleItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    description: str
    track: str
    start_time: str
    end_time: str
    duration_minutes: int
    owner_role: str
    evidence_status: str
    has_conflict: bool
    conflict_note: str | None
    sort_order: int


class BudgetItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    category: str
    item_name: str
    quantity: float
    unit: str
    unit_cost: float
    total_cost: float
    is_variable_per_guest: bool
    evidence_status: str
    notes: str | None


class ChecklistTaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    task_code: str
    title: str
    description: str
    priority: str
    assigned_role: str
    due_offset_hours: int
    due_date_label: str
    acceptance_criteria: str
    status: str
    evidence_status: str
    depends_on_codes: list[str] = Field(default_factory=list)


class ResourceAllocationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    resource_name: str
    category: str
    required_quantity: float
    allocated_quantity: float
    unit: str
    evidence_status: str
    notes: str | None


class RiskRecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    severity: str
    category: str
    likelihood: str
    mitigation: str
    evidence_status: str
    source_agent: str
    status: str


class EventPlanOut(BaseModel):
    id: str
    event_id: str
    version_number: int
    readiness_status: str
    execution_mode: str
    summary: str
    blueprint_json: dict[str, Any]
    contingency_percent: float
    contingency_amount: float
    estimated_subtotal: float
    estimated_total: float
    remaining_balance: float
    validation_stale: bool
    last_validated_at: datetime | None
    schedule_items: list[ScheduleItemOut]
    budget_items: list[BudgetItemOut]
    checklist_tasks: list[ChecklistTaskOut]
    resources: list[ResourceAllocationOut]
    risks: list[RiskRecordOut]


class GeneratePlanRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    max_revision_rounds: int | None = Field(default=None, ge=1, le=5)
    seed_demo_flaws: bool = True
    run_async: bool = False


class GeneratePlanResponse(BaseModel):
    event_id: str
    correlation_id: str
    workflow_state: WorkflowState
    readiness_status: PlanReadinessStatus | None = None
    execution_mode: ExecutionMode
    cycles_executed: int
    message: str


class AgentRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    event_id: str
    correlation_id: str
    cycle_number: int
    agent_name: str
    operation: str
    workflow_state: str
    status: str
    execution_mode: str
    provider_name: str
    model_name: str | None
    input_summary: dict[str, Any]
    output_summary: dict[str, Any]
    tokens_used: int
    estimated_cost_usd: float
    latency_ms: int
    error_message: str | None
    started_at: datetime
    completed_at: datetime | None


class AgentReviewOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    event_id: str
    agent_run_id: str
    cycle_number: int
    finding_code: str
    severity: str
    affected_component: str
    title: str
    evidence: str
    explanation: str
    suggested_correction: str
    resolution_status: str
    created_at: datetime
    resolved_at: datetime | None


class ValidationResultOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    event_id: str
    plan_version: int
    check_code: str
    category: str
    status: str
    is_stale: bool
    message: str
    details_json: dict[str, Any]
    validated_at: datetime


class ValidationSummaryOut(BaseModel):
    event_id: str
    plan_version: int | None
    readiness_status: PlanReadinessStatus
    is_stale: bool
    validated_at: datetime | None
    passed_count: int
    warning_count: int
    hard_fail_count: int
    unverified_assumptions: list[str]
    checks: list[ValidationResultOut]
    reviews: list[AgentReviewOut]


class SchedulePatchItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    title: str | None = Field(default=None, min_length=2, max_length=200)
    track: str | None = Field(default=None, min_length=2, max_length=80)
    start_time: str | None = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    end_time: str | None = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    owner_role: str | None = Field(default=None, min_length=2, max_length=100)


class BudgetPatchItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    item_name: str | None = Field(default=None, min_length=2, max_length=200)
    quantity: float | None = Field(default=None, ge=0.0, le=1000000.0)
    unit_cost: float | None = Field(default=None, ge=0.0, le=100000000.0)
    evidence_status: EvidenceStatus | None = None


class ChecklistPatchItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    status: Literal["PENDING", "IN_PROGRESS", "COMPLETED", "BLOCKED"] | None = None
    priority: Severity | None = None
    assigned_role: str | None = Field(default=None, min_length=2, max_length=100)


class PlanPatchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    change_reason: str = Field(default="Manual plan update", min_length=3, max_length=500)
    contingency_percent: float | None = Field(default=None, ge=0.0, le=50.0)
    schedule_updates: list[SchedulePatchItem] = Field(default_factory=list)
    budget_updates: list[BudgetPatchItem] = Field(default_factory=list)
    checklist_updates: list[ChecklistPatchItem] = Field(default_factory=list)
    revalidate_immediately: bool = True


class WhatIfSimulationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_attendance: int | None = Field(default=None, gt=0, le=500000)
    budget_ceiling: Decimal | None = Field(default=None, gt=0, le=Decimal("1000000000"))
    duration_hours: float | None = Field(default=None, gt=0.5, le=24.0)
    contingency_percent: float | None = Field(default=None, ge=0.0, le=50.0)
    venue_capacity: int | None = Field(default=None, gt=0, le=500000)
    include_live_streaming: bool | None = None
    include_meals: bool | None = None


class SimulationSnapshotMetrics(BaseModel):
    expected_attendance: int
    budget_ceiling: float
    estimated_subtotal: float
    contingency_amount: float
    estimated_total: float
    remaining_balance: float
    catering_portions: float
    seating_allocated: float
    readiness_status: PlanReadinessStatus
    hard_fail_count: int
    warning_count: int


class WhatIfSimulationResponse(BaseModel):
    event_id: str
    is_simulation: bool = True
    baseline: SimulationSnapshotMetrics
    simulated: SimulationSnapshotMetrics
    deltas: dict[str, float]
    impacted_budget_items: list[dict[str, Any]]
    impacted_resources: list[dict[str, Any]]
    schedule_impact_notes: list[str]
    risk_changes: list[str]
    validation_checks: list[dict[str, Any]]


class PlanVersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    event_id: str
    version_number: int
    readiness_status: str
    change_summary: str
    created_by: str
    created_at: datetime
    snapshot_json: dict[str, Any]


class RevisionHistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    event_id: str
    from_version: int
    to_version: int
    actor: str
    change_reason: str
    changed_fields_json: list[dict[str, Any]]
    impacted_components_json: list[str]
    triggered_revalidation: bool
    created_at: datetime
