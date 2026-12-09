"use client";

import React, { useState } from "react";
import { AlertOctagon, Clock, Edit3, Save, X } from "lucide-react";
import type { ScheduleItem } from "@/lib/types";
import { EvidencePill } from "@/components/ui/StatusBadge";

interface Props {
  schedule: ScheduleItem[];
  onSaveEdit: (
    itemId: string,
    updates: { title: string; track: string; start_time: string; end_time: string; owner_role: string }
  ) => Promise<void>;
}

export function ScheduleView({ schedule, onSaveEdit }: Props) {
  const [editingId, setEditingId] = useState<string | null>(null);
  const [form, setForm] = useState({
    title: "",
    track: "",
    start_time: "",
    end_time: "",
    owner_role: "",
  });
  const [saving, setSaving] = useState(false);

  function startEdit(item: ScheduleItem) {
    setEditingId(item.id);
    setForm({
      title: item.title,
      track: item.track,
      start_time: item.start_time,
      end_time: item.end_time,
      owner_role: item.owner_role,
    });
  }

  async function submitEdit(itemId: string) {
    setSaving(true);
    try {
      await onSaveEdit(itemId, form);
      setEditingId(null);
    } finally {
      setSaving(false);
    }
  }

  const tracks = Array.from(new Set(schedule.map((s) => s.track)));

  return (
    <div className="space-y-5">
      <div className="surface-card flex flex-wrap items-center justify-between gap-3 p-5">
        <div>
          <h2 className="text-lg font-bold text-white">Event Run-of-Show & Schedule</h2>
          <p className="text-xs text-slate-400">
            Track-checked schedule with conflict indicators. Edits automatically trigger versioning and revalidation.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {tracks.map((tr) => (
            <span
              key={tr}
              className="rounded-md border border-slate-700 bg-obsidian px-2.5 py-1 text-xs font-medium text-slate-300"
            >
              {tr}
            </span>
          ))}
        </div>
      </div>

      <div className="space-y-3">
        {schedule.map((item) => {
          const isEditing = editingId === item.id;
          return (
            <div
              key={item.id}
              className={`surface-card p-4 transition-colors ${
                item.has_conflict ? "border-rose-500/50 bg-rose-950/10" : ""
              }`}
            >
              {isEditing ? (
                <div className="grid gap-3 sm:grid-cols-6">
                  <input
                    aria-label="Session title"
                    value={form.title}
                    onChange={(e) => setForm({ ...form, title: e.target.value })}
                    className="rounded border border-slate-700 bg-obsidian px-2.5 py-1.5 text-xs text-white sm:col-span-2"
                  />
                  <input
                    aria-label="Track"
                    value={form.track}
                    onChange={(e) => setForm({ ...form, track: e.target.value })}
                    className="rounded border border-slate-700 bg-obsidian px-2.5 py-1.5 text-xs text-white"
                  />
                  <input
                    aria-label="Start time"
                    type="time"
                    value={form.start_time}
                    onChange={(e) => setForm({ ...form, start_time: e.target.value })}
                    className="rounded border border-slate-700 bg-obsidian px-2.5 py-1.5 text-xs text-white"
                  />
                  <input
                    aria-label="End time"
                    type="time"
                    value={form.end_time}
                    onChange={(e) => setForm({ ...form, end_time: e.target.value })}
                    className="rounded border border-slate-700 bg-obsidian px-2.5 py-1.5 text-xs text-white"
                  />
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      disabled={saving}
                      onClick={() => submitEdit(item.id)}
                      className="inline-flex items-center gap-1 rounded bg-cyan-500 px-3 py-1.5 text-xs font-semibold text-slate-950 hover:bg-cyan-400"
                    >
                      <Save className="h-3.5 w-3.5" aria-hidden="true" />
                      Save
                    </button>
                    <button
                      type="button"
                      onClick={() => setEditingId(null)}
                      className="inline-flex items-center rounded border border-slate-700 px-2.5 py-1.5 text-xs text-slate-300 hover:bg-slate-800"
                    >
                      <X className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  </div>
                </div>
              ) : (
                <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
                  <div className="flex items-start gap-4">
                    <div className="w-28 shrink-0 rounded-lg border border-slate-800 bg-obsidian px-3 py-2 text-center">
                      <div className="font-mono text-xs font-bold text-cyan-300">
                        {item.start_time} – {item.end_time}
                      </div>
                      <div className="mt-0.5 flex items-center justify-center gap-1 text-[11px] text-slate-400">
                        <Clock className="h-3 w-3" aria-hidden="true" />
                        {item.duration_minutes}m
                      </div>
                    </div>

                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <h3 className="text-sm font-semibold text-white">{item.title}</h3>
                        <span className="rounded bg-slate-800 px-2 py-0.5 text-[11px] text-slate-300">
                          {item.track}
                        </span>
                        <EvidencePill status={item.evidence_status} />
                      </div>
                      <p className="text-xs text-slate-400">{item.description}</p>
                      <div className="text-[11px] text-slate-400">Owner: {item.owner_role}</div>
                      {item.has_conflict && item.conflict_note && (
                        <div className="mt-1 inline-flex items-center gap-1.5 rounded border border-rose-500/40 bg-rose-500/10 px-2.5 py-1 text-xs text-rose-200">
                          <AlertOctagon className="h-3.5 w-3.5" aria-hidden="true" />
                          {item.conflict_note}
                        </div>
                      )}
                    </div>
                  </div>

                  <button
                    type="button"
                    onClick={() => startEdit(item)}
                    className="inline-flex shrink-0 items-center gap-1.5 self-start rounded-md border border-slate-700 bg-slate-800/80 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700"
                  >
                    <Edit3 className="h-3.5 w-3.5" aria-hidden="true" />
                    Edit Slot
                  </button>
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
