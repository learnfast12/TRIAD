"""Export Centre service generating CSV, JSON, and multi-page PDF Execution Packs."""

from __future__ import annotations

import csv
import io
import textwrap
from typing import Any

import cairo

from app.db.models import Event


def generate_csv_export(event: Event) -> bytes:
    """Export schedule, budget, checklist, resources, risks, and validation checks as clean CSV."""
    output = io.StringIO()
    writer = csv.writer(output)
    plan = event.plan

    writer.writerow(["TRIAD EVENT EXECUTION PACK (CSV EXPORT)"])
    writer.writerow(["Event Name", event.name])
    writer.writerow(["Event Type", event.event_type])
    writer.writerow(["Event Date", event.event_date.isoformat()])
    writer.writerow(["Time Window", f"{event.start_time or ''}-{event.end_time or ''}"])
    writer.writerow(["Expected Attendance", event.expected_attendance])
    writer.writerow(["Budget Ceiling", f"{event.currency} {float(event.budget_ceiling):.2f}"])
    writer.writerow(["Readiness Status", plan.readiness_status if plan else event.status])
    writer.writerow(["Execution Mode", plan.execution_mode if plan else "N/A"])
    writer.writerow([])

    if plan:
        writer.writerow(["=== SCHEDULE ==="])
        writer.writerow(["Start", "End", "Duration (min)", "Track", "Title", "Owner Role", "Evidence", "Conflict"])
        for s in sorted(plan.schedule_items, key=lambda x: x.sort_order):
            writer.writerow([
                s.start_time, s.end_time, s.duration_minutes, s.track, s.title, s.owner_role,
                s.evidence_status, s.conflict_note or "None"
            ])
        writer.writerow([])

        writer.writerow(["=== BUDGET BREAKDOWN ==="])
        writer.writerow(["Category", "Item", "Qty", "Unit", "Unit Cost", "Total Cost", "Variable Per Guest", "Evidence"])
        for b in plan.budget_items:
            writer.writerow([
                b.category, b.item_name, b.quantity, b.unit,
                f"{float(b.unit_cost):.2f}", f"{float(b.total_cost):.2f}",
                b.is_variable_per_guest, b.evidence_status
            ])
        writer.writerow(["Subtotal", "", "", "", "", f"{float(plan.estimated_subtotal):.2f}", "", "SYSTEM_CALCULATED"])
        writer.writerow([f"Contingency ({plan.contingency_percent:.1f}%)", "", "", "", "", f"{float(plan.contingency_amount):.2f}", "", "SYSTEM_CALCULATED"])
        writer.writerow(["Estimated Total", "", "", "", "", f"{float(plan.estimated_total):.2f}", "", "SYSTEM_CALCULATED"])
        writer.writerow(["Remaining Balance", "", "", "", "", f"{float(plan.remaining_balance):.2f}", "", "SYSTEM_CALCULATED"])
        writer.writerow([])

        writer.writerow(["=== CHECKLIST TASKS ==="])
        writer.writerow(["Code", "Title", "Priority", "Assigned Role", "Due", "Status", "Evidence"])
        for t in plan.checklist_tasks:
            writer.writerow([t.task_code, t.title, t.priority, t.assigned_role, t.due_date_label, t.status, t.evidence_status])
        writer.writerow([])

        writer.writerow(["=== RESOURCE ALLOCATION ==="])
        writer.writerow(["Resource", "Category", "Required", "Allocated", "Unit", "Evidence"])
        for r in plan.resources:
            writer.writerow([r.resource_name, r.category, r.required_quantity, r.allocated_quantity, r.unit, r.evidence_status])
        writer.writerow([])

        writer.writerow(["=== RISK REGISTER ==="])
        writer.writerow(["Title", "Severity", "Category", "Likelihood", "Mitigation", "Source", "Status"])
        for rk in plan.risks:
            writer.writerow([rk.title, rk.severity, rk.category, rk.likelihood, rk.mitigation, rk.source_agent, rk.status])
        writer.writerow([])

    writer.writerow(["=== DETERMINISTIC VALIDATION REPORT ==="])
    writer.writerow(["Code", "Category", "Status", "Message", "Stale"])
    for v in event.validation_results:
        writer.writerow([v.check_code, v.category, v.status, v.message, v.is_stale])
    writer.writerow([])

    writer.writerow(["=== DEVIL'S ADVOCATE REVIEW FINDINGS ==="])
    writer.writerow(["Cycle", "Code", "Severity", "Component", "Title", "Evidence", "Resolution"])
    for rv in event.agent_reviews:
        writer.writerow([rv.cycle_number, rv.finding_code, rv.severity, rv.affected_component, rv.title, rv.evidence, rv.resolution_status])

    return output.getvalue().encode("utf-8")


def generate_json_export(event: Event) -> dict[str, Any]:
    plan = event.plan
    return {
        "product": "TRIAD — The Agent Trio",
        "event": {
            "id": event.id,
            "name": event.name,
            "event_type": event.event_type,
            "event_date": event.event_date.isoformat(),
            "start_time": event.start_time,
            "end_time": event.end_time,
            "budget_ceiling": float(event.budget_ceiling),
            "currency": event.currency,
            "expected_attendance": event.expected_attendance,
            "venue_name": event.venue_name,
            "venue_location": event.venue_location,
            "venue_capacity": event.venue_capacity,
            "status": event.status,
            "current_version": event.current_version,
        },
        "plan": {
            "version_number": plan.version_number,
            "readiness_status": plan.readiness_status,
            "execution_mode": plan.execution_mode,
            "summary": plan.summary,
            "contingency_percent": plan.contingency_percent,
            "contingency_amount": float(plan.contingency_amount),
            "estimated_subtotal": float(plan.estimated_subtotal),
            "estimated_total": float(plan.estimated_total),
            "remaining_balance": float(plan.remaining_balance),
            "schedule": [
                {
                    "title": s.title,
                    "track": s.track,
                    "start_time": s.start_time,
                    "end_time": s.end_time,
                    "duration_minutes": s.duration_minutes,
                    "owner_role": s.owner_role,
                    "evidence_status": s.evidence_status,
                }
                for s in sorted(plan.schedule_items, key=lambda x: x.sort_order)
            ],
            "budget_items": [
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
            ],
            "checklist_tasks": [
                {
                    "task_code": t.task_code,
                    "title": t.title,
                    "priority": t.priority,
                    "assigned_role": t.assigned_role,
                    "due_date_label": t.due_date_label,
                    "status": t.status,
                    "evidence_status": t.evidence_status,
                }
                for t in plan.checklist_tasks
            ],
            "resources": [
                {
                    "resource_name": r.resource_name,
                    "required_quantity": r.required_quantity,
                    "allocated_quantity": r.allocated_quantity,
                    "unit": r.unit,
                    "evidence_status": r.evidence_status,
                }
                for r in plan.resources
            ],
            "risks": [
                {
                    "title": rk.title,
                    "severity": rk.severity,
                    "mitigation": rk.mitigation,
                    "status": rk.status,
                }
                for rk in plan.risks
            ],
        }
        if plan
        else None,
        "validation_results": [
            {
                "check_code": v.check_code,
                "category": v.category,
                "status": v.status,
                "message": v.message,
                "is_stale": v.is_stale,
            }
            for v in event.validation_results
        ],
        "devils_advocate_reviews": [
            {
                "cycle": rv.cycle_number,
                "finding_code": rv.finding_code,
                "severity": rv.severity,
                "title": rv.title,
                "evidence": rv.evidence,
                "resolution_status": rv.resolution_status,
            }
            for rv in event.agent_reviews
        ],
    }


def generate_pdf_export(event: Event) -> bytes:
    """Render a clean multi-page PDF Event Execution Pack using PyCairo."""
    buf = io.BytesIO()
    width, height = 595, 842  # A4 points
    surface = cairo.PDFSurface(buf, width, height)
    ctx = cairo.Context(surface)

    margin_x = 42
    y = 48

    def new_page() -> None:
        nonlocal y
        surface.show_page()
        y = 48

    def check_space(needed: int = 24) -> None:
        if y + needed > height - 48:
            new_page()

    def draw_heading(text: str) -> None:
        nonlocal y
        check_space(34)
        y += 8
        ctx.set_source_rgb(0.11, 0.14, 0.24)
        ctx.rectangle(margin_x, y - 14, width - 2 * margin_x, 22)
        ctx.fill()
        ctx.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        ctx.set_font_size(11)
        ctx.set_source_rgb(0.92, 0.95, 1.0)
        ctx.move_to(margin_x + 8, y + 1)
        ctx.show_text(text)
        y += 18

    def draw_line(text: str, bold: bool = False, size: float = 9.5, color=(0.15, 0.17, 0.22)) -> None:
        nonlocal y
        ctx.select_font_face(
            "Sans",
            cairo.FONT_SLANT_NORMAL,
            cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL,
        )
        ctx.set_font_size(size)
        ctx.set_source_rgb(*color)
        for wrapped in textwrap.wrap(text, width=92) or [""]:
            check_space(16)
            ctx.move_to(margin_x, y)
            ctx.show_text(wrapped)
            y += 14

    # Header banner
    ctx.set_source_rgb(0.06, 0.09, 0.17)
    ctx.rectangle(0, 0, width, 88)
    ctx.fill()
    ctx.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(18)
    ctx.set_source_rgb(1.0, 1.0, 1.0)
    ctx.move_to(margin_x, 38)
    ctx.show_text(f"TRIAD EXECUTION PACK: {event.name[:44]}")
    ctx.set_font_size(9.5)
    ctx.set_source_rgb(0.65, 0.85, 0.96)
    plan = event.plan
    readiness = plan.readiness_status if plan else event.status
    mode = plan.execution_mode if plan else "N/A"
    ctx.move_to(margin_x, 60)
    ctx.show_text(
        f"Type: {event.event_type}  |  Date: {event.event_date.isoformat()}  |  "
        f"Guests: {event.expected_attendance}  |  Readiness: {readiness}  |  Mode: {mode}"
    )
    y = 112

    # 1. Overview
    draw_heading("1. EVENT OVERVIEW & FINANCIAL SUMMARY")
    draw_line(
        f"Budget Ceiling: {event.currency} {float(event.budget_ceiling):,.2f}   |   "
        f"Venue: {event.venue_name or 'Unconfirmed'} ({event.venue_location or 'Location TBD'})   |   "
        f"Capacity: {event.venue_capacity or 'Requires Confirmation'}"
    )
    if plan:
        draw_line(
            f"Subtotal: {event.currency} {float(plan.estimated_subtotal):,.2f}   |   "
            f"Contingency ({plan.contingency_percent:.1f}%): {event.currency} {float(plan.contingency_amount):,.2f}   |   "
            f"Estimated Total: {event.currency} {float(plan.estimated_total):,.2f}   |   "
            f"Remaining: {event.currency} {float(plan.remaining_balance):,.2f}",
            bold=True,
        )
        draw_line(f"Summary: {plan.summary}")

        # 2. Schedule
        draw_heading("2. EVENT SCHEDULE")
        for s in sorted(plan.schedule_items, key=lambda x: x.sort_order):
            flag = " [CONFLICT]" if s.has_conflict else ""
            draw_line(
                f"{s.start_time}-{s.end_time} [{s.track}] {s.title} — {s.owner_role} ({s.evidence_status}){flag}"
            )

        # 3. Itemized Budget
        draw_heading("3. ITEMIZED BUDGET")
        for b in plan.budget_items:
            draw_line(
                f"[{b.category}] {b.item_name}: {b.quantity:g} {b.unit} x {event.currency} {float(b.unit_cost):,.2f} = "
                f"{event.currency} {float(b.total_cost):,.2f}  ({b.evidence_status})"
            )

        # 4. Checklist & Resources
        draw_heading("4. CHECKLIST TASKS & RESOURCES")
        for t in plan.checklist_tasks:
            draw_line(
                f"[{t.task_code}] ({t.priority}) {t.title} — {t.assigned_role} | Due: {t.due_date_label} | Status: {t.status}"
            )
        y += 6
        for r in plan.resources:
            draw_line(
                f"Resource: {r.resource_name} — Allocated {r.allocated_quantity:g}/{r.required_quantity:g} {r.unit} ({r.evidence_status})"
            )

        # 5. Risk Register
        draw_heading("5. RISK REGISTER")
        for rk in plan.risks:
            draw_line(f"[{rk.severity}] {rk.title} ({rk.source_agent}) — Mitigation: {rk.mitigation}")

    # 6. Validation & Devil's Advocate
    draw_heading("6. DETERMINISTIC VALIDATION & DEVIL'S ADVOCATE REPORT")
    for v in event.validation_results:
        draw_line(f"[{v.status}] {v.check_code}: {v.message}")
    if event.agent_reviews:
        y += 6
        for rv in event.agent_reviews:
            draw_line(
                f"Cycle {rv.cycle_number} [{rv.severity}] {rv.title} ({rv.resolution_status}): {rv.evidence}"
            )

    # 7. Unresolved Assumptions
    unverified = []
    if plan:
        for b in plan.budget_items:
            if b.evidence_status in {"AI_ESTIMATED", "UNVERIFIED", "REQUIRES_CONFIRMATION"}:
                unverified.append(f"{b.item_name} pricing is {b.evidence_status}.")
    if event.venue_capacity is None:
        unverified.append("Venue capacity is unverified and requires confirmation.")
    draw_heading("7. UNRESOLVED ASSUMPTIONS & DISCLOSURES")
    if unverified:
        for item in unverified:
            draw_line(f"- {item}")
    else:
        draw_line("No unresolved pricing or venue assumptions.")

    surface.finish()
    return buf.getvalue()
