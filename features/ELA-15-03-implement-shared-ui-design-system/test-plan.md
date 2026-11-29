---
qa_input_hash: 3c2eca9ccd1754427ed42d17da6a84daf38000c622449abc88421b81b90dbcc5
---
## AC#2 — Reusable page shell, navigation, typography, components and responsive styles

- **test_page_header_renders_title_as_level_one_heading_with_description_and_actions** (pending) — All three slots appear when supplied.
  - ac: 2
  - sut: PageHeader
  - behavior: The title is exposed as a level-one heading, and the description and the actions content are both visible.
  - entry_point: agent-workspace/apps/web/src/components/page-header.tsx#PageHeader

- **test_page_header_renders_title_only_when_optional_slots_are_omitted** (pending) — Omitted description and actions leave no stray content.
  - ac: 2
  - sut: PageHeader
  - behavior: With only a title, the header renders the heading and no description or action text.
  - entry_point: agent-workspace/apps/web/src/components/page-header.tsx#PageHeader

- **test_status_badge_renders_english_label_for_every_status** (pending) — Parametrized over every agent, task and venture stage status, including pending and cancelled.
  - ac: 2
  - sut: StatusBadge
  - behavior: Each supported status renders its own non-empty English label.
  - entry_point: agent-workspace/apps/web/src/components/status-badge.tsx#StatusBadge

- **test_agent_avatar_renders_for_every_avatar_option** (pending) — Parametrized over the fixture avatar options (from plan §Implementation Steps).
  - ac: 2
  - sut: AgentAvatar
  - behavior: Every avatar option renders visible avatar content (initials or icon) without an error.
  - entry_point: agent-workspace/apps/web/src/components/agent-avatar.tsx#AgentAvatar

- **test_agent_card_shows_name_role_and_status** (pending) — Card content comes from the agent passed in.
  - ac: 2
  - sut: AgentCard
  - behavior: The card shows the agent's name, role and English status label.
  - entry_point: agent-workspace/apps/web/src/components/agent-card.tsx#AgentCard

- **test_agent_card_links_to_the_agent_workspace** (pending) — The link target is built from the agent id.
  - ac: 2
  - sut: AgentCard
  - behavior: The card link points to the workspace path for that agent's id.
  - entry_point: agent-workspace/apps/web/src/components/agent-card.tsx#AgentCard

- **test_task_list_renders_one_row_per_task_with_status** (pending) — Shared list shows every task it receives.
  - ac: 2
  - sut: TaskList
  - behavior: Each supplied task appears exactly once with its title and status label, and the empty message is absent.
  - entry_point: agent-workspace/apps/web/src/components/task-list.tsx#TaskList

- **test_task_list_shows_empty_message_for_no_tasks** (pending) — Degenerate input of an empty list (from plan §Risks).
  - ac: 2
  - sut: TaskList
  - behavior: Given no tasks, the supplied empty message is shown and no task rows are rendered.
  - entry_point: agent-workspace/apps/web/src/components/task-list.tsx#TaskList

- **test_layout_main_navigation_lists_all_top_level_destinations** (pending) — The labelled main navigation exposes the four entries.
  - ac: 2
  - sut: Layout
  - behavior: The navigation labelled "Main" contains Team HQ, Tasks, Ventures and New agent links with their matching paths.
  - entry_point: agent-workspace/apps/web/src/components/layout.tsx#Layout

- **test_layout_shell_keeps_brand_and_api_status_on_every_route** (pending) — Parametrized over all routes, including agent tabs and an unknown path.
  - ac: 2
  - sut: Layout
  - behavior: Every route renders inside the shared shell with the "Agent Workspace" brand and the API status indicator.
  - entry_point: agent-workspace/apps/web/src/components/layout.tsx#Layout

- **test_layout_marks_only_the_current_destination_active** (pending) — Team HQ must not stay active on other paths, and the global Tasks entry must not activate on an agent's Tasks tab.
  - ac: 2
  - sut: Layout
  - behavior: Only the main navigation link matching the current location carries the current-page marker, and neither Team HQ nor global Tasks carries it on an agent Tasks tab.
  - entry_point: agent-workspace/apps/web/src/components/layout.tsx#Layout

- **test_mobile_menu_offers_same_links_and_closes_after_navigation** (pending) — The sheet shares the link list with the desktop navigation.
  - ac: 2
  - sut: Layout
  - behavior: Opening the mobile menu shows the same four destinations, and choosing one shows the target page and dismisses the menu.
  - entry_point: agent-workspace/apps/web/src/components/layout.tsx#Layout

## AC#3 — Routes for Team HQ, Agent Workspace, Tasks/Activity, Agent Setup and Venture Workspace

- **test_root_route_renders_team_hq_with_a_card_per_fixture_agent** (pending) — Dashboard route happy path.
  - ac: 3
  - sut: App, HomePage
  - behavior: The root path shows the "Team HQ" level-one heading and one linked card for each fixture agent.
  - entry_point: agent-workspace/apps/web/src/pages/home.tsx#HomePage

- **test_team_hq_shows_empty_state_when_there_are_no_agents** (pending) — Substitutes an empty agents fixture (from plan §Risks).
  - ac: 3
  - sut: HomePage
  - behavior: With no agents, Team HQ still renders its heading and New agent action and shows an English empty state instead of cards.
  - entry_point: agent-workspace/apps/web/src/pages/home.tsx#HomePage

- **test_team_hq_new_agent_action_opens_create_agent** (pending) — Header action, distinct from the navigation link of the same name.
  - ac: 3
  - sut: HomePage
  - behavior: Activating the dashboard's New agent action shows the "Create agent" page.
  - entry_point: agent-workspace/apps/web/src/pages/home.tsx#HomePage

- **test_new_agent_route_renders_setup_form_and_not_agent_detail** (pending) — The static segment must rank above the agent id segment.
  - ac: 3
  - sut: App, NewAgentPage
  - behavior: The new-agent path shows the "Create agent" heading and never the "Agent not found" state.
  - entry_point: agent-workspace/apps/web/src/App.tsx#App

- **test_create_agent_form_has_labelled_fields_with_fixture_options** (pending) — Role, personality, permissions and avatar are all reachable by label.
  - ac: 3
  - sut: NewAgentPage
  - behavior: Each of the four fields has an accessible label, and role, permission and avatar choices match the fixture options.
  - entry_point: agent-workspace/apps/web/src/pages/new-agent.tsx#NewAgentPage

- **test_create_agent_submit_is_disabled_with_helper_text** (pending) — The placeholder form must not look functional.
  - ac: 3
  - sut: NewAgentPage
  - behavior: The submit button is disabled and "Saving agents is not available yet." is visible.
  - entry_point: agent-workspace/apps/web/src/pages/new-agent.tsx#NewAgentPage

- **test_create_agent_form_submission_is_suppressed** (pending) — A forced form submit has no effect (from plan §Implementation Steps).
  - ac: 3
  - sut: NewAgentPage
  - behavior: Submitting the form prevents the default action, sends no create request, shows no success state and stays on the page.
  - entry_point: agent-workspace/apps/web/src/pages/new-agent.tsx#NewAgentPage

- **test_agent_route_renders_header_and_workspace_tabs** (pending) — Agent Workspace shell for a known id.
  - ac: 3
  - sut: AgentDetailPage
  - behavior: A known agent path shows that agent's name and a labelled section navigation with Chat, Tasks, Memory and Settings links.
  - entry_point: agent-workspace/apps/web/src/pages/agent-detail.tsx#AgentDetailPage

- **test_agent_index_route_shows_chat_conversation_with_chat_tab_active** (pending) — Chat is the default tab.
  - ac: 3
  - sut: AgentChatPage
  - behavior: The bare agent path shows the fixture messages and marks only the Chat tab as the current page.
  - entry_point: agent-workspace/apps/web/src/pages/agent-chat.tsx#AgentChatPage

- **test_chat_composer_is_disabled_with_not_connected_text** (pending) — No fake send behaviour.
  - ac: 3
  - sut: AgentChatPage
  - behavior: The message input and Send button are disabled and "Chat is not connected yet." is visible.
  - entry_point: agent-workspace/apps/web/src/pages/agent-chat.tsx#AgentChatPage

- **test_each_agent_tab_url_activates_only_its_own_tab** (pending) — Parametrized over tasks, memory and settings deep links; the Chat link must not stay active.
  - ac: 3
  - sut: AgentDetailPage
  - behavior: Opening a tab URL directly shows that tab's content, and only that tab carries the current-page marker.
  - entry_point: agent-workspace/apps/web/src/pages/agent-detail.tsx#AgentDetailPage

- **test_agent_tasks_tab_shows_only_that_agents_tasks** (pending) — Filtering by agent id.
  - ac: 3
  - sut: AgentTasksPage
  - behavior: The Tasks tab lists the selected agent's tasks and none belonging to other agents.
  - entry_point: agent-workspace/apps/web/src/pages/agent-tasks.tsx#AgentTasksPage

- **test_agent_tasks_tab_shows_empty_state_for_agent_without_tasks** (pending) — Uses the fixture agent with no tasks.
  - ac: 3
  - sut: AgentTasksPage
  - behavior: An agent with no tasks sees an English empty state.
  - entry_point: agent-workspace/apps/web/src/pages/agent-tasks.tsx#AgentTasksPage

- **test_agent_memory_tab_lists_that_agents_memory_entries** (pending) — Memory happy path.
  - ac: 3
  - sut: AgentMemoryPage
  - behavior: The Memory tab shows the title and detail of each memory entry of the selected agent.
  - entry_point: agent-workspace/apps/web/src/pages/agent-memory.tsx#AgentMemoryPage

- **test_agent_memory_tab_shows_empty_state_for_agent_without_memory** (pending) — Uses the fixture agent with empty memory.
  - ac: 3
  - sut: AgentMemoryPage
  - behavior: An agent with no memory entries sees an English empty state.
  - entry_point: agent-workspace/apps/web/src/pages/agent-memory.tsx#AgentMemoryPage

- **test_agent_settings_tab_shows_role_personality_and_permissions_read_only** (pending) — Settings content without editing.
  - ac: 3
  - sut: AgentSettingsPage
  - behavior: The Settings tab shows the agent's role, personality and permissions and offers no enabled editing or saving control.
  - entry_point: agent-workspace/apps/web/src/pages/agent-settings.tsx#AgentSettingsPage

- **test_unknown_agent_shows_not_found_with_link_to_team_hq** (pending) — Unresolved id is handled without a crash.
  - ac: 3
  - sut: AgentDetailPage
  - behavior: An unknown agent id shows "Agent not found", a link to Team HQ that works, and no workspace tabs.
  - entry_point: agent-workspace/apps/web/src/pages/agent-detail.tsx#AgentDetailPage

- **test_unknown_agent_tab_urls_show_agent_not_found** (pending) — Parametrized over tab paths for an unknown id and for the literal id "new" (from plan §Risks).
  - ac: 3
  - sut: AgentDetailPage
  - behavior: A tab URL under an unresolved agent id shows "Agent not found" and mounts no tab content.
  - entry_point: agent-workspace/apps/web/src/pages/agent-detail.tsx#AgentDetailPage

- **test_unknown_agent_subpath_shows_page_not_found** (pending) — A nonexistent tab under a valid agent falls through to the catch-all.
  - ac: 3
  - sut: App
  - behavior: An unrecognised sub-path under a known agent shows "Page not found".
  - entry_point: agent-workspace/apps/web/src/App.tsx#App

- **test_tasks_route_lists_all_tasks_and_activity** (pending) — Global Tasks/Activity page.
  - ac: 3
  - sut: TasksPage
  - behavior: The tasks path shows its heading, every fixture task and an "Activity" section with the fixture events.
  - entry_point: agent-workspace/apps/web/src/pages/tasks.tsx#TasksPage

- **test_tasks_page_agent_link_opens_that_agents_workspace** (pending) — Cross-page navigation from a task's agent.
  - ac: 3
  - sut: TasksPage
  - behavior: Activating a task's agent link shows the workspace of the agent that owns the task.
  - entry_point: agent-workspace/apps/web/src/pages/tasks.tsx#TasksPage

- **test_ventures_route_renders_all_five_sections** (pending) — Venture Workspace happy path.
  - ac: 3
  - sut: VentureWorkspacePage
  - behavior: The ventures path shows Idea intake, Workflow stages, Artifacts, Approvals and Execution monitoring sections populated from the fixture venture.
  - entry_point: agent-workspace/apps/web/src/pages/venture-workspace.tsx#VentureWorkspacePage

- **test_venture_stages_appear_in_pipeline_order** (pending) — Order is research, prd, architecture, sdlc_run, staging, change_request (from plan §Risks).
  - ac: 3
  - sut: VentureWorkspacePage
  - behavior: Exactly six stages are listed in API pipeline order, each with a status label.
  - entry_point: agent-workspace/apps/web/src/pages/venture-workspace.tsx#VentureWorkspacePage

- **test_venture_intake_and_approvals_offer_no_functional_actions** (pending) — Placeholder actions stay inert.
  - ac: 3
  - sut: VentureWorkspacePage
  - behavior: The idea intake submit is disabled, and pending approvals are shown with no enabled approve or reject control.
  - entry_point: agent-workspace/apps/web/src/pages/venture-workspace.tsx#VentureWorkspacePage

- **test_unknown_path_shows_page_not_found** (pending) — Existing strings survive the PageHeader adoption.
  - ac: 3
  - sut: NotFoundPage
  - behavior: An unknown path shows the existing "Page not found" content inside the shared shell.
  - entry_point: agent-workspace/apps/web/src/pages/not-found.tsx#NotFoundPage

- **test_main_navigation_clicks_move_between_top_level_pages** (pending) — Sequence Team HQ, Tasks, Ventures, New agent and back.
  - ac: 3
  - sut: App, Layout
  - behavior: After each main navigation click the page heading changes to the target page's heading.
  - entry_point: agent-workspace/apps/web/src/App.tsx#App

- **test_card_click_then_tab_clicks_keep_the_same_agent** (pending) — Journey from the dashboard through all four tabs, covering the outlet context.
  - ac: 3
  - sut: App, AgentDetailPage
  - behavior: Opening an agent card and switching through Memory, Tasks, Settings and back to Chat keeps that agent's header and shows that agent's content on each tab.
  - entry_point: agent-workspace/apps/web/src/pages/agent-detail.tsx#AgentDetailPage

## AC#4 — English/LTR strings and fixtures; component and route tests pass

- **test_all_fixture_strings_are_non_empty** (pending) — Walks every nested string in the agent, task, activity, option and venture fixtures; empty arrays are allowed.
  - ac: 4
  - sut: getAgent, tasks, activity
  - behavior: No string value in any fixture module is empty or whitespace only.
  - entry_point: agent-workspace/apps/web/src/fixtures/agents.ts#getAgent

- **test_all_fixture_strings_contain_no_rtl_characters** (pending) — Same walk, checked against the RTL script ranges in the plan.
  - ac: 4
  - sut: getAgent, tasks, activity
  - behavior: No string value in any fixture module contains Hebrew, Arabic or other RTL-script characters.
  - entry_point: agent-workspace/apps/web/src/fixtures/tasks.ts#tasks

- **test_rendered_routes_contain_no_rtl_characters** (pending) — Parametrized over every route; catches strings hardcoded in components, including accessible labels and placeholders, which the fixture walk misses.
  - ac: 4
  - sut: App
  - behavior: Visible text, accessible labels and placeholders on every route contain no RTL-script characters.
  - entry_point: agent-workspace/apps/web/src/App.tsx#App

- **test_get_agent_returns_matching_agent_or_undefined** (pending) — Lookup for each known id, an unknown id, an empty id and "new" (from plan §Risks).
  - ac: 4
  - sut: getAgent
  - behavior: A known id returns that agent, and any other value returns undefined.
  - entry_point: agent-workspace/apps/web/src/fixtures/agents.ts#getAgent

- **test_fixture_references_are_consistent** (pending) — Guards route and filter integrity (from plan §Implementation Steps).
  - ac: 4
  - sut: tasks, getAgent
  - behavior: Every task's agent id resolves to a fixture agent, and no resolvable agent id is "new".
  - entry_point: agent-workspace/apps/web/src/fixtures/tasks.ts#tasks

- **test_fixtures_include_an_agent_with_no_tasks_and_no_memory** (pending) — The empty-state route tests depend on this record.
  - ac: 4
  - sut: getAgent, tasks
  - behavior: At least one fixture agent has an empty memory list and no tasks.
  - entry_point: agent-workspace/apps/web/src/fixtures/agents.ts#getAgent

- **test_shell_renders_brand_team_hq_heading_and_api_online** (pending) — The existing shell test, updated for the new dashboard heading.
  - ac: 4
  - sut: App
  - behavior: With a healthy stubbed health response, the root path shows the brand, the "Team HQ" heading and "API online".
  - entry_point: agent-workspace/apps/web/src/App.tsx#App

## Missing coverage

- **AC#1 (missing design assets reported):** no skeleton. The plan satisfies it with the `## Design status` section in `agent-workspace/README.md` and the same note in the PR description, neither of which has a code symbol to exercise. Verify both in code review: mockups not found, visual fidelity pending, restyle path described.
- **AC#2 (responsive styles):** jsdom does not compute layout or media queries, so grid breakpoints and the desktop or mobile visibility switch are not covered. Check manually.
- **AC#2 (reflect source screens, token-only styling):** visual fidelity is out of scope because the design assets are missing. The rule of existing theme tokens only, with no new colours or fonts, is a code review check.
- **AC#4 (document language and direction):** the plan marks `agent-workspace/apps/web/index.html` (`lang="en"`, `dir="ltr"`) as verify only and names no symbol. Confirm by review.
- **AC#4 (English as a language):** automated checks cover non-empty text and absence of RTL script only; that wording is English is a review check.
- **AC#4 (suite passes):** the existing ApiStatus and tooling tests must pass unchanged, and `npm run lint`, `typecheck`, `build` and `test` must succeed in CI. These are gates, not new skeletons.
