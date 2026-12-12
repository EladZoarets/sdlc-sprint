---
qa_input_hash: 8947aab349750b4aad11b2adbde78d9af99904696c6f4b8a964f9242d49f8cb2
---
## AC#1 — Agent produces all eight design areas

- **test_build_architecture_produces_all_eight_areas** (pending) — a valid model answer becomes an architecture document.
  - ac: 1
  - sut: architecture.build_architecture
  - behavior: The document holds frontend, backend, data, auth, hosting, CI, deployment and security, plus bootstrap instructions.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/architecture.py#build_architecture
- **test_architecture_uses_latest_approved_prd_version** (pending) — a newer unapproved PRD version exists (from plan §Implementation Steps).
  - ac: 1
  - sut: architecture.load_approved_prd
  - behavior: The model input is the PRD bound to the approval, not the newest PRD artifact.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/architecture.py#load_approved_prd
- **test_architecture_fails_without_bound_approved_prd** (pending) — unapproved stage, NULL artifact_id or empty content (from plan §Risks).
  - ac: 1
  - sut: architecture.load_approved_prd
  - behavior: The run fails permanently with prd_not_approved or prd_missing, with no legacy fallback and no model call.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/architecture.py#load_approved_prd
- **test_untrusted_prd_text_stays_in_user_message** (pending) — PRD contains instruction-like text (from plan §Risks).
  - ac: 1
  - sut: architecture.run_architecture
  - behavior: The text appears only in the JSON user message and the system prompt is unchanged.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/architecture.py#run_architecture
- **test_missing_key_or_provider_rejection_stores_no_artifact** (pending) — the two provider-side failure paths.
  - ac: 1
  - sut: architecture.run_architecture
  - behavior: No key raises not_configured without an HTTP call, and a rejection raises provider_rejected.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/architecture.py#run_architecture
- **test_make_executor_routes_architecture_and_sdlc_stages** (pending) — dispatch by stage kind.
  - ac: 1
  - sut: research.make_executor
  - behavior: ARCHITECTURE runs the architect agent while SDLC_RUN still uses the stub.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/research.py#make_executor

## AC#2 — Tradeoffs, risks and operating cost are explicit

- **test_missing_tradeoffs_risks_or_cost_is_rejected** (pending) — empty alternatives, choice, risks or cost components.
  - ac: 2
  - sut: architecture._validated
  - behavior: Each omission raises ArchitectureOutputError.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/architecture.py#_validated
- **test_invalid_cost_range_is_rejected** (pending) — negative value or low above high, while equal bounds and zero are accepted.
  - ac: 2
  - sut: architecture._validated
  - behavior: Only non-negative ordered monthly ranges pass validation.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/architecture.py#_validated
- **test_architecture_panel_shows_tradeoffs_risks_and_unverified_cost** (pending) — review view of a stored document.
  - ac: 2
  - sut: ArchitecturePanel
  - behavior: Alternatives, rejection reasons, risk mitigations, cost basis, total range and the "Unverified estimate" label are visible.
  - entry_point: agent-workspace/apps/web/src/components/architecture-panel.tsx#ArchitecturePanel

## AC#3 — Artifact is persisted and visible for review

- **test_run_persists_artifact_and_awaits_approval** (pending) — full run through the worker.
  - ac: 3
  - sut: architecture.run_architecture
  - behavior: A stored architecture artifact links to the approved PRD through source_artifact_id and the stage is awaiting approval.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/architecture.py#run_architecture
- **test_large_bootstrap_is_kept_in_full** (pending) — 12 steps, a 3000-character step, and the exact 30-item and 8000-character limits (from plan §Risks).
  - ac: 3
  - sut: architecture._validated, openrouter.clean
  - behavior: Content within limits is stored uncut.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/architecture.py#_validated
- **test_clean_default_limits_are_unchanged** (pending) — existing callers of the shared cleaner (from plan §Implementation Steps).
  - ac: 3
  - sut: openrouter.clean
  - behavior: Without overrides, lists and text are still capped at 10 items and 2000 characters.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/openrouter.py#clean
- **test_edit_creates_new_version_and_keeps_server_fields** (pending) — valid edit of the stored document.
  - ac: 3
  - sut: workflow.create_artifact_version
  - behavior: A new version is stored with server fields preserved and the prior version intact.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/workflow.py#create_artifact_version
- **test_invalid_edit_is_refused** (pending) — changed run_id, dropped security area or over-limit text.
  - ac: 3
  - sut: architecture.edit_document, workflow.create_artifact_version
  - behavior: The API returns 422 architecture.invalid_content and adds no version.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/architecture.py#edit_document
- **test_architecture_panel_renders_document_as_plain_text** (pending) — areas and bootstrap steps containing markup (from plan §Risks).
  - ac: 3
  - sut: ArchitecturePanel
  - behavior: All eight areas, the file tree, numbered steps and commands show, and markup appears literally.
  - entry_point: agent-workspace/apps/web/src/components/architecture-panel.tsx#ArchitecturePanel

## AC#4 — User approval is required before SDLC execution

- **test_sdlc_run_blocked_until_architecture_approved** (pending) — stage not started, awaiting approval or rejected.
  - ac: 4
  - sut: workflow.start_run
  - behavior: Starting sdlc_run is refused with 409 and no run is created.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/workflow.py#start_run
- **test_sdlc_run_blocked_for_unbound_or_wrong_kind_approval** (pending) — placeholder approval with NULL artifact_id or a non-architecture artifact (from plan §Risks).
  - ac: 4
  - sut: workflow.ensure_architecture_document_approved
  - behavior: The request returns 409 sdlc.architecture_not_approved naming architecture as blocking.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/workflow.py#ensure_architecture_document_approved
- **test_sdlc_run_accepted_after_bound_approval** (pending) — latest document version approved.
  - ac: 4
  - sut: workflow.start_run
  - behavior: Starting sdlc_run returns 202.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/workflow.py#start_run
- **test_approval_requires_current_architecture_document** (pending) — no document, missing artifact_id or stale version.
  - ac: 4
  - sut: workflow.record_decision
  - behavior: The API returns architecture.document_missing, architecture.artifact_id_required or architecture.version_stale and records no approval.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/workflow.py#record_decision
- **test_architecture_panel_approve_sends_shown_version** (pending) — user approves from the panel.
  - ac: 4
  - sut: ArchitecturePanel
  - behavior: The decision request carries the artifact_id of the displayed version.
  - entry_point: agent-workspace/apps/web/src/components/architecture-panel.tsx#ArchitecturePanel

## AC#5 — Automated tests validate structure and the approval gate

- **test_malformed_structure_fails_run_without_artifact** (pending) — missing area, unknown field, or empty bootstrap steps or file tree.
  - ac: 5
  - sut: architecture.build_architecture
  - behavior: ArchitectureOutputError is raised and nothing is stored.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/architecture.py#build_architecture
- **test_over_limit_output_is_rejected_not_truncated** (pending) — 31 items or an 8001-character string.
  - ac: 5
  - sut: architecture._validated
  - behavior: Over-limit output raises ArchitectureOutputError.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/architecture.py#_validated
- **test_architecture_timeout_must_be_below_run_lease** (pending) — timeout at or above the lease (from plan §Implementation Steps).
  - ac: 5
  - sut: architecture_timeout_below_lease
  - behavior: Settings validation fails at load.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/settings.py#architecture_timeout_below_lease
- **test_prd_gate_and_panel_behaviour_is_unchanged** (pending) — existing PRD API and panel tests after the generalisation (from plan §Risks).
  - ac: 5
  - sut: workflow.record_decision, PrdPanel
  - behavior: PRD decisions, edits, prd.* codes and panel text behave as before.
  - entry_point: agent-workspace/apps/web/src/components/prd-panel.tsx#PrdPanel

## Missing coverage

- **AC#3, panel placement in the venture workspace:** plan.md names the file venture-workspace.tsx but no component symbol, so no linked skeleton is given. The build stage should assert the architecture panel appears in the existing workspace test.
- **Retryable or permanent failure for invalid output:** plan.md leaves this as an assumption about worker.py, so no skeleton pins it.
- **Real provider acceptance of the strict schema and latency near the timeout:** these need one live call during QA, not an automated test.
