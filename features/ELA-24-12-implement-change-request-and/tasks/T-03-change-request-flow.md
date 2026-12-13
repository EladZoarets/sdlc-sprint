---
id: T-03
title: Add the change request flow to the API
owner: ''
status: done
solution: default
depends_on:
- T-02
complexity: XL
complexity_rationale: One state machine across a new executor, worker, workflow and
  routes, with cancel, retry and concurrency cases.
files:
- verb: create
  path: agent-workspace/apps/api/src/agent_workspace_api/change_request.py
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/research.py
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/workflow.py
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/worker.py
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/schemas.py
- verb: verify
  path: agent-workspace/apps/api/src/agent_workspace_api/prd.py
- verb: verify
  path: agent-workspace/apps/api/src/agent_workspace_api/openrouter.py
- verb: create
  path: agent-workspace/apps/api/tests/test_change_request.py
- verb: modify
  path: agent-workspace/apps/api/tests/test_research.py
- verb: modify
  path: agent-workspace/apps/api/tests/test_workflow_api.py
- verb: modify
  path: agent-workspace/apps/api/tests/test_worker.py
definition_of_done:
- A change can be submitted, briefed, approved, implemented, redeployed and listed
  with metrics, and the change_request stage no longer uses the stub executor
- Brief approval, stage reopen and start of run 2 commit in one transaction
- A run that ends for good marks its change failed, a failed change can be retried,
  and a late worker result never overwrites a cancelled or failed change
- Metrics are bounded by each change's created_at and terminal time and scoped to
  its own runs and execution; unknown values are never zero
- Tests cover submit limits, both runs, approve, reject, cancel, retry, concurrency
  and metrics with every subprocess and HTTP call stubbed
tests:
- test_submit_creates_drafting_change_and_queues_brief_run
- test_submit_refused_until_staging_approved
- test_submit_rejects_empty_or_oversized_text
- test_only_one_active_change_per_venture
- test_change_number_limit_is_refused
- test_brief_run_uses_stored_context_and_awaits_approval
- test_brief_context_comes_from_latest_completed_delivery
- test_brief_run_without_api_key_fails_cleanly
- test_invalid_brief_output_is_rejected_and_restartable
- test_run_without_active_change_fails
- test_approve_requires_brief_from_latest_run
- test_brief_approval_queues_exactly_one_implementation_run
- test_brief_approval_is_atomic
- test_rejected_brief_can_be_redrafted
- test_redeploy_uses_change_pr_and_goes_live
- test_pending_polls_and_crash_resume_do_not_repeat_work
- test_worker_cleans_up_change_run_processes
- test_cancel_change_at_each_status
- test_late_worker_result_does_not_revive_cancelled_change
- test_exhausted_retries_leave_a_way_out
- test_failed_redeploy_retries_on_same_execution
- test_second_change_builds_on_first
- test_reopen_limited_to_change_stage
- test_other_stage_gating_is_unchanged
- test_change_report_states_regression_evidence_precisely
- test_metrics_after_full_cycle
- test_metrics_do_not_leak_between_changes
- test_unknown_metrics_are_never_zero
- test_failed_and_cancelled_changes_keep_metrics
wave: 2
chaos_status: skipped
---

## Scope

The new `change_request.py` executor and its wiring, the submit and list endpoints, brief approval, cancel, retry and metrics.

## Approach

Follow `plan.md` Implementation Steps 5 to 7. The "Decisions after test planning" section is binding and overrides those steps and any test wording:

- Permanent error, exhausted retries and lease expiry mark the change `failed` (including the worker's `fail_exhausted_run` path) and set `ended_at`. Cancel also sets `ended_at`.
- Retry: the plan does not say how. Intended reading: starting the change stage reactivates the latest failed change when no other is active, clears `ended_at` and returns it to the step it failed at (`drafting` without an approved brief, `approved` without a completed execution, else `deploying`). A cancelled change is never reactivated, and the executor still raises `change_request.none_active` when nothing is active.
- So in the invalid-brief, missing-key and failed-redeploy tests, the change is `failed` after the run and returns to its step on restart.
- Re-read the change under a row lock before every status write.
- Brief context and base use only a live change or the first delivery.

## Acceptance Criteria

- AC1: submit on a staged venture, one active change at a time.
- AC2: the brief reuses PRD, architecture, repos, PRs and issues and needs approval.
- AC3: run 2 implements, links the PR and redeploys staging.
- AC4: other stages behave as before; `change_report` states exactly what was verified.
- AC5: cycle time, cost, approvals and failures are reported per change.

## Notes

Which model setting the brief call uses (PRD or architecture) is unconfirmed in the plan; pick one and state it in the PR.
