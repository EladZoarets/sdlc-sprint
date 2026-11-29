---
id: T-02
title: Build the workspace screens, navigation and routes
owner: ''
status: done
solution: default
depends_on:
- T-01
complexity: L
complexity_rationale: Ten pages plus layout and nested routing with outlet context,
  backed by a wide jsdom navigation test surface that has no user-event or global
  cleanup.
files:
- verb: modify
  path: agent-workspace/apps/web/src/App.tsx
- verb: modify
  path: agent-workspace/apps/web/src/components/layout.tsx
- verb: modify
  path: agent-workspace/apps/web/src/pages/home.tsx
- verb: modify
  path: agent-workspace/apps/web/src/pages/new-agent.tsx
- verb: modify
  path: agent-workspace/apps/web/src/pages/agent-detail.tsx
- verb: create
  path: agent-workspace/apps/web/src/pages/agent-chat.tsx
- verb: create
  path: agent-workspace/apps/web/src/pages/agent-tasks.tsx
- verb: create
  path: agent-workspace/apps/web/src/pages/agent-memory.tsx
- verb: create
  path: agent-workspace/apps/web/src/pages/agent-settings.tsx
- verb: create
  path: agent-workspace/apps/web/src/pages/tasks.tsx
- verb: create
  path: agent-workspace/apps/web/src/pages/venture-workspace.tsx
- verb: modify
  path: agent-workspace/apps/web/src/pages/not-found.tsx
- verb: create
  path: agent-workspace/apps/web/src/routes.test.tsx
- verb: modify
  path: agent-workspace/apps/web/src/app.test.tsx
- verb: modify
  path: agent-workspace/README.md
- verb: verify
  path: agent-workspace/apps/web/index.html
- verb: verify
  path: agent-workspace/apps/web/src/components/api-status.tsx
- verb: verify
  path: agent-workspace/apps/web/src/index.css
definition_of_done:
- Routes /, /agents/new, /agents/:id (with Chat, tasks, memory and settings children),
  /tasks, /ventures and the catch-all render their screens under the shared Layout,
  and the main navigation lists Team HQ, Tasks, Ventures and New agent
- Create Agent, chat composer and idea intake actions are disabled with English helper
  text where the plan gives it, approvals are read-only, and no API call is added
- Navigation and route tests in routes.test.tsx pass, the shell test in app.test.tsx
  expects the Team HQ heading, and the existing ApiStatus and tooling tests pass unchanged
- README Routes table and source tree are updated and a Design status section states
  that the original mockups were not found, visual fidelity is pending, how to restyle,
  and the ApiStatus colour follow-up; the same note goes in the PR description
- New UI uses existing theme tokens only, index.html keeps lang=en and dir=ltr, and
  npm run lint, typecheck, build and test succeed from the repo root
tests:
- test_layout_main_navigation_lists_all_top_level_destinations
- test_layout_shell_keeps_brand_and_api_status_on_every_route
- test_layout_marks_only_the_current_destination_active
- test_mobile_menu_offers_same_links_and_closes_after_navigation
- test_root_route_renders_team_hq_with_a_card_per_fixture_agent
- test_team_hq_shows_empty_state_when_there_are_no_agents
- test_team_hq_new_agent_action_opens_create_agent
- test_new_agent_route_renders_setup_form_and_not_agent_detail
- test_create_agent_form_has_labelled_fields_with_fixture_options
- test_create_agent_submit_is_disabled_with_helper_text
- test_create_agent_form_submission_is_suppressed
- test_agent_route_renders_header_and_workspace_tabs
- test_agent_index_route_shows_chat_conversation_with_chat_tab_active
- test_chat_composer_is_disabled_with_not_connected_text
- test_each_agent_tab_url_activates_only_its_own_tab
- test_agent_tasks_tab_shows_only_that_agents_tasks
- test_agent_tasks_tab_shows_empty_state_for_agent_without_tasks
- test_agent_memory_tab_lists_that_agents_memory_entries
- test_agent_memory_tab_shows_empty_state_for_agent_without_memory
- test_agent_settings_tab_shows_role_personality_and_permissions_read_only
- test_unknown_agent_shows_not_found_with_link_to_team_hq
- test_unknown_agent_tab_urls_show_agent_not_found
- test_unknown_agent_subpath_shows_page_not_found
- test_tasks_route_lists_all_tasks_and_activity
- test_tasks_page_agent_link_opens_that_agents_workspace
- test_ventures_route_renders_all_five_sections
- test_venture_stages_appear_in_pipeline_order
- test_venture_intake_and_approvals_offer_no_functional_actions
- test_unknown_path_shows_page_not_found
- test_main_navigation_clicks_move_between_top_level_pages
- test_card_click_then_tab_clicks_keep_the_same_agent
- test_rendered_routes_contain_no_rtl_characters
- test_shell_renders_brand_team_hq_heading_and_api_online
wave: 1
jira_key: ELA-29
chaos_status: skipped
---

## Scope

All screens on top of the T-01 foundation: the layout navigation, Team HQ, Create Agent, the Agent Workspace shell with its four tabs, global Tasks/Activity, Venture Workspace and the not-found page, wired into the route tree, with route and navigation tests and the README update. No API integration and no persistence.

## Approach

Follow `plan.md` Implementation Steps 4 to 9.

1. Layout: set `links` to Team HQ `/` (end), Tasks `/tasks`, Ventures `/ventures`, New agent `/agents/new`; give `nav` `aria-label="Main"`; keep the brand, `ApiStatus`, the `Sheet` and the `max-w-5xl` container.
2. Pages: `HomePage` becomes Team HQ (`PageHeader`, New agent link button, responsive `AgentCard` grid, empty state). `NewAgentPage` gets role, personality, permissions and avatar fields, `preventDefault`, a disabled submit and "Saving agents is not available yet.". `AgentDetailPage` resolves `getAgent(id)`, shows "Agent not found" with a Team HQ link for unknown ids, otherwise the header, a `nav aria-label="Agent workspace sections"` of `NavLink`s (Chat with `end`) and `<Outlet context={{ agent }} />`. Tab pages read the agent with `useOutletContext`; the chat composer is disabled with "Chat is not connected yet.". `TasksPage` shows all tasks with agent links plus "Activity". `VentureWorkspacePage` has Idea intake, Workflow stages, Artifacts, Approvals and Execution monitoring. `NotFoundPage` adopts `PageHeader` with the same strings.
3. Routes in `App.tsx`: add `tasks` and `ventures`; make `agents/:id` a parent with `index`, `tasks`, `memory` and `settings` children; keep `agents/new` and `*`.
4. Tests: explicit vitest imports, `cleanup()` and `vi.unstubAllGlobals()` in `afterEach`, stubbed `fetch`, `MemoryRouter initialEntries`, `fireEvent.click`, `toBeTruthy`/`getAttribute`. Update the shell test in `app.test.tsx` for the "Team HQ" heading.
5. README: `## Routes` table (seven paths), `apps/web/src` tree with `fixtures/`, new `## Design status` section.

## Acceptance Criteria

- AC1: the missing design assets are reported as a blocker to visual fidelity in the README and the PR description.
- AC2: the page shell, navigation, typography and responsive layout are shared and keep the current styling.
- AC3: routes exist for the Agent Dashboard, Agent Detail/Chat, Tasks/Activity, Agent Setup and Venture Workspace.
- AC4: all user-visible strings are English/LTR and component and route tests pass.

## Notes

- The empty Team HQ test substitutes an empty agents fixture; scope that mock to the one test so other route tests keep the real fixtures.
- `/agents/new/tasks` matches `agents/:id/tasks` and renders "Agent not found"; this is accepted by the plan.
- Manual check: grid breakpoints and the desktop/mobile navigation switch are not covered by jsdom.
