# API Specification (prefix `/api/v1`, OpenAPI at `/docs`)
| Method | Path | Purpose |
|---|---|---|
| POST | /auth/workspace | Create guest workspace session |
| GET | /auth/me | Current workspace |
| POST | /events | Create event |
| GET | /events | List events |
| POST | /events/demo/seed | Create demo event |
| GET/PATCH/DELETE | /events/{id} | Read / update / delete |
| GET | /events/{id}/plan | Current plan |
| POST | /events/{id}/plan/generate | Run agent workflow |
| PATCH | /events/{id}/plan | Edit plan, triggers revalidation |
| POST | /events/{id}/revalidate | Re-run deterministic validation |
| GET | /events/{id}/agent-runs | Agent run history |
| GET | /events/{id}/stream | SSE live agent events |
| GET | /events/{id}/validation | Validation summary |
| POST | /events/{id}/simulate | What-If (non-mutating) |
| GET | /events/{id}/versions | Plan versions |
| GET | /events/{id}/revisions | Revision history |
| GET | /events/{id}/export | CSV/PDF export |
Check `/docs` for exact request/response schemas and query parameters.
