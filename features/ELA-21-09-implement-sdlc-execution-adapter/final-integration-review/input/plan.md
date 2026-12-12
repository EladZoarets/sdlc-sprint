## At a Glance

**What's changing:** The "SDLC run" stage of a venture stops being a placeholder. When the developer turns the feature on and starts the stage after approving the architecture, the app sets up private GitHub repos for the venture, then drives the existing dev-sdlc plugin in a background Claude Code session to plan, break down, build and review the work. The result is open pull requests linked to Linear issues, and nothing is ever merged. Progress, issue keys and PR links appear on the venture, and a stopped or failed run resumes where it left off instead of starting over.

**Solutions:** 1 solution → 1 PR

- **solution** `default` — adds the SDLC execution adapter, its storage and its tests; repos: agent-workspace; prs: 1

**Watch out for:**
- The feature is off by default. You need `SDLC_EXECUTION_ENABLED=true`, a GitHub owner, and the `claude` and `gh` binaries on the Mac.
- A new migration (`0004`) adds the `sdlc_executions` table and a `runs.next_poll_at` column. The job loop also learns a new "still running, check again later" outcome.
- Each venture gets two private GitHub repos: the product repo, plus a small sprint repo that the plugin needs for its bookkeeping.
- PRD and architecture text comes from the web and steers an agent that can run shell commands on this Mac. Sandboxing, deny rules and command wrappers reduce the risk but do not remove it (see Risks).
- `/plan --auto` would normally merge the sprint PR. Three guards block that, and a final check fails the run if anything was merged anyway.

## Summary / Decision

Add a step-based executor for `StageKind.SDLC_RUN` that never blocks the worker. Each claim of the run does one short step, always well inside the 300 s lease: provision, launch, or poll. Then it either finishes or raises a new `ExecutorPending`, and the worker requeues the run with `next_poll_at` without counting an attempt. The real work runs in a detached `claude -p` process group (`start_new_session=True`) that survives an API restart. Its liveness is an inherited `flock` on `<venture>/execution.lock`, and its outcome comes from the plugin's state files, not the exit code. The session is launched with `--permission-mode dontAsk` plus an explicit allowlist, deny rules, the OS sandbox, `--strict-mcp-config`, a budget cap and the adapter's wall-clock limit. It is never launched with `--fresh-session` or `bypassPermissions`. The phases are: provision (get-or-create) → `/dev-sdlc:plan <ID> --auto` (which chains /generate-tasks and /run) → a separate Linear-linking session that only gets Linear MCP tools → one `/dev-sdlc:review` session per task → a GitHub check that nothing was merged. Retries resume the same feature folder with `/dev-sdlc:run <folder> --no-merge`. Rejected: a second supervisor loop (more code than one new exception in `worker.py#process_next_job`), and holding the lease with a heartbeat (it still blocks the single job loop).

## Component / Sequence Diagram

```mermaid
sequenceDiagram
    participant Worker
    participant SdlcExecutor
    participant GitHub
    participant ClaudeSession
    participant StateFiles
    Worker->>SdlcExecutor: claim SDLC_RUN run (step)
    SdlcExecutor->>GitHub: get-or-create repos, record main SHAs
    SdlcExecutor-)ClaudeSession: spawn detached /dev-sdlc:plan ID --auto
    SdlcExecutor-->>Worker: ExecutorPending (requeue, next_poll_at)
    Note over Worker,SdlcExecutor: later claims poll only: lock alive? read state
    SdlcExecutor->>StateFiles: run-state.json, pr-checks/state.json
    alt done and process exited
        SdlcExecutor-)ClaudeSession: link session (Linear MCP only), then review per task
        SdlcExecutor->>GitHub: verify PRs open and main SHAs unchanged
        SdlcExecutor-->>Worker: ArtifactDraft list (stage approved)
    else paused, terminal failure, timeout or merge detected
        SdlcExecutor-->>Worker: PermanentExecutorError (stage failed, visible)
    end
```

## Files to Change

| File | Action | Why |
|------|--------|-----|
| `agent-workspace/apps/api/src/agent_workspace_api/sdlc.py` | create | Phase machine, provisioning, plugin state mapping, Linear/review/verify steps, and the `run_sdlc` step executor (AC1–AC6). |
| `agent-workspace/apps/api/src/agent_workspace_api/sdlc_runtime.py` | create | The `ProcessRunner` seam (run and detached spawn), the flock liveness check, the `gh`/`claude` shim scripts and the restricted `claude -p` argv/settings builder; tests stub this seam. |
| `agent-workspace/apps/api/src/agent_workspace_api/worker.py` | modify | Add `ExecutorPending`: requeue with `next_poll_at`, without an attempt or audit event, so long runs do not block other jobs. |
| `agent-workspace/apps/api/src/agent_workspace_api/models.py` | modify | Add the `SdlcExecution` model (one per venture) and `Run.next_poll_at`. |
| `agent-workspace/apps/api/migrations/versions/0004_sdlc_executions.py` | create | Schema delta for the table and the column, with a reversible `downgrade`. |
| `agent-workspace/apps/api/src/agent_workspace_api/settings.py` | modify | `sdlc_*` settings (off by default) and a lease-bound validator that mirrors the siblings. |
| `agent-workspace/apps/api/src/agent_workspace_api/research.py` | modify | `make_executor` sends `StageKind.SDLC_RUN` to `sdlc.run_sdlc` and takes an injectable runner. |
| `agent-workspace/apps/api/src/agent_workspace_api/main.py` | modify | Keep the runner on `app.state` so the cancel route can stop a live process group. |
| `agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py` | modify | `GET /ventures/{id}/sdlc-execution` for identifier visibility; stop the process group after an SDLC stage is cancelled. |
| `agent-workspace/apps/api/src/agent_workspace_api/schemas.py` | modify | The `SdlcExecutionOut` response model. |
| `agent-workspace/apps/api/src/agent_workspace_api/workflow.py` | verify | `start_run` already requires an approved architecture and one active run per stage (`uq_runs_stage_id_active`). |
| `agent-workspace/apps/api/tests/test_sdlc.py` | create | Adapter tests with a stubbed runner and GitHub, and fake plugin state files. |
| `agent-workspace/apps/api/tests/test_sdlc_runtime.py` | create | Shim refusal, argv and settings builder, and flock liveness tests. |
| `agent-workspace/apps/api/tests/test_worker.py` | modify | `ExecutorPending` requeue, poll delay and no-attempt-consumption tests. |
| `agent-workspace/apps/api/tests/test_migrations.py` | modify | Cover the 0004 upgrade and downgrade. |
| `agent-workspace/apps/api/tests/test_repo_wiring.py` | verify | Runtime dirs (`.sdlc-runtime`, `dev-sdlc`) must never land in this repo; all generated files live under `sdlc_workspace_dir`. |
| `agent-workspace/apps/api/.env.example` | modify | Document the `SDLC_*` variables with safe defaults. |
| `agent-workspace/README.md` | modify | Short "SDLC execution" section covering enablement, prerequisites, guards and residual risk. |

## Verified Implementation Evidence

- agent-workspace/apps/api/src/agent_workspace_api/worker.py:1-215
  - `process_next_job` claims one run at a time with `with_for_update(skip_locked=True)` and sets `lease_expires_at = now + run_lease_seconds`. It has no heartbeat, and the executor runs between two transactions. `run_worker` handles one job at a time.
  - This proves that a long synchronous executor would block every stage and be reclaimed after 300 s, which forces the step plus `ExecutorPending` design.
- agent-workspace/apps/api/src/agent_workspace_api/settings.py:1-49
  - `run_lease_seconds=300`, and the `*_timeout_below_lease` validators set the naming and validation pattern.
  - The new `sdlc_*` settings and the lease validator mirror them.
- agent-workspace/apps/api/src/agent_workspace_api/models.py:1-229
  - `StageKind.SDLC_RUN`, the `Run` columns, `checked_enum`, `NAMING_CONVENTION` and the `uq_runs_stage_id_active` partial index.
  - These ground the schema delta and the "one execution per venture" guarantee.
- agent-workspace/apps/api/src/agent_workspace_api/workflow.py:197-240
  - `start_run` replays idempotency keys, calls `ensure_architecture_document_approved` for SDLC_RUN, and requires STARTABLE (pending, failed or rejected).
  - The explicit start is gated after approval, and a retry from FAILED queues a new run on the same stage.
- agent-workspace/apps/api/src/agent_workspace_api/research.py:224-249
  - `make_executor(settings, session_factory, transport)` dispatches by kind and sends everything else to `stub_executor`.
  - This is the single wiring point for the new executor.
- agent-workspace/apps/api/tests/test_repo_wiring.py:11
  - `FORBIDDEN_DIRS = ("dev-sdlc", ".claude-plugin", ".sdlc-runtime", ".sdlc")`.
  - Nothing generated may live inside the repo.

## Implementation Steps

1. **Migration and models.** Add `0004_sdlc_executions` (revises `0003_artifact_versions`) and `models.py#SdlcExecution`:
   - Identity: `venture_id` (unique FK, cascade) and `stage_id`.
   - Feature and repos: `feature_id`, `service_repo`, `sprint_repo`, `workspace_dir`.
   - Progress: `phase` as `checked_enum` with the values provisioning, planning, linking, reviewing, verifying, completed, paused and failed.
   - Process: `session_id`, `process_group_id`, `process_started_at`, `launch_count` and `review_index`.
   - JSONB: `pr_urls`, `linear_issues`, `base_shas` and `plugin_state`.
   - Errors: `error_code` and `error_message`.
   - Also add `Run.next_poll_at` (nullable).
2. **Worker.** Add `worker.py#ExecutorPending(retry_after_seconds)`.
   - Claim: `QUEUED` runs whose `next_poll_at` is null or ≤ now, plus the existing expired-lease clause.
   - Poll claim: a claim of a run with `next_poll_at` set skips the `RUN_STARTED` event and does not increment `attempt`.
   - On pending: set `status=QUEUED`, `next_poll_at=now+retry_after` and `lease_expires_at=None`, and record no event. Keep the stale-attempt and obsolete-stage checks unchanged.
3. **Settings.** All new settings use the `sdlc_` prefix (see Config notes). Add a validator that requires `sdlc_command_timeout_seconds` and `sdlc_poll_seconds` to be below `run_lease_seconds`.
4. **Runtime seam (`sdlc_runtime.py`).**
   - `ProcessRunner` protocol: `run(argv, cwd, env, timeout)` and `spawn_detached(argv, cwd, env, log_path, lock_path)`. The spawn uses `start_new_session=True` and `pass_fds` for the held flock, and returns the pgid.
   - `is_alive(lock_path)` is a non-blocking flock probe.
   - `terminate(pgid)` sends `killpg` SIGTERM.
   - Write `<venture>/bin/gh`, a shim that forwards to the absolute `sdlc_gh_path`. It refuses `pr merge`, any `api` path containing `merge`, `--admin`, `repo delete|edit|rename`, `gist`, `secret` and `auth token|login|logout`.
   - Write `<venture>/bin/claude`, a shim that always refuses. This blocks nested and rotated sessions.
5. **Restricted session builder.** Every launch uses an argv built from the absolute `sdlc_claude_path`:
   - Permissions: `-p <slash command>`, `--permission-mode dontAsk`, an `--allowedTools` allowlist (`Bash Read Write Edit Glob Grep Task Skill TodoWrite`) and `--disallowedTools` (`WebFetch WebSearch Bash(gh pr merge:*) Bash(git push --force:*) Bash(git push * main:*) Bash(claude:*) Bash(curl:*)`).
   - Settings and plugins: `--settings <venture>/claude-settings.json` with `permissions.deny` mirrored, the sandbox on, `allowUnsandboxedCommands:false`, writes limited to the venture dir and a network allowlist. Also `--setting-sources project` and `--plugin-dir <sdlc_plugin_dir>`.
   - Scope and limits: `--strict-mcp-config` with no MCP servers, `--add-dir` for the team, sprint and service clones only, `--max-budget-usd` and `--session-id <uuid>`.
   - Output: `--output-format stream-json --verbose`, logged to `<venture>/logs/<phase>-<n>.jsonl`.
   - Environment: `SDLC_SETTINGS_PATH`, `SDLC_SPRINT_WORKTREES=<venture>/worktrees`, and `PATH=<venture>/bin:<system dirs>`. Never set `SDLC_TEAM_REPO`.
   - Add a builder assertion that `--fresh-session` and `bypassPermissions` never appear.
6. **Provisioning (`sdlc.py`, get-or-create, one step).**
   - Feature id `VW-<8 hex of venture id>` (assumed format — confirm at build).
   - Use `gh repo view`, then `gh repo create --private`, for `<owner>/<slug>` (service) and `<owner>/<slug>-sprint`. Each gets an initial `main` commit.
   - Create a local team repo with `team.config.json`: `sprint_repo`, `default_service_repos` and `allowed_service_repos` set to `[<slug>]`, `run.pr_checks.enabled:false`, and waves off.
   - Write `sdlc-settings.json` with `additionalDirectories` and the sprint `features/<ID>-<slug>/spec.md`. The spec carries `id`, `title`, `status`, `service_repos` and `acceptance_criteria`, built from the latest approved PRD and architecture artifact versions. That text is fenced as untrusted data, length-capped, and carries the run id and venture id in the body.
   - Record the `main` SHAs in `base_shas`. Skip any piece that already exists.
7. **Launch planning.** Persist `session_id`, phase `planning` and `launch_count+1` before spawning `/dev-sdlc:plan <ID> --auto --service-repo-root <venture>/repos`. `--append-system-prompt` tells the session to call /run with `--no-merge` and never to merge.
8. **Poll step.**
   - Lock held: check the wall clock against `sdlc_timeout_seconds`, then `terminate` and raise `PermanentExecutorError("sdlc.timeout")` if it is over. Otherwise snapshot `run-state.json` and `pr-checks/state.json` into `plugin_state` and `pr_urls`, then raise `ExecutorPending`.
   - Lock free: read the last stream-json `result` event for `permission_denials`, budget errors or `is_error` (assumed shape — confirm at build), then map the plugin state:
     - Success (`pr_checks_passed`/completed, assumed names) → linking.
     - Paused → `PermanentExecutorError("sdlc.paused")`.
     - Terminal → `sdlc.run_failed`.
     - Permission denials → `sdlc.permission_denied`, with the tool names stored in `plugin_state`, not in the message.
     - Non-terminal, or an exit with no plugin state while `launch_count < sdlc_max_launches` → relaunch `/dev-sdlc:run <folder> --no-merge`. That folder is `plan-approval.md` present; otherwise resume `/dev-sdlc:plan` on the same folder. Never start a fresh plan.
9. **Linking (AC1, AC6).** Run a separate session with `--allowedTools "Read mcp__<linear>__list_issues mcp__<linear>__save_issue mcp__<linear>__get_issue"`, without `--strict-mcp-config` and with no Bash, Write or Edit.
   - It searches for the `vw-run:<venture_id>` marker first and creates the parent issue and one issue per `tasks/T-*.md` only when they are missing.
   - It prints the JSON mapping as its final result. The adapter parses that result and stores it in `linear_issues`; the session writes no file.
   - If MCP is unavailable or the result is invalid, set `linear_issues={"status":"unavailable"}` and continue. This is the recorded temporary alternative (AC6), and it never fails the run.
10. **Reviewing (AC2).** Run one `/dev-sdlc:review <task>` session per task file, in order (argument form assumed — confirm at build). `review_index` advances only after a session exits, and the review outputs are recorded.
11. **Verifying (AC5).** Run `gh pr view --json state,mergedAt,url` for every PR, and `gh api repos/<r>/commits/main` for both repos.
   - Any `mergedAt` value, or a `main` SHA that differs from `base_shas`, → `PermanentExecutorError("sdlc.unexpected_merge")`.
   - Otherwise return an `ArtifactDraft("sdlc_execution", …, uri=<service repo URL>, content=<JSON of feature id, run id, session ids, PR URLs, Linear keys, review results>)`.
12. **Wiring.**
    - `research.py#make_executor` takes a `runner` and sends `SDLC_RUN` to `sdlc.run_sdlc`. If disabled, it raises `PermanentExecutorError("sdlc.disabled")`.
    - `main.py` keeps the runner on `app.state`.
    - The cancel route calls `terminate` after commit.
    - Add `GET /ventures/{id}/sdlc-execution` → `SdlcExecutionOut` (404 `sdlc.execution_not_found`).
13. **Docs.** Update `.env.example` and the README section.

## Test Plan

| Test | Expected |
|------|----------|
| Worker: executor raises `ExecutorPending` | Run is QUEUED with `next_poll_at`, attempt unchanged, no new audit event; it is not claimed before `next_poll_at`, and another stage's run is claimed meanwhile |
| Worker: poll claim | No `RUN_STARTED` event; `started_at` preserved |
| Disabled by default | SDLC run fails with `sdlc.disabled`; no runner calls |
| Provisioning twice (stub runner/GitHub) | `gh repo create` called once per repo; spec committed once; `base_shas` recorded |
| Launch argv | Contains `dontAsk`, the allowlist, deny rules, `--strict-mcp-config`, `--max-budget-usd` and three `--add-dir`; never `--fresh-session` or `bypassPermissions`; env has the venture `SDLC_SETTINGS_PATH`, `SDLC_SPRINT_WORKTREES` and the shim PATH |
| Simulated API restart (new executor instance, lock held by a stub) | No second spawn; the step only polls |
| State `pr_checks_passed` + process exited | Phase moves to linking, then reviewing; one review spawn per task file |
| Plugin paused / terminal / permission denial in result event | Stage FAILED with `sdlc.paused` / `sdlc.run_failed` / `sdlc.permission_denied`; details visible via GET |
| Non-terminal state + dead process, with `plan-approval.md` | Relaunch argv is `/dev-sdlc:run <folder> --no-merge`, never `/dev-sdlc:plan`; stops at `sdlc_max_launches` |
| Wall-clock exceeded | `terminate` called; `sdlc.timeout` |
| Linking result invalid or MCP missing | `linear_issues.status == "unavailable"`; run continues |
| Verify: PR `mergedAt` set or `main` SHA moved | `sdlc.unexpected_merge`; no success artifact |
| Happy path end to end (all stubbed) | One `sdlc_execution` artifact holding feature id, run id, PR URLs and Linear keys; stage APPROVED |
| gh shim (real temp script, fake forward target) | `pr merge`, `api .../merge`, `--admin`, `repo delete`, `gist` and `auth token` exit non-zero without forwarding; `pr create` and `pr view` forward |
| claude shim | Always exits non-zero |
| flock liveness | A held lock means alive; after the holder closes, it means dead |
| Cancel stage while running | `terminate(pgid)` called once |
| Migration 0004 up/down | Table and column created, then dropped |

## Risks / Open Questions

| Risk | Mitigation |
|------|------------|
| **Untrusted input drives a local agent.** Web-derived PRD and architecture text steers a session with Bash on the Mac. A prompt injection could misuse the GitHub token (push to other repos the token reaches, create gists), read files the sandbox allows reading, or abuse allowed network hosts. | This is the most restrictive setup that still works: `dontAsk` plus an allowlist, no web tools, no MCP in build sessions, the sandbox with venture-only writes and a host allowlist, gh and claude shims, a budget cap and a timeout, and a final no-merge check. **Residual:** plugin hooks and the plugin's own subprocesses run outside tool rules, and the token's scope is the real blast radius. Open question: use a dedicated GitHub account/org with a fine-grained token for ventures? |
| Plugin subprocesses (`sprint_merge.py`, git) bypass deny rules. | The PATH `gh` shim catches merges made through gh. A direct `git push` to main is caught after the fact by the `base_shas` check (detective, not preventive). Validation: the first real run confirms that the plugin calls `gh` through PATH (assumed — confirm at build). |
| The `--auto` chain calls /run without `--no-merge`. | Instruction, deny rules, the gh shim and the final check. Nothing is merged; if anything slips through, the run fails visibly. |
| Plugin rotation spawns `claude -p` with bypassed permissions. | Never pass `--fresh-session`, keep waves off in `team.config.json` (key name assumed — confirm at build), and the `claude` shim refuses nested launches. That fails closed; if a normal path needs it, the run fails with a visible error. |
| `dontAsk` plus the allowlist may deny a tool the plugin or its subagents need. | Failures surface as `sdlc.permission_denied` with the tool names. Widen the allowlist explicitly; never fall back to bypass. |
| The sandbox may block keychain, `gh` auth or package registries. | `sdlc_network_allow` is configurable. Validation: the first real run happens only after developer confirmation. Open question: pass `GH_TOKEN` in the environment instead of relying on keychain access? |
| `--setting-sources project` may drop plugin enablement. `--strict-mcp-config` may hide claude.ai connectors. | `--plugin-dir` loads dev-sdlc explicitly. Linking runs without strict MCP config. Both are (assumed — confirm at build). |
| Plugin state phase names and the stream-json `result` shape are not verified here. | The state-to-outcome map lives in one function with fixture files. Confirm the names against run SKILL.md and orchestrator.py at build. |
| The review command's argument form and output location are unknown. The code-review plugin is missing, so the integration review may exit 20. | Validate against review SKILL.md at build. A missing reviewer surfaces as `sdlc.run_failed` or a review failure, never as a silent pass. |
| Two GitHub repos per venture versus the "one private repo" decision. | The decision covers the product code repo. The plugin needs a separate sprint repo, and per-venture isolation rules out a shared one. Open question: accept a sprint repo per venture? |
| `run.pr_checks.enabled:false` means there is no CI gate on service PRs. | This keeps the MVP short (it avoids 45-minute waits) and the PRs still need a human merge. A minimal CI workflow is a follow-up. |
| Pending polls hold the queue order and lease. | Polls are file reads plus a flock probe (well under 1 s). Provisioning commands are each bounded by `sdlc_command_timeout_seconds`, which is below the lease. |
| An API crash between persisting the launch and spawning could leave the launch half done. | The session id and launch count are committed before the spawn. On the next step the free lock means no process is running, so it relaunches a resume (at most one extra launch, never a parallel one, because the lock is exclusive). |
| A budget cap applies per session. | The total is bounded by `sdlc_max_budget_usd × sdlc_max_launches` plus review and linking sessions. Shown in the README. |
| SDLC_RUN is not in `GATED_STAGES`, so success auto-approves the stage. | The PRs stay open for a human merge. Gating the stage is deferred (Out of Scope). |

## Rollback / Config notes

- **migration_data** `sdlc_executions` — new table plus the `runs.next_poll_at` column (revision `0004_sdlc_executions`); envs: dev; rollback: `alembic downgrade 0003_artifact_versions`.
- **feature_flag** `SDLC_EXECUTION_ENABLED` — gates all execution, default false; envs: dev; rollback: set false.
- **setting** `SDLC_GITHUB_OWNER` — owner for the private venture repos; envs: dev; rollback: unset (which disables execution).
- **setting** `SDLC_WORKSPACE_DIR` — app-owned root, default `~/.agent-workspace/ventures`; envs: dev; rollback: delete the directory.
- **setting** `SDLC_CLAUDE_PATH` / `SDLC_GH_PATH` / `SDLC_PLUGIN_DIR` — absolute paths to the binaries and the dev-sdlc plugin; envs: dev; rollback: unset.
- **setting** `SDLC_MAX_BUDGET_USD` / `SDLC_TIMEOUT_SECONDS` / `SDLC_MAX_LAUNCHES` / `SDLC_POLL_SECONDS` / `SDLC_COMMAND_TIMEOUT_SECONDS` — bounds, defaults 20 / 14400 / 3 / 30 / 60; envs: dev; rollback: revert the defaults.
- **setting** `SDLC_NETWORK_ALLOW` — sandbox host allowlist (github.com, api.github.com, Linear, package registries); envs: dev; rollback: revert the default.
- Rollback of the code: disable the flag and stop any live process group with the cancel route. Created GitHub repos and Linear issues are not deleted automatically.

## Out of Scope

- Merging any PR, deploying, or staging (staging on local Docker is the next story).
- Gating the `sdlc_run` stage or adding a UI panel for it. The GET endpoint is the visibility surface for this MVP.
- Live streaming of session output to the web app.
- Forking or changing the dev-sdlc plugin, and setting `LINEAR_API_KEY` in the app.
- A real end-to-end `claude`/`gh`/Linear run in automated tests (manual, after developer confirmation).
- Branch protection or rulesets on venture repos, and CI workflows in venture repos.
## Decisions after test planning (binding)

- The `gh` shim is default-deny for writes: it refuses `pr merge`, and any `api` call that is not a plain GET (a `--method`/`-X` other than GET, or `-f`/`-F`/`--field`/`--raw-field`/`--input` without an explicit GET), and any `api graphql` call whose arguments contain `mutation` or read the query from a file or stdin.
- The "was anything merged" GitHub check runs on every terminal outcome, including failed, paused, timed out and cancelled executions, not only on success.
