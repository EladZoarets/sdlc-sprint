---
id: T-04
title: Record per-screen desktop/mobile design status in the README
owner: ''
status: done
solution: default
depends_on: []
complexity: S
complexity_rationale: Single documentation table in one file; the only uncertainty
  is the manual desktop/mobile check, which needs a person.
files:
- verb: modify
  path: agent-workspace/README.md
- verb: create
  path: agent-workspace/apps/web/src/readme-design-status.test.ts
definition_of_done:
- README 'Design status' has a table with columns Screen | Route | Mockup | Desktop
  (1280px) | Mobile (375px) | Notes and one row each for Team HQ, Create agent, Agent
  chat, Agent tasks, Agent memory, Agent settings, Tasks & activity, Venture workspace
  and Not found
- Every Mockup cell reads 'Missing — not invented'; every Desktop/Mobile cell holds
  a recorded manual result or 'Pending manual check', never empty; existing paragraphs
  are kept
- The two README design-status test skeletons are satisfied, by an automated doc check
  in apps/web/src/readme-design-status.test.ts that reads ../../README.md, and npm
  test still passes
tests:
- test_readme_design_status_lists_every_screen_with_missing_mockup
- test_readme_desktop_mobile_cells_are_recorded_or_marked_pending
wave: 0
chaos_status: skipped
---

## Scope

Add the AC4 per-screen desktop/mobile comparison table to the "Design status" section of `agent-workspace/README.md`. Every Mockup cell is marked missing, because no mockups were supplied. Desktop and mobile results are recorded by a person or marked as pending.

## Approach

Follows plan.md Implementation Step 14.

1. Under the existing "Design status" section, keep the current paragraphs and add the table with columns Screen | Route | Mockup | Desktop (1280px) | Mobile (375px) | Notes.
2. Rows and routes come from the `App.tsx` route table: Team HQ (`/`), Create agent (`/agents/new`), Agent chat, Agent tasks, Agent memory, Agent settings (`/agents/:id/...`), Tasks & activity (`/tasks`), Venture workspace (`/ventures`), Not found (`*`).
3. Mockup cells: "Missing — not invented". Desktop/Mobile cells: "Pending manual check" unless a person has done the check. The developer completes these before merging.
4. Notes can flag that the Venture screen adds a "Venture name" field with no mockup.

## Acceptance Criteria

- AC4: Desktop/mobile visual comparisons are recorded per screen, and missing mockups are flagged rather than invented.

## Notes

- Independent of T-01..T-03. It is split out because AC4 needs its own manual verification by a person (trigger 4).
- The plan treats the README check as manual review. The two skeletons are automated as a small Vitest doc check in `apps/web/src/readme-design-status.test.ts` that reads `../../README.md`. No screenshot tooling is in scope.
