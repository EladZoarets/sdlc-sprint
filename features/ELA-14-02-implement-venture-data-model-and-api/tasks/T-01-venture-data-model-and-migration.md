---
id: T-01
title: Add Python project, venture data model and initial migration
owner: ''
status: done
solution: default
depends_on: []
complexity: L
complexity_rationale: First Python project in the repo, with five related entities,
  a hand-written migration that must match the ORM exactly, and tests that need a
  real Postgres.
files:
- verb: create
  path: agent-workspace/apps/api/pyproject.toml
- verb: create
  path: agent-workspace/apps/api/uv.lock
- verb: create
  path: agent-workspace/apps/api/.python-version
- verb: create
  path: agent-workspace/apps/api/.env.example
- verb: create
  path: agent-workspace/apps/api/alembic.ini
- verb: create
  path: agent-workspace/apps/api/migrations/env.py
- verb: create
  path: agent-workspace/apps/api/migrations/script.py.mako
- verb: create
  path: agent-workspace/apps/api/migrations/versions/0001_initial_venture_schema.py
- verb: create
  path: agent-workspace/apps/api/src/agent_workspace_api/__init__.py
- verb: create
  path: agent-workspace/apps/api/src/agent_workspace_api/settings.py
- verb: create
  path: agent-workspace/apps/api/src/agent_workspace_api/models.py
- verb: create
  path: agent-workspace/apps/api/tests/conftest.py
- verb: create
  path: agent-workspace/apps/api/tests/test_persistence.py
- verb: create
  path: agent-workspace/apps/api/tests/test_migrations.py
- verb: create
  path: agent-workspace/compose.yaml
- verb: modify
  path: agent-workspace/.gitignore
data_changes:
- kind: migration_data
  target: 0001_initial_venture_schema
  environments:
  - dev
  - ci
  rollback: uv run alembic downgrade base
- kind: setting
  target: DATABASE_URL
  environments:
  - dev
  rollback: Unset to fall back to the local compose default
- kind: setting
  target: TEST_DATABASE_URL
  environments:
  - dev
  - ci
  rollback: Remove from the local .env and the CI job env
definition_of_done:
- apps/api is a uv project (Python 3.12) declaring every runtime and dev dependency
  from plan Step 1, with ruff, mypy and pytest configured and uv.lock committed
- Venture, Stage, Artifact, Approval and Run models and revision 0001_initial_venture_schema
  create five tables with UUID keys, named constraints, cascading FKs and the planned
  indexes; downgrade() removes them; no seed rows
- docker compose up -d postgres provides both agent_workspace and agent_workspace_test
  databases; .env.example documents DATABASE_URL, PORT, HOST and TEST_DATABASE_URL;
  .gitignore covers the Python caches and .venv
- Persistence and migration tests listed on this task pass with uv run pytest against
  compose Postgres, and uv run ruff check, ruff format --check and mypy src tests
  are clean
- When Postgres is unreachable the test setup fails fast with an actionable message
  that does not print the database URL
- The existing npm lint, typecheck, build and test commands still pass with the Fastify
  package untouched
tests:
- test_upgrade_head_creates_five_tables_with_named_constraints
- test_upgrade_head_creates_lookup_and_keyset_indexes
- test_upgrade_head_creates_no_seed_rows
- test_models_match_migrations
- test_all_entities_round_trip_with_relationships
- test_entities_receive_distinct_uuid_ids_by_default
- test_duplicate_primary_key_is_rejected
- test_timestamps_are_server_populated_and_timezone_aware
- test_nullable_columns_accept_null_and_round_trip
- test_required_columns_reject_null
- test_child_rows_require_existing_parent
- test_stage_kind_is_unique_per_venture
- test_stage_check_constraints_reject_unknown_kind_and_status
- test_approval_and_run_check_constraints_reject_unknown_values
- test_every_enum_value_is_accepted_by_database
- test_cascade_delete_from_venture_removes_all_descendants
- test_cascade_delete_from_stage_removes_its_records
- test_upgrade_head_on_current_database_preserves_data
- test_downgrade_then_upgrade_round_trip
- test_settings_never_render_database_password
wave: 0
jira_key: ELA-25
chaos_status: skipped
---

## Scope

Create the Python project alongside the existing Fastify sources and deliver the persistence layer: settings, typed ORM entities, the first Alembic revision, local Postgres, and the test harness. No HTTP code, no `db.py`, and no change to the npm package; T-02 adds the service and T-03 performs the cutover.

## Approach

1. Plan Step 1: `pyproject.toml` (`requires-python = ">=3.12,<3.13"`, src layout with a build system so the package imports), `.python-version`, `uv.lock`. Declare all dependencies now, including fastapi, uvicorn and httpx, because T-02 does not own `pyproject.toml`. Exact pins are assumed and confirmed at build.
2. Plan Step 3, settings part only: `Settings` with `database_url: SecretStr`, the compose default and `env_file=".env"`.
3. Plan Step 4: `models.py` with the naming-convention metadata, `StrEnum`s, columns, constraints, cascades and indexes.
4. Plan Step 5: `alembic.ini`, `env.py` (URL from `Settings`, or `config.attributes["connection"]`), template, and the hand-written reversible revision.
5. Plan Step 10: `compose.yaml` (Postgres 16, named volume, both databases), `.env.example`, Python entries in `.gitignore`.
6. `conftest.py`: test database URL, migrate-once session fixture, per-test truncate, and the app and client fixtures T-02 consumes. Those two fixtures must resolve `create_app` lazily (for example `importlib.import_module("agent_workspace_api.main")`) and pass `Settings` with the test URL to `create_app(settings)`, entering the lifespan, so that this task's tests and mypy pass before `main.py` exists.

## Acceptance Criteria

- AC1: schema and migrations exist for each entity with unique IDs and relationships.
- AC3 (part): automated migration tests cover upgrade, downgrade round trip, re-upgrade with data and model drift.
- AC4 (part): settings never render the database password.

## Notes

- `test_settings_never_render_database_password` lives in `test_persistence.py`, because `test_validation_errors.py` belongs to T-02.
- The process-restart tests the plan places in `test_persistence.py` need the running app, so T-02 owns them in a separate file.
- Migration tests that downgrade must leave the shared test database at head.
- Root `npm test` does not run the Python tests until T-03; run them with `uv run pytest` from `apps/api`.
- A compose init SQL file, if needed for the second database, is a scope addition.
