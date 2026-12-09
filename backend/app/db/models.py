"""Normalized relational SQLAlchemy models for TRIAD."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, new_uuid, utc_now


class User(Base, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    email: Mapped[str | None] = mapped_column(String(255), unique=True, nullable=True)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False, default="Workspace User")
    workspace_token_hash: Mapped[str | None] = mapped_column(
        String(64), unique=True, nullable=True, index=True
    )
    is_guest: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    events: Mapped[list[Event]] = relationship(
        back_populates="owner", cascade="all, delete-orphan"
    )


class Event(Base, TimestampMixin):
    __tablename__ = "events"
    __table_args__ = (
        CheckConstraint("budget_ceiling >= 0", name="ck_events_budget_non_negative"),
        CheckConstraint("expected_attendance > 0", name="ck_events_attendance_positive"),
        Index("ix_events_owner_created", "owner_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    owner_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    event_type: Mapped[str] = mapped_column(String(100), nullable=False)
    event_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    start_time: Mapped[str | None] = mapped_column(String(10), nullable=True)
    end_time: Mapped[str | None] = mapped_column(String(10), nullable=True)
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="Asia/Kolkata")
    budget_ceiling: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="INR")
    expected_attendance: Mapped[int] = mapped_column(Integer, nullable=False)
    venue_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    venue_location: Mapped[str | None] = mapped_column(String(250), nullable=True)
    venue_capacity: Mapped[int | None] = mapped_column(Integer, nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    additional_constraints: Mapped[str | None] = mapped_column(Text, nullable=True)

    status: Mapped[str] = mapped_column(String(32), nullable=False, default="DRAFT", index=True)
    workflow_state: Mapped[str] = mapped_column(
        String(40), nullable=False, default="RECEIVED", index=True
    )
    current_version: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    owner: Mapped[User] = relationship(back_populates="events")
    requirements: Mapped[list[EventRequirement]] = relationship(
        back_populates="event", cascade="all, delete-orphan"
    )
    plan: Mapped[EventPlan | None] = relationship(
        back_populates="event", cascade="all, delete-orphan", uselist=False
    )
    versions: Mapped[list[PlanVersion]] = relationship(
        back_populates="event", cascade="all, delete-orphan", order_by="PlanVersion.version_number"
    )
    agent_runs: Mapped[list[AgentRun]] = relationship(
        back_populates="event", cascade="all, delete-orphan", order_by="AgentRun.started_at"
    )
    agent_reviews: Mapped[list[AgentReview]] = relationship(
        back_populates="event", cascade="all, delete-orphan", order_by="AgentReview.created_at"
    )
    validation_results: Mapped[list[ValidationResult]] = relationship(
        back_populates="event", cascade="all, delete-orphan"
    )
    revision_history: Mapped[list[RevisionHistory]] = relationship(
        back_populates="event",
        cascade="all, delete-orphan",
        order_by="RevisionHistory.created_at.desc()",
    )


class EventRequirement(Base, TimestampMixin):
    __tablename__ = "event_requirements"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    event_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("events.id", ondelete="CASCADE"), nullable=False, index=True
    )
    category: Mapped[str] = mapped_column(String(80), nullable=False, default="general")
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    priority: Mapped[str] = mapped_column(
        String(32), nullable=False, default="HARD_CONSTRAINT"
    )  # HARD_CONSTRAINT | SOFT_PREFERENCE | UNRESOLVED_REQUIREMENT
    evidence_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="USER_PROVIDED"
    )
    is_resolved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    event: Mapped[Event] = relationship(back_populates="requirements")


class EventPlan(Base, TimestampMixin):
    __tablename__ = "event_plans"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    event_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("events.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    readiness_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="BLOCKED"
    )  # READY | READY_WITH_WARNINGS | BLOCKED
    execution_mode: Mapped[str] = mapped_column(
        String(32), nullable=False, default="demo_fixture"
    )  # demo_fixture | live_llm
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    blueprint_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    contingency_percent: Mapped[float] = mapped_column(Float, nullable=False, default=10.0)
    contingency_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    estimated_subtotal: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    estimated_total: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    remaining_balance: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    validation_stale: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    last_validated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    event: Mapped[Event] = relationship(back_populates="plan")
    schedule_items: Mapped[list[ScheduleItem]] = relationship(
        back_populates="plan", cascade="all, delete-orphan", order_by="ScheduleItem.sort_order"
    )
    budget_items: Mapped[list[BudgetItem]] = relationship(
        back_populates="plan", cascade="all, delete-orphan"
    )
    checklist_tasks: Mapped[list[ChecklistTask]] = relationship(
        back_populates="plan", cascade="all, delete-orphan"
    )
    task_dependencies: Mapped[list[TaskDependency]] = relationship(
        back_populates="plan", cascade="all, delete-orphan"
    )
    resources: Mapped[list[ResourceAllocation]] = relationship(
        back_populates="plan", cascade="all, delete-orphan"
    )
    risks: Mapped[list[RiskRecord]] = relationship(
        back_populates="plan", cascade="all, delete-orphan"
    )


class PlanVersion(Base):
    __tablename__ = "plan_versions"
    __table_args__ = (
        UniqueConstraint("event_id", "version_number", name="uq_plan_versions_event_ver"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    event_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("events.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    readiness_status: Mapped[str] = mapped_column(String(32), nullable=False)
    snapshot_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    change_summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_by: Mapped[str] = mapped_column(String(64), nullable=False, default="system")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    event: Mapped[Event] = relationship(back_populates="versions")


class ScheduleItem(Base):
    __tablename__ = "schedule_items"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    plan_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("event_plans.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    track: Mapped[str] = mapped_column(String(80), nullable=False, default="Main Stage")
    start_time: Mapped[str] = mapped_column(String(16), nullable=False)
    end_time: Mapped[str] = mapped_column(String(16), nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    owner_role: Mapped[str] = mapped_column(String(100), nullable=False, default="Operations Lead")
    evidence_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="AI_ESTIMATED"
    )
    has_conflict: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    conflict_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    plan: Mapped[EventPlan] = relationship(back_populates="schedule_items")


class BudgetItem(Base):
    __tablename__ = "budget_items"
    __table_args__ = (
        CheckConstraint("quantity >= 0", name="ck_budget_items_qty_non_negative"),
        CheckConstraint("unit_cost >= 0", name="ck_budget_items_unit_cost_non_negative"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    plan_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("event_plans.id", ondelete="CASCADE"), nullable=False, index=True
    )
    category: Mapped[str] = mapped_column(String(80), nullable=False)
    item_name: Mapped[str] = mapped_column(String(200), nullable=False)
    quantity: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    unit: Mapped[str] = mapped_column(String(40), nullable=False, default="unit")
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    total_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    is_variable_per_guest: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    evidence_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="AI_ESTIMATED"
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    plan: Mapped[EventPlan] = relationship(back_populates="budget_items")


class ChecklistTask(Base):
    __tablename__ = "checklist_tasks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    plan_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("event_plans.id", ondelete="CASCADE"), nullable=False, index=True
    )
    task_code: Mapped[str] = mapped_column(String(24), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    priority: Mapped[str] = mapped_column(String(20), nullable=False, default="HIGH")
    assigned_role: Mapped[str] = mapped_column(String(100), nullable=False)
    due_offset_hours: Mapped[int] = mapped_column(Integer, nullable=False, default=24)
    due_date_label: Mapped[str] = mapped_column(String(64), nullable=False, default="T-24h")
    acceptance_criteria: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="PENDING")
    evidence_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="AI_ESTIMATED"
    )

    plan: Mapped[EventPlan] = relationship(back_populates="checklist_tasks")


class TaskDependency(Base):
    __tablename__ = "task_dependencies"
    __table_args__ = (
        UniqueConstraint("task_id", "depends_on_task_id", name="uq_task_dependency_pair"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    plan_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("event_plans.id", ondelete="CASCADE"), nullable=False, index=True
    )
    task_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("checklist_tasks.id", ondelete="CASCADE"), nullable=False
    )
    depends_on_task_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("checklist_tasks.id", ondelete="CASCADE"), nullable=False
    )

    plan: Mapped[EventPlan] = relationship(back_populates="task_dependencies")


class ResourceAllocation(Base):
    __tablename__ = "resources"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    plan_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("event_plans.id", ondelete="CASCADE"), nullable=False, index=True
    )
    resource_name: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(80), nullable=False)
    required_quantity: Mapped[float] = mapped_column(Float, nullable=False)
    allocated_quantity: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(40), nullable=False, default="units")
    evidence_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="SYSTEM_CALCULATED"
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    plan: Mapped[EventPlan] = relationship(back_populates="resources")


class AgentRun(Base):
    __tablename__ = "agent_runs"
    __table_args__ = (Index("ix_agent_runs_event_cycle", "event_id", "cycle_number"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    event_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("events.id", ondelete="CASCADE"), nullable=False, index=True
    )
    correlation_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    cycle_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    agent_name: Mapped[str] = mapped_column(String(40), nullable=False)
    operation: Mapped[str] = mapped_column(String(120), nullable=False)
    workflow_state: Mapped[str] = mapped_column(String(40), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="RUNNING")
    execution_mode: Mapped[str] = mapped_column(String(32), nullable=False, default="demo_fixture")
    provider_name: Mapped[str] = mapped_column(String(40), nullable=False, default="demo")
    model_name: Mapped[str | None] = mapped_column(String(80), nullable=True)
    input_summary: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    output_summary: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    tokens_used: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    estimated_cost_usd: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    latency_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    event: Mapped[Event] = relationship(back_populates="agent_runs")
    reviews: Mapped[list[AgentReview]] = relationship(
        back_populates="agent_run", cascade="all, delete-orphan"
    )


class AgentReview(Base):
    __tablename__ = "agent_reviews"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    event_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("events.id", ondelete="CASCADE"), nullable=False, index=True
    )
    agent_run_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("agent_runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    cycle_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    finding_code: Mapped[str] = mapped_column(String(48), nullable=False)
    severity: Mapped[str] = mapped_column(String(20), nullable=False)  # CRITICAL|HIGH|MEDIUM|LOW
    affected_component: Mapped[str] = mapped_column(String(40), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    evidence: Mapped[str] = mapped_column(Text, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    suggested_correction: Mapped[str] = mapped_column(Text, nullable=False)
    resolution_status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="OPEN"
    )  # OPEN | RESOLVED | DISMISSED | UNRESOLVED
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    event: Mapped[Event] = relationship(back_populates="agent_reviews")
    agent_run: Mapped[AgentRun] = relationship(back_populates="reviews")


class ValidationResult(Base):
    __tablename__ = "validation_results"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    event_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("events.id", ondelete="CASCADE"), nullable=False, index=True
    )
    plan_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    check_code: Mapped[str] = mapped_column(String(64), nullable=False)
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)  # PASS | WARNING | HARD_FAIL
    is_stale: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    details_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    validated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    event: Mapped[Event] = relationship(back_populates="validation_results")


class RiskRecord(Base):
    __tablename__ = "risk_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    plan_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("event_plans.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    severity: Mapped[str] = mapped_column(String(20), nullable=False)
    category: Mapped[str] = mapped_column(String(60), nullable=False)
    likelihood: Mapped[str] = mapped_column(String(32), nullable=False, default="MEDIUM")
    mitigation: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="AI_ESTIMATED"
    )
    source_agent: Mapped[str] = mapped_column(String(40), nullable=False, default="DevilsAdvocate")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="OPEN")

    plan: Mapped[EventPlan] = relationship(back_populates="risks")


class RevisionHistory(Base):
    __tablename__ = "revision_history"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    event_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("events.id", ondelete="CASCADE"), nullable=False, index=True
    )
    from_version: Mapped[int] = mapped_column(Integer, nullable=False)
    to_version: Mapped[int] = mapped_column(Integer, nullable=False)
    actor: Mapped[str] = mapped_column(String(64), nullable=False)
    change_reason: Mapped[str] = mapped_column(Text, nullable=False)
    changed_fields_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, nullable=False, default=list
    )
    impacted_components_json: Mapped[list[str]] = mapped_column(
        JSON, nullable=False, default=list
    )
    triggered_revalidation: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    event: Mapped[Event] = relationship(back_populates="revision_history")


class IdempotencyRecord(Base):
    __tablename__ = "idempotency_keys"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    idempotency_key: Mapped[str] = mapped_column(
        String(128), unique=True, nullable=False, index=True
    )
    event_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    endpoint: Mapped[str] = mapped_column(String(120), nullable=False)
    response_status: Mapped[int] = mapped_column(Integer, nullable=False)
    response_body_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
