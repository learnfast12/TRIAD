"use client";

import React from "react";
import {
  AlertOctagon,
  AlertTriangle,
  CheckCircle2,
  Clock,
  ShieldAlert,
  Sparkles,
} from "lucide-react";
import { cn, formatEvidenceLabel } from "@/lib/utils";

export function ReadinessBadge({ status }: { status: string }) {
  if (status === "READY") {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-500/40 bg-emerald-500/10 px-2.5 py-1 text-xs font-semibold text-emerald-300">
        <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
        READY
      </span>
    );
  }
  if (status === "READY_WITH_WARNINGS") {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full border border-amber-500/40 bg-amber-500/10 px-2.5 py-1 text-xs font-semibold text-amber-300">
        <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
        READY WITH WARNINGS
      </span>
    );
  }
  if (status === "BLOCKED" || status === "FAILED") {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full border border-rose-500/40 bg-rose-500/10 px-2.5 py-1 text-xs font-semibold text-rose-300">
        <AlertOctagon className="h-3.5 w-3.5" aria-hidden="true" />
        {status}
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full border border-slate-600 bg-slate-800/70 px-2.5 py-1 text-xs font-medium text-slate-300">
      <Clock className="h-3.5 w-3.5" aria-hidden="true" />
      {status}
    </span>
  );
}

export function EvidencePill({ status }: { status: string }) {
  const styles: Record<string, string> = {
    USER_PROVIDED: "border-cyan-500/30 bg-cyan-500/10 text-cyan-300",
    SYSTEM_CALCULATED: "border-emerald-500/30 bg-emerald-500/10 text-emerald-300",
    EXTERNALLY_VERIFIED: "border-emerald-400/50 bg-emerald-500/20 text-emerald-200",
    AI_ESTIMATED: "border-violet-500/30 bg-violet-500/10 text-violet-300",
    REQUIRES_CONFIRMATION: "border-amber-500/40 bg-amber-500/10 text-amber-300",
    UNVERIFIED: "border-rose-500/30 bg-rose-500/10 text-rose-300",
  };
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded border px-2 py-0.5 font-mono text-[11px] font-medium",
        styles[status] || "border-slate-700 bg-slate-800 text-slate-300"
      )}
    >
      {status === "AI_ESTIMATED" && <Sparkles className="h-2.5 w-2.5" aria-hidden="true" />}
      {status === "REQUIRES_CONFIRMATION" && (
        <ShieldAlert className="h-2.5 w-2.5" aria-hidden="true" />
      )}
      {formatEvidenceLabel(status)}
    </span>
  );
}

export function SeverityBadge({ severity }: { severity: string }) {
  const styles: Record<string, string> = {
    CRITICAL: "border-rose-500/50 bg-rose-500/15 text-rose-300",
    HIGH: "border-orange-500/50 bg-orange-500/15 text-orange-300",
    MEDIUM: "border-amber-500/40 bg-amber-500/10 text-amber-300",
    LOW: "border-slate-600 bg-slate-800 text-slate-300",
  };
  return (
    <span
      className={cn(
        "inline-flex items-center rounded border px-2 py-0.5 text-[11px] font-semibold tracking-wide",
        styles[severity] || styles.LOW
      )}
    >
      {severity}
    </span>
  );
}

export function ExecutionModeBadge({ mode }: { mode: string }) {
  const isLive = mode === "live_llm";
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 font-mono text-[11px] font-medium",
        isLive
          ? "border-cyan-500/40 bg-cyan-500/10 text-cyan-300"
          : "border-violet-500/40 bg-violet-500/10 text-violet-300"
      )}
      title={
        isLive
          ? "Executed with configured external LLM provider"
          : "Deterministic Demo Fixture Mode (no live LLM API key required)"
      }
    >
      <span
        className={cn(
          "h-1.5 w-1.5 rounded-full",
          isLive ? "bg-cyan-400" : "bg-violet-400"
        )}
        aria-hidden="true"
      />
      {isLive ? "LIVE LLM MODE" : "DEMO FIXTURE MODE"}
    </span>
  );
}
