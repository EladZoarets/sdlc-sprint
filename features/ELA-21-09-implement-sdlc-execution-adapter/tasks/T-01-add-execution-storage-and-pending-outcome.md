---
id: T-01
title: Add SDLC execution storage, settings and the pending worker outcome
owner: ''
status: done
solution: default
depends_on: []
complexity: M
complexity_rationale: A schema migration plus a change to the shared job-claim loop,
  which needs database-backed tests.
files:
- verb: create
  path: agent-workspace/apps/api/migrations/versions/0004_sdlc_executions.py
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/models.py
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/worker.py
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/settings.py
- verb: modify
  path: agent-workspace/apps/api/tests/test_worker.py
- verb: modify
  path: agent-workspace/apps/api/tests/test_migrations.py
data_changes:
- kind: migration_data
  target: sdlc_executions
  environments:
  - dev
  rollback: alembic downgrade 0003_artifact_versions
- kind: feature_flag
  target: SDLC_EXECUTION_ENABLED
  environments:
  - dev
  rollback: set false
- kind: setting
  target: SDLC_GITHUB_OWNER
  environments:
  - dev
  rollback: unset (disables execution)
- kind: setting
  target: SDLC_WORKSPACE_DIR
  environments:
  - dev
  rollback: delete the directory
- kind: setting
  target: SDLC_NETWORK_ALLOW
  environments:
  - dev
  rollback: revert the default
definition_of_done:
- Migration 0004 creates sdlc_executions and runs.next_poll_at, downgrades cleanly,
  and the models match it
- ExecutorPending requeues the run with next_poll_at without counting an attempt or
  recording an event, and a due poll keeps started_at
- All sdlc_* settings exist, execution is off by default, and command timeout and
  poll interval are validated to be below run_lease_seconds
- Tests cover the pending requeue, the poll claim, the lease validator and the 0004
  round trip, and the existing worker and migration tests pass
tests:
- test_migration_0004_upgrades_and_downgrades
- test_pending_requeues_without_attempt_or_event
- test_poll_claim_keeps_start_and_attempt
wave: 0
chaos_status: skipped
---

## Scope

The foundation the adapter stands on: the `sdlc_executions` table and `runs.next_poll_at`, the `sdlc_*` settings, and the worker's "still running, check again later" outcome. No executor behaviour yet.

## Approach

1. Add `0004_sdlc_executions` (revises `0003_artifact_versions`) and `models.py#SdlcExecution` with the columns in plan.md Implementation Step 1, `phase` as `checked_enum`, and a unique `venture_id`. Add nullable `Run.next_poll_at`.
2. Add `worker.py#ExecutorPending(retry_after_seconds)` per Implementation Step 2. Leave the stale-attempt and obsolete-stage checks unchanged.
3. Add the settings from Step 3 and the Rollback / Config notes, including the lease validator that mirrors the existing `*_timeout_below_lease` validators.
4. Add the new table to `TABLES` in `test_migrations.py`.

## Acceptance Criteria

- AC3: there is one correlated execution record per venture.
- AC4: a long run does not block other jobs or consume attempts.
- AC5: execution is off by default.
