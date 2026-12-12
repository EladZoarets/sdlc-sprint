<!-- review-start -->

# Final integration review — ELA-21

Status: changes_required

## Findings

### FIR-01 — A lease-exhausted SDLC run ends with no merge check, no session stop and no execution state
ID: FIR-01
Severity: blocking
Tasks involved: T-01, T-03, T-04
Files involved: `agent-workspace/apps/api/src/agent_workspace_api/worker.py`, `agent-workspace/apps/api/src/agent_workspace_api/sdlc.py`, `agent-workspace/README.md`

Scenario:
An `sdlc_run` run is on its last attempt (`run.attempt == run_max_attempts`). Attempts go up when a step raises a transient error, such as a `gh`/`git` failure or timeout (T-03 re-raises to the worker while `attempt < run_max_attempts`), and on every lease-expired reclaim. While a step is in flight (provisioning, a launch, or the `check_merges` loop of up to N+2 `gh` calls at 60 s each), the API process dies or is force-stopped. A build session started earlier is still running detached and holds `execution.lock`. After the restart, the worker claims the run because its lease expired. `attempt >= run_max_attempts`, so the worker calls `fail_exhausted_run` and returns without invoking the executor.

Expected behavior:
The README (T-04, "Guards") says: "Every way a run can end, including a failure, a timeout and a cancel, checks GitHub for merged pull requests and moved `main` branches." The spec also promises that a run that is no longer polled does not leave its session running without a time limit (`run_sdlc` enforces this for the disabled path). A terminal SDLC run should:
- check for merges and store `merge_check`;
- stop a live session group;
- move the execution row to `failed` with a `resume_phase` and an error code.

Actual behavior:
The run and stage become `failed` through the generic worker path (T-01), which knows nothing about SDLC. `run_sdlc`/`record_failure` (T-03) never runs, so:
- no merge check happens, and a merge made by the session is never reported as `sdlc.unexpected_merge`;
- the live session is never terminated and is never polled again, so `SDLC_TIMEOUT_SECONDS` is no longer enforced and only the budget cap applies;
- `GET /sdlc-execution` keeps reporting the non-terminal phase (e.g. `planning`) with `error_code: null` while the stage is `failed`.
T-03's "after the last attempt the run ends here, not there" handling only covers exceptions raised inside the executor. It does not cover the worker's own exhaustion branch.

Evidence:
`agent-workspace/apps/api/src/agent_workspace_api/worker.py:132` — `if run.attempt >= settings.run_max_attempts: fail_exhausted_run(session, stage, run); return run_id`. This happens before the executor is called, for every stage kind including `sdlc_run`.
`agent-workspace/apps/api/src/agent_workspace_api/worker.py:80` — `fail_exhausted_run` only sets run/stage status and audit events.
`agent-workspace/apps/api/src/agent_workspace_api/sdlc.py:650` — the final-attempt `record_failure` (merge check plus terminal phase) exists only on the in-executor exception path.
`agent-workspace/apps/api/src/agent_workspace_api/sdlc.py:191` — `record_failure` is the only place that sets `resume_phase`, a terminal phase and `merge_check` for a failed run.
No test covers a lease-expired `sdlc_run` claim at max attempts (`apps/api/tests/test_sdlc.py`, `apps/api/tests/test_worker.py`).

Required fix:
Give the worker's exhaustion branch the same SDLC terminal handling as the cancel path. After `fail_exhausted_run` commits for a `StageKind.SDLC_RUN` run, call a terminal hook equivalent to `stop_sdlc_execution`:
- terminate the group if `is_alive(execution.lock)`;
- run `check_merges`;
- set the phase to `failed` with `resume_phase`, `error_code=run.lease_expired`, or `sdlc.unexpected_merge`/`sdlc.merge_unverified` when the check says so.
Alternatively, do not exhaust SDLC runs in the worker and let `run_sdlc` end them through `record_failure`. Add a test: a lease-expired `sdlc_run` claimed at `run_max_attempts` with a moved `main` ends with `sdlc.unexpected_merge` on the execution, and a held lock gets terminated.

### FIR-02 — The timeout and cancel stop paths check for merges right after SIGTERM and never confirm the group exited
ID: FIR-02
Severity: non-blocking
Tasks involved: T-02, T-03, T-04
Files involved: `agent-workspace/apps/api/src/agent_workspace_api/sdlc.py`, `agent-workspace/apps/api/src/agent_workspace_api/sdlc_runtime.py`, `agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py`

Scenario:
A build session exceeds `SDLC_TIMEOUT_SECONDS`, or the stage is cancelled. `poll()` and `stop_sdlc_execution` call `terminate(group)`, which sends only `SIGTERM`, and then immediately run the merge check. The session, or a `git push`/`gh` child in its group, is still shutting down, or it handles or ignores `SIGTERM`. It pushes to `main` or merges after the check has already run. The run is now terminal, so the check never runs again. The `-iXPOST`-style shim covers `gh`, but `git push origin HEAD:main` does not match the `Bash(git push * main:*)` deny rule and relies on this after-the-fact check (plan assumption A-01).
A retry after a timeout has a second problem. `resume_for` does not reset `process_started_at`, so while the old group still holds the lock, `step()` → `poll()` times out again at once. It sends another `SIGTERM` and fails the new run without ever relaunching.

Expected behavior:
The "final check on every terminal outcome" runs after the session group has actually exited, so its result covers everything the session did. Stopping escalates (`SIGKILL` after a grace period) when `SIGTERM` is not enough.

Actual behavior:
The merge check races the dying session. There is no escalation, so a group that ignores `SIGTERM` keeps the lock, and every later claim, retry or cancel sees it as alive without stopping it.

Evidence:
`agent-workspace/apps/api/src/agent_workspace_api/sdlc.py:306` — `terminate(...)` followed by `raise PermanentExecutorError("sdlc.timeout", ...)`, which immediately runs `record_failure` → `check_merges` (`sdlc.py:191`).
`agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py:143` — `terminate(group)` then `check_for_merge(...)` on the next line, with no wait on `is_alive`.
`agent-workspace/apps/api/src/agent_workspace_api/sdlc_runtime.py` `terminate` — `os.killpg(process_group_id, signal.SIGTERM)` only.
`agent-workspace/apps/api/src/agent_workspace_api/sdlc.py:180` (`resume_for`) — resets `launch_count` and the errors but not `process_started_at`.

Required fix:
After `terminate`, keep the run pending (`ExecutorPending`) until `is_alive(lock)` is false. Send `SIGKILL` to the group after a grace period. Only then run the final `check_merges` and record the terminal state. For cancel, do the same wait or escalation in `stop_sdlc_execution` before `check_for_merge`. Clear or refresh `process_started_at` in `resume_for` once the group is confirmed dead.

### FIR-03 — A crash between spawn and the second commit leaves a session the API can never stop
ID: FIR-03
Severity: non-blocking
Tasks involved: T-02, T-03, T-04
Files involved: `agent-workspace/apps/api/src/agent_workspace_api/sdlc.py`, `agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py`

Scenario:
`launch()` commits `process_group_id=None` and then calls `spawn_detached`. The API dies after `Popen` returns but before the second commit. The session runs and holds the lock, but the row has no group id. Every stop path then skips termination:
- the timeout in `poll()`;
- the disabled-flag path in `run_sdlc`;
- cancel in `stop_sdlc_execution`.
All three require `process_group_id is not None`. The run fails with `sdlc.timeout` (or is cancelled) while the session keeps running with no time limit.

Expected behavior:
A session whose lock is held can always be stopped. The lock holder, not a DB field written after the spawn, should identify the group.

Actual behavior:
The live session is left running. `link()` and `review()` also read `process_group_id is None` as "the last launch never started" and would launch a second session if the lock were not checked first. Today `step()` checks `is_alive` first, so they do not, but the invariant is fragile.

Evidence:
`agent-workspace/apps/api/src/agent_workspace_api/sdlc.py:563` — the first commit with `process_group_id = None`. `sdlc.py:564` — the spawn. `sdlc.py:571` — the second commit.
`agent-workspace/apps/api/src/agent_workspace_api/sdlc.py:305` — `if self.row.process_group_id is not None: terminate(...)`.
`agent-workspace/apps/api/src/agent_workspace_api/sdlc.py:638` — the same guard on the disabled path.
`agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py:142` — the same guard on cancel.

Required fix:
Have `spawn_detached` write the group id into the lock file (or a sibling file) before it returns, while the lock is held. Have the stop paths read the group id from there whenever `is_alive(lock)` is true and the row has none.

## Escape hatches

```json
[
  {
    "status": "needs_targeted_investigation",
    "investigations": [
      {
        "id": "IR-Q01",
        "question": "During /dev-sdlc:plan --auto, /dev-sdlc:run --no-merge or /dev-sdlc:review, does dev-sdlc 5.4.0 push to, or merge a pull request into, the main branch of the configured sprint repository (for example via push_plan.py or sprint_merge.py)? If it does, check_merges' sprint base_shas comparison turns every real run into sdlc.unexpected_merge, or the gh shim refuses the merge and the session fails.",
        "files": ["dev-sdlc/scripts/gitops/push_plan.py", "dev-sdlc/scripts/run/sprint_merge.py", "agent-workspace/apps/api/src/agent_workspace_api/sdlc.py"],
        "symbols": ["gh", "sprint_merge", "check_merges", "base_shas"],
        "reason": "The adapter treats any move of <slug>-sprint main after provisioning as a merge (sdlc.py check_merges, test_detected_merge_fails_the_run[sprint_main]), and plan assumption A-01 records that sprint_merge.py invokes gh. The plugin source is outside the service repo and the bundle, so whether the plugin legitimately advances sprint main under --no-merge cannot be answered here."
      }
    ]
  }
]
```

<!-- review-end -->

Final integration review: status=changes_required; 1 blocking; 2 non-blocking.

## Out-of-bundle reads
- `agent-workspace/apps/api/src/agent_workspace_api/worker.py` — checked that the unchanged lease-exhaustion branch (`fail_exhausted_run`) ends sdlc_run runs without calling the executor.
