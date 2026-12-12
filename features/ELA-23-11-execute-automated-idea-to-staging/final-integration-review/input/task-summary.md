# Task summary

## T-01 — Persist model run cost and expose it on runs

- Depends on: none
- Files changed: agent-workspace/apps/api/src/agent_workspace_api/openrouter.py, agent-workspace/apps/api/src/agent_workspace_api/research.py, agent-workspace/apps/api/src/agent_workspace_api/prd.py, agent-workspace/apps/api/src/agent_workspace_api/architecture.py, agent-workspace/apps/api/src/agent_workspace_api/models.py, agent-workspace/apps/api/migrations/versions/0006_run_cost.py, agent-workspace/apps/api/src/agent_workspace_api/schemas.py, agent-workspace/apps/api/tests/test_research.py, agent-workspace/apps/api/src/agent_workspace_api/worker.py, agent-workspace/apps/api/src/agent_workspace_api/sdlc.py, agent-workspace/apps/api/tests/test_prd.py, agent-workspace/apps/api/tests/test_architecture.py, agent-workspace/apps/api/tests/test_migrations.py
- Main behavior: Capture what OpenRouter charged for each research, PRD and architecture run, persist it in a new nullable `runs.cost_usd` column and return it on `RunOut`. SDLC cost is unchanged and keeps coming from `sdlc.py#total_cost_usd`. No web UI change.

## T-02 — Add idea-to-staging E2E run, report, live script and UI route checks

- Depends on: T-01
- Files changed: agent-workspace/apps/api/tests/idea_to_staging.py, agent-workspace/apps/api/tests/test_idea_to_staging.py, agent-workspace/apps/api/tests/live_idea_to_staging.py, agent-workspace/apps/web/src/routes.test.tsx, agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py, agent-workspace/apps/api/src/agent_workspace_api/worker.py, agent-workspace/apps/api/src/agent_workspace_api/sdlc.py, agent-workspace/apps/api/src/agent_workspace_api/settings.py, agent-workspace/apps/api/tests/test_sdlc.py, agent-workspace/apps/api/tests/test_staging.py, agent-workspace/apps/api/tests/conftest.py, agent-workspace/.github/workflows/ci.yml, agent-workspace/apps/web/index.html
- Main behavior: Build the shared HTTP driver and report (`idea_to_staging.py`), the CI mock E2E and unit tests (`test_idea_to_staging.py`), the opt-in live runner (`live_idea_to_staging.py`) and the jsdom English/LTR and navigation checks (`routes.test.tsx`). Production code is not changed here. The live script is not run, and Playwright, a Linear client and refactoring of the existing fake runners are out of scope.

