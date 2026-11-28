---
qa_input_hash: 6dd06b70fde95eab063ff8aea9f1e53c1c54c51123548d59cbf1d3c3776aa3b6
---
## AC#1 — Schema and migrations exist for each entity with unique IDs and relationships

- **test_upgrade_head_creates_five_tables_with_named_constraints** (pending) — Upgrading an empty database produces the ventures, stages, artifacts, approvals and runs tables with their named primary key, foreign key, unique and check constraints.
  - ac: 1
  - sut: 0001_initial_venture_schema
  - behavior: After upgrading to head, all five tables and their named constraints exist.
  - entry_point: agent-workspace/apps/api/migrations/versions/0001_initial_venture_schema.py#upgrade

- **test_upgrade_head_creates_lookup_and_keyset_indexes** (pending) — The foreign key indexes and the venture list keyset index are created by the migration (from plan §Implementation Steps).
  - ac: 1
  - sut: 0001_initial_venture_schema
  - behavior: The indexes on the stage_id columns of artifacts, approvals and runs, and on venture created_at plus id, exist after upgrade.
  - entry_point: agent-workspace/apps/api/migrations/versions/0001_initial_venture_schema.py#upgrade

- **test_upgrade_head_creates_no_seed_rows** (pending) — A freshly migrated database holds no data (from plan §Rollback / Config notes).
  - ac: 1
  - sut: 0001_initial_venture_schema
  - behavior: Every venture table is empty immediately after upgrading an empty database.
  - entry_point: agent-workspace/apps/api/migrations/versions/0001_initial_venture_schema.py#upgrade

- **test_models_match_migrations** (pending) — Comparing the ORM metadata with the migrated database finds no drift.
  - ac: 1
  - sut: Base, 0001_initial_venture_schema
  - behavior: The schema comparison between the ORM metadata and the migrated database returns no differences.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/models.py#Base

- **test_all_entities_round_trip_with_relationships** (pending) — A venture, stage, artifact, approval and run are inserted and reloaded in a new session.
  - ac: 1
  - sut: Venture, Stage, Artifact, Approval, Run
  - behavior: Each reloaded record keeps its field values and points to the correct parent record.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/models.py#Venture

- **test_entities_receive_distinct_uuid_ids_by_default** (pending) — Records created without an explicit ID each get their own UUID.
  - ac: 1
  - sut: Venture, Stage, Artifact, Approval, Run
  - behavior: Several inserted records of every entity have non-null UUID primary keys that never repeat.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/models.py#Base

- **test_duplicate_primary_key_is_rejected** (pending) — Inserting a second row with an existing ID fails.
  - ac: 1
  - sut: Venture
  - behavior: A second insert with the same primary key raises an integrity error.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/models.py#Venture

- **test_timestamps_are_server_populated_and_timezone_aware** (pending) — Creation and update timestamps are filled by the database (from plan §Implementation Steps).
  - ac: 1
  - sut: Venture, Stage, Artifact, Approval, Run
  - behavior: Every new record reloads with timezone-aware created_at and updated_at values that the caller did not supply.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/models.py#Base

- **test_nullable_columns_accept_null_and_round_trip** (pending) — Venture description, artifact uri and content, approval comment, and run started_at and finished_at can all be absent.
  - ac: 1
  - sut: Venture, Artifact, Approval, Run
  - behavior: Records saved with those optional fields empty reload with null values and no error.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/models.py#Artifact

- **test_required_columns_reject_null** (pending) — Mandatory fields such as venture name, stage kind and approval decided_by cannot be null.
  - ac: 1
  - sut: Venture, Stage, Approval
  - behavior: Inserting a record with a missing mandatory field raises an integrity error.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/models.py#Approval

- **test_child_rows_require_existing_parent** (pending) — A stage, artifact, approval or run referencing an unknown parent ID is refused.
  - ac: 1
  - sut: Stage, Artifact, Approval, Run
  - behavior: Inserting a child with a nonexistent parent ID raises a foreign key integrity error.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/models.py#Stage

- **test_stage_kind_is_unique_per_venture** (pending) — One venture cannot hold two stages of the same kind, while two ventures each can hold that kind.
  - ac: 1
  - sut: Stage
  - behavior: A duplicate venture and kind pair raises an integrity error, and the same kind under another venture is accepted.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/models.py#Stage

- **test_stage_check_constraints_reject_unknown_kind_and_status** (pending) — The database refuses stage kinds and statuses outside the defined sets.
  - ac: 1
  - sut: Stage
  - behavior: Writing an out-of-set stage kind or status directly to the database raises an integrity error.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/models.py#Stage

- **test_approval_and_run_check_constraints_reject_unknown_values** (pending) — The database refuses an unknown approval decision and an unknown run status.
  - ac: 1
  - sut: Approval, Run
  - behavior: Writing an out-of-set approval decision or run status raises an integrity error.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/models.py#Run

- **test_every_enum_value_is_accepted_by_database** (pending) — Each value of the shared status and kind enums satisfies the migrated check constraints (from plan §Risks).
  - ac: 1
  - sut: StageKind, StageStatus, ApprovalDecision, RunStatus
  - behavior: A row can be stored for every declared enum value against the migrated schema.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/models.py#StageStatus

- **test_cascade_delete_from_venture_removes_all_descendants** (pending) — Deleting a venture row at database level removes its whole tree and leaves other ventures intact.
  - ac: 1
  - sut: Venture, Stage, Artifact, Approval, Run
  - behavior: After one venture is deleted, its stages, artifacts, approvals and runs are gone and another venture's records remain.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/models.py#Venture

- **test_cascade_delete_from_stage_removes_its_records** (pending) — Deleting a single stage removes only that stage's artifacts, approvals and runs.
  - ac: 1
  - sut: Stage, Artifact, Approval, Run
  - behavior: After a stage is deleted, its children are gone while the venture and sibling stages remain.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/models.py#Stage

## AC#2 — API creates, lists, retrieves and updates ventures and their stage states

- **test_create_venture_returns_201_with_location_and_six_pending_stages** (pending) — Creating a valid venture returns the new resource with all pipeline stages.
  - ac: 2
  - sut: create_app, VentureCreate, VentureOut
  - behavior: The response is 201 with a matching Location header, a UUID id, and six pending stages ordered research, prd, architecture, sdlc_run, staging, change_request.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/main.py#create_app

- **test_create_venture_without_description_returns_null_description** (pending) — The description is optional on creation.
  - ac: 2
  - sut: VentureCreate, VentureOut
  - behavior: Creating with the description omitted or null returns 201 with a null description.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/schemas.py#VentureCreate

- **test_create_venture_strips_surrounding_whitespace** (pending) — Leading and trailing whitespace is removed before storage.
  - ac: 2
  - sut: VentureCreate
  - behavior: A padded name is returned and persisted without the surrounding whitespace.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/schemas.py#VentureCreate

- **test_create_venture_is_atomic_when_stage_creation_fails** (pending) — A failure while writing stages leaves no partial venture behind (from plan §Implementation Steps).
  - ac: 2
  - sut: create_app, get_session
  - behavior: When a stage insert fails during creation, the request returns an error and neither the venture nor any stage is stored.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/db.py#get_session

- **test_write_is_committed_before_success_response** (pending) — A success status is only reported for data that is already durable, since commit happens in the session dependency (from plan §Implementation Steps).
  - ac: 2
  - sut: get_session
  - behavior: A forced commit failure yields an error response rather than 201 or 200, and a successful write is readable by a separate session as soon as the response arrives.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/db.py#get_session

- **test_list_ventures_empty_database** (pending) — Listing with no ventures returns an empty page.
  - ac: 2
  - sut: create_app, VentureList
  - behavior: The response is 200 with no items and a null next_cursor.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/schemas.py#VentureList

- **test_list_ventures_paginates_with_cursor** (pending) — Three ventures read with a limit of two span two pages in creation order.
  - ac: 2
  - sut: create_app, VentureList
  - behavior: The first page has two items and a cursor, and the second has the remaining item with a null next_cursor.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/main.py#create_app

- **test_list_ventures_exact_page_boundary_has_no_next_cursor** (pending) — When the item count equals the limit there is no further page (from plan §Risks).
  - ac: 2
  - sut: VentureList
  - behavior: Listing exactly limit ventures returns all of them with a null next_cursor.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/schemas.py#VentureList

- **test_list_ventures_tie_on_created_at_neither_skips_nor_repeats** (pending) — Ventures sharing one creation timestamp are paged by ID tie-break (from plan §Risks).
  - ac: 2
  - sut: create_app, Venture
  - behavior: Walking pages of size one over ventures with identical created_at returns each exactly once in ascending ID order.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/main.py#create_app

- **test_list_ventures_default_limit_is_fifty** (pending) — Omitting the limit applies the default page size.
  - ac: 2
  - sut: create_app, VentureList
  - behavior: With fifty-one ventures and no limit, the first page has fifty items and a cursor.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/main.py#create_app

- **test_list_ventures_accepts_limit_boundaries** (pending) — The smallest and largest allowed limits work.
  - ac: 2
  - sut: create_app
  - behavior: Requests with limit 1 and limit 200 both return 200 with a page no larger than the limit.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/main.py#create_app

- **test_list_ventures_embeds_stages_in_pipeline_order** (pending) — Listed ventures carry their own stages in pipeline order.
  - ac: 2
  - sut: VentureOut
  - behavior: Every listed venture includes only its own six stages in pipeline order, even after some stages were updated.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/schemas.py#VentureOut

- **test_get_venture_returns_venture_with_current_stages** (pending) — Retrieving a known venture shows its stored fields and stage states.
  - ac: 2
  - sut: create_app, VentureOut
  - behavior: The response is 200 with the venture fields and stages reflecting the latest status updates.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/main.py#create_app

- **test_get_unknown_venture_returns_404** (pending) — A well-formed but unknown ID is not found.
  - ac: 2
  - sut: create_app
  - behavior: The response is 404 with error code venture.not_found.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/main.py#create_app

- **test_patch_venture_name_keeps_description_and_advances_updated_at** (pending) — A partial update changes only the supplied field.
  - ac: 2
  - sut: VentureUpdate, Venture
  - behavior: The name changes, the description and created_at stay the same, updated_at advances, and a later read shows the same result.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/schemas.py#VentureUpdate

- **test_patch_venture_null_description_clears_it** (pending) — An explicit null description removes the stored value.
  - ac: 2
  - sut: VentureUpdate
  - behavior: The response and a later read show a null description with the name unchanged.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/schemas.py#VentureUpdate

- **test_patch_unknown_venture_returns_404** (pending) — Updating a missing venture creates nothing.
  - ac: 2
  - sut: create_app
  - behavior: The response is 404 venture.not_found and the venture count is unchanged.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/main.py#create_app

- **test_list_stages_returns_pipeline_order** (pending) — The stage list follows the pipeline rather than alphabetical or update order.
  - ac: 2
  - sut: create_app
  - behavior: After updating a middle stage, the list still returns the six stages in pipeline order.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/main.py#create_app

- **test_get_single_stage_by_kind** (pending) — One stage is retrievable by its kind.
  - ac: 2
  - sut: create_app
  - behavior: The response is 200 with the requested kind and its current status for that venture.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/main.py#create_app

- **test_stage_endpoints_return_404_for_unknown_venture** (pending) — List, get and patch of stages under a missing venture are not found.
  - ac: 2
  - sut: create_app
  - behavior: Each of the three stage requests for an unknown venture ID returns a 404 error envelope.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/main.py#create_app

- **test_patch_stage_accepts_every_non_gate_status** (pending) — Pending, in_progress, awaiting_approval, failed and cancelled are all settable with no transition rules.
  - ac: 2
  - sut: StageStatusUpdate
  - behavior: Each non-gate status is accepted from any prior status with 200 and is persisted.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/schemas.py#StageStatusUpdate

- **test_patch_stage_same_status_is_idempotent** (pending) — Repeating a status update succeeds.
  - ac: 2
  - sut: create_app, StageStatusUpdate
  - behavior: Sending the same status twice returns 200 both times and the stored status is unchanged.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/main.py#create_app

- **test_patch_stage_changes_only_the_target_stage** (pending) — An update is scoped to one venture and one kind.
  - ac: 2
  - sut: create_app
  - behavior: Sibling stages and the same kind on another venture keep their statuses.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/main.py#create_app

- **test_patch_stage_refuses_gate_decisions** (pending) — The endpoint cannot be used to approve or reject a gate (from plan §Risks).
  - ac: 2
  - sut: StageStatusUpdate, create_app
  - behavior: Setting approved or rejected returns 422 stage.gate_decision_not_allowed with a message pointing at the approval flow, and the stored status is unchanged.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/main.py#create_app

- **test_venture_routes_are_not_prefixed_with_api** (pending) — Routes mount at the root so the web proxy, which strips the prefix, resolves them (from plan §Risks).
  - ac: 2
  - sut: create_app
  - behavior: The ventures path answers at the root while the same path under the api prefix returns 404 route.not_found.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/main.py#create_app

- **test_unsupported_methods_return_405_envelope** (pending) — Delete requests on ventures and stages are not offered.
  - ac: 2
  - sut: create_app
  - behavior: A DELETE on an existing venture or stage returns 405 route.method_not_allowed and the record remains.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/main.py#create_app

- **test_health_returns_200_with_status_ok_json** (pending) — The replacement service keeps the health contract the web client relies on (from plan §Risks).
  - ac: 2
  - sut: create_app
  - behavior: GET /health returns 200 JSON whose body is exactly the status ok object, without the error envelope.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/main.py#create_app

- **test_health_unknown_prefixed_and_post_routes** (pending) — Unknown paths, the prefixed health path and a POST to health behave as the plan pins them.
  - ac: 2
  - sut: create_app
  - behavior: An unknown path and the api-prefixed health path return 404 route.not_found, and POST /health returns 405.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/main.py#create_app

- **test_health_reachable_over_real_http** (pending) — The service started as a process listens on the requested port.
  - ac: 2
  - sut: create_app, resolve_port
  - behavior: A server subprocess started on a free port answers GET /health with 200.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/__main__.py#resolve_port

- **test_port_resolution_falls_back_to_3001** (pending) — Empty or non-numeric port values use the default and numeric values are honoured.
  - ac: 2
  - sut: resolve_port
  - behavior: Empty and non-numeric inputs resolve to 3001, and a numeric input resolves to that number.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/__main__.py#resolve_port

- **test_create_app_returns_independent_instances** (pending) — Each factory call owns its own application and engine, and shutting one down leaves the other working.
  - ac: 2
  - sut: create_app
  - behavior: Two instances have distinct engines, and after the first shuts down and disposes its engine the second still serves database requests.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/main.py#create_app

## AC#3 — Data survives API restart, with automated CRUD and migration tests

- **test_data_survives_api_process_restart** (pending) — A venture created through one server process is read through a second one after the first terminates (from plan §Risks).
  - ac: 3
  - sut: create_app
  - behavior: After a real process restart, the venture is returned with the same ID, fields and six stages.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/main.py#create_app

- **test_updates_survive_api_process_restart** (pending) — Venture edits and stage status changes made before a restart remain afterwards.
  - ac: 3
  - sut: create_app, get_session
  - behavior: The restarted process returns the patched name, description and stage status.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/db.py#get_session

- **test_app_startup_does_not_run_migrations** (pending) — Starting the application leaves the schema alone (from plan §At a Glance).
  - ac: 3
  - sut: create_app
  - behavior: Starting and stopping the app against an unmigrated database creates no tables.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/main.py#create_app

- **test_upgrade_head_on_current_database_preserves_data** (pending) — Re-running the migration on an up-to-date database is harmless.
  - ac: 3
  - sut: 0001_initial_venture_schema
  - behavior: A second upgrade to head succeeds and existing rows are unchanged.
  - entry_point: agent-workspace/apps/api/migrations/versions/0001_initial_venture_schema.py#upgrade

- **test_downgrade_then_upgrade_round_trip** (pending) — The revision is reversible, including when tables hold related rows.
  - ac: 3
  - sut: 0001_initial_venture_schema
  - behavior: Downgrading to base removes all five tables without dependency errors, and upgrading to head succeeds again.
  - entry_point: agent-workspace/apps/api/migrations/versions/0001_initial_venture_schema.py#downgrade

- **test_ci_steps_order_and_guard_last** (pending) — CI installs the Python toolchain and runs the checks in the planned order.
  - ac: 3
  - sut: verify job in ci.yml
  - behavior: The first nine steps match the planned list including uv setup, locked sync and test, and the guard step is last.
  - entry_point: agent-workspace/.github/workflows/ci.yml#verify

- **test_ci_provides_postgres_for_tests** (pending) — The CI job supplies the database the CRUD and migration tests need.
  - ac: 3
  - sut: verify job in ci.yml
  - behavior: The job declares a Postgres 16 service with a health check and sets TEST_DATABASE_URL to its test database.
  - entry_point: agent-workspace/.github/workflows/ci.yml#verify

- **test_ci_guard_pass_fail_lookalikes** (pending) — The ported guard keeps its pass and fail behaviour (from plan §Risks).
  - ac: 3
  - sut: verify job guard step
  - behavior: The guard succeeds on a clean repository and on lookalike names, and fails when a forbidden directory is present.
  - entry_point: agent-workspace/.github/workflows/ci.yml#verify

- **test_root_workspace_and_api_shim_scripts** (pending) — The npm shim keeps root scripts and the web test contract wired to the Python commands (from plan §Risks).
  - ac: 3
  - sut: apps/api package.json scripts
  - behavior: The root workspaces and aggregate scripts are unchanged, and the shim keeps its package name and defines dev, lint, typecheck, test and migrate with no dependencies.
  - entry_point: agent-workspace/apps/api/package.json#scripts

## AC#4 — Payload validation produces actionable errors, without leaking secrets

- **test_field_errors_are_actionable_and_do_not_echo_input** (pending) — An over-long name containing a secret marker is reported by location without repeating it.
  - ac: 4
  - sut: create_app, VentureCreate
  - behavior: The response is 422 request.invalid with a field entry holding the name location, type and message, no input, url or ctx keys, and no secret marker anywhere.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/main.py#create_app

- **test_multiple_invalid_fields_are_all_reported** (pending) — Each failing field gets its own entry.
  - ac: 4
  - sut: create_app, VentureCreate
  - behavior: A payload with a missing name and an over-long description returns details listing both locations.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/schemas.py#VentureCreate

- **test_name_and_description_length_boundaries** (pending) — Limits apply exactly at their edges.
  - ac: 4
  - sut: VentureCreate, VentureUpdate
  - behavior: A name of 1 or 200 characters and a description of 5000 are accepted, while a name of 201 or a description of 5001 returns 422 naming the field on both create and patch.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/schemas.py#VentureCreate

- **test_blank_name_is_rejected_after_stripping** (pending) — Empty and whitespace-only names fail on create and patch (from plan §Risks).
  - ac: 4
  - sut: VentureCreate, VentureUpdate
  - behavior: The response is 422 naming the name field and nothing is stored or changed.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/schemas.py#VentureCreate

- **test_missing_or_wrong_type_body_returns_422_envelope** (pending) — An absent body, a non-object body, a missing name and a non-string name are rejected.
  - ac: 4
  - sut: create_app, VentureCreate
  - behavior: Each case returns 422 request.invalid with a field location and no echoed value.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/main.py#create_app

- **test_malformed_json_returns_422_without_echoing_body** (pending) — Broken JSON containing a secret marker is not reflected back.
  - ac: 4
  - sut: create_app
  - behavior: The response is a 422 error envelope that contains neither the raw body nor the marker.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/main.py#create_app

- **test_unknown_fields_are_rejected_without_echoing_values** (pending) — Extra properties on create, venture patch and stage patch are refused.
  - ac: 4
  - sut: VentureCreate, VentureUpdate, StageStatusUpdate
  - behavior: Each request returns 422 identifying the extra field, omits its value, and writes nothing.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/schemas.py#VentureCreate

- **test_empty_patch_returns_venture_empty_update** (pending) — A patch with no fields is an error (from plan §Risks).
  - ac: 4
  - sut: VentureUpdate
  - behavior: An empty object body returns 422 venture.empty_update and updated_at does not change.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/schemas.py#VentureUpdate

- **test_patch_explicit_null_name_is_rejected** (pending) — The name cannot be cleared, even alongside a valid description.
  - ac: 4
  - sut: VentureUpdate
  - behavior: The response is 422 naming the name field and neither field is changed.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/schemas.py#VentureUpdate

- **test_invalid_stage_status_value_returns_422** (pending) — A missing, null or unknown status is rejected without repeating the input.
  - ac: 4
  - sut: StageStatusUpdate
  - behavior: The response is 422 naming the status field, without the submitted value, and the stage is unchanged.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/schemas.py#StageStatusUpdate

- **test_invalid_limit_returns_422** (pending) — Limits of zero, 201, negative or non-numeric are rejected.
  - ac: 4
  - sut: create_app
  - behavior: Each request returns 422 with a location naming the limit parameter.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/main.py#create_app

- **test_tampered_cursor_returns_invalid_cursor** (pending) — Cursors that are not base64url, lack the separator, or carry a bad timestamp or bad UUID are refused (from plan §Risks).
  - ac: 4
  - sut: create_app
  - behavior: Every variant returns 422 pagination.invalid_cursor, never a server error, and does not echo the cursor.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/main.py#create_app

- **test_invalid_uuid_and_stage_kind_in_path_return_422** (pending) — Malformed venture IDs and unknown stage kinds are validation errors.
  - ac: 4
  - sut: create_app
  - behavior: The response is 422 request.invalid with a location naming the offending path parameter.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/main.py#create_app

- **test_db_unavailable_returns_503_without_leaking_url** (pending) — An app pointed at a closed port with a known password fails safely.
  - ac: 4
  - sut: create_app, Settings
  - behavior: Venture requests return 503 database.unavailable, and neither the response nor captured logs contain the password or connection URL.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/main.py#create_app

- **test_health_succeeds_when_database_is_down** (pending) — Health has no database dependency (from plan §Risks).
  - ac: 4
  - sut: create_app
  - behavior: With an unreachable database, GET /health still returns 200 with status ok.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/main.py#create_app

- **test_database_interface_error_maps_to_503** (pending) — A driver interface error is treated like an outage.
  - ac: 4
  - sut: create_app
  - behavior: An interface error raised during a request returns 503 database.unavailable with a generic message.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/main.py#create_app

- **test_unhandled_error_returns_500_without_secrets_in_response_or_logs** (pending) — An unexpected exception whose text holds a secret marker is hidden, including from any server-level traceback logging (from plan §Risks).
  - ac: 4
  - sut: create_app
  - behavior: A real server returns 500 internal.error, and neither the body nor the process log output contains the marker, while the log names the exception class.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/main.py#create_app

- **test_database_statement_errors_hide_parameters** (pending) — A database error from the application engine does not render bound values (from plan §Risks).
  - ac: 4
  - sut: create_app, get_session
  - behavior: A failing statement carrying a secret parameter produces an error response and log output without that value.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/db.py#get_session

- **test_settings_never_render_database_password** (pending) — Printing or serialising settings masks the connection URL.
  - ac: 4
  - sut: Settings
  - behavior: The string, representation and dumped forms of settings built with a known password do not contain it.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/settings.py#Settings

## Missing coverage

All four ACs have at least one skeleton. The behaviors below are not covered because `plan.md` does not resolve a symbol or does not pin the expected outcome.

- **Gitignore entries (AC#3 support):** `plan.md` plans a check that `.sdlc-runtime/`, `coverage/`, `.venv/` and `__pycache__/` are ignored and `.env.example` is not, but `.gitignore` has no symbol for an entry point.
- **Alembic URL source and secret safety (AC#1, AC#4):** `migrations/env.py` reads the URL from settings or from a passed connection, but the plan names no symbol in it. Behavior with a percent-encoded password, and whether a failed migration command prints the URL, are untested here.
- **Test setup failure message (AC#3):** the plan says the test setup fails fast without printing the URL when Postgres is unreachable, but names no symbol in `conftest.py`.
- **Local compose database (AC#3):** creation of both databases by `compose.yaml` is marked assumed in the plan and has no resolvable symbol; HOST default `127.0.0.1` likewise has no named symbol and relies on review or a build-time symbol.
- **Web consumer contract:** the unchanged `apps/web` test and the `fetchHealth` client are verify-only in the plan and need no new skeleton.
- **NUL characters in text fields (AC#4):** Postgres rejects them in text columns and the plan defines no validation, so they would likely surface as a 500. The expected status and error code are not specified.
- **Secret-like unknown field names (AC#4):** the field location of an extra property repeats the key name. The plan does not say whether keys must be masked.
- **Unknown stage kind status code (AC#2, AC#4):** the plan's route list says single-stage reads return 200 or 404, while its test table expects 422 for an unknown kind. Skeletons follow the test table; the 404 error code for a missing stage is not named.
- **Whitespace-only description (AC#2):** stripping would leave an empty string; the plan does not say whether it is stored as empty or null.
