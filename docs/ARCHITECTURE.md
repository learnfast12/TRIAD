# Architecture
Modular monolith. Frontend (Next.js) calls the FastAPI backend at `/api/v1`. Backend layers: `api` (routes, deps) → `services` (event, simulator, export) → `agents` (orchestrator, prompts, providers) and `validation` (deterministic engine) → `db` (SQLAlchemy models, Alembic).
Orchestration is an explicit Python state machine (see DECISIONS.md ADR-001). Database is PostgreSQL in Docker/production and SQLite locally (ADR-002).
Live agent activity: SSE at `GET /events/{id}/stream` with `GET /events/{id}/agent-runs` as durable fallback (ADR-005).
