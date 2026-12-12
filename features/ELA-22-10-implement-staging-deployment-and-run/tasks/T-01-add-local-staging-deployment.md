---
id: T-01
title: Add manual local staging deployment with its safety guards
owner: ''
status: done
solution: default
depends_on: []
complexity: XL
complexity_rationale: A new multi-phase step machine that runs untrusted code in Docker,
  plus a migration, worker changes and an API Origin guard, with heavy stubbed testing.
files:
- verb: create
  path: agent-workspace/apps/api/src/agent_workspace_api/staging.py
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/models.py
- verb: create
  path: agent-workspace/apps/api/migrations/versions/0005_staging_deployments.py
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/settings.py
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/research.py
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/worker.py
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/sdlc.py
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/main.py
- verb: verify
  path: agent-workspace/apps/api/src/agent_workspace_api/errors.py
- verb: verify
  path: agent-workspace/apps/api/src/agent_workspace_api/workflow.py
- verb: verify
  path: agent-workspace/apps/api/src/agent_workspace_api/sdlc_runtime.py
- verb: create
  path: agent-workspace/apps/api/tests/test_staging.py
- verb: modify
  path: agent-workspace/apps/api/tests/test_research.py
- verb: modify
  path: agent-workspace/apps/api/tests/test_migrations.py
- verb: modify
  path: agent-workspace/apps/api/tests/test_worker.py
- verb: modify
  path: agent-workspace/apps/api/tests/test_sdlc.py
- verb: modify
  path: agent-workspace/apps/api/tests/test_workflow_api.py
- verb: modify
  path: agent-workspace/README.md
- verb: verify
  path: agent-workspace/apps/web/src/readme-design-status.test.ts
data_changes:
- kind: feature_flag
  target: STAGING_ENABLED
  environments:
  - dev
  rollback: Set to false; running containers are removed by the TTL reaper or cancel.
- kind: setting
  target: STAGING_DOCKER_PATH
  environments:
  - dev
  rollback: Unset it.
- kind: setting
  target: STAGING_WORKSPACE_DIR
  environments:
  - dev
  rollback: Delete the directory.
- kind: setting
  target: STAGING_PROXY_IMAGE
  environments:
  - dev
  rollback: Revert the pin.
- kind: migration_data
  target: staging_deployments
  environments:
  - dev
  rollback: alembic downgrade 0004_sdlc_executions, then remove containers labelled
    agent-workspace.staging and prune their networks.
definition_of_done:
- A manually started staging run resolves the single open product PR, builds, starts
  and smoke-checks it, and is APPROVED on a 2xx; it is disabled by default
- staging_url and smoke_test artifacts are stored on success and on failure, and the
  smoke result states that 'tested' means build-time tests plus the HTTP smoke check
- The generated spec requires the Dockerfile to run the app's automated tests in a
  build step, a single EXPOSE port, GET / returning 2xx without secrets, and non-root
  operation
- POST, PUT, PATCH and DELETE requests with an Origin outside the configured web origins
  are rejected with a fixed error code; requests without Origin still work, and a
  test sends the staged app's origin
- Retry, cancel, TTL reaping and lease exhaustion clean up the build group, containers
  and network, and no flow merges, pushes or starts staging on its own
- Tests use a stubbed ProcessRunner (no real docker, git or gh) and the API test suite
  passes
- README documents the staging settings, isolation limits, the manual isolation check,
  the Origin rule and, next to STAGING_ENABLED, that build-time network access is
  an accepted risk this version does not close
tests:
- test_staging_disabled_by_default_refuses_without_commands
- test_unconfigured_or_unavailable_docker_fails_safely
- test_executor_routes_staging_to_real_flow
- test_resolve_requires_one_open_product_pr
- test_clone_is_pinned_outside_session_workspace
- test_missing_dockerfile_fails
- test_build_argv_grants_no_extra_privileges
- test_app_container_argv_enforces_isolation_flags
- test_app_container_argv_has_no_host_access
- test_relay_publishes_loopback_only_and_is_hardened
- test_network_is_internal_and_relay_attached
- test_subprocess_env_is_path_and_home_only
- test_build_stays_pending_while_alive_without_exhausting_run
- test_build_timeout_and_exhaustion_terminate_build
- test_held_build_lock_terminates_stale_group_and_requeues
- test_missing_image_or_bad_port_count_fails
- test_non_loopback_relay_address_is_rejected
- test_expired_containers_are_reaped_even_with_flag_off
- test_cancel_stops_build_and_containers
- test_generated_spec_states_staging_requirements
- test_staging_deployments_migration_round_trips
- test_successful_smoke_stores_both_artifacts
- test_non_2xx_or_redirect_polls_then_fails
- test_failed_deploy_attaches_both_artifacts
- test_worker_persists_drafts_on_permanent_failure
- test_retry_replaces_previous_deployment
- test_retry_tolerates_nothing_to_remove
- test_exited_container_fails_with_clear_code
- test_lease_exhausted_staging_run_is_cleaned_up
- test_no_flow_merges_or_pushes
- test_staging_is_never_queued_automatically
wave: 0
chaos_status: skipped
---

## Scope

Replace the staging stub with a manually started, locally isolated Docker deployment of the venture's open product PR, including persistence, smoke check, artifacts, retry, cancel and cleanup. It also carries the two binding decisions that make deploying untrusted code acceptable: the spec requires tests in the Docker build, and the API rejects state-changing requests from foreign origins.

## Approach

Follow `plan.md` Implementation Steps 1-11, 13 and the staging part of 16, and its "Decisions after test planning" section.

1. Add the `staging_*` settings and the `staging_deployments` model and migration 0005 (copy the 0004 shape).
2. Write `staging.py`: pure argv builders, then `run_staging` mirroring `sdlc.py#run_sdlc` (resolving, building, starting, smoke_testing), plus `stop` and `reap_expired`.
3. Route STAGING in `research.py#make_executor`; in `worker.py` persist drafts from `PermanentExecutorError`, exempt STAGING from lease-exhaustion failure and call the reaper; extend the cancel hook.
4. Append the staging requirements to `sdlc.py#_Flow.commit_spec`, including that the Dockerfile runs the app's tests in a build step so a failing test fails the build.
5. Add a web-origins setting (there is none today; the dev web app is served on port 5173) and a middleware in `main.py` that rejects POST, PUT, PATCH and DELETE with an unlisted Origin, using the existing error envelope from `errors.py`.
6. Update the README and drop "staging uses a placeholder".

## Acceptance Criteria

- AC1: the generated application is built (running its tests in the build), deployed to an isolated local staging environment and smoke-checked.
- AC2: the staging URL and smoke-test result are stored as venture artifacts, on failure too.
- AC4: a failed deployment can be retried safely through the existing start-run endpoint.
- AC5: nothing deploys to production, merges or pushes, and nothing starts staging automatically.

## Notes

- `test_workflow_api.py` already cancels and force-transitions the staging stage; cancel must run no Docker command when nothing is configured.
- The README "Design status" table is asserted by `readme-design-status.test.ts`; leave it intact.
- `plan.md` marks several items "assumed - confirm at build" (relay digest, worker loop function, artifact kind allowlist, DNS on internal networks).
- Build-time network access stays an accepted risk; do not try to close it here.
