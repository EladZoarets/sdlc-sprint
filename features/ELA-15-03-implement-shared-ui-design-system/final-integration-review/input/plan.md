## At a Glance

**What's changing:** The web app gets the structure of the real Agent Workspace product: a Team HQ dashboard listing agents, an Agent Workspace page with Chat, Tasks, Memory and Settings tabs, a Create Agent form, a global Tasks/Activity page and a Venture Workspace page. All screens run on English sample data, and they share one page shell, one navigation bar and a small set of reusable components. The original design mockups could not be found, so the current look stays as it is. The repo states plainly that visual fidelity is still pending.

**Solutions:** 1 solution → 1 PR

- **solution** `default` — routes, shared layout, navigation, reusable components, English sample data and tests for the web app; repos: agent-workspace; prs: 1

**Watch out for:**
- Design assets are missing (AC1 blocker outcome). No new visual design is added. The README and the PR description must say that visual fidelity is pending.
- The existing shell test looks for an "agents" heading, and the dashboard heading becomes "Team HQ". That test will be updated on purpose.
- No backend calls are added. Forms and chat sends are placeholders with no persistence, and the screens say so.
- New shadcn primitives (card, badge, input, label, textarea) are generated with the shadcn CLI. Check that they add no new npm dependencies.
- The test setup has no jest-dom, no user-event and no global auto-cleanup. New tests must use `fireEvent` and call `cleanup()` themselves, as the current tests do.

## Summary / Decision

Extend the existing React Router route tree in `App.tsx#App` under the existing `Layout` parent route, and keep all current styling tokens (`index.css`). The routes:

- `/`: Team HQ dashboard.
- `/agents/new`: Create Agent / Agent Setup.
- `/agents/:id`: Agent Workspace shell, with nested `index` (Chat), `tasks`, `memory` and `settings` child routes.
- `/tasks`: global Tasks/Activity page.
- `/ventures`: Venture Workspace.

Agent tabs are nested routes rendered as `NavLink` tabs. This makes each tab URL-addressable, so navigation tests can target it directly, and it needs no new Tabs primitive. The tab pages get the resolved agent through `useOutletContext`. Repeated inline page markup (`h1.text-2xl.font-semibold` + `p.text-muted-foreground` in `pages/home.tsx#HomePage` and similar pages) becomes a shared `PageHeader`. Status pills, avatars, agent cards and task lists become small token-only components so a later restyle touches one place each. Sample data lives in typed modules under a new `src/fixtures/` folder. The Venture stage kinds and statuses use the vocabulary in the README API table. Visual fidelity is recorded as pending in the README and in the PR. No API integration is added, and `ApiStatus` stays in the header unchanged.

## Component / Sequence Diagram

```mermaid
graph LR
    user(User)
    subgraph web[apps/web]
        app[App routes]
        layout[Layout + NavLinks]
        hq[HomePage Team HQ]
        newagent[NewAgentPage]
        aw[AgentDetailPage shell]
        tabs[Chat / Tasks / Memory / Settings]
        tasks[TasksPage]
        venture[VentureWorkspacePage]
        shared[PageHeader, StatusBadge, AgentAvatar, AgentCard, TaskList]
        fx[(src/fixtures)]
        apistatus[ApiStatus]
    end
    api[apps/api /health]

    user --> app
    app --> layout
    layout --> hq
    layout --> newagent
    layout --> aw
    aw --> tabs
    layout --> tasks
    layout --> venture
    hq --> shared
    tabs --> shared
    tasks --> shared
    venture --> shared
    shared --> fx
    hq --> fx
    tabs --> fx
    tasks --> fx
    venture --> fx
    layout --> apistatus
    apistatus -- "GET /api/health (unchanged)" --> api
```

## Files to Change

| File | Action | Why |
|------|--------|-----|
| `agent-workspace/apps/web/src/App.tsx` | modify | Adds `/tasks`, `/ventures` and nested Agent Workspace tab routes under `Layout` (AC3). |
| `agent-workspace/apps/web/src/components/layout.tsx` | modify | Extends the `links` array with Team HQ, Tasks and Ventures entries so the desktop nav and the mobile sheet share them (AC2). |
| `agent-workspace/apps/web/src/pages/home.tsx` | modify | Turns the placeholder into the Team HQ dashboard: agent cards from fixtures plus an empty state (AC2, AC3). |
| `agent-workspace/apps/web/src/pages/new-agent.tsx` | modify | Turns the placeholder into the Create Agent form with role, personality, permissions and avatar, no persistence (AC3). |
| `agent-workspace/apps/web/src/pages/agent-detail.tsx` | modify | Becomes the Agent Workspace shell: agent header, tab nav, `Outlet` with agent context, and an unknown-agent state (AC3). |
| `agent-workspace/apps/web/src/pages/agent-chat.tsx` | create | Chat tab with the fixture conversation and a disabled composer (AC3). |
| `agent-workspace/apps/web/src/pages/agent-tasks.tsx` | create | Tasks tab with this agent's tasks through the shared `TaskList` (AC3). |
| `agent-workspace/apps/web/src/pages/agent-memory.tsx` | create | Memory tab with the fixture memory entries and an empty state (AC3). |
| `agent-workspace/apps/web/src/pages/agent-settings.tsx` | create | Settings tab with the agent's role, personality and permissions, read-only (AC3). |
| `agent-workspace/apps/web/src/pages/tasks.tsx` | create | Global Tasks/Activity page: all tasks plus an activity feed (AC3, the recorded `--auto` assumption). |
| `agent-workspace/apps/web/src/pages/venture-workspace.tsx` | create | Venture Workspace: idea intake, workflow stages, artifacts, approvals and execution monitoring (AC3). |
| `agent-workspace/apps/web/src/pages/not-found.tsx` | modify | Adopts `PageHeader` for consistent typography; the text stays the same. |
| `agent-workspace/apps/web/src/components/page-header.tsx` | create | Shared title, description and actions block that replaces the inline h1/p markup repeated across pages (AC2). |
| `agent-workspace/apps/web/src/components/status-badge.tsx` | create | Single map from status to label and token variant, used by agents, tasks and venture stages (AC2, restyle point). |
| `agent-workspace/apps/web/src/components/agent-avatar.tsx` | create | Token-coloured avatar used in cards, the workspace header and the Create Agent picker (AC2). |
| `agent-workspace/apps/web/src/components/agent-card.tsx` | create | Dashboard card linking to `/agents/:id` (AC2). |
| `agent-workspace/apps/web/src/components/task-list.tsx` | create | Task list shared by `/tasks` and the agent Tasks tab, with an empty state (two real consumers). |
| `agent-workspace/apps/web/src/components/ui/card.tsx` | create | shadcn `base-nova` card primitive, generated by the CLI per the README convention (AC2). |
| `agent-workspace/apps/web/src/components/ui/badge.tsx` | create | shadcn badge primitive that `StatusBadge` builds on (AC2). |
| `agent-workspace/apps/web/src/components/ui/input.tsx` | create | shadcn input for the Create Agent, chat composer and idea intake forms. |
| `agent-workspace/apps/web/src/components/ui/label.tsx` | create | shadcn label for accessible form fields. |
| `agent-workspace/apps/web/src/components/ui/textarea.tsx` | create | shadcn textarea for personality and idea intake. |
| `agent-workspace/apps/web/src/fixtures/agents.ts` | create | English fixture agents (one with no tasks or memory, for empty states), `getAgent(id)`, role, personality, permission and avatar options (AC4). |
| `agent-workspace/apps/web/src/fixtures/tasks.ts` | create | English fixture tasks keyed by `agentId`, plus activity events (AC4). |
| `agent-workspace/apps/web/src/fixtures/venture.ts` | create | English fixture venture: six stages in API pipeline order, artifacts, approvals and an execution log (AC4). |
| `agent-workspace/apps/web/src/fixtures/fixtures.test.ts` | create | Asserts that every fixture string is non-empty and contains no RTL-script characters (AC4). |
| `agent-workspace/apps/web/src/routes.test.tsx` | create | Navigation tests: every route renders its heading, nav and tab clicks navigate, and unknown agents and paths are handled (AC3, AC4). |
| `agent-workspace/apps/web/src/components/page-header.test.tsx` | create | Component test for `PageHeader` (AC4). |
| `agent-workspace/apps/web/src/components/status-badge.test.tsx` | create | Component test: each status renders its English label (AC4). |
| `agent-workspace/apps/web/src/components/agent-card.test.tsx` | create | Component test: the card shows name and role and links to `/agents/:id` (AC4). |
| `agent-workspace/apps/web/src/components/task-list.test.tsx` | create | Component test: rows render and the empty state appears for `[]` (AC4). |
| `agent-workspace/apps/web/src/app.test.tsx` | modify | Updates `test_shell_renders_brand_and_agents_heading` for the Team HQ heading; ApiStatus and tooling tests stay unchanged. |
| `agent-workspace/README.md` | modify | Updates the `## Routes` table and project structure, and adds a Design status note that visual fidelity is pending (AC1). |
| `agent-workspace/apps/web/src/index.css` | verify | Confirms that new components use existing theme tokens only, with no new colours or fonts (Decision 1). |
| `agent-workspace/apps/web/components.json` | verify | Confirms the shadcn style `base-nova`, `rtl: false` and aliases that the CLI uses for the new primitives. |
| `agent-workspace/apps/web/index.html` | verify | Confirms the existing `lang="en" dir="ltr"` (AC4). |
| `agent-workspace/apps/web/src/components/api-status.tsx` | verify | Stays in the header unchanged; the existing tests must keep passing. |
| `agent-workspace/apps/web/package.json` | verify | No new runtime or dev dependencies expected; confirm after the shadcn CLI runs. |

## Verified Implementation Evidence

- agent-workspace/apps/web/src/App.tsx:1-19
  - The route tree is `<Routes><Route element={<Layout/>}>` with index, `agents/new`, `agents/:id` and `*` children. `App` is the default export.
  - Why it matters: Tech Lead can size the routing task as additive children under the existing parent route.
- agent-workspace/apps/web/src/components/layout.tsx:9-68
  - The module-level `links` array has `{to,label,end}` entries, and `NavLinks({onNavigate})` is shared by the desktop nav and the `Sheet` mobile menu. The brand text "Agent Workspace" appears twice. Content sits in `main.max-w-5xl` with an `Outlet`.
  - Why it matters: new nav entries need only array additions; the mobile menu inherits them.
- agent-workspace/apps/web/src/pages/home.tsx:1-14, agent-detail.tsx:1-11, new-agent.tsx:1-8, not-found.tsx:1-10
  - Each page repeats `section.space-y-*` > `h1.text-2xl.font-semibold` + `p.text-muted-foreground`. The link-button pattern is `Button render={<Link/>} nativeButton={false}`. `AgentDetailPage` reads `useParams<{id}>`.
  - Why it matters: this repeated markup is what `PageHeader` replaces, and it shows the link-button idiom to copy.
- agent-workspace/apps/web/src/app.test.tsx:1-124
  - Tests import from `vitest` explicitly and call `cleanup()` in `afterEach`. They use `toBeTruthy` (no jest-dom), stub `fetch` through a `mockFetch` helper, and wrap `App` in `MemoryRouter`. The shell test asserts `getAllByText('Agent Workspace')` and `getByRole('heading', {name: /agents/i})`.
  - Why it matters: it defines the test idiom for new tests and pinpoints the one assertion that breaks.
- agent-workspace/apps/web/package.json:1-40 and vite.config.ts:1-22
  - `@testing-library/react`, `jsdom` and `vitest` are present, and `user-event`/`jest-dom` are absent. `test: { environment: 'jsdom' }` has no setupFiles or globals. `@base-ui/react` and `class-variance-authority` are already installed.
  - Why it matters: tests must use `fireEvent`, and the shadcn primitives should not need new dependencies.
- agent-workspace/README.md:1-147
  - The README has a `## Routes` table (3 rows) and an `apps/web/src` structure tree. The API table lists stage kinds `research, prd, architecture, sdlc_run, staging, change_request` and statuses `pending … cancelled`.
  - Why it matters: it is where the AC1 pending note goes, and the venture fixture copies this vocabulary.

## Implementation Steps

1. **Fixtures (`src/fixtures/`).** Write typed, English-only modules.
   - `agents.ts` exports `type Agent { id, name, role, personality, permissions: string[], avatar, status, memory: {id,title,detail}[] }`, about 3 agents (one with empty `memory` and no tasks), `getAgent(id): Agent | undefined`, and option lists `roleOptions`, `personalityOptions`, `permissionOptions`, `avatarOptions`.
   - `tasks.ts` exports `tasks` (with `agentId` and a status) and `activity` events.
   - `venture.ts` exports one venture with `stages` in API pipeline order, `artifacts`, `approvals` and `executionLog`. Stage kinds and statuses are string-literal unions copied from the README API table (assumed to match `apps/api` schemas — confirm at build).
2. **Generate shadcn primitives.** From `apps/web`, run `npx shadcn@latest add card badge input label textarea`. Afterwards confirm that `package.json` gained no dependencies and that the files use only theme tokens. If the CLI is unavailable offline, write equivalent token-only components by hand.
3. **Shared components** (kebab-case files, named exports, `@/` alias, `cn` from `@/lib/utils`):
   - `PageHeader({ title, description?, actions? })` renders an `h1` with the existing `text-2xl font-semibold` classes.
   - `StatusBadge({ status })` holds one `Record<Status, {label, variant}>`, mirroring the `labels` map in `api-status.tsx`.
   - `AgentAvatar({ agent | avatar, size? })` renders initials or a lucide icon on `bg-muted`/`bg-primary` tokens.
   - `AgentCard({ agent })` is a `Card` with avatar, name, role and `StatusBadge`, linking to `/agents/${id}`.
   - `TaskList({ tasks, emptyMessage })` renders a list with an English empty state.
   - Use no hardcoded colours: theme tokens only. Restyling should mean editing `index.css` or one component.
4. **Layout.** Set the `links` array to Team HQ `/` (end), Tasks `/tasks`, Ventures `/ventures` and New agent `/agents/new`. Keep the brand text "Agent Workspace", `ApiStatus`, the `Sheet` and the `max-w-5xl` container. Give `nav` an `aria-label="Main"`.
5. **Pages.**
   - `HomePage` becomes Team HQ: a `PageHeader` with title "Team HQ" and a "New agent" link button as the action, then a responsive grid of `AgentCard` (`grid gap-4 sm:grid-cols-2 lg:grid-cols-3`). Show an empty state when `agents` is empty.
   - `NewAgentPage` becomes the Create Agent form: role select, personality textarea, permission checkboxes and an avatar radio group from the fixture options. Submit is disabled, with the helper text "Saving agents is not available yet." Keep `onSubmit` with `preventDefault`.
   - `AgentDetailPage` resolves `getAgent(id)`. For an unknown id it renders `PageHeader` "Agent not found" with a link back to Team HQ. Otherwise it renders the agent header, a tab `nav aria-label="Agent workspace sections"` of `NavLink`s (Chat → `.` with `end`, Tasks, Memory, Settings), and `<Outlet context={{ agent }} />`.
   - Add the tab pages `AgentChatPage`, `AgentTasksPage`, `AgentMemoryPage` and `AgentSettingsPage`. Each reads the agent through `useOutletContext<{ agent: Agent }>()`. In Chat, the composer input and the Send button are disabled, with "Chat is not connected yet."
   - `TasksPage` shows all tasks with agent links, plus an "Activity" section from `activity`.
   - `VentureWorkspacePage` has five sections: Idea intake (textarea, disabled submit), Workflow stages (ordered list + `StatusBadge`), Artifacts, Approvals (pending items, read-only) and Execution monitoring (log list).
   - `NotFoundPage` adopts `PageHeader` and keeps its strings.
6. **Routes (`App.tsx`).** Add `tasks` → `TasksPage` and `ventures` → `VentureWorkspacePage`. Turn `agents/:id` into a parent with children `index` → `AgentChatPage`, `tasks`, `memory` and `settings`. Keep `agents/new` (the static segment ranks above `:id`) and `*`.
7. **Tests.** Follow the `app.test.tsx` idiom: explicit vitest imports, `cleanup()` and `vi.unstubAllGlobals()` in `afterEach`, a stubbed `fetch` for `ApiStatus`, `MemoryRouter initialEntries`, `fireEvent.click`, and assertions with `toBeTruthy`/`getAttribute`. Update the shell test so it expects the "Team HQ" heading.
8. **README.** Update the `## Routes` table (7 paths) and the `apps/web/src` tree (`fixtures/`). Add a `## Design status` section: original mockups were not found (ticket, comments, git history, local folders); the UI keeps the current styling, visual fidelity is pending, and restyling happens through `index.css` tokens and the shared components. Copy the same note into the PR description.
9. Run `npm run lint`, `npm run typecheck`, `npm run build` and `npm test` from the root, matching CI.

## Test Plan

| Test | Expected |
|------|----------|
| `app.test.tsx` shell test (updated) | Brand "Agent Workspace" present, heading "Team HQ" present, "API online" appears. |
| Existing ApiStatus and tooling tests in `app.test.tsx` | Pass unchanged. |
| `routes.test.tsx`: render `/` | `h1` "Team HQ" and one card per fixture agent. |
| `routes.test.tsx`: render `/agents/new` | "Create agent" heading; role, personality, permissions and avatar fields have labels; submit is disabled. |
| `routes.test.tsx`: render `/agents/<fixture id>` | Agent name heading; Chat tab active; fixture messages shown. |
| `routes.test.tsx`: `/agents/<id>/tasks`, `/memory`, `/settings` | Each tab renders its English content; an agent with no tasks or memory shows the empty-state text. |
| `routes.test.tsx`: `/agents/unknown` | "Agent not found" with a link to Team HQ; no crash. |
| `routes.test.tsx`: render `/tasks` | Tasks/Activity heading, all fixture tasks and the activity section. |
| `routes.test.tsx`: render `/ventures` | All five section headings; six stages in pipeline order. |
| `routes.test.tsx`: click nav links (Team HQ → Tasks → Ventures → New agent) | The heading changes to each target page's heading after each `fireEvent.click`. |
| `routes.test.tsx`: click an agent card, then the Memory tab | Lands on the agent workspace, then on the Memory tab content. |
| `routes.test.tsx`: `/does-not-exist` | "Page not found". |
| `page-header.test.tsx` | Renders the `h1` title, the optional description and the actions slot. |
| `status-badge.test.tsx` | Each status value renders its English label. |
| `agent-card.test.tsx` | Shows name and role; link `href` is `/agents/<id>`. |
| `task-list.test.tsx` | Renders rows; `[]` renders the `emptyMessage`. |
| `fixtures/fixtures.test.ts` | Every string value across the fixtures is non-empty and does not match `/[֐-ࣿיִ-﷿ﹰ-﻿]/` (no RTL script). |
| CI (`npm run lint/typecheck/build/test`) | All green. |

## Risks / Open Questions

| Risk | Mitigation |
|------|------------|
| AC1: no source mockups exist, so visual fidelity cannot be verified. | Decision: report this as the AC1 blocker outcome in the README `## Design status` section and in the PR description. Keep the current styling and use tokens only so a restyle stays cheap. Open question for the developer: where should the mockups be linked once they turn up (README, or the ticket)? |
| AC2 "reflect source screens" cannot be met literally without assets. | Decision: build the structure from the functional reference in the spec's Developer Decisions. Add no new visual language: no new colours, fonts or spacing scale. |
| Tasks/Activity routing was not answered by the developer. | Decision (recorded `--auto` assumption): a Tasks tab per agent plus a global `/tasks` page, both using the shared `TaskList`. Open question: confirm both are wanted, or drop one. |
| Venture route shape (`/ventures` single workspace vs `/ventures/:id`). | Decision: a single `/ventures` page bound to one fixture venture; a `:id` route is deferred until API integration. Validation step: the developer confirms during plan review. |
| Changing the dashboard heading breaks the `/agents/i` heading assertion. | Update the assertion on purpose in `app.test.tsx`; it is the only existing test that depends on page text other than ApiStatus. |
| Agent tab `NavLink` active state: the Chat link (`.`) would also stay active on child tabs. | Use `end` on the Chat (index) link; the routes test asserts that the active tab has `aria-current="page"`. |
| `/agents/new/tasks` matches `agents/:id/tasks` with id `new`. | `getAgent('new')` returns undefined, which renders "Agent not found". This is acceptable, and the unknown-agent test covers the same path. |
| Degenerate data: empty agents list, an agent with no tasks or memory, a venture stage list that is not in pipeline order. | The empty states are covered by component and route tests. Fixtures keep stages in README pipeline order, and the venture test asserts the order. |
| The shadcn CLI may add dependencies or fail without network access. | Check the `package.json` diff after running it. Fallback: hand-write token-only equivalents (assumed — confirm at build). |
| Fixture stage kinds and statuses may drift from `apps/api` schemas (not read). | The values are copied from the README API table (assumed — confirm at build against `apps/api/src/agent_workspace_api/schemas.py`). Typing stays local to the web app, with no shared contract. |
| No jest-dom, user-event or global cleanup in the vitest config. | Decision: add no new dev dependencies and no setup file. New tests copy the `app.test.tsx` idiom (explicit `cleanup()`, `fireEvent`, `toBeTruthy`). Rejected: adding `@testing-library/user-event`/`jest-dom` would be a new dependency that no AC requires. |
| `ApiStatus` hardcodes `bg-green-500`/`bg-red-500`, which works against "easy to restyle". | Left unchanged (out of scope, and its tests are stable). Noted in the README design-status section as a restyle follow-up. |
| oxlint rules in `apps/web/.oxlintrc.json` were not read. | Validation step: run `npm run lint` before the PR; fix any findings locally. |
| Placeholder forms might look functional to users. | Disabled submit and send buttons with explicit English helper text. No fake success states. |

## Rollback / Config notes

None — no schema, flag or setting changes. The change is frontend only and additive under `apps/web`. To roll back, revert the PR. The existing routes `/`, `/agents/new` and `/agents/:id` keep their paths.

## Out of Scope

- Any API integration (agents, tasks, chat or ventures endpoints), TanStack Query or Zustand. `ApiStatus` stays as it is.
- Persisting Create Agent, chat messages, idea intake or approval actions.
- New visual design, a new colour palette, typography changes or a dark-mode toggle (blocked on the missing design assets).
- Restyling `ApiStatus` hardcoded colours.
- A `/ventures/:id` multi-venture route, venture list or creation flow.
- Authentication, i18n or RTL support (English/LTR only).
- E2E browser automation; component and route tests run in vitest and jsdom only.