<!-- review-start -->

# Final integration review — ELA-17

Status: passed

## Findings

### FIR-01 — Lease-expired reclaim bypasses RUN_MAX_ATTEMPTS, so a run whose finalize or process keeps dying retries forever
ID: FIR-01
Severity: non-blocking
Tasks involved: T-01, T-02, T-03
Files involved: `agent-workspace/apps/api/src/agent_workspace_api/worker.py`, `agent-workspace/apps/api/src/agent_workspace_api/models.py`, `agent-workspace/apps/api/migrations/versions/0002_workflow_engine.py`, `agent-workspace/apps/api/src/agent_workspace_api/workflow.py`

Scenario:
1. A stage run is claimed (phase 1 sets `status=running`, `attempt += 1` and a 300 s lease, then commits).
2. The attempt never reaches a committed finalize. Two ways this happens: (a) the process crashes or is restarted while the executor runs, which is the restart-resume path AC2 targets; (b) the finalize transaction raises. For example, an executor returns two `ArtifactDraft`s with the same `kind`, so T-01's `uq_artifacts_run_id_kind` fails at commit. Any other DB error in phase 2 does the same. `run_worker` catches the exception and logs it, and the run stays `running` with its lease set.
3. After the lease expires, phase 1 reclaims the run as "lease-expired" and runs `attempt += 1` again. It does not compare `attempt` with `settings.run_max_attempts`, and it records no `run.attempt_failed` event for the lost attempt.
4. Steps 2–3 repeat with no limit. The executor runs every 300 s, `attempt` climbs past 3, and the run never reaches `failed`. While the run is active, T-02's `start_run` returns `409 run.already_active` and the stage stays `in_progress`.

Expected behavior:
`RUN_MAX_ATTEMPTS` is documented as "executor attempts before a run fails" (plan §Rollback / Config notes). A run whose attempts never finalize should reach `run.failed` / stage `failed` once that many attempts are used, the same as a run whose executor raises. AC2 requires retries without duplicate side effects, so retries need a limit.

Actual behavior:
Only the in-process exception path (phase 2, `error_code` set) checks `run.attempt < settings.run_max_attempts`. The reclaim path has no limit, so a run that keeps failing loops forever. Each loop runs the executor again (and any external side effect it has) and leaves no audit record of the lost attempts. The only way out is a manual operator `PATCH` to `failed` (or a terminal `cancel`), after which phase 1's `cancel_obsolete_run` removes the run.

Evidence:
`agent-workspace/apps/api/src/agent_workspace_api/worker.py:910-913` (diff L910-913) — `claimable` includes `RUNNING AND lease_expires_at < now` with no attempt filter.
`agent-workspace/apps/api/src/agent_workspace_api/worker.py:929-932` (diff L929-932) — reclaim does `run.attempt += 1` and sets a new lease without checking the attempt limit.
`agent-workspace/apps/api/src/agent_workspace_api/worker.py:975` (diff L975) — `run_max_attempts` is checked only in the executor-exception branch.
`agent-workspace/apps/api/src/agent_workspace_api/models.py:397` (diff L397) — the `UniqueConstraint("run_id", "kind")` added in T-01 turns a repeated draft kind into a finalize-time IntegrityError instead of a recorded attempt failure.
`agent-workspace/apps/api/tests/test_worker.py:124` — `test_expired_lease_running_run_is_reclaimed_once` covers one reclaim only. No test covers reclaiming at or above `run_max_attempts`.

Required fix:
In the phase-1 claim, when a lease-expired run already has `run.attempt >= settings.run_max_attempts`, do not execute it again. Finalize it in the claim transaction instead: set `status=failed`, `error_code="run.lease_expired"`, record `run.failed`, and call `transition_stage(..., StageStatus.FAILED, WORKER_ACTOR, run=run)`. Below the limit, record `run.attempt_failed` for the reclaimed attempt. Add a test that seeds a `running` run with `attempt=run_max_attempts` and an expired lease, then asserts that the run and the stage both end `failed` and the executor is not called.

### FIR-02 — Event-feed cursor can skip audit events written by concurrent API and worker transactions
ID: FIR-02
Severity: non-blocking
Tasks involved: T-02, T-03
Files involved: `agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py`, `agent-workspace/apps/api/src/agent_workspace_api/worker.py`, `agent-workspace/apps/api/src/agent_workspace_api/models.py`

Scenario:
1. Two transactions on the same venture write audit events at the same time. For example, the worker's finalize transaction for the `research` stage and an API command on another stage, or two API commands on different stages.
2. Transaction A inserts an event and takes identity value `sequence=10`. Transaction B then takes `sequence=11` and commits first.
3. A client pages `GET /ventures/{id}/events`. The page ends at `sequence=11`, so it gets `next_cursor = base64(11)`.
4. Transaction A commits. Its event has `sequence=10`, which is below the cursor, so the next page (`sequence > 11`) never returns it.

Expected behavior:
AC4 requires audit events to be queryable. A client that follows `next_cursor` should eventually see every committed event for the venture.

Actual behavior:
Identity values are assigned at insert time, not at commit time. The keyset cursor treats `sequence` as commit-ordered, so an event that commits after a later-numbered one can be skipped for good. Since T-03, the worker writes events in its own transactions at the same time as T-02's API commands, which makes this ordering possible in normal use.

Evidence:
`agent-workspace/apps/api/src/agent_workspace_api/models.py:448` (diff L448) — `sequence` is `BigInteger, Identity()`, assigned at insert.
`agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py:696-709` (diff L696-709) — the cursor is `AuditEvent.sequence > decode_cursor(cursor)` and `next_cursor` is the last returned `sequence`.
`agent-workspace/apps/api/src/agent_workspace_api/worker.py:934, 984-986` (diff L934, L984-986) — the worker records events in its own claim and finalize transactions, separate from the API's request transactions.

Required fix:
Pick the cheapest option. (a) Document that the feed is a point-in-time history, not a gapless tail. (b) Exclude events newer than a short settle window (for example `created_at < now() - interval '…'`) from the last page. (c) Take a per-venture advisory lock (or lock the venture row) in `record_event` so that sequence order matches commit order within a venture. Option (c) is the smallest exact fix, and every writer already holds a stage lock, so it adds little contention.

<!-- review-end -->

Final integration review: status=passed; 0 blocking; 2 non-blocking.
