---
feature_id: ELA-15-03-implement-shared-ui-design-system
generated_at: '2026-11-29T18:07:08.527368+00:00'
discovery_version: 1
questions_asked: 1
questions_answered: 0
---

## Synthesis for Architect

Build the structural UI in `apps/web`: shared layout, navigation, reusable components, routes and English/LTR fixture data, following the functional reference in the spec's Developer Decisions. Design assets are missing, so keep the current styling, invent no new visual design, keep the UI easy to restyle, and mark visual fidelity as pending in the repo (for example the root README) and in the PR description. Extend the existing routes (`agents/new` for Create Agent, `agents/:id` for the Agent Workspace with Chat, Tasks, Memory and Settings) and add a Venture Workspace page; new API integration is out of scope and the API status indicator stays. The developer did not answer the Tasks/Activity routing question; the recorded `--auto` assumption is a Tasks tab in each Agent Workspace plus a global Tasks/Activity page. Expect to update existing tests that depend on current text, and to add component and navigation tests.

## Codebase Context

- `apps/web/src/App.tsx` — route table under the `Layout` parent route
- `apps/web/src/components/layout.tsx` — shell, header, `links` array, `NavLinks`, mobile sheet
- `apps/web/src/pages/` — `home`, `new-agent`, `agent-detail`, `not-found` placeholders; no tasks or venture page
- `apps/web/src/components/ui/` — only `button.tsx` and `sheet.tsx` primitives exist
- `apps/web/src/index.css` — Tailwind v4 theme, oklch tokens (light and dark), Geist font
- `apps/web/src/components/api-status.tsx` — typed label maps; hardcoded status colors
- `apps/web/src/app.test.tsx` — depends on "Agent Workspace", an "agents" heading and API status strings; also checks web tooling config
- `apps/web/components.json` — shadcn `base-nova`, neutral base, lucide icons, `rtl: false`
- `apps/web/package.json` — `user-event` and `jest-dom` are not declared
- `.github/workflows/ci.yml` — runs lint, typecheck, build and test across workspaces

Patterns to follow: kebab-case files, named exports (`App` is the default export), `@/` import alias, `Button render={<Link/>} nativeButton={false}` for link buttons. No fixtures directory or shared test setup file appears in the file listing.

## Confluence Context

None — no Confluence context was supplied.

## Sprint Context

## Developer Profile Applied

## Prior Art

## Gap Analysis

### Auto-Closed Gaps

- AC1: design assets are missing; report as pending visual fidelity, do not block structural work, invent no new design, keep current styling and keep the UI easy to restyle → source: developer
- AC2: with no source screens, shell, navigation, typography, components and responsive styles build on the current styling → source: developer
- Scope is routes, shared layout, navigation, reusable components and English fixture data → source: developer
- Screen content follows the functional reference: Team HQ (agent dashboard); Agent Workspace with Chat, Tasks, Memory, Settings; Create Agent with role, personality, permissions, avatar; Venture Workspace with idea intake, workflow stages, artifacts, approvals, execution monitoring → source: developer
- Dashboard screen takes the functional reference name Team HQ; update existing tests that depend on the old text → source: developer
- Agent Detail/Chat maps to the Agent Workspace at the existing `agents/:id` route, with Chat, Tasks, Memory and Settings as its sections (nested routes are an architect detail) → source: developer
- Agent Setup maps to the Create Agent screen at the existing `agents/new` route → source: trivial
- Venture Workspace has no existing page, so it needs a new route and page → source: Explore
- Screens are driven by English fixture data; new API integration is outside the listed scope, and the existing API status indicator stays → source: developer
- AC4: English/LTR strings and fixtures; `index.html` already sets `lang="en"` and `dir="ltr"` → source: Explore
- Delivery is working code, component tests, navigation tests and a PR, using the existing Vitest and Testing Library setup → source: developer
- Where to mark pending visual fidelity: record it in the repo (for example the root README) and repeat it in the PR description → source: trivial
- Follow existing conventions: kebab-case files, named exports, the `@/` import alias, and shadcn `base-nova` primitives → source: Explore

### Questions Asked & Answered

**Q1:** AC3 lists a Tasks/Activity route, but Developer Decision 3 only places Tasks inside the Agent Workspace (Chat, Tasks, Memory, Settings). Should Tasks/Activity be only a per-agent tab, or also have a global page across all agents?
*Why it matters:* This determines the route table, the navigation links and the fixture data shape.
**A:** Not answered by the developer; see the assumption below.
**Rationale:** None given.

## Assumptions under --auto

- Assumed under --auto: Tasks/Activity routing is undecided between AC3 and the screen specifications; assume a Tasks tab inside each Agent Workspace plus a global Tasks/Activity page across all agents.
