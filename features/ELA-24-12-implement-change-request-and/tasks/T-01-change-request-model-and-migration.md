---
id: T-01
title: Add the change request model and migration 0007
owner: ''
status: done
solution: default
depends_on: []
complexity: M
complexity_rationale: A migration that swaps a uniqueness rule on a populated table
  and must downgrade cleanly.
files:
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/models.py
- verb: create
  path: agent-workspace/apps/api/migrations/versions/0007_change_requests.py
- verb: modify
  path: agent-workspace/apps/api/tests/test_migrations.py
- verb: verify
  path: agent-workspace/apps/api/migrations/versions/0004_sdlc_executions.py
data_changes:
- kind: migration_data
  target: 0007_change_requests
  environments:
  - dev
  - staging
  - prod
  rollback: alembic downgrade 0006_run_cost (deletes change-request executions and
    rows, then restores UNIQUE(venture_id))
definition_of_done:
- ChangeRequest model and table exist with the plan's columns plus a nullable ended_at,
  and both uniqueness rules (one number per venture, one active change per venture)
- sdlc_executions has a nullable unique change_request_id and a partial unique index
  for the first delivery in place of uq_sdlc_executions_venture_id
- Migration tests cover upgrade with an existing execution row, the new uniqueness
  rules, and downgrade then re-upgrade with change data
tests:
- test_migration_preserves_existing_execution
- test_migration_uniqueness_rules
- test_migration_downgrade_with_change_data
wave: 0
chaos_status: skipped
---

## Scope

The schema for change requests: the `ChangeRequestStatus` enum, the `ChangeRequest` model, the `SdlcExecution` changes and migration `0007_change_requests`. No behaviour changes.

## Approach

Follow `plan.md` Implementation Steps 1 and 2. The old constraint is named `uq_sdlc_executions_venture_id` (`0004_sdlc_executions.py`), not the name the plan assumed. `0007` revises `0006_run_cost`.

Add one column the plan does not list, `ended_at` (nullable). The binding decision that metrics are bounded by a change's terminal time needs it: `live_at` covers only live changes.

## Acceptance Criteria

- AC1 and AC5: a change and its timestamps can be stored per venture.
- AC4: existing execution rows survive with `change_request_id` NULL.
