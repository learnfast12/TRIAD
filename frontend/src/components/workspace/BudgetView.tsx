"use client";

import React, { useState } from "react";
import { AlertTriangle, Edit3, Save, X } from "lucide-react";
import type { BudgetItem, EventPlan, EventRecord } from "@/lib/types";
import { formatMoney } from "@/lib/utils";
import { EvidencePill } from "@/components/ui/StatusBadge";

interface Props {
  event: EventRecord;
  plan: EventPlan;
  onPatchBudget: (itemId: string, quantity: number, unitCost: number) => Promise<void>;
}

export function BudgetView({ event, plan, onPatchBudget }: Props) {
  const [editingId, setEditingId] = useState<string | null>(null);
  const [qty, setQty] = useState("");
  const [unitCost, setUnitCost] = useState("");
  const [saving, setSaving] = useState(false);

  const byCategory = plan.budget_items.reduce<Record<string, number>>((acc, item) => {
    acc[item.category] = (acc[item.category] || 0) + item.total_cost;
    return acc;
  }, {});

  const utilizationPct =
    event.budget_ceiling > 0
      ? Math.min(100, Math.round((plan.estimated_total / event.budget_ceiling) * 100))
      : 100;
  const isOverBudget = plan.remaining_balance < 0;

  function startEdit(item: BudgetItem) {
    setEditingId(item.id);
    setQty(String(item.quantity));
    setUnitCost(String(item.unit_cost));
  }

  async function saveEdit(itemId: string) {
    setSaving(true);
    try {
      await onPatchBudget(itemId, Number(qty), Number(unitCost));
      setEditingId(null);
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="space-y-6">
      {/* Financial Summary Cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="surface-card p-4">
          <div className="text-xs text-slate-400">Budget Ceiling</div>
          <div className="mt-1 font-mono text-xl font-bold text-white">
            {formatMoney(event.budget_ceiling, event.currency)}
          </div>
        </div>
        <div className="surface-card p-4">
          <div className="text-xs text-slate-400">Estimated Total (incl. {plan.contingency_percent}%)</div>
          <div className="mt-1 font-mono text-xl font-bold text-cyan-300">
            {formatMoney(plan.estimated_total, event.currency)}
          </div>
          <div className="mt-0.5 font-mono text-[11px] text-slate-400">
            Subtotal {formatMoney(plan.estimated_subtotal, event.currency)} + Contingency{" "}
            {formatMoney(plan.contingency_amount, event.currency)}
          </div>
        </div>
        <div className="surface-card p-4">
          <div className="text-xs text-slate-400">Remaining Balance</div>
          <div
            className={`mt-1 font-mono text-xl font-bold ${
              isOverBudget ? "text-rose-400" : "text-emerald-300"
            }`}
          >
            {formatMoney(plan.remaining_balance, event.currency)}
          </div>
        </div>
        <div className="surface-card p-4">
          <div className="text-xs text-slate-400">Ceiling Utilization</div>
          <div className="mt-1 font-mono text-xl font-bold text-white">{utilizationPct}%</div>
          <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-slate-800">
            <div
              className={`h-full rounded-full ${isOverBudget ? "bg-rose-500" : "bg-cyan-400"}`}
              style={{ width: `${utilizationPct}%` }}
            />
          </div>
        </div>
      </div>

      {isOverBudget && (
        <div
          role="alert"
          className="flex items-center gap-2 rounded-lg border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-200"
        >
          <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
          Budget overrun detected: estimated total exceeds ceiling by{" "}
          {formatMoney(Math.abs(plan.remaining_balance), event.currency)}.
        </div>
      )}

      {/* Category Breakdown Chart */}
      <div className="surface-card space-y-4 p-5">
        <h3 className="text-sm font-semibold text-white">Category Allocation Breakdown</h3>
        <div className="space-y-3">
          {Object.entries(byCategory).map(([cat, amount]) => {
            const pct =
              plan.estimated_subtotal > 0
                ? Math.round((amount / plan.estimated_subtotal) * 100)
                : 0;
            return (
              <div key={cat} className="space-y-1">
                <div className="flex justify-between text-xs">
                  <span className="font-medium text-slate-200">{cat}</span>
                  <span className="font-mono text-slate-300">
                    {formatMoney(amount, event.currency)} ({pct}%)
                  </span>
                </div>
                <div className="h-2 w-full overflow-hidden rounded-full bg-slate-800/90">
                  <div
                    className="h-full rounded-full bg-violet-500"
                    style={{ width: `${Math.max(3, pct)}%` }}
                  />
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Itemized Budget Table */}
      <div className="surface-card overflow-x-auto">
        <table className="w-full min-w-[720px] text-left text-xs">
          <thead className="border-b border-slate-800 bg-obsidian/60 text-slate-400">
            <tr>
              <th className="px-4 py-3 font-semibold">Category</th>
              <th className="px-4 py-3 font-semibold">Line Item</th>
              <th className="px-4 py-3 font-semibold">Qty</th>
              <th className="px-4 py-3 font-semibold">Unit Cost</th>
              <th className="px-4 py-3 font-semibold">Total</th>
              <th className="px-4 py-3 font-semibold">Evidence</th>
              <th className="px-4 py-3 font-semibold">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/80">
            {plan.budget_items.map((item) => {
              const isEditing = editingId === item.id;
              return (
                <tr key={item.id} className="hover:bg-slate-900/40">
                  <td className="px-4 py-3 font-medium text-slate-300">{item.category}</td>
                  <td className="px-4 py-3">
                    <div className="font-medium text-white">{item.item_name}</div>
                    {item.notes && <div className="text-[11px] text-slate-400">{item.notes}</div>}
                  </td>
                  <td className="px-4 py-3 font-mono text-slate-200">
                    {isEditing ? (
                      <input
                        aria-label="Quantity"
                        type="number"
                        min={0}
                        value={qty}
                        onChange={(e) => setQty(e.target.value)}
                        className="w-20 rounded border border-slate-700 bg-obsidian px-2 py-1 text-white"
                      />
                    ) : (
                      `${item.quantity} ${item.unit}`
                    )}
                  </td>
                  <td className="px-4 py-3 font-mono text-slate-200">
                    {isEditing ? (
                      <input
                        aria-label="Unit cost"
                        type="number"
                        min={0}
                        value={unitCost}
                        onChange={(e) => setUnitCost(e.target.value)}
                        className="w-24 rounded border border-slate-700 bg-obsidian px-2 py-1 text-white"
                      />
                    ) : (
                      formatMoney(item.unit_cost, event.currency)
                    )}
                  </td>
                  <td className="px-4 py-3 font-mono font-semibold text-white">
                    {formatMoney(item.total_cost, event.currency)}
                  </td>
                  <td className="px-4 py-3">
                    <EvidencePill status={item.evidence_status} />
                  </td>
                  <td className="px-4 py-3">
                    {isEditing ? (
                      <div className="flex items-center gap-1.5">
                        <button
                          type="button"
                          disabled={saving}
                          onClick={() => saveEdit(item.id)}
                          aria-label="Save budget item"
                          className="rounded bg-cyan-500 p-1.5 text-slate-950 hover:bg-cyan-400"
                        >
                          <Save className="h-3.5 w-3.5" aria-hidden="true" />
                        </button>
                        <button
                          type="button"
                          onClick={() => setEditingId(null)}
                          aria-label="Cancel budget edit"
                          className="rounded border border-slate-700 p-1.5 text-slate-300"
                        >
                          <X className="h-3.5 w-3.5" aria-hidden="true" />
                        </button>
                      </div>
                    ) : (
                      <button
                        type="button"
                        onClick={() => startEdit(item)}
                        className="inline-flex items-center gap-1 rounded border border-slate-700 bg-slate-800 px-2.5 py-1 text-slate-200 hover:bg-slate-700"
                      >
                        <Edit3 className="h-3 w-3" aria-hidden="true" />
                        Edit
                      </button>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
