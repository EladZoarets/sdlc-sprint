---
id: T-02
title: Add FastAPI service with health, venture and stage endpoints
owner: ''
status: done
solution: default
depends_on:
- T-01
complexity: XL
complexity_rationale: The whole HTTP surface, session transaction handling and secret-safe
  error handling ship behind one app factory, with about fifty tests including real-process
  restart and server-log checks.
files:
- verb: create
  path: agent-workspace/apps/api/src/agent_workspace_api/__main__.py
- verb: create
  path: agent-workspace/apps/api/src/agent_workspace_api/main.py
- verb: create
  path: agent-workspace/apps/api/src/agent_workspace_api/db.py
- verb: create
  path: agent-workspace/apps/api/src/agent_workspace_api/schemas.py
- verb: create
  path: agent-workspace/apps/api/src/agent_workspace_api/errors.py
- verb: create
  path: agent-workspace/apps/api/src/agent_workspace_api/routes/__init__.py
- verb: create
  path: agent-workspace/apps/api/src/agent_workspace_api/routes/health.py
- verb: create
  path: agent-workspace/apps/api/src/agent_workspace_api/routes/ventures.py
- verb: create
  path: agent-workspace/apps/api/tests/test_health.py
- verb: create
  path: agent-workspace/apps/api/tests/test_ventures_api.py
- verb: create
  path: agent-workspace/apps/api/tests/test_validation_errors.py
- verb: create
  path: agent-workspace/apps/api/tests/test_restart.py
- verb: verify
  path: agent-workspace/apps/api/src/app.ts
- verb: verify
  path: agent-workspace/apps/api/src/server.ts
- verb: verify
  path: agent-workspace/apps/api/test/health.test.ts
definition_of_done:
- GET /health returns exactly 200 {"status":"ok"} with no database dependency, and
  python -m agent_workspace_api applies the PORT fallback 3001 and HOST default 127.0.0.1
- Venture create, list, get and patch and stage list, get and patch-status behave
  as plan Step 7 describes, mounted at the root, with gate decisions refused
- Every error uses the {error:{code,message,details}} envelope, and no submitted value,
  SQL parameter, password or database URL appears in a response or in process logs
- A write is committed before its success response is sent, venture creation with
  its six stages is atomic, and the app never runs migrations on startup
- All tests listed on this task pass with uv run pytest against compose Postgres,
  including the real-process restart tests, and ruff and mypy are clean
tests:
- test_create_venture_returns_201_with_location_and_six_pending_stages
- test_create_venture_without_description_returns_null_description
- test_create_venture_strips_surrounding_whitespace
- test_create_venture_is_atomic_when_stage_creation_fails
- test_write_is_committed_before_success_response
- test_list_ventures_empty_database
- test_list_ventures_paginates_with_cursor
- test_list_ventures_exact_page_boundary_has_no_next_cursor
- test_list_ventures_tie_on_created_at_neither_skips_nor_repeats
- test_list_ventures_default_limit_is_fifty
- test_list_ventures_accepts_limit_boundaries
- test_list_ventures_embeds_stages_in_pipeline_order
- test_get_venture_returns_venture_with_current_stages
- test_get_unknown_venture_returns_404
- test_patch_venture_name_keeps_description_and_advances_updated_at
- test_patch_venture_null_description_clears_it
- test_patch_unknown_venture_returns_404
- test_list_stages_returns_pipeline_order
- test_get_single_stage_by_kind
- test_stage_endpoints_return_404_for_unknown_venture
- test_patch_stage_accepts_every_non_gate_status
- test_patch_stage_same_status_is_idempotent
- test_patch_stage_changes_only_the_target_stage
- test_patch_stage_refuses_gate_decisions
- test_venture_routes_are_not_prefixed_with_api
- test_unsupported_methods_return_405_envelope
- test_health_returns_200_with_status_ok_json
- test_health_unknown_prefixed_and_post_routes
- test_health_reachable_over_real_http
- test_port_resolution_falls_back_to_3001
- test_create_app_returns_independent_instances
- test_data_survives_api_process_restart
- test_updates_survive_api_process_restart
- test_app_startup_does_not_run_migrations
- test_field_errors_are_actionable_and_do_not_echo_input
- test_multiple_invalid_fields_are_all_reported
- test_name_and_description_length_boundaries
- test_blank_name_is_rejected_after_stripping
- test_missing_or_wrong_type_body_returns_422_envelope
- test_malformed_json_returns_422_without_echoing_body
- test_unknown_fields_are_rejected_without_echoing_values
- test_empty_patch_returns_venture_empty_update
- test_patch_explicit_null_name_is_rejected
- test_invalid_stage_status_value_returns_422
- test_invalid_limit_returns_422
- test_tampered_cursor_returns_invalid_cursor
- test_invalid_uuid_and_stage_kind_in_path_return_422
- test_db_unavailable_returns_503_without_leaking_url
- test_health_succeeds_when_database_is_down
- test_database_interface_error_maps_to_503
- test_unhandled_error_returns_500_without_secrets_in_response_or_logs
- test_database_statement_errors_hide_parameters
wave: 1
jira_key: ELA-26
chaos_status: skipped
---

## Scope

Build the FastAPI service on top of the T-01 persistence layer: app factory, entrypoint, database session, schemas, error handling, health and venture/stage routes, with their tests. The Fastify sources and the npm package stay in place until T-03.

## Approach

1. Plan Step 3, runtime part: `db.py` (`pool_pre_ping`, `hide_parameters=True`, `sessionmaker`, `get_session` commit/rollback) and `create_app(settings)` owning and disposing its engine.
2. Plan Step 6: `schemas.py` with `extra="forbid"`, whitespace stripping and length limits.
3. Plan Step 7: `routes/ventures.py` with keyset pagination and the opaque cursor; `routes/health.py`.
4. Plan Step 8: `errors.py` handlers; build field details from `loc`, `type` and `msg` only.
5. `__main__.py` with `resolve_port`, mirroring `server.ts`, and `--reload` support for the T-03 `dev` script.
6. Port the health assertions from `health.test.ts` into `test_health.py`; `POST /health` is now 405.

Two framework behaviours to confirm against the locked versions:

- Recent FastAPI releases run the exit code of a `yield` dependency after the response is sent. `get_session` must commit before the response (for example `Depends(get_session, scope="function")` where supported).
- Starlette re-raises after a catch-all `Exception` handler, so the server may log the traceback with the exception text. Catch unhandled errors where nothing re-raises them (for example a middleware in `errors.py`) and log the class name only.

## Acceptance Criteria

- AC2: the API creates, lists, retrieves and updates ventures and their stage states.
- AC3: data and updates survive an API process restart, proven by automated tests.
- AC4: validation errors are actionable and leak no input or secrets.

## Notes

- Use the app and client fixtures from `conftest.py` (T-01); add any further fixtures in this task's test modules.
- `test_restart.py` is a scope addition: it holds the restart and startup tests the plan places in `test_persistence.py`, which T-01 creates.
- `PORT` and `HOST` keep their current meaning.
- Root `npm test` does not run these tests until T-03; run them with `uv run pytest` from `apps/api`.
