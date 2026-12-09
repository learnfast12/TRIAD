"use client";

import React, { useCallback, useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import {
  Activity,
  AlertTriangle,
  ArrowLeft,
  Calendar,
  CheckSquare,
  FlaskConical,
  GitBranch,
  MapPin,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  Users,
  Wallet,
} from "lucide-react";
import {
  generatePlan,
  getAgentRuns,
  getEvent,
  getEventPlan,
  getRevisions,
  getValidationSummary,
  getVersions,
  patchPlan,
  revalidatePlan,
  updateEvent,
} from "@/lib/api";
import type {
  AgentRun,
  ChecklistTask,
  EventPlan,
  EventRecord,
  PlanVersionRecord,
  RevisionHistoryRecord,
  ValidationSummary,
} from "@/lib/types";
import { formatMoney } from "@/lib/utils";
import { ExecutionModeBadge, ReadinessBadge } from "@/components/ui/StatusBadge";
import { AgentCommandCentre } from "@/components/workspace/AgentCommandCentre";
import { ScheduleView } from "@/components/workspace/ScheduleView";
import { BudgetView } from "@/components/workspace/BudgetView";
import { TasksResourcesView } from "@/components/workspace/TasksResourcesView";
import { ReviewCentreView } from "@/components/workspace/ReviewCentreView";
import { ValidationCentreView } from "@/components/workspace/ValidationCentreView";
import { WhatIfSimulator } from "@/components/workspace/WhatIfSimulator";
import { VersionsAndExportView } from "@/components/workspace/VersionsAndExportView";

type TabId =
  | "agents"
  | "schedule"
  | "budget"
  | "tasks"
  | "review"
  | "validation"
  | "simulate"
  | "versions";

const TABS: Array<{ id: TabId; label: string; icon: React.ElementType }> = [
  { id: "agents", label: "Command Centre", icon: Activity },
  { id: "schedule", label: "Schedule", icon: Calendar },
  { id: "budget", label: "Budget", icon: Wallet },
  { id: "tasks", label: "Tasks & Resources", icon: CheckSquare },
  { id: "review", label: "Devil's Advocate", icon: ShieldAlert },
  { id: "validation", label: "Validation", icon: ShieldCheck },
  { id: "simulate", label: "What-If Lab", icon: FlaskConical },
  { id: "versions", label: "Versions & Export", icon: GitBranch },
];

export default function EventWorkspacePage() {
  const params = useParams<{ id: string }>();
  const eventId = params.id;

  const [activeTab, setActiveTab] = useState<TabId>("agents");
  const [event, setEvent] = useState<EventRecord | null>(null);
  const [plan, setPlan] = useState<EventPlan | null>(null);
  const [agentRuns, setAgentRuns] = useState<AgentRun[]>([]);
  const [validation, setValidation] = useState<ValidationSummary | null>(null);
  const [versions, setVersions] = useState<PlanVersionRecord[]>([]);
  const [revisions, setRevisions] = useState<RevisionHistoryRecord[]>([]);

  const [loading, setLoading] = useState(true);
  const [actionBusy, setActionBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    setError(null);
    try {
      const ev = await getEvent(eventId);
      setEvent(ev);

      const [runsRes, valRes, verRes, revRes] = await Promise.all([
        getAgentRuns(eventId),
        getValidationSummary(eventId),
        getVersions(eventId),
        getRevisions(eventId),
      ]);
      setAgentRuns(runsRes);
      setValidation(valRes);
      setVersions(verRes);
      setRevisions(revRes);

      try {
        const pl = await getEventPlan(eventId);
        setPlan(pl);
      } catch {
        setPlan(null);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load event workspace.");
    } finally {
      setLoading(false);
    }
  }, [eventId]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  async function handleRegenerate() {
    setActionBusy(true);
    setNotice(null);
    try {
      const res = await generatePlan(eventId, { seed_demo_flaws: true, run_async: false });
      setNotice(res.message);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to run orchestration.");
    } finally {
      setActionBusy(false);
    }
  }

  async function handleRevalidate() {
    setActionBusy(true);
    setNotice(null);
    try {
      await revalidatePlan(eventId);
      setNotice("Deterministic validation completed and updated.");
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Revalidation failed.");
    } finally {
      setActionBusy(false);
    }
  }

  async function handleSaveSchedule(
    itemId: string,
    updates: { title: string; track: string; start_time: string; end_time: string; owner_role: string }
  ) {
    setNotice(null);
    await patchPlan(eventId, {
      change_reason: `Schedule slot updated (${updates.title})`,
      schedule_updates: [{ id: itemId, ...updates }],
      revalidate_immediately: true,
    });
    setNotice("Schedule updated, new version saved, and deterministic checks revalidated.");
    await loadAll();
  }

  async function handlePatchBudget(itemId: string, quantity: number, unitCost: number) {
    setNotice(null);
    await patchPlan(eventId, {
      change_reason: "Budget line item adjusted by user",
      budget_updates: [{ id: itemId, quantity, unit_cost: unitCost }],
      revalidate_immediately: true,
    });
    setNotice("Budget recalculated, version incremented, and constraints revalidated.");
    await loadAll();
  }

  async function handleToggleTaskStatus(taskId: string, status: ChecklistTask["status"]) {
    setNotice(null);
    await patchPlan(eventId, {
      change_reason: `Checklist task status updated to ${status}`,
      checklist_updates: [{ id: taskId, status }],
      revalidate_immediately: true,
    });
    await loadAll();
  }

  async function handleApplySimulation(updates: {
    expected_attendance: number;
    budget_ceiling: number;
    venue_capacity: number | null;
  }) {
    setActionBusy(true);
    setNotice(null);
    try {
      const res = await updateEvent(eventId, updates);
      setNotice(
        `Applied changes to event. Impacted components: ${res.impacted_components.join(", ")}. Validation marked stale — run revalidation to verify.`
      );
      await loadAll();
      setActiveTab("validation");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to apply updates.");
    } finally {
      setActionBusy(false);
    }
  }

  if (loading) {
    return (
      <div className="surface-card p-8 text-sm text-slate-300">
        Loading TRIAD operations workspace...
      </div>
    );
  }

  if (error && !event) {
    return (
      <div className="surface-card space-y-4 p-8">
        <div role="alert" className="text-sm text-rose-300">
          {error}
        </div>
        <Link href="/" className="inline-flex items-center gap-1.5 text-xs text-cyan-300">
          <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
          Return to Overview
        </Link>
      </div>
    );
  }

  if (!event) return null;

  return (
    <div className="space-y-6">
      {/* Persistent Event Header */}
      <div className="surface-card p-5 sm:p-6">
        <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-start">
          <div className="space-y-2">
            <Link
              href="/"
              className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-400 hover:text-cyan-300"
            >
              <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
              All Events
            </Link>

            <div className="flex flex-wrap items-center gap-3">
              <h1 className="text-2xl font-bold text-white">{event.name}</h1>
              <ReadinessBadge status={plan ? plan.readiness_status : event.status} />
              {plan && <ExecutionModeBadge mode={plan.execution_mode} />}
              <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-xs text-slate-300">
                v{event.current_version}
              </span>
            </div>

            <div className="flex flex-wrap items-center gap-x-5 gap-y-1.5 text-xs text-slate-300">
              <span className="inline-flex items-center gap-1.5">
                <Calendar className="h-3.5 w-3.5 text-cyan-400" aria-hidden="true" />
                {event.event_date} ({event.start_time || "09:00"}–{event.end_time || "18:00"})
              </span>
              <span className="inline-flex items-center gap-1.5">
                <Users className="h-3.5 w-3.5 text-cyan-400" aria-hidden="true" />
                {event.expected_attendance} guests
              </span>
              <span className="inline-flex items-center gap-1.5">
                <Wallet className="h-3.5 w-3.5 text-cyan-400" aria-hidden="true" />
                Ceiling: {formatMoney(event.budget_ceiling, event.currency)}
              </span>
              {event.venue_name && (
                <span className="inline-flex items-center gap-1.5">
                  <MapPin className="h-3.5 w-3.5 text-cyan-400" aria-hidden="true" />
                  {event.venue_name}
                  {event.venue_capacity ? ` (cap ${event.venue_capacity})` : ""}
                </span>
              )}
            </div>
          </div>

          {!plan && (
            <button
              type="button"
              onClick={handleRegenerate}
              disabled={actionBusy}
              className="inline-flex items-center gap-2 rounded-lg bg-violet-600 px-4 py-2.5 text-xs font-semibold text-white hover:bg-violet-500 disabled:opacity-60"
            >
              <RefreshCw className={`h-4 w-4 ${actionBusy ? "animate-spin" : ""}`} aria-hidden="true" />
              {actionBusy ? "Running TRIAD..." : "Generate Plan Now"}
            </button>
          )}
        </div>

        {/* Stale Validation Banner */}
        {plan?.validation_stale && (
          <div
            role="status"
            className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-lg border border-amber-500/40 bg-amber-500/10 px-4 py-3 text-xs text-amber-200"
          >
            <div className="flex items-center gap-2">
              <AlertTriangle className="h-4 w-4 shrink-0 text-amber-300" aria-hidden="true" />
              Event constraints changed since last deterministic validation. Results may be stale.
            </div>
            <button
              type="button"
              onClick={handleRevalidate}
              disabled={actionBusy}
              className="rounded bg-amber-400 px-3 py-1 font-semibold text-slate-950 hover:bg-amber-300"
            >
              Revalidate Now
            </button>
          </div>
        )}

        {notice && (
          <div
            role="status"
            className="mt-4 rounded-lg border border-cyan-500/30 bg-cyan-500/10 px-4 py-2.5 text-xs text-cyan-200"
          >
            {notice}
          </div>
        )}

        {error && (
          <div
            role="alert"
            className="mt-4 rounded-lg border border-rose-500/40 bg-rose-500/10 px-4 py-2.5 text-xs text-rose-200"
          >
            {error}
          </div>
        )}
      </div>

      {/* Tab Navigation */}
      <div
        role="tablist"
        aria-label="Event Operations Modules"
        className="flex flex-wrap gap-1.5 rounded-xl border border-slate-800 bg-navy-950/90 p-1.5"
      >
        {TABS.map((tab) => {
          const Icon = tab.icon;
          const active = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              role="tab"
              aria-selected={active}
              id={`tab-${tab.id}`}
              aria-controls={`panel-${tab.id}`}
              onClick={() => setActiveTab(tab.id)}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-2 text-xs font-semibold transition-colors ${
                active
                  ? "bg-violet-600 text-white"
                  : "text-slate-400 hover:bg-slate-800/70 hover:text-slate-200"
              }`}
            >
              <Icon className="h-3.5 w-3.5" aria-hidden="true" />
              {tab.label}
              {tab.id === "review" && validation && validation.reviews.length > 0 && (
                <span className="ml-1 rounded-full bg-amber-500/20 px-1.5 py-0.5 font-mono text-[10px] text-amber-300">
                  {validation.reviews.length}
                </span>
              )}
              {tab.id === "validation" && validation && validation.hard_fail_count > 0 && (
                <span className="ml-1 rounded-full bg-rose-500/30 px-1.5 py-0.5 font-mono text-[10px] text-rose-200">
                  {validation.hard_fail_count}
                </span>
              )}
            </button>
          );
        })}
      </div>

      {/* Tab Panels */}
      <div role="tabpanel" id={`panel-${activeTab}`} aria-labelledby={`tab-${activeTab}`}>
        {activeTab === "agents" && (
          <AgentCommandCentre
            event={event}
            plan={plan}
            agentRuns={agentRuns}
            regenerating={actionBusy}
            onRegenerate={handleRegenerate}
          />
        )}

        {activeTab === "schedule" &&
          (plan ? (
            <ScheduleView schedule={plan.schedule_items} onSaveEdit={handleSaveSchedule} />
          ) : (
            <div className="surface-card p-6 text-sm text-slate-400">
              Generate a plan to view and edit the event schedule.
            </div>
          ))}

        {activeTab === "budget" &&
          (plan ? (
            <BudgetView event={event} plan={plan} onPatchBudget={handlePatchBudget} />
          ) : (
            <div className="surface-card p-6 text-sm text-slate-400">
              Generate a plan to inspect budget intelligence.
            </div>
          ))}

        {activeTab === "tasks" &&
          (plan ? (
            <TasksResourcesView
              tasks={plan.checklist_tasks}
              resources={plan.resources}
              onToggleTaskStatus={handleToggleTaskStatus}
            />
          ) : (
            <div className="surface-card p-6 text-sm text-slate-400">
              Generate a plan to manage checklist tasks and resources.
            </div>
          ))}

        {activeTab === "review" && (
          <ReviewCentreView reviews={validation?.reviews || []} />
        )}

        {activeTab === "validation" &&
          (validation ? (
            <ValidationCentreView
              validation={validation}
              revalidating={actionBusy}
              onRevalidate={handleRevalidate}
            />
          ) : (
            <div className="surface-card p-6 text-sm text-slate-400">
              No validation results available yet.
            </div>
          ))}

        {activeTab === "simulate" &&
          (plan ? (
            <WhatIfSimulator
              event={event}
              plan={plan}
              onApplyToEvent={handleApplySimulation}
            />
          ) : (
            <div className="surface-card p-6 text-sm text-slate-400">
              Generate an initial plan before running What-If simulations.
            </div>
          ))}

        {activeTab === "versions" && (
          <VersionsAndExportView event={event} versions={versions} revisions={revisions} />
        )}
      </div>
    </div>
  );
}
