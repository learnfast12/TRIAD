"use client";

import React from "react";
import { GitBranch } from "lucide-react";
import type { ChecklistTask, ResourceAllocation } from "@/lib/types";
import { EvidencePill, SeverityBadge } from "@/components/ui/StatusBadge";

interface Props {
  tasks: ChecklistTask[];
  resources: ResourceAllocation[];
  onToggleTaskStatus: (taskId: string, status: ChecklistTask["status"]) => Promise<void>;
}

export function TasksResourcesView({ tasks, resources, onToggleTaskStatus }: Props) {
  return (
    <div className="space-y-8">
      {/* Resource Allocations */}
      <section className="space-y-4">
        <div>
          <h2 className="text-lg font-bold text-white">Resource Allocation Plan</h2>
          <p className="text-xs text-slate-400">
            Required vs. allocated quantities verified against expected guest count.
          </p>
        </div>

        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {resources.map((res) => {
            const ratio =
              res.required_quantity > 0
                ? Math.min(100, Math.round((res.allocated_quantity / res.required_quantity) * 100))
                : 100;
            const shortfall = res.allocated_quantity < res.required_quantity;
            return (
              <div
                key={res.id}
                className={`surface-card space-y-2.5 p-4 ${
                  shortfall ? "border-rose-500/40" : ""
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="text-xs font-semibold text-white">{res.resource_name}</div>
                    <div className="text-[11px] text-slate-400">{res.category}</div>
                  </div>
                  <EvidencePill status={res.evidence_status} />
                </div>

                <div className="font-mono text-sm font-bold text-cyan-300">
                  {res.allocated_quantity} / {res.required_quantity} {res.unit}
                </div>

                <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-800">
                  <div
                    className={`h-full rounded-full ${shortfall ? "bg-rose-500" : "bg-emerald-400"}`}
                    style={{ width: `${ratio}%` }}
                  />
                </div>

                {res.notes && <p className="text-[11px] text-slate-400">{res.notes}</p>}
              </div>
            );
          })}
        </div>
      </section>

      {/* Dependency-Aware Checklist */}
      <section className="space-y-4">
        <div>
          <h2 className="text-lg font-bold text-white">Dependency-Aware Operational Checklist</h2>
          <p className="text-xs text-slate-400">
            Task DAG verified acyclic by NetworkX deterministic check.
          </p>
        </div>

        <div className="surface-card overflow-x-auto">
          <table className="w-full min-w-[760px] text-left text-xs">
            <thead className="border-b border-slate-800 bg-obsidian/60 text-slate-400">
              <tr>
                <th className="px-4 py-3 font-semibold">Code</th>
                <th className="px-4 py-3 font-semibold">Task & Acceptance Criteria</th>
                <th className="px-4 py-3 font-semibold">Priority</th>
                <th className="px-4 py-3 font-semibold">Owner & Due</th>
                <th className="px-4 py-3 font-semibold">Dependencies</th>
                <th className="px-4 py-3 font-semibold">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/80">
              {tasks.map((task) => (
                <tr key={task.id} className="hover:bg-slate-900/40">
                  <td className="px-4 py-3 font-mono font-bold text-cyan-300">{task.task_code}</td>
                  <td className="px-4 py-3">
                    <div className="font-semibold text-white">{task.title}</div>
                    <div className="mt-0.5 text-[11px] text-slate-400">{task.acceptance_criteria}</div>
                  </td>
                  <td className="px-4 py-3">
                    <SeverityBadge severity={task.priority} />
                  </td>
                  <td className="px-4 py-3">
                    <div className="text-slate-200">{task.assigned_role}</div>
                    <div className="font-mono text-[11px] text-slate-400">{task.due_date_label}</div>
                  </td>
                  <td className="px-4 py-3 font-mono text-[11px] text-slate-300">
                    {task.depends_on_codes.length > 0 ? (
                      <span className="inline-flex items-center gap-1">
                        <GitBranch className="h-3 w-3 text-violet-400" aria-hidden="true" />
                        {task.depends_on_codes.join(", ")}
                      </span>
                    ) : (
                      <span className="text-slate-500">Root</span>
                    )}
                  </td>
                  <td className="px-4 py-3">
                    <select
                      aria-label={`Status for ${task.task_code}`}
                      value={task.status}
                      onChange={(e) =>
                        onToggleTaskStatus(task.id, e.target.value as ChecklistTask["status"])
                      }
                      className="rounded border border-slate-700 bg-obsidian px-2.5 py-1 text-xs text-white"
                    >
                      <option value="PENDING">PENDING</option>
                      <option value="IN_PROGRESS">IN_PROGRESS</option>
                      <option value="COMPLETED">COMPLETED</option>
                      <option value="BLOCKED">BLOCKED</option>
                    </select>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
