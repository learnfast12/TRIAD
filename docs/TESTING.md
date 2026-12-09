# Testing
- Backend: `python -m pytest tests --ignore=tests/e2e -q` (deterministic validation, 20+ scenarios, API/security).
- E2E: `tests/e2e/test_triad_e2e.py` (Playwright; needs both servers running).
- Benchmark: `python scripts/benchmark_triad.py`.
Record actual results in this file after each run; do not quote numbers you have not run.

## Verified run (2026-12-09)
- Backend: 36 passed (`pytest tests --ignore=tests/e2e`)
- Frontend: typecheck, lint, build pass
- E2E (Playwright): not yet verified (last run skipped; earlier run failed on a locator that has since been fixed)
- Benchmark (`scripts/benchmark_triad.py`, demo_fixture mode, 20 scenarios with seeded flaws): Workhorse-only 0/20 non-blocked; full TRIAD (<=3 correction cycles) 15/20 non-blocked. Mean orchestration latency ~110-125 ms (fixture-backed; not LLM latency). Not a measure of live-LLM quality.
- Docker Compose: images build and Postgres is healthy; full-stack run not yet verified (port conflict during first attempt).
- CI (GitHub Actions): backend and frontend jobs passing.
