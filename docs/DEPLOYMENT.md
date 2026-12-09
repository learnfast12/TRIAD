# Deployment
Frontend: Vercel, root `frontend`, set `NEXT_PUBLIC_API_BASE_URL` to the backend URL.
Backend: Render (Docker, root `backend`), start `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`. Set `DATABASE_URL` (managed PostgreSQL, `postgresql+asyncpg://`), `TRIAD_SECRET_KEY`, `TRIAD_CORS_ORIGINS` (frontend URL), `TRIAD_LLM_*`.
Not deployed until explicitly authorised.
