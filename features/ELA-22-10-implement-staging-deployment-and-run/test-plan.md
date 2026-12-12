---
qa_input_hash: e9c1aed361b19fc30e34b5495641525cb25429ef60bda0ef58f36efae28fb436
---
## AC#1 — Build, test and deploy to isolated staging

- **test_staging_disabled_by_default_refuses_without_commands** (pending) — With the flag unset or false, the run fails `staging.disabled`, makes no runner calls and stores no artifacts.
  - ac: 1
  - sut: run_staging
  - behavior: A flag-off staging run fails with `staging.disabled` and nothing is executed.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/staging.py#run_staging

- **test_unconfigured_or_unavailable_docker_fails_safely** (pending) — Cover a missing docker path, an empty docker path, a missing gh path and a failed `docker version` preflight.
  - ac: 1
  - sut: run_staging
  - behavior: The run fails `staging.not_configured` or `staging.docker_unavailable` before any clone or build.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/staging.py#run_staging

- **test_executor_routes_staging_to_real_flow** (pending) — The staging kind no longer reaches the stub.
  - ac: 1
  - sut: make_executor
  - behavior: Executing a staging run with default settings raises `staging.disabled`.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/research.py#make_executor

- **test_resolve_requires_one_open_product_pr** (pending) — Cover no SDLC execution, zero, closed, one and two open product PRs, with a sprint-repo PR present.
  - ac: 1
  - sut: run_staging
  - behavior: Only a single open product PR proceeds; other cases fail with their own error code.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/staging.py#run_staging

- **test_clone_is_pinned_outside_session_workspace** (pending) — Clone target, detached checkout with hooks disabled, and a mismatched HEAD.
  - ac: 1
  - sut: run_staging
  - behavior: The source is checked out at the pinned SHA under the staging root, and a SHA mismatch stops before build.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/staging.py#run_staging

- **test_missing_dockerfile_fails** (pending) — A clone without a root Dockerfile does not build.
  - ac: 1
  - sut: run_staging
  - behavior: The run fails `staging.no_dockerfile` with no build command recorded.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/staging.py#run_staging

- **test_build_argv_grants_no_extra_privileges** (pending) — No build args, secrets, SSH, entitlements or host network.
  - ac: 1
  - sut: build_argv
  - behavior: The argv contains none of `--build-arg`, `--secret`, `--ssh`, `--allow`, `--network=host` or `--network host`.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/staging.py#build_argv

- **test_app_container_argv_enforces_isolation_flags** (pending) — Assert flags and their values on the untrusted container.
  - ac: 1
  - sut: run_app_argv
  - behavior: The argv has the venture internal network, `--user 10001:10001`, `--cap-drop ALL`, `--security-opt no-new-privileges`, `--memory` equal to `--memory-swap`, `--cpus`, `--pids-limit`, `--restart no` and the capped log option.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/staging.py#run_app_argv

- **test_app_container_argv_has_no_host_access** (pending) — Check forbidden options as whole argv tokens, including `=` forms.
  - ac: 1
  - sut: run_app_argv
  - behavior: The argv has no `-v`, `--volume`, `--mount`, `-e`, `--env`, `--env-file`, `--privileged`, `-p`, `--publish`, `--cap-add`, `--device`, host network or docker socket.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/staging.py#run_app_argv

- **test_relay_publishes_loopback_only_and_is_hardened** (pending) — Assert the relay argv and pinned image.
  - ac: 1
  - sut: run_relay_argv
  - behavior: The only publish is `127.0.0.1::8080`, with `--read-only`, `--cap-drop ALL`, user 65534, resource limits and a forward only to the app container port.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/staging.py#run_relay_argv

- **test_network_is_internal_and_relay_attached** (pending) — Verify the command order in the start phase.
  - ac: 1
  - sut: run_staging
  - behavior: The network is created with `--internal` before the app runs, and only the relay joins it in addition to the default bridge.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/staging.py#run_staging

- **test_subprocess_env_is_path_and_home_only** (pending) — Seed secrets in the parent environment and inspect every recorded call.
  - ac: 1
  - sut: run_staging
  - behavior: No subprocess receives anything other than `PATH` and `HOME`.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/staging.py#run_staging

- **test_build_stays_pending_while_alive_without_exhausting_run** (pending) — Poll more times than the maximum run attempts (from plan §Implementation Steps).
  - ac: 1
  - sut: run_staging, process_next_job
  - behavior: A live build within its timeout is requeued, started only once, and never failed for attempt exhaustion.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/staging.py#run_staging

- **test_build_timeout_and_exhaustion_terminate_build** (pending) — Cover the time limit and `run.attempt` above the maximum.
  - ac: 1
  - sut: run_staging
  - behavior: The build process group is terminated and the run fails, with `staging.build_timeout` for the time limit.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/staging.py#run_staging

- **test_held_build_lock_terminates_stale_group_and_requeues** (pending) — A second build meets the venture lock (from plan §Implementation Steps).
  - ac: 1
  - sut: run_staging
  - behavior: The stale group is terminated and the run is requeued, with no concurrent build.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/staging.py#run_staging

- **test_missing_image_or_bad_port_count_fails** (pending) — Cover no image, zero ports, two ports, UDP only and an out-of-range port.
  - ac: 1
  - sut: run_staging
  - behavior: The run fails `staging.build_failed` or `staging.no_port` and starts no container.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/staging.py#run_staging

- **test_non_loopback_relay_address_is_rejected** (pending) — `docker port` reports `0.0.0.0` or an unparsable value.
  - ac: 1
  - sut: run_staging
  - behavior: The run fails `staging.port_unsafe` and records no staging URL.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/staging.py#run_staging

- **test_expired_containers_are_reaped_even_with_flag_off** (pending) — Expired and unexpired rows with staging disabled (from plan §Rollback).
  - ac: 1
  - sut: reap_expired
  - behavior: Only expired deployments lose their containers and become `stopped`.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/staging.py#reap_expired

- **test_cancel_stops_build_and_containers** (pending) — Cancel during build and after live.
  - ac: 1
  - sut: cancel, stop
  - behavior: Cancelling staging terminates the build group and removes both containers and the network.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py#cancel

- **test_generated_spec_states_staging_requirements** (pending) — Check the new spec paragraph.
  - ac: 1
  - sut: _Flow.commit_spec
  - behavior: A new spec requires a root Dockerfile, one exposed port, `GET /` 2xx without secrets and non-root operation.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/sdlc.py#_Flow.commit_spec

- **test_staging_deployments_migration_round_trips** (pending) — Upgrade, downgrade, invalid phase and duplicate run.
  - ac: 1
  - sut: upgrade, downgrade, StagingDeployment
  - behavior: The migration applies and reverses cleanly, and the database rejects an invalid phase or a second row for one run.
  - entry_point: agent-workspace/apps/api/migrations/versions/0005_staging_deployments.py#upgrade

## AC#2 — URL and smoke results stored as artifacts

- **test_successful_smoke_stores_both_artifacts** (pending) — A 2xx response completes the run.
  - ac: 2
  - sut: run_staging
  - behavior: The stage is approved and `staging_url` and `smoke_test` artifacts hold the URL, head SHA, PR, status and timing.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/staging.py#run_staging

- **test_non_2xx_or_redirect_polls_then_fails** (pending) — Cover 500, 302 and connection errors until the smoke timeout.
  - ac: 2
  - sut: run_staging
  - behavior: The run retries until the limit, then fails `staging.smoke_failed` without following redirects.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/staging.py#run_staging

- **test_failed_deploy_attaches_both_artifacts** (pending) — Cover missing Dockerfile, build failure, exited container and smoke failure.
  - ac: 2
  - sut: run_staging
  - behavior: The error carries `smoke_test` with `ok` false and its error code, and `staging_url` with a null URL if the app never started.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/staging.py#run_staging

- **test_worker_persists_drafts_on_permanent_failure** (pending) — Also cover an error without drafts.
  - ac: 2
  - sut: process_next_job, PermanentExecutorError
  - behavior: Drafts are stored with incremented versions while the run stays failed, and draft-free errors store nothing.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/worker.py#process_next_job

## AC#3 — Run monitor shows progress, logs, links, costs, errors

- **test_monitor_returns_progress_links_and_errors** (pending) — Seed product and sprint PRs, Linear issues and a failed run.
  - ac: 3
  - sut: RunMonitorOut
  - behavior: The response lists stage statuses, staging phase, separated PR lists, issues and error code and message, and runs no docker or gh command.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/schemas.py#RunMonitorOut

- **test_monitor_handles_new_and_unknown_ventures** (pending) — A venture with no executions and an unknown id.
  - ac: 3
  - sut: RunMonitorOut
  - behavior: A new venture returns empty data with null cost, and an unknown venture returns 404.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/schemas.py#RunMonitorOut

- **test_monitor_caps_and_decodes_logs** (pending) — Missing, empty, oversized and invalid UTF-8 logs.
  - ac: 3
  - sut: RunMonitorOut
  - behavior: Each log is at most the last 32 KiB with a correct `truncated` flag, and bad or absent content does not error.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/schemas.py#RunMonitorOut

- **test_sdlc_session_cost_is_recorded_and_summed** (pending) — Several sessions, and one without a numeric cost.
  - ac: 3
  - sut: _Flow.last_result, RunMonitorOut
  - behavior: Numeric costs are summed once per session, and no recorded value yields null.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/sdlc.py#_Flow.last_result

- **test_get_run_monitor_fetches_and_surfaces_errors** (pending) — Client success and HTTP error.
  - ac: 3
  - sut: getRunMonitor
  - behavior: The client returns the monitor data or raises the API error.
  - entry_point: agent-workspace/apps/web/src/lib/api.ts#getRunMonitor

- **test_panel_renders_live_data_safely** (pending) — Poll twice, include markup in a log, null cost, then unmount.
  - ac: 3
  - sut: RunMonitorPanel
  - behavior: The panel refreshes progress and links, shows "Not recorded", renders markup as text and stops polling on unmount.
  - entry_point: agent-workspace/apps/web/src/components/run-monitor-panel.tsx#RunMonitorPanel

## AC#4 — Failed deployments retry safely, visible in English

- **test_retry_replaces_previous_deployment** (pending) — Fail after containers start, move the PR head, then retry.
  - ac: 4
  - sut: run_staging
  - behavior: The new run re-resolves the SHA and removes old containers and network before starting new ones, keeping the earlier row and artifacts.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/staging.py#run_staging

- **test_retry_tolerates_nothing_to_remove** (pending) — The earlier run failed before any container existed, and the start phase is repeated (from plan §Implementation Steps).
  - ac: 4
  - sut: run_staging
  - behavior: Not-found cleanup errors are ignored and exactly one app and relay result.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/staging.py#run_staging

- **test_exited_container_fails_with_clear_code** (pending) — The app exits before answering.
  - ac: 4
  - sut: run_staging
  - behavior: The run fails `staging.container_exited` without waiting for the smoke timeout.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/staging.py#run_staging

- **test_lease_exhausted_staging_run_is_cleaned_up** (pending) — A staging lease expires at the last attempt.
  - ac: 4
  - sut: process_next_job
  - behavior: The run is claimed once more so the executor terminates the build and fails it.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/worker.py#process_next_job

- **test_panel_offers_deploy_retry_and_stop_in_english** (pending) — Cover ready, running, failed and cancelled states.
  - ac: 4
  - sut: RunMonitorPanel
  - behavior: Each state shows the correct English control, retry sends an Idempotency-Key, and failures show code and message.
  - entry_point: agent-workspace/apps/web/src/components/run-monitor-panel.tsx#RunMonitorPanel

## AC#5 — No automatic production deployment or merge

- **test_no_flow_merges_or_pushes** (pending) — Inspect all argv from success, failure, retry and cancel.
  - ac: 5
  - sut: run_staging
  - behavior: No command merges, pushes or forces, and gh is used only for `pr view` and `repo clone`.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/staging.py#run_staging

- **test_staging_is_never_queued_automatically** (pending) — Complete an SDLC run and drain the worker.
  - ac: 5
  - sut: process_next_job
  - behavior: No staging run exists until a user starts one.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/worker.py#process_next_job

- **test_panel_does_not_deploy_without_a_click** (pending) — Render and poll a venture ready for staging.
  - ac: 5
  - sut: RunMonitorPanel
  - behavior: No start request is sent by rendering or polling.
  - entry_point: agent-workspace/apps/web/src/components/run-monitor-panel.tsx#RunMonitorPanel

## Missing coverage

- **AC#1 "tested":** the plan builds, deploys and smoke-checks the home page but has no step that runs the generated application's tests, and names no symbol for one.
- **Build-time isolation (from plan §Risks):** `docker build` steps can probably reach the internet, the unauthenticated API and Postgres. No mitigation exists to test, and this leaves the AC#5 authorization guarantee open to a hostile Dockerfile.
- **Real runtime isolation:** internal-network, DNS and host-gateway behavior cannot be proven with a stubbed runner; it depends on the manual check in plan §Risks.
- **Browser access to the local API (from plan §Risks):** the plan has no Origin check or authentication, so only the untrusted-page label is available to test.
