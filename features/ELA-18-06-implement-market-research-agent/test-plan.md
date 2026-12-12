---
qa_input_hash: ebebd01baa23ef0efad54fef3ffd8528eb1f315e10f8e5911ca392d7a25095ee
---
## AC#1 — Launch research from a venture and view its real status

- **test_research_panel_starts_run_and_follows_status** (pending) — Start posts to the runs endpoint and the status text follows mocked runs from queued to succeeded.
  - ac: 1
  - sut: ResearchPanel, startStageRun, listRuns
  - behavior: One start request is sent, and the shown status and attempt match each polled run.
  - entry_point: agent-workspace/apps/web/src/components/research-panel.tsx#ResearchPanel

- **test_research_panel_shows_failed_run_error_code** (pending) — A mocked run ends failed with research.not_configured.
  - ac: 1
  - sut: ResearchPanel
  - behavior: The panel shows failed, the attempt and the error code, and no report.
  - entry_point: agent-workspace/apps/web/src/components/research-panel.tsx#ResearchPanel

- **test_research_panel_stops_polling_on_terminal_status_or_unmount** (pending) — Time advances after a terminal run, and separately after unmount.
  - ac: 1
  - sut: ResearchPanel
  - behavior: No further run-list requests are made.
  - entry_point: agent-workspace/apps/web/src/components/research-panel.tsx#ResearchPanel

- **test_venture_route_loads_venture_and_renders_panel** (pending) — Open /ventures/:id directly.
  - ac: 1
  - sut: VentureWorkspacePage, App
  - behavior: The venture is loaded by its route id and the research panel is rendered.
  - entry_point: agent-workspace/apps/web/src/pages/venture-workspace.tsx#VentureWorkspacePage

- **test_create_venture_navigates_to_venture_route** (pending) — Create a venture from the page without an id.
  - ac: 1
  - sut: VentureWorkspacePage
  - behavior: The app navigates to /ventures/<new id> and the research panel appears for that venture.
  - entry_point: agent-workspace/apps/web/src/pages/venture-workspace.tsx#VentureWorkspacePage

## AC#2 — Output has competitors, customer hypotheses, risks and go/no-go

- **test_research_success_persists_report_and_awaits_approval** (pending) — The model stub returns valid content and two citations.
  - ac: 2
  - sut: make_executor, process_next_job
  - behavior: The run succeeds at attempt 1, the stage awaits approval, and one market_research artifact has schema_version 1, the input snapshot, all four sections and sources equal to the citations.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/research.py#make_executor

- **test_research_request_shape** (pending) — Inspect the request the model stub receives.
  - ac: 2
  - sut: call_openrouter
  - behavior: One request goes to the OpenRouter chat completions URL with the bearer key, venture name and description, model, web plugin, max_results, max_tokens and a json_schema response format.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/research.py#call_openrouter

- **test_research_handles_missing_venture_description** (pending) — The venture has a null description (from plan §Verified Implementation Evidence).
  - ac: 2
  - sut: make_executor
  - behavior: The run succeeds and the stored input snapshot records that there is no description.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/research.py#make_executor

- **test_research_long_venture_name_truncates_title** (pending) — The venture name is 200 characters long.
  - ac: 2
  - sut: make_executor
  - behavior: The run succeeds and the artifact title is at most 200 characters.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/research.py#make_executor

- **test_research_caps_oversized_model_output** (pending) — Lists, strings and source_urls exceed the plan limits.
  - ac: 2
  - sut: build_report
  - behavior: The report keeps at most 10 items per list, 2000 characters per string and 10 URLs per item.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/research.py#build_report

- **test_research_strips_nul_characters** (pending) — Model content and venture input contain NUL characters (from plan §Risks).
  - ac: 2
  - sut: build_report, process_next_job
  - behavior: The report persists without a database error and no stored string contains NUL.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/research.py#build_report

## AC#3 — Factual statements have verifiable links; uncertainty and missing data are explicit

- **test_research_drops_uncited_urls_and_marks_unverified** (pending) — The model cites one returned URL and one URL that was not returned.
  - ac: 3
  - sut: build_report
  - behavior: The uncited URL is removed, an item with no remaining URL has verified false, and a cited item keeps its URL with verified true.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/research.py#build_report

- **test_research_no_citations_marks_all_unverified** (pending) — The response has no annotations.
  - ac: 3
  - sut: build_report
  - behavior: Every item, including the recommendation, is unverified and missing_data holds the no-sources note.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/research.py#build_report

- **test_research_rejects_non_http_citation** (pending) — Annotations include javascript, ftp and over-long URLs.
  - ac: 3
  - sut: build_report
  - behavior: Those URLs are absent from sources and never make an item verified.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/research.py#build_report

- **test_research_citation_matching_normalizes_and_deduplicates** (pending) — URLs differ only by surrounding space or a trailing slash, and one annotation repeats.
  - ac: 3
  - sut: build_report
  - behavior: The variants count as a match and the repeated source appears once.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/research.py#build_report

- **test_research_empty_sections_are_reported_as_missing** (pending) — The model returns empty lists and its own missing_data entry.
  - ac: 3
  - sut: build_report
  - behavior: missing_data keeps the model entry and names each empty section, and item uncertainty text is preserved.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/research.py#build_report

- **test_research_panel_renders_verified_links_and_unverified_labels** (pending) — The mocked report mixes verified, unverified and non-http sources.
  - ac: 3
  - sut: ResearchPanel
  - behavior: Only http and https sources of verified items become safe new-tab links, other items read Unverified, and uncertainty and missing_data are visible.
  - entry_point: agent-workspace/apps/web/src/components/research-panel.tsx#ResearchPanel

## AC#4 — Artifacts persist and can be inspected and approved

- **test_approve_research_with_report_records_run** (pending) — Approve after a stubbed successful run.
  - ac: 4
  - sut: record_decision
  - behavior: Approval returns 200, the stage is approved and the approval_recorded details hold that run_id.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/workflow.py#record_decision

- **test_approve_research_without_report_conflicts** (pending) — PATCH to awaiting_approval, then approve (from plan §Risks).
  - ac: 4
  - sut: record_decision
  - behavior: Approval returns 409 research.report_missing and the stage stays awaiting_approval.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/workflow.py#record_decision

- **test_approve_research_ignores_report_from_older_run** (pending) — An earlier run has a report but the latest run is not succeeded.
  - ac: 4
  - sut: record_decision
  - behavior: Approval returns 409 research.report_missing.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/workflow.py#record_decision

- **test_reject_research_without_report_is_allowed** (pending) — Reject a stage whose latest run failed and has no artifact.
  - ac: 4
  - sut: record_decision
  - behavior: The rejection is recorded with that run_id.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/workflow.py#record_decision

- **test_approval_guard_does_not_apply_to_other_stages** (pending) — Approve a PRD stage that has no market_research artifact.
  - ac: 4
  - sut: record_decision
  - behavior: Approval succeeds as before.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/workflow.py#record_decision

- **test_research_rerun_keeps_prior_report_version** (pending) — Run research, reject, and run it again.
  - ac: 4
  - sut: make_executor, process_next_job
  - behavior: Two market_research artifacts with different run ids remain, and the first is unchanged.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/research.py#make_executor

- **test_research_panel_approves_rejects_and_shows_conflict** (pending) — Use both decision buttons, with a mocked 409 on approve.
  - ac: 4
  - sut: ResearchPanel, approveStage, rejectStage
  - behavior: Each button posts to its endpoint with decided_by, and the 409 message is shown.
  - entry_point: agent-workspace/apps/web/src/components/research-panel.tsx#ResearchPanel

## AC#5 — Successful and failed executions are tested with stubbed model calls

- **test_research_without_key_fails_permanently** (pending) — Run with the key unset and with it set to an empty string.
  - ac: 5
  - sut: make_executor, process_next_job
  - behavior: The transport is never called, the run and stage fail at attempt 1 with research.not_configured, and no artifact is stored.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/research.py#make_executor

- **test_research_provider_401_fails_permanently** (pending) — Parametrized over 400, 401, 402, 403 and 404.
  - ac: 5
  - sut: call_openrouter, process_next_job
  - behavior: The run and stage fail at attempt 1 with research.provider_rejected.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/research.py#call_openrouter

- **test_research_provider_500_and_timeout_are_retried** (pending) — Parametrized over 408, 429, 500, a timeout, a transport error and a 200 body without a message.
  - ac: 5
  - sut: call_openrouter, process_next_job
  - behavior: The run is requeued with executor.ResearchProviderError and fails after run_max_attempts.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/research.py#call_openrouter

- **test_research_invalid_model_json_is_retried** (pending) — Content is not JSON or does not match the schema.
  - ac: 5
  - sut: build_report, process_next_job
  - behavior: The run is requeued with executor.ResearchOutputError and no artifact is stored.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/research.py#build_report

- **test_research_failure_does_not_leak_key_or_response_body** (pending) — The stubbed error body holds a marker string.
  - ac: 5
  - sut: call_openrouter
  - behavior: Neither the key nor the marker appears in logs or the run error fields.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/research.py#call_openrouter

- **test_research_does_not_follow_redirects** (pending) — The stub redirects to another host.
  - ac: 5
  - sut: call_openrouter
  - behavior: No request reaches the other host and the attempt fails.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/research.py#call_openrouter

- **test_permanent_executor_error_not_requeued** (pending) — A fake executor raises PermanentExecutorError.
  - ac: 5
  - sut: process_next_job, PermanentExecutorError
  - behavior: The run fails at attempt 1 with the error's code and message.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/worker.py#process_next_job

- **test_non_research_stage_uses_stub** (pending) — Call the dispatching executor for prd.
  - ac: 5
  - sut: make_executor, stub_executor
  - behavior: The output equals the stub output and the transport is not called.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/research.py#make_executor

- **test_restart** (pending) — Existing restart test, modified to pin an empty key (from plan §Risks).
  - ac: 5
  - sut: create_app, make_executor
  - behavior: The restarted worker claims the queued run and fails it at attempt 1 with research.not_configured.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/main.py#create_app

- **test_settings_rejects_research_timeout_at_or_above_lease** (pending) — Timeout equal to and above the run lease (from plan §Risks).
  - ac: 5
  - sut: Settings
  - behavior: Building settings raises a validation error.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/settings.py#Settings

## Missing coverage

- **HTTP launch and listing handlers (AC1, AC4):** plan.md names no handler symbols in routes/workflow.py, which it marks as unchanged, so no skeleton targets them directly.
- **Live model behavior (AC2, AC3):** whether OpenRouter accepts the web plugin together with the json_schema format needs the manual run with a real key described in plan.md §Risks. Stubbed tests cannot show it.
