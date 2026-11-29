---
id: T-01
title: Add English fixtures, UI primitives and shared components
owner: ''
status: done
solution: default
depends_on: []
complexity: M
complexity_rationale: Many small new files that follow existing repo patterns; the
  main factors are the file spread and the shadcn CLI step, which may need a hand-written
  fallback.
files:
- verb: create
  path: agent-workspace/apps/web/src/fixtures/agents.ts
- verb: create
  path: agent-workspace/apps/web/src/fixtures/tasks.ts
- verb: create
  path: agent-workspace/apps/web/src/fixtures/venture.ts
- verb: create
  path: agent-workspace/apps/web/src/fixtures/fixtures.test.ts
- verb: create
  path: agent-workspace/apps/web/src/components/ui/card.tsx
- verb: create
  path: agent-workspace/apps/web/src/components/ui/badge.tsx
- verb: create
  path: agent-workspace/apps/web/src/components/ui/input.tsx
- verb: create
  path: agent-workspace/apps/web/src/components/ui/label.tsx
- verb: create
  path: agent-workspace/apps/web/src/components/ui/textarea.tsx
- verb: create
  path: agent-workspace/apps/web/src/components/page-header.tsx
- verb: create
  path: agent-workspace/apps/web/src/components/status-badge.tsx
- verb: create
  path: agent-workspace/apps/web/src/components/agent-avatar.tsx
- verb: create
  path: agent-workspace/apps/web/src/components/agent-card.tsx
- verb: create
  path: agent-workspace/apps/web/src/components/task-list.tsx
- verb: create
  path: agent-workspace/apps/web/src/components/page-header.test.tsx
- verb: create
  path: agent-workspace/apps/web/src/components/status-badge.test.tsx
- verb: create
  path: agent-workspace/apps/web/src/components/agent-avatar.test.tsx
- verb: create
  path: agent-workspace/apps/web/src/components/agent-card.test.tsx
- verb: create
  path: agent-workspace/apps/web/src/components/task-list.test.tsx
- verb: verify
  path: agent-workspace/apps/web/src/index.css
- verb: verify
  path: agent-workspace/apps/web/components.json
- verb: verify
  path: agent-workspace/apps/web/package.json
definition_of_done:
- Typed, English-only fixture modules export the agents, getAgent, option lists, tasks,
  activity and the venture, including one agent with empty memory and no tasks, and
  six venture stages in README pipeline order
- The five shadcn primitives and the shared PageHeader, StatusBadge, AgentAvatar,
  AgentCard and TaskList components exist and use theme tokens only (no new colours
  or fonts)
- package.json has gained no runtime or dev dependency after the shadcn step
- Fixture and component tests listed in this task pass, following the app.test.tsx
  idiom (explicit vitest imports, cleanup(), fireEvent, no jest-dom or user-event)
- npm run lint, typecheck, build and test succeed from the repo root
tests:
- test_page_header_renders_title_as_level_one_heading_with_description_and_actions
- test_page_header_renders_title_only_when_optional_slots_are_omitted
- test_status_badge_renders_english_label_for_every_status
- test_agent_avatar_renders_for_every_avatar_option
- test_agent_card_shows_name_role_and_status
- test_agent_card_links_to_the_agent_workspace
- test_task_list_renders_one_row_per_task_with_status
- test_task_list_shows_empty_message_for_no_tasks
- test_all_fixture_strings_are_non_empty
- test_all_fixture_strings_contain_no_rtl_characters
- test_get_agent_returns_matching_agent_or_undefined
- test_fixture_references_are_consistent
- test_fixtures_include_an_agent_with_no_tasks_and_no_memory
wave: 0
jira_key: ELA-28
chaos_status: skipped
---

## Scope

The foundation the screens are built on: the typed sample data under `src/fixtures/`, the shadcn primitives (card, badge, input, label, textarea) and the shared components, each with its tests. No page, route or layout changes; those are T-02.

## Approach

Follow `plan.md` Implementation Steps 1 to 3.

1. Fixtures. `agents.ts` exports `type Agent { id, name, role, personality, permissions: string[], avatar, status, memory: {id,title,detail}[] }`, about three agents (one with empty `memory` and no tasks), `getAgent(id): Agent | undefined`, `roleOptions`, `personalityOptions`, `permissionOptions` and `avatarOptions`. `tasks.ts` exports `tasks` (with `agentId` and status) and `activity`. `venture.ts` exports one venture with `stages`, `artifacts`, `approvals` and `executionLog`; stage kinds and statuses are string-literal unions copied from the README API table. No agent id may be `new`.
2. From `agent-workspace/apps/web`, run `npx shadcn@latest add card badge input label textarea`. If the CLI is unavailable offline, write equivalent token-only components by hand. Check the `package.json` diff afterwards.
3. Shared components (kebab-case files, named exports, `@/` alias, `cn` from `@/lib/utils`): `PageHeader({ title, description?, actions? })` with the existing `text-2xl font-semibold` `h1` classes; `StatusBadge({ status })` with one `Record<Status, {label, variant}>` covering agent, task and venture stage statuses; `AgentAvatar({ agent | avatar, size? })`; `AgentCard({ agent })` linking to `/agents/${id}`; `TaskList({ tasks, emptyMessage })`.

## Acceptance Criteria

- AC2: reusable page header, status, avatar, card and task list components built from existing theme tokens, so a restyle means editing `index.css` or one component.
- AC4: fixtures are English with no RTL-script characters, and component and fixture tests pass.

## Notes

- `TaskList` must also serve the global `/tasks` page in T-02, which shows each task's agent link (for example through an optional prop). Settle this here, because T-02 does not list `task-list.tsx` as writable.
- `agent-avatar.test.tsx` is not in the plan's file table; it holds the `test_agent_avatar_renders_for_every_avatar_option` skeleton from `test-plan.md`.
- Confirm the stage kinds and statuses against `apps/api/src/agent_workspace_api/schemas.py` (a plan assumption to check at build). Typing stays local to the web app.
- `AgentCard` and `TaskList` tests need a `MemoryRouter` wherever links are rendered.
