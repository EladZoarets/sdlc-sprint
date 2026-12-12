# Task summary

## T-01 — Add manual local staging deployment with its safety guards

- Depends on: none
- Files changed: agent-workspace/apps/api/src/agent_workspace_api/staging.py, agent-workspace/apps/api/src/agent_workspace_api/models.py, agent-workspace/apps/api/migrations/versions/0005_staging_deployments.py, agent-workspace/apps/api/src/agent_workspace_api/settings.py, agent-workspace/apps/api/src/agent_workspace_api/research.py, agent-workspace/apps/api/src/agent_workspace_api/worker.py, agent-workspace/apps/api/src/agent_workspace_api/sdlc.py, agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py, agent-workspace/apps/api/src/agent_workspace_api/main.py, agent-workspace/apps/api/src/agent_workspace_api/errors.py, agent-workspace/apps/api/src/agent_workspace_api/workflow.py, agent-workspace/apps/api/src/agent_workspace_api/sdlc_runtime.py, agent-workspace/apps/api/tests/test_staging.py, agent-workspace/apps/api/tests/test_research.py, agent-workspace/apps/api/tests/test_migrations.py, agent-workspace/apps/api/tests/test_worker.py, agent-workspace/apps/api/tests/test_sdlc.py, agent-workspace/apps/api/tests/test_workflow_api.py, agent-workspace/README.md, agent-workspace/apps/web/src/readme-design-status.test.ts
- Main behavior: Replace the staging stub with a manually started, locally isolated Docker deployment of the venture's open product PR, including persistence, smoke check, artifacts, retry, cancel and cleanup. It also carries the two binding decisions that make deploying untrusted code acceptable: the spec requires tests in the Docker build, and the API rejects state-changing requests from foreign origins.

## T-02 — Add the run monitor API and workspace panel

- Depends on: T-01
- Files changed: agent-workspace/apps/api/src/agent_workspace_api/schemas.py, agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py, agent-workspace/apps/api/src/agent_workspace_api/sdlc.py, agent-workspace/apps/api/tests/test_run_monitor.py, agent-workspace/apps/api/tests/test_sdlc.py, agent-workspace/apps/web/src/lib/api.ts, agent-workspace/apps/web/src/lib/api.test.ts, agent-workspace/apps/web/src/components/run-monitor-panel.tsx, agent-workspace/apps/web/src/components/run-monitor-panel.test.tsx, agent-workspace/apps/web/src/components/document-stage-panel.tsx, agent-workspace/apps/web/src/pages/venture-workspace.tsx, agent-workspace/apps/web/src/pages/venture-workspace.test.tsx, agent-workspace/apps/web/src/routes.test.tsx, agent-workspace/README.md, agent-workspace/apps/web/src/readme-design-status.test.ts
- Main behavior: Show the venture's real run progress, logs, linked issues and PRs, SDLC cost and errors through one read-only aggregate endpoint and a polling `RunMonitorPanel` with Deploy, Retry and Stop controls.

