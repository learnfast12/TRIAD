# Testing
- Backend: `python -m pytest tests --ignore=tests/e2e -q` (deterministic validation, 20+ scenarios, API/security).
- E2E: `tests/e2e/test_triad_e2e.py` (Playwright). Run `npm run build` in `frontend/` first, and make sure ports 8000 and 3000 are free; the test starts its own servers.
- Benchmark: `python scripts/benchmark_triad.py`.
Record actual results in this file after each run; do not quote numbers you have not run.

## Verified run (2026-12-09)
- Backend: 36 passed (`pytest tests --ignore=tests/e2e`)
- Frontend: typecheck, lint, build pass
- E2E (Playwright, demo mode, test-managed servers; requires `npm run build` first): 1 passed
- Benchmark (`scripts/benchmark_triad.py`, demo_fixture mode, 20 scenarios with seeded flaws): Workhorse-only 0/20 non-blocked; full TRIAD (<=3 correction cycles) 15/20 non-blocked. Mean orchestration latency ~110-125 ms (fixture-backed; not LLM latency). Not a measure of live-LLM quality.
- Docker Compose: full stack (Postgres + backend + frontend) starts healthy; /health ok in demo_fixture mode, frontend returns 200.
- CI (GitHub Actions): backend and frontend jobs passing.
