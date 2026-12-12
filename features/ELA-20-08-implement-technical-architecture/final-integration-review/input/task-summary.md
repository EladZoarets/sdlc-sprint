# Task summary

## T-01 — Add the architect agent and the SDLC approval gate

- Depends on: none
- Files changed: agent-workspace/apps/api/src/agent_workspace_api/architecture.py, agent-workspace/apps/api/src/agent_workspace_api/openrouter.py, agent-workspace/apps/api/src/agent_workspace_api/prd.py, agent-workspace/apps/api/src/agent_workspace_api/research.py, agent-workspace/apps/api/src/agent_workspace_api/settings.py, agent-workspace/apps/api/src/agent_workspace_api/workflow.py, agent-workspace/apps/api/src/agent_workspace_api/worker.py, agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py, agent-workspace/apps/api/tests/test_architecture.py, agent-workspace/apps/api/tests/test_workflow_api.py, agent-workspace/apps/api/tests/test_research.py, agent-workspace/apps/api/tests/test_worker.py, agent-workspace/apps/api/tests/test_prd.py, agent-workspace/README.md
- Main behavior: The whole API side of the architecture stage: the architect agent (schema, prompt, validation, edit, executor), its settings and dispatch, the stage-kind-keyed version guard, decision binding and edit path, the SDLC architecture-approval gate, API tests and the README.

## T-02 — Show the architecture document for review in the venture workspace

- Depends on: T-01
- Files changed: agent-workspace/apps/web/src/components/document-stage-panel.tsx, agent-workspace/apps/web/src/components/prd-panel.tsx, agent-workspace/apps/web/src/components/architecture-panel.tsx, agent-workspace/apps/web/src/components/architecture-panel.test.tsx, agent-workspace/apps/web/src/components/prd-panel.test.tsx, agent-workspace/apps/web/src/pages/venture-workspace.tsx, agent-workspace/apps/web/src/pages/venture-workspace.test.tsx, agent-workspace/apps/web/src/lib/api.ts
- Main behavior: The web side of the architecture stage: the shared document panel shell, the thin `PrdPanel` wrapper, the new `ArchitecturePanel`, its wiring in the venture workspace and the web tests.

