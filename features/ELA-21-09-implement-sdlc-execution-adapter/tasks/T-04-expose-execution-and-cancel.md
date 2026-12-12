---
id: T-04
title: Expose SDLC execution results, stop cancelled runs and document setup
owner: ''
status: done
solution: default
depends_on:
- T-03
complexity: M
complexity_rationale: A new read endpoint and a side effect on the existing cancel
  route that must still run the merge check.
files:
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py
- verb: modify
  path: agent-workspace/apps/api/src/agent_workspace_api/schemas.py
- verb: modify
  path: agent-workspace/apps/api/tests/test_workflow_api.py
- verb: modify
  path: agent-workspace/apps/api/.env.example
- verb: modify
  path: agent-workspace/README.md
definition_of_done:
- GET /ventures/{id}/sdlc-execution returns identifiers, phase and error, or 404 sdlc.execution_not_found
- Cancelling a running SDLC stage terminates the process group once after commit,
  then runs the merge check and records the result on the execution row
- Tests cover the endpoint states, cancel and a merge found on cancel, and the existing
  workflow API tests pass
- .env.example and the README document enablement, prerequisites, guards, budget bounds
  and residual risk
tests:
- test_execution_endpoint_shows_identifiers_or_not_found
wave: 3
chaos_status: skipped
---

## Scope

The visibility endpoint, the cancel hook and the docs.

## Approach

1. Add `SdlcExecutionOut` to `schemas.py` and the GET route (plan.md Step 12).
2. In the cancel route, after commit, call `terminate` through the runner on `app.state`, then the merge check from `sdlc.py`. A cancelled run is not claimed again, so this route path is the only place the check can run for it.
3. Write the docs (Step 13).

## Acceptance Criteria

- AC3: identifiers are visible.
- AC4: errors are surfaced.
- AC5: cancel stops the session, and a merge is still detected.

## Notes

test-plan.md has no skeleton for the cancel route; add tests for it here.
