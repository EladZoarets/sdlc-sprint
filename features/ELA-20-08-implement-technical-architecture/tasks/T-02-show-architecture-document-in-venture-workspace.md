---
id: T-02
title: Show the architecture document for review in the venture workspace
owner: ''
status: done
solution: default
depends_on:
- T-01
complexity: M
complexity_rationale: Extracts a shared panel shell from PrdPanel without changing
  its behaviour and adds one new panel with component tests.
files:
- verb: create
  path: agent-workspace/apps/web/src/components/document-stage-panel.tsx
- verb: modify
  path: agent-workspace/apps/web/src/components/prd-panel.tsx
- verb: create
  path: agent-workspace/apps/web/src/components/architecture-panel.tsx
- verb: create
  path: agent-workspace/apps/web/src/components/architecture-panel.test.tsx
- verb: verify
  path: agent-workspace/apps/web/src/components/prd-panel.test.tsx
- verb: modify
  path: agent-workspace/apps/web/src/pages/venture-workspace.tsx
- verb: modify
  path: agent-workspace/apps/web/src/pages/venture-workspace.test.tsx
- verb: verify
  path: agent-workspace/apps/web/src/lib/api.ts
definition_of_done:
- ArchitecturePanel appears after PrdPanel and shows all eight areas with alternatives,
  risks, cost labelled Unverified estimate and numbered bootstrap steps, all as plain
  text
- Editing creates a new version and approving sends the displayed artifact_id
- architecture-panel.test.tsx covers rendering, editing and approval, and passes
- prd-panel.test.tsx passes with no edits
- venture-workspace.test.tsx stubs the architecture endpoints, asserts the panel is
  present and passes
tests:
- test_architecture_panel_shows_tradeoffs_risks_and_unverified_cost
- test_architecture_panel_renders_document_as_plain_text
- test_architecture_panel_approve_sends_shown_version
- test_prd_gate_and_panel_behaviour_is_unchanged
wave: 1
chaos_status: skipped
---

## Scope

The web side of the architecture stage: the shared document panel shell, the thin `PrdPanel` wrapper, the new `ArchitecturePanel`, its wiring in the venture workspace and the web tests.

## Approach

Follow `plan.md` Implementation Steps 10-11.

1. Move the run, poll, version, edit, decision and `History` logic from `PrdPanel` into `DocumentStagePanel`, parameterised by `kind`, `title`, `upstreamStatus`, `parseDocument`, `DocumentView`, `staleCodes` and `serverFields`. The PRD DOM and text stay the same.
2. Build `ArchitecturePanel` on the shell: each area with choice, rationale and alternatives table; risks with mitigations; cost table with the "Unverified estimate" label, total range and basis; bootstrap file tree and numbered steps with commands in `<pre>`. Never render document text as HTML.
3. Wire the panel into `venture-workspace.tsx` with `prdStatus`, and stub its endpoints in the workspace test.

## Acceptance Criteria

- AC2: Tradeoffs, risks and estimated operating cost are visible to the reviewer.
- AC3: The architecture artifact is visible for human review.
- AC4: The user can approve the displayed version from the panel.
- AC5: Component tests cover the panel and the approval request.

## Notes

The document shape and `architecture.*` error codes come from T-01. The PRD API half of `test_prd_gate_and_panel_behaviour_is_unchanged` is also covered by the T-01 definition of done.
