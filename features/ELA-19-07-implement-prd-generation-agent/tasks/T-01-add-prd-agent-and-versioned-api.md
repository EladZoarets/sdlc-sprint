---
id: T-01
title: Add PRD agent, versioned PRD storage and decision API
owner: ''
status: done
solution: default
depends_on: []
complexity: XL
complexity_rationale: One cohesive API change across a new agent, a migration, a shared-client
  extraction of working research code and new gate and edit endpoints, with a large
  test surface.
files:
- verb: create
  path: agent-workspace/apps/api/src/agent_workspace_api/openrouter.py
- verb: create
  path: agent-workspace/apps/api/src/agent_workspace_api/prd.py
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/research.py
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/models.py
- verb: create
  path: agent-workspace/apps/api/migrations/versions/0003_artifact_versions.py
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/worker.py
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/workflow.py
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/schemas.py
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/settings.py
- verb: verify
  path: agent-workspace/apps/api/src/agent_workspace_api/routes/ventures.py
- verb: create
  path: agent-workspace/apps/api/tests/test_prd.py
- verb: modify
  path: agent-workspace/apps/api/tests/test_workflow_api.py
- verb: modify
  path: agent-workspace/apps/api/tests/test_research.py
- verb: modify
  path: agent-workspace/apps/api/tests/test_migrations.py
- verb: verify
  path: agent-workspace/apps/api/tests/test_persistence.py
- verb: verify
  path: agent-workspace/apps/api/tests/test_worker.py
- verb: verify
  path: agent-workspace/apps/api/tests/test_ventures_api.py
- verb: modify
  path: agent-workspace/apps/api/.env.example
- verb: modify
  path: agent-workspace/README.md
- verb: verify
  path: agent-workspace/apps/web/src/readme-design-status.test.ts
data_changes:
- kind: migration_data
  target: 0003_artifact_versions
  environments:
  - dev
  - staging
  - prod
  rollback: alembic downgrade 0002_workflow_engine, after deleting any artifact.edited
    events
- kind: setting
  target: PRD_MODEL
  environments:
  - dev
  - staging
  - prod
  rollback: unset to use the default
- kind: setting
  target: PRD_TIMEOUT_SECONDS
  environments:
  - dev
  - staging
  - prod
  rollback: unset
- kind: setting
  target: PRD_MAX_OUTPUT_TOKENS
  environments:
  - dev
  - staging
  - prod
  rollback: unset
definition_of_done:
- A PRD run is possible only after research approval, rechecked at run time, and stores
  a validated PRD draft with its research source
- PRD artifacts are versioned; edits insert new rows; approval requires the latest
  version id; decisions are listed with their version
- Migration 0003 upgrades and downgrades cleanly and existing artifacts get version
  1
- Research behaviour and error codes are unchanged after the OpenRouter helper extraction
- A manual stage PATCH cannot approve the PRD stage, confirmed by a test
- README and .env.example document the PRD stage, PRD_* settings and new endpoints
- All listed tests are implemented and the full API test suite and the README web
  test pass
tests:
- test_prd_run_refused_until_research_approved
- test_prd_executor_rechecks_research_approval_at_run_time
- test_prd_uses_approved_research_artifact_with_legacy_fallback
- test_prd_fails_when_no_research_report_exists
- test_prd_run_produces_complete_structured_document
- test_prd_output_missing_required_content_is_rejected
- test_prd_broken_feature_references_are_rejected
- test_prd_list_caps_never_leave_a_feature_without_criteria
- test_prd_request_passes_research_as_untrusted_data_only
- test_prd_provider_failures_are_classified_without_leaking_text
- test_prd_timeout_must_stay_below_run_lease
- test_prd_document_records_venture_and_research_source
- test_prd_versions_increase_across_regeneration_and_edits
- test_artifact_version_migration_round_trips
- test_edit_creates_new_version_and_keeps_the_original
- test_edit_rejected_for_stale_base_wrong_state_or_wrong_stage
- test_edit_with_invalid_body_is_refused_and_server_fields_are_kept
- test_decisions_are_listed_with_the_version_they_apply_to
- test_reject_without_artifact_id_binds_latest_version
- test_prd_approval_requires_a_generated_document
- test_prd_approval_requires_the_latest_version_id
- test_prd_approval_of_latest_version_succeeds_and_is_bound
- test_research_gate_and_error_codes_survive_shared_client_extraction
wave: 0
chaos_status: skipped
---

## Scope

The whole API side of the PRD stage: the shared OpenRouter helper, the Product Agent in `prd.py`, executor dispatch, migration 0003 and models, version assignment at finalize, the PRD approval guard, the edit and approvals endpoints, `PRD_*` settings, API tests and docs. The web UI is T-02.

## Approach

Follow `plan.md` Implementation Steps 1 to 8 and 10.

1. Migration 0003 and models (version, parent_id, created_by, source_artifact_id, `approvals.artifact_id`, unique (stage_id, kind, version), audit CHECK with `artifact.edited`). Confirm the CHECK constraint name.
2. Extract `openrouter.py#post_chat`; `research.py` maps the shared errors back to its own codes.
3. Add `prd_*` settings with the timeout-below-lease validator.
4. Write `prd.py` (strict output model, approved-research loader with legacy fallback, `build_prd`, `run_prd`) and dispatch `StageKind.PRD` to it. `ArtifactDraft` gains `source_artifact_id`.
5. Assign versions inside the locked finalize block in `worker.py`.
6. In `workflow.py`, generalize the run-artifact guard, add `require_prd_version` and `create_artifact_version`, bind `Approval.artifact_id`; add the routes and schemas.
7. Rewrite the two tests that assume PRD is a stub or approvable without a document (`test_non_research_stage_uses_stub`, `test_approval_guard_does_not_apply_to_other_stages`).
8. Add the README section and `.env.example` entries.

## Acceptance Criteria

- AC1: PRD generation starts only after research approval.
- AC2: The PRD has prioritized features, user flows, testable acceptance criteria and non-goals.
- AC3: Output is versioned and linked to its source venture and research.
- AC4: Editing, approval and rejection through the API retain history.
- AC5: Tests verify gate enforcement and the output structure.

## Notes

- `routes/ventures.py#update_stage_status` already returns 422 `stage.gate_decision_not_allowed` for approved and rejected, and `transition_stage` blocks approval of gated stages without `approval=True`. No change to the handler is expected.
- List caps in `_clean` must not leave a feature without a criterion or create dangling feature ids.
- The plan asks for one real model call against a sample venture to check for truncation. It needs `OPENROUTER_API_KEY` and is billed; record it as not run if no key is available.

## Decision (--auto)

- Reject with an `artifact_id` that is not the latest PRD version of this stage returns 409 `prd.version_stale`, the same as approve. Reject without an id records the latest version, or none when no PRD exists.
