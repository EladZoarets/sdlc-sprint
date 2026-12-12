# Task summary

## T-01 — Add workflow engine models and migration 0002

- Depends on: none
- Files changed: agent-workspace/apps/api/src/agent_workspace_api/models.py, agent-workspace/apps/api/migrations/versions/0002_workflow_engine.py, agent-workspace/apps/api/tests/test_migrations.py, agent-workspace/apps/api/tests/test_persistence.py
- Main behavior: Add the persisted state that the workflow engine needs: run job columns, the artifact-to-run link and the `audit_events` table, in both the SQLAlchemy models and Alembic migration `0002_workflow_engine`. Update the migration and persistence tests so the schema is pinned. No behaviour code (workflow, worker, routes) is in this task.

## T-02 — Add the stage state machine, workflow endpoints and gated PATCH

- Depends on: T-01
- Files changed: agent-workspace/apps/api/src/agent_workspace_api/workflow.py, agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py, agent-workspace/apps/api/src/agent_workspace_api/routes/ventures.py, agent-workspace/apps/api/src/agent_workspace_api/schemas.py, agent-workspace/apps/api/src/agent_workspace_api/errors.py, agent-workspace/apps/api/src/agent_workspace_api/main.py, agent-workspace/apps/api/src/agent_workspace_api/db.py, agent-workspace/apps/api/tests/test_workflow_api.py, agent-workspace/apps/api/tests/test_ventures_api.py, agent-workspace/apps/api/tests/test_restart.py
- Main behavior: Build the code-defined stage state machine and every API path that writes or reads workflow state: the `workflow.py` core, the new `routes/workflow.py` endpoints (start/retry, approve, reject, cancel, runs, artifacts, events), the gated rewrite of the existing stage `PATCH`, the `ApiError.details` extension and the new request/response schemas. Includes the API tests for transitions, gates, decisions, cancel, idempotent start and the audit-event query, plus the existing PATCH and restart tests that the new gating breaks. The background worker is not in this task (T-03); here runs are only queued.

## T-03 — Add the durable run worker and start it with the API

- Depends on: T-02
- Files changed: agent-workspace/apps/api/src/agent_workspace_api/worker.py, agent-workspace/apps/api/src/agent_workspace_api/settings.py, agent-workspace/apps/api/src/agent_workspace_api/main.py, agent-workspace/apps/api/src/agent_workspace_api/db.py, agent-workspace/apps/api/tests/conftest.py, agent-workspace/apps/api/tests/test_worker.py, agent-workspace/apps/api/tests/test_restart.py, agent-workspace/apps/api/tests/test_health.py, agent-workspace/README.md
- Main behavior: Add durable execution: an in-process worker that claims queued (or lease-expired) runs from the `runs` table, runs a pluggable executor (deterministic stub by default) outside any transaction, and finalizes the result atomically with artifacts, stage transition and audit events. Wire it into the API lifespan behind new settings, switch it off in the test `app` fixture, add the restart-resume test and document the routes and settings in the README.

