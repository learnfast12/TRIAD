# Database Design
Tables: users, events, event_requirements, event_plans, plan_versions, schedule_items, budget_items, checklist_tasks, task_dependencies, resources, agent_runs, agent_reviews, validation_results, risk_records, revision_history, idempotency_keys.
Models: `backend/app/db/models.py`. Migration: `backend/alembic/versions/0c84a3b76dfe_initial_schema.py`. Apply with `alembic upgrade head`.
`idempotency_keys` prevents duplicate expensive generation requests.
