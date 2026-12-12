---
id: T-01
title: Add the architect agent and the SDLC approval gate
owner: ''
status: done
solution: default
depends_on: []
complexity: L
complexity_rationale: A new agent module with strict schema and validation, plus a
  generalisation of shared workflow decision, edit and start logic with a broad API
  test surface.
files:
- verb: create
  path: agent-workspace/apps/api/src/agent_workspace_api/architecture.py
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/openrouter.py
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/prd.py
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/research.py
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/settings.py
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/workflow.py
- verb: verify
  path: agent-workspace/apps/api/src/agent_workspace_api/worker.py
- verb: verify
  path: agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py
- verb: create
  path: agent-workspace/apps/api/tests/test_architecture.py
- verb: modify
  path: agent-workspace/apps/api/tests/test_workflow_api.py
- verb: modify
  path: agent-workspace/apps/api/tests/test_research.py
- verb: modify
  path: agent-workspace/apps/api/tests/test_worker.py
- verb: verify
  path: agent-workspace/apps/api/tests/test_prd.py
- verb: modify
  path: agent-workspace/README.md
data_changes:
- kind: setting
  target: ARCHITECTURE_MODEL
  environments:
  - dev
  - staging
  - prod
  rollback: unset
- kind: setting
  target: ARCHITECTURE_TIMEOUT_SECONDS
  environments:
  - dev
  - staging
  - prod
  rollback: unset
- kind: setting
  target: ARCHITECTURE_MAX_OUTPUT_TOKENS
  environments:
  - dev
  - staging
  - prod
  rollback: unset
definition_of_done:
- An architecture run on an approved PRD stores an architecture artifact with all
  eight areas, risks, cost and bootstrap instructions, linked by source_artifact_id,
  and the stage awaits approval
- Output within 30 items and 8000 characters is stored uncut, over-limit output is
  rejected, and existing clean() callers keep the 10-item and 2000-character caps
- sdlc_run starts only after an approval bound to an architecture artifact, otherwise
  409 sdlc.architecture_not_approved
- PRD decision and edit behaviour and prd.* error codes are unchanged
- The new and updated API tests pass, including the existing test_prd.py unchanged
- README states that the architecture stage runs the architect agent and documents
  the new settings and the SDLC gate
tests:
- test_build_architecture_produces_all_eight_areas
- test_architecture_uses_latest_approved_prd_version
- test_architecture_fails_without_bound_approved_prd
- test_untrusted_prd_text_stays_in_user_message
- test_missing_key_or_provider_rejection_stores_no_artifact
- test_make_executor_routes_architecture_and_sdlc_stages
- test_missing_tradeoffs_risks_or_cost_is_rejected
- test_invalid_cost_range_is_rejected
- test_run_persists_artifact_and_awaits_approval
- test_large_bootstrap_is_kept_in_full
- test_clean_default_limits_are_unchanged
- test_edit_creates_new_version_and_keeps_server_fields
- test_invalid_edit_is_refused
- test_sdlc_run_blocked_until_architecture_approved
- test_sdlc_run_blocked_for_unbound_or_wrong_kind_approval
- test_sdlc_run_accepted_after_bound_approval
- test_approval_requires_current_architecture_document
- test_malformed_structure_fails_run_without_artifact
- test_over_limit_output_is_rejected_not_truncated
- test_architecture_timeout_must_be_below_run_lease
wave: 0
chaos_status: skipped
---

## Scope

The whole API side of the architecture stage: the architect agent (schema, prompt, validation, edit, executor), its settings and dispatch, the stage-kind-keyed version guard, decision binding and edit path, the SDLC architecture-approval gate, API tests and the README.

## Approach

Follow `plan.md` Implementation Steps 1-9 and 12.

1. Add the three `architecture_*` settings and the `architecture_timeout_below_lease` validator.
2. Add the `max_text` keyword to `openrouter.clean`; `None` disables the cap and still strips NUL.
3. Extract `approved_upstream` in `prd.py`; PRD keeps its legacy fallback, architecture has none.
4. Create `architecture.py` as a mirror of `prd.py`, with limits of 30 items and 8000 characters enforced in `_validated`, not as Pydantic `Field` constraints.
5. Add the `ARCHITECTURE` branch in `research.make_executor`.
6. In `workflow.py`, add `DOCUMENT_STAGES`, rename `require_prd_version` to `require_document_version`, key the edit path by kind, and add `ensure_architecture_document_approved`, called from `start_run` for `SDLC_RUN` only.
7. Update the existing tests: the `await_approval` helper in `test_workflow_api.py`, the stub-dispatch test in `test_research.py`, and `test_worker_self_approves_non_gated_stage` in `test_worker.py`.
8. Update the README stage paragraph and settings table.

## Acceptance Criteria

- AC1: The agent produces frontend, backend, data, auth, hosting, CI, deployment and security design from the approved PRD.
- AC2: The artifact holds explicit technology tradeoffs, risks and an estimated operating cost.
- AC3: The artifact is persisted, versioned on edit and available to the existing artifact routes.
- AC4: SDLC execution requires user approval of the architecture document.
- AC5: Automated tests cover output structure and the approval gate.

## Notes

- `test_worker.py` is not in the plan's file list. `test_worker_self_approves_non_gated_stage` force-sets `architecture` to approved with no `Approval` row and then expects 202 from `sdlc_run`, so the new gate breaks it. Seed a bound architecture artifact and approval there.
- Confirm at build that no migration is needed for `version`, `parent_id` and `source_artifact_id`, and follow PRD's handling in `worker.py` for whether `ArchitectureOutputError` is permanent or retryable.
- Ventures with a placeholder architecture approval stay blocked from SDLC. This is accepted in the plan.
