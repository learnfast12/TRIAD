"use client";

import React from "react";
import { CheckCircle2, ShieldAlert, XCircle } from "lucide-react";
import type { AgentReview } from "@/lib/types";
import { SeverityBadge } from "@/components/ui/StatusBadge";

interface Props {
  reviews: AgentReview[];
}

export function ReviewCentreView({ reviews }: Props) {
  const resolvedCount = reviews.filter((r) => r.resolution_status === "RESOLVED").length;
  const openOrUnresolved = reviews.filter(
    (r) => r.resolution_status === "OPEN" || r.resolution_status === "UNRESOLVED"
  ).length;

  return (
    <div className="space-y-6">
      <div className="surface-card flex flex-wrap items-center justify-between gap-4 p-5">
        <div>
          <h2 className="text-lg font-bold text-white">Devil&apos;s Advocate Review Centre</h2>
          <p className="text-xs text-slate-400">
            Independent adversarial audit findings, evidence, and Workhorse resolution tracking across cycles.
          </p>
        </div>

        <div className="flex items-center gap-3 text-xs font-semibold">
          <span className="rounded-md border border-emerald-500/30 bg-emerald-500/10 px-3 py-1 text-emerald-300">
            {resolvedCount} Resolved
          </span>
          <span className="rounded-md border border-rose-500/30 bg-rose-500/10 px-3 py-1 text-rose-300">
            {openOrUnresolved} Open / Unresolved
          </span>
        </div>
      </div>

      {reviews.length === 0 ? (
        <div className="surface-card p-6 text-sm text-slate-400">
          No adversarial findings recorded for this event yet.
        </div>
      ) : (
        <div className="space-y-4">
          {reviews.map((rev) => {
            const isResolved = rev.resolution_status === "RESOLVED";
            return (
              <article
                key={rev.id}
                className={`surface-card space-y-3 p-5 ${
                  isResolved ? "border-emerald-500/25 opacity-90" : "border-rose-500/35"
                }`}
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="flex flex-wrap items-center gap-2">
                    <ShieldAlert
                      className={`h-4 w-4 ${isResolved ? "text-emerald-400" : "text-amber-400"}`}
                      aria-hidden="true"
                    />
                    <span className="font-mono text-xs text-slate-400">Cycle {rev.cycle_number}</span>
                    <SeverityBadge severity={rev.severity} />
                    <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-[11px] uppercase text-cyan-300">
                      {rev.affected_component}
                    </span>
                    <h3 className="text-sm font-semibold text-white">{rev.title}</h3>
                  </div>

                  {isResolved ? (
                    <span className="inline-flex items-center gap-1 rounded-full border border-emerald-500/40 bg-emerald-500/10 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-300">
                      <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                      RESOLVED
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1 rounded-full border border-rose-500/40 bg-rose-500/10 px-2.5 py-0.5 text-[11px] font-semibold text-rose-300">
                      <XCircle className="h-3 w-3" aria-hidden="true" />
                      {rev.resolution_status}
                    </span>
                  )}
                </div>

                <div className="grid gap-3 text-xs sm:grid-cols-3">
                  <div className="rounded-lg border border-slate-800 bg-obsidian/80 p-3">
                    <div className="font-semibold text-slate-300">Evidence</div>
                    <p className="mt-1 text-slate-400">{rev.evidence}</p>
                  </div>
                  <div className="rounded-lg border border-slate-800 bg-obsidian/80 p-3">
                    <div className="font-semibold text-slate-300">Operational Impact</div>
                    <p className="mt-1 text-slate-400">{rev.explanation}</p>
                  </div>
                  <div className="rounded-lg border border-slate-800 bg-obsidian/80 p-3">
                    <div className="font-semibold text-cyan-300">Correction Instruction</div>
                    <p className="mt-1 text-slate-300">{rev.suggested_correction}</p>
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
}
