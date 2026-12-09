"use client";

import React from "react";
import { AlertOctagon, AlertTriangle, CheckCircle2, RefreshCw } from "lucide-react";
import type { ValidationSummary } from "@/lib/types";
import { ReadinessBadge } from "@/components/ui/StatusBadge";

interface Props {
  validation: ValidationSummary;
  revalidating: boolean;
  onRevalidate: () => void;
}

export function ValidationCentreView({ validation, revalidating, onRevalidate }: Props) {
  return (
    <div className="space-y-6">
      <div className="surface-card flex flex-wrap items-center justify-between gap-4 p-5">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-3">
            <h2 className="text-lg font-bold text-white">Deterministic Validation Centre</h2>
            <ReadinessBadge status={validation.readiness_status} />
            {validation.is_stale && (
              <span className="rounded-full border border-amber-500/40 bg-amber-500/15 px-2.5 py-0.5 text-[11px] font-semibold text-amber-300">
                STALE — REVALIDATION REQUIRED
              </span>
            )}
          </div>
          <p className="text-xs text-slate-400">
            Pure-Python constraint verification independent of LLM output.{" "}
            {validation.validated_at &&
              `Last validated: ${new Date(validation.validated_at).toLocaleString()}`}
          </p>
        </div>

        <button
          type="button"
          onClick={onRevalidate}
          disabled={revalidating}
          className="inline-flex items-center gap-2 rounded-lg bg-cyan-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-cyan-400 disabled:opacity-60"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${revalidating ? "animate-spin" : ""}`} aria-hidden="true" />
          {revalidating ? "Validating..." : "Run Deterministic Check"}
        </button>
      </div>

      {/* Counts */}
      <div className="grid gap-4 sm:grid-cols-3">
        <div className="surface-card p-4">
          <div className="text-xs text-slate-400">Passed Checks</div>
          <div className="mt-1 font-mono text-2xl font-bold text-emerald-300">
            {validation.passed_count}
          </div>
        </div>
        <div className="surface-card p-4">
          <div className="text-xs text-slate-400">Warnings</div>
          <div className="mt-1 font-mono text-2xl font-bold text-amber-300">
            {validation.warning_count}
          </div>
        </div>
        <div className="surface-card p-4">
          <div className="text-xs text-slate-400">Hard Failures</div>
          <div className="mt-1 font-mono text-2xl font-bold text-rose-400">
            {validation.hard_fail_count}
          </div>
        </div>
      </div>

      {/* Unverified Assumptions */}
      {validation.unverified_assumptions.length > 0 && (
        <div className="surface-card border-amber-500/30 bg-amber-950/10 p-5">
          <h3 className="text-sm font-semibold text-amber-300">
            Unverified Assumptions Requiring Confirmation ({validation.unverified_assumptions.length})
          </h3>
          <ul className="mt-2 list-disc space-y-1 pl-5 text-xs text-amber-100">
            {validation.unverified_assumptions.map((item, idx) => (
              <li key={idx}>{item}</li>
            ))}
          </ul>
        </div>
      )}

      {/* Check-by-Check List */}
      <div className="surface-card divide-y divide-slate-800/80">
        {validation.checks.map((chk) => (
          <div key={chk.id} className="flex items-start justify-between gap-4 p-4">
            <div className="flex items-start gap-3">
              {chk.status === "PASS" ? (
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" aria-hidden="true" />
              ) : chk.status === "WARNING" ? (
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" aria-hidden="true" />
              ) : (
                <AlertOctagon className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" aria-hidden="true" />
              )}
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono text-xs font-bold text-white">{chk.check_code}</span>
                  <span className="rounded bg-slate-800 px-2 py-0.5 text-[11px] uppercase text-slate-300">
                    {chk.category}
                  </span>
                </div>
                <p className="mt-1 text-xs text-slate-300">{chk.message}</p>
              </div>
            </div>

            <span
              className={`shrink-0 rounded px-2 py-0.5 font-mono text-[11px] font-semibold ${
                chk.status === "PASS"
                  ? "bg-emerald-500/15 text-emerald-300"
                  : chk.status === "WARNING"
                  ? "bg-amber-500/15 text-amber-300"
                  : "bg-rose-500/15 text-rose-300"
              }`}
            >
              {chk.status}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}
