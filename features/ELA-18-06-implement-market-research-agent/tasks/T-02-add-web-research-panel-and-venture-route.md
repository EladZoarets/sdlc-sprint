---
id: T-02
title: Add web research panel and venture route
owner: ''
status: done
solution: default
depends_on:
- T-01
complexity: M
complexity_rationale: New polling panel with approve and reject flows plus a route
  change to an existing page, all testable with a mocked fetch.
files:
- verb: modify
  path: agent-workspace/apps/web/src/lib/api.ts
- verb: create
  path: agent-workspace/apps/web/src/components/research-panel.tsx
- verb: create
  path: agent-workspace/apps/web/src/components/research-panel.test.tsx
- verb: modify
  path: agent-workspace/apps/web/src/pages/venture-workspace.tsx
- verb: modify
  path: agent-workspace/apps/web/src/pages/venture-workspace.test.tsx
- verb: modify
  path: agent-workspace/apps/web/src/App.tsx
- verb: modify
  path: agent-workspace/apps/web/src/routes.test.tsx
- verb: modify
  path: agent-workspace/README.md
- verb: verify
  path: agent-workspace/apps/web/src/lib/api.test.ts
- verb: verify
  path: agent-workspace/apps/web/src/app.test.tsx
- verb: verify
  path: agent-workspace/apps/web/src/readme-design-status.test.ts
definition_of_done:
- /ventures/:id loads the venture and shows the research panel, and creating a venture
  navigates to that route
- The panel starts research, polls only while the run is queued or running, and shows
  status, attempt and error code
- The report shows safe links for verified http(s) sources, Unverified labels, uncertainty
  and missing data, and approve and reject show API conflict messages
- Vitest tests for the panel, page and route pass, including the existing README design-status
  test
- The README Routes section documents the new route
tests:
- test_research_panel_starts_run_and_follows_status
- test_research_panel_shows_failed_run_error_code
- test_research_panel_stops_polling_on_terminal_status_or_unmount
- test_venture_route_loads_venture_and_renders_panel
- test_create_venture_navigates_to_venture_route
- test_research_panel_renders_verified_links_and_unverified_labels
- test_research_panel_approves_rejects_and_shows_conflict
wave: 1
chaos_status: skipped
---

## Scope

Add the minimal web surface for the research agent: API clients, `ResearchPanel`, the `ventures/:id` route and page loading, with their tests and the route documentation. The fixture-driven parts of the venture workspace stay as they are.

## Approach

Follow `plan.md` Implementation Steps 10-12 and the web part of step 13.

1. Add `ApiRun`, `ApiArtifact`, `startStageRun`, `listRuns`, `listArtifacts`, `approveStage` and `rejectStage` to `lib/api.ts`, mirroring `getVenture` and `parseError`.
2. Create `ResearchPanel({ventureId})` with 2s polling that stops on a terminal status or unmount, report rendering from the latest `market_research` artifact, and approve and reject buttons.
3. Add the `ventures/:id` route in `App.tsx`. In the page, load by route id, navigate after create and mount the panel for an API-backed venture.
4. Update the README Routes section.

## Acceptance Criteria

- AC1: Research can be launched from a venture and its real status viewed.
- AC3: Verified sources are links; unverified items, uncertainty and missing data are visible.
- AC4: Artifacts can be inspected, approved and rejected in the panel.

## Notes

How the route id fits the page's existing refresh state is assumed by `plan.md`; confirm it while building. Render source links only for `http(s)` URLs, with `rel="noopener noreferrer"` and `target="_blank"`.
