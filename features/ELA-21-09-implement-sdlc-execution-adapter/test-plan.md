---
qa_input_hash: 5db863b5978a87cb36d55709e4a25039b7caa294548144bbf1d60be2588f1d6e
---
## AC#1 — Creates/links issues and selects the correct GitHub repository

- **test_provisioning_twice_creates_each_private_repo_once** (pending) — A repeated or half-finished provisioning step only creates the missing pieces (from plan §Implementation Steps).
  - ac: 1
  - sut: sdlc.run_sdlc
  - behavior: The product and sprint repos are each created once as private under the configured owner, and the spec is committed once.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/sdlc.py#run_sdlc
- **test_generated_config_allows_only_the_venture_service_repo** (pending) — Repo selection cannot drift to another repo, and web-derived text stays data.
  - ac: 1
  - sut: sdlc.run_sdlc
  - behavior: The team config lists only the venture slug as default and allowed repo, and the spec holds the approved PRD and architecture text fenced and length-capped.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/sdlc.py#run_sdlc
- **test_linking_stores_issue_keys_under_venture_marker** (pending) — A stubbed link session returns a valid mapping.
  - ac: 1
  - sut: sdlc.run_sdlc
  - behavior: The link prompt carries the venture marker, the returned parent and task keys are stored, and linking is not launched again on a later step.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/sdlc.py#run_sdlc

## AC#2 — Invokes /plan, /generate-tasks, /run and /review

- **test_first_launch_runs_plan_auto_detached** (pending) — The first build launch uses the plan command, which chains the next two.
  - ac: 2
  - sut: sdlc.run_sdlc
  - behavior: The session id and launch count are committed before one detached plan launch in auto mode with a no-merge instruction, and the step reports pending.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/sdlc.py#run_sdlc
- **test_success_state_waits_for_process_exit** (pending) — State files say success while the lock is still held (from plan §Diagram).
  - ac: 2
  - sut: sdlc.run_sdlc
  - behavior: The step only polls, and no linking or review session is spawned.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/sdlc.py#run_sdlc
- **test_exited_success_links_then_reviews_each_task_in_order** (pending) — Several task files and a restart between reviews.
  - ac: 2
  - sut: sdlc.run_sdlc
  - behavior: Each task file gets exactly one review launch, in order, and completed reviews are not repeated.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/sdlc.py#run_sdlc
- **test_resume_reuses_feature_folder** (pending) — Dead process with non-terminal state, with and without plan approval.
  - ac: 2
  - sut: sdlc.run_sdlc
  - behavior: With plan approval the relaunch is the run command with no-merge, without it the plan resumes on the same folder, and no fresh plan is started.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/sdlc.py#run_sdlc

## AC#3 — Identifiers remain correlated and visible

- **test_happy_path_emits_one_correlated_artifact** (pending) — End to end with stubbed runner and GitHub.
  - ac: 3
  - sut: sdlc.run_sdlc
  - behavior: The stage is approved with one artifact holding feature id, run id, session ids, PR URLs, Linear keys and review results.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/sdlc.py#run_sdlc
- **test_execution_endpoint_shows_identifiers_or_not_found** (pending) — Read during a run, after a failure and before any run.
  - ac: 3
  - sut: SdlcExecutionOut
  - behavior: The GET response shows the stored identifiers, phase and error, and returns the execution-not-found code when no row exists.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/schemas.py#SdlcExecutionOut
- **test_migration_0004_upgrades_and_downgrades** (pending) — Schema round trip.
  - ac: 3
  - sut: upgrade, downgrade
  - behavior: The execution table and poll-time column appear on upgrade and are removed on downgrade.
  - entry_point: agent-workspace/apps/api/migrations/versions/0004_sdlc_executions.py#upgrade

## AC#4 — Failures are surfaced and retries do not duplicate

- **test_pending_requeues_without_attempt_or_event** (pending) — The long run does not block other jobs.
  - ac: 4
  - sut: ExecutorPending, process_next_job
  - behavior: The run is queued with a future poll time, attempts and audit events are unchanged, and another queued run is claimed first.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/worker.py#process_next_job
- **test_poll_claim_keeps_start_and_attempt** (pending) — A due poll is not a new start.
  - ac: 4
  - sut: process_next_job
  - behavior: No run-started event is recorded, and the start time and attempt count are preserved.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/worker.py#process_next_job
- **test_restart_with_held_lock_does_not_spawn_again** (pending) — A new executor instance finds a live session.
  - ac: 4
  - sut: sdlc_runtime.is_alive, sdlc.run_sdlc
  - behavior: A held file lock reads as alive and causes polling only, and a released lock reads as dead.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/sdlc_runtime.py#is_alive
- **test_paused_failed_and_denied_outcomes_are_distinct** (pending) — Parametrized over plugin state and result event.
  - ac: 4
  - sut: sdlc.run_sdlc
  - behavior: The stage fails with the paused, run-failed or permission-denied code, and denied tool names are stored but kept out of the message.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/sdlc.py#run_sdlc
- **test_wall_clock_timeout_terminates_session** (pending) — A live session exceeds the limit.
  - ac: 4
  - sut: sdlc.run_sdlc
  - behavior: The process group is terminated and the stage fails with the timeout code.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/sdlc.py#run_sdlc
- **test_relaunches_stop_at_max_launches** (pending) — The process keeps exiting with no usable state.
  - ac: 4
  - sut: sdlc.run_sdlc
  - behavior: No launch happens beyond the configured maximum, and the stage fails visibly.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/sdlc.py#run_sdlc

## AC#5 — No uncontrolled merges or deployment, and off by default

- **test_disabled_by_default_does_nothing** (pending) — Start the stage with the flag unset.
  - ac: 5
  - sut: make_executor
  - behavior: The run fails with the disabled code, with no runner calls, repos, workspace files or execution row.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/research.py#make_executor
- **test_enabled_without_github_owner_stays_disabled** (pending) — Flag on but owner unset (from plan §Config notes).
  - ac: 5
  - sut: make_executor
  - behavior: Execution is refused and the runner is never called.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/research.py#make_executor
- **test_gh_shim_refuses_merge_and_destructive_commands** (pending) — Run the written script against a fake forward target.
  - ac: 5
  - sut: sdlc.run_sdlc
  - behavior: PR merge (including admin), API merge paths, repo delete, gist and token commands exit non-zero without forwarding, while PR create and view forward.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/sdlc.py#run_sdlc
- **test_every_session_launch_is_restricted** (pending) — Inspect argv, settings and environment of build, resume and review launches, and run the claude shim.
  - ac: 5
  - sut: sdlc.run_sdlc
  - behavior: Merge and main-push deny rules, deny-by-default mode, the sandbox and the shim path are present, bypass and fresh-session never are, and nested claude is refused.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/sdlc.py#run_sdlc
- **test_detected_merge_fails_the_run** (pending) — Parametrized over a merged PR and a moved main in either repo.
  - ac: 5
  - sut: sdlc.run_sdlc
  - behavior: The stage fails with the unexpected-merge code and no success artifact is produced.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/sdlc.py#run_sdlc
- **test_retry_keeps_original_base_shas** (pending) — Main moves, then the stage is retried (from plan §Implementation Steps).
  - ac: 5
  - sut: sdlc.run_sdlc
  - behavior: The first recorded main SHAs are kept, so the merge is still detected.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/sdlc.py#run_sdlc
- **test_unverifiable_merge_state_never_succeeds** (pending) — The PR view or main SHA lookup errors during verification.
  - ac: 5
  - sut: sdlc.run_sdlc
  - behavior: No success artifact is produced and the stage is not approved.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/sdlc.py#run_sdlc
- **test_terminate_stops_the_whole_process_group** (pending) — A spawned stub with a child process.
  - ac: 5
  - sut: sdlc_runtime.terminate
  - behavior: Both processes exit and the lock is released.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/sdlc_runtime.py#terminate

## AC#6 — Linear dependency validated or alternative recorded

- **test_unavailable_linear_is_recorded_and_run_continues** (pending) — Missing MCP or an invalid link result.
  - ac: 6
  - sut: sdlc.run_sdlc
  - behavior: Linear status is stored as unavailable, review proceeds, and the link session had no shell, write or edit tools.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/sdlc.py#run_sdlc

## Missing coverage

- **Cancel route calls terminate once (AC5):** plan.md names no route handler symbol in routes/workflow.py.
- **Merge through other routes (AC5):** the planned shim rule does not cover a GraphQL merge mutation or a ref update of main through the API, and a direct git push is only detected afterwards.
- **Failed runs (AC5):** the merge check runs only in the verifying phase, so paused, failed or timed-out runs are not checked for merges.
- **Flag turned off during a live session (AC5):** plan.md does not say that the running process is stopped.
- **Duplicate Linear issues or comments (AC4):** search-before-create happens inside the real session and cannot be proven with a stub.
- **Real plugin and CLI contracts (AC2, AC6):** state names, result shape, review arguments and Linear availability are assumed in plan.md and need a manual run.
