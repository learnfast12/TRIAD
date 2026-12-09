"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { motion } from "motion/react";
import {
  ArrowRight,
  Bot,
  Calendar,
  CheckCircle2,
  Cpu,
  FileCheck2,
  GitBranch,
  Play,
  ShieldAlert,
  SlidersHorizontal,
  Sparkles,
  Users,
  Wallet,
} from "lucide-react";
import { generatePlan, listEvents, seedDemoEvent } from "@/lib/api";
import type { EventRecord } from "@/lib/types";
import { formatMoney } from "@/lib/utils";
import { ReadinessBadge } from "@/components/ui/StatusBadge";

const AGENTS = [
  {
    name: "Mastermind",
    role: "Strategic Architect",
    accent: "border-violet-500/40 bg-violet-500/10 text-violet-300",
    icon: Sparkles,
    summary:
      "Classifies hard vs. soft constraints, surfaces missing requirements, and decomposes the brief into a dependency-aware task DAG.",
  },
  {
    name: "Workhorse",
    role: "Execution Engineer",
    accent: "border-cyan-500/40 bg-cyan-500/10 text-cyan-300",
    icon: Cpu,
    summary:
      "Generates the itemized budget, track schedule, resource plan, and checklist—then surgically revises flagged items across bounded cycles.",
  },
  {
    name: "Devil's Advocate",
    role: "Independent Reviewer",
    accent: "border-amber-500/40 bg-amber-500/10 text-amber-300",
    icon: ShieldAlert,
    summary:
      "Audits Workhorse output with zero rubber-stamping, issuing severity-ranked findings and concrete correction instructions.",
  },
];

const WORKFLOW_STAGES = [
  "1. Input & Constraint Guard",
  "2. Mastermind Blueprint",
  "3. Workhorse Execution",
  "4. Deterministic Engine",
  "5. Devil's Advocate Audit",
  "6. Bounded Revision Loop",
];

export default function HomePage() {
  const router = useRouter();
  const [events, setEvents] = useState<EventRecord[]>([]);
  const [loadingEvents, setLoadingEvents] = useState(true);
  const [runningDemo, setRunningDemo] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    listEvents()
      .then((res) => {
        if (active) setEvents(res.items);
      })
      .catch(() => {
        // Backend may still be booting
      })
      .finally(() => {
        if (active) setLoadingEvents(false);
      });
    return () => {
      active = false;
    };
  }, []);

  async function handleRunFlagshipDemo() {
    setRunningDemo(true);
    setError(null);
    try {
      const demoEvent = await seedDemoEvent();
      await generatePlan(demoEvent.id, { seed_demo_flaws: true, run_async: false });
      router.push(`/events/${demoEvent.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to run flagship demo.");
      setRunningDemo(false);
    }
  }

  return (
    <div className="space-y-14">
      {/* Hero Section */}
      <section className="relative overflow-hidden rounded-2xl border border-slate-800 bg-navy-950/90 px-6 py-12 sm:px-10 sm:py-16">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -right-24 -top-24 h-80 w-80 rounded-full bg-violet-600/10 blur-3xl"
        />
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -bottom-24 left-1/3 h-72 w-72 rounded-full bg-cyan-500/10 blur-3xl"
        />

        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.35 }}
          className="relative max-w-3xl space-y-6"
        >
          <div className="inline-flex items-center gap-2 rounded-full border border-cyan-500/30 bg-cyan-500/10 px-3 py-1 text-xs font-semibold tracking-wide text-cyan-300">
            <Bot className="h-3.5 w-3.5" aria-hidden="true" />
            THE AGENT TRIO — INTELLIGENT EVENT OPERATIONS
          </div>

          <h1 className="text-3xl font-bold tracking-tight text-white sm:text-5xl">
            Plan intelligently. Challenge assumptions.{" "}
            <span className="text-cyan-300">Validate before execution.</span>
          </h1>

          <p className="text-base leading-relaxed text-slate-300 sm:text-lg">
            TRIAD transforms an event brief into a proof-carrying, budget-checked,
            and adversarially reviewed execution pack. An event plan is never marked ready
            just because an AI generated it—it earns readiness only after deterministic checks
            and independent critique pass.
          </p>

          {error && (
            <div
              role="alert"
              className="rounded-lg border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-200"
            >
              {error}
            </div>
          )}

          <div className="flex flex-wrap items-center gap-4 pt-2">
            <Link
              href="/events/new"
              className="inline-flex items-center gap-2 rounded-lg bg-violet-600 px-5 py-3 text-sm font-semibold text-white transition-colors hover:bg-violet-500"
            >
              Create New Event Plan
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>

            <button
              type="button"
              onClick={handleRunFlagshipDemo}
              disabled={runningDemo}
              className="inline-flex items-center gap-2 rounded-lg border border-cyan-500/40 bg-cyan-500/10 px-5 py-3 text-sm font-semibold text-cyan-200 transition-colors hover:bg-cyan-500/20 disabled:cursor-not-allowed disabled:opacity-60"
            >
              <Play className="h-4 w-4" aria-hidden="true" />
              {runningDemo
                ? "Running 3-Agent Orchestration..."
                : "Run Demo: College Tech Summit (200 guests, ₹75k)"}
            </button>
          </div>
        </motion.div>
      </section>

      {/* Three-Agent Architecture */}
      <section aria-labelledby="agents-heading" className="space-y-6">
        <div className="flex flex-col justify-between gap-2 sm:flex-row sm:items-end">
          <div>
            <h2 id="agents-heading" className="text-2xl font-bold text-white">
              Adversarial Three-Agent Architecture
            </h2>
            <p className="mt-1 text-sm text-slate-400">
              Separated contracts paired with a pure-Python deterministic validation engine.
            </p>
          </div>
        </div>

        <div className="grid gap-5 md:grid-cols-3">
          {AGENTS.map((agent) => {
            const Icon = agent.icon;
            return (
              <article key={agent.name} className="surface-card flex flex-col justify-between p-6">
                <div className="space-y-4">
                  <div className="flex items-center justify-between">
                    <span
                      className={`inline-flex h-10 w-10 items-center justify-center rounded-lg border ${agent.accent}`}
                    >
                      <Icon className="h-5 w-5" aria-hidden="true" />
                    </span>
                    <span className="font-mono text-xs uppercase tracking-wider text-slate-400">
                      {agent.role}
                    </span>
                  </div>
                  <h3 className="text-lg font-semibold text-white">{agent.name}</h3>
                  <p className="text-sm leading-relaxed text-slate-300">{agent.summary}</p>
                </div>
              </article>
            );
          })}
        </div>
      </section>

      {/* Workflow Visualization + Differentiators */}
      <section aria-labelledby="workflow-heading" className="surface-card space-y-6 p-6 sm:p-8">
        <div>
          <h2 id="workflow-heading" className="text-xl font-bold text-white">
            Bounded Orchestration & Proof-Carrying Guarantees
          </h2>
          <p className="mt-1 text-sm text-slate-400">
            Up to 3 deterministic revision cycles before finalizing as READY, READY_WITH_WARNINGS, or BLOCKED.
          </p>
        </div>

        <ol className="grid gap-3 sm:grid-cols-2 lg:grid-cols-6">
          {WORKFLOW_STAGES.map((stage) => (
            <li
              key={stage}
              className="rounded-lg border border-slate-800 bg-obsidian/80 px-3.5 py-3 text-xs font-medium text-slate-200"
            >
              {stage}
            </li>
          ))}
        </ol>

        <div className="grid gap-4 pt-2 sm:grid-cols-2 lg:grid-cols-4">
          <div className="flex items-start gap-3">
            <FileCheck2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" aria-hidden="true" />
            <div className="text-xs text-slate-300">
              <strong className="block text-white">Deterministic Validator</strong>
              Checks arithmetic, overlaps, NetworkX DAG cycles, capacity & catering ratios.
            </div>
          </div>
          <div className="flex items-start gap-3">
            <SlidersHorizontal className="mt-0.5 h-4 w-4 shrink-0 text-cyan-400" aria-hidden="true" />
            <div className="text-xs text-slate-300">
              <strong className="block text-white">What-If Simulator</strong>
              Instant recalculated budget, catering, and readiness impact without mutating saved plans.
            </div>
          </div>
          <div className="flex items-start gap-3">
            <GitBranch className="mt-0.5 h-4 w-4 shrink-0 text-violet-400" aria-hidden="true" />
            <div className="text-xs text-slate-300">
              <strong className="block text-white">Change Impact & Versioning</strong>
              Tracks field diffs, impacted modules, stale checks, and immutable snapshots.
            </div>
          </div>
          <div className="flex items-start gap-3">
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" aria-hidden="true" />
            <div className="text-xs text-slate-300">
              <strong className="block text-white">Evidence Provenance</strong>
              Every line item explicitly discloses User Provided vs. AI Estimated vs. Unverified.
            </div>
          </div>
        </div>
      </section>

      {/* Active Workspace Events */}
      <section aria-labelledby="recent-events-heading" className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 id="recent-events-heading" className="text-xl font-bold text-white">
            Your Workspace Events
          </h2>
          <Link
            href="/events/new"
            className="text-sm font-medium text-cyan-300 hover:text-cyan-200"
          >
            + Create Event
          </Link>
        </div>

        {loadingEvents ? (
          <div className="surface-card p-6 text-sm text-slate-400">
            Loading workspace events...
          </div>
        ) : events.length === 0 ? (
          <div className="surface-card flex flex-col items-start justify-between gap-4 p-6 sm:flex-row sm:items-center">
            <div>
              <p className="text-sm font-medium text-slate-200">No events in this workspace yet.</p>
              <p className="text-xs text-slate-400">
                Start with a custom event brief or run the College Technical Summit demo sequence.
              </p>
            </div>
            <Link
              href="/events/new"
              className="rounded-md border border-slate-700 bg-slate-800 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-700"
            >
              Create First Event
            </Link>
          </div>
        ) : (
          <div className="grid gap-4 md:grid-cols-2">
            {events.map((ev) => (
              <Link
                key={ev.id}
                href={`/events/${ev.id}`}
                className="surface-card group block p-5 transition-colors hover:border-cyan-500/40"
              >
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <h3 className="font-semibold text-white group-hover:text-cyan-300">
                      {ev.name}
                    </h3>
                    <p className="mt-0.5 text-xs text-slate-400">{ev.event_type}</p>
                  </div>
                  <ReadinessBadge status={ev.status} />
                </div>

                <div className="mt-4 grid grid-cols-3 gap-2 border-t border-slate-800/80 pt-3 text-xs text-slate-300">
                  <div className="flex items-center gap-1.5">
                    <Calendar className="h-3.5 w-3.5 text-slate-400" aria-hidden="true" />
                    {ev.event_date}
                  </div>
                  <div className="flex items-center gap-1.5">
                    <Users className="h-3.5 w-3.5 text-slate-400" aria-hidden="true" />
                    {ev.expected_attendance} guests
                  </div>
                  <div className="flex items-center gap-1.5">
                    <Wallet className="h-3.5 w-3.5 text-slate-400" aria-hidden="true" />
                    {formatMoney(ev.budget_ceiling, ev.currency)}
                  </div>
                </div>
              </Link>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
