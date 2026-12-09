# Security
Implemented (see code): backend-only secrets via env, JWT workspace sessions, rate limiting (slowapi, `TRIAD_RATE_LIMIT_PER_MINUTE`), CORS allow-list, Pydantic validation of requests and agent output, bounded retries/timeouts/revision rounds, idempotency for generation, structured JSON logging, SQLAlchemy parameterised queries, no external side effects.
Tests: `tests/test_api_and_security.py`.
Remaining risks: guest workspaces are not full authentication; prompt-injection defence is prompt and schema based, not exhaustive; live provider behaviour untested here; no formal audit or certification. Never commit `.env`; rotate `TRIAD_SECRET_KEY` in production.

## Production secret guard
`Settings` rejects startup when `TRIAD_ENV=production` and `TRIAD_SECRET_KEY` is shorter than 32 characters or still contains a placeholder (`replace-with`, `dev-only`). The development default exists only for local runs and tests.
