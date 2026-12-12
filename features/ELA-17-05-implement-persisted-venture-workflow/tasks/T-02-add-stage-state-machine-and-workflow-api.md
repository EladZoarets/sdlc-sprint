---
id: T-02
title: Add the stage state machine, workflow endpoints and gated PATCH
owner: ''
status: done
solution: default
depends_on:
- T-01
complexity: XL
complexity_rationale: 'Wide scope: a new transition/gate/locking core, seven new endpoints
  with keyset-paginated events, a breaking PATCH rewrite and about forty API tests
  in one cohesive change that cannot be verified in pieces.'
files:
- verb: create
  path: agent-workspace/apps/api/src/agent_workspace_api/workflow.py
- verb: create
  path: agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/routes/ventures.py
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/schemas.py
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/errors.py
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/main.py
- verb: verify
  path: agent-workspace/apps/api/src/agent_workspace_api/db.py
- verb: create
  path: agent-workspace/apps/api/tests/test_workflow_api.py
- verb: modify
  path: agent-workspace/apps/api/tests/test_ventures_api.py
- verb: modify
  path: agent-workspace/apps/api/tests/test_restart.py
definition_of_done:
- workflow.py owns GATED_STAGES, TRANSITIONS, lock_stage, transition_stage, ensure_predecessors_approved,
  start_run, record_decision, cancel_stage and record_event, and every stage write
  (new endpoints and PATCH) goes through it with an audit event in the request transaction
- routes/workflow.py exposes start/retry runs (Idempotency-Key, 202/200 replay), list
  runs, approve, reject, cancel, list artifacts and GET /ventures/{id}/events with
  sequence keyset pagination and stage/event_type filters, and main.py registers the
  router
- ApiError carries optional details rendered in the existing envelope; 409 codes stage.invalid_transition,
  stage.prerequisite_not_approved, stage.not_awaiting_approval and run.already_active
  are returned as planned
- PATCH keeps the 422 gate refusal first, then locks, checks predecessors for in_progress
  and transitions with actor='api'; it never creates a run
- All listed tests pass in test_workflow_api.py, test_ventures_api.py and test_restart.py;
  the old free-form test_patch_stage_* tests are rewritten and the restart test setup
  approves research before moving prd, so the full suite, ruff and mypy --strict stay
  green
tests:
- test_start_research_queues_run_and_moves_stage_in_progress
- test_transition_table_allows_only_configured_edges
- test_approved_and_cancelled_are_terminal
- test_gated_stages_constant_matches_research_prd_architecture
- test_gated_stage_cannot_reach_approved_without_approval_flag
- test_same_status_transition_is_noop_without_event
- test_patch_invalid_edge_returns_409_with_from_to_details
- test_patch_valid_edge_persists_and_records_event
- test_patch_never_creates_run
- test_patch_prd_in_progress_while_research_pending_returns_409
- test_patch_gate_decision_statuses_still_return_422
- test_restart_fixture_uses_gating_compatible_setup
- test_start_with_same_idempotency_key_replays_same_run
- test_idempotency_key_replay_after_completion_does_not_requeue
- test_idempotency_key_over_200_chars_returns_422
- test_second_start_without_key_while_active_returns_409
- test_start_prd_before_research_approved_returns_409
- test_blocking_lists_all_unapproved_predecessors_in_pipeline_order
- test_awaiting_approval_predecessor_still_blocks
- test_cancelled_predecessor_permanently_blocks_successor
- test_approve_awaiting_stage_records_approval
- test_approve_does_not_auto_start_next_stage
- test_reject_awaiting_stage_moves_to_rejected
- test_approve_or_reject_when_not_awaiting_returns_409
- test_decision_body_validation
- test_reject_then_restart_creates_new_run
- test_restart_failed_stage_creates_new_run
- test_start_on_approved_or_cancelled_stage_returns_409
- test_cancel_already_cancelled_is_noop
- test_cancel_approved_stage_returns_409
- test_cancel_pending_stage_without_run
- test_list_runs_returns_newest_attempt_first_with_errors
- test_workflow_routes_return_404_for_unknown_venture_or_stage
- test_api_error_envelope_carries_details
- test_refused_command_persists_no_audit_event
- test_events_endpoint_orders_by_sequence
- test_events_cursor_round_trip_covers_all_events
- test_events_filter_by_stage_and_event_type
- test_events_invalid_cursor_or_limit_returns_422
- test_events_scoped_to_venture
- test_audit_event_fields_exposed
wave: 1
chaos_status: skipped
---

## Scope

Build the code-defined stage state machine and every API path that writes or reads workflow state: the `workflow.py` core, the new `routes/workflow.py` endpoints (start/retry, approve, reject, cancel, runs, artifacts, events), the gated rewrite of the existing stage `PATCH`, the `ApiError.details` extension and the new request/response schemas. Includes the API tests for transitions, gates, decisions, cancel, idempotent start and the audit-event query, plus the existing PATCH and restart tests that the new gating breaks. The background worker is not in this task (T-03); here runs are only queued.

## Approach

Follow plan.md Implementation Steps 3, 4, 5, 9 and 10.

1. `errors.py`: add `details: dict[str, Any] | None = None` to `ApiError.__init__` and pass it to `error_response` in `handle_api_error`. Only enum values and kind names go in it.
2. `workflow.py`:
   - `GATED_STAGES = frozenset({RESEARCH, PRD, ARCHITECTURE})` and `TRANSITIONS` exactly as in plan Step 3 (`approved`/`cancelled` terminal).
   - `lock_stage(session, venture_id, kind)` with `select(Stage)...with_for_update()`, raising the existing 404 codes.
   - `transition_stage(session, stage, target, actor, run=None, approval=False)`: same status is a no-op with no event; off-table target is 409 `stage.invalid_transition` with `{from, to}`; gated stage reaching `approved` needs the approval flag; otherwise update and `record_event("stage.transitioned")`.
   - `ensure_predecessors_approved`: all earlier stages in `StageKind` order must be `approved`, else 409 `stage.prerequisite_not_approved` with `{blocking: [...]}` in pipeline order; lock in pipeline order.
   - `start_run`: key replay first (return existing run, `replayed=True`); otherwise require `pending`/`failed`/`rejected` plus predecessors, insert `Run(queued, attempt=0)`, move stage to `in_progress`, record `run.queued`; flush and map an `IntegrityError` on `uq_runs_stage_id_active` to 409 `run.already_active`.
   - `record_decision`: require `awaiting_approval` (else 409 `stage.not_awaiting_approval`), insert `Approval`, transition, record `approval.recorded`.
   - `cancel_stage`: cancelled is a 200 no-op; approved is 409 `stage.invalid_transition`; cancel the active run (`run.cancelled`) then the stage.
   - `record_event(...)`: single helper adding an `AuditEvent`.
3. `routes/ventures.py#update_stage_status`: keep the 422 `stage.gate_decision_not_allowed` refusal first, then `lock_stage`, `ensure_predecessors_approved` when target is `in_progress`, then `transition_stage(actor="api")`. Never create a run. Reads keep `find_stage`.
4. `schemas.py`: add `StageDecision{decided_by: Name, comment: Description | None}`, `RunOut`, `ArtifactOut`, `AuditEventOut` (`sequence, event_type, stage_kind?, run_id, actor, from_status, to_status, error_code, details, created_at`) and `AuditEventList{items, next_cursor}` following `RequestModel`/`ResponseModel`.
5. `routes/workflow.py` (prefix `/ventures`): endpoints per plan Step 9. `Idempotency-Key` header max 200 (else 422). Events keyset on `sequence` with a base64 cursor mirroring `encode_cursor`/`decode_cursor` and `pagination.invalid_cursor`; `limit` 1..200.
6. `main.py#create_app`: include `workflow.router` (lifespan/worker wiring is T-03).
7. Tests: create `test_workflow_api.py`; in `test_ventures_api.py` rewrite `test_patch_stage_accepts_every_non_gate_status`, `test_patch_stage_same_status_is_idempotent`, `test_patch_stage_changes_only_the_target_stage` and keep `test_patch_stage_refuses_gate_decisions` aligned with the new rules; in `test_restart.py` change the `prd` in-progress setup to first get `research` approved (start → PATCH `awaiting_approval` → approve). Where a test needs a run that has succeeded or failed (replay after completion, list runs with errors, approve awaiting), set that state directly in the DB, since the worker arrives in T-03.

## Acceptance Criteria

- AC1: transitions follow `TRANSITIONS` and `GATED_STAGES`, and every accepted transition is persisted with a `stage.transitioned` event.
- AC2: start is idempotent per `Idempotency-Key` and refuses a second active run.
- AC3: approve, reject, cancel and status queries (runs, artifacts, events) are available, and a stage cannot start or be PATCHed to `in_progress` before its predecessors are approved.
- AC4: transition errors use the structured envelope with `details`, and audit events are queryable with ordering, pagination and filters.

## Notes

- Breaking change: free-form PATCH now returns 409 for invalid edges; that is why the old PATCH tests and the restart setup are fixed here, so the suite stays green.
- The test plan notes the exact 409 code for a second keyless start may be the status precondition rather than `run.already_active`; confirm during build and pin whichever is returned.
- Lock order in the API is stage then run; T-03's worker locks run then stage (plan Risks). If a deadlock appears, align both to stage then run.
- `db.py` is read only to confirm the one-transaction-per-request behaviour that `test_refused_command_persists_no_audit_event` pins.
