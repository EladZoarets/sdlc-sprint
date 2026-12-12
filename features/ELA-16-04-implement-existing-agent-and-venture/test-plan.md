---
qa_input_hash: 75c0881f890f1b0c3007d0bb8dd86dd5042e966478ed0d5bf7ee6bc0135a4656
---
## AC#1 — All screens present in supplied designs are implemented and reachable through working navigation

- **test_desktop_nav_links_reach_each_top_level_screen** (pending) — From `/`, click each `links` entry (Team HQ, Tasks, Ventures, New agent) in the desktop nav (routes.test.tsx).
  - ac: 1
  - sut: App, links
  - behavior: Clicking each nav link renders that screen's h1, and the clicked link has `aria-current="page"`.
  - entry_point: agent-workspace/apps/web/src/components/layout.tsx#links

- **test_mobile_sheet_nav_reaches_each_top_level_screen** (pending) — Open the mobile `Sheet` and use it to reach each top-level screen.
  - ac: 1
  - sut: App, links
  - behavior: Each link in the mobile Sheet goes to the matching screen and its h1 renders.
  - entry_point: agent-workspace/apps/web/src/components/layout.tsx#links

- **test_agent_card_tabs_chat_tasks_memory_settings_are_reachable** (pending) — From Team HQ, open an agent card, then click Chat, Tasks, Memory and Settings in turn.
  - ac: 1
  - sut: App
  - behavior: Each agent tab renders its panel for the selected agent, using the `{ agent }` Outlet context.
  - entry_point: agent-workspace/apps/web/src/App.tsx#App

- **test_unknown_route_renders_not_found_page** (pending) — The existing `/does-not-exist` test is kept.
  - ac: 1
  - sut: App
  - behavior: Going to an unknown route renders the not-found page.
  - entry_point: agent-workspace/apps/web/src/App.tsx#App

- **test_every_routed_screen_renders_without_new_routes** (pending) — Render each route in the `App.tsx` route table (`/`, `agents/new`, `agents/:id` and its 4 tabs, `tasks`, `ventures`) (from plan §Risks: "treat all routed screens as the full set").
  - ac: 1
  - sut: App
  - behavior: Every route listed in the plan renders a page heading and no route falls through to not-found.
  - entry_point: agent-workspace/apps/web/src/App.tsx#App

## AC#2 — Venture screen supports idea entry, stage timeline, artifacts, approval actions and execution status using fixtures or existing API

- **test_create_venture_posts_name_and_description_to_ventures** (pending) — `createVenture` sends the correct URL, method, headers and JSON body (api.test.ts).
  - ac: 2
  - sut: createVenture
  - behavior: Calling createVenture sends a POST to `${apiBaseUrl()}/ventures` with a `Content-Type: application/json` body that holds only `name` and `description`, and returns the parsed ApiVenture on 201.
  - entry_point: agent-workspace/apps/web/src/lib/api.ts#createVenture

- **test_create_venture_omits_empty_description** (pending) — An empty idea must not be sent, because the API uses `extra="forbid"` (from plan §Risks).
  - ac: 2
  - sut: createVenture
  - behavior: When the description is empty, the request body contains only `name`.
  - entry_point: agent-workspace/apps/web/src/lib/api.ts#createVenture

- **test_create_venture_throws_on_non_201_success_status** (pending) — Any status other than 201 counts as failure.
  - ac: 2
  - sut: createVenture, ApiRequestError
  - behavior: A 200 or other non-201 response makes createVenture throw ApiRequestError instead of returning data.
  - entry_point: agent-workspace/apps/web/src/lib/api.ts#createVenture

- **test_get_venture_gets_encoded_id_and_parses_200** (pending) — `getVenture` builds the URL with `encodeURIComponent(id)`.
  - ac: 2
  - sut: getVenture
  - behavior: getVenture sends a GET to `${apiBaseUrl()}/ventures/<encoded id>` and returns the parsed ApiVenture on 200.
  - entry_point: agent-workspace/apps/web/src/lib/api.ts#getVenture

- **test_get_venture_throws_on_non_200_status** (pending) — For example, a 404 envelope.
  - ac: 2
  - sut: getVenture, ApiRequestError
  - behavior: A non-200 response makes getVenture throw ApiRequestError with the envelope code and message.
  - entry_point: agent-workspace/apps/web/src/lib/api.ts#getVenture

- **test_stage_titles_covers_every_stage_kind_and_matches_fixture** (pending) — fixtures.test.ts.
  - ac: 2
  - sut: stageTitles
  - behavior: stageTitles has a key for every StageKind, and each value equals the matching `venture.stages[i].title`.
  - entry_point: agent-workspace/apps/web/src/fixtures/venture.ts#stageTitles

- **test_valid_submit_renders_api_stages_in_order_with_titles** (pending) — `fetch` resolves 201 with an ApiVenture (venture-workspace.test.tsx).
  - ac: 2
  - sut: VentureWorkspacePage
  - behavior: After a valid submit, Workflow stages lists the response stages in pipeline order, with titles from stageTitles, and "Venture created." is announced in a `role="status"` element.
  - entry_point: agent-workspace/apps/web/src/pages/venture-workspace.tsx#VentureWorkspacePage

- **test_valid_submit_shows_empty_artifacts_and_approvals_and_created_log_entry** (pending) — A new API venture has no artifacts or approvals.
  - ac: 2
  - sut: VentureWorkspacePage
  - behavior: After creation, Artifacts shows "No artifacts yet.", Approvals shows "No pending approvals.", and the execution log has exactly one entry: Venture "<name>" created.
  - entry_point: agent-workspace/apps/web/src/pages/venture-workspace.tsx#VentureWorkspacePage

- **test_valid_submit_updates_header_and_clears_form** (pending) — Post-success housekeeping.
  - ac: 2
  - sut: VentureWorkspacePage
  - behavior: After a 201, the page header description shows the new venture, and the Venture name and Your idea fields are empty.
  - entry_point: agent-workspace/apps/web/src/pages/venture-workspace.tsx#VentureWorkspacePage

- **test_empty_stages_array_shows_no_stages_yet** (pending) — Degenerate API response (from plan §Risks).
  - ac: 2
  - sut: VentureWorkspacePage
  - behavior: When the 201 response has `stages: []`, Workflow stages shows "No stages yet.".
  - entry_point: agent-workspace/apps/web/src/pages/venture-workspace.tsx#VentureWorkspacePage

- **test_unknown_stage_kind_falls_back_to_kind_string** (pending) — Degenerate API response (from plan §Risks).
  - ac: 2
  - sut: VentureWorkspacePage
  - behavior: A stage whose kind has no stageTitles entry renders with the raw kind string as its title.
  - entry_point: agent-workspace/apps/web/src/pages/venture-workspace.tsx#VentureWorkspacePage

- **test_refresh_status_hidden_before_venture_created** (pending) — With only fixture data, there is nothing to refresh.
  - ac: 2
  - sut: VentureWorkspacePage
  - behavior: Before a successful create, no "Refresh status" button is rendered.
  - entry_point: agent-workspace/apps/web/src/pages/venture-workspace.tsx#VentureWorkspacePage

- **test_refresh_status_updates_stage_badge** (pending) — After a create, GET returns an updated stage status.
  - ac: 2
  - sut: VentureWorkspacePage, getVenture
  - behavior: Clicking "Refresh status" calls GET /ventures/{id} and the stage status badge shows the new value.
  - entry_point: agent-workspace/apps/web/src/pages/venture-workspace.tsx#VentureWorkspacePage

- **test_refresh_status_button_disabled_and_reads_refreshing_while_pending** (pending) — Pending state of the refresh call.
  - ac: 2
  - sut: VentureWorkspacePage
  - behavior: While the GET is pending, the button reads "Refreshing…" and is disabled.
  - entry_point: agent-workspace/apps/web/src/pages/venture-workspace.tsx#VentureWorkspacePage

- **test_refresh_status_button_is_outside_stage_list** (pending) — Keeps stage `<li>` textContent stable (from plan §Verified Implementation Evidence: routes.test.tsx stage-order assertion).
  - ac: 2
  - sut: VentureWorkspacePage
  - behavior: The "Refresh status" button is not inside the stage `<ol>`, so the text of each stage list item contains only the stage content.
  - entry_point: agent-workspace/apps/web/src/pages/venture-workspace.tsx#VentureWorkspacePage

- **test_approve_architecture_approval_updates_stage_log_and_pending_list** (pending) — Approve is handled in local state.
  - ac: 2
  - sut: VentureWorkspacePage
  - behavior: Clicking Approve on the architecture approval removes the row, sets the Architecture stage to Approved, adds a log entry ending in ": approved.", and shows "No pending approvals." once none are left.
  - entry_point: agent-workspace/apps/web/src/pages/venture-workspace.tsx#VentureWorkspacePage

- **test_reject_architecture_approval_marks_stage_rejected_and_logs** (pending) — Reject is handled in local state.
  - ac: 2
  - sut: VentureWorkspacePage
  - behavior: Clicking Reject on the architecture approval sets the Architecture stage to Rejected and adds a log entry ending in ": rejected.".
  - entry_point: agent-workspace/apps/web/src/pages/venture-workspace.tsx#VentureWorkspacePage

- **test_approval_buttons_have_accessible_names_including_title** (pending) — Approve/Reject must be told apart per row.
  - ac: 2
  - sut: VentureWorkspacePage
  - behavior: Each pending approval's Approve and Reject buttons have an aria-label that includes the approval title.
  - entry_point: agent-workspace/apps/web/src/pages/venture-workspace.tsx#VentureWorkspacePage

- **test_approve_reject_makes_no_network_call** (pending) — The API refuses gate decisions (from plan §Risks: `update_stage_status` returns 422).
  - ac: 2
  - sut: VentureWorkspacePage
  - behavior: Approving or rejecting calls fetch for nothing except `/api/health`; no PATCH is sent.
  - entry_point: agent-workspace/apps/web/src/pages/venture-workspace.tsx#VentureWorkspacePage

- **test_approvals_helper_text_states_browser_session_only** (pending) — The user is told that decisions are not saved.
  - ac: 2
  - sut: VentureWorkspacePage
  - behavior: The Approvals section shows "Approval decisions are kept in this browser session until the approval service is connected.".
  - entry_point: agent-workspace/apps/web/src/pages/venture-workspace.tsx#VentureWorkspacePage

- **test_approval_does_not_mutate_shared_venture_fixture** (pending) — Fixture state must not leak between tests (from plan §Risks).
  - ac: 2
  - sut: VentureWorkspacePage, venture
  - behavior: After an approve and a re-render, the page shows the original pending approval again, and the exported `venture` fixture is unchanged.
  - entry_point: agent-workspace/apps/web/src/pages/venture-workspace.tsx#VentureWorkspacePage

- **test_venture_page_makes_no_fetch_on_mount** (pending) — Mount must not start a request, because of the never-resolving fetch stub (from plan §Risks).
  - ac: 2
  - sut: VentureWorkspacePage
  - behavior: Rendering `/ventures` sends no request to `/api/ventures`, and the five sections render from the fixture.
  - entry_point: agent-workspace/apps/web/src/pages/venture-workspace.tsx#VentureWorkspacePage

- **test_existing_five_sections_and_stage_order_still_pass** (pending) — Regression guard for the existing venture tests.
  - ac: 2
  - sut: VentureWorkspacePage
  - behavior: The five labelled section regions render, and the fixture stages appear in the original order with unchanged list item text.
  - entry_point: agent-workspace/apps/web/src/pages/venture-workspace.tsx#VentureWorkspacePage

## AC#3 — Buttons, form validation and empty/loading/error states behave meaningfully and remain in English

- **test_venture_submit_with_empty_or_whitespace_name_shows_error_and_no_post** (pending) — Trim before validating.
  - ac: 3
  - sut: VentureWorkspacePage
  - behavior: Submitting an empty or whitespace-only name shows "Enter a venture name." inline, sets `aria-invalid` and `aria-describedby` on the field, and sends no POST.
  - entry_point: agent-workspace/apps/web/src/pages/venture-workspace.tsx#VentureWorkspacePage

- **test_venture_name_201_chars_rejected_200_chars_accepted** (pending) — Boundary of `VentureCreate` (from plan §Risks).
  - ac: 3
  - sut: VentureWorkspacePage
  - behavior: A 201-character name shows "Venture name must be 200 characters or fewer." and sends no POST. A name of exactly 200 characters is submitted.
  - entry_point: agent-workspace/apps/web/src/pages/venture-workspace.tsx#VentureWorkspacePage

- **test_venture_idea_5001_chars_rejected_5000_accepted** (pending) — Idea length boundary.
  - ac: 3
  - sut: VentureWorkspacePage
  - behavior: A 5001-character idea shows "Idea must be 5,000 characters or fewer." and sends no POST. A 5000-character idea is submitted.
  - entry_point: agent-workspace/apps/web/src/pages/venture-workspace.tsx#VentureWorkspacePage

- **test_venture_submit_button_reads_submitting_and_is_disabled_while_pending** (pending) — Loading state, which also guards against a double-click (from plan §Risks).
  - ac: 3
  - sut: VentureWorkspacePage
  - behavior: While the POST is pending, the button reads "Submitting…" and is disabled, and a second click sends no second POST.
  - entry_point: agent-workspace/apps/web/src/pages/venture-workspace.tsx#VentureWorkspacePage

- **test_venture_api_envelope_error_shows_alert_and_keeps_form_values** (pending) — The API returns a 422 `{"error":{"code":"validation_error","message":...}}`.
  - ac: 3
  - sut: VentureWorkspacePage
  - behavior: A `role="alert"` element shows the API error message, and the Venture name and idea fields keep what was entered.
  - entry_point: agent-workspace/apps/web/src/pages/venture-workspace.tsx#VentureWorkspacePage

- **test_venture_network_failure_shows_could_not_reach_api** (pending) — `fetch` rejects with a TypeError.
  - ac: 3
  - sut: VentureWorkspacePage
  - behavior: The alert reads "Could not reach the API. Check that it is running and try again." and the form values are kept.
  - entry_point: agent-workspace/apps/web/src/pages/venture-workspace.tsx#VentureWorkspacePage

- **test_venture_refresh_error_shows_inline_alert_and_keeps_stages** (pending) — GET fails after a create.
  - ac: 3
  - sut: VentureWorkspacePage
  - behavior: A failed refresh shows an inline alert in Workflow stages, the stages shown before stay unchanged, and the button is enabled again.
  - entry_point: agent-workspace/apps/web/src/pages/venture-workspace.tsx#VentureWorkspacePage

- **test_venture_unmount_during_pending_submit_aborts_without_state_warning** (pending) — Abort lifecycle that mirrors ApiStatus.
  - ac: 3
  - sut: VentureWorkspacePage
  - behavior: Unmounting while the POST is pending aborts the request signal and logs no React state-update warning.
  - entry_point: agent-workspace/apps/web/src/pages/venture-workspace.tsx#VentureWorkspacePage

- **test_api_envelope_error_maps_to_api_request_error_code_and_message** (pending) — `parseError` envelope path, tested through the public client.
  - ac: 3
  - sut: createVenture, ApiRequestError
  - behavior: An error response with the `{"error":{code,message}}` body throws an ApiRequestError carrying that code, message and HTTP status.
  - entry_point: agent-workspace/apps/web/src/lib/api.ts#ApiRequestError

- **test_api_non_json_error_falls_back_to_status_message** (pending) — A non-JSON 500 body.
  - ac: 3
  - sut: createVenture, ApiRequestError
  - behavior: A non-JSON 500 response throws an ApiRequestError with message "Request failed with status 500" and code "http.500".
  - entry_point: agent-workspace/apps/web/src/lib/api.ts#ApiRequestError

- **test_api_fastapi_detail_shape_falls_back_to_generic_message** (pending) — FastAPI's default 422 `detail` shape, which has no envelope (from plan §Risks).
  - ac: 3
  - sut: createVenture, ApiRequestError
  - behavior: A JSON error body with no `error.message` throws an ApiRequestError with the status-based fallback message.
  - entry_point: agent-workspace/apps/web/src/lib/api.ts#ApiRequestError

- **test_api_fetch_rejection_propagates** (pending) — The client does not swallow network or abort failures.
  - ac: 3
  - sut: createVenture, getVenture
  - behavior: When fetch rejects, the original error reaches the caller and is not wrapped as an ApiRequestError.
  - entry_point: agent-workspace/apps/web/src/lib/api.ts#createVenture

- **test_chat_empty_or_whitespace_message_shows_error_and_does_not_append** (pending) — Composer validation at `/agents/:id/chat`.
  - ac: 3
  - sut: App
  - behavior: Sending an empty or whitespace message shows "Write a message before sending." and the message list stays the same.
  - entry_point: agent-workspace/apps/web/src/pages/apps/web/src/App.tsx#App

- **test_chat_shows_browser_session_helper_text** (pending) — The old "not connected" copy is replaced.
  - ac: 3
  - sut: App
  - behavior: The chat tab shows "Messages stay in this browser session. The agent is not connected yet." and no longer shows "Chat is not connected yet.".
  - entry_point: agent-workspace/apps/web/src/App.tsx#App

- **test_settings_clear_personality_save_shows_error_and_no_status** (pending) — Settings validation at `/agents/:id/settings`.
  - ac: 3
  - sut: App
  - behavior: Saving with an empty personality shows an inline error, and "Settings saved for this session." does not appear.
  - entry_point: agent-workspace/apps/web/src/App.tsx#App

- **test_settings_uncheck_all_permissions_save_shows_error** (pending) — At least one permission is required.
  - ac: 3
  - sut: App
  - behavior: Saving with every permission unchecked shows an inline error and no success status.
  - entry_point: agent-workspace/apps/web/src/App.tsx#App

- **test_new_agent_missing_personality_or_permission_shows_errors_and_no_confirmation** (pending) — Create-agent validation at `/agents/new`.
  - ac: 3
  - sut: App
  - behavior: Submitting with no personality or no permission shows inline errors, and the draft-created status does not appear.
  - entry_point: agent-workspace/apps/web/src/App.tsx#App

- **test_all_new_ui_strings_are_english_and_ltr** (pending) — The existing English/LTR block, extended to the new strings.
  - ac: 3
  - sut: App
  - behavior: Every screen, including the new validation, status and alert messages, renders English left-to-right text, and the existing English/LTR block still passes.
  - entry_point: agent-workspace/apps/web/src/App.tsx#App

## AC#4 — Desktop/mobile visual comparisons against actual provided mockups are recorded; missing mockups are flagged rather than invented

- **test_readme_design_status_lists_every_screen_with_missing_mockup** (pending) — Checks the README "Design status" table (the plan treats this as a document check; it may be done by manual review).
  - ac: 4
  - sut: README Design status table
  - behavior: The table has the columns Screen, Route, Mockup, Desktop (1280px), Mobile (375px) and Notes. It has a row for each of Team HQ, Create agent, Agent chat, Agent tasks, Agent memory, Agent settings, Tasks & activity, Venture workspace and Not found, and every Mockup cell reads "Missing — not invented".
  - entry_point: agent-workspace/README.md#Design status

- **test_readme_desktop_mobile_cells_are_recorded_or_marked_pending** (pending) — No visual result is invented.
  - ac: 4
  - sut: README Design status table
  - behavior: Every Desktop and Mobile cell holds either a recorded manual check result or "Pending manual check". None is empty.
  - entry_point: agent-workspace/README.md#Design status

## AC#5 — UI tests cover navigation and major interactions

- **test_chat_send_hello_appends_user_message_clears_and_refocuses_input** (pending) — Rewritten from `test_chat_composer_is_disabled_with_not_connected_text`.
  - ac: 5
  - sut: App
  - behavior: Sending "Hello" adds it to the list as a "You" message, clears the input and returns focus to it. No agent reply is generated.
  - entry_point: agent-workspace/apps/web/src/App.tsx#App

- **test_settings_change_role_save_then_reset_restores_fixture** (pending) — Save/reset in local state.
  - ac: 5
  - sut: App
  - behavior: Changing the Role and saving shows "Settings saved for this session.", and clicking Reset puts back the fixture role, personality and permissions.
  - entry_point: agent-workspace/apps/web/src/App.tsx#App

- **test_settings_form_resets_when_switching_agent** (pending) — `key={agent.id}` reset (from plan §Implementation Steps 9).
  - ac: 5
  - sut: App
  - behavior: After editing one agent's settings and then opening another agent's Settings tab, the form shows the second agent's fixture values.
  - entry_point: agent-workspace/apps/web/src/App.tsx#App

- **test_new_agent_valid_submit_shows_draft_confirmation_without_fetch** (pending) — Rewritten from `test_create_agent_submit_is_disabled_with_helper_text`.
  - ac: 5
  - sut: App
  - behavior: A valid Create agent submit shows "Agent draft created. Saving agents to the server is not available yet." in a status element, and fetch is called only for `/api/health`.
  - entry_point: agent-workspace/apps/web/src/App.tsx#App

- **test_venture_intake_and_approvals_offer_functional_actions** (pending) — Rewritten from `test_venture_intake_and_approvals_offer_no_functional_actions`.
  - ac: 5
  - sut: VentureWorkspacePage
  - behavior: On `/ventures`, "Submit idea" is enabled, and each pending approval shows enabled Approve and Reject buttons.
  - entry_point: agent-workspace/apps/web/src/pages/venture-workspace.tsx#VentureWorkspacePage

- **test_disabled_state_assertions_removed_from_routes_suite** (pending) — Regression guard for the CI risk named in plan §Risks.
  - ac: 5
  - sut: App
  - behavior: "Create agent", "Send" and "Submit idea" are enabled when their screens first render, so the old disabled-state expectations no longer apply.
  - entry_point: agent-workspace/apps/web/src/App.tsx#App

## Missing coverage

- **Page component symbols for chat, settings and new-agent:** plan.md names the files (`agent-chat.tsx`, `agent-settings.tsx`, `new-agent.tsx`) but not their exported component names. These skeletons use `App` as the sut, rendered at the matching route through `renderAt` (the approach plan.md describes). The senior-developer may narrow the entry_point to the exported page component once it is confirmed. One skeleton (`test_chat_empty_or_whitespace_message_shows_error_and_does_not_append`) points at `apps/web/src/App.tsx#App` and should be read as rendered via `App.tsx#App`.
- **VentureWorkspacePage export name:** taken from the plan's sequence diagram participant. Confirm it matches the actual export in `venture-workspace.tsx`.
- **AC4 visual comparison:** desktop (1280px) and mobile (375px) comparisons need a person to check them; Playwright and screenshot tooling are out of scope. Automated skeletons can only check that the README table exists and is complete. No mockups were supplied, so no comparison against designs is possible, and none is invented.
- **AC1 "screens present in supplied designs":** no designs exist. The plan treats the `App.tsx` route table as the full set of screens. This needs product confirmation.
- **Validation rules for agent forms** (personality required, at least one permission) are plan assumptions that the spec does not state. The skeletons follow the plan; product should confirm.
- **The live API's 422 shape** (envelope or FastAPI `detail`) is unconfirmed. Both paths have skeletons, but the real-API check is a manual build-time step.
