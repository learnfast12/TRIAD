"use client";

import React, { useState } from "react";
import { Download, FileSpreadsheet, FileText, GitCommit, History } from "lucide-react";
import { downloadExport } from "@/lib/api";
import type { EventRecord, PlanVersionRecord, RevisionHistoryRecord } from "@/lib/types";
import { ReadinessBadge } from "@/components/ui/StatusBadge";

interface Props {
  event: EventRecord;
  versions: PlanVersionRecord[];
  revisions: RevisionHistoryRecord[];
}

export function VersionsAndExportView({ event, versions, revisions }: Props) {
  const [downloading, setDownloading] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function handleExport(format: "pdf" | "csv" | "json") {
    setDownloading(format);
    setError(null);
    try {
      const slug = event.name.toLowerCase().replace(/[^a-z0-9]+/g, "_").slice(0, 32);
      await downloadExport(event.id, format, `${slug}_execution_pack.${format}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Export failed.");
    } finally {
      setDownloading(null);
    }
  }

  return (
    <div className="space-y-8">
      {/* Export Centre */}
      <section className="surface-card space-y-4 p-6">
        <div>
          <h2 className="text-lg font-bold text-white">Execution Pack Export Centre</h2>
          <p className="text-xs text-slate-400">
            Generate a complete event execution pack containing overview, schedule, itemized budget,
            checklist, resource plan, risk register, validation report, and unresolved assumptions.
          </p>
        </div>

        {error && (
          <div role="alert" className="rounded border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-200">
            {error}
          </div>
        )}

        <div className="flex flex-wrap gap-3">
          <button
            type="button"
            disabled={downloading !== null}
            onClick={() => handleExport("pdf")}
            className="inline-flex items-center gap-2 rounded-lg bg-violet-600 px-4 py-2.5 text-xs font-semibold text-white hover:bg-violet-500 disabled:opacity-60"
          >
            <FileText className="h-4 w-4" aria-hidden="true" />
            {downloading === "pdf" ? "Generating PDF..." : "Download PDF Execution Pack"}
          </button>

          <button
            type="button"
            disabled={downloading !== null}
            onClick={() => handleExport("csv")}
            className="inline-flex items-center gap-2 rounded-lg border border-cyan-500/40 bg-cyan-500/10 px-4 py-2.5 text-xs font-semibold text-cyan-200 hover:bg-cyan-500/20 disabled:opacity-60"
          >
            <FileSpreadsheet className="h-4 w-4" aria-hidden="true" />
            {downloading === "csv" ? "Generating CSV..." : "Download CSV Bundle"}
          </button>

          <button
            type="button"
            disabled={downloading !== null}
            onClick={() => handleExport("json")}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-700 bg-slate-800 px-4 py-2.5 text-xs font-semibold text-slate-200 hover:bg-slate-700 disabled:opacity-60"
          >
            <Download className="h-4 w-4" aria-hidden="true" />
            {downloading === "json" ? "Exporting JSON..." : "Download Structured JSON"}
          </button>
        </div>
      </section>

      {/* Plan Versions */}
      <section className="space-y-3">
        <div className="flex items-center gap-2">
          <GitCommit className="h-4 w-4 text-cyan-300" aria-hidden="true" />
          <h3 className="text-base font-bold text-white">Plan Version Snapshots</h3>
        </div>
        <div className="surface-card divide-y divide-slate-800">
          {versions.map((ver) => (
            <div key={ver.id} className="flex flex-wrap items-center justify-between gap-3 p-4">
              <div>
                <div className="flex items-center gap-2.5">
                  <span className="font-mono text-sm font-bold text-cyan-300">
                    v{ver.version_number}
                  </span>
                  <ReadinessBadge status={ver.readiness_status} />
                  <span className="text-xs text-slate-400">by {ver.created_by}</span>
                </div>
                <p className="mt-1 text-xs text-slate-300">{ver.change_summary}</p>
              </div>
              <span className="font-mono text-[11px] text-slate-500">
                {new Date(ver.created_at).toLocaleString()}
              </span>
            </div>
          ))}
        </div>
      </section>

      {/* Revision History */}
      <section className="space-y-3">
        <div className="flex items-center gap-2">
          <History className="h-4 w-4 text-violet-300" aria-hidden="true" />
          <h3 className="text-base font-bold text-white">Change Impact & Revision Audit Trail</h3>
        </div>
        <div className="surface-card divide-y divide-slate-800">
          {revisions.map((rev) => (
            <div key={rev.id} className="space-y-2 p-4 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="font-mono font-bold text-white">
                    v{rev.from_version} → v{rev.to_version}
                  </span>
                  <span className="rounded bg-slate-800 px-2 py-0.5 text-slate-300">{rev.actor}</span>
                  {rev.triggered_revalidation && (
                    <span className="rounded bg-emerald-500/15 px-2 py-0.5 text-emerald-300">
                      Revalidated
                    </span>
                  )}
                </div>
                <span className="font-mono text-[11px] text-slate-500">
                  {new Date(rev.created_at).toLocaleString()}
                </span>
              </div>
              <p className="text-slate-300">{rev.change_reason}</p>
              <div className="flex flex-wrap gap-1.5">
                {rev.impacted_components_json.map((comp) => (
                  <span
                    key={comp}
                    className="rounded border border-slate-700 bg-obsidian px-2 py-0.5 font-mono text-[11px] text-cyan-300"
                  >
                    impact: {comp}
                  </span>
                ))}
              </div>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
