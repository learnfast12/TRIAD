<div align="center">

# TRIAD
### The Agent Trio — Intelligent Event Operations

**Plan intelligently. Challenge assumptions. Validate before execution.**

[![CI](https://github.com/learnfast12/TRIAD/actions/workflows/ci.yml/badge.svg)](https://github.com/learnfast12/TRIAD/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js_15-000000?logo=nextdotjs&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker_Compose-2496ED?logo=docker&logoColor=white)


</div>

---

## Table of Contents
1. [Overview](#overview)
   - [Hackathon Submission](#hackathon-submission)
2. [The Problem](#the-problem)
3. [Key Differentiators](#key-differentiators)
4. [Architecture](#architecture)
5. [Agent Workflow](#agent-workflow)
6. [Deterministic Validation Engine](#deterministic-validation-engine)
7. [Execution Modes (Demo vs Live)](#execution-modes-demo-vs-live)
8. [Features](#features)
9. [Tech Stack](#tech-stack)
10. [Project Structure](#project-structure)
11. [Getting Started](#getting-started)
12. [Configuration](#configuration)
13. [API Reference](#api-reference)
14. [Data Model](#data-model)
15. [Testing & Verification](#testing--verification)
16. [Benchmark](#benchmark)
17. [Security](#security)
18. [Deployment](#deployment)
19. [Feature Status](#feature-status)
20. [Known Limitations](#known-limitations)
21. [Roadmap](#roadmap)
22. [Documentation Index](#documentation-index)
23. [Author](#author)
24. [License](#license)

---

## Overview

TRIAD is a constraint-aware, multi-agent AI platform that turns an event brief (type, date, budget, guests) into an **executable, budget-aware, risk-reviewed and validated event plan**.

Three specialised agents collaborate under an explicit, bounded state machine, and a **deterministic validation engine written in plain Python** independently verifies every critical constraint.

> **Core principle:** a plan is never "ready" because an AI generated it. It becomes ready only after its constraints are checked by code, its risks are challenged by an independent reviewer, its errors are corrected, and its unresolved assumptions are disclosed.

| Agent | Role |
|---|---|
| **Mastermind** | Analyses the brief, classifies hard vs. soft constraints, surfaces missing requirements, decomposes work into a dependency-aware task graph |
| **Workhorse** | Generates schedule, itemised budget, resource plan and checklist; revises flagged items |
| **Devil's Advocate** | Independently audits the Workhorse output and returns severity-ranked findings with evidence and correction instructions. It never edits the plan itself |

## Hackathon Submission

**Chosen vertical:** AI Event Planning Assistant (_edit to match the exact vertical name on the portal_)

**Persona:** an event organiser (e.g. a college technical-summit team) who has an event type, date, budget and guest count, and needs a plan they can trust.

### Approach and logic
TRIAD makes decisions from the user's context (budget, guests, date, venue capacity, requirements), not from a canned template:

1. **Context to constraints.** Mastermind classifies inputs into hard constraints, soft preferences and unverified assumptions, and surfaces missing information.
2. **Plan generation.** Workhorse produces schedule, itemised budget, resources and a dependency-aware checklist.
3. **Verification by code.** A deterministic engine checks budget arithmetic, contingency, overlaps, dependency cycles, capacity and catering quantities.
4. **Adversarial review.** Devil's Advocate returns severity-ranked findings; Workhorse revises, up to 3 bounded rounds.
5. **Honest decision.** The final status is `READY`, `READY_WITH_WARNINGS` or `BLOCKED`. Infeasible requests (for example 500 guests on a ₹25,000 budget) are blocked rather than papered over.
6. **Re-decision on change.** The What-If Lab and plan edits re-run the same logic against changed context.

### How it works
See [Architecture](#architecture) and [Agent Workflow](#agent-workflow). Run the built-in demo from the landing page to see the full reject, revise, revalidate cycle.

### Assumptions
- The default run uses `TRIAD_LLM_MODE=demo`, a deterministic fixture provider, so evaluators can run it without an API key. It is labelled `demo_fixture` everywhere and is not LLM inference.
- Costs and quantities are heuristic or AI estimates, labelled as such. No vendor, venue or price is externally verified.
- Venue capacity is optional; capacity checks run only when it is provided.
- Access uses guest workspace sessions (no user accounts).
- The system never books, pays or sends invitations. It only produces and validates a plan.
- The plan covers a single event at a time; multi-event portfolios are out of scope.

### Evaluation criteria mapping
| Criterion | Evidence in this repo |
|---|---|
| Problem alignment | Three-agent planner with real constraint-based decisions, blocked-plan handling and a What-If simulator |
| Code quality | Layered modular monolith, typed Pydantic contracts, Alembic migrations, ESLint and `tsc` clean, ADRs in `docs/DECISIONS.md` |
| Security | See [Security](#security): schema-validated LLM output, rate limiting, idempotency, bounded loops, secrets only in backend env, CI dependency audit, Dependabot |
| Efficiency | Bounded revision rounds and retries, idempotent generation, in-process orchestration with no extra infrastructure |
| Testing | 36 backend tests (including 20 scenarios), Playwright E2E, benchmark, CI on every push |
| Accessibility | Role- and label-based controls (exercised by the Playwright selectors), visible focus styles, `prefers-reduced-motion` support. A full audit is on the roadmap |

## The Problem

Single-pass AI event plans are rarely checked: line items do not sum, schedules overlap, tasks are missing, capacity is exceeded, and assumptions are presented as facts. TRIAD makes verification a first-class part of planning rather than an afterthought.

## Key Differentiators

| Capability | What it means in TRIAD |
|---|---|
| **Adversarial collaboration** | Separate prompts, JSON contracts and responsibilities per agent; the reviewer is not allowed to rubber-stamp or silently modify output |
| **Deterministic validation** | Budget math, overlaps, dependency cycles, capacity and catering quantities are checked by code, never by an LLM |
| **Bounded correction loop** | Up to `TRIAD_MAX_REVISION_ROUNDS` (default 3) revise-and-revalidate cycles; no infinite loops |
| **Honest readiness** | Final status is `READY`, `READY_WITH_WARNINGS` or `BLOCKED`, decided by actual validation. Blocked plans are never shown as ready |
| **Proof-carrying plan** | Line items carry evidence labels (User Provided, AI Estimated, System Calculated, Unverified, Requires Confirmation) |
| **What-If simulator** | Changing guests, budget or duration recomputes with the real engine, non-mutating, clearly separated from the saved plan |
| **Change-impact and versioning** | Edits mark stale validations, trigger revalidation and preserve previous plan versions and revision history |
| **Transparent execution** | The UI shows real agent runs, review findings, revision counts and errors. Execution mode is always labelled |

## Architecture

TRIAD is a **modular monolith**: one FastAPI service, one Next.js frontend, one relational database. No Redis, Kafka, Kubernetes or microservices (see [ADR-001](docs/DECISIONS.md)).

```mermaid
flowchart LR
    U[User / Browser] --> FE[Next.js 15 Frontend]
    FE -- REST + SSE --> API[FastAPI /api/v1]
    subgraph Backend
        API --> SVC[Services<br/>event, simulator, export]
        SVC --> ORCH[Orchestrator<br/>explicit state machine]
        ORCH --> PROV[LLM Provider Adapter]
        ORCH --> VAL[Deterministic Validation Engine<br/>pure Python + NetworkX]
        SVC --> DB[(PostgreSQL / SQLite)]
        ORCH --> DB
        VAL --> DB
    end
    PROV --> DEMO[Deterministic Demo Provider<br/>fixtures, no API key]
    PROV --> LIVE[Live Provider<br/>OpenAI / Gemini / Anthropic]
```

**Layering:** `api` (routes, dependencies) → `services` (event, simulator, export) → `agents` (orchestrator, prompts, providers) and `validation` (engine) → `db` (SQLAlchemy models, Alembic migrations).

**Live observability:** an in-process SSE stream (`GET /events/{id}/stream`) delivers agent activity; `GET /events/{id}/agent-runs` is the durable fallback so the UI recovers after reloads or proxy buffering ([ADR-005](docs/DECISIONS.md)).

## Agent Workflow

```mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> VALIDATING_INPUT
    VALIDATING_INPUT --> MASTERMINDED: input valid
    VALIDATING_INPUT --> FAILED: invalid
    MASTERMINDED --> WORKHORSE_EXECUTING
    WORKHORSE_EXECUTING --> DETERMINISTIC_VALIDATION
    DETERMINISTIC_VALIDATION --> DEVILS_ADVOCATE_REVIEW
    DEVILS_ADVOCATE_REVIEW --> FINALIZED: no blocking issues
    DEVILS_ADVOCATE_REVIEW --> REVISION_REQUIRED: findings / hard failures
    REVISION_REQUIRED --> WORKHORSE_EXECUTING: rounds < max
    REVISION_REQUIRED --> BLOCKED: rounds exhausted or infeasible
    WORKHORSE_EXECUTING --> FAILED: provider / schema error
    FINALIZED --> [*]
    BLOCKED --> [*]
    FAILED --> [*]
```

1. **Validate input** against strict Pydantic schemas.
2. **Mastermind** produces the execution blueprint (constraints, tasks, dependencies, acceptance criteria).
3. **Workhorse** generates schedule, budget, resources and checklist.
4. **Deterministic engine** validates the output.
5. **Devil's Advocate** reviews independently and returns structured findings.
6. If issues exist, **Workhorse revises** the affected components (bounded by `TRIAD_MAX_REVISION_ROUNDS`).
7. **Revalidate**, then re-review where needed.
8. **Finalize** as `READY`, `READY_WITH_WARNINGS` or `BLOCKED`, disclosing any unresolved issues.

All agent outputs are validated against Pydantic schemas (`backend/app/schemas/agents.py`). Malformed output is rejected, not trusted.

## Deterministic Validation Engine

Implemented in `backend/app/validation/engine.py` (pure Python + NetworkX, [ADR-004](docs/DECISIONS.md)). Each check returns `PASS`, `WARNING` or `HARD_FAIL`.

- Budget arithmetic: quantity × unit cost, totals, contingency, budget ceiling
- Schedule overlaps and event duration
- Task dependency graph: cycle detection (NetworkX DAG checks)
- Resource quantities and venue capacity (when provided)
- Catering quantities against attendance
- Missing checklist tasks and invalid or inconsistent data

Hard failures block readiness; warnings downgrade to `READY_WITH_WARNINGS`; recommendations are advisory.

## Execution Modes (Demo vs Live)

| | `TRIAD_LLM_MODE=demo` (default) | `TRIAD_LLM_MODE=live` |
|---|---|---|
| API key needed | No | Yes (`TRIAD_LLM_API_KEY`) |
| Provider | `DeterministicDemoProvider` (fixtures) | OpenAI, Gemini or Anthropic (one per deployment) |
| What is real | Orchestration loop, schema validation, reviewer rejection, Workhorse revision, deterministic validation, persistence | Same, with real model inference |
| What is not | Agent text is fixture-backed, **not LLM inference** | n/a |
| Labelling | Runs are labelled `demo_fixture` in API and UI | `live_llm` |

Demo mode is for repeatable demos and tests. It is never presented as live AI ([ADR-003](docs/DECISIONS.md)).

## Features

- **Landing page**: product identity, agent explanation, workflow, one-click demo
- **Event creation**: type, date, budget, attendance, venue, requirements, constraints
- **Agent Command Centre**: live agent status, execution history, review cycles, errors
- **Schedule**: timeline, durations, dependencies, conflict indicators
- **Budget Intelligence**: itemised costs, contingency, remaining balance, category breakdown
- **Tasks and Resources**: priorities, responsibilities, dependencies, quantities
- **Review Centre**: findings with severity, evidence, explanation, suggested correction, status
- **Validation Centre**: passed, failed and warning checks, readiness, timestamp
- **What-If Lab**: non-mutating simulation of guests, budget and duration
- **Versions and Revision History**: plan snapshots, field diffs
- **Export**: CSV and PDF execution pack


## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | Next.js 15, React 19, TypeScript, Tailwind CSS, Motion, lucide-react |
| Backend | Python, FastAPI, Pydantic v2, SQLAlchemy 2 (async), Alembic |
| Orchestration | Explicit typed Python state machine (LangGraph deliberately not used, see ADR-001) |
| Graph logic | NetworkX |
| Database | PostgreSQL (Docker, production); SQLite via aiosqlite (local, tests) |
| LLM adapters | OpenAI, Google Gemini, Anthropic, plus deterministic demo provider |
| Resilience | tenacity (bounded retries), request timeouts, slowapi (rate limiting) |
| Auth | PyJWT guest workspace sessions |
| Export | CSV (stdlib), PDF (pycairo with fallback writer) |
| Testing | pytest, Playwright |
| DevOps | Docker, Docker Compose, GitHub Actions |

## Project Structure

```text
TRIAD/
├── backend/
│   ├── app/
│   │   ├── agents/            # orchestrator, prompts, stream
│   │   │   └── providers/     # base contract, demo (fixtures), live (OpenAI/Gemini/Anthropic)
│   │   ├── api/v1/            # auth, events, router
│   │   ├── core/              # config, logging, security
│   │   ├── db/                # models, session, base
│   │   ├── schemas/           # Pydantic contracts (agents, events, common)
│   │   ├── services/          # event, simulator, export
│   │   ├── validation/        # deterministic validation engine
│   │   └── main.py
│   ├── alembic/               # database migrations
│   ├── Dockerfile
│   ├── pyproject.toml
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── app/               # Next.js routes (landing, events/new, events/[id])
│   │   ├── components/        # Navbar, ui, workspace views
│   │   └── lib/               # api client, types, utils
│   ├── Dockerfile
│   └── package.json
├── tests/
│   ├── e2e/                   # Playwright end-to-end
│   ├── test_deterministic_validation.py
│   ├── test_scenarios_20.py
│   └── test_api_and_security.py
├── scripts/
│   └── benchmark_triad.py
├── docs/                      # architecture, workflow, API, DB, security, testing, deployment, ADRs
├── .github/workflows/ci.yml
├── docker-compose.yml
└── .env.example
```

## Getting Started

### Prerequisites
Python 3.12+, Node.js 22, `libcairo2-dev` and `pkg-config` (for pycairo on Linux), Docker (optional).

### Option A: Docker Compose (Postgres + backend + frontend)
```bash
git clone https://github.com/learnfast12/TRIAD.git && cd TRIAD
cp .env.example .env
docker compose up --build
# Frontend: http://localhost:3000   API docs: http://localhost:8000/docs
```

### Option B: Local development (SQLite)
```bash
cp .env.example .env

# Backend
python -m venv backend/.venv && source backend/.venv/bin/activate
pip install -r backend/requirements.txt
cd backend && alembic upgrade head
uvicorn app.main:app --reload --port 8000
```
```bash
# Frontend (new terminal)
cd frontend && npm install && npm run dev
```

### Run the demo
Open http://localhost:3000 and click **Run Demo: College Tech Summit (200 guests, ₹75k)**. Watch Mastermind plan, Workhorse execute, the Devil's Advocate reject flaws, Workhorse revise, and the validation engine re-check. Then raise attendance in the **What-If Lab** (e.g. 280 guests) and export the execution pack.

## Configuration

Copy `.env.example` to `.env`. Never commit `.env`.

| Variable | Purpose | Default |
|---|---|---|
| `TRIAD_ENV` | Environment name | `development` |
| `TRIAD_LOG_LEVEL` | Log level | `INFO` |
| `TRIAD_CORS_ORIGINS` | Allowed frontend origins | `http://localhost:3000,...` |
| `DATABASE_URL` | SQLAlchemy URL (`sqlite+aiosqlite://` or `postgresql+asyncpg://`) | local SQLite |
| `TRIAD_SECRET_KEY` | JWT signing secret (32+ chars, **change in production**) | placeholder |
| `TRIAD_ALLOW_GUEST_WORKSPACE` | Auto-issue guest workspace sessions | `true` |
| `TRIAD_RATE_LIMIT_PER_MINUTE` | API rate limit | `60` |
| `TRIAD_LLM_MODE` | `demo` or `live` | `demo` |
| `TRIAD_LLM_PROVIDER` | `openai`, `gemini` or `anthropic` | `openai` |
| `TRIAD_LLM_MODEL` | Model name | `gpt-4o-mini` |
| `TRIAD_LLM_API_KEY` | Provider key (backend only) | empty |
| `TRIAD_LLM_TIMEOUT_SECONDS` | Provider timeout | `45` |
| `TRIAD_LLM_MAX_RETRIES` | Bounded retries | `2` |
| `TRIAD_MAX_REVISION_ROUNDS` | Correction-loop cap | `3` |
| `NEXT_PUBLIC_API_BASE_URL` | Backend URL for the frontend | `http://localhost:8000/api/v1` |

To enable live mode: set `TRIAD_LLM_MODE=live`, choose a provider and model, and set `TRIAD_LLM_API_KEY`. Keys live only in backend environment variables, never in frontend code or Git.

## API Reference

Prefix `/api/v1`. Interactive OpenAPI docs: `http://localhost:8000/docs`. Details: [docs/API_SPECIFICATION.md](docs/API_SPECIFICATION.md).

| Method | Path | Purpose |
|---|---|---|
| POST | `/auth/workspace` | Create guest workspace session |
| GET | `/auth/me` | Current workspace |
| POST / GET | `/events` | Create / list events |
| POST | `/events/demo/seed` | Create the demo event |
| GET / PATCH / DELETE | `/events/{id}` | Read / update / delete event |
| GET | `/events/{id}/plan` | Current plan |
| POST | `/events/{id}/plan/generate` | Run the agent workflow |
| PATCH | `/events/{id}/plan` | Edit plan (triggers revalidation) |
| POST | `/events/{id}/revalidate` | Re-run deterministic validation |
| GET | `/events/{id}/agent-runs` | Agent run history |
| GET | `/events/{id}/stream` | SSE live agent events |
| GET | `/events/{id}/validation` | Validation summary |
| POST | `/events/{id}/simulate` | What-If (non-mutating) |
| GET | `/events/{id}/versions` | Plan versions |
| GET | `/events/{id}/revisions` | Revision history |
| GET | `/events/{id}/export` | CSV / PDF export |
| GET | `/health` | Health, DB status, execution mode |

## Data Model

```mermaid
erDiagram
    USERS ||--o{ EVENTS : owns
    EVENTS ||--o{ EVENT_REQUIREMENTS : has
    EVENTS ||--o{ EVENT_PLANS : has
    EVENT_PLANS ||--o{ PLAN_VERSIONS : snapshots
    EVENT_PLANS ||--o{ SCHEDULE_ITEMS : contains
    EVENT_PLANS ||--o{ BUDGET_ITEMS : contains
    EVENT_PLANS ||--o{ CHECKLIST_TASKS : contains
    CHECKLIST_TASKS ||--o{ TASK_DEPENDENCIES : depends
    EVENT_PLANS ||--o{ RESOURCES : allocates
    EVENTS ||--o{ AGENT_RUNS : executes
    AGENT_RUNS ||--o{ AGENT_REVIEWS : produces
    EVENT_PLANS ||--o{ VALIDATION_RESULTS : checked_by
    EVENT_PLANS ||--o{ RISK_RECORDS : tracks
    EVENTS ||--o{ REVISION_HISTORY : audits
```

Tables: `users`, `events`, `event_requirements`, `event_plans`, `plan_versions`, `schedule_items`, `budget_items`, `checklist_tasks`, `task_dependencies`, `resources`, `agent_runs`, `agent_reviews`, `validation_results`, `risk_records`, `revision_history`, `idempotency_keys` (prevents duplicate expensive generation). Models: `backend/app/db/models.py`. Migrations: `backend/alembic/`. Details: [docs/DATABASE_DESIGN.md](docs/DATABASE_DESIGN.md).

## Testing & Verification

```bash
# Backend (no servers needed)
python -m pytest tests --ignore=tests/e2e -q

# Frontend
cd frontend && npm run typecheck && npm run lint && npm run build

# End-to-end (Playwright): build the frontend first, and free ports 8000/3000.
# The test starts its own servers.
cd frontend && npm run build && cd ..
python -m pytest tests/e2e -q

# Benchmark
python scripts/benchmark_triad.py
```

**Verified results (2026-12-09, demo mode):**

| Check | Result |
|---|---|
| Backend tests (unit, 20 scenarios, API and security) | 36 passed |
| Playwright E2E (demo workflow and What-If) | 1 passed |
| Frontend typecheck, lint, production build | pass |
| Docker Compose full stack (Postgres, backend, frontend) | healthy; `/health` ok, frontend 200 |
| GitHub Actions CI (backend and frontend jobs) | passing |

Details and methodology: [docs/TESTING.md](docs/TESTING.md).

## Benchmark

20 repeatable scenarios (normal events, tight budgets, high attendance, capacity violations, invalid input) run in `demo_fixture` mode with seeded flaws:

| Configuration | Non-blocked outcomes |
|---|---|
| Workhorse only (1 cycle, no review loop) | 0 / 20 |
| Full TRIAD (≤ 3 correction cycles) | 15 / 20 |

The 5 blocked scenarios are intentionally infeasible (impossible budgets and exceeded venue capacity) and are correctly reported as `BLOCKED`. Mean orchestration latency is roughly 110–125 ms, which is **fixture-backed and not LLM latency**. These numbers demonstrate the correction loop and validation logic, **not live-model quality**.

## Security

Implemented controls (see [docs/SECURITY.md](docs/SECURITY.md)):

- Backend-only secrets via environment variables; `.env` is git-ignored
- JWT-signed workspace sessions; CORS allow-list
- Rate limiting (slowapi) and idempotency keys for expensive generation
- Strict Pydantic validation of requests **and** agent outputs (malformed LLM output is rejected)
- Bounded retries, timeouts and revision rounds (no infinite agent loops)
- ORM-parameterised queries; structured JSON logging
- No automatic external side effects (no booking, payments or invitations)

**Remaining risks (honest):** guest workspaces are not full authentication; prompt-injection defence is schema- and prompt-based, not exhaustive; live-provider behaviour is unverified in this repo; no formal security audit or certification.

## Deployment

| Component | Target |
|---|---|
| Frontend | Vercel (root `frontend`, set `NEXT_PUBLIC_API_BASE_URL`) |
| Backend | Render or equivalent (Docker, root `backend`) |
| Database | Managed PostgreSQL (`postgresql+asyncpg://`) |

Backend start command: `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`. Set `DATABASE_URL`, `TRIAD_SECRET_KEY`, `TRIAD_CORS_ORIGINS` and `TRIAD_LLM_*`. Full guide: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md). TRIAD has not been deployed publicly.

## Feature Status

| Feature | Status |
|---|---|
| Backend API, DB models, migrations | Implemented and verified |
| Three-agent orchestration (demo provider) | Implemented and verified |
| Deterministic validation engine | Implemented and verified |
| Reviewer rejection and Workhorse revision loop | Implemented and verified |
| What-If simulator | Implemented and verified |
| Frontend (all views), production build | Implemented and verified |
| Plan versioning and revision history | Implemented, covered by tests |
| Docker Compose full stack | Implemented and verified |
| CI pipeline | Implemented and verified |
| CSV export | Implemented, not fully verified manually |
| PDF export | Implemented, **not fully verified** |
| Live LLM mode (OpenAI / Gemini / Anthropic) | Implemented, **not verified** (no API key tested) |
| SSE live stream | Implemented, browser behaviour not fully verified |
| Real vendor / venue verification | Not implemented |

## Known Limitations

- Demo mode is fixture-backed; it exercises the real pipeline but is not model inference.
- Prices and quantities are AI or heuristic estimates and are labelled as such; no vendor, venue or price is externally verified.
- Live provider integrations have not been exercised against real APIs.
- Orchestration runs in-process (async background tasks); there is no external worker queue.
- Guest workspace sessions only; no full user accounts.

## Roadmap

- Verify live-mode behaviour per provider and add a live-vs-demo evaluation
- Real vendor and venue verification with evidence status upgrades
- Full authentication and team workspaces
- Worker queue for long-running generation
- Richer exports and collaborative editing

## Documentation Index

| Doc | Contents |
|---|---|
| [ARCHITECTURE](docs/ARCHITECTURE.md) | System layers and data flow |
| [AGENT_WORKFLOW](docs/AGENT_WORKFLOW.md) | States, contracts, correction loop |
| [API_SPECIFICATION](docs/API_SPECIFICATION.md) | Endpoint reference |
| [DATABASE_DESIGN](docs/DATABASE_DESIGN.md) | Schema and migrations |
| [SECURITY](docs/SECURITY.md) | Controls and remaining risks |
| [TESTING](docs/TESTING.md) | Test strategy and recorded results |
| [DEPLOYMENT](docs/DEPLOYMENT.md) | Vercel, Render, PostgreSQL |
| [DECISIONS](docs/DECISIONS.md) | Architectural decision records (ADR-001 to ADR-006) |

## Author

| Name | Role | Contribution |
|---|---|---|
| Shravan Khanal ([@learnfast12](https://github.com/learnfast12)) | Solo developer | Product concept, architecture, agent orchestration, validation engine, backend, frontend, testing and documentation |

Built as a solo submission. AI coding assistance was used during development, and all results reported in this README were verified by running the code.

## License

See [LICENSE](LICENSE). Contributions: see [CONTRIBUTING.md](CONTRIBUTING.md).
