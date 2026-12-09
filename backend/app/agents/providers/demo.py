"""Deterministic, fixture-backed demo provider (requires zero external API keys)."""

from __future__ import annotations

from typing import Any

from app.agents.providers.base import AgentCallResult, EventBriefContext, LLMProvider
from app.schemas.agents import (
    BlueprintTask,
    BudgetEntryDraft,
    ChecklistTaskDraft,
    ClassifiedConstraint,
    DevilsAdvocateReport,
    MastermindBlueprint,
    ResourceEntryDraft,
    ReviewFindingDraft,
    RiskEntryDraft,
    ScheduleEntryDraft,
    WorkhorseDraft,
)
from app.schemas.common import EvidenceStatus, ExecutionMode, RequirementPriority, Severity


def _to_minutes(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def _to_hhmm(minutes: int) -> str:
    h = max(0, min(23, minutes // 60))
    m = minutes % 60
    return f"{h:02d}:{m:02d}"


class DeterministicDemoProvider(LLMProvider):
    """Rule-sensitive deterministic provider for offline testing and reproducible demos."""

    provider_name = "demo"
    model_name = "triad-deterministic-demo-v1"
    execution_mode = ExecutionMode.DEMO_FIXTURE

    async def run_mastermind(self, brief: EventBriefContext) -> AgentCallResult:
        constraints: list[ClassifiedConstraint] = [
            ClassifiedConstraint(
                title=f"Budget ceiling of {brief.currency} {brief.budget_ceiling:,.2f}",
                category="budget",
                priority=RequirementPriority.HARD_CONSTRAINT,
                evidence_status=EvidenceStatus.USER_PROVIDED,
                rationale="User-specified maximum expenditure including contingency.",
            ),
            ClassifiedConstraint(
                title=f"Accommodate {brief.expected_attendance} expected guests",
                category="attendance",
                priority=RequirementPriority.HARD_CONSTRAINT,
                evidence_status=EvidenceStatus.USER_PROVIDED,
                rationale="Drives catering quantities, seating, badges, and safety staffing.",
            ),
        ]

        missing_info: list[str] = []
        if brief.venue_capacity is None:
            missing_info.append("Confirmed venue seating capacity and fire-code limit.")
            constraints.append(
                ClassifiedConstraint(
                    title="Venue capacity confirmation",
                    category="venue",
                    priority=RequirementPriority.UNRESOLVED_REQUIREMENT,
                    evidence_status=EvidenceStatus.REQUIRES_CONFIRMATION,
                    rationale="No venue capacity provided in brief; must be verified before booking.",
                )
            )
        else:
            constraints.append(
                ClassifiedConstraint(
                    title=f"Venue capacity limit ({brief.venue_capacity} pax)",
                    category="venue",
                    priority=RequirementPriority.HARD_CONSTRAINT,
                    evidence_status=EvidenceStatus.USER_PROVIDED,
                    rationale="Confirmed physical venue capacity ceiling.",
                )
            )

        if not brief.venue_name:
            missing_info.append("Confirmed venue name and street address.")

        for req in brief.requirements:
            constraints.append(
                ClassifiedConstraint(
                    title=req.get("title", "Custom requirement"),
                    category=req.get("category", "general"),
                    priority=RequirementPriority(req.get("priority", "HARD_CONSTRAINT")),
                    evidence_status=EvidenceStatus(req.get("evidence_status", "USER_PROVIDED")),
                    rationale=req.get("description", "")[:400],
                )
            )

        tasks = [
            BlueprintTask(
                task_code="T-01",
                title="Confirm venue hold, floor plan & fire-safety capacity",
                description="Verify physical capacity, accessibility, power drops, and signed hold.",
                priority=Severity.CRITICAL,
                assigned_role="Venue & Facilities Lead",
                due_offset_hours=168,
                depends_on=[],
                acceptance_criteria=f"Written capacity confirmation >= {brief.expected_attendance} guests.",
            ),
            BlueprintTask(
                task_code="T-02",
                title="Lock event schedule & speaker/session run-of-show",
                description="Finalize stage tracks, transition buffers, and speaker arrival times.",
                priority=Severity.HIGH,
                assigned_role="Program Director",
                due_offset_hours=120,
                depends_on=["T-01"],
                acceptance_criteria="Zero overlapping tracks and complete speaker confirmations.",
            ),
            BlueprintTask(
                task_code="T-03",
                title="Finalize catering headcount, dietary split & service layout",
                description="Confirm per-guest meals, hydration stations, and buffer portions.",
                priority=Severity.CRITICAL,
                assigned_role="Catering Coordinator",
                due_offset_hours=72,
                depends_on=["T-01"],
                acceptance_criteria=f"Confirmed catering order >= {brief.expected_attendance} portions.",
            ),
            BlueprintTask(
                task_code="T-04",
                title="Procure AV rig, microphones, projection & backup power",
                description="Confirm PA system, podium/lapel mics, HDMI switchers, and power backup.",
                priority=Severity.HIGH,
                assigned_role="AV & Technical Lead",
                due_offset_hours=72,
                depends_on=["T-01", "T-02"],
                acceptance_criteria="Equipment list signed off and backup cables included.",
            ),
            BlueprintTask(
                task_code="T-05",
                title="Prepare registration desk, attendee badges & check-in flow",
                description="Print QR/name badges and provision check-in volunteers.",
                priority=Severity.MEDIUM,
                assigned_role="Registration Lead",
                due_offset_hours=48,
                depends_on=["T-02"],
                acceptance_criteria=f"Check-in badges ready for {brief.expected_attendance} guests.",
            ),
            BlueprintTask(
                task_code="T-06",
                title="Conduct AV soundcheck & full technical rehearsal",
                description="Test slide decks, mics, livestream feed, and stage cues on-site.",
                priority=Severity.HIGH,
                assigned_role="AV & Technical Lead",
                due_offset_hours=4,
                depends_on=["T-04"],
                acceptance_criteria="Zero audio feedback and verified slide transitions.",
            ),
            BlueprintTask(
                task_code="T-07",
                title="Execute safety briefing, first-aid station & crowd marshals",
                description="Brief security/volunteers on emergency exits, first-aid kit, and flow.",
                priority=Severity.CRITICAL,
                assigned_role="Safety & Operations Lead",
                due_offset_hours=2,
                depends_on=["T-01"],
                acceptance_criteria="Emergency exits unobstructed and medical kit positioned.",
            ),
            BlueprintTask(
                task_code="T-08",
                title="Post-event teardown, vendor sign-off & waste clearance",
                description="Strike AV gear, reconcile rental inventory, and restore venue condition.",
                priority=Severity.MEDIUM,
                assigned_role="Operations Lead",
                due_offset_hours=0,
                depends_on=["T-06", "T-07"],
                acceptance_criteria="Venue handover checklist signed by facility manager.",
            ),
        ]

        blueprint = MastermindBlueprint(
            strategic_summary=(
                f"Execution blueprint for '{brief.name}' ({brief.event_type}) targeting "
                f"{brief.expected_attendance} guests within a {brief.currency} {brief.budget_ceiling:,.2f} "
                f"ceiling on {brief.event_date}. Work decomposed into 8 dependency-ordered packages "
                f"with a 10% contingency reserve target."
            ),
            missing_information=missing_info,
            classified_constraints=constraints,
            work_packages=tasks,
            recommended_contingency_percent=10.0,
            key_risks_to_watch=[
                "Catering under-provisioning or late dietary count updates",
                "Track overlap or insufficient transition buffer between sessions",
                "AV failure during opening keynote without prior technical rehearsal",
                "Unverified vendor quotes pushing total expenditure past ceiling",
            ],
        )

        return AgentCallResult(
            parsed=blueprint,
            tokens_used=840,
            estimated_cost_usd=0.0,
            latency_ms=45,
            provider_name=self.provider_name,
            model_name=self.model_name,
            execution_mode=self.execution_mode,
        )

    async def run_workhorse(
        self,
        brief: EventBriefContext,
        blueprint: MastermindBlueprint,
        cycle_number: int,
        prior_draft: WorkhorseDraft | None = None,
        findings: list[dict[str, Any]] | None = None,
        validation_checks: list[dict[str, Any]] | None = None,
    ) -> AgentCallResult:
        guests = brief.expected_attendance
        ceiling = brief.budget_ceiling
        introduce_flaws = brief.seed_demo_flaws and cycle_number == 1

        start_m = _to_minutes(brief.start_time or "09:00")
        end_m = _to_minutes(brief.end_time or "18:00")
        total_window = max(180, end_m - start_m)

        # Calibrate realistic unit prices relative to currency/budget while respecting realistic floors
        # For INR college tech summit (200 guests, 75,000): 180/guest catering + 30/guest badges + fixed costs fits 75,000.
        # For USD/other currencies or tight budgets, scale sensibly without going below realistic minimums.
        if brief.currency.upper() == "INR":
            catering_unit = 180.0
            badge_unit = 30.0
            venue_cost = min(12000.0, max(5000.0, round(ceiling * 0.16, 2)))
            av_cost = min(9500.0, max(4000.0, round(ceiling * 0.125, 2)))
            signage_cost = min(3500.0, max(1500.0, round(ceiling * 0.045, 2)))
        else:
            catering_unit = 22.0
            badge_unit = 4.0
            venue_cost = min(1800.0, max(600.0, round(ceiling * 0.18, 2)))
            av_cost = min(1200.0, max(400.0, round(ceiling * 0.14, 2)))
            signage_cost = min(450.0, max(150.0, round(ceiling * 0.05, 2)))

        catering_qty = float(max(1, int(guests * 0.80))) if introduce_flaws else float(guests)
        seating_alloc = float(max(1, int(guests * 0.85))) if introduce_flaws else float(guests)
        contingency_pct = 4.0 if introduce_flaws else 10.0

        venue_evidence = (
            EvidenceStatus.USER_PROVIDED
            if brief.venue_name and brief.venue_capacity
            else EvidenceStatus.REQUIRES_CONFIRMATION
        )

        budget_items = [
            BudgetEntryDraft(
                category="Venue & Facilities",
                item_name=brief.venue_name or "Primary Event Hall & Seating Setup",
                quantity=1.0,
                unit="booking",
                unit_cost=venue_cost,
                total_cost=round(1.0 * venue_cost, 2),
                is_variable_per_guest=False,
                evidence_status=venue_evidence,
                notes="Includes main hall access, tables, and standard seating layout.",
            ),
            BudgetEntryDraft(
                category="AV & Production",
                item_name="PA Sound System, Microphones & Projection Rig",
                quantity=1.0,
                unit="package",
                unit_cost=av_cost,
                total_cost=round(1.0 * av_cost, 2),
                is_variable_per_guest=False,
                evidence_status=EvidenceStatus.AI_ESTIMATED,
                notes="Includes 2 wireless mics, stage PA, projector, and technician.",
            ),
            BudgetEntryDraft(
                category="Catering",
                item_name="Attendee Meals & Tea/Coffee Refreshments",
                quantity=catering_qty,
                unit="plates",
                unit_cost=catering_unit,
                total_cost=round(catering_qty * catering_unit, 2),
                is_variable_per_guest=True,
                evidence_status=EvidenceStatus.AI_ESTIMATED,
                notes="Per-guest lunch box + 2 beverage breaks.",
            ),
            BudgetEntryDraft(
                category="Registration & Print",
                item_name="Attendee Badges, Lanyards & Welcome Kits",
                quantity=float(guests),
                unit="kits",
                unit_cost=badge_unit,
                total_cost=round(float(guests) * badge_unit, 2),
                is_variable_per_guest=True,
                evidence_status=EvidenceStatus.AI_ESTIMATED,
                notes="Printed ID badge, lanyard, and schedule insert.",
            ),
            BudgetEntryDraft(
                category="Operations & Signage",
                item_name="Directional Signage, Speaker Hospitality & First-Aid Kit",
                quantity=1.0,
                unit="lot",
                unit_cost=signage_cost,
                total_cost=round(1.0 * signage_cost, 2),
                is_variable_per_guest=False,
                evidence_status=EvidenceStatus.AI_ESTIMATED,
                notes="Standees, backstage water/snacks, and medical kit.",
            ),
        ]

        # Schedule: seed a realistic Main Stage overlap in cycle 1 if introduce_flaws
        t_reg_start = start_m
        t_reg_end = min(end_m - 60, t_reg_start + 60)
        t_key_start = t_reg_end
        t_key_end = min(end_m - 30, t_key_start + 75)

        if introduce_flaws:
            # Deliberate overlap on Main Stage!
            t_ws_start = t_key_start + 30
            t_ws_end = min(end_m - 15, t_ws_start + 75)
            ws_track = "Main Stage"
        else:
            # Fixed: clean 15-min transition buffer on Main Stage
            t_ws_start = min(end_m - 60, t_key_end + 15)
            t_ws_end = min(end_m - 30, t_ws_start + 75)
            ws_track = "Main Stage"

        t_lunch_start = min(end_m - 45, t_ws_end + 10)
        t_lunch_end = min(end_m - 20, t_lunch_start + 50)
        t_closing_start = max(t_lunch_end + 10, end_m - 45)
        t_closing_end = end_m

        schedule = [
            ScheduleEntryDraft(
                title="Setup, AV Soundcheck & Volunteer Briefing",
                description="Final stage check, mic test, and registration desk readiness.",
                track="Logistics",
                start_time=_to_hhmm(max(0, t_reg_start - 45)),
                end_time=_to_hhmm(t_reg_start),
                duration_minutes=max(15, t_reg_start - max(0, t_reg_start - 45)),
                owner_role="Operations Lead",
                evidence_status=EvidenceStatus.AI_ESTIMATED,
            ),
            ScheduleEntryDraft(
                title="Attendee Check-In & Badge Distribution",
                description="QR scan registration and welcome coffee service.",
                track="Registration",
                start_time=_to_hhmm(t_reg_start),
                end_time=_to_hhmm(t_reg_end),
                duration_minutes=max(15, t_reg_end - t_reg_start),
                owner_role="Registration Lead",
                evidence_status=EvidenceStatus.AI_ESTIMATED,
            ),
            ScheduleEntryDraft(
                title="Opening Keynote & Industry Panel",
                description=f"Welcome address and main session for {brief.name}.",
                track="Main Stage",
                start_time=_to_hhmm(t_key_start),
                end_time=_to_hhmm(t_key_end),
                duration_minutes=max(15, t_key_end - t_key_start),
                owner_role="Program Director",
                evidence_status=EvidenceStatus.AI_ESTIMATED,
            ),
            ScheduleEntryDraft(
                title="Featured Technical Track / Interactive Session",
                description="Core breakout/workshop aligned with primary event theme.",
                track=ws_track,
                start_time=_to_hhmm(t_ws_start),
                end_time=_to_hhmm(t_ws_end),
                duration_minutes=max(15, t_ws_end - t_ws_start),
                owner_role="Program Director",
                evidence_status=EvidenceStatus.AI_ESTIMATED,
            ),
            ScheduleEntryDraft(
                title="Networking Lunch & Expo Showcase",
                description="Staggered catering service and sponsor/demo booths.",
                track="Dining Hall",
                start_time=_to_hhmm(t_lunch_start),
                end_time=_to_hhmm(t_lunch_end),
                duration_minutes=max(15, t_lunch_end - t_lunch_start),
                owner_role="Catering Coordinator",
                evidence_status=EvidenceStatus.AI_ESTIMATED,
            ),
            ScheduleEntryDraft(
                title="Closing Remarks, Awards & Teardown",
                description="Wrap-up announcements followed by facility teardown.",
                track="Main Stage",
                start_time=_to_hhmm(t_closing_start),
                end_time=_to_hhmm(t_closing_end),
                duration_minutes=max(15, t_closing_end - t_closing_start),
                owner_role="Operations Lead",
                evidence_status=EvidenceStatus.AI_ESTIMATED,
            ),
        ]

        # Checklist tasks: omit AV rehearsal and Safety in cycle 1 if introduce_flaws
        checklist_tasks = []
        for wp in blueprint.work_packages:
            if introduce_flaws and wp.task_code in {"T-06", "T-07"}:
                continue
            deps = [d for d in wp.depends_on if not (introduce_flaws and d in {"T-06", "T-07"})]
            checklist_tasks.append(
                ChecklistTaskDraft(
                    task_code=wp.task_code,
                    title=wp.title,
                    description=wp.description,
                    priority=wp.priority,
                    assigned_role=wp.assigned_role,
                    due_offset_hours=wp.due_offset_hours,
                    due_date_label=f"T-{wp.due_offset_hours}h" if wp.due_offset_hours > 0 else "Event End",
                    depends_on=deps,
                    acceptance_criteria=wp.acceptance_criteria,
                    evidence_status=EvidenceStatus.AI_ESTIMATED,
                )
            )

        resources = [
            ResourceEntryDraft(
                resource_name="Guest Seating (Chairs)",
                category="Venue & Furniture",
                required_quantity=float(guests),
                allocated_quantity=seating_alloc,
                unit="chairs",
                evidence_status=EvidenceStatus.SYSTEM_CALCULATED,
                notes="1:1 seating ratio required for main session.",
            ),
            ResourceEntryDraft(
                resource_name="Catering Meal Servings",
                category="Catering",
                required_quantity=float(guests),
                allocated_quantity=catering_qty,
                unit="plates",
                evidence_status=EvidenceStatus.SYSTEM_CALCULATED,
                notes="Matched to catering budget line item.",
            ),
            ResourceEntryDraft(
                resource_name="Wireless & Podium Microphones",
                category="AV Equipment",
                required_quantity=3.0,
                allocated_quantity=3.0,
                unit="mics",
                evidence_status=EvidenceStatus.AI_ESTIMATED,
                notes="2 handheld + 1 podium mic with spare batteries.",
            ),
            ResourceEntryDraft(
                resource_name="Event Volunteers & Floor Marshals",
                category="Staffing",
                required_quantity=float(max(4, round(guests / 25))),
                allocated_quantity=float(max(4, round(guests / 25))),
                unit="staff",
                evidence_status=EvidenceStatus.SYSTEM_CALCULATED,
                notes="1 marshal per 25 guests across entry, stage, and dining.",
            ),
        ]

        risks = [
            RiskEntryDraft(
                title="Vendor quote variance above AI-estimated pricing",
                severity=Severity.MEDIUM,
                category="Budget",
                likelihood="MEDIUM",
                mitigation="Lock written vendor quotes 14 days prior and retain 10% contingency.",
                evidence_status=EvidenceStatus.AI_ESTIMATED,
            ),
            RiskEntryDraft(
                title="Check-in queue bottleneck at opening hour",
                severity=Severity.MEDIUM,
                category="Operations",
                likelihood="MEDIUM",
                mitigation="Split check-in into 2 alphabetical/QR lanes 45 minutes before keynote.",
                evidence_status=EvidenceStatus.AI_ESTIMATED,
            ),
        ]

        revision_notes = ""
        if cycle_number > 1:
            revision_notes = (
                f"Revision cycle {cycle_number}: Increased catering plates from {int(guests * 0.80)} to {guests}, "
                f"increased guest seating to {guests}, resolved Main Stage track overlap with a 15-minute transition "
                "buffer, restored contingency reserve to 10.0%, and added AV rehearsal (T-06) and Safety readiness (T-07)."
            )

        draft = WorkhorseDraft(
            executive_summary=(
                f"Operational execution plan for '{brief.name}' covering {len(schedule)} schedule blocks, "
                f"{len(budget_items)} itemized budget categories, {len(checklist_tasks)} dependency-linked tasks, "
                f"and {len(resources)} core resource allocations for {guests} attendees "
                f"(total window {total_window} mins)."
            ),
            contingency_percent=contingency_pct,
            schedule=schedule,
            budget_items=budget_items,
            checklist_tasks=checklist_tasks,
            resources=resources,
            risks=risks,
            revision_notes=revision_notes,
        )

        return AgentCallResult(
            parsed=draft,
            tokens_used=1420,
            estimated_cost_usd=0.0,
            latency_ms=65,
            provider_name=self.provider_name,
            model_name=self.model_name,
            execution_mode=self.execution_mode,
        )

    async def run_devils_advocate(
        self,
        brief: EventBriefContext,
        blueprint: MastermindBlueprint,
        draft: WorkhorseDraft,
        validation_checks: list[dict[str, Any]],
        cycle_number: int,
    ) -> AgentCallResult:
        findings: list[ReviewFindingDraft] = []
        guests = brief.expected_attendance

        # 1. Inspect deterministic check results directly (no blind approval!)
        for check in validation_checks:
            code = check.get("check_code", "")
            status = check.get("status", "")
            msg = check.get("message", "")
            if status == "HARD_FAIL":
                component = {
                    "budget": "budget",
                    "schedule": "schedule",
                    "dependencies": "checklist",
                    "resources": "resources",
                    "venue": "venue",
                    "catering": "budget",
                    "checklist": "checklist",
                    "integrity": "constraints",
                }.get(check.get("category", "constraints"), "constraints")

                suggestion_map = {
                    "CATERING_QUANTITIES": f"Increase catering quantity to at least {guests} portions and recalculate subtotal.",
                    "SCHEDULE_OVERLAPS": "Shift conflicting session times or assign an independent track with a >=15-minute changeover buffer.",
                    "CONTINGENCY_ADEQUACY": "Raise contingency_percent to at least 10.0% while keeping total within budget_ceiling.",
                    "BUDGET_CEILING": "Reduce discretionary fixed/unit costs or escalate to user that budget ceiling is mathematically insufficient.",
                    "RESOURCE_SUFFICIENCY": "Increase allocated resource quantities (including guest seating) to match required headcount.",
                    "CHECKLIST_COMPLETENESS": "Add missing Safety & Emergency Readiness and AV Technical Rehearsal tasks to checklist.",
                    "VENUE_CAPACITY": "Select a larger venue or reduce expected attendance to fit confirmed venue capacity.",
                }
                findings.append(
                    ReviewFindingDraft(
                        finding_code=f"DA-{code}",
                        severity=Severity.CRITICAL,
                        affected_component=component,  # type: ignore[arg-type]
                        title=f"Hard Constraint Violation: {code.replace('_', ' ').title()}",
                        evidence=msg,
                        explanation=(
                            "Executing this plan as drafted will cause an operational failure or hard constraint "
                            "breach during live event delivery."
                        ),
                        suggested_correction=suggestion_map.get(
                            code, "Resolve the deterministic constraint failure and revalidate."
                        ),
                    )
                )
            elif status == "WARNING" and code == "CHECKLIST_COMPLETENESS":
                findings.append(
                    ReviewFindingDraft(
                        finding_code="DA-MISSING-PREP-TASKS",
                        severity=Severity.HIGH,
                        affected_component="checklist",
                        title="Missing Critical Rehearsal / Readiness Tasks",
                        evidence=msg,
                        explanation=(
                            "Events of this scale require explicit pre-event AV rehearsal and safety briefings "
                            "to avoid opening-hour delays."
                        ),
                        suggested_correction="Include dedicated AV soundcheck (T-06) and Safety briefing (T-07) tasks.",
                    )
                )

        # 2. Independent adversarial inspection of catering & seating ratios even if missed
        if not any(f.finding_code == "DA-CATERING_QUANTITIES" for f in findings):
            for item in draft.budget_items:
                if "catering" in item.category.lower() and item.quantity < guests:
                    findings.append(
                        ReviewFindingDraft(
                            finding_code="DA-CATERING-SHORTFALL",
                            severity=Severity.CRITICAL,
                            affected_component="budget",
                            title="Catering Headcount Under-Provisioned",
                            evidence=f"{item.item_name} allocates {item.quantity:.0f} {item.unit} for {guests} guests.",
                            explanation="Running out of meals during the networking break creates immediate attendee dissatisfaction.",
                            suggested_correction=f"Update catering quantity to >= {guests}.",
                        )
                    )

        # 3. Unverified assumptions disclosure
        unverified: list[str] = []
        for item in draft.budget_items:
            if item.evidence_status in {
                EvidenceStatus.AI_ESTIMATED,
                EvidenceStatus.REQUIRES_CONFIRMATION,
                EvidenceStatus.UNVERIFIED,
            }:
                unverified.append(
                    f"{item.item_name}: {item.evidence_status.value} ({brief.currency} {item.unit_cost:,.2f}/{item.unit})"
                )
        if brief.venue_capacity is None:
            unverified.append("Venue capacity is unverified; fire-code and seating limit must be confirmed.")

        critical_or_high = any(f.severity in {Severity.CRITICAL, Severity.HIGH} for f in findings)
        approved = not critical_or_high

        if approved:
            assessment = (
                f"Cycle {cycle_number} review passed: zero critical or high-severity operational defects remain. "
                f"{len(unverified)} pricing/venue assumption(s) remain explicitly marked for confirmation."
            )
        else:
            assessment = (
                f"Cycle {cycle_number} review REJECTED draft: identified {len(findings)} finding(s) "
                "requiring Workhorse remediation before readiness can be granted."
            )

        report = DevilsAdvocateReport(
            approved=approved,
            overall_assessment=assessment,
            findings=findings,
            unverified_assumptions=unverified,
        )

        return AgentCallResult(
            parsed=report,
            tokens_used=920,
            estimated_cost_usd=0.0,
            latency_ms=40,
            provider_name=self.provider_name,
            model_name=self.model_name,
            execution_mode=self.execution_mode,
        )
