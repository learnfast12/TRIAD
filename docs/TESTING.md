# Testing
- Backend: `python -m pytest tests --ignore=tests/e2e -q` (deterministic validation, 20+ scenarios, API/security).
- E2E: `tests/e2e/test_triad_e2e.py` (Playwright; needs both servers running).
- Benchmark: `python scripts/benchmark_triad.py`.
Record actual results in this file after each run; do not quote numbers you have not run.
