"""Structured input/output contracts for Mastermind, Workhorse, and Devil's Advocate."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import EvidenceStatus, RequirementPriority, Severity


class ClassifiedConstraint(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=2, max_length=200)
    category: str = Field(min_length=2, max_length=80)
    priority: RequirementPriority
    evidence_status: EvidenceStatus
    rationale: str = Field(default="", max_length=500)


class BlueprintTask(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task_code: str = Field(min_length=2, max_length=24)
    title: str = Field(min_length=2, max_length=200)
    description: str = Field(default="", max_length=800)
    priority: Severity = Severity.HIGH
    assigned_role: str = Field(min_length=2, max_length=100)
    due_offset_hours: int = Field(ge=0, le=8760)
    depends_on: list[str] = Field(default_factory=list)
    acceptance_criteria: str = Field(min_length=3, max_length=500)


class MastermindBlueprint(BaseModel):
    model_config = ConfigDict(extra="forbid")

    strategic_summary: str = Field(min_length=10, max_length=1500)
    missing_information: list[str] = Field(default_factory=list)
    classified_constraints: list[ClassifiedConstraint] = Field(default_factory=list)
    work_packages: list[BlueprintTask] = Field(min_length=3)
    recommended_contingency_percent: float = Field(ge=0.0, le=50.0, default=10.0)
    key_risks_to_watch: list[str] = Field(default_factory=list)


class ScheduleEntryDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=2, max_length=200)
    description: str = Field(default="", max_length=600)
    track: str = Field(min_length=2, max_length=80)
    start_time: str = Field(pattern=r"^\d{2}:\d{2}$")
    end_time: str = Field(pattern=r"^\d{2}:\d{2}$")
    duration_minutes: int = Field(ge=1, le=1440)
    owner_role: str = Field(min_length=2, max_length=100)
    evidence_status: EvidenceStatus = EvidenceStatus.AI_ESTIMATED


class BudgetEntryDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: str = Field(min_length=2, max_length=80)
    item_name: str = Field(min_length=2, max_length=200)
    quantity: float = Field(ge=0.0, le=1000000.0)
    unit: str = Field(min_length=1, max_length=40)
    unit_cost: float = Field(ge=0.0, le=100000000.0)
    total_cost: float = Field(ge=0.0, le=1000000000.0)
    is_variable_per_guest: bool = False
    evidence_status: EvidenceStatus = EvidenceStatus.AI_ESTIMATED
    notes: str = Field(default="", max_length=500)


class ChecklistTaskDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task_code: str = Field(min_length=2, max_length=24)
    title: str = Field(min_length=2, max_length=200)
    description: str = Field(default="", max_length=800)
    priority: Severity = Severity.HIGH
    assigned_role: str = Field(min_length=2, max_length=100)
    due_offset_hours: int = Field(ge=0, le=8760)
    due_date_label: str = Field(min_length=2, max_length=64)
    depends_on: list[str] = Field(default_factory=list)
    acceptance_criteria: str = Field(min_length=2, max_length=500)
    evidence_status: EvidenceStatus = EvidenceStatus.AI_ESTIMATED


class ResourceEntryDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")

    resource_name: str = Field(min_length=2, max_length=200)
    category: str = Field(min_length=2, max_length=80)
    required_quantity: float = Field(ge=0.0, le=1000000.0)
    allocated_quantity: float = Field(ge=0.0, le=1000000.0)
    unit: str = Field(min_length=1, max_length=40)
    evidence_status: EvidenceStatus = EvidenceStatus.AI_ESTIMATED
    notes: str = Field(default="", max_length=500)


class RiskEntryDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=2, max_length=200)
    severity: Severity
    category: str = Field(min_length=2, max_length=60)
    likelihood: Literal["LOW", "MEDIUM", "HIGH"] = "MEDIUM"
    mitigation: str = Field(min_length=4, max_length=600)
    evidence_status: EvidenceStatus = EvidenceStatus.AI_ESTIMATED


class WorkhorseDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")

    executive_summary: str = Field(min_length=10, max_length=1500)
    contingency_percent: float = Field(ge=0.0, le=50.0, default=10.0)
    schedule: list[ScheduleEntryDraft] = Field(min_length=1)
    budget_items: list[BudgetEntryDraft] = Field(min_length=1)
    checklist_tasks: list[ChecklistTaskDraft] = Field(min_length=1)
    resources: list[ResourceEntryDraft] = Field(min_length=1)
    risks: list[RiskEntryDraft] = Field(default_factory=list)
    revision_notes: str = Field(default="", max_length=1000)


class ReviewFindingDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")

    finding_code: str = Field(min_length=2, max_length=48)
    severity: Severity
    affected_component: Literal[
        "budget", "schedule", "checklist", "resources", "venue", "constraints"
    ]
    title: str = Field(min_length=3, max_length=200)
    evidence: str = Field(min_length=5, max_length=800)
    explanation: str = Field(min_length=5, max_length=800)
    suggested_correction: str = Field(min_length=5, max_length=800)


class DevilsAdvocateReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    approved: bool
    overall_assessment: str = Field(min_length=10, max_length=1200)
    findings: list[ReviewFindingDraft] = Field(default_factory=list)
    unverified_assumptions: list[str] = Field(default_factory=list)
