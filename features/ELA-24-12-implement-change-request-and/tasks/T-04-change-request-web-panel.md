---
id: T-04
title: Add the change request panel to the venture workspace
owner: ''
status: done
solution: default
depends_on:
- T-03
complexity: M
complexity_rationale: A new panel with form, approval and list states built on existing
  page and client patterns.
files:
- verb: modify
  path: agent-workspace/apps/web/src/lib/api.ts
- verb: modify
  path: agent-workspace/apps/web/src/pages/venture-workspace.tsx
- verb: modify
  path: agent-workspace/apps/web/src/lib/api.test.ts
- verb: modify
  path: agent-workspace/apps/web/src/pages/venture-workspace.test.tsx
- verb: verify
  path: agent-workspace/apps/web/src/components/run-monitor-panel.tsx
definition_of_done:
- The panel is hidden until staging is approved, and supports submit, brief approve
  and reject, and a change list with PR link, stacked note and metrics
- Unknown metrics show as unavailable, never as zero
- Web tests cover the client calls, panel visibility, submit, brief approval and rejection,
  and list rendering
tests:
- test_web_client_submits_and_lists_change_requests
wave: 3
chaos_status: skipped
---

## Scope

Client calls and the change-request panel. The run monitor is expected to need no change.

## Approach

Follow `plan.md` Implementation Step 8, reusing `approveStage`/`rejectStage` and `listArtifacts`. A failed change needs a way to restart the change stage (existing start-run call).

## Acceptance Criteria

- AC1: a user can submit a change request.
- AC2: the brief can be reviewed, approved or rejected.
- AC5: cycle time, cost, approvals and failures are visible per change.

## Notes

`test-plan.md` has no named skeleton for panel rendering; write those tests anyway.
