---
feature_id: ELA-21-09-implement-sdlc-execution-adapter
generated_at: '2026-12-12T19:22:41.711881+00:00'
discovery_version: 1
questions_asked: 0
questions_answered: 0
---

## Synthesis for Architect

Build an adapter in `agent-workspace` that drives the existing dev-sdlc plugin through headless `claude -p`, without forking or rewriting it. Execution is off by default, starts from an explicit user action after architecture approval, runs in per-venture isolated repos, and must take its outcome from the plugin's state files because the `claude -p` exit code does not carry plugin exit codes. The key constraint is that nothing is merged: the `--auto` chain calls `/run` without `--no-merge` and would merge the sprint PR, so a prompt instruction alone is not enough and the `gh` wrapper must be verified against the plugin's Python subprocess calls. Plan `/review` explicitly for AC2, since `/run` does not include it and it is a separate per-task command. The explore report also shows that the plugin launches some of its own sessions with `bypassPermissions`, and that session rotation does not inherit the adapter's flags or budget; the plan must reconcile this with the no-bypass and bounded-budget assumptions, and must never pass `--fresh-session`.

## Codebase Context

Paths are relative to the dev-sdlc 5.4.0 plugin root. The explore report covers the plugin, not the existing `agent-workspace` code.

- `scripts/common/runtime_context.py` — `SDLC_SETTINGS_PATH` and `SDLC_SPRINT_WORKTREES` isolate a venture from user settings and worktrees
- `scripts/common/resolve_repos.py` — team, sprint and service repo roles come from `additionalDirectories`
- `scripts/common/resolve_service_root.py` — always pass `--service-repo-root`
- `scripts/common/claude_cli.py` — plugin-spawned sessions, their permission modes and `--add-dir`
- `scripts/gitops/pr_checks.py` — PR checks fail closed on unknown status, so the service repo needs a minimal CI workflow
- `docs/team-config-schema.md` — required `team.config.json` fields

Patterns to follow:

- Provision repos, the feature folder and clones idempotently (get-or-create).
- Track progress from `.sdlc-runtime/run-state.json` and `pr-checks/state.json` in the feature worktree.
- Retry by re-invoking `/dev-sdlc:run <ID> --no-merge --service-repo-root <root>` on the same folder. Never start a fresh `/plan` once `plan-approval.md` exists.
- Exit code 10 (paused) is never auto-resolved; surface it to the user.

## Confluence Context

None — no Confluence context was supplied.

## Sprint Context

## Developer Profile Applied

## Prior Art

## Gap Analysis

### Questions Asked & Answered

## Assumptions under --auto

- Assumed under --auto: Developer decision: execution is automatic but off by default (an explicit setting enables it); it starts only from an explicit user action after the architecture is approved.
- Assumed under --auto: Developer decision: issues are created in Linear through the Linear MCP connector inside the headless Claude Code session; the app holds no Linear key.
- Assumed under --auto: Developer decision: one private GitHub repository per venture.
- Assumed under --auto: Developer decision for the next story: staging is local Docker.
- Assumed under --auto: Nothing is ever merged or deployed: no-merge flags, deny rules and a gh wrapper that refuses merges; no permission-bypass mode; a bounded budget and wall-clock timeout.
- Assumed under --auto: Each venture gets an isolated team repo, sprint repo, service repo and settings file under an app-owned directory; the developer's existing repos and settings are not modified.
- Assumed under --auto: A long execution must not be lost or duplicated by the 300 second run lease or an API restart; one execution per venture at a time; retry resumes the same feature folder.
- Assumed under --auto: Automated tests stub the process and GitHub; a real end-to-end execution happens only after the developer confirms.
