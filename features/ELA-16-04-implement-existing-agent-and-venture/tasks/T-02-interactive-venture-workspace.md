---
id: T-02
title: Make the Venture workspace interactive
owner: ''
status: done
solution: default
depends_on:
- T-01
complexity: L
complexity_rationale: 'Largest behavioural change in the story: async submit/refresh
  lifecycle with abort handling, validation, local approvals and empty states, plus
  a new interaction test file with URL-routed fetch mocks and a rewrite of an existing
  routes test.'
files:
- verb: modify
  path: agent-workspace/apps/web/src/pages/venture-workspace.tsx
- verb: create
  path: agent-workspace/apps/web/src/pages/venture-workspace.test.tsx
- verb: modify
  path: agent-workspace/apps/web/src/routes.test.tsx
- verb: verify
  path: agent-workspace/apps/web/src/components/api-status.tsx
definition_of_done:
- Idea intake is a form with a controlled 'Venture name' input and 'Your idea' textarea;
  validation (trimmed name 1-200, idea <= 5000) shows inline errors with aria-invalid/aria-describedby
  and sends no POST on failure
- Submit calls createVenture, shows 'Submitting…' disabled while pending, aborts on
  unmount with signal.aborted guards, renders API stages via stageTitles (kind fallback),
  empty artifacts/approvals, one created log entry and a 'Venture created.' status;
  errors render role=alert and keep form values
- '''Refresh status'' appears only after create, sits outside the stage <ol>, calls
  getVenture, shows ''Refreshing…'' while pending and an inline alert on failure'
- Approve/Reject buttons (aria-label includes approval title) update approval, stage
  status and log in local state only, with the browser-session helper text; the shared
  venture fixture is never mutated (structuredClone) and nothing is fetched on mount
- venture-workspace.test.tsx covers all listed skeletons, routes.test.tsx's no-functional-actions
  venture test is rewritten as a positive interaction test, and the full npm test,
  typecheck and lint pass in apps/web
tests:
- test_valid_submit_renders_api_stages_in_order_with_titles
- test_valid_submit_shows_empty_artifacts_and_approvals_and_created_log_entry
- test_valid_submit_updates_header_and_clears_form
- test_empty_stages_array_shows_no_stages_yet
- test_unknown_stage_kind_falls_back_to_kind_string
- test_refresh_status_hidden_before_venture_created
- test_refresh_status_updates_stage_badge
- test_refresh_status_button_disabled_and_reads_refreshing_while_pending
- test_refresh_status_button_is_outside_stage_list
- test_approve_architecture_approval_updates_stage_log_and_pending_list
- test_reject_architecture_approval_marks_stage_rejected_and_logs
- test_approval_buttons_have_accessible_names_including_title
- test_approve_reject_makes_no_network_call
- test_approvals_helper_text_states_browser_session_only
- test_approval_does_not_mutate_shared_venture_fixture
- test_venture_page_makes_no_fetch_on_mount
- test_existing_five_sections_and_stage_order_still_pass
- test_venture_submit_with_empty_or_whitespace_name_shows_error_and_no_post
- test_venture_name_201_chars_rejected_200_chars_accepted
- test_venture_idea_5001_chars_rejected_5000_accepted
- test_venture_submit_button_reads_submitting_and_is_disabled_while_pending
- test_venture_api_envelope_error_shows_alert_and_keeps_form_values
- test_venture_network_failure_shows_could_not_reach_api
- test_venture_refresh_error_shows_inline_alert_and_keeps_stages
- test_venture_unmount_during_pending_submit_aborts_without_state_warning
- test_venture_intake_and_approvals_offer_functional_actions
wave: 1
chaos_status: skipped
---

## Scope

Turn `apps/web/src/pages/venture-workspace.tsx` into a working screen: idea intake that creates a venture through the API, a stage timeline that can be refreshed from the API, artifacts and execution log with empty states, and local-only Approve/Reject. Add `venture-workspace.test.tsx` and rewrite the venture test in `routes.test.tsx` that currently asserts there are no functional actions, so CI stays green in the same change.

## Approach

Follows plan.md Implementation Steps 3-7 and 12, and the venture part of step 11.

1. State: keep the page shell and the five `Section`s. `useState<Venture>(() => structuredClone(venture))` plus `apiVentureId: string | null`. No fetch on mount.
2. Intake: `<form aria-label="Idea intake form">` with a new `Input` labelled "Venture name" and the existing "Your idea" `Textarea`, both controlled. Validate on submit: "Enter a venture name.", "Venture name must be 200 characters or fewer.", "Idea must be 5,000 characters or fewer.".
3. Submit lifecycle: copy the `ApiStatus` pattern (`components/api-status.tsx`, verify only): `AbortController` in a ref, aborted in a `useEffect` cleanup, `signal.aborted` guard before each `setState`. Button reads "Submitting…" and is disabled while pending.
4. Success: map `ApiVenture` into `Venture` (stage title `stageTitles[kind] ?? kind`; artifacts/approvals empty; one log entry `Venture "<name>" created.`), update header description, clear the form, announce "Venture created." in `role="status"`.
5. Failure: `role="alert"` with `ApiRequestError.message`; a network `TypeError` shows "Could not reach the API. Check that it is running and try again."; keep form values.
6. Timeline: "Refresh status" button only when `apiVentureId` is set, placed outside the `<ol>` so stage `<li>` text stays as the existing order test expects. "Refreshing…" while busy, inline alert on error. Empty states "No stages yet.", "No artifacts yet.", "No execution events yet.".
7. Approvals: each pending row gets "Approve" and "Reject" with an `aria-label` including the title. Clicking sets the approval status, the matching stage status and appends e.g. "Approve the architecture proposal: approved.". Add "Approval decisions are kept in this browser session until the approval service is connected." No PATCH (the API refuses gate decisions).
8. Tests: `venture-workspace.test.tsx` renders `App` in `MemoryRouter` at `/ventures` (same `renderAt` approach), overriding `fetch` per test and routing responses by URL so `/api/health` stays pending. In `routes.test.tsx`, replace `test_venture_intake_and_approvals_offer_no_functional_actions` with `test_venture_intake_and_approvals_offer_functional_actions` and keep the five-sections and stage-order tests passing.

## Acceptance Criteria

- AC2: Venture screen supports idea entry, stage timeline, artifacts, approval actions and execution status using fixtures or the existing API.
- AC3: Buttons, validation and empty/loading/error states behave meaningfully and are in English.
- AC5: UI tests cover the venture interactions.

## Notes

- Depends on T-01 for `createVenture`, `getVenture`, `ApiRequestError` and `stageTitles`.
- `routes.test.tsx` is also modified by T-03, which depends on this task, so edits to that file are ordered.
- Confirm the page's actual export name (the test plan assumes `VentureWorkspacePage`).
- The "Venture name" field is the only layout addition (the API requires a name). Product has not confirmed it yet; see the plan's open questions.
