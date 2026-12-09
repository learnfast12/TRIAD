# Architectural Decision Records (ADRs) — TRIAD

This document records the key architectural and engineering decisions made for **TRIAD (The Agent Trio — Intelligent Event Operations)**.

---

## ADR-001: Modular Monolith with Explicit State-Machine Orchestrator

- **Status:** Accepted
- **Context:** TRIAD coordinates three distinct AI agent roles (Mastermind, Workhorse, Devil's Advocate) alongside a deterministic validation engine, persistent plan versioning, and SSE/polling observability.
- **Decision:** Build a single FastAPI modular monolith (`backend/app/`) with an explicit, typed Python state-machine orchestrator (`backend/app/agents/orchestrator.py`) rather than introducing LangGraph, Redis, Celery, or microservices.
- **Rationale:**
  - Every workflow state (`RECEIVED` → `VALIDATING_INPUT` → `MASTERMINDED` → `WORKHORSE_EXECUTING` → `DETERMINISTIC_VALIDATION` → `DEVILS_ADVOCATE_REVIEW` → `REVISION_REQUIRED` → `FINALIZED` / `BLOCKED` / `FAILED`) is explicit, auditable, persisted to SQL, and bounded (`max_revision_rounds = 3`).
  - Avoids unnecessary external infrastructure (no Redis/Kafka/Kubernetes).
  - Keeps local setup, testing, and deployment to Render/Railway straightforward.
- **Consequences:** Orchestration runs inside FastAPI async background tasks (with DB-backed state + SSE event bus) and scales vertically or via worker replicas if needed later.

---

## ADR-002: Database Portability — PostgreSQL Primary with SQLite Local Fallback

- **Status:** Accepted
- **Context:** Target production deployment uses managed PostgreSQL, while local development and automated CI/test environments may not always have a running PostgreSQL daemon.
- **Decision:** Use SQLAlchemy 2.0 async ORM + Alembic migrations targeting PostgreSQL (`postgresql+asyncpg://`) in `docker-compose.yml` and production, while supporting `sqlite+aiosqlite://` when `DATABASE_URL` points to SQLite.
- **Rationale:** Enables zero-friction local execution and fast deterministic Pytest runs without sacrificing normalized relational foreign keys, indexes, constraints, or Alembic migration parity.

---

## ADR-003: Provider-Independent LLM Adapter + Honest Deterministic Demo Mode

- **Status:** Accepted
- **Context:** Evaluators and developers may run TRIAD with OpenAI, Google Gemini, Anthropic, or with no paid API key at all.
- **Decision:** Implement an abstract `LLMProvider` contract (`backend/app/agents/providers/base.py`) with:
  1. `OpenAIProvider`, `GeminiProvider`, and `AnthropicProvider` adapters (using a single configured provider per deployment, separate system prompts and JSON schemas per agent).
  2. `DeterministicDemoProvider` used only when `TRIAD_LLM_MODE=demo` (or when no API key is configured).
- **Rationale:** Guarantees that all three agents execute the real orchestration loop, real Pydantic validation, real Devil's Advocate rejection, real Workhorse revision, and real deterministic validation without faking agent steps or claiming fixture playback is live LLM inference. Every run and UI view explicitly labels `execution_mode` (`live_llm` vs `demo_fixture`).

---

## ADR-004: Pure-Python Deterministic Validation & NetworkX Dependency Graph

- **Status:** Accepted
- **Context:** LLMs frequently miscalculate line-item sums, contingency percentages, catering ratios, and task DAG cycles.
- **Decision:** Implement a deterministic validation engine (`backend/app/validation/engine.py`) in pure Python + `networkx` for topological cycle detection and critical-path checks.
- **Rationale:** Ensures critical math, capacity, overlap, and dependency rules are verified independently of any LLM output, cleanly separating `HARD_FAIL`, `WARNING`, and `PASS` checks.

---

## ADR-005: Live Agent Transparency via SSE + Database Polling Fallback

- **Status:** Accepted
- **Context:** Long-running multi-agent runs need responsive UI updates.
- **Decision:** Expose both an async in-process SSE stream (`GET /api/v1/events/{event_id}/stream`) and a durable REST endpoint (`GET /api/v1/events/{event_id}/agent-runs`).
- **Rationale:** SSE delivers sub-second UI updates during active runs while polling `agent-runs` guarantees recovery after page reloads or proxy SSE buffering.

---

## ADR-006: Pure-Python PDF Generation via PyCairo / Fallback Minimal PDF Writer

- **Status:** Accepted
- **Context:** Export Centre requires downloadable PDF and CSV event execution packs without fragile browser headless printing dependencies on the server.
- **Decision:** Generate structured CSV exports via Python's `csv` module and multi-page PDF execution packs via `pycairo` (`cairo.PDFSurface`) with a clean pure-Python fallback if Cairo libraries are absent.
- **Rationale:** Reliable, deterministic, zero-external-binary PDF generation suitable for containerized Linux deployments.
