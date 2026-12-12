---
qa_input_hash: 92bc181ddafa48642e8913e7b51b4c794efe4af558b5952a51c057dfc83b53a4
---
## AC#1 — Test covers idea to staging URL with all approvals

- **test_idea_to_staging_mock_run** (pending) — One idea passes through research, PRD, architecture, SDLC and staging using only the public API.
  - ac: 1
  - sut: create_idea, run_stage, approve_stage
  - behavior: Every stage reaches its terminal approved or live state and a staging URL is persisted.
  - entry_point: agent-workspace/apps/api/tests/idea_to_staging.py#run_stage

- **test_run_stage_does_not_duplicate_active_or_succeeded_run** (pending) — An auto-started run, or a 409 from the active-run constraint, is treated as already running (from plan §Risks).
  - ac: 1
  - sut: run_stage
  - behavior: No second run is created for the cycle and the driver waits on the existing one.
  - entry_point: agent-workspace/apps/api/tests/idea_to_staging.py#run_stage

- **test_mock_run_fails_on_real_process_or_network_call** (pending) — The tripwire covers process spawn and the real HTTP transport.
  - ac: 1
  - sut: make_executor, process_next_job
  - behavior: Any real process or network call fails the run, and no local `.env` or provider key is loaded.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/research.py#make_executor

## AC#2 — Persisted transitions, artifacts, links, PR evidence and smoke

- **test_mock_run_asserts_persisted_evidence** (pending) — Evidence is checked through public GET endpoints.
  - ac: 2
  - sut: collect_evidence
  - behavior: Stage event transitions, the three document artifacts, PR URLs, issue links and a passed smoke result are each asserted from persisted data.
  - entry_point: agent-workspace/apps/api/tests/idea_to_staging.py#collect_evidence

- **test_collect_evidence_reads_every_event_page** (pending) — A transition appears only on a later page (from plan §Risks).
  - ac: 2
  - sut: collect_evidence
  - behavior: Every next_cursor page is followed and the later transition is included.
  - entry_point: agent-workspace/apps/api/tests/idea_to_staging.py#collect_evidence

- **test_absent_or_failed_evidence_is_never_passed** (pending) — Parametrized over a missing artifact, transition, PR URL, issue link and smoke result, plus a failed smoke.
  - ac: 2
  - sut: collect_evidence, Check
  - behavior: Absent evidence yields not_verified, a failed smoke yields failed, and neither yields a passed verdict.
  - entry_point: agent-workspace/apps/api/tests/idea_to_staging.py#collect_evidence

## AC#3 — Duration, agent cost and manual intervention count

- **test_mock_report_records_metrics** (pending) — A full mock run reports all three metrics.
  - ac: 3
  - sut: Report
  - behavior: Duration is at least zero, each cost part is a number and the intervention count is 3, excluding worker self-approvals.
  - entry_point: agent-workspace/apps/api/tests/idea_to_staging.py#Report

- **test_report_counts_manual_events** (pending) — Parametrized over reject, cancel, status PATCH and artifact version edit.
  - ac: 3
  - sut: Report
  - behavior: Each manual API event adds one intervention and worker events add none.
  - entry_point: agent-workspace/apps/api/tests/idea_to_staging.py#Report

- **test_report_unknown_cost_or_duration_is_unavailable** (pending) — Some or all cost parts are null, or a run has not started or finished.
  - ac: 3
  - sut: Report
  - behavior: Unknown values read unavailable and the total reads partial or unavailable, never zero.
  - entry_point: agent-workspace/apps/api/tests/idea_to_staging.py#Report

- **test_research_run_cost_recorded_and_exposed** (pending) — The model reply carries usage cost.
  - ac: 3
  - sut: post_chat, record_run_cost, RunOut
  - behavior: The run's public cost_usd equals the reported cost and the request asked for usage accounting.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/openrouter.py#post_chat

- **test_prd_and_architecture_run_costs_recorded** (pending) — Parametrized over both stages.
  - ac: 3
  - sut: run_prd, run_architecture
  - behavior: Each run stores its own reported cost.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/prd.py#run_prd

- **test_run_cost_accumulates_across_attempts** (pending) — A first attempt is billed but its output fails to parse, then a retry succeeds.
  - ac: 3
  - sut: record_run_cost
  - behavior: The stored cost is the sum of both attempts and recording does not block the worker.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/openrouter.py#record_run_cost

- **test_run_cost_with_one_unknown_attempt_is_not_reported_complete** (pending) — One attempt has a cost and another has none (gap: the plan's sum cannot show this).
  - ac: 3
  - sut: record_run_cost, Report
  - behavior: The report does not present the known portion as the run's complete cost.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/openrouter.py#record_run_cost

- **test_invalid_or_missing_cost_stays_null** (pending) — Parametrized over missing, negative, NaN, infinite and boolean values.
  - ac: 3
  - sut: post_chat, record_run_cost
  - behavior: cost_usd stays null and the run still succeeds.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/openrouter.py#post_chat

- **test_run_cost_migration_upgrades_and_downgrades** (pending) — Apply and revert revision 0006_run_cost.
  - ac: 3
  - sut: Run
  - behavior: Upgrade adds a nullable cost column with older rows null, and downgrade drops it.
  - entry_point: agent-workspace/apps/api/src/agent_workspace_api/models.py#Run

## AC#4 — English/LTR and navigation on existing screens

- **test_jsdom_document_is_english_ltr** (pending) — Read the shipped HTML document; label says not a real browser.
  - ac: 4
  - sut: index.html
  - behavior: The document declares lang "en" and dir "ltr".
  - entry_point: agent-workspace/apps/web/index.html#html

- **test_jsdom_every_screen_renders_english** (pending) — Every existing route, including tasks, ventures and venture detail.
  - ac: 4
  - sut: routes
  - behavior: Each route renders its expected heading, not the not-found page, with no right-to-left characters.
  - entry_point: agent-workspace/apps/web/src/routes.test.tsx#routes

- **test_jsdom_primary_navigation_reaches_each_screen** (pending) — Click every primary navigation link.
  - ac: 4
  - sut: Layout, NotFoundPage
  - behavior: Each click shows the destination's own heading and never the not-found page.
  - entry_point: agent-workspace/apps/web/src/routes.test.tsx#routes

## AC#5 — Honest report with real evidence

- **test_report_verdict_passed_only_when_all_checks_passed** (pending) — Parametrized over one failed and one not_verified check.
  - ac: 5
  - sut: Report
  - behavior: Any check that is not passed keeps the verdict from being passed.
  - entry_point: agent-workspace/apps/api/tests/idea_to_staging.py#Report

- **test_report_with_missing_expected_checks_is_not_passed** (pending) — Zero checks, or a run that stops midway and omits later checks (gap: an "all present checks passed" rule would pass these).
  - ac: 5
  - sut: Report
  - behavior: Every expected check that was never produced counts as not_verified and the verdict is not passed.
  - entry_point: agent-workspace/apps/api/tests/idea_to_staging.py#Report

- **test_mock_report_marks_live_checks_not_verified** (pending) — PR existence, staging reachability and Linear existence in mock mode.
  - ac: 5
  - sut: Report, Check
  - behavior: Every check has mode mock, live-only checks are not_verified, the header says orchestration only and the verdict is not passed.
  - entry_point: agent-workspace/apps/api/tests/idea_to_staging.py#Report

- **test_mock_report_never_links_fake_urls** (pending) — Inspect both rendered report files.
  - ac: 5
  - sut: Report
  - behavior: Fake URLs appear as plain text marked "(fake, not a link)" with no clickable or autolinked form.
  - entry_point: agent-workspace/apps/api/tests/idea_to_staging.py#Report

- **test_live_client_refuses_decision_actions** (pending) — Parametrized over approve, reject, cancel and a stage PATCH.
  - ac: 5
  - sut: LiveClient, RefusedAction
  - behavior: RefusedAction is raised and no request is sent.
  - entry_point: agent-workspace/apps/api/tests/live_idea_to_staging.py#LiveClient

## Missing coverage

The plan names no symbol in `live_idea_to_staging.py` for the behaviors below, so they have no skeleton. They still need tests, in `test_idea_to_staging.py`, with MockTransport.

- **AC#5, opt-in guard:** without `--live` the script exits 2 with zero requests.
- **AC#5, database guard:** a test database exits 3 before any request.
- **AC#5, human approval:** a rejection or changes-requested decision, or a decision on an older artifact version, is not treated as approval; a timeout marks the step failed. The plan says only "a human decision".
- **AC#5, PR verification:** HTTP 200 proves only that a PR exists. A closed, unrelated or wrong-head PR must not pass a PR evidence check.
- **AC#5, staging verification:** any HTTP 2xx proves only reachability. It must not stand in for the persisted smoke result.
- **AC#5, failed verification:** a 404 or transport error gives not_verified and plain text.
- **AC#1 and AC#5, partial run:** the report is written after an exception or timeout, with a verdict that is not passed.
- **AC#4 in the report:** the plan gives the report no AC4 check, so jsdom results are not linked and the verdict does not reflect them.
