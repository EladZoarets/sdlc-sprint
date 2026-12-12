## At a Glance

**What's changing:** The placeholder staging step becomes a real, manually started deployment. It builds the app's open pull request in local Docker on the developer's Mac and runs it with tight limits, behind a small relay that serves it on a localhost-only URL. It checks that the home page answers and stores the URL and the check result on the venture. The venture workspace gets a live run monitor panel. It shows stage progress, logs, linked Linear issues and pull requests, SDLC cost and errors, plus a Deploy / Retry button. Staging is off by default and never merges code or deploys to production.

**Solutions:** 1 solution → 1 PR

- **solution** `default` — manual local staging deployment plus the workspace run monitor; repos: agent-workspace; prs: 1

**Watch out for:**
- Generated code is untrusted. At run time the app container has no internet and no route to the Mac's services, because it sits on an internal Docker network. During `docker build`, though, its install steps do have network access and can probably reach host services such as Postgres on 5432 and the API on 3001 through Docker Desktop's host gateway. The MVP cannot close that gap. See Risks.
- New disabled-by-default settings (`STAGING_ENABLED`, `STAGING_DOCKER_PATH`, …) and a new table with migration `0005`.
- The staged app opens in the developer's own browser on `127.0.0.1`. Its JavaScript could send blind requests to the unauthenticated API on `127.0.0.1:3001`. Treat staging URLs as untrusted pages.
- The SDLC spec template now requires a Dockerfile, a single `EXPOSE` port and `GET /` → 2xx. Ventures whose spec already exists are not rewritten.
- Tests never call real Docker, git or gh. Every subprocess goes through a stubbed `ProcessRunner`.

## Summary / Decision

Replace `stub_executor` for `StageKind.STAGING` with a new `staging.py` step machine. It mirrors the SDLC executor (`sdlc.py#_Flow`, `sdlc.py#run_sdlc`): each worker call does one short step, and long work (`docker build`) is started through `ProcessRunner.spawn_detached` and polled via `ExecutorPending`. The steps are:
- **resolve**: pick the single OPEN product PR from `SdlcExecution.pr_urls`, ask `gh pr view` for its `headRefOid`, then fresh-clone it into a staging root outside the session-writable venture dir and check out that SHA detached.
- **build**: detached, time-limited `docker build`.
- **start**: replace the venture's previous containers. Start the app on a per-venture `--internal` network as non-root, with `--cap-drop ALL`, no mounts, no env and CPU/memory/pid limits. Start a trusted relay container (`socat`) that is attached to both networks and publishes `127.0.0.1::8080`.
- **smoke**: host-side `GET http://127.0.0.1:<port>/` expecting 2xx.

The run emits `staging_url` and `smoke_test` artifacts. They are also stored on failure, through a small worker change that persists drafts carried by `PermanentExecutorError`. State lives in a new `staging_deployments` table, one row per run, so no new audit event types are needed. The monitor is one aggregate endpoint, `GET /ventures/{id}/run-monitor`, polled every 2 s by a new `RunMonitorPanel`. I chose the relay over publishing the app's own port directly. A directly published app has to sit on a normal bridge, which gives untrusted code internet access and reaches `host.docker.internal`, and Docker does not publish ports for a container that is only on an `--internal` network.

## Component / Sequence Diagram

```mermaid
graph LR
    user(Developer browser)
    web[web RunMonitorPanel]
    api[agent-workspace API + worker]
    db[(Postgres: staging_deployments, artifacts)]
    gh{{GitHub via gh}}
    subgraph DockerDesktopVM
        relay[staging relay socat]
        app[untrusted app container]
    end
    user --> web
    web -- "GET /run-monitor, POST /stages/staging/runs" --> api
    api --> db
    api -- "gh pr view, gh repo clone" --> gh
    api -- "docker build / run (CLI)" --> app
    api -- "smoke GET 127.0.0.1:port/" --> relay
    user -- "staging URL 127.0.0.1:port" --> relay
    relay -- "internal network only" --> app
```

## Files to Change

| File | Action | Why |
|------|--------|-----|
| `agent-workspace/apps/api/src/agent_workspace_api/staging.py` | create | Staging step machine, docker argv builders, TTL reaper and stop helper (AC1, AC2, AC4, AC5). |
| `agent-workspace/apps/api/src/agent_workspace_api/models.py` | modify | Add `StagingPhase` enum and `StagingDeployment` model so deployment state survives restarts and polls. |
| `agent-workspace/apps/api/migrations/versions/0005_staging_deployments.py` | create | Create the `staging_deployments` table with a phase check constraint, mirroring 0004. |
| `agent-workspace/apps/api/src/agent_workspace_api/settings.py` | modify | Disabled-by-default `staging_*` settings and a lease validator for the command timeout. |
| `agent-workspace/apps/api/src/agent_workspace_api/research.py` | modify | Route `StageKind.STAGING` in `make_executor` to `run_staging` instead of the stub. |
| `agent-workspace/apps/api/src/agent_workspace_api/worker.py` | modify | Persist drafts attached to permanent failures (AC2 on failure), let STAGING clean up on lease exhaustion, call the TTL reaper. |
| `agent-workspace/apps/api/src/agent_workspace_api/sdlc.py` | modify | Record per-session `total_cost_usd` (AC3), add staging requirements to the generated spec. |
| `agent-workspace/apps/api/src/agent_workspace_api/schemas.py` | modify | Add `RunMonitorOut` and its nested DTOs. |
| `agent-workspace/apps/api/src/agent_workspace_api/routes/workflow.py` | modify | Add `GET /{venture_id}/run-monitor`, and extend the cancel hook so cancelling staging stops the build and containers. |
| `agent-workspace/apps/api/src/agent_workspace_api/workflow.py` | verify | Confirm staging stays ungated (`GATED_STAGES`) and `FAILED → IN_PROGRESS` allows retry. |
| `agent-workspace/apps/api/src/agent_workspace_api/sdlc_runtime.py` | verify | Reuse `ProcessRunner`, `SubprocessRunner.spawn_detached`, `is_alive`, `terminate` unchanged. |
| `agent-workspace/apps/api/tests/test_staging.py` | create | Flow, argv-hardening, error-code, retry and no-merge tests with a stubbed runner. |
| `agent-workspace/apps/api/tests/test_run_monitor.py` | create | Endpoint tests for progress, logs cap, links, cost and errors. |
| `agent-workspace/apps/api/tests/test_research.py` | modify | The staging-stub assertion now expects `staging.disabled`. |
| `agent-workspace/apps/api/tests/test_migrations.py` | modify | Cover the 0005 upgrade and downgrade and the phase constraint. |
| `agent-workspace/apps/api/tests/test_worker.py` | modify | Drafts on permanent failure, STAGING lease-exhaustion path. |
| `agent-workspace/apps/api/tests/test_sdlc.py` | modify | Cost recording and the spec staging-requirements text. |
| `agent-workspace/apps/web/src/lib/api.ts` | modify | Add `getRunMonitor` and the `ApiRunMonitor` type. |
| `agent-workspace/apps/web/src/lib/api.test.ts` | modify | Fetch and error tests for `getRunMonitor`. |
| `agent-workspace/apps/web/src/components/run-monitor-panel.tsx` | create | Live monitor with 2 s polling and Deploy / Retry / Stop buttons, English copy (AC3, AC4). |
| `agent-workspace/apps/web/src/components/run-monitor-panel.test.tsx` | create | Rendering, polling, retry and error-state tests. |
| `agent-workspace/apps/web/src/components/document-stage-panel.tsx` | verify | Copy the `POLL_MS` / `setInterval` / `send` patterns, unchanged. |
| `agent-workspace/apps/web/src/pages/venture-workspace.tsx` | modify | Render `RunMonitorPanel` in "Execution monitoring" for API-backed ventures. |
| `agent-workspace/apps/web/src/pages/venture-workspace.test.tsx` | modify | Update the Execution monitoring section expectations. |
| `agent-workspace/apps/web/src/routes.test.tsx` | modify | Update the Execution monitoring assertion at the route level. |
| `agent-workspace/README.md` | modify | Document staging, its settings, the isolation limits, the manual isolation check and the new endpoint. Drop "staging uses a placeholder". |

## Verified Implementation Evidence

- agent-workspace/apps/api/src/agent_workspace_api/research.py:225-255
  - What was verified: `make_executor` dispatches PRD, ARCHITECTURE and SDLC_RUN, and everything except RESEARCH falls to `stub_executor`. `runner` defaults to `SubprocessRunner()`.
  - Why it matters: the single insertion point for `run_staging(settings, session_factory, run_id, runner)`.
- agent-workspace/apps/api/src/agent_workspace_api/worker.py:45-65, 86-135, 140-215
  - What was verified: `PermanentExecutorError(code, message)` and `ExecutorPending(retry_after_seconds)`. The lease-exhaustion branch in `process_next_job` exempts only `StageKind.SDLC_RUN`. Artifacts are persisted only in the success branch, and ungated stages go to APPROVED.
  - Why it matters: this is the exact worker change for the "artifacts on failure" requirement and for the STAGING cleanup on lease exhaustion.
- agent-workspace/apps/api/src/agent_workspace_api/sdlc.py:526-608, 657-706
  - What was verified: `_Flow.verify` filters product PRs by the `https://github.com/{service_repo}/pull/` prefix. `_Flow.launch` commits before `spawn_detached` and then raises `ExecutorPending`. `run_sdlc` holds the refusal, exhaustion and record_failure structure.
  - Why it matters: `staging.py` mirrors this structure one-to-one, so tech-lead can size the work without re-reading.
- agent-workspace/apps/api/src/agent_workspace_api/sdlc.py:95-115, 410-435
  - What was verified: `_result_event` returns the last `result` event, and nothing reads cost from it. `commit_spec` writes the spec only when the file is missing.
  - Why it matters: cost capture hooks onto `_Flow.last_result`. The spec text change only affects new ventures.
- agent-workspace/apps/api/src/agent_workspace_api/sdlc_runtime.py:100-162
  - What was verified: the `ProcessRunner` protocol (`run`, `spawn_detached`). `spawn_detached` uses flock plus `start_new_session` and returns a pid, but not an exit code.
  - Why it matters: build success is decided by `docker image inspect <tag>` after the lock is released, not by an exit code.
- agent-workspace/apps/api/src/agent_workspace_api/models.py:32-86, 225-250 and migrations/versions/0004_sdlc_executions.py
  - What was verified: the `StageKind.STAGING` and `AuditEventType` values, the `SdlcExecution` columns (`pr_urls`, `linear_issues`, `plugin_state`, `checked_enum`), and the 0004 table and phase CheckConstraint pattern. `audit_events.event_type` has a check constraint (0003).
  - Why it matters: the new table copies the 0004 shape. Reusing the existing `RUN_*` events avoids touching the event constraint.
- agent-workspace/apps/api/src/agent_workspace_api/settings.py:1-80
  - What was verified: `sdlc_execution_enabled: bool = False`, the `*_timeout_below_lease` validators and the `sdlc_workspace_dir` expanduser validator.
  - Why it matters: the `staging_*` settings follow the same prefix, defaults and validators.
- agent-workspace/apps/web/src/components/document-stage-panel.tsx (grep)
  - What was verified: `POLL_MS = 2000`, the `setInterval` load loop and the `send(command, onSuccess)` helper.
  - Why it matters: the panel reuses these patterns.

## Implementation Steps

1. **Settings** (`settings.py#Settings`). Add the following, all disabled or unset by default:
   - `staging_enabled: bool = False`
   - `staging_docker_path: str | None = None` (empty means unset)
   - `staging_workspace_dir: Path = ~/.agent-workspace/staging`, expanded like `sdlc_workspace_dir`. It must sit outside `sdlc_workspace_dir`, because that tree is session-writable.
   - `staging_build_timeout_seconds = 900`
   - `staging_command_timeout_seconds = 120`, with a validator that it stays below `run_lease_seconds`
   - `staging_smoke_timeout_seconds = 60`
   - `staging_poll_seconds = 5`
   - `staging_container_ttl_seconds = 7200`
   - `staging_memory = "512m"`
   - `staging_cpus = 1.0`
   - `staging_pids_limit = 256`
   - `staging_proxy_image` (default `alpine/socat` with a pinned tag; pin a digest, assumed — confirm at build).
2. **Model + migration**. Add `StagingPhase` with the values `resolving, building, starting, smoke_testing, live, failed, stopped`. Add `StagingDeployment(StageRecord)` with these columns:
   - `venture_id` FK, cascade
   - `run_id` FK, unique
   - `phase` (`checked_enum`)
   - `pr_url`, `head_sha` String(40), `image_tag`, `app_container`, `relay_container`, `network`
   - `host_port` int null, `staging_url` null
   - `smoke` JSONB null
   - `process_group_id`, `process_started_at`, `expires_at`
   - `error_code`, `error_message`

   Write `0005_staging_deployments.py` modelled on 0004: create the table, a `ck_staging_deployments_phase` constraint, and `ix_staging_deployments_venture_id`. The downgrade drops the table.
3. **staging.py: pure argv builders** (the unit-test surface). Each builder returns `list[str]`:
   - `build_argv(docker, ctx, tag, labels)` → `docker build --progress=plain --file Dockerfile --tag <tag> --label … <ctx>`. No `--build-arg`, `--secret`, `--ssh`, `--allow` or `--network=host`.
   - `run_app_argv(...)` → `docker run -d --name aws-<v>-app --label agent-workspace.staging=<venture> --network aws-<v>-net --user 10001:10001 --cap-drop ALL --security-opt no-new-privileges --memory <m> --memory-swap <m> --cpus <c> --pids-limit <p> --restart no --log-opt max-size=10m <tag>`. It has no `-v`, `--mount`, `-e`, `--env-file`, `--privileged`, `-p` or `--network host`.
   - `run_relay_argv(...)` → the trusted relay on the default bridge, with `-p 127.0.0.1::8080`, `--read-only --cap-drop ALL --user 65534 --memory 64m --pids-limit 64` and `socat TCP-LISTEN:8080,fork,reuseaddr TCP:aws-<v>-app:<port>`. A follow-up command, `docker network connect aws-<v>-net aws-<v>-relay`, attaches it to the internal network.

   The subprocess env holds only `PATH` (the docker dir plus `/usr/bin:/bin:/usr/local/bin`) and `HOME`. Mirror the allowlist idea in `sdlc_runtime.py`.
4. **staging.py: `run_staging(settings, session_factory, run_id, runner)`**. Mirror `sdlc.py#run_sdlc`:
   - **Refusal**: `staging.disabled` when the feature is off, `staging.not_configured` when the docker or gh path is missing.
   - **Exhaustion**: when `run.attempt > run_max_attempts`, terminate the build and fail.
   - **Get or create**: get or create the row for the run, then dispatch on `phase`.
5. **Phase `resolving`** (one short step):
   - Run `docker version` preflight, giving `staging.docker_unavailable` on failure.
   - Load the venture's `SdlcExecution`, giving `staging.no_sdlc_execution` if missing. Filter `pr_urls` by the product prefix, exactly as `_Flow.verify` does.
   - Query `gh pr view <url> --json state,headRefOid` for each. 0 OPEN → `staging.no_pull_request`, more than 1 OPEN → `staging.multiple_pull_requests`.
   - Pin `head_sha`. Run `gh repo clone <service_repo> <staging_root>/<venture>/<run>/src -- --no-checkout`, then `git -c core.hooksPath=/dev/null -C src checkout --detach <sha>`, then assert `git rev-parse HEAD == sha`.
   - Check that `src/Dockerfile` exists, else `staging.no_dockerfile`.
   - Commit, then advance to `building`.
6. **Phase `building`**:
   - If no build is recorded, commit `process_started_at` first, then `spawn_detached(build_argv, src, env, run_dir/staging.log, venture_lock)`. If `LockHeldError` is raised, terminate the stale group read via `read_group`, then requeue.
   - While `is_alive(lock)`: past `staging_build_timeout_seconds`, `terminate()` and fail with `staging.build_timeout`. Otherwise raise `ExecutorPending(staging_poll_seconds)`.
   - When the build is done, run `docker image inspect <tag>`. Missing → `staging.build_failed`.
   - Read `.Config.ExposedPorts`. Not exactly one tcp port in 1-65535 → `staging.no_port`.
7. **Phase `starting`**:
   - `docker rm -f` the app and relay, `docker network rm`, then `docker network create --internal aws-<v>-net`, ignoring not-found errors. This step is idempotent.
   - Run the app, then the relay, then `network connect`. Read the host port with `docker port aws-<v>-relay 8080`. The address must be `127.0.0.1`, else fail with `staging.port_unsafe`.
   - Store `staging_url` and `expires_at = now + ttl`.
   - Remove the previous run's image (`docker image rm`, best effort).
8. **Phase `smoke_testing`**:
   - One `httpx.get(url, timeout=5, follow_redirects=False)` per step. A 2xx means `live`. Otherwise poll again until `staging_smoke_timeout_seconds`.
   - Before each poll, `docker inspect -f {{.State.Running}}` the app. Not running → `staging.container_exited`.
   - Timeout → `staging.smoke_failed`. The container is left running until the TTL expires or the next retry, so the URL can be inspected.
9. **Artifacts (AC2)**:
   - Success returns `ArtifactDraft("staging_url", …, uri=url, content=json{url, head_sha, pr_url, image, expires_at})` and `ArtifactDraft("smoke_test", …, content=json{url, ok, status_code, duration_ms, checked_at, error_code})`.
   - On a failure after resolving, build the same drafts (url null if not started) and attach them as `PermanentExecutorError.drafts`.
   - In `worker.py#process_next_job`, extract the artifact-persist loop into a helper and also call it on the permanent-failure branch when `error.drafts` is set. Add `drafts: list[ArtifactDraft] = ()` to `PermanentExecutorError.__init__`, keyword-only and backward compatible.
10. **Worker**:
    - Change the lease-exhaustion exemption in `process_next_job` from `kind != StageKind.SDLC_RUN` to `kind not in {SDLC_RUN, STAGING}`, so the staging executor can terminate its build group.
    - Call `staging.reap_expired(session_factory, settings, runner)` from the worker loop at most once every 60 s. It removes containers past `expires_at` and sets phase `stopped`. The exact loop function is assumed — confirm at build.
11. **Cancel hook** (`routes/workflow.py#cancel`): when `kind == STAGING`, after commit, call `staging.stop(venture)` (terminate the build group and `docker rm -f` both containers and the network), mirroring the SDLC branch.
12. **Costs** (`sdlc.py#_Flow.last_result`): when the result has a numeric `total_cost_usd`, `note(costs={**costs, pending_log: value})`. The monitor reports the sum, or `null`, which shows as "Not recorded".
13. **Spec requirement** (`sdlc.py#_Flow.commit_spec` body): append a short "Staging requirements" paragraph:
    - a Dockerfile at the repository root
    - exactly one `EXPOSE` port
    - `GET /` returns 2xx without a database or secrets
    - the image runs as an arbitrary non-root uid
14. **Monitor API**: add `GET /ventures/{venture_id}/run-monitor` → `RunMonitorOut`. It returns:
    - `stages`: kind, status, latest run status/attempt/error_code/error_message/timestamps
    - `sdlc`: phase, product_prs, sprint_prs (split by prefix), linear_issues, total_cost_usd|null, error
    - `staging`: phase, staging_url, head_sha, pr_url, smoke, error, expires_at
    - `logs`: `{sdlc, staging}`, each `{name, text, truncated}`. The text is the last 32 KiB, decoded `errors="replace"`, and the path is built server-side only.

    Return 404 `venture.not_found` for an unknown venture (assumed code — confirm at build). The endpoint is read-only and runs no Docker or gh calls.
15. **Web**:
    - `api.ts#getRunMonitor`.
    - `RunMonitorPanel`:
      - polls every 2 s and cleans up with an abort controller
      - shows progress per stage with `StatusBadge`
      - lists links to Linear issues and PRs
      - shows the cost line or "Not recorded"
      - shows errors with code and message
      - renders logs in `<pre>` as plain text and never as HTML
      - **Deploy to staging** is enabled when sdlc_run is approved and staging is pending. **Retry deployment** appears when staging failed or was cancelled. Both call `startStageRun('staging', …)` with an Idempotency-Key. **Stop** calls cancel.
      - shows the staging URL as a link with an "untrusted app" note.
    - Wire the panel into "Execution monitoring" for API-backed ventures, and keep the fixture list for the offline demo.
16. **Docs**: update the README endpoint table and the stage paragraph, and add a "Staging" section covering settings, isolation guarantees and limits, and the manual isolation check from Rollback notes.

## Test Plan

| Test | Expected |
|------|----------|
| Every test that touches subprocess uses a recording `FakeRunner`. An autouse fixture in `test_staging.py` monkeypatches `subprocess.run` and `subprocess.Popen` to raise. | No real docker, git or gh process runs in the suite. |
| `run_app_argv` hardening | Contains `--cap-drop ALL`, `--user 10001:10001`, `no-new-privileges`, `--memory`, `--cpus`, `--pids-limit`, internal network. Contains none of `-v`, `--mount`, `-e`, `--env-file`, `--privileged`, `-p`, `host`, `docker.sock`. |
| `run_relay_argv` publishing | Publishes only `127.0.0.1::8080`, `--read-only`, `--cap-drop ALL`. |
| `build_argv` | No `--build-arg`, `--secret`, `--ssh`, `--allow`, `--network=host`. |
| Subprocess env | Only `PATH` and `HOME`. No `DATABASE_URL`, `OPENROUTER_API_KEY` or `GH_TOKEN` passthrough. |
| Disabled / unconfigured | `staging.disabled` and `staging.not_configured`, with no runner calls. |
| 0 / 2 open product PRs; a sprint PR is ignored | `staging.no_pull_request` / `staging.multiple_pull_requests`. A sprint-repo URL never counts. |
| Clone and checkout | Clone target is under `staging_workspace_dir`, never under `sdlc_workspace_dir`. Checkout uses the pinned SHA with `core.hooksPath=/dev/null`. |
| No Dockerfile | `staging.no_dockerfile`. A `smoke_test` artifact is stored with `ok: false`. |
| Build pending, then build timeout | `ExecutorPending` while alive. After the timeout, `terminate` is called and the error is `staging.build_timeout`. |
| Image missing after build / 0 or 2 exposed ports | `staging.build_failed` / `staging.no_port`. |
| Relay reports a non-loopback address | `staging.port_unsafe`. |
| Smoke 200 (httpx MockTransport) | Run succeeds, stage APPROVED, `staging_url` and `smoke_test` artifacts stored. |
| Smoke 500 until timeout / container exited | `staging.smoke_failed` / `staging.container_exited`. Both artifacts are stored with the failure. |
| Retry after failure (AC4) | New run, `docker rm -f` of the previous app and relay before the new `run`, previous image removed, new pinned SHA. |
| AC5 guard | Across all flows, no recorded argv contains `merge`, `push` or `--force`, and `gh` is used only for `pr view` and `repo clone`. |
| Cancel staging | Build group terminated, containers and network removed. |
| Reaper | Expired row → containers removed, phase `stopped`. Unexpired rows untouched. |
| Worker: drafts on permanent failure; STAGING lease exhaustion | Artifacts persisted with incremented versions. The STAGING run is claimed once more and fails via its executor. |
| `test_research` staging path | `executor(StageKind.STAGING, …)` raises `staging.disabled`. |
| Migration 0005 | Upgrade and downgrade are clean, and an invalid phase is rejected. |
| SDLC cost capture | A result event with `total_cost_usd` is summed in the monitor. A missing value gives `null`. |
| `GET /run-monitor` | Returns stages, split PR links, Linear issues, cost, errors, and logs capped at 32 KiB with `truncated: true`. Unknown venture gives 404. |
| `RunMonitorPanel` | Polls, renders English labels, shows "Not recorded" for null cost, logs as text (a `<script>` string is not executed), Deploy/Retry/Stop buttons call the right API, and shows the error code and message on failure. |

## Risks / Open Questions

| Risk | Mitigation |
|------|------------|
| **Build-time isolation is not achievable in the MVP.** `docker build` RUN steps need network for dependency installs. On Docker Desktop the build network can reach the internet and, via `host.docker.internal` / the VM host gateway, Mac services bound to loopback: API 3001 (unauthenticated) and Postgres 5432 (default dev credentials). | Accepted and documented. No secrets, build args, SSH or entitlements are passed, the build has a hard timeout, and the context is a fresh clone only. **Validation step:** the README manual check. **Open question:** should the build use `--network=none`, which supports only vendored or offline apps, or should Postgres get a non-default password? |
| **Run-time isolation relies on Docker Desktop's `--internal` network.** Containers share the Desktop Linux VM kernel, so this is not VM-grade, and Docker Desktop's network stack is outside our control. External DNS resolution through Docker's embedded resolver may still be possible on internal networks, which leaves DNS-based exfiltration possible (assumed — confirm at build). | **Validation step** (manual, on Docker 29.4 Desktop, never in CI): from a throwaway `busybox` on `aws-test-net --internal`, `wget host.docker.internal:3001`, `wget 192.168.65.254:5432` and `wget example.com` must all fail, while the relay URL works from the Mac. If any succeeds, keep the feature disabled. |
| **The published port is loopback-only, not private.** Docker Desktop honours `127.0.0.1` binding on the Mac, so other machines cannot reach it, but every local process and browser tab can. An untrusted app opened in the developer's browser can send no-cors requests to `127.0.0.1:3001`, which has no auth. | The UI labels the URL as untrusted. **Open question:** add an Origin-check middleware on mutating API routes, or require a separate browser profile? Follow-up suggested. |
| The relay image is a third-party trusted component. | Pin it by digest in `staging_proxy_image`, run it read-only with all capabilities dropped as uid 65534, and forward only to `app:<port>`. |
| `spawn_detached` gives no exit code. | Success is decided by `docker image inspect <tag>` after the lock is released. The tag is unique per run, so a stale image cannot be mistaken for the new one. |
| Killing the docker CLI may not cancel a BuildKit build immediately (assumed — confirm at build). | `terminate` the group, then a best-effort `docker buildx prune --filter until=…` is out of scope. Document possible orphaned build cache. |
| Forcing `--user 10001` breaks images that need root-owned writable paths or ports below 1024. | Accepted for MVP. The spec template now requires non-root compatibility, and the failure surfaces as `staging.container_exited` or `staging.smoke_failed` with logs. |
| Several open product PRs (re-runs) block staging. | `staging.multiple_pull_requests` with a clear message. The developer closes the extras. Choosing a PR in the UI is out of scope. |
| Head SHA ordering. | The SHA is pinned once in `resolving`. The clone, image tag and both artifacts derive from it, so later pushes to the PR cannot change a run in flight. A retry re-resolves. |
| Degenerate inputs. | No PR, multiple PRs, closed PR, no Dockerfile, 0 or more than 1 exposed port, port out of range, container exits instantly, smoke redirect (3xx counts as a failure because redirects are not followed), empty log file (text `""`), log larger than the cap (tail plus `truncated`). Each has a fixed error code or behaviour above. |
| Disk growth from images and clones. | The previous image is removed on replace. Each clone directory is removed after a successful build (best effort). The reaper removes containers. Image and cache pruning beyond that is out of scope. |
| Lease vs synchronous steps. | Every synchronous command uses `staging_command_timeout_seconds`, which a validator keeps below `run_lease_seconds`. The build is detached. |
| AC5 decision. | The staging code path never calls merge, push or any production target. gh use is limited to `pr view` and `repo clone`, and a test enforces the argv allowlist. Staging auto-approves like `sdlc_run`, and that approval gates nothing in production. Nothing starts staging automatically (assumed — confirm at build that no code auto-queues the next stage). |
| AC4 decision. | Retry is a new run through the existing `POST …/stages/staging/runs` with an Idempotency-Key. `TRANSITIONS[FAILED]` already allows `IN_PROGRESS`. The deterministic per-venture container and network names make replacement idempotent. |
| AC3 decision. | One aggregate, read-only endpoint polled every 2 s, chosen over several client calls to keep the UI simple. It runs no Docker calls, so polling stays cheap. |
| Mixed PR URLs. | Split by the `https://github.com/{service_repo}/pull/` prefix, the same rule as `_Flow.verify`. |
| The artifact `kind` may have a DB constraint or an allowlist in `valid_drafts` (assumed — confirm at build). | Check `worker.py#valid_drafts` and the 0001 artifacts table, and extend them if needed. |
| Existing web tests depend on the fixture Execution monitoring log. | Keep the fixture path for ventures that are not API-backed, and update only the assertions that change. |
| Logs can contain sensitive tool output. | Local-only, single-user tool. The response is capped and rendered as text. Redaction is out of scope. |

## Rollback / Config notes

- **feature_flag** `STAGING_ENABLED` — gates every staging run (default `false`); envs: dev; rollback: set `false`, and running containers are removed by the TTL reaper or cancel.
- **setting** `STAGING_DOCKER_PATH` — absolute path to the docker CLI; unset means `staging.not_configured`; envs: dev; rollback: unset.
- **setting** `STAGING_WORKSPACE_DIR` — clone and log root outside the session-writable SDLC workspace (default `~/.agent-workspace/staging`); envs: dev; rollback: delete the directory.
- **setting** `STAGING_BUILD_TIMEOUT_SECONDS` / `STAGING_COMMAND_TIMEOUT_SECONDS` / `STAGING_SMOKE_TIMEOUT_SECONDS` / `STAGING_CONTAINER_TTL_SECONDS` — time limits (900 / 120 / 60 / 7200); envs: dev; rollback: revert to the defaults.
- **setting** `STAGING_MEMORY` / `STAGING_CPUS` / `STAGING_PIDS_LIMIT` — container resource limits (512m / 1.0 / 256); envs: dev; rollback: revert to the defaults.
- **setting** `STAGING_PROXY_IMAGE` — pinned relay image; envs: dev; rollback: revert the pin.
- **migration_data** `staging_deployments` — new table from `0005_staging_deployments`; envs: dev; rollback: `alembic downgrade 0004_sdlc_executions`, then `docker rm -f $(docker ps -aq --filter label=agent-workspace.staging)` and `docker network prune`.
- Manual isolation check (README, never automated): run the busybox probes listed in Risks against an `--internal` network before enabling the flag.
- Code rollback: revert the PR. `make_executor` returns to `stub_executor` for staging. No other stored data depends on the new table.

## Out of Scope

- Production deployment, merging PRs and any remote or cloud staging target (AC5).
- Databases, secrets, environment variables or multi-container apps for the staged application. These are reported as unsupported.
- Network isolation of `docker build` steps, and a VM-grade sandbox (gVisor, Kata, Docker Enhanced Container Isolation).
- API authentication or Origin enforcement for the unauthenticated local API, which is suggested as a follow-up.
- Choosing among several open PRs in the UI, and building sprint-repo PRs.
- Read-only root filesystem for the app container, log redaction, and image or build-cache pruning beyond replacing the previous image.
- Recording costs for anything other than the SDLC sessions' `total_cost_usd`, and backfilling costs for past runs.
- New audit event types. Staging progress lives in `staging_deployments`.
## Decisions after test planning (binding)

- AC1 "tested": the SDLC spec template requires the generated app's Dockerfile to run its automated tests in a build step, so a failing test fails the build. The smoke result and README state that "tested" means build-time tests plus the HTTP smoke check.
- Browser path to the local API: the API rejects state-changing requests (POST, PUT, PATCH, DELETE) that carry an Origin header not in the configured web origins, with a fixed error code. Requests without Origin keep working. Add a test with the staged app's origin.
- Build-time network access stays an accepted risk that this version does not close. The Deploy button's panel and the README say so in plain English, next to STAGING_ENABLED.
