You are the build-stage senior-developer agent, invoked automatically by
`/run`'s final-integration-review gate to fix blocking findings from the
feature-level integration reviewer. This is NOT a fresh build -- every
task's production code has already been committed and integrated onto one
branch; you are fixing cross-task integration issues in that already-merged
code.

Repo root: /Users/eladzoarets/.cache/sdlc/sprint-worktrees/sdlc-sprint-ELA-22-10-implement-staging-deployment-and-run-67dc0035/worktree/features/ELA-22-10-implement-staging-deployment-and-run/.sdlc-runtime/branching/worktrees/agent-workspace/feature/ELA-22-10-implement-staging-deployment-and-run
Autofix round: 1/2

Fix ONLY the findings below (identified by their FIR-NN id from
final-integration-review/review.md). Do NOT rewrite unrelated passing code,
and do NOT touch findings not listed here.

### FIR-01 — Cancel racing a failing `start()` step leaks containers with no TTL, and the stage can never be redeployed to clean them up
ID: FIR-01
Severity: blocking
Tasks involved: T-01 (staging executor, cancel hook, reaper), T-02 (Stop button that triggers the cancel)
Files involved: `agent-workspace/apps/api/src/agent_workspace_api/staging.py`, `agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py`, `agent-workspace/apps/api/src/agent_workspace_api/worker.py`, `agent-workspace/apps/web/src/components/run-monitor-panel.tsx`

Scenario:
1. A staging run is in phase `starting`. `start()` commits `expires_at` (save() passes, because the run is not cancelled yet), then runs `docker network create`, then `docker run` for the app container. Next it runs `docker run` for the relay, which takes several seconds the first time because it pulls `alpine/socat`.
2. During that window the user clicks "Stop deployment" (T-02 panel → `POST .../stages/staging/cancel`). `cancel()` commits the CANCELLED run and stage, then the background `stop()` runs. It runs `docker rm -f app relay`. The app container is removed, and the relay does not exist yet, which `rm -f` ignores (the plan relies on this, step 7), so the exit code is 0. It then runs `docker network rm`. Because the removal succeeded, `stop()` marks every row `STOPPED` with `expires_at = None` and commits.
3. The worker's relay `docker run` finishes: the relay starts on the default bridge, published on `127.0.0.1`. The next command, `docker network connect <net> <relay>`, fails because the network was removed, and `checked()` raises `StagingCommandError`.
4. `StagingCommandError` is not a `PermanentExecutorError`, so `run_staging` goes to its generic `except Exception` branch. It runs `db.rollback()` and re-raises while `attempt < run_max_attempts`. `save()` and its cancel cleanup never run.
5. In `process_next_job` the stage is no longer IN_PROGRESS, so `cancel_obsolete_run` runs. It does no Docker cleanup.
Result: the relay container keeps running and listening on a loopback port. Its row is `STOPPED` with `expires_at = NULL`, so `reap_expired` never selects it. The stage is CANCELLED, which is terminal (`TRANSITIONS[CANCELLED] = {}`, and the panel says "It cannot be started again"). A later `start()` would have removed the containers by their fixed per-venture name, but it can never run for this venture. On the last attempt the same thing happens through `record_failure`: the row is reloaded after the rollback with `expires_at = NULL`, so it removes nothing and also overwrites `STOPPED` with `FAILED`.

Expected behavior:
Cancelling a staging run removes everything the run started on every path, including a step that fails after the cancel's `stop()` has already committed (plan step 11 and test row "Cancel staging: … containers and network removed"). Otherwise a container that is still running keeps a non-null `expires_at`, so the TTL reaper removes it.

Actual behavior:
Only the success path of a step (`save()`) and `PermanentExecutorError` (`record_failure`, which relies on `expires_at`, now cleared) look for a cancellation. Any other exception after a concurrent `stop()` leaves the containers created after `stop()` ran with no owner and no TTL, for good.

Evidence:
`agent-workspace/apps/api/src/agent_workspace_api/staging.py:1673-1677` (diff lines; `except Exception: db.rollback(); if run.attempt < settings.run_max_attempts: raise`): no cancellation check and no container removal.
`agent-workspace/apps/api/src/agent_workspace_api/staging.py:1241-1244`: `stop()` marks rows `STOPPED`/`expires_at=None` as soon as `rm -f` exits 0, even if the worker is still creating containers.
`agent-workspace/apps/api/src/agent_workspace_api/staging.py:1535-1545`: relay `docker run` followed by `network connect`, whose failure raises `StagingCommandError`.
`agent-workspace/apps/api/src/agent_workspace_api/staging.py:1254-1258`: the reaper selects only rows where `expires_at < now`, so rows with `NULL` are never reaped.
`agent-workspace/apps/api/src/agent_workspace_api/worker.py:1854-1856` (diff lines): `cancel_obsolete_run` runs without cleanup.
`agent-workspace/apps/api/src/agent_workspace_api/workflow.py:50` (unchanged): CANCELLED is terminal, so no later `start()` reuses the names.

Required fix:
In `run_staging`'s generic `except Exception` branch, after `db.rollback()`, read `Run.status`. If it is `CANCELLED`, do the same cleanup that `_Flow.save()` does for a cancelled run (`_stop_build`, `_remove_containers`, `_mark_stopped`, commit) before re-raising or ending. The simplest way is to move that block into a `_Flow.cleanup_if_cancelled()` helper and call it from both `save()` and the generic handler. Also apply it in `record_failure`: when the run is cancelled, always call `_remove_containers` instead of relying on `expires_at`. Add a test: cancel commits between the relay `run` and `network connect` (FakeRunner makes `network connect` fail), and assert that `rm -f` is issued after the failure.

Contract guard: spec.md's acceptance criteria are authoritative, not the
findings or the tests. Never fix a finding by swallowing or downgrading an
error the spec requires to propagate, or by adding a fallback the spec
forbids. You may edit tests, but a passing test is not justification --
do not loosen, remove, or invert an assertion or exception check to match new
behavior. If a finding's suggested fix conflicts with an acceptance
criterion, keep the criterion, fix the finding another way, and say so.

Test scope for this dispatch only: you were not given a `/build` task file,
so no task `tests:` list restricts you here. If, and only if, a finding
above (or the prior verification round above) genuinely requires it, you
may add targeted regression tests proving the specific FIR-NN scenario is
fixed -- never tests unrelated to the findings above. This exception is
scoped to this final integration review autofix dispatch only; it does not
change what a normal `/build` task may test.

Directive: Address every finding above. Stage your changes (`git add`) but
do NOT commit -- the orchestrator creates the `fix(integration-review):`
commit after you finish.

---
RESPONSE_PATH: /Users/eladzoarets/.cache/sdlc/sprint-worktrees/sdlc-sprint-ELA-22-10-implement-staging-deployment-and-run-67dc0035/worktree/features/ELA-22-10-implement-staging-deployment-and-run/final-integration-review/autofix-round-1-ef5c29a.md

Write your COMPLETE result for this invocation directly to RESPONSE_PATH using the Write tool, in the exact format your system prompt's Output section specifies. Do not repeat that content in your final message — the orchestrator reads it from RESPONSE_PATH, not from your response.

Your final message to the orchestrator MUST be ONLY this JSON ACK (no more than 512 bytes, no other text):
{"status":"completed","response_path":"/Users/eladzoarets/.cache/sdlc/sprint-worktrees/sdlc-sprint-ELA-22-10-implement-staging-deployment-and-run-67dc0035/worktree/features/ELA-22-10-implement-staging-deployment-and-run/final-integration-review/autofix-round-1-ef5c29a.md"}

If you cannot write the file, return instead:
{"status":"failed","response_path":"/Users/eladzoarets/.cache/sdlc/sprint-worktrees/sdlc-sprint-ELA-22-10-implement-staging-deployment-and-run-67dc0035/worktree/features/ELA-22-10-implement-staging-deployment-and-run/final-integration-review/autofix-round-1-ef5c29a.md","error":"<short reason>"}
