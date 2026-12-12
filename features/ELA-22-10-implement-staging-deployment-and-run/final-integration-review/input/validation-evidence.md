# Validation evidence

Recorded per-task checks. A task with no per-task review was not reviewed per task;
its work is covered by the feature-level review of the complete diff.

## T-01
- Status: done.
- Chaos: skipped.
- Per-task review: not run in /run.
- Test (unit) `uv run pytest -q` in `/Users/eladzoarets/.cache/sdlc/sprint-worktrees/sdlc-sprint-ELA-22-10-implement-staging-deployment-and-run-67dc0035/worktree/features/ELA-22-10-implement-staging-deployment-and-run/.sdlc-runtime/branching/worktrees/agent-workspace/feature/ELA-22-10-implement-staging-deployment-and-run/apps/api`: exit 0, collected 534, passed 534, failed 0, skipped 0.

## T-02
- Status: done.
- Chaos: skipped.
- Per-task review: not run in /run.
- Test (integration) `uv run pytest tests/test_run_monitor.py tests/test_sdlc.py tests/test_workflow_api.py tests/test_staging.py -q` in `/Users/eladzoarets/.cache/sdlc/sprint-worktrees/sdlc-sprint-ELA-22-10-implement-staging-deployment-and-run-67dc0035/worktree/features/ELA-22-10-implement-staging-deployment-and-run/.sdlc-runtime/branching/worktrees/agent-workspace/feature/ELA-22-10-implement-staging-deployment-and-run/apps/api`: exit 0, collected 232, passed 232, failed 0, skipped 0.
- Test (integration) `uv run pytest tests/test_run_monitor.py tests/test_sdlc.py tests/test_workflow_api.py tests/test_staging.py -q` in `/Users/eladzoarets/.cache/sdlc/sprint-worktrees/sdlc-sprint-ELA-22-10-implement-staging-deployment-and-run-67dc0035/worktree/features/ELA-22-10-implement-staging-deployment-and-run/.sdlc-runtime/branching/worktrees/agent-workspace/feature/ELA-22-10-implement-staging-deployment-and-run/apps/api`: exit 0, collected 232, passed 232, failed 0, skipped 0.
- Test (integration) `uv run pytest tests/test_run_monitor.py tests/test_sdlc.py tests/test_workflow_api.py tests/test_staging.py -q` in `/Users/eladzoarets/.cache/sdlc/sprint-worktrees/sdlc-sprint-ELA-22-10-implement-staging-deployment-and-run-67dc0035/worktree/features/ELA-22-10-implement-staging-deployment-and-run/.sdlc-runtime/branching/worktrees/agent-workspace/feature/ELA-22-10-implement-staging-deployment-and-run/apps/api`: exit 0, collected 232, passed 232, failed 0, skipped 0.
- Test (integration) `uv run pytest tests/test_run_monitor.py tests/test_sdlc.py tests/test_workflow_api.py tests/test_staging.py -q` in `/Users/eladzoarets/.cache/sdlc/sprint-worktrees/sdlc-sprint-ELA-22-10-implement-staging-deployment-and-run-67dc0035/worktree/features/ELA-22-10-implement-staging-deployment-and-run/.sdlc-runtime/branching/worktrees/agent-workspace/feature/ELA-22-10-implement-staging-deployment-and-run/apps/api`: exit 0, collected 232, passed 232, failed 0, skipped 0.
- Test (unit) `npx vitest run src/lib/api.test.ts src/components/run-monitor-panel.test.tsx src/pages/venture-workspace.test.tsx src/routes.test.tsx src/readme-design-status.test.ts` in `/Users/eladzoarets/.cache/sdlc/sprint-worktrees/sdlc-sprint-ELA-22-10-implement-staging-deployment-and-run-67dc0035/worktree/features/ELA-22-10-implement-staging-deployment-and-run/.sdlc-runtime/branching/worktrees/agent-workspace/feature/ELA-22-10-implement-staging-deployment-and-run/apps/web`: exit 0, collected 138, passed 138, failed 0, skipped 0.
- Test (unit) `npx vitest run src/lib/api.test.ts src/components/run-monitor-panel.test.tsx src/pages/venture-workspace.test.tsx src/routes.test.tsx src/readme-design-status.test.ts` in `/Users/eladzoarets/.cache/sdlc/sprint-worktrees/sdlc-sprint-ELA-22-10-implement-staging-deployment-and-run-67dc0035/worktree/features/ELA-22-10-implement-staging-deployment-and-run/.sdlc-runtime/branching/worktrees/agent-workspace/feature/ELA-22-10-implement-staging-deployment-and-run/apps/web`: exit 0, collected 138, passed 138, failed 0, skipped 0.
- Test (unit) `npx vitest run src/lib/api.test.ts src/components/run-monitor-panel.test.tsx src/pages/venture-workspace.test.tsx src/routes.test.tsx src/readme-design-status.test.ts` in `/Users/eladzoarets/.cache/sdlc/sprint-worktrees/sdlc-sprint-ELA-22-10-implement-staging-deployment-and-run-67dc0035/worktree/features/ELA-22-10-implement-staging-deployment-and-run/.sdlc-runtime/branching/worktrees/agent-workspace/feature/ELA-22-10-implement-staging-deployment-and-run/apps/web`: exit 0, collected 138, passed 138, failed 0, skipped 0.
- Test (unit) `npx vitest run src/lib/api.test.ts src/components/run-monitor-panel.test.tsx src/pages/venture-workspace.test.tsx src/routes.test.tsx src/readme-design-status.test.ts` in `/Users/eladzoarets/.cache/sdlc/sprint-worktrees/sdlc-sprint-ELA-22-10-implement-staging-deployment-and-run-67dc0035/worktree/features/ELA-22-10-implement-staging-deployment-and-run/.sdlc-runtime/branching/worktrees/agent-workspace/feature/ELA-22-10-implement-staging-deployment-and-run/apps/web`: exit 0, collected 138, passed 138, failed 0, skipped 0.


## Plan assumptions

The plan tagged these claims `(assumed — confirm at build)`. Treat a `refuted` or `unconfirmed` one as a risk to the feature working on real input.

- A-01 — **refuted**: **Run-time isolation relies on Docker Desktop's `--internal` network.** Containers share the Desktop Linux VM kernel, so this is not VM-grade, and Docker Desktop's network stack is outside our control. External DNS resolution through Docker's embedded resolver may still be possible on internal networks, which leaves DNS-based exfiltration possible — **Validation step** (manual, on Docker 29.4 Desk
  - T-01: refuted — NOT VERIFIED, rather than disproven. Checking it needs `docker network create --internal` plus `docker run` probes, which this dispatch forbids, and the test suite stubs Docker. I only confirmed that Docker 29.4.0 is what runs locally. Internal-network isolation and DNS blocking must not be treated as established.
    - Built instead: The code still uses the internal network and relay, but nothing relies on the guarantee being proven: STAGING_ENABLED defaults to false, and the README requires the manual probes (API 3001, Postgres 5432, internet, DNS lookup) before enabling and states that DNS exfiltration may be possible.
  - T-02: not_applicable — Run-time isolation belongs to T-01 (staging.py and the manual README check). T-02 only reads stored state and files and runs no docker command.
- A-02 — **unconfirmed**: Killing the docker CLI may not cancel a BuildKit build immediately — `terminate` the group, then a best-effort `docker buildx prune --filter until=…` is out of scope. Document possible orphaned build cache
  - T-01: not_applicable — T-01 does not depend on immediate BuildKit cancellation: staging.py launch_build tags each image per run and success is decided by `docker image inspect` of that tag, so an orphaned build cannot be mistaken for a new one. Cancellation timing itself was not tested (no real build is allowed). The README notes that a killed build may leave work and cache behind.
  - T-02: not_applicable — Build cancellation is implemented by T-01 (staging.py stop). The T-02 Stop button only calls the existing cancel endpoint.
- A-03 — **refuted**: The artifact `kind` may have a DB constraint or an allowlist in `valid_drafts` — Check `worker.py#valid_drafts` and the 0001 artifacts table, and extend them if needed
  - T-01: refuted — migrations/versions/0001_initial_venture_schema.py defines artifacts.kind as String(50) with no check; a pg_constraint query on the test database returned no CHECK constraint on artifacts; worker.py valid_drafts only checks unique kinds and column lengths.
    - Built instead: No migration or allowlist change for artifacts; the kinds staging_url and smoke_test are stored as they are.
  - T-02: not_applicable — The artifact kinds are written by T-01. T-02 writes no artifacts.
