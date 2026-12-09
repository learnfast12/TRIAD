"""Bounded multi-agent orchestration state machine for TRIAD."""

from __future__ import annotations

import logging
import time
import uuid
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.agents.providers import get_llm_provider
from app.agents.providers.base import AgentCallResult, EventBriefContext, LLMProvider
from app.agents.stream import event_bus
from app.core.config import Settings
from app.core.logging import redact_secrets
from app.core.security import validate_prompt_input
from app.db.base import utc_now
from app.db.models import (
    AgentReview,
    AgentRun,
    BudgetItem,
    ChecklistTask,
    Event,
    EventPlan,
    PlanVersion,
    ResourceAllocation,
    RevisionHistory,
    RiskRecord,
    ScheduleItem,
    TaskDependency,
    ValidationResult,
)
from app.schemas.agents import DevilsAdvocateReport, MastermindBlueprint, WorkhorseDraft
from app.schemas.common import (
    CheckStatus,
    ExecutionMode,
    PlanReadinessStatus,
    ResolutionStatus,
    Severity,
    WorkflowState,
)
from app.validation.engine import (
    DeterministicValidationOutput,
    ValidationInputEvent,
    validate_event_plan_deterministically,
)

logger = logging.getLogger("triad.orchestrator")


@dataclass(frozen=True)
class OrchestrationResult:
    event_id: str
    correlation_id: str
    workflow_state: WorkflowState
    readiness_status: PlanReadinessStatus | None
    execution_mode: ExecutionMode
    cycles_executed: int
    message: str


def _build_brief_context(event: Event, seed_demo_flaws: bool) -> EventBriefContext:
    return EventBriefContext(
        event_id=event.id,
        name=event.name,
        event_type=event.event_type,
        event_date=event.event_date.isoformat(),
        start_time=event.start_time or "09:00",
        end_time=event.end_time or "18:00",
        budget_ceiling=float(event.budget_ceiling),
        currency=event.currency,
        expected_attendance=event.expected_attendance,
        venue_name=event.venue_name,
        venue_location=event.venue_location,
        venue_capacity=event.venue_capacity,
        description=event.description,
        additional_constraints=event.additional_constraints,
        requirements=[
            {
                "category": r.category,
                "title": r.title,
                "description": r.description,
                "priority": r.priority,
                "evidence_status": r.evidence_status,
                "is_resolved": r.is_resolved,
            }
            for r in event.requirements
        ],
        seed_demo_flaws=seed_demo_flaws,
    )


def _validation_input_from_event(event: Event) -> ValidationInputEvent:
    unresolved_hard = [
        r.title
        for r in event.requirements
        if r.priority == "HARD_CONSTRAINT" and not r.is_resolved
    ]
    unresolved_soft = [
        r.title
        for r in event.requirements
        if r.priority == "UNRESOLVED_REQUIREMENT" or not r.is_resolved
    ]
    return ValidationInputEvent(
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
        unresolved_hard_constraints=unresolved_hard,
        unresolved_requirements=unresolved_soft,
    )


async def _transition_state(
    db: AsyncSession,
    event: Event,
    state: WorkflowState,
    correlation_id: str,
    detail: str = "",
) -> None:
    event.workflow_state = state.value
    await db.commit()
    await event_bus.publish(
        event.id,
        "workflow_state",
        {
            "workflow_state": state.value,
            "correlation_id": correlation_id,
            "detail": detail,
        },
    )


async def _start_agent_run(
    db: AsyncSession,
    event_id: str,
    correlation_id: str,
    cycle_number: int,
    agent_name: str,
    operation: str,
    workflow_state: WorkflowState,
    execution_mode: ExecutionMode,
    provider_name: str,
    model_name: str | None,
    input_summary: dict[str, Any],
) -> AgentRun:
    run = AgentRun(
        event_id=event_id,
        correlation_id=correlation_id,
        cycle_number=cycle_number,
        agent_name=agent_name,
        operation=operation,
        workflow_state=workflow_state.value,
        status="RUNNING",
        execution_mode=execution_mode.value,
        provider_name=provider_name,
        model_name=model_name,
        input_summary=input_summary,
        output_summary={},
        started_at=utc_now(),
    )
    db.add(run)
    await db.commit()
    await db.refresh(run)
    await event_bus.publish(
        event_id,
        "agent_run_started",
        {
            "run_id": run.id,
            "agent_name": agent_name,
            "operation": operation,
            "cycle_number": cycle_number,
            "execution_mode": execution_mode.value,
        },
    )
    return run


async def _finish_agent_run(
    db: AsyncSession,
    run: AgentRun,
    status: str,
    output_summary: dict[str, Any],
    tokens_used: int = 0,
    estimated_cost_usd: float = 0.0,
    latency_ms: int = 0,
    error_message: str | None = None,
) -> None:
    run.status = status
    run.output_summary = output_summary
    run.tokens_used = tokens_used
    run.estimated_cost_usd = estimated_cost_usd
    run.latency_ms = latency_ms
    run.error_message = redact_secrets(error_message) if error_message else None
    run.completed_at = utc_now()
    await db.commit()
    await event_bus.publish(
        run.event_id,
        "agent_run_completed",
        {
            "run_id": run.id,
            "agent_name": run.agent_name,
            "status": status,
            "cycle_number": run.cycle_number,
            "latency_ms": latency_ms,
            "output_summary": output_summary,
            "error_message": run.error_message,
        },
    )


async def _persist_plan_snapshot(
    db: AsyncSession,
    event: Event,
    blueprint: MastermindBlueprint,
    draft: WorkhorseDraft,
    validation: DeterministicValidationOutput,
    execution_mode: ExecutionMode,
    change_summary: str,
    actor: str,
) -> tuple[EventPlan, int]:
    """Persist or update the active EventPlan and append an immutable PlanVersion snapshot."""
    existing_plan_result = await db.execute(
        select(EventPlan).where(EventPlan.event_id == event.id)
    )
    plan = existing_plan_result.scalar_one_or_none()

    next_version = (event.current_version or 0) + 1
    prev_version = event.current_version or 0

    if plan is None:
        plan = EventPlan(
            event_id=event.id,
            version_number=next_version,
            readiness_status=validation.readiness_status.value,
            execution_mode=execution_mode.value,
            summary=draft.executive_summary,
            blueprint_json=blueprint.model_dump(),
            contingency_percent=draft.contingency_percent,
            contingency_amount=validation.contingency_amount,
            estimated_subtotal=validation.estimated_subtotal,
            estimated_total=validation.estimated_total,
            remaining_balance=validation.remaining_balance,
            validation_stale=False,
            last_validated_at=utc_now(),
        )
        db.add(plan)
        await db.flush()
    else:
        plan.version_number = next_version
        plan.readiness_status = validation.readiness_status.value
        plan.execution_mode = execution_mode.value
        plan.summary = draft.executive_summary
        plan.blueprint_json = blueprint.model_dump()
        plan.contingency_percent = draft.contingency_percent
        plan.contingency_amount = validation.contingency_amount
        plan.estimated_subtotal = validation.estimated_subtotal
        plan.estimated_total = validation.estimated_total
        plan.remaining_balance = validation.remaining_balance
        plan.validation_stale = False
        plan.last_validated_at = utc_now()

        for child_model in (
            ScheduleItem,
            BudgetItem,
            TaskDependency,
            ChecklistTask,
            ResourceAllocation,
            RiskRecord,
        ):
            await db.execute(delete(child_model).where(child_model.plan_id == plan.id))
        await db.flush()

    for idx, s in enumerate(draft.schedule):
        conflict_note = validation.schedule_conflict_indices.get(idx)
        db.add(
            ScheduleItem(
                plan_id=plan.id,
                title=s.title,
                description=s.description,
                track=s.track,
                start_time=s.start_time,
                end_time=s.end_time,
                duration_minutes=s.duration_minutes,
                owner_role=s.owner_role,
                evidence_status=s.evidence_status.value,
                has_conflict=conflict_note is not None,
                conflict_note=conflict_note,
                sort_order=idx,
            )
        )

    for b in draft.budget_items:
        computed_total = Decimal(str(b.quantity)) * Decimal(str(b.unit_cost))
        db.add(
            BudgetItem(
                plan_id=plan.id,
                category=b.category,
                item_name=b.item_name,
                quantity=b.quantity,
                unit=b.unit,
                unit_cost=Decimal(str(b.unit_cost)),
                total_cost=computed_total,
                is_variable_per_guest=b.is_variable_per_guest,
                evidence_status=b.evidence_status.value,
                notes=b.notes,
            )
        )

    code_to_task: dict[str, ChecklistTask] = {}
    for t in draft.checklist_tasks:
        task_row = ChecklistTask(
            plan_id=plan.id,
            task_code=t.task_code,
            title=t.title,
            description=t.description,
            priority=t.priority.value,
            assigned_role=t.assigned_role,
            due_offset_hours=t.due_offset_hours,
            due_date_label=t.due_date_label,
            acceptance_criteria=t.acceptance_criteria,
            status="PENDING",
            evidence_status=t.evidence_status.value,
        )
        db.add(task_row)
        code_to_task[t.task_code] = task_row
    await db.flush()

    for t in draft.checklist_tasks:
        task_row = code_to_task[t.task_code]
        for dep_code in t.depends_on:
            dep_row = code_to_task.get(dep_code)
            if dep_row is not None and dep_row.id != task_row.id:
                db.add(
                    TaskDependency(
                        plan_id=plan.id,
                        task_id=task_row.id,
                        depends_on_task_id=dep_row.id,
                    )
                )

    for r in draft.resources:
        db.add(
            ResourceAllocation(
                plan_id=plan.id,
                resource_name=r.resource_name,
                category=r.category,
                required_quantity=r.required_quantity,
                allocated_quantity=r.allocated_quantity,
                unit=r.unit,
                evidence_status=r.evidence_status.value,
                notes=r.notes,
            )
        )

    for risk in draft.risks:
        db.add(
            RiskRecord(
                plan_id=plan.id,
                title=risk.title,
                severity=risk.severity.value,
                category=risk.category,
                likelihood=risk.likelihood,
                mitigation=risk.mitigation,
                evidence_status=risk.evidence_status.value,
                source_agent="Workhorse",
                status="OPEN",
            )
        )

    # Persist deterministic validation rows for this version
    await db.execute(delete(ValidationResult).where(ValidationResult.event_id == event.id))
    for check in validation.checks:
        db.add(
            ValidationResult(
                event_id=event.id,
                plan_version=next_version,
                check_code=check.check_code,
                category=check.category,
                status=check.status.value,
                is_stale=False,
                message=check.message,
                details_json=check.details,
                validated_at=utc_now(),
            )
        )

    snapshot_payload = {
        "version": next_version,
        "readiness_status": validation.readiness_status.value,
        "execution_mode": execution_mode.value,
        "contingency_percent": draft.contingency_percent,
        "estimated_subtotal": float(validation.estimated_subtotal),
        "contingency_amount": float(validation.contingency_amount),
        "estimated_total": float(validation.estimated_total),
        "remaining_balance": float(validation.remaining_balance),
        "schedule_count": len(draft.schedule),
        "budget_item_count": len(draft.budget_items),
        "task_count": len(draft.checklist_tasks),
        "hard_fail_count": validation.hard_fail_count,
        "warning_count": validation.warning_count,
        "draft": draft.model_dump(),
    }
    db.add(
        PlanVersion(
            event_id=event.id,
            version_number=next_version,
            readiness_status=validation.readiness_status.value,
            snapshot_json=snapshot_payload,
            change_summary=change_summary,
            created_by=actor,
        )
    )
    db.add(
        RevisionHistory(
            event_id=event.id,
            from_version=prev_version,
            to_version=next_version,
            actor=actor,
            change_reason=change_summary,
            changed_fields_json=[
                {
                    "field": "plan_version",
                    "previous": prev_version,
                    "new": next_version,
                }
            ],
            impacted_components_json=["schedule", "budget", "checklist", "resources", "validation"],
            triggered_revalidation=True,
        )
    )

    event.current_version = next_version
    await db.commit()
    return plan, next_version


async def run_triad_workflow(
    db: AsyncSession,
    event_id: str,
    settings: Settings,
    max_revision_rounds: int | None = None,
    seed_demo_flaws: bool = True,
    provider_override: LLMProvider | None = None,
) -> OrchestrationResult:
    """Execute the full bounded Mastermind -> Workhorse -> Validator -> Devil's Advocate workflow."""
    correlation_id = str(uuid.uuid4())
    rounds_limit = max_revision_rounds or settings.max_revision_rounds
    provider = provider_override or get_llm_provider(settings)

    stmt = (
        select(Event)
        .options(selectinload(Event.requirements))
        .where(Event.id == event_id)
    )
    result = await db.execute(stmt)
    event = result.scalar_one_or_none()
    if event is None:
        raise ValueError(f"Event {event_id} not found.")

    event.status = "PLANNING"
    await _transition_state(
        db, event, WorkflowState.VALIDATING_INPUT, correlation_id, "Validating prompt safety and event inputs."
    )

    # Prompt injection check across untrusted user fields
    text_fields = [
        event.name,
        event.event_type,
        event.description or "",
        event.additional_constraints or "",
        *[f"{r.title} {r.description}" for r in event.requirements],
    ]
    for txt in text_fields:
        guard = validate_prompt_input(txt)
        if not guard.is_safe:
            event.status = "FAILED"
            await _transition_state(
                db,
                event,
                WorkflowState.FAILED,
                correlation_id,
                f"Input rejected by prompt guard ({', '.join(guard.matched_rules)}).",
            )
            return OrchestrationResult(
                event_id=event.id,
                correlation_id=correlation_id,
                workflow_state=WorkflowState.FAILED,
                readiness_status=None,
                execution_mode=provider.execution_mode,
                cycles_executed=0,
                message=f"Unsafe input detected: {', '.join(guard.matched_rules)}",
            )

    brief = _build_brief_context(event, seed_demo_flaws=seed_demo_flaws)
    validation_event = _validation_input_from_event(event)

    # Clear prior cycle reviews for fresh generation run
    await db.execute(delete(AgentReview).where(AgentReview.event_id == event.id))
    await db.commit()

    # Step 2: Mastermind
    mm_run = await _start_agent_run(
        db,
        event.id,
        correlation_id,
        cycle_number=1,
        agent_name="Mastermind",
        operation="Decompose requirements & create execution blueprint",
        workflow_state=WorkflowState.MASTERMINDED,
        execution_mode=provider.execution_mode,
        provider_name=provider.provider_name,
        model_name=provider.model_name,
        input_summary={"event_type": event.event_type, "guests": event.expected_attendance},
    )
    try:
        mm_res: AgentCallResult = await provider.run_mastermind(brief)
        blueprint: MastermindBlueprint = mm_res.parsed
        await _finish_agent_run(
            db,
            mm_run,
            status="COMPLETED",
            output_summary={
                "work_packages": len(blueprint.work_packages),
                "constraints": len(blueprint.classified_constraints),
                "missing_information": blueprint.missing_information,
            },
            tokens_used=mm_res.tokens_used,
            estimated_cost_usd=mm_res.estimated_cost_usd,
            latency_ms=mm_res.latency_ms,
        )
    except Exception as exc:
        logger.exception("Mastermind failed", extra={"event_id": event.id, "correlation_id": correlation_id})
        await _finish_agent_run(db, mm_run, status="FAILED", output_summary={}, error_message=str(exc))
        event.status = "FAILED"
        await _transition_state(db, event, WorkflowState.FAILED, correlation_id, "Mastermind execution failed.")
        return OrchestrationResult(
            event_id=event.id,
            correlation_id=correlation_id,
            workflow_state=WorkflowState.FAILED,
            readiness_status=None,
            execution_mode=provider.execution_mode,
            cycles_executed=0,
            message="Mastermind failed to generate execution blueprint.",
        )

    await _transition_state(
        db, event, WorkflowState.MASTERMINDED, correlation_id, "Execution blueprint created."
    )

    prior_draft: WorkhorseDraft | None = None
    open_findings_dicts: list[dict[str, Any]] = []
    validation_dicts: list[dict[str, Any]] = []
    cycles_executed = 0
    latest_validation: DeterministicValidationOutput | None = None
    latest_report: DevilsAdvocateReport | None = None

    for cycle in range(1, rounds_limit + 1):
        cycles_executed = cycle
        await _transition_state(
            db,
            event,
            WorkflowState.WORKHORSE_EXECUTING,
            correlation_id,
            f"Workhorse {'revising' if cycle > 1 else 'generating'} deliverables (cycle {cycle}/{rounds_limit}).",
        )

        wh_run = await _start_agent_run(
            db,
            event.id,
            correlation_id,
            cycle_number=cycle,
            agent_name="Workhorse",
            operation=(
                f"Revise flagged deliverables (round {cycle})"
                if cycle > 1
                else "Generate schedule, budget, checklist & resources"
            ),
            workflow_state=WorkflowState.WORKHORSE_EXECUTING,
            execution_mode=provider.execution_mode,
            provider_name=provider.provider_name,
            model_name=provider.model_name,
            input_summary={
                "cycle": cycle,
                "open_findings_count": len(open_findings_dicts),
            },
        )
        try:
            wh_res = await provider.run_workhorse(
                brief=brief,
                blueprint=blueprint,
                cycle_number=cycle,
                prior_draft=prior_draft,
                findings=open_findings_dicts or None,
                validation_checks=validation_dicts or None,
            )
            draft: WorkhorseDraft = wh_res.parsed
            prior_draft = draft
            await _finish_agent_run(
                db,
                wh_run,
                status="COMPLETED",
                output_summary={
                    "schedule_items": len(draft.schedule),
                    "budget_items": len(draft.budget_items),
                    "checklist_tasks": len(draft.checklist_tasks),
                    "contingency_percent": draft.contingency_percent,
                    "revision_notes": draft.revision_notes,
                },
                tokens_used=wh_res.tokens_used,
                estimated_cost_usd=wh_res.estimated_cost_usd,
                latency_ms=wh_res.latency_ms,
            )
        except Exception as exc:
            logger.exception("Workhorse failed", extra={"event_id": event.id, "correlation_id": correlation_id})
            await _finish_agent_run(db, wh_run, status="FAILED", output_summary={}, error_message=str(exc))
            event.status = "FAILED"
            await _transition_state(db, event, WorkflowState.FAILED, correlation_id, "Workhorse execution failed.")
            return OrchestrationResult(
                event_id=event.id,
                correlation_id=correlation_id,
                workflow_state=WorkflowState.FAILED,
                readiness_status=None,
                execution_mode=provider.execution_mode,
                cycles_executed=cycles_executed,
                message="Workhorse failed during execution.",
            )

        # Step 4: Deterministic Validation
        await _transition_state(
            db,
            event,
            WorkflowState.DETERMINISTIC_VALIDATION,
            correlation_id,
            f"Running deterministic validation engine (cycle {cycle}).",
        )
        t_val = time.monotonic()
        val_run = await _start_agent_run(
            db,
            event.id,
            correlation_id,
            cycle_number=cycle,
            agent_name="DeterministicValidator",
            operation="Verify arithmetic, overlaps, capacity, DAG & catering",
            workflow_state=WorkflowState.DETERMINISTIC_VALIDATION,
            execution_mode=ExecutionMode.DEMO_FIXTURE if provider.execution_mode == ExecutionMode.DEMO_FIXTURE else ExecutionMode.LIVE_LLM,
            provider_name="deterministic-python",
            model_name="networkx+decimal-v1",
            input_summary={"cycle": cycle},
        )
        latest_validation = validate_event_plan_deterministically(
            event=validation_event,
            contingency_percent=draft.contingency_percent,
            schedule_items=[s.model_dump(mode="json") for s in draft.schedule],
            budget_items=[b.model_dump(mode="json") for b in draft.budget_items],
            checklist_tasks=[t.model_dump(mode="json") for t in draft.checklist_tasks],
            resources=[r.model_dump(mode="json") for r in draft.resources],
        )
        validation_dicts = [
            {
                "check_code": c.check_code,
                "category": c.category,
                "status": c.status.value,
                "message": c.message,
                "details": c.details,
            }
            for c in latest_validation.checks
        ]
        await _finish_agent_run(
            db,
            val_run,
            status="COMPLETED",
            output_summary={
                "readiness_status": latest_validation.readiness_status.value,
                "hard_fail_count": latest_validation.hard_fail_count,
                "warning_count": latest_validation.warning_count,
                "passed_count": latest_validation.passed_count,
                "estimated_total": float(latest_validation.estimated_total),
            },
            latency_ms=max(1, int((time.monotonic() - t_val) * 1000)),
        )

        # Persist versioned snapshot for this cycle so revision history captures Workhorse drafts & fixes
        change_summary = (
            draft.revision_notes
            if cycle > 1 and draft.revision_notes
            else f"Initial Workhorse generation (cycle {cycle})."
        )
        plan, _ver = await _persist_plan_snapshot(
            db=db,
            event=event,
            blueprint=blueprint,
            draft=draft,
            validation=latest_validation,
            execution_mode=provider.execution_mode,
            change_summary=change_summary,
            actor="Workhorse",
        )

        # Step 5: Devil's Advocate Independent Review
        await _transition_state(
            db,
            event,
            WorkflowState.DEVILS_ADVOCATE_REVIEW,
            correlation_id,
            f"Devil's Advocate auditing plan (cycle {cycle}).",
        )
        da_run = await _start_agent_run(
            db,
            event.id,
            correlation_id,
            cycle_number=cycle,
            agent_name="DevilsAdvocate",
            operation=f"Adversarial review of plan v{_ver}",
            workflow_state=WorkflowState.DEVILS_ADVOCATE_REVIEW,
            execution_mode=provider.execution_mode,
            provider_name=provider.provider_name,
            model_name=provider.model_name,
            input_summary={"cycle": cycle, "plan_version": _ver},
        )
        try:
            da_res = await provider.run_devils_advocate(
                brief=brief,
                blueprint=blueprint,
                draft=draft,
                validation_checks=validation_dicts,
                cycle_number=cycle,
            )
            latest_report = da_res.parsed
            await _finish_agent_run(
                db,
                da_run,
                status="COMPLETED",
                output_summary={
                    "approved": latest_report.approved,
                    "finding_count": len(latest_report.findings),
                    "overall_assessment": latest_report.overall_assessment,
                },
                tokens_used=da_res.tokens_used,
                estimated_cost_usd=da_res.estimated_cost_usd,
                latency_ms=da_res.latency_ms,
            )
        except Exception as exc:
            logger.exception("Devil's Advocate failed", extra={"event_id": event.id, "correlation_id": correlation_id})
            await _finish_agent_run(db, da_run, status="FAILED", output_summary={}, error_message=str(exc))
            event.status = "FAILED"
            await _transition_state(
                db, event, WorkflowState.FAILED, correlation_id, "Devil's Advocate review failed."
            )
            return OrchestrationResult(
                event_id=event.id,
                correlation_id=correlation_id,
                workflow_state=WorkflowState.FAILED,
                readiness_status=PlanReadinessStatus.BLOCKED,
                execution_mode=provider.execution_mode,
                cycles_executed=cycles_executed,
                message="Devil's Advocate failed during review.",
            )

        # Persist Devil's Advocate findings
        open_findings_dicts = []
        for f in latest_report.findings:
            review_row = AgentReview(
                event_id=event.id,
                agent_run_id=da_run.id,
                cycle_number=cycle,
                finding_code=f.finding_code,
                severity=f.severity.value,
                affected_component=f.affected_component,
                title=f.title,
                evidence=f.evidence,
                explanation=f.explanation,
                suggested_correction=f.suggested_correction,
                resolution_status=ResolutionStatus.OPEN.value,
            )
            db.add(review_row)
            open_findings_dicts.append(f.model_dump())

        # Resolve prior cycle's OPEN findings if this cycle no longer flags those finding codes
        current_codes = {f.finding_code for f in latest_report.findings}
        prior_open_stmt = select(AgentReview).where(
            AgentReview.event_id == event.id,
            AgentReview.cycle_number < cycle,
            AgentReview.resolution_status == ResolutionStatus.OPEN.value,
        )
        prior_open = (await db.execute(prior_open_stmt)).scalars().all()
        for prev_review in prior_open:
            if prev_review.finding_code not in current_codes:
                prev_review.resolution_status = ResolutionStatus.RESOLVED.value
                prev_review.resolved_at = utc_now()
        await db.commit()

        # Check acceptance conditions:
        # Must satisfy BOTH Devil's Advocate approval AND zero HARD_FAIL deterministic checks
        needs_revision = (
            not latest_report.approved
            or latest_validation.readiness_status == PlanReadinessStatus.BLOCKED
        )

        if not needs_revision:
            # Mark any remaining LOW/MEDIUM findings only as open if non-blocking, and finalize
            final_readiness = latest_validation.readiness_status
            plan.readiness_status = final_readiness.value
            event.status = final_readiness.value
            await _transition_state(
                db,
                event,
                WorkflowState.FINALIZED,
                correlation_id,
                f"Plan finalized as {final_readiness.value} after {cycle} cycle(s).",
            )
            return OrchestrationResult(
                event_id=event.id,
                correlation_id=correlation_id,
                workflow_state=WorkflowState.FINALIZED,
                readiness_status=final_readiness,
                execution_mode=provider.execution_mode,
                cycles_executed=cycles_executed,
                message=f"Plan finalized with status {final_readiness.value} in {cycle} cycle(s).",
            )

        if cycle < rounds_limit:
            await _transition_state(
                db,
                event,
                WorkflowState.REVISION_REQUIRED,
                correlation_id,
                f"Devil's Advocate flagged {len(latest_report.findings)} issue(s); sending back to Workhorse.",
            )
        else:
            # Exhausted bounded correction rounds -> mark unresolved findings and BLOCK plan
            remaining_open = (
                await db.execute(
                    select(AgentReview).where(
                        AgentReview.event_id == event.id,
                        AgentReview.resolution_status == ResolutionStatus.OPEN.value,
                    )
                )
            ).scalars().all()
            for item in remaining_open:
                item.resolution_status = ResolutionStatus.UNRESOLVED.value

            # Add high/critical risks from unresolved findings into RiskRecord
            for f in latest_report.findings:
                if f.severity in {Severity.CRITICAL, Severity.HIGH}:
                    db.add(
                        RiskRecord(
                            plan_id=plan.id,
                            title=f.title,
                            severity=f.severity.value,
                            category=f.affected_component.title(),
                            likelihood="HIGH",
                            mitigation=f.suggested_correction,
                            evidence_status="SYSTEM_CALCULATED",
                            source_agent="DevilsAdvocate",
                            status="OPEN",
                        )
                    )

            plan.readiness_status = PlanReadinessStatus.BLOCKED.value
            event.status = PlanReadinessStatus.BLOCKED.value
            await _transition_state(
                db,
                event,
                WorkflowState.BLOCKED,
                correlation_id,
                f"Plan blocked after {rounds_limit} revision rounds due to unresolved hard constraints.",
            )
            return OrchestrationResult(
                event_id=event.id,
                correlation_id=correlation_id,
                workflow_state=WorkflowState.BLOCKED,
                readiness_status=PlanReadinessStatus.BLOCKED,
                execution_mode=provider.execution_mode,
                cycles_executed=cycles_executed,
                message=(
                    f"Plan is BLOCKED after {rounds_limit} correction cycle(s): "
                    f"{latest_validation.hard_fail_count} hard failure(s) remain."
                ),
            )

    # Defensive fallback
    return OrchestrationResult(
        event_id=event.id,
        correlation_id=correlation_id,
        workflow_state=WorkflowState.BLOCKED,
        readiness_status=PlanReadinessStatus.BLOCKED,
        execution_mode=provider.execution_mode,
        cycles_executed=cycles_executed,
        message="Workflow terminated without reaching readiness.",
    )
