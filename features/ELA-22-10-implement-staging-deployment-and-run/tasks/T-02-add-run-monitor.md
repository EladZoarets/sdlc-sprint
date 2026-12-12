---
id: T-02
title: Add the run monitor API and workspace panel
owner: ''
status: done
solution: default
depends_on:
- T-01
complexity: L
complexity_rationale: Spans a new aggregate endpoint, SDLC cost capture and a polling
  React panel with its own states, on top of the staging data from T-01.
files:
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/schemas.py
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/sdlc.py
- verb: create
  path: agent-workspace/apps/api/tests/test_run_monitor.py
- verb: modify
  path: agent-workspace/apps/api/tests/test_sdlc.py
- verb: modify
  path: agent-workspace/apps/web/src/lib/api.ts
- verb: modify
  path: agent-workspace/apps/web/src/lib/api.test.ts
- verb: create
  path: agent-workspace/apps/web/src/components/run-monitor-panel.tsx
- verb: create
  path: agent-workspace/apps/web/src/components/run-monitor-panel.test.tsx
- verb: verify
  path: agent-workspace/apps/web/src/components/document-stage-panel.tsx
- verb: modify
  path: agent-workspace/apps/web/src/pages/venture-workspace.tsx
- verb: modify
  path: agent-workspace/apps/web/src/pages/venture-workspace.test.tsx
- verb: modify
  path: agent-workspace/apps/web/src/routes.test.tsx
- verb: modify
  path: agent-workspace/README.md
- verb: verify
  path: agent-workspace/apps/web/src/readme-design-status.test.ts
definition_of_done:
- GET /ventures/{id}/run-monitor returns stage progress, staging state, product and
  sprint PRs, Linear issues, cost, errors and logs capped at 32 KiB, returns 404 for
  an unknown venture and runs no docker or gh command
- Numeric SDLC session costs are recorded once per session and summed; with none recorded
  the panel shows 'Not recorded'
- The panel in Execution monitoring polls every 2 s, renders logs as plain text, offers
  Deploy, Retry and Stop in English, never deploys without a click and labels the
  staging URL as an untrusted app
- The Deploy panel states in plain English that build-time network access is an accepted
  risk this version does not close
- API and web tests for the endpoint, cost capture, client and panel pass, and the
  fixture path for non-API ventures still passes
- README documents the run-monitor endpoint and panel
tests:
- test_monitor_returns_progress_links_and_errors
- test_monitor_handles_new_and_unknown_ventures
- test_monitor_caps_and_decodes_logs
- test_sdlc_session_cost_is_recorded_and_summed
- test_get_run_monitor_fetches_and_surfaces_errors
- test_panel_renders_live_data_safely
- test_panel_offers_deploy_retry_and_stop_in_english
- test_panel_does_not_deploy_without_a_click
wave: 1
chaos_status: skipped
---

## Scope

Show the venture's real run progress, logs, linked issues and PRs, SDLC cost and errors through one read-only aggregate endpoint and a polling `RunMonitorPanel` with Deploy, Retry and Stop controls.

## Approach

Follow `plan.md` Implementation Steps 12, 14, 15 and the endpoint part of 16.

1. Record `total_cost_usd` per session in `sdlc.py#_Flow.last_result`.
2. Add `RunMonitorOut` and the `GET /{venture_id}/run-monitor` route; build log paths server-side only.
3. Add `getRunMonitor` to `api.ts` and write `RunMonitorPanel`, reusing the `POLL_MS`, `setInterval` and `send` patterns from `document-stage-panel.tsx`.
4. Render it in "Execution monitoring" for API-backed ventures, keeping the fixture list for the offline demo.

## Acceptance Criteria

- AC3: the run monitor displays real progress, logs, linked issues and PRs, costs and errors.
- AC4: failed deployments are visible in English with a Retry control.
- AC5: rendering and polling never start a deployment.

## Notes

The Deploy, Retry and Stop calls go through the Origin guard added in T-01; the dev web origin must be in its configured list.
