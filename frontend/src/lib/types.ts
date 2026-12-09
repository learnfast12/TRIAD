export type EvidenceStatus =
  | "USER_PROVIDED"
  | "AI_ESTIMATED"
  | "SYSTEM_CALCULATED"
  | "EXTERNALLY_VERIFIED"
  | "UNVERIFIED"
  | "REQUIRES_CONFIRMATION";

export type ReadinessStatus = "READY" | "READY_WITH_WARNINGS" | "BLOCKED";

export type WorkflowState =
  | "RECEIVED"
  | "VALIDATING_INPUT"
  | "MASTERMINDED"
  | "WORKHORSE_EXECUTING"
  | "DETERMINISTIC_VALIDATION"
  | "DEVILS_ADVOCATE_REVIEW"
  | "REVISION_REQUIRED"
  | "FINALIZED"
  | "BLOCKED"
  | "FAILED";

export interface EventRequirement {
  id: string;
  event_id: string;
  category: string;
  title: string;
  description: string;
  priority: "HARD_CONSTRAINT" | "SOFT_PREFERENCE" | "UNRESOLVED_REQUIREMENT";
  evidence_status: EvidenceStatus;
  is_resolved: boolean;
}

export interface EventRecord {
  id: string;
  name: string;
  event_type: string;
  event_date: string;
  start_time: string | null;
  end_time: string | null;
  timezone: string;
  budget_ceiling: number;
  currency: string;
  expected_attendance: number;
  venue_name: string | null;
  venue_location: string | null;
  venue_capacity: number | null;
  description: string | null;
  additional_constraints: string | null;
  status: string;
  workflow_state: WorkflowState;
  current_version: number;
  is_demo: boolean;
  created_at: string;
  updated_at: string;
  requirements: EventRequirement[];
}

export interface ScheduleItem {
  id: string;
  title: string;
  description: string;
  track: string;
  start_time: string;
  end_time: string;
  duration_minutes: number;
  owner_role: string;
  evidence_status: EvidenceStatus;
  has_conflict: boolean;
  conflict_note: string | null;
  sort_order: number;
}

export interface BudgetItem {
  id: string;
  category: string;
  item_name: string;
  quantity: number;
  unit: string;
  unit_cost: number;
  total_cost: number;
  is_variable_per_guest: boolean;
  evidence_status: EvidenceStatus;
  notes: string | null;
}

export interface ChecklistTask {
  id: string;
  task_code: string;
  title: string;
  description: string;
  priority: "CRITICAL" | "HIGH" | "MEDIUM" | "LOW";
  assigned_role: string;
  due_offset_hours: number;
  due_date_label: string;
  acceptance_criteria: string;
  status: "PENDING" | "IN_PROGRESS" | "COMPLETED" | "BLOCKED";
  evidence_status: EvidenceStatus;
  depends_on_codes: string[];
}

export interface ResourceAllocation {
  id: string;
  resource_name: string;
  category: string;
  required_quantity: number;
  allocated_quantity: number;
  unit: string;
  evidence_status: EvidenceStatus;
  notes: string | null;
}

export interface RiskRecord {
  id: string;
  title: string;
  severity: "CRITICAL" | "HIGH" | "MEDIUM" | "LOW";
  category: string;
  likelihood: string;
  mitigation: string;
  evidence_status: EvidenceStatus;
  source_agent: string;
  status: string;
}

export interface EventPlan {
  id: string;
  event_id: string;
  version_number: number;
  readiness_status: ReadinessStatus;
  execution_mode: "demo_fixture" | "live_llm";
  summary: string;
  blueprint_json: {
    strategic_summary?: string;
    missing_information?: string[];
    classified_constraints?: Array<{
      title: string;
      category: string;
      priority: string;
      evidence_status: string;
      rationale: string;
    }>;
    key_risks_to_watch?: string[];
  };
  contingency_percent: number;
  contingency_amount: number;
  estimated_subtotal: number;
  estimated_total: number;
  remaining_balance: number;
  validation_stale: boolean;
  last_validated_at: string | null;
  schedule_items: ScheduleItem[];
  budget_items: BudgetItem[];
  checklist_tasks: ChecklistTask[];
  resources: ResourceAllocation[];
  risks: RiskRecord[];
}

export interface AgentRun {
  id: string;
  event_id: string;
  correlation_id: string;
  cycle_number: number;
  agent_name: string;
  operation: string;
  workflow_state: WorkflowState;
  status: "RUNNING" | "COMPLETED" | "FAILED" | "RETRYING";
  execution_mode: "demo_fixture" | "live_llm";
  provider_name: string;
  model_name: string | null;
  input_summary: Record<string, unknown>;
  output_summary: Record<string, unknown>;
  tokens_used: number;
  estimated_cost_usd: number;
  latency_ms: number;
  error_message: string | null;
  started_at: string;
  completed_at: string | null;
}

export interface AgentReview {
  id: string;
  event_id: string;
  agent_run_id: string;
  cycle_number: number;
  finding_code: string;
  severity: "CRITICAL" | "HIGH" | "MEDIUM" | "LOW";
  affected_component: string;
  title: string;
  evidence: string;
  explanation: string;
  suggested_correction: string;
  resolution_status: "OPEN" | "RESOLVED" | "DISMISSED" | "UNRESOLVED";
  created_at: string;
  resolved_at: string | null;
}

export interface ValidationCheck {
  id: string;
  event_id: string;
  plan_version: number;
  check_code: string;
  category: string;
  status: "PASS" | "WARNING" | "HARD_FAIL";
  is_stale: boolean;
  message: string;
  details_json: Record<string, unknown>;
  validated_at: string;
}

export interface ValidationSummary {
  event_id: string;
  plan_version: number | null;
  readiness_status: ReadinessStatus;
  is_stale: boolean;
  validated_at: string | null;
  passed_count: number;
  warning_count: number;
  hard_fail_count: number;
  unverified_assumptions: string[];
  checks: ValidationCheck[];
  reviews: AgentReview[];
}

export interface WhatIfSimulationResponse {
  event_id: string;
  is_simulation: boolean;
  baseline: {
    expected_attendance: number;
    budget_ceiling: number;
    estimated_subtotal: number;
    contingency_amount: number;
    estimated_total: number;
    remaining_balance: number;
    catering_portions: number;
    seating_allocated: number;
    readiness_status: ReadinessStatus;
    hard_fail_count: number;
    warning_count: number;
  };
  simulated: {
    expected_attendance: number;
    budget_ceiling: number;
    estimated_subtotal: number;
    contingency_amount: number;
    estimated_total: number;
    remaining_balance: number;
    catering_portions: number;
    seating_allocated: number;
    readiness_status: ReadinessStatus;
    hard_fail_count: number;
    warning_count: number;
  };
  deltas: Record<string, number>;
  impacted_budget_items: Array<{
    item_name: string;
    baseline_qty: number;
    simulated_qty: number;
    baseline_total: number;
    simulated_total: number;
    delta: number;
  }>;
  impacted_resources: Array<{
    resource_name: string;
    baseline_allocated: number;
    simulated_allocated: number;
    unit: string;
    delta: number;
  }>;
  schedule_impact_notes: string[];
  risk_changes: string[];
  validation_checks: Array<{
    check_code: string;
    category: string;
    status: "PASS" | "WARNING" | "HARD_FAIL";
    message: string;
    details: Record<string, unknown>;
  }>;
}

export interface PlanVersionRecord {
  id: string;
  event_id: string;
  version_number: number;
  readiness_status: string;
  change_summary: string;
  created_by: string;
  created_at: string;
  snapshot_json: Record<string, unknown>;
}

export interface RevisionHistoryRecord {
  id: string;
  event_id: string;
  from_version: number;
  to_version: number;
  actor: string;
  change_reason: string;
  changed_fields_json: Array<{ field: string; previous: unknown; new: unknown }>;
  impacted_components_json: string[];
  triggered_revalidation: boolean;
  created_at: string;
}

export interface HealthStatus {
  status: string;
  database: string;
  execution_mode: "demo_fixture" | "live_llm";
  provider: string;
}
