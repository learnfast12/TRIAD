"use client";

import React from "react";
import { Activity, AlertTriangle, CheckCircle2, Clock, Cpu, RefreshCw, ShieldAlert, Sparkles } from "lucide-react";
import type { AgentRun, EventPlan, EventRecord } from "@/lib/types";
import { ExecutionModeBadge, ReadinessBadge } from "@/components/ui/StatusBadge";

interface Props {
  event: EventRecord;
  plan: EventPlan | null;
  agentRuns: AgentRun[];
  regenerating: boolean;
  onRegenerate: () => void;
}

const AGENT_META: Record<string, { label: string; icon: React.ElementType; color: string }> = {
  Mastermind: { label: "Mastermind", icon: Sparkles, color: "text-violet-300 border-violet-500/40 bg-violet-500/10" },
  Workhorse: { label: "Workhorse", icon: Cpu, color: "text-cyan-300 border-cyan-500/40 bg-cyan-500/10" },
  DeterministicValidator: { label: "Deterministic Engine", icon: Activity, color: "text-emerald-300 border-emerald-500/40 bg-emerald-500/10" },
  DevilsAdvocate: { label: "Devil's Advocate", icon: ShieldAlert, color: "text-amber-300 border-amber-500/40 bg-amber-500/10" },
};

export function AgentCommandCentre({ event, plan, agentRuns, regenerating, onRegenerate }: Props) {
  const maxCycle = agentRuns.reduce((acc, r) => Math.max(acc, r.cycle_number), 0);
  const totalTokens = agentRuns.reduce((acc, r) => acc + (r.tokens_used || 0), 0);
  const totalLatency = agentRuns.reduce((acc, r) => acc + (r.latency_ms || 0), 0);

  return (
    <div className="space-y-6">
      <div className="surface-card flex flex-wrap items-center justify-between gap-4 p-5">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2.5">
            <h2 className="text-lg font-bold text-white">Agent Command Centre</h2>
            {plan && <ExecutionModeBadge mode={plan.execution_mode} />}
            <ReadinessBadge status={event.workflow_state} />
          </div>
          <p className="text-xs text-slate-400">
            Showing actual persisted agent runs, review cycles, latencies, and recovery status.
          </p>
        </div>

        <button
          type="button"
          onClick={onRegenerate}
          disabled={regenerating}
          className="inline-flex items-center gap-2 rounded-lg border border-violet-500/40 bg-violet-600/20 px-4 py-2 text-xs font-semibold text-violet-200 hover:bg-violet-600/30 disabled:opacity-60"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${regenerating ? "animate-spin" : ""}`} aria-hidden="true" />
          {regenerating ? "Running Orchestration..." : "Re-run TRIAD Orchestration"}
        </button>
      </div>

      {/* Telemetry KPI Strip */}
      <div className="grid gap-4 sm:grid-cols-4">
        <div className="surface-card p-4">
          <div className="text-xs text-slate-400">Workflow State</div>
          <div className="mt-1 font-mono text-sm font-semibold text-cyan-300">{event.workflow_state}</div>
        </div>
        <div className="surface-card p-4">
          <div className="text-xs text-slate-400">Correction Cycles</div>
          <div className="mt-1 font-mono text-lg font-bold text-white">{maxCycle} / 3 max</div>
        </div>
        <div className="surface-card p-4">
          <div className="text-xs text-slate-400">Recorded Agent Runs</div>
          <div className="mt-1 font-mono text-lg font-bold text-white">{agentRuns.length}</div>
        </div>
        <div className="surface-card p-4">
          <div className="text-xs text-slate-400">Total Latency / Tokens</div>
          <div className="mt-1 font-mono text-sm font-semibold text-slate-200">
            {totalLatency} ms · {totalTokens.toLocaleString()} tok
          </div>
        </div>
      </div>

      {/* Mastermind Blueprint Summary */}
      {plan?.blueprint_json?.strategic_summary && (
        <div className="surface-card space-y-3 p-5">
          <h3 className="text-sm font-semibold text-violet-300">Mastermind Strategic Blueprint</h3>
          <p className="text-sm leading-relaxed text-slate-200">{plan.blueprint_json.strategic_summary}</p>
          {plan.blueprint_json.missing_information && plan.blueprint_json.missing_information.length > 0 && (
            <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 p-3">
              <div className="text-xs font-semibold text-amber-300">Missing Information Flagged by Mastermind</div>
              <ul className="mt-1.5 list-disc space-y-1 pl-4 text-xs text-amber-100">
                {plan.blueprint_json.missing_information.map((m, idx) => (
                  <li key={idx}>{m}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}

      {/* Chronological Agent Execution Log */}
      <div className="surface-card overflow-hidden">
        <div className="border-b border-slate-800 px-5 py-3.5">
          <h3 className="text-sm font-semibold text-white">Persisted Execution Timeline</h3>
        </div>

        {agentRuns.length === 0 ? (
          <div className="p-6 text-sm text-slate-400">No agent runs recorded yet.</div>
        ) : (
          <div className="divide-y divide-slate-800/80">
            {agentRuns.map((run) => {
              const meta = AGENT_META[run.agent_name] || AGENT_META.Mastermind;
              const Icon = meta.icon;
              return (
                <div key={run.id} className="flex flex-col gap-3 p-4 sm:flex-row sm:items-start sm:justify-between">
                  <div className="flex items-start gap-3">
                    <span className={`mt-0.5 inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border ${meta.color}`}>
                      <Icon className="h-4 w-4" aria-hidden="true" />
                    </span>
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-sm font-semibold text-white">{meta.label}</span>
                        <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-[11px] text-slate-300">
                          Cycle {run.cycle_number}
                        </span>
                        <span className="font-mono text-[11px] text-slate-400">
                          {run.provider_name}/{run.model_name || "default"}
                        </span>
                      </div>
                      <p className="text-xs text-slate-300">{run.operation}</p>
                      {Object.keys(run.output_summary || {}).length > 0 && (
                        <div className="mt-1 flex flex-wrap gap-2">
                          {Object.entries(run.output_summary).map(([k, v]) => (
                            <span
                              key={k}
                              className="rounded border border-slate-800 bg-obsidian px-2 py-0.5 font-mono text-[11px] text-slate-400"
                            >
                              {k}: {typeof v === "object" ? JSON.stringify(v) : String(v)}
                            </span>
                          ))}
                        </div>
                      )}
                      {run.error_message && (
                        <div className="mt-1 flex items-center gap-1.5 text-xs text-rose-300">
                          <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
                          {run.error_message}
                        </div>
                      )}
                    </div>
                  </div>

                  <div className="flex shrink-0 items-center gap-3 self-end sm:self-start">
                    <span className="font-mono text-xs text-slate-400">{run.latency_ms} ms</span>
                    {run.status === "COMPLETED" ? (
                      <span className="inline-flex items-center gap-1 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-300">
                        <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                        COMPLETED
                      </span>
                    ) : run.status === "FAILED" ? (
                      <span className="inline-flex items-center gap-1 rounded-full border border-rose-500/40 bg-rose-500/10 px-2.5 py-0.5 text-[11px] font-semibold text-rose-300">
                        FAILED
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 rounded-full border border-cyan-500/30 bg-cyan-500/10 px-2.5 py-0.5 text-[11px] font-semibold text-cyan-300">
                        <Clock className="h-3 w-3" aria-hidden="true" />
                        {run.status}
                      </span>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
