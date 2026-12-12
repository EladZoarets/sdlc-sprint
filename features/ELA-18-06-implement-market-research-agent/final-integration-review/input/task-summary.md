# Task summary

## T-01 — Add market research executor, permanent errors and approval guard

- Depends on: none
- Files changed: agent-workspace/apps/api/src/agent_workspace_api/research.py, agent-workspace/apps/api/src/agent_workspace_api/worker.py, agent-workspace/apps/api/src/agent_workspace_api/main.py, agent-workspace/apps/api/src/agent_workspace_api/settings.py, agent-workspace/apps/api/src/agent_workspace_api/workflow.py, agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py, agent-workspace/apps/api/src/agent_workspace_api/models.py, agent-workspace/apps/api/src/agent_workspace_api/schemas.py, agent-workspace/apps/api/pyproject.toml, agent-workspace/apps/api/uv.lock, agent-workspace/apps/api/.env.example, agent-workspace/apps/api/tests/test_research.py, agent-workspace/apps/api/tests/test_restart.py, agent-workspace/apps/api/tests/test_workflow_api.py, agent-workspace/apps/api/tests/test_worker.py, agent-workspace/README.md
- Main behavior: Replace the placeholder research stage with a real market-research executor on the API side: the OpenRouter call, report building with citation filtering, the dispatching executor and its wiring, permanent worker errors, the research settings, the approval guard and the matching tests and docs. Other stages keep `stub_executor`. There is no schema migration.

## T-02 — Add web research panel and venture route

- Depends on: T-01
- Files changed: agent-workspace/apps/web/src/lib/api.ts, agent-workspace/apps/web/src/components/research-panel.tsx, agent-workspace/apps/web/src/components/research-panel.test.tsx, agent-workspace/apps/web/src/pages/venture-workspace.tsx, agent-workspace/apps/web/src/pages/venture-workspace.test.tsx, agent-workspace/apps/web/src/App.tsx, agent-workspace/apps/web/src/routes.test.tsx, agent-workspace/README.md, agent-workspace/apps/web/src/lib/api.test.ts, agent-workspace/apps/web/src/app.test.tsx, agent-workspace/apps/web/src/readme-design-status.test.ts
- Main behavior: Add the minimal web surface for the research agent: API clients, `ResearchPanel`, the `ventures/:id` route and page loading, with their tests and the route documentation. The fixture-driven parts of the venture workspace stay as they are.

