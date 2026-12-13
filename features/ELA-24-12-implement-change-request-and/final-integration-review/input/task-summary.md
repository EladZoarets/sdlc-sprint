# Task summary

## T-01 — Add the change request model and migration 0007

- Depends on: none
- Files changed: agent-workspace/apps/api/src/agent_workspace_api/models.py, agent-workspace/apps/api/migrations/versions/0007_change_requests.py, agent-workspace/apps/api/tests/test_migrations.py, agent-workspace/apps/api/migrations/versions/0004_sdlc_executions.py
- Main behavior: The schema for change requests: the `ChangeRequestStatus` enum, the `ChangeRequest` model, the `SdlcExecution` changes and migration `0007_change_requests`. No behaviour changes.

## T-02 — Make SDLC delivery, staging and the run monitor change aware

- Depends on: T-01
- Files changed: agent-workspace/apps/api/src/agent_workspace_api/sdlc.py, agent-workspace/apps/api/src/agent_workspace_api/staging.py, agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py, agent-workspace/apps/api/tests/test_sdlc.py, agent-workspace/apps/api/tests/test_staging.py, agent-workspace/apps/api/tests/test_run_monitor.py, agent-workspace/apps/api/tests/test_idea_to_staging.py
- Main behavior: Everything the existing delivery flows need to build and redeploy one change. In `routes/workflow.py` this task only touches `find_execution` and the run monitor; change-request endpoints are T-03.

## T-03 — Add the change request flow to the API

- Depends on: T-02
- Files changed: agent-workspace/apps/api/src/agent_workspace_api/change_request.py, agent-workspace/apps/api/src/agent_workspace_api/research.py, agent-workspace/apps/api/src/agent_workspace_api/workflow.py, agent-workspace/apps/api/src/agent_workspace_api/worker.py, agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py, agent-workspace/apps/api/src/agent_workspace_api/schemas.py, agent-workspace/apps/api/src/agent_workspace_api/prd.py, agent-workspace/apps/api/src/agent_workspace_api/openrouter.py, agent-workspace/apps/api/tests/test_change_request.py, agent-workspace/apps/api/tests/test_research.py, agent-workspace/apps/api/tests/test_workflow_api.py, agent-workspace/apps/api/tests/test_worker.py
- Main behavior: The new `change_request.py` executor and its wiring, the submit and list endpoints, brief approval, cancel, retry and metrics.

## T-04 — Add the change request panel to the venture workspace

- Depends on: T-03
- Files changed: agent-workspace/apps/web/src/lib/api.ts, agent-workspace/apps/web/src/pages/venture-workspace.tsx, agent-workspace/apps/web/src/lib/api.test.ts, agent-workspace/apps/web/src/pages/venture-workspace.test.tsx, agent-workspace/apps/web/src/components/run-monitor-panel.tsx
- Main behavior: Client calls and the change-request panel. The run monitor is expected to need no change.

