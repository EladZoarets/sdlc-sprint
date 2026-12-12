---
id: T-01
title: Add market research executor, permanent errors and approval guard
owner: ''
status: done
solution: default
depends_on: []
complexity: L
complexity_rationale: First external model integration in the repo, with new error
  semantics in the worker and an approval guard that changes several existing test
  flows.
files:
- verb: create
  path: agent-workspace/apps/api/src/agent_workspace_api/research.py
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/worker.py
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/main.py
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/settings.py
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/workflow.py
- verb: verify
  path: agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py
- verb: verify
  path: agent-workspace/apps/api/src/agent_workspace_api/models.py
- verb: verify
  path: agent-workspace/apps/api/src/agent_workspace_api/schemas.py
- verb: modify
  path: agent-workspace/apps/api/pyproject.toml
- verb: modify
  path: agent-workspace/apps/api/uv.lock
- verb: modify
  path: agent-workspace/apps/api/.env.example
- verb: create
  path: agent-workspace/apps/api/tests/test_research.py
- verb: modify
  path: agent-workspace/apps/api/tests/test_restart.py
- verb: modify
  path: agent-workspace/apps/api/tests/test_workflow_api.py
- verb: modify
  path: agent-workspace/apps/api/tests/test_worker.py
- verb: modify
  path: agent-workspace/README.md
data_changes:
- kind: setting
  target: OPENROUTER_API_KEY
  environments:
  - dev
  rollback: unset (research then fails clearly)
- kind: setting
  target: RESEARCH_MODEL
  environments:
  - dev
  rollback: revert to the default
- kind: setting
  target: RESEARCH_TIMEOUT_SECONDS
  environments:
  - dev
  rollback: revert to 120
- kind: setting
  target: RESEARCH_MAX_OUTPUT_TOKENS
  environments:
  - dev
  rollback: revert to 4000
- kind: setting
  target: RESEARCH_MAX_SEARCH_RESULTS
  environments:
  - dev
  rollback: revert to 5
definition_of_done:
- A research run with a stubbed model succeeds, stores one schema_version 1 market_research
  artifact with all four sections, and leaves the stage awaiting_approval
- Only url_citation URLs count as sources; every other claim is marked verified false,
  and no URL is fetched
- A missing or rejected key fails the run at attempt 1; transient provider and output
  errors are retried up to run_max_attempts
- Approving research without a report from the latest succeeded run returns 409 research.report_missing,
  and approval events record run_id
- All listed tests pass with stubbed model calls, and pytest, ruff and mypy are green
  with no API key set
- .env.example and the README API section document the key, settings and failure codes
tests:
- test_research_success_persists_report_and_awaits_approval
- test_research_request_shape
- test_research_handles_missing_venture_description
- test_research_long_venture_name_truncates_title
- test_research_caps_oversized_model_output
- test_research_strips_nul_characters
- test_research_drops_uncited_urls_and_marks_unverified
- test_research_no_citations_marks_all_unverified
- test_research_rejects_non_http_citation
- test_research_citation_matching_normalizes_and_deduplicates
- test_research_empty_sections_are_reported_as_missing
- test_approve_research_with_report_records_run
- test_approve_research_without_report_conflicts
- test_approve_research_ignores_report_from_older_run
- test_reject_research_without_report_is_allowed
- test_approval_guard_does_not_apply_to_other_stages
- test_research_rerun_keeps_prior_report_version
- test_research_without_key_fails_permanently
- test_research_provider_401_fails_permanently
- test_research_provider_500_and_timeout_are_retried
- test_research_invalid_model_json_is_retried
- test_research_failure_does_not_leak_key_or_response_body
- test_research_does_not_follow_redirects
- test_permanent_executor_error_not_requeued
- test_non_research_stage_uses_stub
- test_restart
- test_settings_rejects_research_timeout_at_or_above_lease
wave: 0
chaos_status: skipped
---

## Scope

Replace the placeholder research stage with a real market-research executor on the API side: the OpenRouter call, report building with citation filtering, the dispatching executor and its wiring, permanent worker errors, the research settings, the approval guard and the matching tests and docs. Other stages keep `stub_executor`. There is no schema migration.

## Approach

Follow `plan.md` Implementation Steps 1-9 and the API part of step 13.

1. Move `httpx==0.29.0` to runtime dependencies and run `uv lock`.
2. Add the research settings, including the validator that requires `research_timeout_seconds < run_lease_seconds`.
3. Add `PermanentExecutorError` to `worker.py` and requeue only non-permanent errors. Leave `Executor` and `stub_executor` unchanged.
4. Create `research.py` with `call_openrouter`, `build_report` and `make_executor` as the plan specifies (request body, status mapping, caps, NUL stripping, no redirects, no logging of key or body).
5. Wire `make_executor(settings, app.state.session_factory)` in `main.py#create_app`.
6. Add the guard to `workflow.py#record_decision` for research approval only, and add `run_id` to the approval details.
7. Write `tests/test_research.py` with `httpx.MockTransport`, and update the existing tests listed in Notes.

## Acceptance Criteria

- AC1: A research job can be launched from a venture and its real status, attempt and error code read back.
- AC2: The stored output contains competitors, customer hypotheses, risks and a go/no-go recommendation.
- AC3: Material statements carry only returned source links; uncertainty and missing data are explicit.
- AC4: Each run stores its own artifact, which can be inspected and approved through the workflow.
- AC5: Successful and failed executions are tested with stubbed model calls.

## Notes

Existing tests that the guard or the real executor breaks:

- `test_restart.py`, restart persistence test (around lines 47-59): it approves research after a PATCH only and expects `[202, 200, 200]`. Under the guard the approve returns 409. A real server cannot take a MockTransport, so seed a succeeded run and a `market_research` artifact in the database before approving. The later PRD transition still depends on that approval.
- `test_restart.py`, queued-run test (around lines 76-89): pass `OPENROUTER_API_KEY=""` to the server and expect `failed`, `research.not_configured`, attempt 1.
- `test_worker.py#test_full_lifecycle_audit_trail` (around line 516): it approves research after `stub_executor`, which writes no `market_research` artifact. Run it with `make_executor` and a MockTransport.
- `test_workflow_api.py`: `await_approval` only marks the run succeeded and stores no artifact. Tests that approve research through it need a report; the helper can add one for research.

Build-time checks from `plan.md` Risks: whether `response_format` works together with the `web` plugin, and whether the default model is still listed. Stubbed tests cannot show the former.
