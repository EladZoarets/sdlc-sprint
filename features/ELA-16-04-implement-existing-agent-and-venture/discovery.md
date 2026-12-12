---
feature_id: ELA-16-04-implement-existing-agent-and-venture
generated_at: '2026-12-03T06:25:53.526094+00:00'
discovery_version: 1
questions_asked: 3
questions_answered: 0
---

## Synthesis for Architect

This is a "make it work" story, not a redesign. No mockups exist, so keep the current layouts in `apps/web`, make every screen functional, and flag each one as "mockup missing" rather than inventing visuals. The main work is the venture workspace: wire idea submission (`POST /ventures`) and the stage timeline (`GET /ventures/{id}`) to the existing API, and simulate approve/reject in local state because the stage PATCH refuses `approved`/`rejected`. Artifacts, the execution log, chat, tasks, memory and settings stay on fixtures. The biggest hidden cost is `src/routes.test.tsx`: it asserts today's disabled buttons and labels exactly, so plan to update it alongside every UI change. Do not add Playwright or a form or data-fetching library unless the plan justifies it. AC4 is a manual desktop/mobile check written into the README "Design status" section. All three decisions were assumed under --auto, not confirmed by the developer.

## Codebase Context

All paths are under `apps/web/` unless noted.

- `src/pages/venture-workspace.tsx`: main AC2 target. Read-only today, with a disabled "Submit idea" button, static lists and no loading or error states.
- `src/pages/agent-chat.tsx`, `src/pages/agent-settings.tsx`, `src/pages/new-agent.tsx`: chat input is disabled, settings is a read-only `<dl>`, and the create form has no validation.
- `src/App.tsx` and `src/components/layout.tsx`: route table, `NavLinks` and mobile `Sheet`. Reuse them for AC1 navigation.
- `src/pages/agent-detail.tsx`: tab `NavLink` pattern with `Outlet` context `{ agent }`.
- `src/lib/api.ts`: only `apiBaseUrl()` and `fetchHealth()`. The venture client goes here.
- `src/components/api-status` (`ApiStatus`): the only loading/error/abort-signal fetch pattern to follow.
- `src/fixtures/venture.ts`, `agents.ts`, `tasks.ts`: fixture data and types. `fixtures.test.ts` checks their shape.
- `src/routes.test.tsx`: `renderAt` helper (`MemoryRouter` + `App`), and a `fetch` stub that never resolves. It asserts current labels and disabled states.
- `apps/api/src/agent_workspace_api/routes/ventures.py` and `schemas.py`: `VentureCreate` (name 1-200 chars, description up to 5000) and the `{"error":{code,message,details}}` error shape.
- `README.md`: "Design status" section (AC4 record) and the routes table.

## Confluence Context

## Sprint Context

## Developer Profile Applied

## Prior Art

## Gap Analysis

### Auto-Closed Gaps

- Missing mockups are flagged, not invented (AC4) → source: spec.md AC4
- Agent chat, tasks/activity, memory, settings, artifacts and execution log stay on existing fixtures (no API endpoints exist; AC2 allows fixtures) → source: Explore
- UI test framework for AC5: Vitest + jsdom + @testing-library/react, extending `src/routes.test.tsx` and component tests; existing assertions on disabled buttons and labels must be updated → source: Explore
- Loading/error/empty state pattern (AC3): follow `ApiStatus`/`fetchHealth` for loading and error, and the empty-state pattern in `home.tsx`, `agent-chat.tsx` and `venture-workspace.tsx` → source: Explore
- Form validation (AC3): hand-rolled controlled-input validation matching `VentureCreate` limits and the `{error:{code,message,details}}` shape, since there is no form library → source: Explore
- Navigation (AC1): reuse the `App.tsx` route table, `layout.tsx` NavLinks and mobile Sheet, and the agent-detail tab pattern → source: Explore
- New approval/status values extend the `StatusBadge` `Status` union and keep `fixtures.test.ts` passing → source: Explore
- UI copy stays in English, left to right, covered by the existing "English and left-to-right text" test group → source: Explore

### Questions Asked & Answered

**Q1:** The supplied designs for this ticket are not in the repo (no designs/, mockups/ or Figma references, and the README says the original mockups were never found). Can they be provided? If not, should the plan only make the existing screens work and record every visual comparison as "mockup missing"?
*Why it matters:* AC1 and AC4 depend on the designs. Without them the architect must limit scope to behaviour and must not invent layouts.
**A:** Assumed under --auto (not asked): no designs exist. Keep the current layouts, make them functional, and flag every screen as "mockup missing".
**Rationale:** The repo README confirms the mockups were never found.

**Q2:** Should the venture screen use the real /ventures API for idea submission and the stage timeline, or stay on fixtures? Should approve/reject be simulated in local state, or should the API be extended?
*Why it matters:* Decides whether the plan adds a venture API client, a data-fetching layer and API-side changes and tests, or stays web-only on fixtures.
**A:** Assumed under --auto (not asked): real API for create (`POST /ventures`) and timeline (`GET /ventures/{id}`), with approvals simulated in local state. Artifacts and the execution log stay on fixtures.
**Rationale:** AC2 allows "fixtures or existing API", and the stage PATCH refuses approved/rejected.

**Q3:** How should the AC4 desktop/mobile visual comparisons be recorded: automated Playwright screenshot tests, or a manual check written up in the PR or README?
*Why it matters:* Playwright means new dependencies, CI changes and baseline images; a manual write-up does not.
**A:** Assumed under --auto (not asked): manual comparison recorded in the README "Design status" section, with no Playwright.
**Rationale:** No screenshot tooling is installed and no mockups exist to compare against.

## Assumptions under --auto

- Assumed under --auto: Designs: no mockups exist (the repo README confirms they were never found), so keep the current layouts, make every screen functional, and record each screen as "mockup missing" rather than inventing a design.
- Assumed under --auto: Venture data: use the existing /ventures API for idea submission (POST /ventures) and the stage timeline (GET /ventures/{id}), and simulate approve/reject in local state, because AC2 allows "fixtures or existing API" and the stage PATCH refuses approved/rejected; artifacts and the execution log stay on fixtures.
- Assumed under --auto: AC4 recording: no screenshot tooling is installed and no mockups exist, so record a manual desktop/mobile check per screen (all flagged "mockup missing") in the README "Design status" section, without adding Playwright.
