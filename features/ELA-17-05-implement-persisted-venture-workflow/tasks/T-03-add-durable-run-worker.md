---
id: T-03
title: Add the durable run worker and start it with the API
owner: ''
status: done
solution: default
depends_on:
- T-02
complexity: L
complexity_rationale: First durable job loop in the repo (SKIP LOCKED claim, lease
  reclaim, stale-finalize check, retry-until-max) with concurrency and restart tests
  that need multi-session and subprocess fixtures.
files:
- verb: create
  path: agent-workspace/apps/api/src/agent_workspace_api/worker.py
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/settings.py
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/main.py
- verb: verify
  path: agent-workspace/apps/api/src/agent_workspace_api/db.py
- verb: modify
  path: agent-workspace/apps/api/tests/conftest.py
- verb: create
  path: agent-workspace/apps/api/tests/test_worker.py
- verb: modify
  path: agent-workspace/apps/api/tests/test_restart.py
- verb: verify
  path: agent-workspace/apps/api/tests/test_health.py
- verb: modify
  path: agent-workspace/README.md
data_changes:
- kind: setting
  target: WORKER_ENABLED
  environments:
  - dev
  - staging
  - prod
  rollback: set false to stop job execution without a redeploy
- kind: setting
  target: WORKER_POLL_SECONDS
  environments:
  - dev
  - staging
  - prod
  rollback: revert to 1.0
- kind: setting
  target: RUN_LEASE_SECONDS
  environments:
  - dev
  - staging
  - prod
  rollback: revert to 300
- kind: setting
  target: RUN_MAX_ATTEMPTS
  environments:
  - dev
  - staging
  - prod
  rollback: revert to 3
definition_of_done:
- worker.py provides ArtifactDraft, Executor, a deterministic stub_executor, process_next_job
  (claim with FOR UPDATE SKIP LOCKED plus lease, execute outside any transaction,
  finalize with attempt/status check) and run_worker that survives OperationalError
- Executor failures persist only error_code='executor.<Type>' (max 100 chars) and
  the fixed message, requeue below run_max_attempts and fail run and stage on the
  last attempt; logs carry only the type name
- settings.py adds worker_enabled, worker_poll_seconds, run_lease_seconds, run_max_attempts;
  main.py lifespan starts and cancels the worker task when enabled and sets app.state.executor;
  conftest builds the app with worker_enabled=False
- All listed tests pass in test_worker.py and test_restart.py, including the restart-resume
  test where a second server with WORKER_ENABLED=true drives a queued run to awaiting_approval;
  the full suite, ruff and mypy --strict stay green
- README documents the new workflow routes and the WORKER_ENABLED, WORKER_POLL_SECONDS,
  RUN_LEASE_SECONDS and RUN_MAX_ATTEMPTS variables, noting decided_by/actor are untrusted
tests:
- test_worker_moves_gated_stage_to_awaiting_approval
- test_worker_self_approves_non_gated_stage
- test_expired_lease_running_run_is_reclaimed_once
- test_unexpired_lease_running_run_is_not_reclaimed
- test_reclaim_preserves_original_started_at
- test_stale_finalize_discarded_when_attempt_changed
- test_stale_finalize_discarded_when_cancelled_mid_execution
- test_concurrent_claim_only_one_session_wins
- test_claim_order_is_oldest_first
- test_process_next_job_returns_none_when_queue_empty
- test_executor_runs_outside_transaction
- test_run_worker_survives_operational_error
- test_worker_task_not_started_when_disabled
- test_queued_run_completes_after_server_restart
- test_cancel_stage_with_queued_run
- test_list_artifacts_returns_run_linked_artifacts
- test_executor_failure_below_max_requeues_with_error_code
- test_executor_failure_on_final_attempt_fails_run_and_stage
- test_executor_error_text_never_persisted_or_logged
- test_long_exception_type_name_truncated_to_100
- test_successful_retry_after_failure_keeps_single_artifact_set
- test_full_lifecycle_audit_trail
wave: 2
chaos_status: skipped
---

## Scope

Add durable execution: an in-process worker that claims queued (or lease-expired) runs from the `runs` table, runs a pluggable executor (deterministic stub by default) outside any transaction, and finalizes the result atomically with artifacts, stage transition and audit events. Wire it into the API lifespan behind new settings, switch it off in the test `app` fixture, add the restart-resume test and document the routes and settings in the README.

## Approach

Follow plan.md Implementation Steps 6, 7, 8, 11 and 12.

1. `settings.py`: `worker_enabled: bool = True`, `worker_poll_seconds: float = 1.0`, `run_lease_seconds: int = 300`, `run_max_attempts: int = 3`.
2. `worker.py`:
   - `ArtifactDraft` dataclass (kind, title, uri, content), `Executor = Callable[[StageKind, uuid.UUID], list[ArtifactDraft]]`, `stub_executor` returning one `summary` artifact titled after the stage.
   - `process_next_job(session_factory, executor, settings, now=None) -> uuid.UUID | None`: claim transaction selects `status='queued' OR (status='running' AND lease_expires_at < now)` ordered by `created_at, id`, `FOR UPDATE SKIP LOCKED LIMIT 1`; sets running, `attempt += 1`, `started_at` on first claim only, lease; records `run.started`. Execute with no open transaction. Finalize in a new `session_factory.begin()`: lock run, discard if `status != running` or attempt changed. Success inserts artifacts with `run_id`, marks run `succeeded`, moves stage to `awaiting_approval` (gated) or `approved` via `workflow.transition_stage(actor="system")`, records `run.succeeded`. Failure sets `error_code=f"executor.{type(e).__name__}"[:100]`, fixed `error_message`, then requeues (`run.attempt_failed`) or fails run and stage (`run.failed`).
   - `async run_worker(app_state, settings)`: loop `await asyncio.to_thread(process_next_job, ...)`, sleep `worker_poll_seconds` when idle, catch and log only the type name of `OperationalError`.
3. `main.py#create_app`: resolve settings once; set `app.state.executor = stub_executor`; in `lifespan`, when `worker_enabled`, start `asyncio.create_task(run_worker(...))` and cancel/await it before `engine.dispose()`.
4. `conftest.py`: build the `app` fixture with `Settings(database_url=..., worker_enabled=False)`.
5. Tests: create `test_worker.py` driving `process_next_job` by hand, swapping executors for failing/slow/blocking cases and using two sessions for the concurrent-claim and outside-transaction checks. In `test_restart.py` add the restart-resume test using `running_server(database_url, env=...)`: server 1 with `WORKER_ENABLED=false` queues a research run, server 2 with `WORKER_ENABLED=true` finishes it.
6. `README.md`: add the workflow route rows and the four worker environment variables. Run ruff, `mypy --strict` and pytest.

## Acceptance Criteria

- AC1: the worker moves a gated stage to `awaiting_approval` and self-approves a non-gated stage with `actor="system"`.
- AC2: queued runs survive a process restart and are completed by the next process; lease-expired runs are reclaimed once; stale or cancelled results are discarded; artifacts are never duplicated.
- AC3: a cancelled run is never executed; artifacts of a successful run are queryable.
- AC4: executor failures are stored as structured `error_code`/`error_message` with `run.attempt_failed`/`run.failed` events, visible through the runs and events endpoints, and never leak exception text.

## Notes

- Worker defaults to on. `running_server` in `test_health.py` passes `env` through; other health tests that do not set `WORKER_ENABLED` will start an idle worker, which is harmless, but pass `WORKER_ENABLED=false` if it makes them flaky.
- The worker locks run then stage while the API locks stage then run (plan Risks, assumed safe). If tests show a deadlock, align both to stage then run.
- Real executors are out of scope; only the stub ships.
