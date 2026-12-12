---
id: T-03
title: Add the SDLC execution adapter and route SDLC runs to it
owner: ''
status: done
solution: default
depends_on:
- T-01
- T-02
complexity: XL
complexity_rationale: A new resumable phase machine over several unverified external
  contracts (plugin state, result events, review and Linear sessions) with safety-critical
  merge detection.
files:
- verb: create
  path: agent-workspace/apps/api/src/agent_workspace_api/sdlc.py
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/research.py
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/main.py
- verb: create
  path: agent-workspace/apps/api/tests/test_sdlc.py
- verb: modify
  path: agent-workspace/apps/api/tests/test_research.py
- verb: verify
  path: agent-workspace/apps/api/tests/test_repo_wiring.py
- verb: verify
  path: agent-workspace/apps/api/src/agent_workspace_api/workflow.py
definition_of_done:
- SDLC_RUN is routed to run_sdlc; with the flag off or no GitHub owner it fails with
  sdlc.disabled and makes no runner calls
- Provisioning is get-or-create, and retries create nothing twice and keep the original
  base SHAs
- Launch, poll, timeout, resume, launch-limit, linking, review and verify behaviour
  follow plan.md Steps 6-11, and no generated file lands inside this repo
- The merge check runs on success, failed, paused and timed-out executions, is callable
  for cancelled ones, and an unverifiable merge state never succeeds
- Tests with a stubbed runner and fake plugin state files cover those paths, and test_research.py
  no longer expects the stub executor for SDLC_RUN
tests:
- test_provisioning_twice_creates_each_private_repo_once
- test_generated_config_allows_only_the_venture_service_repo
- test_linking_stores_issue_keys_under_venture_marker
- test_first_launch_runs_plan_auto_detached
- test_success_state_waits_for_process_exit
- test_exited_success_links_then_reviews_each_task_in_order
- test_resume_reuses_feature_folder
- test_happy_path_emits_one_correlated_artifact
- test_restart_with_held_lock_does_not_spawn_again
- test_paused_failed_and_denied_outcomes_are_distinct
- test_wall_clock_timeout_terminates_session
- test_relaunches_stop_at_max_launches
- test_disabled_by_default_does_nothing
- test_enabled_without_github_owner_stays_disabled
- test_every_session_launch_is_restricted
- test_detected_merge_fails_the_run
- test_retry_keeps_original_base_shas
- test_unverifiable_merge_state_never_succeeds
- test_unavailable_linear_is_recorded_and_run_continues
wave: 2
chaos_status: skipped
---

## Scope

`sdlc.py#run_sdlc` end to end: provisioning, the plan launch, polling and resume, Linear linking, per-task review, the no-merge verification and the result artifact, plus the wiring in `research.py#make_executor` and `main.py`.

## Approach

Build in this order, keeping tests green after each stage.

1. `make_executor` takes an injectable runner (optional keyword, so existing callers keep working) and sends `SDLC_RUN` to `run_sdlc`; `main.py` keeps the runner on `app.state`. Update `test_make_executor_routes_architecture_and_sdlc_stages`.
2. Provision per plan.md Step 6. Commit `session_id`, phase and `launch_count` before spawning (Step 7).
3. Poll and map outcomes per Step 8, with the state-to-outcome map in one function and fixture files.
4. Linking (Step 9): separate session with Linear MCP tools and Read only, marker search before create; unavailability never fails the run.
5. One `/dev-sdlc:review` session per task file (Step 10); advance `review_index` only after exit.
6. Verify and emit the artifact (Step 11). Per "Decisions after test planning", run the same merge check before raising any terminal failure, and expose it as a function the cancel route (T-04) can call.

## Acceptance Criteria

- AC1: the venture's own private repos are selected and issues are created or linked.
- AC2: `/plan` (chaining `/generate-tasks` and `/run`) and `/review` are invoked; resume uses `/dev-sdlc:run <folder> --no-merge`.
- AC3: feature, run, session, PR and issue identifiers are stored together.
- AC4: failures are distinct and visible, and retries do not duplicate.
- AC5: off by default; any merge or moved `main` fails with `sdlc.unexpected_merge`.
- AC6: Linear is used, or its unavailability is recorded.

## Notes

Confirm the items plan.md marks "assumed": feature id format, plugin state phase names, stream-json `result` shape, waves-off config key and review argument form. Read them from the installed dev-sdlc plugin. This is one task because the plan puts all phases in the one new `sdlc.py`; commit after each numbered stage so a failed session can resume.
