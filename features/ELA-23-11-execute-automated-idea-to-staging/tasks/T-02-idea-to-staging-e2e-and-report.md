---
id: T-02
title: Add idea-to-staging E2E run, report, live script and UI route checks
owner: ''
status: done
solution: default
depends_on:
- T-01
complexity: XL
complexity_rationale: A new cross-stage driver, strict report rules, composite fakes
  and a guarded live runner, with real uncertainty in stepping SDLC and staging.
files:
- verb: create
  path: agent-workspace/apps/api/tests/idea_to_staging.py
- verb: create
  path: agent-workspace/apps/api/tests/test_idea_to_staging.py
- verb: create
  path: agent-workspace/apps/api/tests/live_idea_to_staging.py
- verb: modify
  path: agent-workspace/apps/web/src/routes.test.tsx
- verb: verify
  path: agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py
- verb: verify
  path: agent-workspace/apps/api/src/agent_workspace_api/worker.py
- verb: verify
  path: agent-workspace/apps/api/src/agent_workspace_api/sdlc.py
- verb: verify
  path: agent-workspace/apps/api/src/agent_workspace_api/settings.py
- verb: verify
  path: agent-workspace/apps/api/tests/test_sdlc.py
- verb: verify
  path: agent-workspace/apps/api/tests/test_staging.py
- verb: verify
  path: agent-workspace/apps/api/tests/conftest.py
- verb: verify
  path: agent-workspace/.github/workflows/ci.yml
- verb: verify
  path: agent-workspace/apps/web/index.html
definition_of_done:
- The mock E2E test takes one idea to a live staging URL under npm test with no real
  process or network call, and writes report.json and report.md
- The verdict is passed only when every check in the fixed required list is present
  and passed; mock reports are never passed and never link fake URLs
- The report records duration, cost (unavailable with known subtotal when any part
  is unknown) and a manual intervention count with its events, plus a jsdom UI-check
  row
- The live script refuses to run without --live or against a test database, never
  sends approve, reject, cancel or a stage change, and is not run in this task
- Tests cover the mock run, report rules, live-script guards, human-approval polling,
  link verification and the jsdom route checks; lint, typecheck and npm test pass
tests:
- test_idea_to_staging_mock_run
- test_run_stage_does_not_duplicate_active_or_succeeded_run
- test_mock_run_fails_on_real_process_or_network_call
- test_mock_run_asserts_persisted_evidence
- test_collect_evidence_reads_every_event_page
- test_absent_or_failed_evidence_is_never_passed
- test_mock_report_records_metrics
- test_report_counts_manual_events
- test_report_unknown_cost_or_duration_is_unavailable
- test_run_cost_with_one_unknown_attempt_is_not_reported_complete
- test_jsdom_document_is_english_ltr
- test_jsdom_every_screen_renders_english
- test_jsdom_primary_navigation_reaches_each_screen
- test_report_verdict_passed_only_when_all_checks_passed
- test_report_with_missing_expected_checks_is_not_passed
- test_mock_report_marks_live_checks_not_verified
- test_mock_report_never_links_fake_urls
- test_live_client_refuses_decision_actions
data_changes:
- kind: setting
  target: TEST_DATABASE_URL
  environments:
  - test
  rollback: Revert the PR; the setting already exists and is unchanged.
wave: 1
chaos_status: skipped
---

## Scope

Build the shared HTTP driver and report (`idea_to_staging.py`), the CI mock E2E and unit tests (`test_idea_to_staging.py`), the opt-in live runner (`live_idea_to_staging.py`) and the jsdom English/LTR and navigation checks (`routes.test.tsx`). Production code is not changed here. The live script is not run, and Playwright, a Linear client and refactoring of the existing fake runners are out of scope.

## Approach

Follow `plan.md` Implementation Steps 5-12; its "Decisions after test planning" section is binding and wins where it differs.

1. Driver and report: `Check`, `Step`, `Report`; `create_idea`, `run_stage`, `approve_stage` with an injected approver, and `collect_evidence` reading only public GETs and every events page. `run_stage` treats an existing active or succeeded run, or a 409, as already running.
2. The report has a fixed list of required checks. One never produced (empty or aborted run) is `not_verified`. Each check carries `mode` and `status`.
3. Metrics: cost with any unknown part is `unavailable` with the known subtotal beside it, never a total (this replaces the "partial" wording in the plan's step 7). Manual interventions list approvals not made by `WORKER_ACTOR` and `API_ACTOR` retries, rejects, cancels, stage changes and artifact version edits, each with its events.
4. A model run with `attempt > 1` cannot show that every attempt was billed and recorded, so report its stored cost as a known subtotal, not as complete.
5. UI-check row: `not_verified` unless web test results were actually supplied to the report (for example a vitest JSON result path), and labelled "jsdom, not a real browser".
6. Mock E2E: isolate env and cwd, add the `Popen` / `HTTPTransport` tripwire, compose `PilotRunner` from the SDLC and staging `FakeRunner` classes by phase, answer OpenRouter (with `usage.cost`) and the smoke URL through `MockTransport`, and step `process_next_job`.
7. Live script: `--live` guard (exit 2), test-database guard (exit 3), `LiveClient` raising `RefusedAction`, read-only approval polling with timeout, link verification, and a report written even after failure.
8. In `routes.test.tsx` add the `jsdom route checks (not a real browser)` block.

The plan names no symbol for some live-script behaviour, so these need tests in `test_idea_to_staging.py` beyond the listed skeletons:
- no `--live`: exit 2 with zero requests;
- test database: exit 3 before any request;
- only an approval of the current artifact version advances; rejection, changes requested or an older-version decision does not; timeout marks the step failed;
- PR 200 is reported only as "exists" and never satisfies PR content evidence for a closed, unrelated or wrong-head PR;
- staging 2xx is reported only as "reachable" and does not replace the persisted smoke result;
- 404 or transport error: `not_verified`, plain text;
- exception or timeout mid-run: report still written, verdict not passed.

## Acceptance Criteria

- AC1: the test covers idea input, research, PRD and technical approval, the SDLC run and the staging URL.
- AC2: assertions check persisted stage transitions, artifacts, issue links, PR evidence and smoke results.
- AC3: the run records duration, agent cost and manual intervention count.
- AC4: automated jsdom checks confirm English/LTR and working navigation across existing screens.
- AC5: the report links only verified evidence, separates mock from live and never marks unverified work as passed.

## Notes

In mock mode `linear_issues` may be absent; report it `not_verified`. Confirm at build the audit event type names, the route list and vitest file access to `index.html`. A live run needs the developer's explicit, separate approval.
