# Task summary

## T-01 — Add SDLC execution storage, settings and the pending worker outcome

- Depends on: none
- Files changed: agent-workspace/apps/api/migrations/versions/0004_sdlc_executions.py, agent-workspace/apps/api/src/agent_workspace_api/models.py, agent-workspace/apps/api/src/agent_workspace_api/worker.py, agent-workspace/apps/api/src/agent_workspace_api/settings.py, agent-workspace/apps/api/tests/test_worker.py, agent-workspace/apps/api/tests/test_migrations.py
- Main behavior: The foundation the adapter stands on: the `sdlc_executions` table and `runs.next_poll_at`, the `sdlc_*` settings, and the worker's "still running, check again later" outcome. No executor behaviour yet.

## T-02 — Add the restricted session runtime, shims and liveness lock

- Depends on: T-01
- Files changed: agent-workspace/apps/api/src/agent_workspace_api/sdlc_runtime.py, agent-workspace/apps/api/tests/test_sdlc_runtime.py
- Main behavior: `sdlc_runtime.py`: the single seam that touches processes. It holds the `ProcessRunner` protocol and implementation, the flock liveness check, the `gh` and `claude` shim scripts and the restricted `claude -p` builder. Later tasks stub this seam.

## T-03 — Add the SDLC execution adapter and route SDLC runs to it

- Depends on: T-01, T-02
- Files changed: agent-workspace/apps/api/src/agent_workspace_api/sdlc.py, agent-workspace/apps/api/src/agent_workspace_api/research.py, agent-workspace/apps/api/src/agent_workspace_api/main.py, agent-workspace/apps/api/tests/test_sdlc.py, agent-workspace/apps/api/tests/test_research.py, agent-workspace/apps/api/tests/test_repo_wiring.py, agent-workspace/apps/api/src/agent_workspace_api/workflow.py
- Main behavior: `sdlc.py#run_sdlc` end to end: provisioning, the plan launch, polling and resume, Linear linking, per-task review, the no-merge verification and the result artifact, plus the wiring in `research.py#make_executor` and `main.py`.

## T-04 — Expose SDLC execution results, stop cancelled runs and document setup

- Depends on: T-03
- Files changed: agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py, agent-workspace/apps/api/src/agent_workspace_api/schemas.py, agent-workspace/apps/api/tests/test_workflow_api.py, agent-workspace/apps/api/.env.example, agent-workspace/README.md
- Main behavior: The visibility endpoint, the cancel hook and the docs.

