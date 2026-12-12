---
id: T-01
title: Add workflow engine models and migration 0002
owner: ''
status: done
solution: default
depends_on: []
complexity: M
complexity_rationale: Additive schema delta in two files that must match exactly under
  compare_type/compare_server_default; Identity, JSONB and partial unique index are
  the drift risk.
files:
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/models.py
- verb: create
  path: agent-workspace/apps/api/migrations/versions/0002_workflow_engine.py
- verb: modify
  path: agent-workspace/apps/api/tests/test_migrations.py
- verb: modify
  path: agent-workspace/apps/api/tests/test_persistence.py
data_changes:
- kind: migration_data
  target: 0002_workflow_engine
  environments:
  - dev
  - staging
  - prod
  rollback: alembic downgrade 0001_initial_venture_schema (drops audit_events and
    the new runs/artifacts columns; audit history and run error data are lost)
definition_of_done:
- models.py defines AuditEventType, the new Run columns/constraints (attempt, idempotency_key,
  lease_expires_at, error_code, error_message, uq_runs_stage_id_idempotency_key, partial
  uq_runs_stage_id_active), Artifact.run_id with uq_artifacts_run_id_kind, and the
  AuditEvent model with identity sequence and ix_audit_events_venture_id_sequence
- Migration 0002_workflow_engine upgrades from 0001_initial_venture_schema and downgrades
  cleanly in reverse order, with op.f() names matching NAMING_CONVENTION
- 'test_migrations.py and test_persistence.py tests pass: test_models_match_migrations
  shows no diff, TABLES includes audit_events, round trip keeps data, partial unique
  and (run_id, kind) uniqueness are enforced by the DB'
- The full existing pytest suite, ruff and mypy --strict stay green
tests:
- test_migration_0002_models_match_and_round_trip
- test_migration_0002_creates_named_constraints_and_indexes
- test_persistence_new_columns_required_enums_and_cascades
- test_partial_unique_index_allows_one_active_run_per_stage
- test_artifact_unique_per_run_and_kind
wave: 0
chaos_status: skipped
---

## Scope

Add the persisted state that the workflow engine needs: run job columns, the artifact-to-run link and the `audit_events` table, in both the SQLAlchemy models and Alembic migration `0002_workflow_engine`. Update the migration and persistence tests so the schema is pinned. No behaviour code (workflow, worker, routes) is in this task.

## Approach

Follow plan.md Implementation Steps 1 and 2.

1. `models.py`: add `AuditEventType(StrEnum)` with `stage.transitioned`, `run.queued`, `run.started`, `run.succeeded`, `run.attempt_failed`, `run.failed`, `run.cancelled`, `approval.recorded`. Extend `Run` with `attempt` (int, `server_default="0"`, not null), `idempotency_key` (`String(200)`), `lease_expires_at`, `error_code` (`String(100)`), `error_message` (`String(500)`), `UniqueConstraint("stage_id", "idempotency_key")` and partial unique `Index("uq_runs_stage_id_active", "stage_id", unique=True, postgresql_where=status IN ('queued','running'))`. Extend `Artifact` with nullable `run_id` FK to `runs.id` ON DELETE CASCADE and `UniqueConstraint("run_id", "kind")`. Add `AuditEvent(Entity)` (table `audit_events`) with `sequence` (`BigInteger`, `Identity()`, unique), `venture_id` (FK CASCADE, not null), `stage_id`/`run_id` (FK CASCADE, nullable), `event_type` via `checked_enum(AuditEventType, "event_type", 64)`, `actor` (`String(200)`), `from_status`/`to_status` (`String(32)`, nullable), `error_code` (`String(100)`, nullable), `details` (`JSONB`, Python `default=dict`, no server default), and `Index("ix_audit_events_venture_id_sequence", "venture_id", "sequence")`.
2. `0002_workflow_engine.py` (`down_revision = "0001_initial_venture_schema"`): `add_column` for runs and artifacts (`attempt` uses `server_default=sa.text("0")`), create constraints/index with `op.f()` names, then `create_table("audit_events")` using local copies of `entity_columns`, `parent_constraint` and `one_of` (Alembic revisions cannot import each other). `downgrade()` drops in reverse.
3. Run `test_models_match_migrations` first to catch server-default or type drift.
4. `test_migrations.py`: add `audit_events` to `TABLES`, add expected constraint/index names, extend the round trip to cover 0002 (downgrade to 0001 then upgrade keeps venture data).
5. `test_persistence.py`: extend required-column, enum-acceptance and cascade tests; add the partial-unique-index and artifact `(run_id, kind)` uniqueness tests.

## Acceptance Criteria

- AC1: stage transitions and audit events have persistent storage (`audit_events`, ordered by identity `sequence`).
- AC2: the DB itself refuses a second active run per stage and duplicate artifacts per `(run_id, kind)`; idempotency keys are unique per stage.
- AC4: run error code/message columns and audit event storage exist for structured, queryable errors.

## Notes

- `clean_database` in `conftest.py` truncates `Base.metadata.sorted_tables`, so the new table is cleaned automatically; no conftest change here.
- The new Run columns are nullable or defaulted, so existing code that inserts `Run` rows keeps working.
