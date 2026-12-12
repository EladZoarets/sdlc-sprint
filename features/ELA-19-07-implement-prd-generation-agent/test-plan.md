---
qa_input_hash: d87af53a99504af175d62bc4fa2e0db56c44ac5917ed7fb9411ec37aaeb7b1ae
---
## AC#1 — PRD generation starts only after research approval

- **test_prd_run_refused_until_research_approved** (pending) — Starting a PRD run while research is pending or rejected is refused.
  - ac: 1
  - sut: ensure_predecessors_approved
  - behavior: The start request returns 409 stage.prerequisite_not_approved and no run is created.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/workflow.py#ensure_predecessors_approved
- **test_prd_executor_rechecks_research_approval_at_run_time** (pending) — Research loses approval after the run was queued.
  - ac: 1
  - sut: run_prd, load_approved_research
  - behavior: The run fails permanently with prd.research_not_approved and no model call is made.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/prd.py#load_approved_research
- **test_prd_uses_approved_research_artifact_with_legacy_fallback** (pending) — Source selection with a bound approval, and with a pre-migration approval whose artifact_id is null (from plan §Risks).
  - ac: 1
  - sut: load_approved_research
  - behavior: The approval's artifact is used when set, otherwise the report of the latest succeeded research run.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/prd.py#load_approved_research
- **test_prd_fails_when_no_research_report_exists** (pending) — Research is approved but has no report artifact.
  - ac: 1
  - sut: load_approved_research
  - behavior: The run fails with prd.research_missing and no model call is made.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/prd.py#load_approved_research

## AC#2 — PRD has prioritized features, user flows, testable acceptance criteria and non-goals

- **test_prd_run_produces_complete_structured_document** (pending) — A valid model reply, fenced or unfenced, becomes one PRD draft.
  - ac: 2
  - sut: run_prd, build_prd
  - behavior: The draft has schema_version 1, P0/P1/P2 features, flows, given/when/then criteria, non_goals and scope.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/prd.py#run_prd
- **test_prd_output_missing_required_content_is_rejected** (pending) — Parametrized over empty features, flows, criteria or non_goals, an unknown priority, an extra field and truncated JSON.
  - ac: 2
  - sut: build_prd
  - behavior: Each invalid reply raises PrdOutputError.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/prd.py#build_prd
- **test_prd_broken_feature_references_are_rejected** (pending) — A criterion or flow names an unknown feature, or a feature has no criterion.
  - ac: 2
  - sut: build_prd
  - behavior: Each case raises PrdOutputError.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/prd.py#build_prd
- **test_prd_list_caps_never_leave_a_feature_without_criteria** (pending) — Ten features with two criteria each exceeds the 10-item list cap (from plan §Risks).
  - ac: 2
  - sut: build_prd
  - behavior: The result is either rejected or has at least one criterion for every retained feature and no dangling feature ids.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/prd.py#build_prd
- **test_prd_request_passes_research_as_untrusted_data_only** (pending) — Research containing instruction-like text is sent to the model (from plan §Risks).
  - ac: 2
  - sut: run_prd
  - behavior: The request uses prd_model, has no plugins, marks research as untrusted and carries it only inside the user message JSON.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/prd.py#run_prd
- **test_prd_provider_failures_are_classified_without_leaking_text** (pending) — Rejected, unavailable and missing-API-key cases.
  - ac: 2
  - sut: run_prd, post_chat
  - behavior: Rejection is permanent prd.provider_rejected, 5xx is retryable, a missing key is prd.not_configured, and no provider text is stored.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/prd.py#run_prd
- **test_prd_timeout_must_stay_below_run_lease** (pending) — Settings with a timeout at or above the lease (from plan §Rollback / Config notes).
  - ac: 2
  - sut: prd_timeout_below_lease
  - behavior: Settings validation fails.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/settings.py#prd_timeout_below_lease

## AC#3 — Output is versioned and linked to its source venture and research

- **test_prd_document_records_venture_and_research_source** (pending) — Lineage is present in both the content and the draft.
  - ac: 3
  - sut: run_prd, build_prd
  - behavior: source holds the venture, research artifact and research run ids, and source_artifact_id equals the research artifact.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/prd.py#run_prd
- **test_prd_versions_increase_across_regeneration_and_edits** (pending) — Run, edit, reject, run again.
  - ac: 3
  - sut: make_executor, create_artifact_version
  - behavior: Stored versions are 1, 2, 3 with no duplicates and each keeps its source_artifact_id.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/research.py#make_executor
- **test_artifact_version_migration_round_trips** (pending) — Upgrade with existing artifacts, then downgrade (from plan §Rollback / Config notes).
  - ac: 3
  - sut: upgrade, downgrade
  - behavior: Existing rows get version 1, artifact.edited is accepted after upgrade, and downgrade restores the 0002 schema.
  - entry_point: agent-workspace/apps/api/migrations/versions/0003_artifact_versions.py#upgrade

## AC#4 — Editing, approval and rejection via API and UI retain history

- **test_edit_creates_new_version_and_keeps_the_original** (pending) — Edit the latest version while awaiting approval.
  - ac: 4
  - sut: create_artifact_version
  - behavior: A new row has version+1, parent_id, created_by, null run_id and an artifact.edited event, and the old row is unchanged.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/workflow.py#create_artifact_version
- **test_edit_rejected_for_stale_base_wrong_state_or_wrong_stage** (pending) — Superseded base, stage not awaiting approval, or research stage.
  - ac: 4
  - sut: create_artifact_version
  - behavior: Returns 409 artifact.version_conflict, stage.not_awaiting_approval or artifact.edit_not_supported and writes nothing.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/workflow.py#create_artifact_version
- **test_edit_with_invalid_body_is_refused_and_server_fields_are_kept** (pending) — Broken references, then a forged source, run_id and schema_version.
  - ac: 4
  - sut: create_artifact_version
  - behavior: Invalid content returns 422 prd.invalid_content, and forged server-owned fields never replace the stored ones.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/workflow.py#create_artifact_version
- **test_decisions_are_listed_with_the_version_they_apply_to** (pending) — Reject with a comment, regenerate, approve, then read approvals.
  - ac: 4
  - sut: record_decision
  - behavior: Both decisions are returned in order with decided_by, comment and artifact_id, and events carry artifact_id and version.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/workflow.py#record_decision
- **test_reject_without_artifact_id_binds_latest_version** (pending) — Rejection omits the id.
  - ac: 4
  - sut: record_decision
  - behavior: The stored approval row points to the highest PRD version.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/workflow.py#record_decision
- **test_client_sends_version_and_approvals_requests** (pending) — Web client calls.
  - ac: 4
  - sut: createArtifactVersion, listApprovals
  - behavior: Each call uses the planned URL, method and body.
  - entry_point: agent-workspace/apps/web/src/lib/api.ts#createArtifactVersion
- **test_panel_edits_and_decides_on_the_displayed_version** (pending) — Edit and save, then approve or reject with a comment.
  - ac: 4
  - sut: PrdPanel
  - behavior: Saving posts a new version and the decision sends the displayed artifact_id and comment.
  - entry_point: agent-workspace/apps/web/src/components/prd-panel.tsx#PrdPanel
- **test_panel_shows_sections_and_history** (pending) — Panel with several versions and decisions.
  - ac: 4
  - sut: PrdPanel
  - behavior: The latest version's sections, all versions and all decisions with comments are visible.
  - entry_point: agent-workspace/apps/web/src/components/prd-panel.tsx#PrdPanel
- **test_panel_reloads_after_stale_version_conflict** (pending) — Approval returns 409 prd.version_stale.
  - ac: 4
  - sut: PrdPanel
  - behavior: A notice appears, the latest version is loaded and no approval is shown as successful.
  - entry_point: agent-workspace/apps/web/src/components/prd-panel.tsx#PrdPanel

## AC#5 — Tests verify gate enforcement and expected output structure

Output structure is covered by the AC#2 skeletons.

- **test_prd_approval_requires_a_generated_document** (pending) — Stage is awaiting approval with no run, or its latest run failed after an earlier success.
  - ac: 5
  - sut: require_prd_version
  - behavior: Approval returns 409 prd.document_missing and the stage is not approved.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/workflow.py#require_prd_version
- **test_prd_approval_requires_the_latest_version_id** (pending) — Missing, superseded or another venture's artifact id.
  - ac: 5
  - sut: require_prd_version
  - behavior: A missing id returns 422 prd.artifact_id_required, any other wrong id returns 409 prd.version_stale, and the stage stays awaiting_approval.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/workflow.py#require_prd_version
- **test_prd_approval_of_latest_version_succeeds_and_is_bound** (pending) — Approve the latest version, including an edited one with no run.
  - ac: 5
  - sut: record_decision, require_prd_version
  - behavior: The stage becomes approved and Approval.artifact_id equals the approved version.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/workflow.py#record_decision
- **test_research_gate_and_error_codes_survive_shared_client_extraction** (pending) — Existing research behaviour after the refactor (from plan §Risks).
  - ac: 5
  - sut: call_openrouter, require_run_artifact
  - behavior: Research keeps its 400 retry and error codes, approval without a report returns research.report_missing, and approval records artifact_id.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/research.py#call_openrouter

## Missing coverage

- **Manual stage PATCH setting PRD to approved (AC1, AC5):** plan.md names `routes/ventures.py` but no handler symbol. The build stage should add a test that PATCH cannot approve a gated stage.
- **Concurrent edits or finalizes (AC3):** the plan relies on the stage lock and a unique constraint but names no way to force the race.
- **Scope feature ids and duplicate feature ids (AC2):** the plan's referential checks do not say whether these are rejected.
- **Rejecting with a stale or foreign artifact id (AC4):** the plan says reject accepts the given id and does not state whether it is validated.
