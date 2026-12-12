<!-- review-start -->

# Final integration review — ELA-22

Status: changes_required

## Findings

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

### FIR-02 — A live deployment cannot be stopped: the stage is APPROVED, which is terminal, so cancel never reaches `stop()`
ID: FIR-02
Severity: non-blocking
Tasks involved: T-01 (worker finalization of staging, cancel hook), T-02 (Stop button visibility)
Files involved: `agent-workspace/apps/api/src/agent_workspace_api/worker.py`, `agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py`, `agent-workspace/apps/web/src/components/run-monitor-panel.tsx`

Scenario:
A deployment passes its smoke check. `smoke()` returns the drafts, and because STAGING is not in `GATED_STAGES`, `process_next_job` moves the stage to APPROVED. The untrusted app now runs, published on loopback, for `staging_container_ttl_seconds` (2 h by default). The user wants to take it down: the panel shows Stop only while `in_progress`, and `POST .../staging/cancel` hits `transition_stage(APPROVED → CANCELLED)`, which `TRANSITIONS[APPROVED] = {}` forbids. That raises before the `stop_staging` background task is added.

Expected behavior:
There is a way to remove a running untrusted deployment before its TTL. The plan's rollback note says running containers are removed "by the TTL reaper or cancel".

Actual behavior:
Only the TTL reaper can remove a live deployment. Cancel works only while the stage is in progress or failed. Turning STAGING_ENABLED off does not remove it either.

Evidence:
`agent-workspace/apps/api/src/agent_workspace_api/worker.py:1886-1887` (diff lines): staging, which is not gated, ends APPROVED.
`agent-workspace/apps/api/src/agent_workspace_api/workflow.py:49` (unchanged): `StageStatus.APPROVED: frozenset()`.
`agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py:624-647` (diff lines): `cancel_stage` runs before `stops_staging` schedules `stop()`.
`agent-workspace/apps/web/src/components/run-monitor-panel.tsx:3987` (diff line): Stop is rendered only for `in_progress`.

Required fix:
Either add a dedicated `POST /ventures/{id}/staging/stop` that calls `staging.stop()` whatever the stage status is (Origin-checked like the other POSTs), and show it in the panel while `staging.expires_at` is set, or document that the TTL is the only way to take down a live deployment.

<!-- review-end -->

Final integration review: status=changes_required; 1 blocking; 1 non-blocking.

## Out-of-bundle reads
- `agent-workspace/apps/api/src/agent_workspace_api/workflow.py` — checked the stage transition table and `cancel_stage`, to see whether a cancelled or approved staging stage can ever run `start()` or `stop()` again.
