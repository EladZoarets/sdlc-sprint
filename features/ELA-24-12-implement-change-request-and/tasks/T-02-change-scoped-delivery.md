---
id: T-02
title: Make SDLC delivery, staging and the run monitor change aware
owner: ''
status: done
solution: default
depends_on:
- T-01
complexity: L
complexity_rationale: Changes base selection, git sync and merge detection in existing
  delivery flows that must stay unchanged for first deliveries.
files:
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/sdlc.py
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/staging.py
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py
- verb: modify
  path: agent-workspace/apps/api/tests/test_sdlc.py
- verb: modify
  path: agent-workspace/apps/api/tests/test_staging.py
- verb: modify
  path: agent-workspace/apps/api/tests/test_run_monitor.py
- verb: verify
  path: agent-workspace/apps/api/tests/test_idea_to_staging.py
definition_of_done:
- run_sdlc with a change_request_id uses its own execution, feature ID, log directory,
  spec and vw-change marker, with the base taken only from a live change or the first
  delivery
- check_for_merge, staging resolve, find_execution and the run monitor use latest_execution,
  and staging stop also covers change-run deployments
- Tests cover each base case, command order, merge detection, stop and the monitor,
  and existing first-delivery tests still pass
tests:
- test_change_execution_is_isolated_from_first_delivery
- test_change_linear_marker_cannot_match_first_delivery
- test_change_stacks_on_open_previous_pr
- test_change_uses_main_when_previous_pr_merged
- test_change_refuses_unusable_base
- test_clones_refreshed_and_base_shas_recorded_after_spec_push
- test_manual_merge_during_change_fails_run
- test_first_delivery_flow_is_unchanged
- test_staging_stop_covers_both_run_kinds
- test_run_monitor_shows_latest_execution
- test_change_spec_requires_regression_tests
wave: 1
chaos_status: skipped
---

## Scope

Everything the existing delivery flows need to build and redeploy one change. In `routes/workflow.py` this task only touches `find_execution` and the run monitor; change-request endpoints are T-03.

## Approach

Follow `plan.md` Implementation Steps 3 and 4, gating each edit on `row.change_request_id`.

- The base comes only from a change that reached `live` or from the first delivery. A change cancelled or failed after its code was built is never a base.
- `target_branch` is supported by plugin 5.4.0 (`scripts/plan/preflight.py` `persist_target_branch`); the branch must exist on origin. The `VW-<venture><NNN>` ID is valid.
- `commit_spec` reads the brief from the `change_brief` artifact (`title`, `summary`, `acceptance_criteria`, `affected_areas`, `regression_checks`). Tests create that artifact directly.
- Grep for `SdlcExecution.venture_id ==` so no single-execution reader is missed.

## Acceptance Criteria

- AC3: the delta is built on the right base, its PR is linked and staging can deploy it.
- AC4: first-delivery feature ID, log path, marker and command order are unchanged.

## Notes

`test_change_refuses_unusable_base` and `test_manual_merge_during_change_fails_run` assert the error code and that nothing is pushed here. Marking the change `failed` is T-03.
