# Agent Workflow
States: RECEIVED → VALIDATING_INPUT → MASTERMINDED → WORKHORSE_EXECUTING → DETERMINISTIC_VALIDATION → DEVILS_ADVOCATE_REVIEW → REVISION_REQUIRED (loop) → FINALIZED | BLOCKED | FAILED.
1. Input validated. 2. Mastermind returns a blueprint. 3. Workhorse returns schedule, budget, resources, checklist. 4. Deterministic engine validates. 5. Devil's Advocate reviews and returns findings. 6. If findings or hard failures exist, Workhorse revises (max `TRIAD_MAX_REVISION_ROUNDS`). 7. Revalidate. 8. Finalize as READY, READY_WITH_WARNINGS or BLOCKED; unresolved issues are disclosed.
All agent outputs are validated against Pydantic schemas (`backend/app/schemas/agents.py`). Provider contract: `backend/app/agents/providers/base.py`. Demo runs are labelled `demo_fixture`.
