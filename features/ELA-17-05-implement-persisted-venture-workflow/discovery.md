---
feature_id: ELA-17-05-implement-persisted-venture-workflow
generated_at: '2026-12-12T13:38:43.178163+00:00'
discovery_version: 1
questions_asked: 0
questions_answered: 0
---

## Synthesis for Architect

Build a persisted, gated stage-state machine in the `apps/api` backend, with durable execution jobs in the existing Postgres database, per-stage artifacts, approvals, audit events and persisted errors. Under `--auto`, execution is assumed to be a pluggable executor with a deterministic stub, and the research, prd and architecture gates are assumed to be defined in code; these are assumptions, not developer decisions. The key constraint is that the existing free-form `PATCH` stage endpoint must obey the same transitions, so tests that rely on arbitrary status changes need updating. Retry safety needs new persisted data in a migration after 0001, and wiring the web approvals screen is not required.

## Codebase Context

All paths are relative to the agent-workspace repo.

- `apps/api/src/agent_workspace_api/models.py` — stage, run, approval and artifact models; `Run` has no attempt number, idempotency key, lease or error fields
- `apps/api/src/agent_workspace_api/routes/ventures.py` — `update_stage_status` allows any order and refuses only gate decisions; no transition table or row lock
- `apps/api/src/agent_workspace_api/schemas.py` — `RequestModel` / `ResponseModel` conventions; no Artifact, Approval or Run schemas
- `apps/api/src/agent_workspace_api/errors.py` — error envelope `{"error":{code,message,details}}` and `ApiError`
- `apps/api/src/agent_workspace_api/main.py`, `settings.py` — application wiring and settings
- `apps/api/migrations/versions/` — new `0002_*.py` with `down_revision = "0001_initial_venture_schema"`
- `apps/api/tests/conftest.py` — real Postgres 16 fixtures
- `apps/api/tests/test_restart.py`, `test_ventures_api.py` — depend on free-form `PATCH`
- `apps/api/tests/test_migrations.py`, `test_persistence.py` — hardcoded tables, constraints and required columns
- `README.md` — API route table

Patterns to follow: one transaction per request via `SessionDep`, `checked_enum` (varchar + CHECK), keyset pagination `{items, next_cursor}`, CASCADE foreign keys. CI runs ruff, `mypy --strict` and pytest. No queue or workflow library is present.

## Confluence Context

## Sprint Context

## Developer Profile Applied

## Prior Art

## Gap Analysis

### Auto-Closed Gaps

- The existing `PATCH` stage endpoint must obey the same gated transitions; tests relying on free-form changes need updating → [source: spec.md AC#3]
- Durable jobs are stored in the existing Postgres database; no queue library is present → [source: Explore]
- Retry safety needs new persisted data through a new migration after 0001; exact design left to the architect → [source: Explore]
- Errors use the existing error envelope; errors and audit events must be persisted and queryable, with tests → [source: spec.md AC#4]
- No authentication exists, so `decided_by` and the audit actor remain client-supplied → [source: Explore]
- Wiring the web approvals screen is not required by this ticket → [source: spec.md AC#3]

### Questions Asked & Answered

## Assumptions under --auto

- Assumed under --auto: Stage execution uses a pluggable executor interface with a deterministic stub that writes a placeholder artifact; real agents arrive in later tickets.
- Assumed under --auto: The research, prd and architecture stages require approval before the next stage can start; sdlc_run, staging and change_request do not. The gate set is defined in code.
- Assumed under --auto: A rejected stage stays rejected until an explicit retry creates a new run.
- Assumed under --auto: Cancel applies to a stage and its active run; the stage can be retried afterwards.
