"use client";

import React, { useState } from "react";
import { AlertTriangle, FlaskConical, Play } from "lucide-react";
import { simulateEvent } from "@/lib/api";
import type { EventPlan, EventRecord, WhatIfSimulationResponse } from "@/lib/types";
import { formatMoney } from "@/lib/utils";
import { ReadinessBadge } from "@/components/ui/StatusBadge";

interface Props {
  event: EventRecord;
  plan: EventPlan;
  onApplyToEvent: (updates: {
    expected_attendance: number;
    budget_ceiling: number;
    venue_capacity: number | null;
  }) => Promise<void>;
}

export function WhatIfSimulator({ event, plan, onApplyToEvent }: Props) {
  const [guests, setGuests] = useState(String(event.expected_attendance + 60));
  const [budget, setBudget] = useState(String(event.budget_ceiling));
  const [durationHours, setDurationHours] = useState("8.5");
  const [contingencyPct, setContingencyPct] = useState(String(plan.contingency_percent));
  const [venueCapacity, setVenueCapacity] = useState(
    event.venue_capacity ? String(event.venue_capacity) : ""
  );
  const [includeMeals, setIncludeMeals] = useState(true);
  const [includeStreaming, setIncludeStreaming] = useState(false);

  const [simResult, setSimResult] = useState<WhatIfSimulationResponse | null>(null);
  const [running, setRunning] = useState(false);
  const [applying, setApplying] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleRunSimulation(e: React.FormEvent) {
    e.preventDefault();
    setRunning(true);
    setError(null);
    try {
      const res = await simulateEvent(event.id, {
        expected_attendance: Number(guests),
        budget_ceiling: Number(budget),
        duration_hours: Number(durationHours),
        contingency_percent: Number(contingencyPct),
        venue_capacity: venueCapacity.trim() ? Number(venueCapacity) : null,
        include_meals: includeMeals,
        include_live_streaming: includeStreaming,
      });
      setSimResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Simulation failed.");
    } finally {
      setRunning(false);
    }
  }

  async function handleApplyChanges() {
    setApplying(true);
    try {
      await onApplyToEvent({
        expected_attendance: Number(guests),
        budget_ceiling: Number(budget),
        venue_capacity: venueCapacity.trim() ? Number(venueCapacity) : null,
      });
    } finally {
      setApplying(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="surface-card flex flex-wrap items-center justify-between gap-4 p-5">
        <div>
          <div className="flex items-center gap-2">
            <FlaskConical className="h-5 w-5 text-cyan-300" aria-hidden="true" />
            <h2 className="text-lg font-bold text-white">What-If Event Simulation Lab</h2>
          </div>
          <p className="mt-1 text-xs text-slate-400">
            Test attendance, budget, duration, and scope scenarios using actual deterministic recalculation.
            Simulations do not modify your finalized plan unless you explicitly apply changes.
          </p>
        </div>
      </div>

      <form onSubmit={handleRunSimulation} className="surface-card space-y-5 p-5">
        {error && (
          <div role="alert" className="rounded border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-200">
            {error}
          </div>
        )}

        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          <div>
            <label htmlFor="sim-guests" className="block text-xs font-semibold text-slate-300">
              Simulated Guests
            </label>
            <input
              id="sim-guests"
              type="number"
              min={1}
              value={guests}
              onChange={(e) => setGuests(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-700 bg-obsidian px-3 py-2 text-sm text-white"
            />
          </div>
          <div>
            <label htmlFor="sim-budget" className="block text-xs font-semibold text-slate-300">
              Budget Ceiling ({event.currency})
            </label>
            <input
              id="sim-budget"
              type="number"
              min={1}
              value={budget}
              onChange={(e) => setBudget(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-700 bg-obsidian px-3 py-2 text-sm text-white"
            />
          </div>
          <div>
            <label htmlFor="sim-duration" className="block text-xs font-semibold text-slate-300">
              Duration (hours)
            </label>
            <input
              id="sim-duration"
              type="number"
              step="0.5"
              min={1}
              max={24}
              value={durationHours}
              onChange={(e) => setDurationHours(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-700 bg-obsidian px-3 py-2 text-sm text-white"
            />
          </div>
          <div>
            <label htmlFor="sim-contingency" className="block text-xs font-semibold text-slate-300">
              Contingency (%)
            </label>
            <input
              id="sim-contingency"
              type="number"
              step="0.5"
              min={0}
              max={50}
              value={contingencyPct}
              onChange={(e) => setContingencyPct(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-700 bg-obsidian px-3 py-2 text-sm text-white"
            />
          </div>
          <div>
            <label htmlFor="sim-venue-cap" className="block text-xs font-semibold text-slate-300">
              Venue Capacity
            </label>
            <input
              id="sim-venue-cap"
              type="number"
              min={1}
              value={venueCapacity}
              onChange={(e) => setVenueCapacity(e.target.value)}
              placeholder="Optional"
              className="mt-1 w-full rounded-lg border border-slate-700 bg-obsidian px-3 py-2 text-sm text-white"
            />
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-4 border-t border-slate-800 pt-4">
          <div className="flex flex-wrap items-center gap-5 text-xs text-slate-300">
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={includeMeals}
                onChange={(e) => setIncludeMeals(e.target.checked)}
                className="h-4 w-4 rounded border-slate-600 bg-obsidian"
              />
              Include Per-Guest Catering
            </label>
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={includeStreaming}
                onChange={(e) => setIncludeStreaming(e.target.checked)}
                className="h-4 w-4 rounded border-slate-600 bg-obsidian"
              />
              Add Live-Streaming Rig
            </label>
          </div>

          <div className="flex items-center gap-3">
            <button
              type="submit"
              disabled={running}
              className="inline-flex items-center gap-2 rounded-lg bg-cyan-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-cyan-400 disabled:opacity-60"
            >
              <Play className="h-3.5 w-3.5" aria-hidden="true" />
              {running ? "Simulating..." : "Run What-If Simulation"}
            </button>
          </div>
        </div>
      </form>

      {simResult && (
        <div className="space-y-5 rounded-xl border-2 border-dashed border-cyan-500/40 bg-navy-950/70 p-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <span className="rounded bg-cyan-500/20 px-2.5 py-1 font-mono text-xs font-bold text-cyan-300">
                SIMULATION RESULT (NON-MUTATING)
              </span>
              <ReadinessBadge status={simResult.simulated.readiness_status} />
            </div>

            <button
              type="button"
              disabled={applying}
              onClick={handleApplyChanges}
              className="rounded-lg border border-violet-500/40 bg-violet-600/20 px-3.5 py-1.5 text-xs font-semibold text-violet-200 hover:bg-violet-600/30 disabled:opacity-60"
            >
              {applying ? "Applying..." : "Apply Simulated Inputs to Event (Triggers Change Impact)"}
            </button>
          </div>

          {/* Comparison Grid */}
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="surface-card p-4">
              <div className="text-xs text-slate-400">Attendance</div>
              <div className="mt-1 font-mono text-sm text-slate-400">
                Baseline: {simResult.baseline.expected_attendance}
              </div>
              <div className="font-mono text-lg font-bold text-white">
                Simulated: {simResult.simulated.expected_attendance}
              </div>
            </div>
            <div className="surface-card p-4">
              <div className="text-xs text-slate-400">Estimated Total</div>
              <div className="mt-1 font-mono text-sm text-slate-400">
                Baseline: {formatMoney(simResult.baseline.estimated_total, event.currency)}
              </div>
              <div className="font-mono text-lg font-bold text-cyan-300">
                Simulated: {formatMoney(simResult.simulated.estimated_total, event.currency)}
              </div>
            </div>
            <div className="surface-card p-4">
              <div className="text-xs text-slate-400">Remaining Balance</div>
              <div className="mt-1 font-mono text-sm text-slate-400">
                Baseline: {formatMoney(simResult.baseline.remaining_balance, event.currency)}
              </div>
              <div
                className={`font-mono text-lg font-bold ${
                  simResult.simulated.remaining_balance < 0 ? "text-rose-400" : "text-emerald-300"
                }`}
              >
                Simulated: {formatMoney(simResult.simulated.remaining_balance, event.currency)}
              </div>
            </div>
            <div className="surface-card p-4">
              <div className="text-xs text-slate-400">Catering / Seating</div>
              <div className="mt-1 font-mono text-sm text-slate-400">
                Baseline: {simResult.baseline.catering_portions} / {simResult.baseline.seating_allocated}
              </div>
              <div className="font-mono text-lg font-bold text-white">
                Simulated: {simResult.simulated.catering_portions} / {simResult.simulated.seating_allocated}
              </div>
            </div>
          </div>

          {simResult.risk_changes.length > 0 && (
            <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 p-4 text-xs text-amber-100">
              <div className="flex items-center gap-1.5 font-semibold text-amber-300">
                <AlertTriangle className="h-4 w-4" aria-hidden="true" />
                Projected Risk & Readiness Impact
              </div>
              <ul className="mt-2 list-disc space-y-1 pl-5">
                {simResult.risk_changes.map((rk, idx) => (
                  <li key={idx}>{rk}</li>
                ))}
                {simResult.schedule_impact_notes.map((sn, idx) => (
                  <li key={`s-${idx}`}>{sn}</li>
                ))}
              </ul>
            </div>
          )}

          {simResult.impacted_budget_items.length > 0 && (
            <div className="surface-card overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-800 text-slate-400">
                  <tr>
                    <th className="px-4 py-2.5">Impacted Item</th>
                    <th className="px-4 py-2.5">Baseline Qty</th>
                    <th className="px-4 py-2.5">Simulated Qty</th>
                    <th className="px-4 py-2.5">Cost Delta</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800">
                  {simResult.impacted_budget_items.map((bi, i) => (
                    <tr key={i}>
                      <td className="px-4 py-2.5 font-medium text-white">{bi.item_name}</td>
                      <td className="px-4 py-2.5 font-mono text-slate-300">{bi.baseline_qty}</td>
                      <td className="px-4 py-2.5 font-mono text-cyan-300">{bi.simulated_qty}</td>
                      <td className="px-4 py-2.5 font-mono text-amber-300">
                        {bi.delta >= 0 ? "+" : ""}
                        {formatMoney(bi.delta, event.currency)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
