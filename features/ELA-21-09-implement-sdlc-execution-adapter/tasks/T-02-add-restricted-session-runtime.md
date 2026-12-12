---
id: T-02
title: Add the restricted session runtime, shims and liveness lock
owner: ''
status: done
solution: default
depends_on:
- T-01
complexity: L
complexity_rationale: Security-critical guards and real process-group and flock behaviour
  that are new to this repo and need process-level tests.
files:
- verb: create
  path: agent-workspace/apps/api/src/agent_workspace_api/sdlc_runtime.py
- verb: create
  path: agent-workspace/apps/api/tests/test_sdlc_runtime.py
definition_of_done:
- ProcessRunner can run a command and spawn a detached process group holding the venture
  flock; is_alive and terminate work against it
- The gh shim is default-deny for writes as in plan.md's binding decision, and the
  claude shim always refuses
- The argv, settings and environment builder applies every restriction in plan.md
  Step 5 and can never emit --fresh-session or bypassPermissions
- Tests run the written shim scripts against a fake forward target, cover refused
  and forwarded commands, the builder output and flock liveness
tests:
- test_gh_shim_refuses_merge_and_destructive_commands
- test_terminate_stops_the_whole_process_group
wave: 1
chaos_status: skipped
---

## Scope

`sdlc_runtime.py`: the single seam that touches processes. It holds the `ProcessRunner` protocol and implementation, the flock liveness check, the `gh` and `claude` shim scripts and the restricted `claude -p` builder. Later tasks stub this seam.

## Approach

1. Implement `run`, `spawn_detached` (`start_new_session=True`, `pass_fds` for the held flock, returns the pgid), `is_alive` and `terminate` (`killpg` SIGTERM) per plan.md Step 4.
2. Write `<venture>/bin/gh` forwarding to the absolute `sdlc_gh_path`. Refuse the commands listed in Step 4, plus, per "Decisions after test planning": any `api` call that is not a plain GET (`--method`/`-X` other than GET, or `-f`/`-F`/`--field`/`--raw-field`/`--input` without an explicit GET), and any `api graphql` call whose arguments contain `mutation` or read the query from a file or stdin.
3. Write `<venture>/bin/claude`, which always exits non-zero.
4. Build argv, `claude-settings.json` and environment per Step 5. The builder must also support the linking variant (Linear MCP tools and Read only, no `--strict-mcp-config`).

## Acceptance Criteria

- AC5: merges, main pushes, destructive gh commands and nested claude sessions are refused.
- AC4: liveness survives an API restart because it is read from the lock.

## Notes

`test_gh_shim_refuses_merge_and_destructive_commands` names `sdlc.py#run_sdlc` as entry point in test-plan.md; the behaviour is the written script, so it is tested here through the shim writer. Include the write-method and GraphQL cases from the binding decision.
