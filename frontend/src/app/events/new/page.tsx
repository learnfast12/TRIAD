"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { ArrowLeft, Plus, Sparkles, Trash2 } from "lucide-react";
import Link from "next/link";
import { createEvent, generatePlan } from "@/lib/api";

interface DraftRequirement {
  category: string;
  title: string;
  description: string;
  priority: "HARD_CONSTRAINT" | "SOFT_PREFERENCE" | "UNRESOLVED_REQUIREMENT";
}

export default function NewEventPage() {
  const router = useRouter();

  const defaultDate = new Date(Date.now() + 30 * 86400_000).toISOString().slice(0, 10);

  const [name, setName] = useState("");
  const [eventType, setEventType] = useState("Technical Conference");
  const [eventDate, setEventDate] = useState(defaultDate);
  const [startTime, setStartTime] = useState("09:00");
  const [endTime, setEndTime] = useState("17:30");
  const [budgetCeiling, setBudgetCeiling] = useState("75000");
  const [currency, setCurrency] = useState("INR");
  const [expectedAttendance, setExpectedAttendance] = useState("200");
  const [venueName, setVenueName] = useState("");
  const [venueLocation, setVenueLocation] = useState("");
  const [venueCapacity, setVenueCapacity] = useState("");
  const [description, setDescription] = useState("");
  const [additionalConstraints, setAdditionalConstraints] = useState("");
  const [seedDemoFlaws, setSeedDemoFlaws] = useState(true);
  const [requirements, setRequirements] = useState<DraftRequirement[]>([
    {
      category: "catering",
      title: "Full-day meals & refreshments for all guests",
      description: "Include vegetarian options and tea breaks.",
      priority: "HARD_CONSTRAINT",
    },
  ]);

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function fillPreset() {
    setName("College Technical Summit 2026");
    setEventType("Technical Conference & Workshop Summit");
    setEventDate(defaultDate);
    setStartTime("09:00");
    setEndTime("17:30");
    setBudgetCeiling("75000");
    setCurrency("INR");
    setExpectedAttendance("200");
    setVenueName("Main Academic Auditorium");
    setVenueLocation("Engineering Campus");
    setVenueCapacity("240");
    setDescription(
      "Full-day campus technical summit with opening keynote, hands-on workshop, networking lunch, and project showcase."
    );
    setAdditionalConstraints(
      "Minimum 10% contingency reserve; AV rehearsal required prior to doors opening."
    );
  }

  function addRequirement() {
    setRequirements((prev) => [
      ...prev,
      {
        category: "general",
        title: "",
        description: "",
        priority: "HARD_CONSTRAINT",
      },
    ]);
  }

  function removeRequirement(idx: number) {
    setRequirements((prev) => prev.filter((_, i) => i !== idx));
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);

    if (name.trim().length < 3) {
      setError("Event name must be at least 3 characters.");
      return;
    }
    if (endTime <= startTime) {
      setError("End time must be later than start time.");
      return;
    }
    const budgetNum = Number(budgetCeiling);
    const guestsNum = Number(expectedAttendance);
    if (!Number.isFinite(budgetNum) || budgetNum <= 0) {
      setError("Budget ceiling must be greater than 0.");
      return;
    }
    if (!Number.isInteger(guestsNum) || guestsNum <= 0) {
      setError("Expected attendance must be a positive whole number.");
      return;
    }

    setSubmitting(true);
    try {
      const cleanedReqs = requirements
        .filter((r) => r.title.trim().length >= 2)
        .map((r) => ({
          ...r,
          evidence_status: "USER_PROVIDED",
          is_resolved: r.priority !== "UNRESOLVED_REQUIREMENT",
        }));

      const created = await createEvent({
        name: name.trim(),
        event_type: eventType.trim(),
        event_date: eventDate,
        start_time: startTime,
        end_time: endTime,
        budget_ceiling: budgetNum,
        currency,
        expected_attendance: guestsNum,
        venue_name: venueName.trim() || null,
        venue_location: venueLocation.trim() || null,
        venue_capacity: venueCapacity.trim() ? Number(venueCapacity) : null,
        description: description.trim() || null,
        additional_constraints: additionalConstraints.trim() || null,
        requirements: cleanedReqs,
      });

      await generatePlan(created.id, {
        seed_demo_flaws: seedDemoFlaws,
        run_async: false,
      });

      router.push(`/events/${created.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create event and generate plan.");
      setSubmitting(false);
    }
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <Link
            href="/"
            className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-400 hover:text-cyan-300"
          >
            <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
            Back to Overview
          </Link>
          <h1 className="mt-2 text-2xl font-bold text-white">Create Event Operations Brief</h1>
          <p className="text-sm text-slate-400">
            Provide constraints and facts; TRIAD separates user-provided facts from AI estimates.
          </p>
        </div>

        <button
          type="button"
          onClick={fillPreset}
          className="inline-flex items-center gap-1.5 rounded-lg border border-cyan-500/40 bg-cyan-500/10 px-3.5 py-2 text-xs font-semibold text-cyan-200 hover:bg-cyan-500/20"
        >
          <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
          Load College Summit Preset
        </button>
      </div>

      <form onSubmit={handleSubmit} className="surface-card space-y-6 p-6 sm:p-8" noValidate>
        {error && (
          <div
            role="alert"
            className="rounded-lg border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-200"
          >
            {error}
          </div>
        )}

        <div className="grid gap-5 sm:grid-cols-2">
          <div className="sm:col-span-2">
            <label htmlFor="event-name" className="block text-xs font-semibold uppercase tracking-wide text-slate-300">
              Event Name *
            </label>
            <input
              id="event-name"
              name="name"
              type="text"
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g., College Technical Summit 2026"
              className="mt-1.5 w-full rounded-lg border border-slate-700 bg-obsidian px-3.5 py-2.5 text-sm text-white placeholder-slate-500 focus:border-cyan-400"
            />
          </div>

          <div>
            <label htmlFor="event-type" className="block text-xs font-semibold uppercase tracking-wide text-slate-300">
              Event Type *
            </label>
            <input
              id="event-type"
              name="event_type"
              type="text"
              required
              value={eventType}
              onChange={(e) => setEventType(e.target.value)}
              className="mt-1.5 w-full rounded-lg border border-slate-700 bg-obsidian px-3.5 py-2.5 text-sm text-white focus:border-cyan-400"
            />
          </div>

          <div>
            <label htmlFor="event-date" className="block text-xs font-semibold uppercase tracking-wide text-slate-300">
              Event Date *
            </label>
            <input
              id="event-date"
              name="event_date"
              type="date"
              required
              value={eventDate}
              onChange={(e) => setEventDate(e.target.value)}
              className="mt-1.5 w-full rounded-lg border border-slate-700 bg-obsidian px-3.5 py-2.5 text-sm text-white focus:border-cyan-400"
            />
          </div>

          <div>
            <label htmlFor="start-time" className="block text-xs font-semibold uppercase tracking-wide text-slate-300">
              Start Time
            </label>
            <input
              id="start-time"
              name="start_time"
              type="time"
              value={startTime}
              onChange={(e) => setStartTime(e.target.value)}
              className="mt-1.5 w-full rounded-lg border border-slate-700 bg-obsidian px-3.5 py-2.5 text-sm text-white focus:border-cyan-400"
            />
          </div>

          <div>
            <label htmlFor="end-time" className="block text-xs font-semibold uppercase tracking-wide text-slate-300">
              End Time
            </label>
            <input
              id="end-time"
              name="end_time"
              type="time"
              value={endTime}
              onChange={(e) => setEndTime(e.target.value)}
              className="mt-1.5 w-full rounded-lg border border-slate-700 bg-obsidian px-3.5 py-2.5 text-sm text-white focus:border-cyan-400"
            />
          </div>

          <div>
            <label htmlFor="budget-ceiling" className="block text-xs font-semibold uppercase tracking-wide text-slate-300">
              Budget Ceiling *
            </label>
            <div className="mt-1.5 flex gap-2">
              <select
                aria-label="Currency"
                value={currency}
                onChange={(e) => setCurrency(e.target.value)}
                className="rounded-lg border border-slate-700 bg-obsidian px-3 py-2.5 text-sm text-white"
              >
                <option value="INR">INR (₹)</option>
                <option value="USD">USD ($)</option>
                <option value="EUR">EUR (€)</option>
              </select>
              <input
                id="budget-ceiling"
                name="budget_ceiling"
                type="number"
                min={1}
                required
                value={budgetCeiling}
                onChange={(e) => setBudgetCeiling(e.target.value)}
                className="w-full rounded-lg border border-slate-700 bg-obsidian px-3.5 py-2.5 text-sm text-white"
              />
            </div>
          </div>

          <div>
            <label htmlFor="attendance" className="block text-xs font-semibold uppercase tracking-wide text-slate-300">
              Expected Guests *
            </label>
            <input
              id="attendance"
              name="expected_attendance"
              type="number"
              min={1}
              required
              value={expectedAttendance}
              onChange={(e) => setExpectedAttendance(e.target.value)}
              className="mt-1.5 w-full rounded-lg border border-slate-700 bg-obsidian px-3.5 py-2.5 text-sm text-white"
            />
          </div>

          <div>
            <label htmlFor="venue-name" className="block text-xs font-semibold uppercase tracking-wide text-slate-300">
              Venue Name (optional)
            </label>
            <input
              id="venue-name"
              name="venue_name"
              type="text"
              value={venueName}
              onChange={(e) => setVenueName(e.target.value)}
              placeholder="Leave blank if unconfirmed"
              className="mt-1.5 w-full rounded-lg border border-slate-700 bg-obsidian px-3.5 py-2.5 text-sm text-white placeholder-slate-500"
            />
          </div>

          <div>
            <label htmlFor="venue-capacity" className="block text-xs font-semibold uppercase tracking-wide text-slate-300">
              Venue Capacity (optional)
            </label>
            <input
              id="venue-capacity"
              name="venue_capacity"
              type="number"
              min={1}
              value={venueCapacity}
              onChange={(e) => setVenueCapacity(e.target.value)}
              placeholder="e.g., 240"
              className="mt-1.5 w-full rounded-lg border border-slate-700 bg-obsidian px-3.5 py-2.5 text-sm text-white placeholder-slate-500"
            />
          </div>

          <div className="sm:col-span-2">
            <label htmlFor="venue-location" className="block text-xs font-semibold uppercase tracking-wide text-slate-300">
              Venue Location / City (optional)
            </label>
            <input
              id="venue-location"
              name="venue_location"
              type="text"
              value={venueLocation}
              onChange={(e) => setVenueLocation(e.target.value)}
              placeholder="e.g., Engineering Campus, Block B"
              className="mt-1.5 w-full rounded-lg border border-slate-700 bg-obsidian px-3.5 py-2.5 text-sm text-white placeholder-slate-500"
            />
          </div>

          <div className="sm:col-span-2">
            <label htmlFor="description" className="block text-xs font-semibold uppercase tracking-wide text-slate-300">
              Event Overview & Goals
            </label>
            <textarea
              id="description"
              rows={3}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Describe format, tracks, keynote speakers, or audience expectations..."
              className="mt-1.5 w-full rounded-lg border border-slate-700 bg-obsidian px-3.5 py-2.5 text-sm text-white placeholder-slate-500"
            />
          </div>

          <div className="sm:col-span-2">
            <label htmlFor="constraints" className="block text-xs font-semibold uppercase tracking-wide text-slate-300">
              Additional Operational Constraints
            </label>
            <textarea
              id="constraints"
              rows={2}
              value={additionalConstraints}
              onChange={(e) => setAdditionalConstraints(e.target.value)}
              placeholder="e.g., Vegetarian meals required, strict 18:00 campus noise curfew..."
              className="mt-1.5 w-full rounded-lg border border-slate-700 bg-obsidian px-3.5 py-2.5 text-sm text-white placeholder-slate-500"
            />
          </div>
        </div>

        {/* Structured Requirements */}
        <div className="space-y-3 border-t border-slate-800 pt-5">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-white">Structured Requirements & Constraints</h2>
            <button
              type="button"
              onClick={addRequirement}
              className="inline-flex items-center gap-1 rounded-md border border-slate-700 bg-slate-800 px-2.5 py-1 text-xs font-medium text-slate-200 hover:bg-slate-700"
            >
              <Plus className="h-3.5 w-3.5" aria-hidden="true" />
              Add Requirement
            </button>
          </div>

          {requirements.map((req, idx) => (
            <div key={idx} className="grid gap-2 rounded-lg border border-slate-800 bg-obsidian/70 p-3 sm:grid-cols-12">
              <input
                type="text"
                aria-label={`Requirement ${idx + 1} title`}
                value={req.title}
                onChange={(e) =>
                  setRequirements((prev) =>
                    prev.map((item, i) => (i === idx ? { ...item, title: e.target.value } : item))
                  )
                }
                placeholder="Requirement title"
                className="rounded border border-slate-700 bg-navy-950 px-2.5 py-1.5 text-xs text-white sm:col-span-5"
              />
              <select
                aria-label={`Requirement ${idx + 1} classification`}
                value={req.priority}
                onChange={(e) =>
                  setRequirements((prev) =>
                    prev.map((item, i) =>
                      i === idx
                        ? { ...item, priority: e.target.value as DraftRequirement["priority"] }
                        : item
                    )
                  )
                }
                className="rounded border border-slate-700 bg-navy-950 px-2.5 py-1.5 text-xs text-white sm:col-span-3"
              >
                <option value="HARD_CONSTRAINT">Hard Constraint</option>
                <option value="SOFT_PREFERENCE">Soft Preference</option>
                <option value="UNRESOLVED_REQUIREMENT">Unresolved Requirement</option>
              </select>
              <input
                type="text"
                aria-label={`Requirement ${idx + 1} category`}
                value={req.category}
                onChange={(e) =>
                  setRequirements((prev) =>
                    prev.map((item, i) => (i === idx ? { ...item, category: e.target.value } : item))
                  )
                }
                placeholder="Category"
                className="rounded border border-slate-700 bg-navy-950 px-2.5 py-1.5 text-xs text-white sm:col-span-3"
              />
              <button
                type="button"
                aria-label={`Remove requirement ${idx + 1}`}
                onClick={() => removeRequirement(idx)}
                className="inline-flex items-center justify-center rounded border border-slate-700 bg-slate-900 p-1.5 text-slate-400 hover:text-rose-300 sm:col-span-1"
              >
                <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
              </button>
            </div>
          ))}
        </div>

        <div className="flex items-center justify-between border-t border-slate-800 pt-5">
          <label className="flex items-center gap-2 text-xs text-slate-300">
            <input
              type="checkbox"
              checked={seedDemoFlaws}
              onChange={(e) => setSeedDemoFlaws(e.target.checked)}
              className="h-4 w-4 rounded border-slate-600 bg-obsidian text-violet-500"
            />
            Demo flaw-and-correction cycle (Cycle 1 seeds realistic errors for Devil&apos;s Advocate to catch)
          </label>

          <button
            type="submit"
            disabled={submitting}
            className="inline-flex items-center gap-2 rounded-lg bg-violet-600 px-5 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-violet-500 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {submitting ? "Executing TRIAD Agents..." : "Create & Run TRIAD Orchestration"}
          </button>
        </div>
      </form>
    </div>
  );
}
