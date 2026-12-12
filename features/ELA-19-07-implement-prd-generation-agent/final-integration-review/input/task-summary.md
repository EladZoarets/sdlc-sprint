# Task summary

## T-01 — Add PRD agent, versioned PRD storage and decision API

- Depends on: none
- Files changed: agent-workspace/apps/api/src/agent_workspace_api/openrouter.py, agent-workspace/apps/api/src/agent_workspace_api/prd.py, agent-workspace/apps/api/src/agent_workspace_api/research.py, agent-workspace/apps/api/src/agent_workspace_api/models.py, agent-workspace/apps/api/migrations/versions/0003_artifact_versions.py, agent-workspace/apps/api/src/agent_workspace_api/worker.py, agent-workspace/apps/api/src/agent_workspace_api/workflow.py, agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py, agent-workspace/apps/api/src/agent_workspace_api/schemas.py, agent-workspace/apps/api/src/agent_workspace_api/settings.py, agent-workspace/apps/api/src/agent_workspace_api/routes/ventures.py, agent-workspace/apps/api/tests/test_prd.py, agent-workspace/apps/api/tests/test_workflow_api.py, agent-workspace/apps/api/tests/test_research.py, agent-workspace/apps/api/tests/test_migrations.py, agent-workspace/apps/api/tests/test_persistence.py, agent-workspace/apps/api/tests/test_worker.py, agent-workspace/apps/api/tests/test_ventures_api.py, agent-workspace/apps/api/.env.example, agent-workspace/README.md, agent-workspace/apps/web/src/readme-design-status.test.ts
- Main behavior: The whole API side of the PRD stage: the shared OpenRouter helper, the Product Agent in `prd.py`, executor dispatch, migration 0003 and models, version assignment at finalize, the PRD approval guard, the edit and approvals endpoints, `PRD_*` settings, API tests and docs. The web UI is T-02.

## T-02 — Add PRD panel with editing, decisions and history to the web app

- Depends on: T-01
- Files changed: agent-workspace/apps/web/src/lib/api.ts, agent-workspace/apps/web/src/lib/api.test.ts, agent-workspace/apps/web/src/components/prd-panel.tsx, agent-workspace/apps/web/src/components/prd-panel.test.tsx, agent-workspace/apps/web/src/pages/venture-workspace.tsx, agent-workspace/apps/web/src/pages/venture-workspace.test.tsx, agent-workspace/apps/web/src/components/research-panel.tsx
- Main behavior: The web side of the PRD stage: API client types and calls, the new `PrdPanel`, and mounting it in the venture workspace.

