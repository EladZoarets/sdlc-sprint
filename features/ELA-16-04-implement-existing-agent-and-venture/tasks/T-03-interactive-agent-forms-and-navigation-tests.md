---
id: T-03
title: Make agent chat, settings and create-agent forms interactive and extend navigation
  tests
owner: ''
status: done
solution: default
depends_on:
- T-02
complexity: M
complexity_rationale: Three fixture-backed controlled forms with local-only state
  and simple validation, following one pattern; the main cost is rewriting the disabled-state
  assertions and extending navigation coverage in routes.test.tsx.
files:
- verb: modify
  path: agent-workspace/apps/web/src/pages/agent-chat.tsx
- verb: modify
  path: agent-workspace/apps/web/src/pages/agent-settings.tsx
- verb: modify
  path: agent-workspace/apps/web/src/pages/new-agent.tsx
- verb: modify
  path: agent-workspace/apps/web/src/routes.test.tsx
- verb: verify
  path: agent-workspace/apps/web/src/App.tsx
- verb: verify
  path: agent-workspace/apps/web/src/components/layout.tsx
- verb: verify
  path: agent-workspace/apps/web/src/pages/agent-detail.tsx
definition_of_done:
- 'Chat composer is an enabled form: empty/whitespace shows ''Write a message before
  sending.'', a valid message is appended as a ''You'' message, the input clears and
  refocuses, no agent reply, and the helper text reads ''Messages stay in this browser
  session. The agent is not connected yet.'''
- Settings is an editable form (Role select, Personality textarea, Permission checkboxes)
  keyed by agent.id with required personality and >= 1 permission, 'Settings saved
  for this session.' status on save and Reset restoring fixture values
- New agent is a controlled form with the same validation and an enabled 'Create agent'
  that shows 'Agent draft created. Saving agents to the server is not available yet.'
  without any fetch beyond /api/health
- 'routes.test.tsx: the create-agent and chat disabled-state tests are rewritten as
  interaction tests, navigation covers desktop nav, mobile Sheet, every routed screen
  and the agent tabs, and the English/LTR block covers the new strings; all listed
  skeleton tests pass'
- npm run typecheck, npm run lint and npm test pass in apps/web; App.tsx and layout.tsx
  need no new routes or links
tests:
- test_desktop_nav_links_reach_each_top_level_screen
- test_mobile_sheet_nav_reaches_each_top_level_screen
- test_agent_card_tabs_chat_tasks_memory_settings_are_reachable
- test_unknown_route_renders_not_found_page
- test_every_routed_screen_renders_without_new_routes
- test_chat_empty_or_whitespace_message_shows_error_and_does_not_append
- test_chat_shows_browser_session_helper_text
- test_chat_send_hello_appends_user_message_clears_and_refocuses_input
- test_settings_clear_personality_save_shows_error_and_no_status
- test_settings_uncheck_all_permissions_save_shows_error
- test_settings_change_role_save_then_reset_restores_fixture
- test_settings_form_resets_when_switching_agent
- test_new_agent_missing_personality_or_permission_shows_errors_and_no_confirmation
- test_new_agent_valid_submit_shows_draft_confirmation_without_fetch
- test_all_new_ui_strings_are_english_and_ltr
- test_disabled_state_assertions_removed_from_routes_suite
wave: 2
chaos_status: skipped
---

## Scope

Make the three fixture-backed agent screens functional in place (`agent-chat.tsx`, `agent-settings.tsx`, `new-agent.tsx`), with local-only behaviour and inline English validation. In the same change, rewrite the matching disabled-state tests in `routes.test.tsx` and extend its navigation coverage (desktop nav, mobile Sheet, every route, agent tabs) so AC1 and AC5 are proven and CI stays green.

## Approach

Follows plan.md Implementation Steps 8-11.

1. Chat: composer becomes `<form aria-label="Send a message">` with Input and Send enabled. An empty or whitespace message shows "Write a message before sending." and appends nothing. A valid message is appended to local state as a `user` message, the input is cleared and refocused. Replace "Chat is not connected yet." with "Messages stay in this browser session. The agent is not connected yet.". No generated replies.
2. Settings: replace the read-only `<dl>` with `<form aria-label="Agent settings" key={agent.id}>` seeded from the `{ agent }` Outlet context (`agent-detail.tsx`, verify only). Role `<select>` from `roleOptions`, Personality `Textarea`, Permission checkboxes from `permissionOptions`, "Save changes" and "Reset". Personality required and at least one permission required. Save shows `role="status"` "Settings saved for this session."; Reset restores fixture values.
3. New agent: controlled form with the same rules; enable "Create agent". A valid submit shows `role="status"` "Agent draft created. Saving agents to the server is not available yet." and makes no `fetch`. Replace the old helper text.
4. `routes.test.tsx`: rewrite `test_create_agent_submit_is_disabled_with_helper_text` and `test_chat_composer_is_disabled_with_not_connected_text` as positive-interaction tests. Keep the `layout`, `navigation` and English/LTR blocks. Add desktop-nav and mobile-Sheet navigation per `layout.tsx#links`, a render of each route in `App.tsx`, and an agent-card click-through Chat → Tasks → Memory → Settings. Keep the not-found test. Extend the English/LTR block to the new validation and status strings, including the venture strings from T-02.

## Acceptance Criteria

- AC1: All routed screens are reachable through working navigation (desktop nav, mobile Sheet, agent tabs); no new routes are needed.
- AC3: Buttons, form validation and status messages behave meaningfully and remain in English.
- AC5: UI tests cover navigation and the major chat, settings and create-agent interactions.

## Notes

- Depends on T-02 because both tasks modify `routes.test.tsx`; T-02's venture rewrite lands first, and `test_disabled_state_assertions_removed_from_routes_suite` also checks that "Submit idea" is enabled.
- The agent-form validation rules (personality required, at least one permission) are plan assumptions that product has not confirmed.
- Local edits reset on tab navigation by design (page-local state).
