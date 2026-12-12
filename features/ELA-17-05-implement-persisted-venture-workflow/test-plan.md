---
qa_input_hash: 4dc241b46ef3b404078b9744cd84350af928b58817436c37fdb68b7125c46446
---
# Test Plan — ELA-17 Persisted Venture Workflow Engine

All skeletons are pytest tests against real Postgres under `agent-workspace/apps/api/tests/`. The API `app` fixture runs with `worker_enabled=False`, and tests drive `worker.process_next_job` by hand, swapping `app.state.executor` where a failing or slow executor is needed. Target files follow plan §Files to Change: `test_workflow_api.py`, `test_worker.py`, `test_ventures_api.py`, `test_restart.py`, `test_migrations.py` and `test_persistence.py`.

## AC#1 — Stage transitions follow configured gates and are persisted

- **test_start_research_queues_run_and_moves_stage_in_progress** (pending) — Starting `research` on a new venture creates a queued run and persists the stage transition. File: test_workflow_api.py.
  - ac: 1
  - sut: workflow.start_run
  - behavior: POST `/ventures/{id}/stages/research/runs` returns 202 with a `queued` run, the stage reads back as `in_progress`, and `run.queued` and `stage.transitioned` audit events are stored.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py#router

- **test_transition_table_allows_only_configured_edges** (pending) — Parametrized over every `(from, to)` pair of `StageStatus`. Each allowed edge in `TRANSITIONS` succeeds and every other edge is refused. File: test_workflow_api.py.
  - ac: 1
  - sut: workflow.transition_stage, workflow.TRANSITIONS
  - behavior: Moves listed in `TRANSITIONS` persist the new status and a `stage.transitioned` event; all other moves raise 409 `stage.invalid_transition` and leave the stage unchanged.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/workflow.py#transition_stage

- **test_approved_and_cancelled_are_terminal** (pending) — No transition out of `approved` or `cancelled` is accepted. File: test_workflow_api.py.
  - ac: 1
  - sut: workflow.transition_stage
  - behavior: Any transition attempted from `approved` or `cancelled` returns 409 `stage.invalid_transition` with `details.from` set to the terminal status.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/workflow.py#transition_stage

- **test_same_status_transition_is_noop_without_event** (pending) — Moving a stage to the status it already has keeps today's idempotent PATCH behaviour. File: test_ventures_api.py.
  - ac: 1
  - sut: workflow.transition_stage
  - behavior: Moving a stage to its current status returns the stage unchanged, and no new `stage.transitioned` event is stored.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/workflow.py#transition_stage

- **test_patch_invalid_edge_returns_409_with_from_to_details** (pending) — PATCH `pending` → `awaiting_approval` is refused. File: test_ventures_api.py.
  - ac: 1
  - sut: update_stage_status
  - behavior: The PATCH returns 409 `stage.invalid_transition` with `details == {from: "pending", to: "awaiting_approval"}` in the error envelope, and the stage status does not change.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/routes/ventures.py#update_stage_status

- **test_patch_valid_edge_persists_and_records_event** (pending) — A permitted manual override (for example `pending` → `cancelled`) still works through PATCH. File: test_ventures_api.py.
  - ac: 1
  - sut: update_stage_status
  - behavior: A valid PATCH returns 200, the new status is persisted, and a `stage.transitioned` event with `actor="api"` is stored.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/routes/ventures.py#update_stage_status

- **test_patch_never_creates_run** (pending) — PATCH to `in_progress` is a manual override with no job (from plan §Risks). File: test_ventures_api.py.
  - ac: 1
  - sut: update_stage_status
  - behavior: After a PATCH moves an eligible stage to `in_progress`, the `runs` table has no row for that stage.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/routes/ventures.py#update_stage_status

- **test_worker_moves_gated_stage_to_awaiting_approval** (pending) — The worker processes a queued `research` run with the stub executor. File: test_worker.py.
  - ac: 1
  - sut: worker.process_next_job, worker.stub_executor
  - behavior: The run ends `succeeded` with `attempt == 1`, one artifact linked by `run_id` is stored, and the gated stage moves to `awaiting_approval` instead of `approved`.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/worker.py#process_next_job

- **test_worker_self_approves_non_gated_stage** (pending) — A non-gated stage (`sdlc_run`) succeeds after all its predecessors are approved. File: test_worker.py.
  - ac: 1
  - sut: worker.process_next_job, workflow.GATED_STAGES
  - behavior: The stage moves straight to `approved`, a `stage.transitioned` event has `actor="system"`, and no `Approval` row exists.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/worker.py#process_next_job

- **test_gated_stages_constant_matches_research_prd_architecture** (pending) — Pins the gate configuration that the tests import. File: test_workflow_api.py.
  - ac: 1
  - sut: workflow.GATED_STAGES
  - behavior: `GATED_STAGES` contains exactly `research`, `prd` and `architecture`, and each of these needs an explicit approval to reach `approved`.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/workflow.py#GATED_STAGES

- **test_gated_stage_cannot_reach_approved_without_approval_flag** (pending) — Calling `transition_stage` to `approved` on a gated stage without the approval path is refused (from plan §Implementation Steps 3). File: test_workflow_api.py.
  - ac: 1
  - sut: workflow.transition_stage
  - behavior: Moving a gated stage from `in_progress` to `approved` without the approval flag is refused, and the stage stays `in_progress`.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/workflow.py#transition_stage

- **test_migration_0002_models_match_and_round_trip** (pending) — Schema drift check and upgrade/downgrade round trip for 0002. File: test_migrations.py.
  - ac: 1
  - sut: upgrade, downgrade
  - behavior: `test_models_match_migrations` reports no diff (including the `attempt` server default, the JSONB `details` column and the identity `sequence`), `TABLES` includes `audit_events`, and downgrading to 0001 then upgrading again keeps existing venture data.
  - entry_point: agent-workspace/apps/api/migrations/versions/0002_workflow_engine.py#upgrade

- **test_migration_0002_creates_named_constraints_and_indexes** (pending) — Constraint and index names follow `NAMING_CONVENTION`. File: test_migrations.py.
  - ac: 1
  - sut: upgrade
  - behavior: After upgrade, `uq_runs_stage_id_idempotency_key`, `uq_runs_stage_id_active`, `uq_artifacts_run_id_kind` and `ix_audit_events_venture_id_sequence` exist with the expected names.
  - entry_point: agent-workspace/apps/api/migrations/versions/0002_workflow_engine.py#upgrade

- **test_persistence_new_columns_required_enums_and_cascades** (pending) — Extends the persistence tests to the new columns and the new table. File: test_persistence.py.
  - ac: 1
  - sut: Run, Artifact, AuditEvent
  - behavior: `audit_events.event_type` rejects values outside `AuditEventType`, `runs.attempt` defaults to 0, and deleting a venture cascades to its audit events, runs and run-linked artifacts.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/models.py#AuditEvent

## AC#2 — Runs resume after process restart and retry without duplicate side effects

- **test_start_with_same_idempotency_key_replays_same_run** (pending) — The same start request is sent twice with one `Idempotency-Key`. File: test_workflow_api.py.
  - ac: 2
  - sut: workflow.start_run
  - behavior: The first call returns 202 and the second returns 200 with the same run id. Exactly one run row and one `run.queued` event exist.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py#router

- **test_idempotency_key_replay_after_completion_does_not_requeue** (pending) — The key is replayed after the run has already succeeded (from plan §Implementation Steps 3: key match is checked first).
  - ac: 2
  - sut: workflow.start_run
  - behavior: Replaying the key after the run finished returns the original succeeded run with status 200. No new run is created, and the stage status does not change.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/workflow.py#start_run

- **test_idempotency_key_over_200_chars_returns_422** (pending) — Header length validation. File: test_workflow_api.py.
  - ac: 2
  - sut: workflow.start_run
  - behavior: A start request with an `Idempotency-Key` longer than 200 characters returns 422, and no run is created.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py#router

- **test_second_start_without_key_while_active_returns_409** (pending) — A second keyless start while a run is queued or running. File: test_workflow_api.py.
  - ac: 2
  - sut: workflow.start_run
  - behavior: The second call returns 409 (`run.already_active`, or the transition refusal because the stage is `in_progress`), and exactly one run exists for the stage.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/workflow.py#start_run

- **test_partial_unique_index_allows_one_active_run_per_stage** (pending) — A DB-level guard with a direct insert, bypassing the API (from plan §Risks, three-layer guard). File: test_persistence.py.
  - ac: 2
  - sut: Run
  - behavior: Inserting a second `queued` or `running` run for the same stage raises an integrity error on `uq_runs_stage_id_active`; a `succeeded` run plus a `queued` run for the same stage is accepted.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/models.py#Run

- **test_artifact_unique_per_run_and_kind** (pending) — DB-level guard on artifacts. File: test_persistence.py.
  - ac: 2
  - sut: Artifact
  - behavior: A second artifact with the same `(run_id, kind)` is rejected by `uq_artifacts_run_id_kind`; artifacts with a null `run_id` are not constrained.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/models.py#Artifact

- **test_expired_lease_running_run_is_reclaimed_once** (pending) — Simulates a crash with a `running` run whose `lease_expires_at` is in the past. File: test_worker.py.
  - ac: 2
  - sut: worker.process_next_job
  - behavior: The next `process_next_job` with an injected `now` reclaims the run, increments `attempt`, finishes it, and leaves exactly one artifact set for the run.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/worker.py#process_next_job

- **test_unexpired_lease_running_run_is_not_reclaimed** (pending) — Lease boundary: a `running` run whose lease has not yet expired (from plan §Risks, lease double-run).
  - ac: 2
  - sut: worker.process_next_job
  - behavior: `process_next_job` returns None and the run's `attempt` and `lease_expires_at` are unchanged.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/worker.py#process_next_job

- **test_reclaim_preserves_original_started_at** (pending) — `started_at` is set on the first claim only (from plan §Implementation Steps 6).
  - ac: 2
  - sut: worker.process_next_job
  - behavior: After a lease-expired reclaim, the run's `started_at` still equals the value set by the first claim.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/worker.py#process_next_job

- **test_stale_finalize_discarded_when_attempt_changed** (pending) — The run's `attempt` is bumped by another claimer while the executor is running (from plan §Risks).
  - ac: 2
  - sut: worker.process_next_job
  - behavior: The first worker's result is discarded at finalize. It writes no artifacts and does not change the run or stage status.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/worker.py#process_next_job

- **test_stale_finalize_discarded_when_cancelled_mid_execution** (pending) — The stage is cancelled through the API while the executor is running (from plan §Risks, consumer ordering).
  - ac: 2
  - sut: worker.process_next_job, workflow.cancel_stage
  - behavior: Finalize sees the run is no longer `running` and discards the result. No artifacts are written, the run stays `cancelled`, and the stage stays `cancelled` rather than moving to `awaiting_approval`.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/worker.py#process_next_job

- **test_concurrent_claim_only_one_session_wins** (pending) — Two sessions claim at the same time against a single queued run. File: test_worker.py.
  - ac: 2
  - sut: worker.process_next_job
  - behavior: With `FOR UPDATE SKIP LOCKED`, exactly one claimer gets the run id and the other returns None; the run's `attempt` is 1.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/worker.py#process_next_job

- **test_claim_order_is_oldest_first** (pending) — Several queued runs across stages and ventures.
  - ac: 2
  - sut: worker.process_next_job
  - behavior: Runs are claimed in `created_at, id` order.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/worker.py#process_next_job

- **test_process_next_job_returns_none_when_queue_empty** (pending) — Idle path.
  - ac: 2
  - sut: worker.process_next_job
  - behavior: With no queued or lease-expired runs, `process_next_job` returns None and writes nothing.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/worker.py#process_next_job

- **test_executor_runs_outside_transaction** (pending) — The executor is called with no open DB transaction holding the run lock (from plan §Sequence Diagram).
  - ac: 2
  - sut: worker.process_next_job
  - behavior: While a test executor is running, another session can read and lock the run row without blocking, which shows the claim transaction committed before execution.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/worker.py#process_next_job

- **test_queued_run_completes_after_server_restart** (pending) — Server 1 (worker off) queues a `research` run and stops; server 2 starts with `WORKER_ENABLED=true`. File: test_restart.py, using `running_server(database_url, env=...)`.
  - ac: 2
  - sut: create_app, worker.run_worker
  - behavior: After server 2 starts, the run reaches `succeeded` and the stage reaches `awaiting_approval` without any new client request.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/main.py#create_app

- **test_restart_fixture_uses_gating_compatible_setup** (pending) — The existing restart test's `prd` in-progress setup is changed so it no longer violates gating. File: test_restart.py.
  - ac: 2
  - sut: update_stage_status
  - behavior: The restart test approves `research` before moving `prd` to `in_progress`, and the persisted state survives the restart.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/routes/ventures.py#update_stage_status

- **test_run_worker_survives_operational_error** (pending) — A DB `OperationalError` during a poll does not kill the worker loop.
  - ac: 2
  - sut: worker.run_worker
  - behavior: After `process_next_job` raises `OperationalError` once, the loop logs only the type name and processes the next queued run.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/worker.py#run_worker

- **test_worker_task_not_started_when_disabled** (pending) — The `app` fixture with `worker_enabled=False` leaves queued runs alone.
  - ac: 2
  - sut: create_app
  - behavior: With `worker_enabled=False`, a queued run is still `queued` after the app has started and the poll interval has passed.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/main.py#create_app

## AC#3 — API supports approve, reject, cancel and status queries; prevents unapproved advancement

- **test_start_prd_before_research_approved_returns_409** (pending) — Predecessor gate on start. File: test_workflow_api.py.
  - ac: 3
  - sut: workflow.ensure_predecessors_approved
  - behavior: Starting `prd` while `research` is not `approved` returns 409 `stage.prerequisite_not_approved` with `details.blocking == ["research"]`, and no run, status change or audit event is persisted.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/workflow.py#ensure_predecessors_approved

- **test_blocking_lists_all_unapproved_predecessors_in_pipeline_order** (pending) — A later stage is started with several unapproved predecessors.
  - ac: 3
  - sut: workflow.ensure_predecessors_approved
  - behavior: `details.blocking` lists every earlier stage that is not `approved`, in `StageKind` order.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/workflow.py#ensure_predecessors_approved

- **test_awaiting_approval_predecessor_still_blocks** (pending) — A predecessor in `awaiting_approval` (succeeded but not yet approved) still blocks (from plan §Risks: approval does not auto-advance).
  - ac: 3
  - sut: workflow.ensure_predecessors_approved
  - behavior: Starting `prd` while `research` is `awaiting_approval` returns 409 `stage.prerequisite_not_approved`.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/workflow.py#ensure_predecessors_approved

- **test_cancelled_predecessor_permanently_blocks_successor** (pending) — Cancel is terminal (from plan §Risks).
  - ac: 3
  - sut: workflow.ensure_predecessors_approved
  - behavior: After `research` is cancelled, starting `prd` returns 409 `stage.prerequisite_not_approved` with `research` in `details.blocking`.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/workflow.py#ensure_predecessors_approved

- **test_patch_prd_in_progress_while_research_pending_returns_409** (pending) — PATCH obeys the same predecessor gate. File: test_ventures_api.py.
  - ac: 3
  - sut: update_stage_status
  - behavior: PATCH `prd` → `in_progress` while `research` is `pending` returns 409 `stage.prerequisite_not_approved`.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/routes/ventures.py#update_stage_status

- **test_patch_gate_decision_statuses_still_return_422** (pending) — PATCH to `approved` or `rejected` keeps the existing refusal, and that check runs before the lock and transition checks. File: test_ventures_api.py.
  - ac: 3
  - sut: update_stage_status
  - behavior: PATCH to `approved` or `rejected` returns 422 `stage.gate_decision_not_allowed` whatever the current status.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/routes/ventures.py#update_stage_status

- **test_approve_awaiting_stage_records_approval** (pending) — Approve happy path. File: test_workflow_api.py.
  - ac: 3
  - sut: workflow.record_decision
  - behavior: POST `.../approve` with `decided_by` returns 200 `StageOut` with status `approved`; an `Approval` row and an `approval.recorded` event are stored.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/workflow.py#record_decision

- **test_approve_does_not_auto_start_next_stage** (pending) — Approval only changes the approved stage (from plan §Risks).
  - ac: 3
  - sut: workflow.record_decision
  - behavior: After `research` is approved, `prd` is still `pending` and has no run until the client calls start.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/workflow.py#record_decision

- **test_reject_awaiting_stage_moves_to_rejected** (pending) — Reject happy path.
  - ac: 3
  - sut: workflow.record_decision
  - behavior: POST `.../reject` returns 200 with status `rejected`, stores an `Approval` row with the decision and comment, and records `approval.recorded`.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/workflow.py#record_decision

- **test_approve_or_reject_when_not_awaiting_returns_409** (pending) — Parametrized over `pending`, `in_progress`, `approved`, `rejected`, `failed` and `cancelled`.
  - ac: 3
  - sut: workflow.record_decision
  - behavior: Approve or reject on a stage that is not `awaiting_approval` returns 409 `stage.not_awaiting_approval`, and no `Approval` row is written.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/workflow.py#record_decision

- **test_decision_body_validation** (pending) — A missing or empty `decided_by`, or a `decided_by` longer than 200 characters, is rejected.
  - ac: 3
  - sut: StageDecision
  - behavior: Approve with an invalid `decided_by` returns 422, and the stage status does not change.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/schemas.py#StageDecision

- **test_reject_then_restart_creates_new_run** (pending) — Rework path after rejection.
  - ac: 3
  - sut: workflow.start_run
  - behavior: After a reject, start returns 202 with a new run (a different id from the first run) and the stage moves back to `in_progress`.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/workflow.py#start_run

- **test_restart_failed_stage_creates_new_run** (pending) — A `failed` stage can be retried through start.
  - ac: 3
  - sut: workflow.start_run
  - behavior: Starting a `failed` stage returns 202 with a new queued run, and the stage is `in_progress`.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/workflow.py#start_run

- **test_start_on_approved_or_cancelled_stage_returns_409** (pending) — Terminal stages cannot be started.
  - ac: 3
  - sut: workflow.start_run
  - behavior: Starting a stage that is `approved` or `cancelled` returns 409, and no run is created.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/workflow.py#start_run

- **test_cancel_stage_with_queued_run** (pending) — Cancel happy path. The worker never executes the cancelled run.
  - ac: 3
  - sut: workflow.cancel_stage
  - behavior: POST `.../cancel` returns 200 with the stage `cancelled`; the run is `cancelled` with a `run.cancelled` event; a later `process_next_job` returns None and does not call the executor.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/workflow.py#cancel_stage

- **test_cancel_already_cancelled_is_noop** (pending) — A second cancel call.
  - ac: 3
  - sut: workflow.cancel_stage
  - behavior: The second cancel returns 200 with the stage still `cancelled`, and no extra audit event is stored.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/workflow.py#cancel_stage

- **test_cancel_approved_stage_returns_409** (pending) — An approved stage cannot be cancelled.
  - ac: 3
  - sut: workflow.cancel_stage
  - behavior: Cancel on an `approved` stage returns 409 `stage.invalid_transition`, and the stage stays `approved`.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/workflow.py#cancel_stage

- **test_cancel_pending_stage_without_run** (pending) — Cancel when no run exists.
  - ac: 3
  - sut: workflow.cancel_stage
  - behavior: Cancel on a `pending` stage with no run returns 200 with the stage `cancelled`, and no run row is created or changed.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/workflow.py#cancel_stage

- **test_list_runs_returns_newest_attempt_first_with_errors** (pending) — Status query for runs.
  - ac: 3
  - sut: RunOut
  - behavior: GET `.../runs` returns every run for the stage, newest first, including `status`, `attempt`, `error_code` and `error_message`.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py#router

- **test_list_artifacts_returns_run_linked_artifacts** (pending) — Status query for artifacts.
  - ac: 3
  - sut: ArtifactOut
  - behavior: GET `.../artifacts` after a successful run returns the stub `summary` artifact with its `run_id`.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py#router

- **test_workflow_routes_return_404_for_unknown_venture_or_stage** (pending) — Parametrized over start, approve, reject, cancel, runs, artifacts and events.
  - ac: 3
  - sut: workflow.lock_stage
  - behavior: An unknown venture id or invalid stage kind returns the existing 404 error codes, and nothing is written.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/workflow.py#lock_stage

## AC#4 — Structured errors and audit events are queryable and tested

- **test_executor_failure_below_max_requeues_with_error_code** (pending) — The executor raises on attempt 1 with `run_max_attempts=3`. File: test_worker.py.
  - ac: 4
  - sut: worker.process_next_job
  - behavior: The run goes back to `queued` with `error_code="executor.<ExceptionType>"`, `error_message="The stage executor failed."`, and a `run.attempt_failed` event; the stage stays `in_progress`.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/worker.py#process_next_job

- **test_executor_failure_on_final_attempt_fails_run_and_stage** (pending) — The executor raises on every attempt until `run_max_attempts` is reached.
  - ac: 4
  - sut: worker.process_next_job
  - behavior: After the final attempt, the run and the stage are both `failed`, and a `run.failed` event with `error_code` is stored. The failure is visible in GET `.../runs` and GET `/ventures/{id}/events`.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/worker.py#process_next_job

- **test_executor_error_text_never_persisted_or_logged** (pending) — The executor raises an exception whose message contains a secret-like string (from plan §Verified Implementation Evidence, `errors.py`).
  - ac: 4
  - sut: worker.process_next_job
  - behavior: The secret string does not appear in `runs.error_message`, in audit event `details`, in the API responses, or in the captured logs; only the exception type name appears.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/worker.py#process_next_job

- **test_long_exception_type_name_truncated_to_100** (pending) — An exception class with a very long name.
  - ac: 4
  - sut: worker.process_next_job
  - behavior: The persisted `error_code` is at most 100 characters, and the run still finalizes without a DB error.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/worker.py#process_next_job

- **test_successful_retry_after_failure_keeps_single_artifact_set** (pending) — Attempt 1 fails and attempt 2 succeeds.
  - ac: 4
  - sut: worker.process_next_job
  - behavior: The run ends `succeeded` with `attempt == 2`, it has exactly one artifact of each kind, and the events list `run.attempt_failed` before `run.succeeded`.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/worker.py#process_next_job

- **test_api_error_envelope_carries_details** (pending) — `ApiError` with `details` is rendered in the existing envelope.
  - ac: 4
  - sut: ApiError
  - behavior: A 409 transition error response body contains `code`, `message` and `details` with only enum and kind values, in the same envelope shape as other errors.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/errors.py#ApiError

- **test_refused_command_persists_no_audit_event** (pending) — Pins the documented behaviour that a rejected command rolls back (from plan §Risks).
  - ac: 4
  - sut: workflow.record_event
  - behavior: After a 409 start or approve, the `audit_events` count for the venture is unchanged.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/workflow.py#record_event

- **test_events_endpoint_orders_by_sequence** (pending) — Several events written in one transaction share `created_at`.
  - ac: 4
  - sut: AuditEventList
  - behavior: GET `/ventures/{id}/events` returns items in strictly increasing `sequence` order, even when `created_at` values are equal.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py#router

- **test_events_cursor_round_trip_covers_all_events** (pending) — Pagination with a small `limit`.
  - ac: 4
  - sut: AuditEventList
  - behavior: Following `next_cursor` page by page returns every event exactly once with no gaps, and the last page has a null `next_cursor`.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py#router

- **test_events_filter_by_stage_and_event_type** (pending) — Query filters.
  - ac: 4
  - sut: AuditEventList
  - behavior: The `stage=` and `event_type=` filters, alone or together, return only matching events, still ordered by `sequence`.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py#router

- **test_events_invalid_cursor_or_limit_returns_422** (pending) — Parametrized: malformed base64 cursor, `limit=0`, `limit=201`, unknown `event_type`.
  - ac: 4
  - sut: AuditEventList
  - behavior: A bad cursor returns 422 `pagination.invalid_cursor`; an out-of-range limit or unknown filter value returns 422.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py#router

- **test_events_scoped_to_venture** (pending) — Two ventures, each with events.
  - ac: 4
  - sut: AuditEventList
  - behavior: GET events for venture A never returns events belonging to venture B.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py#router

- **test_audit_event_fields_exposed** (pending) — Shape of a `stage.transitioned` event.
  - ac: 4
  - sut: AuditEventOut
  - behavior: Each event exposes `sequence`, `event_type`, `stage_kind`, `run_id`, `actor`, `from_status`, `to_status`, `error_code`, `details` and `created_at`, and the from/to values match the transition.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/schemas.py#AuditEventOut

- **test_full_lifecycle_audit_trail** (pending) — Start, worker success, then approve for `research`.
  - ac: 4
  - sut: workflow.record_event
  - behavior: The events list holds, in order, `run.queued`, `stage.transitioned` (to `in_progress`), `run.started`, `run.succeeded`, `stage.transitioned` (to `awaiting_approval`), `approval.recorded` and `stage.transitioned` (to `approved`), with the correct actors.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/workflow.py#record_event

## Missing coverage

- **Lock-order deadlock (plan §Risks):** the worker locks run then stage, while the API locks stage then run. The plan marks this as an assumption to confirm at build. A reliable deadlock test needs timing control that the plan does not specify. `test_stale_finalize_discarded_when_cancelled_mid_execution` covers the ordering outcome, but not deadlock freedom under real concurrency.
- **Lease expiry during a slow executor with real external side effects:** this is out of scope because only the stub executor ships. Only DB-side protection is tested (stale-finalize skeletons); idempotency of real executors per `(run_id, attempt)` cannot be tested yet.
- **Multiple API replicas or uvicorn workers polling at once:** covered at the DB level by `test_concurrent_claim_only_one_session_wins`. A multi-process end-to-end test is not specified in the plan.
- **"Configured gates" wording in AC1:** gates are code constants (`GATED_STAGES`), not runtime configuration. Tests pin the constant. If product needs per-venture or settings-driven gates (open question in the plan), more tests will be needed.
- **Persisting refused API commands as audit events:** out of scope per the plan. `test_refused_command_persists_no_audit_event` pins the current behaviour; if AC4's "structured errors are queryable" is meant to cover refused commands, that needs a product decision.
- **Exact 409 code for a second keyless start while a run is active:** the stage is already `in_progress`, so `start_run` may refuse with the status precondition before the `uq_runs_stage_id_active` IntegrityError path is reached. The plan's Test Plan expects `run.already_active`; the build stage must confirm which code is returned. Reaching the IntegrityError mapping directly may need a race between two concurrent starts.
- **Route handler function names in `routes/workflow.py`:** the plan names the endpoints and `workflow.router` but not the individual handler symbols, so route-level skeletons use `routes/workflow.py#router` as their entry point.
