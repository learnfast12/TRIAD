# Contributing to TRIAD

1. Branch from `main` (`feat/...`, `fix/...`).
2. Backend: `python -m pytest tests --ignore=tests/e2e -q` must pass.
3. Frontend: `npm run typecheck && npm run lint && npm run build` must pass.
4. Never commit `.env`, API keys, `*.db`, or build output.
5. Any change to validation rules needs a matching test in `tests/test_deterministic_validation.py`.
6. Open a PR with a short description of what changed and how it was verified.
