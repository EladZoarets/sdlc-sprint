---
id: T-02
title: Add PRD panel with editing, decisions and history to the web app
owner: ''
status: done
solution: default
depends_on:
- T-01
complexity: L
complexity_rationale: A new stateful panel with edit, decision, history and stale-version
  handling, plus client calls and updates to existing page tests.
files:
- verb: modify
  path: agent-workspace/apps/web/src/lib/api.ts
- verb: modify
  path: agent-workspace/apps/web/src/lib/api.test.ts
- verb: create
  path: agent-workspace/apps/web/src/components/prd-panel.tsx
- verb: create
  path: agent-workspace/apps/web/src/components/prd-panel.test.tsx
- verb: modify
  path: agent-workspace/apps/web/src/pages/venture-workspace.tsx
- verb: modify
  path: agent-workspace/apps/web/src/pages/venture-workspace.test.tsx
- verb: verify
  path: agent-workspace/apps/web/src/components/research-panel.tsx
definition_of_done:
- The venture workspace shows the PRD panel; Generate is disabled until research is
  approved
- The latest version's sections, version number, source research link and version
  and decision history are visible
- Edit saves a new version; approve and reject send the displayed artifact_id and
  optional comment; a stale conflict reloads with a notice
- All listed tests are implemented and the full web test suite passes
tests:
- test_client_sends_version_and_approvals_requests
- test_panel_edits_and_decides_on_the_displayed_version
- test_panel_shows_sections_and_history
- test_panel_reloads_after_stale_version_conflict
wave: 1
chaos_status: skipped
---

## Scope

The web side of the PRD stage: API client types and calls, the new `PrdPanel`, and mounting it in the venture workspace.

## Approach

Follow `plan.md` Implementation Step 9.

1. In `api.ts`, add the artifact lineage fields, `StageDecision.artifact_id`, `createArtifactVersion` and `listApprovals`.
2. Create `prd-panel.tsx` following `research-panel.tsx`, with the same props (`ventureId`, `stageStatus`, `onStageChange`). Edit mode is a JSON textarea validated by the server.
3. Mount it next to `ResearchPanel` in `venture-workspace.tsx` and keep the page tests' fetch expectations in step.

## Acceptance Criteria

- AC1: The UI offers PRD generation only after research approval.
- AC2: Features by priority, user flows, acceptance criteria, non-goals and scope are shown.
- AC3: The version and source research are shown.
- AC4: Editing, approval and rejection through the UI retain visible history.
- AC5: Tests cover the panel's gate state and output rendering.

## Notes

The endpoints come from T-01.
