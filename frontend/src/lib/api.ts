import type {
  AgentRun,
  EventPlan,
  EventRecord,
  HealthStatus,
  PlanVersionRecord,
  RevisionHistoryRecord,
  ValidationSummary,
  WhatIfSimulationResponse,
} from "./types";

const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000/api/v1";

const TOKEN_KEY = "triad_workspace_token";

async function ensureWorkspaceToken(): Promise<string | null> {
  if (typeof window === "undefined") return null;
  const existing = window.localStorage.getItem(TOKEN_KEY);
  if (existing) return existing;

  try {
    const resp = await fetch(`${API_BASE}/auth/workspace`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ display_name: "TRIAD Operations Console" }),
    });
    if (resp.ok) {
      const data = await resp.json();
      if (data.access_token) {
        window.localStorage.setItem(TOKEN_KEY, data.access_token);
        return data.access_token;
      }
    }
  } catch {
    // Guest fallback on backend handles unauthenticated local calls if enabled
  }
  return null;
}

async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = await ensureWorkspaceToken();
  const headers = new Headers(init.headers || {});
  if (!headers.has("Content-Type") && init.body) {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const resp = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers,
    cache: "no-store",
  });

  if (!resp.ok) {
    let message = `Request failed (${resp.status})`;
    try {
      const err = await resp.json();
      if (typeof err?.detail === "string") {
        message = err.detail;
      } else if (Array.isArray(err?.detail) && err.detail[0]?.msg) {
        message = err.detail[0].msg;
      }
    } catch {
      // Ignore JSON parse errors on error bodies
    }
    throw new Error(message);
  }

  if (resp.status === 204) {
    return undefined as T;
  }
  return resp.json() as Promise<T>;
}

export async function getHealth(): Promise<HealthStatus> {
  return apiFetch<HealthStatus>("/health");
}

export async function listEvents(): Promise<{ items: EventRecord[]; total: number }> {
  return apiFetch<{ items: EventRecord[]; total: number }>("/events?limit=50");
}

export async function createEvent(payload: Record<string, unknown>): Promise<EventRecord> {
  return apiFetch<EventRecord>("/events", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function seedDemoEvent(): Promise<EventRecord> {
  return apiFetch<EventRecord>("/events/demo/seed", { method: "POST" });
}

export async function getEvent(eventId: string): Promise<EventRecord> {
  return apiFetch<EventRecord>(`/events/${eventId}`);
}

export async function updateEvent(
  eventId: string,
  payload: Record<string, unknown>
): Promise<{ event: EventRecord; impacted_components: string[]; validation_stale: boolean }> {
  return apiFetch(`/events/${eventId}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function getEventPlan(eventId: string): Promise<EventPlan> {
  return apiFetch<EventPlan>(`/events/${eventId}/plan`);
}

export async function generatePlan(
  eventId: string,
  options: { max_revision_rounds?: number; seed_demo_flaws?: boolean; run_async?: boolean } = {}
): Promise<{
  event_id: string;
  correlation_id: string;
  workflow_state: string;
  readiness_status: string | null;
  execution_mode: string;
  cycles_executed: number;
  message: string;
}> {
  return apiFetch(`/events/${eventId}/plan/generate`, {
    method: "POST",
    body: JSON.stringify({
      seed_demo_flaws: options.seed_demo_flaws ?? true,
      run_async: options.run_async ?? false,
      ...(options.max_revision_rounds ? { max_revision_rounds: options.max_revision_rounds } : {}),
    }),
  });
}

export async function patchPlan(
  eventId: string,
  payload: Record<string, unknown>
): Promise<EventPlan> {
  return apiFetch<EventPlan>(`/events/${eventId}/plan`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function revalidatePlan(eventId: string): Promise<EventPlan> {
  return apiFetch<EventPlan>(`/events/${eventId}/revalidate`, {
    method: "POST",
  });
}

export async function getAgentRuns(eventId: string): Promise<AgentRun[]> {
  return apiFetch<AgentRun[]>(`/events/${eventId}/agent-runs`);
}

export async function getValidationSummary(eventId: string): Promise<ValidationSummary> {
  return apiFetch<ValidationSummary>(`/events/${eventId}/validation`);
}

export async function simulateEvent(
  eventId: string,
  payload: Record<string, unknown>
): Promise<WhatIfSimulationResponse> {
  return apiFetch<WhatIfSimulationResponse>(`/events/${eventId}/simulate`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function getVersions(eventId: string): Promise<PlanVersionRecord[]> {
  return apiFetch<PlanVersionRecord[]>(`/events/${eventId}/versions`);
}

export async function getRevisions(eventId: string): Promise<RevisionHistoryRecord[]> {
  return apiFetch<RevisionHistoryRecord[]>(`/events/${eventId}/revisions`);
}

export async function downloadExport(
  eventId: string,
  format: "pdf" | "csv" | "json",
  filename: string
): Promise<void> {
  const token = await ensureWorkspaceToken();
  const headers: Record<string, string> = {};
  if (token) headers["Authorization"] = `Bearer ${token}`;

  const resp = await fetch(`${API_BASE}/events/${eventId}/export?format=${format}`, {
    headers,
  });
  if (!resp.ok) {
    throw new Error(`Export failed (${resp.status})`);
  }
  const blob = await resp.blob();
  const url = window.URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  window.URL.revokeObjectURL(url);
}
