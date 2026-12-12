# Task summary

## T-01 — Add venture API client and stage title map

- Depends on: none
- Files changed: agent-workspace/apps/web/src/lib/api.ts, agent-workspace/apps/web/src/lib/api.test.ts, agent-workspace/apps/web/src/fixtures/venture.ts, agent-workspace/apps/web/src/fixtures/fixtures.test.ts, agent-workspace/apps/api/src/agent_workspace_api/schemas.py, agent-workspace/apps/api/src/agent_workspace_api/routes/ventures.py
- Main behavior: Add the venture API client to `apps/web/src/lib/api.ts` (`createVenture`, `getVenture`, response types, `ApiRequestError` and a private error parser) and export a `stageTitles` map from `apps/web/src/fixtures/venture.ts`, with their unit tests. This is the data layer the Venture page (T-02) builds on. The API itself is not touched.

## T-02 — Make the Venture workspace interactive

- Depends on: T-01
- Files changed: agent-workspace/apps/web/src/pages/venture-workspace.tsx, agent-workspace/apps/web/src/pages/venture-workspace.test.tsx, agent-workspace/apps/web/src/routes.test.tsx, agent-workspace/apps/web/src/components/api-status.tsx
- Main behavior: Turn `apps/web/src/pages/venture-workspace.tsx` into a working screen: idea intake that creates a venture through the API, a stage timeline that can be refreshed from the API, artifacts and execution log with empty states, and local-only Approve/Reject. Add `venture-workspace.test.tsx` and rewrite the venture test in `routes.test.tsx` that currently asserts there are no functional actions, so CI stays green in the same change.

## T-03 — Make agent chat, settings and create-agent forms interactive and extend navigation tests

- Depends on: T-02
- Files changed: agent-workspace/apps/web/src/pages/agent-chat.tsx, agent-workspace/apps/web/src/pages/agent-settings.tsx, agent-workspace/apps/web/src/pages/new-agent.tsx, agent-workspace/apps/web/src/routes.test.tsx, agent-workspace/apps/web/src/App.tsx, agent-workspace/apps/web/src/components/layout.tsx, agent-workspace/apps/web/src/pages/agent-detail.tsx
- Main behavior: Make the three fixture-backed agent screens functional in place (`agent-chat.tsx`, `agent-settings.tsx`, `new-agent.tsx`), with local-only behaviour and inline English validation. In the same change, rewrite the matching disabled-state tests in `routes.test.tsx` and extend its navigation coverage (desktop nav, mobile Sheet, every route, agent tabs) so AC1 and AC5 are proven and CI stays green.

## T-04 — Record per-screen desktop/mobile design status in the README

- Depends on: none
- Files changed: agent-workspace/README.md, agent-workspace/apps/web/src/readme-design-status.test.ts
- Main behavior: Add the AC4 per-screen desktop/mobile comparison table to the "Design status" section of `agent-workspace/README.md`. Every Mockup cell is marked missing, because no mockups were supplied. Desktop and mobile results are recorded by a person or marked as pending.

